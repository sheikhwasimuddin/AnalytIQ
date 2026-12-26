from datetime import date

from app.main import app
from app.services.common import pct_change, previous_period
from app.services.customer_service import _classify_rfm_segment


def test_pct_change_and_previous_period():
    assert pct_change(120, 100) == 20.0
    assert pct_change(80, 100) == -20.0
    assert pct_change(50, 0) is None

    prev_s, prev_e = previous_period(date(2026, 2, 1), date(2026, 2, 28))
    assert prev_e == date(2026, 1, 31)
    assert prev_s == date(2026, 1, 4)


def test_rfm_segmentation_labels():
    assert _classify_rfm_segment(5, 5, 5) == "Champions"
    assert _classify_rfm_segment(4, 4, 3) == "Loyal Customers"
    assert _classify_rfm_segment(5, 1, 2) == "New Customers"
    assert _classify_rfm_segment(2, 4, 3) == "At Risk"
    assert _classify_rfm_segment(1, 5, 5) == "Cannot Lose Them"
    assert _classify_rfm_segment(1, 1, 1) == "Hibernating"


def test_module2_analytics_routes_registered():
    paths = set(app.openapi()["paths"].keys())
    required = {
        "/api/v1/analytics/{dataset_id}/executive/summary",
        "/api/v1/analytics/{dataset_id}/sales/filters",
        "/api/v1/analytics/{dataset_id}/sales/overview",
        "/api/v1/analytics/{dataset_id}/sales/orders",
        "/api/v1/analytics/{dataset_id}/customers/summary",
        "/api/v1/analytics/{dataset_id}/customers/rfm",
        "/api/v1/analytics/{dataset_id}/financial/summary",
        "/api/v1/analytics/{dataset_id}/inventory/summary",
        "/api/v1/analytics/{dataset_id}/inventory/products",
    }
    assert required.issubset(paths)
