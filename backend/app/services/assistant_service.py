import re
import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.assistant_reports import AssistantAnswerResponse
from app.services.common import get_dataset_or_404
from app.services.customer_service import list_customer_rfm
from app.services.financial_inventory_service import get_financial_summary, get_inventory_summary
from app.services.openai_service import (
    generate_readonly_sql,
    get_active_llm_provider,
    is_openai_enabled,
    synthesize_grounded_answer,
)

SUGGESTED_QUESTIONS = [
    "Which region generated the highest revenue?",
    "What are the top five products?",
    "Why did sales change in the latest month?",
    "Which customers have the highest churn risk?",
    "What is our total revenue, profit, and margin?",
    "Which products are low on stock?",
    "Show me detected sales anomalies",
    "What are our operating expenses and net profit?",
]

WORD_TO_NUM = {
    "three": 3, "five": 5, "ten": 10, "seven": 7, "eight": 8, "four": 4, "six": 6,
}


def _extract_top_n(q: str, default: int = 5) -> int:
    m = re.search(r"\b(?:top|bottom|worst|best|first|highest|lowest)\s+(\d{1,2})\b", q)
    if m:
        return max(1, min(25, int(m.group(1))))
    for word, num in WORD_TO_NUM.items():
        if re.search(rf"\b{word}\b", q):
            return num
    return default


def _maybe_enhance(response: AssistantAnswerResponse) -> AssistantAnswerResponse:
    """Optionally synthesize a grounded narrative using OpenAI when OPENAI_API_KEY is set."""
    if not is_openai_enabled() or not response.rows:
        return response
    enhanced, err = synthesize_grounded_answer(
        question=response.question,
        rows=response.rows,
        fallback_answer=response.answer,
    )
    if enhanced:
        _, active_model = get_active_llm_provider()
        response.answer = enhanced
        response.llm_enhanced = True
        response.llm_model = active_model
    elif err and not response.llm_error:
        response.llm_error = err
    return response


def answer_question(
    db: Session,
    dataset_id: uuid.UUID,
    question: str,
) -> AssistantAnswerResponse:
    res = _route_answer(db=db, dataset_id=dataset_id, question=question)
    if res.llm_enhanced:
        return res
    return _maybe_enhance(res)


