from datetime import date

import numpy as np

from app.main import app
from app.ml.forecasting import _add_period, _make_supervised_features, _mape


def test_add_period_and_mape():
    assert _add_period(date(2026, 11, 1), "month", 3) == date(2027, 2, 1)
    assert _add_period(date(2026, 1, 1), "week", 2) == date(2026, 1, 15)
    assert _mape(np.array([100.0, 200.0]), np.array([110.0, 180.0])) == 10.0
    assert _mape(np.array([0.0, 0.0]), np.array([1.0, 2.0])) is None


def test_supervised_features_shape_and_lags():
    dates = [_add_period(date(2025, 1, 1), "month", i) for i in range(12)]
    values = [100.0 + i * 5.0 for i in range(12)]
    df, feat_cols = _make_supervised_features(values, dates, max_lag=3)
    assert "lag_1" in feat_cols and "lag_3" in feat_cols and "month_sin" in feat_cols
    assert len(df.dropna()) == 9


def test_ml_routes_registered():
    paths = set(app.openapi()["paths"].keys())
    required = {
        "/api/v1/ml/{dataset_id}/forecast",
        "/api/v1/ml/{dataset_id}/churn",
        "/api/v1/ml/{dataset_id}/anomalies",
        "/api/v1/ml/{dataset_id}/runs",
        "/api/v1/ml/{dataset_id}/runs/{run_id}",
    }
    assert required.issubset(paths)
