import math
import uuid
from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text
from sqlalchemy.orm import Session
from xgboost import XGBRegressor

from app.models.ml_reports import MLModelRun, Prediction
from app.services.common import get_dataset_or_404


def _add_period(d: date, granularity: str, steps: int = 1) -> date:
    if granularity == "week":
        return d + timedelta(days=7 * steps)
    total = (d.month - 1) + steps
    year = d.year + total // 12
    month = (total % 12) + 1
    return date(year, month, 1)


def _mape(y_true: np.ndarray, y_pred: np.ndarray) -> float | None:
    mask = np.abs(y_true) > 1e-6
    if not mask.any():
        return None
    return round(float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0), 2)


def _build_time_series(
    db: Session,
    dataset_id: uuid.UUID,
    granularity: str,
    target_metric: str,
    category: str | None,
) -> pd.DataFrame:
    trunc = "week" if granularity == "week" else "month"
    params: dict[str, Any] = {"dataset_id": str(dataset_id)}
    cat_clause = ""
    if category:
        cat_clause = " AND p.category = :category"
        params["category"] = category

    value_expr = "COALESCE(SUM(oi.line_revenue), 0)" if target_metric == "revenue" else "COALESCE(SUM(oi.quantity), 0)"

    rows = db.execute(
        text(
            f"""
            SELECT
                DATE_TRUNC('{trunc}', o.order_date)::date AS period_date,
                {value_expr}::float AS target_value
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            LEFT JOIN products p ON p.id = oi.product_id
            WHERE o.dataset_id = :dataset_id
              AND o.status != 'cancelled'
              {cat_clause}
            GROUP BY 1
            ORDER BY 1 ASC
            """
        ),
        params,
    ).mappings().all()

    if not rows:
        raise ValueError("No non-cancelled sales data found for the selected filters.")

    df = pd.DataFrame(rows)
    df["period_date"] = pd.to_datetime(df["period_date"]).dt.date
    df["target_value"] = df["target_value"].astype(float)
    return df.sort_values("period_date").reset_index(drop=True)


def _make_supervised_features(values: list[float], dates: list[date], max_lag: int) -> tuple[pd.DataFrame, list[str]]:
    df = pd.DataFrame({"period_date": dates, "y": values})
    df["t"] = np.arange(len(df), dtype=float)
    month_num = pd.to_datetime(df["period_date"]).dt.month.astype(float)
    df["month_sin"] = np.sin(2.0 * np.pi * month_num / 12.0)
    df["month_cos"] = np.cos(2.0 * np.pi * month_num / 12.0)

    feature_cols = ["t", "month_sin", "month_cos"]
    for lag in range(1, max_lag + 1):
        col = f"lag_{lag}"
        df[col] = df["y"].shift(lag)
        feature_cols.append(col)

    df["roll_mean_3"] = df["y"].shift(1).rolling(window=min(3, max_lag), min_periods=1).mean()
    feature_cols.append("roll_mean_3")
    return df, feature_cols


def _single_step_features(
    history: list[float],
    target_date: date,
    t_index: int,
    max_lag: int,
    feature_cols: list[str],
) -> dict[str, float]:
    month_num = float(target_date.month)
    feats: dict[str, float] = {
        "t": float(t_index),
        "month_sin": math.sin(2.0 * math.pi * month_num / 12.0),
        "month_cos": math.cos(2.0 * math.pi * month_num / 12.0),
    }
    for lag in range(1, max_lag + 1):
        feats[f"lag_{lag}"] = float(history[-lag])
    window = min(3, max_lag)
    feats["roll_mean_3"] = float(np.mean(history[-window:]))
    return {col: feats[col] for col in feature_cols}


