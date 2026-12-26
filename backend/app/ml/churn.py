import uuid
from datetime import timedelta
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text
from sqlalchemy.orm import Session
from xgboost import XGBClassifier

from app.models.ml_reports import MLModelRun, Prediction
from app.services.common import get_dataset_or_404


def _load_orders_frame(db: Session, dataset_id: uuid.UUID) -> pd.DataFrame:
    rows = db.execute(
        text(
            """
            SELECT
                o.customer_id,
                c.external_customer_id,
                c.full_name,
                c.region,
                o.order_date,
                o.status::text AS status,
                o.net_revenue::float AS net_revenue,
                o.discount_amount::float AS discount_amount,
                o.gross_revenue::float AS gross_revenue,
                COALESCE(COUNT(oi.id), 0)::int AS item_lines,
                COALESCE(COUNT(DISTINCT p.category), 0)::int AS unique_categories
            FROM orders o
            JOIN customers c ON c.id = o.customer_id
            LEFT JOIN order_items oi ON oi.order_id = o.id
            LEFT JOIN products p ON p.id = oi.product_id
            WHERE o.dataset_id = :dataset_id
            GROUP BY o.id, o.customer_id, c.external_customer_id, c.full_name, c.region,
                     o.order_date, o.status, o.net_revenue, o.discount_amount, o.gross_revenue
            ORDER BY o.order_date ASC
            """
        ),
        {"dataset_id": str(dataset_id)},
    ).mappings().all()

    if not rows:
        raise ValueError("Dataset contains no customer-linked orders for churn modeling.")
    df = pd.DataFrame(rows)
    df["order_date"] = pd.to_datetime(df["order_date"]).dt.date
    return df


def _build_customer_features(orders_df: pd.DataFrame, cutoff_date) -> pd.DataFrame:
    hist = orders_df[orders_df["order_date"] <= cutoff_date].copy()
    if hist.empty:
        raise ValueError("Insufficient historical orders prior to the observation cutoff date.")

    hist["is_cancelled"] = (hist["status"] == "cancelled").astype(float)
    hist["discount_rate"] = np.where(
        hist["gross_revenue"] > 0, hist["discount_amount"] / hist["gross_revenue"], 0.0
    )

    records: list[dict[str, Any]] = []
    for cid, grp in hist.groupby("customer_id"):
        non_cancel = grp[grp["status"] != "cancelled"]
        first_date = grp["order_date"].min()
        last_date = non_cancel["order_date"].max() if not non_cancel.empty else grp["order_date"].max()
        order_dates = sorted(non_cancel["order_date"].unique().tolist())

        if len(order_dates) >= 2:
            gaps = [(order_dates[i] - order_dates[i - 1]).days for i in range(1, len(order_dates))]
            avg_gap = float(np.mean(gaps))
        else:
            avg_gap = float((cutoff_date - first_date).days + 1)

        orders_cnt = int(len(non_cancel))
        total_spend = float(non_cancel["net_revenue"].sum()) if orders_cnt else 0.0
        aov = total_spend / orders_cnt if orders_cnt else 0.0

        records.append(
            {
                "customer_id": str(cid),
                "external_customer_id": str(grp["external_customer_id"].iloc[0]),
                "full_name": grp["full_name"].iloc[0],
                "region": str(grp["region"].iloc[0]),
                "orders_count": orders_cnt,
                "total_spend": total_spend,
                "avg_order_value": aov,
                "recency_days": int((cutoff_date - last_date).days),
                "tenure_days": int((cutoff_date - first_date).days + 1),
                "avg_order_gap_days": avg_gap,
                "cancelled_rate": float(grp["is_cancelled"].mean()),
                "avg_discount_rate": float(grp["discount_rate"].mean()),
                "unique_categories": int(non_cancel["unique_categories"].max()) if orders_cnt else 0,
            }
        )
    return pd.DataFrame(records)


