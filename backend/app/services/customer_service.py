import math
import uuid
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.analytics import (
    AnalyticsPeriod,
    CohortRow,
    CustomerIntelligenceResponse,
    CustomerRFMRow,
    RFMSegmentSummary,
)
from app.schemas.dataset import PaginatedResponse
from app.services.common import get_dataset_or_404, resolve_date_range

CHURN_THRESHOLD_DAYS = 90


def _classify_rfm_segment(r: int, f: int, m: int) -> str:
    if r >= 4 and f >= 4 and m >= 4:
        return "Champions"
    if r >= 3 and f >= 4:
        return "Loyal Customers"
    if r >= 4 and f in (2, 3):
        return "Potential Loyalists"
    if r >= 4 and f == 1:
        return "New Customers"
    if r == 3 and f <= 3:
        return "Promising"
    if r == 2 and f >= 3:
        return "At Risk"
    if r == 1 and f >= 4:
        return "Cannot Lose Them"
    if r <= 2 and f <= 2:
        return "Hibernating"
    return "Needs Attention"


def _compute_rfm_rows(
    db: Session,
    dataset_id: uuid.UUID,
    end_date: date | None,
    region: str | None,
) -> list[dict]:
    params: dict = {"dataset_id": str(dataset_id)}
    extra = ""
    if end_date is not None:
        extra += " AND o.order_date <= :end_date"
        params["end_date"] = end_date
    if region:
        extra += " AND c.region = :region"
        params["region"] = region

    rows = db.execute(
        text(
            f"""
            WITH ref AS (
                SELECT COALESCE(MAX(order_date), CURRENT_DATE) AS max_date
                FROM orders
                WHERE dataset_id = :dataset_id AND status != 'cancelled'
            ),
            cust_agg AS (
                SELECT
                    c.id AS customer_id,
                    c.external_customer_id,
                    c.full_name,
                    c.region,
                    ((SELECT max_date FROM ref) - MAX(o.order_date))::int AS recency_days,
                    COUNT(o.id)::int AS frequency,
                    COALESCE(SUM(o.net_revenue), 0)::float AS monetary,
                    GREATEST(1, (MAX(o.order_date) - MIN(o.order_date))::int) AS lifespan_days
                FROM customers c
                JOIN orders o ON o.customer_id = c.id
                WHERE c.dataset_id = :dataset_id
                  AND o.dataset_id = :dataset_id
                  AND o.status != 'cancelled'
                  {extra}
                GROUP BY c.id, c.external_customer_id, c.full_name, c.region
            ),
            scored AS (
                SELECT
                    *,
                    NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
                    NTILE(5) OVER (ORDER BY frequency ASC, monetary ASC) AS f_score,
                    NTILE(5) OVER (ORDER BY monetary ASC) AS m_score
                FROM cust_agg
            )
            SELECT * FROM scored
            ORDER BY monetary DESC
            """
        ),
        params,
    ).mappings().all()

    enriched: list[dict] = []
    for r in rows:
        r_s = int(r["r_score"])
        f_s = int(r["f_score"])
        m_s = int(r["m_score"])
        recency = int(r["recency_days"])
        freq = int(r["frequency"])
        monetary = float(r["monetary"])

        # Heuristic CLV = AOV * annual purchase frequency * expected remaining retention years
        # Transparently derived from customer's historical spend rate (no fabricated numbers)
        aov = monetary / max(1, freq)
        annual_freq = min(24.0, freq / max(0.25, float(r["lifespan_days"]) / 365.0))
        retention_factor = 0.25 + (r_s / 5.0) * 0.55
        estimated_clv = round(aov * max(1.0, annual_freq) * retention_factor * 2.0, 2)

        # Heuristic recency-based churn risk score (0.0 to 1.0)
        churn_risk = round(min(0.99, max(0.02, (recency / (CHURN_THRESHOLD_DAYS * 1.8)))), 3)
        if freq >= 4 and recency < 45:
            churn_risk = round(churn_risk * 0.65, 3)

        enriched.append(
            {
                "customer_id": r["customer_id"],
                "external_customer_id": str(r["external_customer_id"]),
                "full_name": r["full_name"],
                "region": str(r["region"]),
                "recency_days": recency,
                "frequency": freq,
                "monetary": round(monetary, 2),
                "r_score": r_s,
                "f_score": f_s,
                "m_score": m_s,
                "rfm_code": f"{r_s}{f_s}{m_s}",
                "rfm_segment": _classify_rfm_segment(r_s, f_s, m_s),
                "estimated_clv": estimated_clv,
                "churn_risk_score": churn_risk,
                "is_repeat_customer": freq >= 2,
            }
        )
    return enriched


