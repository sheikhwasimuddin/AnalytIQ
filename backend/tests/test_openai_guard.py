from app.core.config import Settings
from app.services.openai_service import is_safe_readonly_sql


def test_optional_llm_defaults_to_disabled():
    s = Settings(
        DATABASE_URL="postgresql+psycopg2://u:p@localhost:5432/db",
        SECRET_KEY="x" * 32,
        GEMINI_API_KEY=None,
        OPENAI_API_KEY=None,
    )
    assert s.GEMINI_API_KEY is None
    assert s.GEMINI_MODEL == "gemini-3.5-flash-lite"
    assert s.OPENAI_API_KEY is None
    assert s.OPENAI_MODEL == "gpt-4o-mini"


def test_readonly_sql_guard_allows_safe_select():
    ok, sql = is_safe_readonly_sql(
        "SELECT region, SUM(net_revenue) FROM orders WHERE dataset_id = :dataset_id GROUP BY region LIMIT 10"
    )
    assert ok is True
    assert sql.startswith("SELECT")


def test_readonly_sql_guard_blocks_unsafe_queries():
    bad_queries = [
        "DROP TABLE orders",
        "DELETE FROM orders WHERE dataset_id = :dataset_id",
        "SELECT * FROM orders",  # missing :dataset_id tenant scope
        "SELECT * FROM orders WHERE dataset_id = :dataset_id; DROP TABLE users",
        "SELECT pg_sleep(10) FROM orders WHERE dataset_id = :dataset_id",
        "SELECT * FROM orders WHERE dataset_id = :dataset_id -- comment",
    ]
    for q in bad_queries:
        ok, _ = is_safe_readonly_sql(q)
        assert ok is False, f"Guard failed to block unsafe SQL: {q}"
