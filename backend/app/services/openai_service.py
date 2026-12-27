import json
import re
from typing import Any

import httpx

from app.core.config import get_settings

OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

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


def get_active_llm_provider() -> tuple[str | None, str | None]:
    """Return (provider, model) prioritizing Gemini over OpenAI."""
    settings = get_settings()
    if settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip():
        return "gemini", settings.GEMINI_MODEL
    if settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip():
        return "openai", settings.OPENAI_MODEL
    return None, None


def is_openai_enabled() -> bool:
    """Backward-compatible helper returning True when ANY LLM key is configured."""
    provider, _ = get_active_llm_provider()
    return provider is not None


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


def _call_gemini(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.1,
    max_tokens: int = 350,
) -> tuple[str | None, str | None]:
    settings = get_settings()
    key = (settings.GEMINI_API_KEY or "").strip()
    model = settings.GEMINI_MODEL.strip()
    url = f"{GEMINI_BASE_URL}/{model}:generateContent"
    try:
        resp = httpx.post(
            url,
            headers={
                "x-goog-api-key": key,
                "Content-Type": "application/json",
            },
            json={
                "system_instruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                },
            },
            timeout=20.0,
        )
        if resp.status_code != 200:
            try:
                err = resp.json().get("error", {})
                status = err.get("status") or f"http_{resp.status_code}"
                msg = err.get("message") or "Gemini request failed."
                return None, f"Gemini {resp.status_code} ({status}): {msg}"
            except Exception:
                return None, f"Gemini request failed with HTTP {resp.status_code}."
        data = resp.json()
        candidates = data.get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text_out = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        if text_out:
            return text_out, None
        return None, "Gemini returned an empty response."
    except Exception as exc:
        return None, f"Gemini connection error: {type(exc).__name__}"


def _call_openai(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.1,
    max_tokens: int = 350,
) -> tuple[str | None, str | None]:
    settings = get_settings()
    key = (settings.OPENAI_API_KEY or "").strip()
    try:
        resp = httpx.post(
            OPENAI_CHAT_URL,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.OPENAI_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=20.0,
        )
        if resp.status_code != 200:
            try:
                err = resp.json().get("error", {})
                code = err.get("code") or err.get("type") or f"http_{resp.status_code}"
                msg = err.get("message") or "OpenAI request failed."
                return None, f"OpenAI {resp.status_code} ({code}): {msg}"
            except Exception:
                return None, f"OpenAI request failed with HTTP {resp.status_code}."
        data = resp.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content")
        if isinstance(content, str) and content.strip():
            return content.strip(), None
        return None, "OpenAI returned an empty response."
    except Exception as exc:
        return None, f"OpenAI connection error: {type(exc).__name__}"


def _generate(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.1,
    max_tokens: int = 350,
) -> tuple[str | None, str | None]:
    provider, _ = get_active_llm_provider()
    if provider == "gemini":
        return _call_gemini(system_prompt, user_prompt, temperature, max_tokens)
    if provider == "openai":
        return _call_openai(system_prompt, user_prompt, temperature, max_tokens)
    return None, None


def synthesize_grounded_answer(
    question: str,
    rows: list[dict[str, Any]],
    fallback_answer: str,
) -> tuple[str | None, str | None]:
    """Use Gemini/OpenAI to write a crisp executive summary grounded strictly in verified rows."""
    if not is_openai_enabled() or not rows:
        return None, None

    sample_json = json.dumps(rows[:20], default=str)
    system_prompt = (
        "You are TadbeerIQ's enterprise BI analyst. Write a concise, executive-ready answer "
        "(2 to 4 sentences) using markdown bold for key figures. "
        "STRICT RULE: ONLY cite numbers, names, and dates that appear verbatim in the "
        "verified PostgreSQL JSON data below. Never invent, estimate, or alter any figure."
    )
    user_prompt = (
        f"Question: {question}\n\n"
        f"Verified PostgreSQL Data (up to 20 rows):\n{sample_json}\n\n"
        f"Baseline verified summary:\n{fallback_answer}"
    )
    return _generate(system_prompt, user_prompt, temperature=0.1, max_tokens=260)


def generate_readonly_sql(question: str) -> tuple[str | None, str | None]:
    """Ask Gemini/OpenAI to translate a custom analytics question into a safe tenant-scoped SELECT."""
    if not is_openai_enabled():
        return None, None

    system_prompt = (
        "You generate a SINGLE safe, read-only PostgreSQL SELECT query (no markdown fences, "
        "no explanations, no trailing semicolon). "
        "ALWAYS filter EVERY base table by `dataset_id = :dataset_id` and include `LIMIT 25`.\n"
        + SCHEMA_SUMMARY
    )
    raw, err = _generate(system_prompt, question, temperature=0.0, max_tokens=300)
    if err or not raw:
        return None, err

    cleaned = re.sub(r"^```(?:sql)?\s*", "", raw.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned.strip())
    ok, result = is_safe_readonly_sql(cleaned)
    return (result, None) if ok else (None, f"Blocked unsafe SQL: {result}")