def _compute_cohorts(
    db: Session,
    dataset_id: uuid.UUID,
    region: str | None = None,
    max_cohorts: int = 12,
) -> list[CohortRow]:
    params: dict = {"dataset_id": str(dataset_id)}
    reg_clause = ""
    if region:
        reg_clause = " AND o.region = :region"
        params["region"] = region

    rows = db.execute(
        text(
            f"""
            WITH first_orders AS (
                SELECT
                    o.customer_id,
                    DATE_TRUNC('month', MIN(o.order_date))::date AS cohort_month
                FROM orders o
                WHERE o.dataset_id = :dataset_id
                  AND o.status != 'cancelled'
                  AND o.customer_id IS NOT NULL
                  {reg_clause}
                GROUP BY o.customer_id
            ),
            activity AS (
                SELECT
                    fo.customer_id,
                    fo.cohort_month,
                    (
                        (EXTRACT(YEAR FROM o.order_date) - EXTRACT(YEAR FROM fo.cohort_month)) * 12
                        + (EXTRACT(MONTH FROM o.order_date) - EXTRACT(MONTH FROM fo.cohort_month))
                    )::int AS month_offset
                FROM first_orders fo
                JOIN orders o ON o.customer_id = fo.customer_id
                WHERE o.dataset_id = :dataset_id
                  AND o.status != 'cancelled'
                GROUP BY fo.customer_id, fo.cohort_month, month_offset
            ),
            cohort_sizes AS (
                SELECT cohort_month, COUNT(DISTINCT customer_id) AS cohort_size
                FROM first_orders
                GROUP BY cohort_month
            )
            SELECT
                TO_CHAR(a.cohort_month, 'YYYY-MM') AS cohort_label,
                cs.cohort_size,
                a.month_offset,
                COUNT(DISTINCT a.customer_id) AS active_users
            FROM activity a
            JOIN cohort_sizes cs ON cs.cohort_month = a.cohort_month
            WHERE a.month_offset BETWEEN 0 AND 11
            GROUP BY a.cohort_month, cs.cohort_size, a.month_offset
            ORDER BY a.cohort_month DESC, a.month_offset ASC
            """
        ),
        params,
    ).mappings().all()

    grouped: dict[str, dict] = {}
    for r in rows:
        label = str(r["cohort_label"])
        if label not in grouped:
            if len(grouped) >= max_cohorts:
                continue
            grouped[label] = {"cohort_size": int(r["cohort_size"]), "retention": {}}
        size = grouped[label]["cohort_size"] or 1
        offset_key = f"M{int(r['month_offset'])}"
        grouped[label]["retention"][offset_key] = round((int(r["active_users"]) / size) * 100.0, 1)

    return [
        CohortRow(
            cohort_month=label,
            cohort_size=val["cohort_size"],
            retention_by_month=val["retention"],
        )
        for label, val in sorted(grouped.items())
    ]