def train_and_persist_forecast(
    db: Session,
    dataset_id: uuid.UUID,
    user_id: uuid.UUID,
    granularity: str = "month",
    horizon: int = 6,
    category: str | None = None,
    target_metric: str = "revenue",
) -> tuple[MLModelRun, list[Prediction], dict[str, Any]]:
    get_dataset_or_404(db, dataset_id)
    ts_df = _build_time_series(db, dataset_id, granularity, target_metric, category)

    n_total = len(ts_df)
    if n_total < 10:
        raise ValueError(
            f"At least 10 historical {granularity} periods are required for forecasting (found {n_total})."
        )

    max_lag = 3 if n_total < 18 else 6
    if granularity == "month" and n_total >= 24:
        max_lag = 3  # preserve maximum chronological test observations

    sup_df, feature_cols = _make_supervised_features(
        ts_df["target_value"].tolist(),
        ts_df["period_date"].tolist(),
        max_lag=max_lag,
    )
    model_df = sup_df.dropna().reset_index(drop=True)

    test_size = max(3, int(round(len(model_df) * 0.2)))
    if len(model_df) - test_size < 5:
        test_size = max(2, len(model_df) - 5)

    train_df = model_df.iloc[:-test_size].copy()
    test_df = model_df.iloc[-test_size:].copy()

    X_train = train_df[feature_cols].to_numpy(dtype=float)
    y_train = train_df["y"].to_numpy(dtype=float)
    X_test = test_df[feature_cols].to_numpy(dtype=float)
    y_test = test_df["y"].to_numpy(dtype=float)

    # Candidate 1: Standardized Ridge Regression Baseline
    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)
    ridge = Ridge(alpha=1.0)
    ridge.fit(X_train_s, y_train)
    ridge_preds = np.clip(ridge.predict(X_test_s), 0.0, None)
    ridge_rmse = float(np.sqrt(mean_squared_error(y_test, ridge_preds)))
    ridge_mae = float(mean_absolute_error(y_test, ridge_preds))
    ridge_r2 = float(r2_score(y_test, ridge_preds)) if len(y_test) >= 2 else None

    # Candidate 2: XGBoost Regressor
    xgb = XGBRegressor(
        n_estimators=80,
        max_depth=3,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
        random_state=42,
        verbosity=0,
    )
    xgb.fit(X_train, y_train)
    xgb_preds = np.clip(xgb.predict(X_test), 0.0, None)
    xgb_rmse = float(np.sqrt(mean_squared_error(y_test, xgb_preds)))
    xgb_mae = float(mean_absolute_error(y_test, xgb_preds))
    xgb_r2 = float(r2_score(y_test, xgb_preds)) if len(y_test) >= 2 else None

    # Honest selection based on out-of-sample RMSE
    if xgb_rmse <= ridge_rmse:
        best_algo = "XGBRegressor"
        best_preds = xgb_preds
        best_rmse, best_mae, best_r2 = xgb_rmse, xgb_mae, xgb_r2
        best_mape = _mape(y_test, xgb_preds)
    else:
        best_algo = "RidgeRegression"
        best_preds = ridge_preds
        best_rmse, best_mae, best_r2 = ridge_rmse, ridge_mae, ridge_r2
        best_mape = _mape(y_test, ridge_preds)

    residuals = y_test - best_preds
    residual_std = float(np.std(residuals, ddof=1)) if len(residuals) > 1 else float(np.abs(residuals).mean())
    ci_z = 1.645  # 90% prediction interval

    # Refit winning model on ALL historical supervised rows for future forecasting
    X_all = model_df[feature_cols].to_numpy(dtype=float)
    y_all = model_df["y"].to_numpy(dtype=float)
    if best_algo == "XGBRegressor":
        final_model = XGBRegressor(
            n_estimators=80,
            max_depth=3,
            learning_rate=0.08,
            subsample=0.9,
            colsample_bytree=0.9,
            random_state=42,
            verbosity=0,
        )
        final_model.fit(X_all, y_all)
        raw_imp = final_model.feature_importances_
        feat_imp = [
            {"feature": col, "importance": round(float(val), 4)}
            for col, val in sorted(zip(feature_cols, raw_imp), key=lambda x: x[1], reverse=True)
        ]

        def _predict_one(x_row: np.ndarray) -> float:
            return max(0.0, float(final_model.predict(x_row)[0]))

    else:
        final_scaler = StandardScaler()
        X_all_s = final_scaler.fit_transform(X_all)
        final_model = Ridge(alpha=1.0)
        final_model.fit(X_all_s, y_all)
        abs_coef = np.abs(final_model.coef_)
        total_coef = float(abs_coef.sum()) or 1.0
        feat_imp = [
            {"feature": col, "importance": round(float(val / total_coef), 4)}
            for col, val in sorted(zip(feature_cols, abs_coef), key=lambda x: x[1], reverse=True)
        ]

        def _predict_one(x_row: np.ndarray) -> float:
            return max(0.0, float(final_model.predict(final_scaler.transform(x_row))[0]))

    # Recursive multi-step forecast with widening uncertainty band
    history = ts_df["target_value"].tolist()
    last_date = ts_df["period_date"].iloc[-1]
    next_t = len(history)
    future_rows: list[dict[str, Any]] = []
    for step in range(1, horizon + 1):
        f_date = _add_period(last_date, granularity, step)
        feat_dict = _single_step_features(history, f_date, next_t, max_lag, feature_cols)
        x_vec = np.array([[feat_dict[c] for c in feature_cols]], dtype=float)
        pred_val = _predict_one(x_vec)
        band = ci_z * residual_std * math.sqrt(step)
        future_rows.append(
            {
                "target_date": f_date,
                "predicted_value": round(pred_val, 2),
                "lower_bound": round(max(0.0, pred_val - band), 2),
                "upper_bound": round(pred_val + band, 2),
            }
        )
        history.append(pred_val)
        next_t += 1

    model_type = "sales_forecast" if target_metric == "revenue" else "demand_forecast"
    metrics = {
        "selected_model": best_algo,
        "granularity": granularity,
        "category": category or "ALL",
        "horizon": horizon,
        "mae": round(best_mae, 2),
        "rmse": round(best_rmse, 2),
        "mape_pct": best_mape,
        "r2": round(best_r2, 4) if best_r2 is not None else None,
        "residual_std": round(residual_std, 2),
        "model_comparison": {
            "RidgeRegression": {
                "mae": round(ridge_mae, 2),
                "rmse": round(ridge_rmse, 2),
                "mape_pct": _mape(y_test, ridge_preds),
                "r2": round(ridge_r2, 4) if ridge_r2 is not None else None,
            },
            "XGBRegressor": {
                "mae": round(xgb_mae, 2),
                "rmse": round(xgb_rmse, 2),
                "mape_pct": _mape(y_test, xgb_preds),
                "r2": round(xgb_r2, 4) if xgb_r2 is not None else None,
            },
        },
        "note": "Metrics computed strictly on chronological holdout test periods; winning model selected by lowest test RMSE.",
    }

    run = MLModelRun(
        dataset_id=dataset_id,
        model_type=model_type,
        algorithm=best_algo,
        target_column=target_metric,
        hyperparameters={
            "granularity": granularity,
            "horizon": horizon,
            "max_lag": max_lag,
            "category": category,
            "features": feature_cols,
        },
        metrics=metrics,
        feature_importances=feat_imp,
        training_rows=len(train_df),
        test_rows=len(test_df),
        trained_by=user_id,
    )
    db.add(run)
    db.flush()

    preds_to_save: list[Prediction] = []
    # Historical training observations (for charting continuity)
    for _, row in train_df.iterrows():
        preds_to_save.append(
            Prediction(
                dataset_id=dataset_id,
                model_run_id=run.id,
                prediction_type="history",
                target_date=row["period_date"],
                actual_value=round(float(row["y"]), 2),
                predicted_value=None,
                explanation={"split": "train"},
            )
        )
    # Chronological holdout backtest predictions vs actuals
    for idx, (_, row) in enumerate(test_df.iterrows()):
        pv = float(best_preds[idx])
        band = ci_z * residual_std
        preds_to_save.append(
            Prediction(
                dataset_id=dataset_id,
                model_run_id=run.id,
                prediction_type="backtest",
                target_date=row["period_date"],
                actual_value=round(float(row["y"]), 2),
                predicted_value=round(pv, 2),
                lower_bound=round(max(0.0, pv - band), 2),
                upper_bound=round(pv + band, 2),
                explanation={"split": "test"},
            )
        )
    # Future forecasts
    for fr in future_rows:
        preds_to_save.append(
            Prediction(
                dataset_id=dataset_id,
                model_run_id=run.id,
                prediction_type="forecast",
                target_date=fr["target_date"],
                predicted_value=fr["predicted_value"],
                lower_bound=fr["lower_bound"],
                upper_bound=fr["upper_bound"],
                actual_value=None,
                explanation={"split": "future", "interval": "90%"},
            )
        )

    db.bulk_save_objects(preds_to_save)
    db.commit()
    db.refresh(run)

    saved_preds = (
        db.query(Prediction)
        .filter(Prediction.model_run_id == run.id)
        .order_by(Prediction.target_date.asc())
        .all()
    )
    curves = {
        "train_test_split_date": str(test_df["period_date"].iloc[0]),
        "forecast_start_date": str(future_rows[0]["target_date"]),
    }
    return run, saved_preds, curves