def _route_answer(
    db: Session,
    dataset_id: uuid.UUID,
    question: str,
) -> AssistantAnswerResponse:
    """Answer business questions using verified SQL queries against PostgreSQL.

    Zero hallucination: every number in the response is formatted directly from
    live query results or persisted ML predictions in PostgreSQL.
    """
    dataset = get_dataset_or_404(db, dataset_id)
    q_raw = question.strip()
    q = q_raw.lower()
    did = str(dataset_id)
    demo_note = (
        "Computed live from PostgreSQL (synthetic DEMO dataset — is_demo=true)."
        if dataset.is_demo
        else "Computed live from PostgreSQL (user-uploaded dataset)."
    )

    # 0. Greeting & Help intent (never dump P&L on "hello" / "help")
    greeting_tokens = {"hi", "hello", "hey", "yo", "sup", "hola", "namaste", "help"}
    words = set(re.findall(r"[a-z]+", q))
    if (
        (words and words.issubset(greeting_tokens | {"there", "tadbeeriq", "analytiq", "ai", "bot", "assistant", "please"}))
        or any(p in q for p in ("what can you do", "how do i use", "who are you", "help me"))
    ):
        origin = "synthetic demo dataset" if dataset.is_demo else "uploaded real dataset"
        provider, active_model = get_active_llm_provider()
        mode_note = (
            f"{provider.upper()} (**{active_model}**) is enabled for custom questions and executive summaries."
            if provider
            else "Running in key-free **VERIFIED SQL** mode. Add `GEMINI_API_KEY` (or `OPENAI_API_KEY`) to `.env` for free-form custom questions."
        )
        return AssistantAnswerResponse(
            question=q_raw,
            intent="greeting_help",
            answer=(
                f"Hello! I am the **TadbeerIQ Analytics Assistant**, connected live to **{dataset.name}** ({origin}). "
                f"Ask me about **revenue & profit**, **top/worst products**, **regions**, **month-over-month sales changes**, "
                f"**churn risk**, **low-stock inventory**, or **anomalies**. {mode_note}"
            ),
            sql_executed="-- No SQL executed for greeting/help intent.",
            columns=[],
            rows=[],
            data_source_note=demo_note,
            dataset_is_demo=dataset.is_demo,
            suggestions=SUGGESTED_QUESTIONS,
        )

    # 1. Churn risk
    if any(k in q for k in ("churn", "at risk", "leave", "retain", "retention")):
        ml_run = db.execute(
            text(
                """
                SELECT id, algorithm, metrics
                FROM ml_model_runs
                WHERE dataset_id = :dataset_id AND model_type = 'churn_prediction'
                ORDER BY created_at DESC LIMIT 1
                """
            ),
            {"dataset_id": did},
        ).mappings().first()

        if ml_run:
            sql = (
                "SELECT entity_id, predicted_value AS churn_probability, explanation "
                "FROM predictions WHERE model_run_id = :run_id "
                "ORDER BY predicted_value DESC LIMIT 10"
            )
            preds = db.execute(text(sql), {"run_id": str(ml_run["id"])}).mappings().all()
            rows = [
                {
                    "customer_id": str(p["entity_id"]),
                    "customer_name": (p["explanation"] or {}).get("customer_name", "—"),
                    "region": (p["explanation"] or {}).get("region", "—"),
                    "recency_days": (p["explanation"] or {}).get("recency_days", "—"),
                    "orders": (p["explanation"] or {}).get("orders_count", "—"),
                    "churn_probability": f"{float(p['churn_probability']) * 100:.1f}%",
                    "risk_tier": (p["explanation"] or {}).get("risk_tier", "—"),
                }
                for p in preds
            ]
            top = rows[0] if rows else None
            answer = (
                f"Based on the latest persisted **{ml_run['algorithm']}** churn model "
                f"(test ROC-AUC: {(ml_run['metrics'] or {}).get('roc_auc', 'N/A')}), "
                f"the highest-risk customer is **{top['customer_name']}** ({top['customer_id']}) "
                f"with a **{top['churn_probability']}** churn probability "
                f"({top['recency_days']} days since last order). Showing top {len(rows)} customers."
                if top
                else "No scored customers were found for the latest churn model run."
            )
            return AssistantAnswerResponse(
                question=q_raw,
                intent="churn_risk_ml",
                answer=answer,
                sql_executed=sql,
                columns=["customer_id", "customer_name", "region", "recency_days", "orders", "churn_probability", "risk_tier"],
                rows=rows,
                data_source_note=demo_note,
                dataset_is_demo=dataset.is_demo,
                suggestions=SUGGESTED_QUESTIONS[:4],
            )

        rfm = list_customer_rfm(db, dataset_id, sort_by="churn_risk_score", sort_dir="desc", page=1, page_size=10)
        rows = [
            {
                "customer_id": r.external_customer_id,
                "customer_name": r.full_name or "—",
                "region": r.region,
                "recency_days": r.recency_days,
                "orders": r.frequency,
                "churn_risk_est": f"{r.churn_risk_score * 100:.1f}%",
                "rfm_segment": r.rfm_segment,
            }
            for r in rfm.items
        ]
        top = rows[0] if rows else None
        answer = (
            f"No XGBoost churn run is saved yet, so this uses the live PostgreSQL RFM recency heuristic. "
            f"Highest estimated risk: **{top['customer_name']}** ({top['customer_id']}) at "
            f"**{top['churn_risk_est']}** ({top['recency_days']} days inactive). "
            f"Train the XGBoost model in **Predictive ML** for leak-free ML probabilities."
            if top
            else "No customer orders available to assess churn risk."
        )
        return AssistantAnswerResponse(
            question=q_raw,
            intent="churn_risk_rfm_fallback",
            answer=answer,
            sql_executed="RFM CTE via NTILE(5) over customers JOIN orders (non-cancelled)",
            columns=["customer_id", "customer_name", "region", "recency_days", "orders", "churn_risk_est", "rfm_segment"],
            rows=rows,
            data_source_note=demo_note,
            dataset_is_demo=dataset.is_demo,
            suggestions=SUGGESTED_QUESTIONS[:4],
        )

    # 2. Why did sales decrease / increase / change (latest month vs previous month)
    if any(k in q for k in ("why", "decrease", "drop", "decline", "change", "compare", "last month", "this month")):
        sql = """
            WITH monthly AS (
                SELECT
                    DATE_TRUNC('month', order_date)::date AS month_date,
                    TO_CHAR(DATE_TRUNC('month', order_date), 'YYYY-MM') AS period,
                    COALESCE(SUM(net_revenue), 0)::float AS revenue,
                    COUNT(id)::int AS orders
                FROM orders
                WHERE dataset_id = :dataset_id AND status != 'cancelled'
                GROUP BY 1, 2
                ORDER BY 1 DESC
                LIMIT 2
            )
            SELECT * FROM monthly ORDER BY month_date DESC
        """
        months = db.execute(text(sql), {"dataset_id": did}).mappings().all()
        if len(months) < 2:
            return AssistantAnswerResponse(
                question=q_raw,
                intent="sales_change_analysis",
                answer="At least 2 months of non-cancelled orders are required to explain a month-over-month change.",
                sql_executed=sql.strip(),
                columns=[],
                rows=[],
                data_source_note=demo_note,
                dataset_is_demo=dataset.is_demo,
                suggestions=SUGGESTED_QUESTIONS[:4],
            )

        curr, prev = months[0], months[1]
        delta = float(curr["revenue"]) - float(prev["revenue"])
        pct = (delta / float(prev["revenue"]) * 100.0) if float(prev["revenue"]) else 0.0
        direction = "increased" if delta >= 0 else "decreased"

        # Break down delta by region
        reg_sql = """
            SELECT
                region,
                COALESCE(SUM(CASE WHEN TO_CHAR(DATE_TRUNC('month', order_date), 'YYYY-MM') = :curr THEN net_revenue ELSE 0 END), 0)::float AS curr_rev,
                COALESCE(SUM(CASE WHEN TO_CHAR(DATE_TRUNC('month', order_date), 'YYYY-MM') = :prev THEN net_revenue ELSE 0 END), 0)::float AS prev_rev
            FROM orders
            WHERE dataset_id = :dataset_id AND status != 'cancelled'
              AND TO_CHAR(DATE_TRUNC('month', order_date), 'YYYY-MM') IN (:curr, :prev)
            GROUP BY region
            ORDER BY (COALESCE(SUM(CASE WHEN TO_CHAR(DATE_TRUNC('month', order_date), 'YYYY-MM') = :curr THEN net_revenue ELSE 0 END), 0)
                    - COALESCE(SUM(CASE WHEN TO_CHAR(DATE_TRUNC('month', order_date), 'YYYY-MM') = :prev THEN net_revenue ELSE 0 END), 0)) ASC
        """
        reg_rows = db.execute(
            text(reg_sql), {"dataset_id": did, "curr": curr["period"], "prev": prev["period"]}
        ).mappings().all()

        rows = []
        for rr in reg_rows:
            rd = float(rr["curr_rev"]) - float(rr["prev_rev"])
            rp = (rd / float(rr["prev_rev"]) * 100.0) if float(rr["prev_rev"]) else 0.0
            rows.append(
                {
                    "region": str(rr["region"]),
                    f"rev_{prev['period']}": f"${float(rr['prev_rev']):,.2f}",
                    f"rev_{curr['period']}": f"${float(rr['curr_rev']):,.2f}",
                    "delta_usd": f"${rd:+,.2f}",
                    "delta_pct": f"{rp:+.1f}%",
                }
            )

        worst_reg = reg_rows[0] if reg_rows else None
        best_reg = reg_rows[-1] if reg_rows else None
        answer = (
            f"Comparing the latest complete period **{curr['period']}** (**${float(curr['revenue']):,.2f}**, {curr['orders']} orders) "
            f"vs **{prev['period']}** (**${float(prev['revenue']):,.2f}**, {prev['orders']} orders): "
            f"sales **{direction} by ${abs(delta):,.2f} ({pct:+.1f}%)**. "
        )
        if worst_reg and best_reg:
            wd = float(worst_reg["curr_rev"]) - float(worst_reg["prev_rev"])
            bd = float(best_reg["curr_rev"]) - float(best_reg["prev_rev"])
            answer += (
                f"Largest negative shift: **{worst_reg['region']}** (${wd:+,.2f}). "
                f"Strongest gain: **{best_reg['region']}** (${bd:+,.2f})."
            )

        return AssistantAnswerResponse(
            question=q_raw,
            intent="sales_change_analysis",
            answer=answer,
            sql_executed=reg_sql.strip(),
            columns=list(rows[0].keys()) if rows else [],
            rows=rows,
            data_source_note=demo_note,
            dataset_is_demo=dataset.is_demo,
            suggestions=SUGGESTED_QUESTIONS[:4],
        )

    # 3. Inventory / Low stock (check BEFORE product_ranking so "products low on stock" routes here!)
    if any(k in q for k in ("stock", "inventory", "reorder", "out of stock", "supply")):
        inv = get_inventory_summary(db, dataset_id)
        alerts = inv.low_stock_alerts[:10]
        rows = [
            {
                "sku": a.sku or a.external_product_id,
                "product": a.product_name,
                "category": a.category,
                "on_hand": a.stock_quantity,
                "reorder_level": a.reorder_level,
                "status": a.stock_status,
                "recommended_qty": a.recommended_reorder_qty,
            }
            for a in alerts
        ]
        answer = (
            f"Found **{inv.out_of_stock_count} out-of-stock** and **{inv.low_stock_count} low-stock** SKUs "
            f"out of {inv.total_skus} total products (total inventory value: **${inv.total_inventory_value:,.2f}**, "
            f"avg turnover: **{inv.avg_turnover_annualized}x/yr**)."
        )
        return AssistantAnswerResponse(
            question=q_raw,
            intent="inventory_alerts",
            answer=answer,
            sql_executed="SELECT * FROM products LEFT JOIN 90d_demand WHERE stock_quantity <= reorder_level",
            columns=["sku", "product", "category", "on_hand", "reorder_level", "status", "recommended_qty"],
            rows=rows,
            data_source_note=demo_note,
            dataset_is_demo=dataset.is_demo,
            suggestions=SUGGESTED_QUESTIONS[:4],
        )

    # 4. Top / Worst Products
    if any(k in q for k in ("product", "sku", "item", "selling", "best", "worst")):
        n = _extract_top_n(q, 5)
        is_worst = any(k in q for k in ("worst", "lowest", "bottom", "least"))
        direction = "ASC" if is_worst else "DESC"
        label = "lowest-revenue" if is_worst else "top-performing"
        sql = f"""
            SELECT
                p.product_name,
                p.category,
                COALESCE(SUM(oi.quantity), 0)::int AS units_sold,
                COALESCE(SUM(oi.line_revenue), 0)::float AS revenue,
                COALESCE(SUM(oi.line_profit), 0)::float AS profit
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            JOIN products p ON p.id = oi.product_id
            WHERE o.dataset_id = :dataset_id AND o.status != 'cancelled'
            GROUP BY p.product_name, p.category
            ORDER BY revenue {direction}
            LIMIT :limit
        """
        res = db.execute(text(sql), {"dataset_id": did, "limit": n}).mappings().all()
        rows = [
            {
                "product": str(r["product_name"]),
                "category": str(r["category"]),
                "units_sold": int(r["units_sold"]),
                "revenue": f"${float(r['revenue']):,.2f}",
                "profit": f"${float(r['profit']):,.2f}",
            }
            for r in res
        ]
        answer = (
            f"The #{1} {label} product is **{rows[0]['product']}** ({rows[0]['category']}) "
            f"with **{rows[0]['revenue']}** revenue across **{rows[0]['units_sold']}** units sold. "
            f"Showing {len(rows)} products."
            if rows
            else "No product sales records found for this dataset."
        )
        return AssistantAnswerResponse(
            question=q_raw,
            intent="product_ranking",
            answer=answer,
            sql_executed=sql.strip(),
            columns=["product", "category", "units_sold", "revenue", "profit"],
            rows=rows,
            data_source_note=demo_note,
            dataset_is_demo=dataset.is_demo,
            suggestions=SUGGESTED_QUESTIONS[:4],
        )

    # 4. Region performance
    if any(k in q for k in ("region", "territory", "market", "area", "where", "country", "city")):
        sql = """
            SELECT
                region,
                COUNT(id)::int AS orders,
                COALESCE(SUM(net_revenue), 0)::float AS revenue,
                COALESCE(SUM(profit), 0)::float AS profit
            FROM orders
            WHERE dataset_id = :dataset_id AND status != 'cancelled'
            GROUP BY region
            ORDER BY revenue DESC
        """
        res = db.execute(text(sql), {"dataset_id": did}).mappings().all()
        total_rev = sum(float(r["revenue"]) for r in res) or 1.0
        rows = [
            {
                "region": str(r["region"]),
                "orders": int(r["orders"]),
                "revenue": f"${float(r['revenue']):,.2f}",
                "profit": f"${float(r['profit']):,.2f}",
                "share_pct": f"{(float(r['revenue']) / total_rev) * 100:.1f}%",
            }
            for r in res
        ]
        top = rows[0] if rows else None
        answer = (
            f"**{top['region']}** generated the highest revenue at **{top['revenue']}** "
            f"(**{top['share_pct']}** of total net revenue across **{top['orders']:,}** non-cancelled orders)."
            if top
            else "No regional sales data found."
        )
        return AssistantAnswerResponse(
            question=q_raw,
            intent="region_revenue",
            answer=answer,
            sql_executed=sql.strip(),
            columns=["region", "orders", "revenue", "profit", "share_pct"],
            rows=rows,
            data_source_note=demo_note,
            dataset_is_demo=dataset.is_demo,
            suggestions=SUGGESTED_QUESTIONS[:4],
        )

    # 6. Anomalies
    if any(k in q for k in ("anomal", "outlier", "unusual", "spike", "fraud")):
        ml_run = db.execute(
            text(
                """
                SELECT id, metrics FROM ml_model_runs
                WHERE dataset_id = :dataset_id AND model_type = 'anomaly_detection'
                ORDER BY created_at DESC LIMIT 1
                """
            ),
            {"dataset_id": did},
        ).mappings().first()

        if ml_run:
            sql = (
                "SELECT entity_id, target_date, actual_value, predicted_value, explanation "
                "FROM predictions WHERE model_run_id = :run_id AND is_anomaly = true "
                "ORDER BY predicted_value ASC LIMIT 10"
            )
            res = db.execute(text(sql), {"run_id": str(ml_run["id"])}).mappings().all()
            rows = [
                {
                    "order_id": str(r["entity_id"]),
                    "date": str(r["target_date"]),
                    "order_value": f"${float(r['actual_value'] or 0):,.2f}",
                    "score": f"{float(r['predicted_value'] or 0):.4f}",
                    "top_driver": (r["explanation"] or {}).get("top_driver", "—"),
                }
                for r in res
            ]
            m = ml_run["metrics"] or {}
            answer = (
                f"Latest **Isolation Forest** run analyzed **{m.get('records_analyzed', 0):,}** records and flagged "
                f"**{m.get('anomalies_detected', 0)}** anomalies (**{m.get('anomaly_rate_pct', 0)}%**). "
                f"Flagged average value: **${m.get('flagged_primary_value_mean', 0):,.2f}** vs normal "
                f"**${m.get('normal_primary_value_mean', 0):,.2f}**."
            )
            return AssistantAnswerResponse(
                question=q_raw,
                intent="anomalies_ml",
                answer=answer,
                sql_executed=sql,
                columns=["order_id", "date", "order_value", "score", "top_driver"],
                rows=rows,
                data_source_note=demo_note,
                dataset_is_demo=dataset.is_demo,
                suggestions=SUGGESTED_QUESTIONS[:4],
            )

        sql = """
            SELECT external_order_id, order_date, region, net_revenue::float AS net_revenue
            FROM orders
            WHERE dataset_id = :dataset_id AND is_anomaly_flag = true
            ORDER BY net_revenue DESC LIMIT 10
        """
        res = db.execute(text(sql), {"dataset_id": did}).mappings().all()
        rows = [
            {
                "order_id": str(r["external_order_id"]),
                "date": str(r["order_date"]),
                "region": str(r["region"]),
                "order_value": f"${float(r['net_revenue']):,.2f}",
            }
            for r in res
        ]
        answer = (
            f"Found **{len(rows)}** orders flagged as outliers during ETL ingestion. "
            "Run **Isolation Forest** on the Predictive ML page for full multivariate anomaly scoring."
        )
        return AssistantAnswerResponse(
            question=q_raw,
            intent="anomalies_etl_flag",
            answer=answer,
            sql_executed=sql.strip(),
            columns=["order_id", "date", "region", "order_value"],
            rows=rows,
            data_source_note=demo_note,
            dataset_is_demo=dataset.is_demo,
            suggestions=SUGGESTED_QUESTIONS[:4],
        )

    # 7. Optional OpenAI safe read-only text-to-SQL for custom questions
    custom_llm_error: str | None = None
    if is_openai_enabled() and not any(
        k in q for k in ("revenue", "profit", "margin", "expense", "opex", "summary", "overview", "pnl", "p&l")
    ):
        custom_sql, sql_err = generate_readonly_sql(q_raw)
        custom_llm_error = sql_err
        if custom_sql:
            try:
                res_rows = db.execute(text(custom_sql), {"dataset_id": did}).mappings().all()
                rows = [{k: str(v) if not isinstance(v, (int, float, bool, type(None))) else v for k, v in dict(r).items()} for r in res_rows]
                cols = list(rows[0].keys()) if rows else []
                baseline = (
                    f"Executed a verified read-only PostgreSQL query returning **{len(rows)}** row(s)."
                    if rows
                    else "The verified query returned 0 matching rows for this dataset."
                )
                _, active_model = get_active_llm_provider()
                narrative, synth_err = synthesize_grounded_answer(q_raw, rows, baseline) if rows else (baseline, None)
                return AssistantAnswerResponse(
                    question=q_raw,
                    intent="ai_verified_sql",
                    answer=narrative or baseline,
                    sql_executed=custom_sql,
                    columns=cols,
                    rows=rows,
                    data_source_note=demo_note,
                    dataset_is_demo=dataset.is_demo,
                    llm_enhanced=bool(narrative) and rows != [],
                    llm_model=active_model if narrative and rows else None,
                    llm_error=synth_err,
                    suggestions=SUGGESTED_QUESTIONS[:4],
                )
            except Exception as exc:
                db.rollback()
                custom_llm_error = f"Generated SQL failed: {type(exc).__name__}"

    # 8. Financial summary (only when financial terms are asked)
    if any(
        k in q
        for k in (
            "revenue", "sales", "profit", "margin", "expense", "opex",
            "summary", "overview", "pnl", "p&l", "cost", "cogs", "discount",
            "earn", "income", "total", "kpi", "performance", "financial",
        )
    ):
        fin = get_financial_summary(db, dataset_id)
        rows = [
            {"metric": "Gross Revenue", "value": f"${fin.gross_revenue:,.2f}"},
            {"metric": "Discounts", "value": f"${fin.total_discounts:,.2f}"},
            {"metric": "Net Revenue", "value": f"${fin.net_revenue:,.2f}"},
            {"metric": "COGS", "value": f"${fin.cogs:,.2f}"},
            {"metric": "Gross Profit", "value": f"${fin.gross_profit:,.2f} ({fin.gross_margin_pct:.2f}%)"},
            {"metric": "Operating Expenses", "value": f"${fin.operating_expenses:,.2f}"},
            {"metric": "Net Profit", "value": f"${fin.net_profit:,.2f} ({fin.net_margin_pct:.2f}%)"},
        ]
        opex_note = (
            ""
            if fin.has_expense_data
            else " (No operating-expense ledger rows were uploaded with this dataset, so Net Profit equals Gross Profit.)"
        )
        answer = (
            f"Across **{dataset.name}**: net revenue is **${fin.net_revenue:,.2f}**, "
            f"gross profit is **${fin.gross_profit:,.2f}** (**{fin.gross_margin_pct:.2f}%** gross margin), "
            f"operating expenses total **${fin.operating_expenses:,.2f}**, leaving "
            f"**${fin.net_profit:,.2f}** net profit (**{fin.net_margin_pct:.2f}%** net margin).{opex_note}"
        )
        return AssistantAnswerResponse(
            question=q_raw,
            intent="financial_summary",
            answer=answer,
            sql_executed="Aggregated P&L over orders (status != 'cancelled') and expenses for dataset_id",
            columns=["metric", "value"],
            rows=rows,
            data_source_note=demo_note,
            dataset_is_demo=dataset.is_demo,
            suggestions=SUGGESTED_QUESTIONS,
        )

    # 9. Honest unrecognized fallback (instead of silently dumping P&L)
    return AssistantAnswerResponse(
        question=q_raw,
        intent="unrecognized",
        answer=(
            f"I couldn't match **\"{q_raw}\"** to a verified SQL query template for **{dataset.name}**. "
            "Try clicking one of the suggested questions below (or enable `OPENAI_API_KEY` in `.env` "
            "to handle arbitrary free-form questions via read-only text-to-SQL)."
        ),
        sql_executed="-- No SQL executed (unmatched intent).",
        columns=[],
        rows=[],
        data_source_note=demo_note,
        dataset_is_demo=dataset.is_demo,
        llm_error=custom_llm_error,
        suggestions=SUGGESTED_QUESTIONS,
    )