def _eval_binary(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    auc = float(roc_auc_score(y_true, y_prob)) if len(np.unique(y_true)) == 2 else None
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(auc, 4) if auc is not None else None,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def train_and_persist_churn(
    db: Session,
    dataset_id: uuid.UUID,
    user_id: uuid.UUID,
    observation_window_days: int = 90,
    test_size: float = 0.2,
) -> tuple[MLModelRun, list[Prediction], dict[str, Any]]:
    get_dataset_or_404(db, dataset_id)
    orders_df = _load_orders_frame(db, dataset_id)

    min_date = orders_df["order_date"].min()
    max_date = orders_df["order_date"].max()
    total_span = (max_date - min_date).days
    if total_span < observation_window_days + 45:
        raise ValueError(
            f"Need at least {observation_window_days + 45} days of order history for leak-free churn training "
            f"(found {total_span} days)."
        )

    # Leak-free temporal framing:
    # - Features computed strictly from orders <= cutoff_date
    # - Label = 1 (churned) if customer has NO non-cancelled order in (cutoff_date, max_date]
    cutoff_date = max_date - timedelta(days=observation_window_days)
    train_feat_df = _build_customer_features(orders_df, cutoff_date)

    future_active_customers = set(
        orders_df.loc[
            (orders_df["order_date"] > cutoff_date) & (orders_df["status"] != "cancelled"),
            "customer_id",
        ].astype(str)
    )
    train_feat_df["churned"] = (~train_feat_df["customer_id"].isin(future_active_customers)).astype(int)

    if train_feat_df["churned"].nunique() < 2:
        raise ValueError("Churn target contains only one class in the selected observation window.")
    if len(train_feat_df) < 30:
        raise ValueError(f"Need at least 30 customers before cutoff date (found {len(train_feat_df)}).")

    num_cols = [
        "orders_count",
        "total_spend",
        "avg_order_value",
        "recency_days",
        "tenure_days",
        "avg_order_gap_days",
        "cancelled_rate",
        "avg_discount_rate",
        "unique_categories",
    ]
    X_encoded = pd.get_dummies(
        train_feat_df[num_cols + ["region"]], columns=["region"], drop_first=False, dtype=float
    )
    feature_cols = list(X_encoded.columns)
    y = train_feat_df["churned"].to_numpy(dtype=int)

    X_train, X_test, y_train, y_test = train_test_split(
        X_encoded.to_numpy(dtype=float),
        y,
        test_size=test_size,
        random_state=42,
        stratify=y,
    )

    pos_count = int((y_train == 1).sum())
    neg_count = int((y_train == 0).sum())
    scale_pos_weight = float(neg_count / pos_count) if pos_count > 0 else 1.0

    # Candidate 1: XGBoost Classifier
    xgb = XGBClassifier(
        n_estimators=120,
        max_depth=3,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        scale_pos_weight=scale_pos_weight,
        eval_metric="logloss",
        random_state=42,
        verbosity=0,
    )
    xgb.fit(X_train, y_train)
    xgb_probs = xgb.predict_proba(X_test)[:, 1]
    xgb_metrics = _eval_binary(y_test, xgb_probs)

    # Candidate 2: Logistic Regression Baseline
    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)
    lr = LogisticRegression(max_iter=1000, class_weight="balanced", random_state=42)
    lr.fit(X_train_s, y_train)
    lr_probs = lr.predict_proba(X_test_s)[:, 1]
    lr_metrics = _eval_binary(y_test, lr_probs)

    # Honest reporting: choose XGBoost as primary (requested) and report LR baseline alongside
    fpr, tpr, _ = roc_curve(y_test, xgb_probs)
    step = max(1, len(fpr) // 30)
    roc_points = [
        {"fpr": round(float(f), 4), "tpr": round(float(t), 4)}
        for f, t in zip(fpr[::step], tpr[::step])
    ]
    if roc_points[-1]["fpr"] < 1.0:
        roc_points.append({"fpr": 1.0, "tpr": 1.0})

    feat_imp = [
        {"feature": col, "importance": round(float(val), 4)}
        for col, val in sorted(zip(feature_cols, xgb.feature_importances_), key=lambda x: x[1], reverse=True)
    ]

    # Refit XGBoost on full labeled cohort to score ALL current customers as of max_date
    final_xgb = XGBClassifier(
        n_estimators=120,
        max_depth=3,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        scale_pos_weight=scale_pos_weight,
        eval_metric="logloss",
        random_state=42,
        verbosity=0,
    )
    final_xgb.fit(X_encoded.to_numpy(dtype=float), y)

    live_feat_df = _build_customer_features(orders_df, max_date)
    live_X = pd.get_dummies(
        live_feat_df[num_cols + ["region"]], columns=["region"], drop_first=False, dtype=float
    )
    live_X = live_X.reindex(columns=feature_cols, fill_value=0.0)
    live_probs = final_xgb.predict_proba(live_X.to_numpy(dtype=float))[:, 1]

    metrics = {
        **xgb_metrics,
        "observation_window_days": observation_window_days,
        "feature_cutoff_date": str(cutoff_date),
        "positive_class_rate_pct": round(float(y.mean() * 100.0), 2),
        "baseline_comparison": {
            "LogisticRegression": lr_metrics,
            "XGBClassifier": xgb_metrics,
        },
        "note": (
            f"Leak-free temporal framing: features computed strictly <= {cutoff_date}; "
            f"churn label = no non-cancelled order in the following {observation_window_days} days."
        ),
    }

    run = MLModelRun(
        dataset_id=dataset_id,
        model_type="churn_prediction",
        algorithm="XGBClassifier",
        target_column="churned",
        hyperparameters={
            "observation_window_days": observation_window_days,
            "test_size": test_size,
            "n_estimators": 120,
            "max_depth": 3,
            "learning_rate": 0.06,
            "scale_pos_weight": round(scale_pos_weight, 3),
        },
        metrics=metrics,
        feature_importances=feat_imp[:12],
        training_rows=len(X_train),
        test_rows=len(X_test),
        trained_by=user_id,
    )
    db.add(run)
    db.flush()

    preds_to_save: list[Prediction] = []
    for idx, (_, row) in enumerate(live_feat_df.iterrows()):
        prob = float(live_probs[idx])
        risk_tier = "high" if prob >= 0.7 else ("medium" if prob >= 0.4 else "low")
        preds_to_save.append(
            Prediction(
                dataset_id=dataset_id,
                model_run_id=run.id,
                prediction_type="churn_score",
                entity_id=str(row["external_customer_id"]),
                target_date=max_date,
                predicted_value=round(prob, 4),
                is_anomaly=prob >= 0.7,
                explanation={
                    "customer_name": row["full_name"],
                    "region": row["region"],
                    "risk_tier": risk_tier,
                    "recency_days": int(row["recency_days"]),
                    "orders_count": int(row["orders_count"]),
                    "total_spend": round(float(row["total_spend"]), 2),
                },
            )
        )
    db.bulk_save_objects(preds_to_save)
    db.commit()
    db.refresh(run)

    saved_preds = (
        db.query(Prediction)
        .filter(Prediction.model_run_id == run.id)
        .order_by(Prediction.predicted_value.desc())
        .all()
    )
    return run, saved_preds, {"roc_curve": roc_points}
