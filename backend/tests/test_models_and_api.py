from app.core.database import Base
import app.models  # noqa: F401
from app.main import app


def test_all_expected_postgresql_tables_registered():
    expected = {
        "users",
        "datasets",
        "etl_jobs",
        "data_quality_logs",
        "customers",
        "products",
        "orders",
        "order_items",
        "daily_store_metrics",
        "expenses",
        "inventory_snapshots",
        "ml_model_runs",
        "predictions",
        "report_exports",
    }
    actual = set(Base.metadata.tables.keys())
    assert expected.issubset(actual)


def test_openapi_routes_registered():
    schema = app.openapi()
    paths = set(schema["paths"].keys())
    required = {
        "/health",
        "/api/v1/auth/register",
        "/api/v1/auth/login",
        "/api/v1/auth/refresh",
        "/api/v1/auth/me",
        "/api/v1/datasets",
        "/api/v1/datasets/{dataset_id}",
        "/api/v1/etl/upload",
        "/api/v1/etl/seed-demo",
        "/api/v1/etl/jobs",
        "/api/v1/etl/jobs/{job_id}",
    }
    assert required.issubset(paths)
