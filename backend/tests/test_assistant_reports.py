from app.main import app
from app.services.assistant_service import _extract_top_n


def test_extract_top_n_parsing():
    assert _extract_top_n("What are the top five products?") == 5
    assert _extract_top_n("Show me top 10 SKUs") == 10
    assert _extract_top_n("Give me bottom three products") == 3
    assert _extract_top_n("Best products overall") == 5


def test_module5_routes_registered():
    paths = set(app.openapi()["paths"].keys())
    required = {
        "/api/v1/assistant/{dataset_id}/suggestions",
        "/api/v1/assistant/{dataset_id}/ask",
        "/api/v1/reports/{dataset_id}/export",
        "/api/v1/reports/{dataset_id}/history",
        "/api/v1/reports/{dataset_id}/download/{report_id}",
    }
    assert required.issubset(paths)
