import uuid
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.ml_reports import MLModelRun, Prediction
from app.services.common import get_dataset_or_404


def run_and_persist_anomaly_detection(
    db: Session,
    dataset_id: uuid.UUID,
    user_id: uuid.UUID,
    level: str = "order",
    contamination: float = 0.03,
) -> tuple[MLModelRun, list[Prediction], dict[str, Any]]:
    get_dataset_or_404(db, dataset_id)

    if level == "daily":
        rows = db.execute(
            text(
                """
                SELECT
                    o.order_date AS target_date,
                    o.order_date::text AS entity_id,
                    COALESCE(SUM(o.net_revenue), 0)::float AS revenue,
                    COUNT(o.id)::float AS orders_count,
                    COALESCE(AVG(o.net_revenue), 0)::float AS avg_order_value,
                    COALESCE(SUM(o.discount_amount), 0)::float AS discounts,
                    COALESCE(SUM(oi.quantity), 0)::float AS units_sold,
                    BOOL_OR(o.is_anomaly_flag) AS has_flag
                FROM orders o
                LEFT JOIN order_items oi ON oi.order_id = o.id
                WHERE o.dataset_id = :dataset_id
                  AND o.status != 'cancelled'
                GROUP BY o.order_date
                ORDER BY o.order_date ASC
                """
            ),
            {"dataset_id": str(dataset_id)},
        ).mappings().all()
        feature_cols = ["revenue", "orders_count", "avg_order_value", "discounts", "units_sold"]
        primary_col = "revenue"
    else:
        rows = db.execute(
            text(
                """
                SELECT
                    o.order_date AS target_date,
                    o.external_order_id AS entity_id,
                    o.net_revenue::float AS net_revenue,
                    o.total_cost::float AS total_cost,
                    o.discount_amount::float AS discount_amount,
                    o.profit::float AS profit,
                    COALESCE(SUM(oi.quantity), 0)::float AS total_qty,
                    COUNT(oi.id)::float AS item_lines,
                    o.is_anomaly_flag AS has_flag
                FROM orders o
                LEFT JOIN order_items oi ON oi.order_id = o.id
                WHERE o.dataset_id = :dataset_id
                  AND o.status != 'cancelled'
                GROUP BY o.id, o.order_date, o.external_order_id,
                         o.net_revenue, o.total_cost, o.discount_amount, o.profit, o.is_anomaly_flag
                ORDER BY o.order_date ASC
                """
            ),
            {"dataset_id": str(dataset_id)},
        ).mappings().all()
        feature_cols = ["net_revenue", "total_cost", "discount_amount", "profit", "total_qty", "item_lines"]
        primary_col = "net_revenue"

    if len(rows) < 20:
        raise ValueError(f"Need at least 20 records for Isolation Forest anomaly detection (found {len(rows)}).")

    df = pd.DataFrame(rows)
    df["target_date"] = pd.to_datetime(df["target_date"]).dt.date

    X_raw = df[feature_cols].fillna(0.0).to_numpy(dtype=float)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_raw)

    model = IsolationForest(
        n_estimators=200,
        contamination=contamination,
        random_state=42,
    )
    preds_raw = model.fit_predict(X_scaled)  # -1 = anomaly, 1 = normal
    scores = model.decision_function(X_scaled)  # lower = more anomalous

    is_anom = preds_raw == -1
    df["is_anomaly"] = is_anom
    df["anomaly_score"] = scores

    # Feature deviation importance: average |z-score| difference between anomalies and normal rows
    normal_mean_abs_z = np.mean(np.abs(X_scaled[~is_anom]), axis=0) if (~is_anom).any() else np.zeros(len(feature_cols))
    anom_mean_abs_z = np.mean(np.abs(X_scaled[is_anom]), axis=0) if is_anom.any() else np.zeros(len(feature_cols))
    diff_z = np.maximum(0.0, anom_mean_abs_z - normal_mean_abs_z)
    total_diff = float(diff_z.sum()) or 1.0
    feat_imp = [
        {"feature": col, "importance": round(float(v / total_diff), 4)}
        for col, v in sorted(zip(feature_cols, diff_z), key=lambda x: x[1], reverse=True)
    ]

    # Transparent comparison against ETL IQR / injected flags if present
    flag_arr = df["has_flag"].fillna(False).astype(bool).to_numpy()
    overlap = int((is_anom & flag_arr).sum())
    flag_total = int(flag_arr.sum())

    metrics: dict[str, Any] = {
        "level": level,
        "records_analyzed": len(df),
        "anomalies_detected": int(is_anom.sum()),
        "anomaly_rate_pct": round(float(is_anom.mean() * 100.0), 2),
        "contamination": contamination,
        "score_min": round(float(scores.min()), 4),
        "score_median": round(float(np.median(scores)), 4),
        "score_max": round(float(scores.max()), 4),
        "flagged_primary_value_mean": round(float(df.loc[is_anom, primary_col].mean()), 2) if is_anom.any() else 0.0,
        "normal_primary_value_mean": round(float(df.loc[~is_anom, primary_col].mean()), 2) if (~is_anom).any() else 0.0,
    }
    if flag_total > 0:
        metrics["vs_existing_flags"] = {
            "existing_flag_count": flag_total,
            "detected_overlap": overlap,
            "recall_on_existing_flags": round(overlap / flag_total, 4),
        }

    run = MLModelRun(
        dataset_id=dataset_id,
        model_type="anomaly_detection",
        algorithm="IsolationForest",
        target_column=primary_col,
        hyperparameters={
            "level": level,
            "contamination": contamination,
            "n_estimators": 200,
            "features": feature_cols,
        },
        metrics=metrics,
        feature_importances=feat_imp,
        training_rows=len(df),
        test_rows=0,
        trained_by=user_id,
    )
    db.add(run)
    db.flush()

    # Persist all detected anomalies + top 30 normal boundary points for visualization
    anom_df = df[df["is_anomaly"]].sort_values("anomaly_score", ascending=True)
    # Cap normal sample for clean storage
    sample_normal = df[~df["is_anomaly"]].sort_values("anomaly_score", ascending=True).head(30)
    to_persist = pd.concat([anom_df, sample_normal], ignore_index=True)

    preds_to_save: list[Prediction] = []
    for _, row in to_persist.iterrows():
        idx = int(df.index[df["entity_id"] == row["entity_id"]][0])
        z_map = {col: round(float(X_scaled[idx, j]), 2) for j, col in enumerate(feature_cols)}
        top_driver = max(z_map.items(), key=lambda kv: abs(kv[1]))
        preds_to_save.append(
            Prediction(
                dataset_id=dataset_id,
                model_run_id=run.id,
                prediction_type="anomaly",
                entity_id=str(row["entity_id"]),
                target_date=row["target_date"],
                predicted_value=round(float(row["anomaly_score"]), 4),
                actual_value=round(float(row[primary_col]), 2),
                is_anomaly=bool(row["is_anomaly"]),
                explanation={
                    "primary_metric": primary_col,
                    "top_driver": top_driver[0],
                    "top_driver_zscore": top_driver[1],
                    "zscores": z_map,
                    "matched_existing_flag": bool(row["has_flag"]),
                },
            )
        )

    db.bulk_save_objects(preds_to_save)
    db.commit()
    db.refresh(run)

    saved_preds = (
        db.query(Prediction)
        .filter(Prediction.model_run_id == run.id)
        .order_by(Prediction.predicted_value.asc())
        .all()
    )
    return run, saved_preds, {}