def get_customer_intelligence_summary(
    db: Session,
    dataset_id: uuid.UUID,
    end_date: date | None = None,
    region: str | None = None,
) -> CustomerIntelligenceResponse:
    dataset = get_dataset_or_404(db, dataset_id)
    start_date, resolved_end = resolve_date_range(dataset, None, end_date)
    rfm_rows = _compute_rfm_rows(db, dataset_id, resolved_end, region)

    total_customers = len(rfm_rows)
    active_customers = sum(1 for r in rfm_rows if r["recency_days"] <= CHURN_THRESHOLD_DAYS)
    repeat_customers = sum(1 for r in rfm_rows if r["is_repeat_customer"])
    churned_estimate = total_customers - active_customers

    seg_buckets: dict[str, list[dict]] = {}
    for r in rfm_rows:
        seg_buckets.setdefault(r["rfm_segment"], []).append(r)

    segments = []
    for seg_name, bucket in sorted(seg_buckets.items(), key=lambda x: sum(i["monetary"] for i in x[1]), reverse=True):
        cnt = len(bucket)
        tot_rev = sum(i["monetary"] for i in bucket)
        segments.append(
            RFMSegmentSummary(
                segment=seg_name,
                customers=cnt,
                share_pct=round((cnt / total_customers) * 100.0, 2) if total_customers else 0.0,
                total_revenue=round(tot_rev, 2),
                avg_monetary=round(tot_rev / cnt, 2) if cnt else 0.0,
                avg_frequency=round(sum(i["frequency"] for i in bucket) / cnt, 2) if cnt else 0.0,
                avg_recency_days=round(sum(i["recency_days"] for i in bucket) / cnt, 1) if cnt else 0.0,
                avg_estimated_clv=round(sum(i["estimated_clv"] for i in bucket) / cnt, 2) if cnt else 0.0,
            )
        )

    cohorts = _compute_cohorts(db, dataset_id, region=region)

    meta = AnalyticsPeriod(
        dataset_id=dataset.id,
        dataset_name=dataset.name,
        is_demo=dataset.is_demo,
        source_type=dataset.source_type.value,
        start_date=start_date,
        end_date=resolved_end,
    )

    return CustomerIntelligenceResponse(
        meta=meta,
        total_customers=total_customers,
        active_customers=active_customers,
        repeat_customers=repeat_customers,
        repeat_purchase_rate_pct=round((repeat_customers / total_customers) * 100.0, 2)
        if total_customers
        else 0.0,
        churn_rate_estimate_pct=round((churned_estimate / total_customers) * 100.0, 2)
        if total_customers
        else 0.0,
        churn_definition=f"Customers with no non-cancelled order in the last {CHURN_THRESHOLD_DAYS} days prior to dataset max order date.",
        avg_clv=round(sum(r["estimated_clv"] for r in rfm_rows) / total_customers, 2)
        if total_customers
        else 0.0,
        avg_orders_per_customer=round(sum(r["frequency"] for r in rfm_rows) / total_customers, 2)
        if total_customers
        else 0.0,
        segments=segments,
        cohorts=cohorts,
    )


def list_customer_rfm(
    db: Session,
    dataset_id: uuid.UUID,
    region: str | None = None,
    segment: str | None = None,
    search: str | None = None,
    sort_by: str = "monetary",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[CustomerRFMRow]:
    dataset = get_dataset_or_404(db, dataset_id)
    rows = _compute_rfm_rows(db, dataset_id, dataset.date_range_end, region)

    if segment:
        rows = [r for r in rows if r["rfm_segment"].lower() == segment.strip().lower()]
    if search:
        q = search.strip().lower()
        rows = [
            r
            for r in rows
            if q in (r["external_customer_id"] or "").lower()
            or q in (r["full_name"] or "").lower()
        ]

    allowed = {"monetary", "frequency", "recency_days", "estimated_clv", "churn_risk_score"}
    key = sort_by if sort_by in allowed else "monetary"
    rows.sort(key=lambda r: r[key], reverse=(sort_dir.lower() != "asc"))

    total = len(rows)
    start = (page - 1) * page_size
    page_items = [CustomerRFMRow(**r) for r in rows[start : start + page_size]]

    return PaginatedResponse(
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )
