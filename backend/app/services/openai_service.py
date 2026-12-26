import json
import re
from typing import Any

import httpx

from app.core.config import get_settings

OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"

FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|create|grant|revoke|copy|execute|call|do|vacuum|analyze|pg_sleep|pg_read_file|set|reset)\b",
    re.IGNORECASE,
)

SCHEMA_SUMMARY = """
Available PostgreSQL tables (ALWAYS filter by dataset_id = :dataset_id):
- customers (id, dataset_id, external_customer_id, full_name, segment, city, state, region, signup_date)
- products (id, dataset_id, external_product_id, sku, product_name, category, subcategory, unit_price, unit_cost, stock_quantity, reorder_level)
- orders (id, dataset_id, external_order_id, customer_id, order_date, status, region, city, state, channel, payment_method, gross_revenue, discount_amount, shipping_cost, net_revenue, total_cost, profit, is_anomaly_flag)
  Note: exclude cancelled orders using `status != 'cancelled'` for revenue/profit aggregations.
- order_items (id, dataset_id, order_id, product_id, quantity, unit_price, unit_cost, discount_rate, line_gross, line_discount, line_revenue, line_cost, line_profit)
- expenses (id, dataset_id, expense_date, category, region, amount, description)
- daily_store_metrics (id, dataset_id, store_id, metric_date, sales, customers_count, is_open, has_promo)
"""


def is_openai_enabled() -> bool:
    settings = get_settings()
    return bool(settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip())


def is_safe_readonly_sql(sql: str) -> tuple[bool, str]:
    """Validate that LLM-generated SQL is strictly a single, read-only, tenant-scoped SELECT."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        return False, "Empty SQL query."
    if ";" in cleaned:
        return False, "Multiple SQL statements are forbidden."
    if not re.match(r"^(select|with)\b", cleaned, re.IGNORECASE):
        return False, "Only SELECT or WITH read-only queries are allowed."
    if FORBIDDEN_SQL_KEYWORDS.search(cleaned):
        return False, "Query contains forbidden write/DDL/system keyword."
    if ":dataset_id" not in cleaned:
        return False, "Query must scope rows strictly using :dataset_id."
    if "--" in cleaned or "/*" in cleaned:
        return False, "SQL comments are not allowed."
    return True, cleaned


def _chat_completion(messages: list[dict[str, str]], temperature: float = 0.1, max_tokens: int = 350) -> str | None:
    settings = get_settings()
    if not settings.OPENAI_API_KEY:
        return None
    try:
        resp = httpx.post(
            OPENAI_CHAT_URL,
            headers={
                "Authorization": f"Bearer {settings.OPENAI_API_KEY.strip()}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.OPENAI_MODEL,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=20.0,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content")
        return content.strip() if isinstance(content, str) and content.strip() else None
    except Exception:
        return None


def synthesize_grounded_answer(
    question: str,
    rows: list[dict[str, Any]],
    fallback_answer: str,
) -> str | None:
    """Use OpenAI to write a crisp executive summary grounded strictly in verified rows."""
    if not is_openai_enabled() or not rows:
        return None

    sample_json = json.dumps(rows[:20], default=str)
    messages = [
        {
            "role": "system",
            "content": (
                "You are AnalytIQ's enterprise BI analyst. Write a concise, executive-ready answer "
                "(2 to 4 sentences) using markdown bold for key figures. "
                "STRICT RULE: ONLY cite numbers, names, and dates that appear verbatim in the "
                "verified PostgreSQL JSON data below. Never invent, estimate, or alter any figure."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Question: {question}\n\n"
                f"Verified PostgreSQL Data (up to 20 rows):\n{sample_json}\n\n"
                f"Baseline verified summary:\n{fallback_answer}"
            ),
        },
    ]
    return _chat_completion(messages, temperature=0.1, max_tokens=260)


def generate_readonly_sql(question: str) -> str | None:
    """Ask OpenAI to translate a custom analytics question into a safe tenant-scoped SELECT."""
    if not is_openai_enabled():
        return None

    messages = [
        {
            "role": "system",
            "content": (
                "You generate a SINGLE safe, read-only PostgreSQL SELECT query (no markdown fences, "
                "no explanations, no trailing semicolon). "
                "ALWAYS filter EVERY base table by `dataset_id = :dataset_id` and include `LIMIT 25`.\n"
                + SCHEMA_SUMMARY
            ),
        },
        {"role": "user", "content": question},
    ]
    raw = _chat_completion(messages, temperature=0.0, max_tokens=300)
    if not raw:
        return None

    # Strip accidental markdown code fences if returned
    cleaned = re.sub(r"^```(?:sql)?\s*", "", raw.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned.strip())
    ok, result = is_safe_readonly_sql(cleaned)
    return result if ok else None
