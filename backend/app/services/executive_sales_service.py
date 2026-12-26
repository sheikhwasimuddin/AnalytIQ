import math
import uuid
from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.analytics import (
    AnalyticsPeriod,
    DimensionBreakdownItem,
    ExecutiveSummaryResponse,
    ExecutiveTrendPoint,
    KPIMetric,
    OrderTableRow,
    ProductPerformanceItem,
    SalesComparisonPoint,
    SalesFilterOptionsResponse,
    SalesOverviewResponse,
    YearlyComparisonItem,
)
from app.schemas.dataset import PaginatedResponse
from app.services.common import (
    get_dataset_or_404,
    order_filter_clauses,
    pct_change,
    previous_period,
    resolve_date_range,
)


def _fetch_order_kpis(
    db: Session,
    dataset_id: uuid.UUID,
    start_date: date | None,
    end_date: date | None,
    region: str | None,
) -> dict[str, float]:
    where_sql, params = order_filter_clauses(dataset_id, start_date, end_date, region)
    row = db.execute(
        text(
            f"""
            SELECT
                COALESCE(SUM(o.net_revenue), 0) AS revenue,
                COALESCE(SUM(o.profit), 0) AS profit,
                COUNT(o.id) AS orders,
                COUNT(DISTINCT o.customer_id) AS customers
            FROM orders o
            WHERE {where_sql}
            """
        ),
        params,
    ).mappings().one()

    revenue = float(row["revenue"])
    profit = float(row["profit"])
    orders = int(row["orders"])
    customers = int(row["customers"])
    aov = revenue / orders if orders else 0.0
    margin = (profit / revenue) * 100.0 if revenue else 0.0
    return {
        "revenue": round(revenue, 2),
        "profit": round(profit, 2),
        "orders": float(orders),
        "customers": float(customers),
        "aov": round(aov, 2),
        "margin": round(margin, 2),
    }


def _build_kpi(curr: float, prev: float) -> KPIMetric:
    return KPIMetric(current=curr, previous=prev, change_pct=pct_change(curr, prev))


def get_executive_summary(
    db: Session,
    dataset_id: uuid.UUID,
    start_date: date | None = None,
    end_date: date | None = None,
    region: str | None = None,
    granularity: str = "month",
) -> ExecutiveSummaryResponse:
    dataset = get_dataset_or_404(db, dataset_id)
    start_date, end_date = resolve_date_range(dataset, start_date, end_date)

    prev_start: date | None = None
    prev_end: date | None = None
    if start_date and end_date:
        prev_start, prev_end = previous_period(start_date, end_date)

    curr_kpi = _fetch_order_kpis(db, dataset_id, start_date, end_date, region)
    prev_kpi = (
        _fetch_order_kpis(db, dataset_id, prev_start, prev_end, region)
        if prev_start and prev_end
        else {"revenue": 0.0, "profit": 0.0, "orders": 0.0, "customers": 0.0, "aov": 0.0, "margin": 0.0}
    )

    trunc_unit = granularity if granularity in ("day", "week", "month", "quarter", "year") else "month"
    fmt = "YYYY-MM-DD" if trunc_unit in ("day", "week") else "YYYY-MM"
    where_sql, params = order_filter_clauses(dataset_id, start_date, end_date, region)

    trend_rows = db.execute(
        text(
            f"""
            SELECT
                TO_CHAR(DATE_TRUNC('{trunc_unit}', o.order_date), '{fmt}') AS period,
                COALESCE(SUM(o.net_revenue), 0) AS revenue,
                COALESCE(SUM(o.profit), 0) AS profit,
                COALESCE(SUM(o.total_cost), 0) AS cost,
                COUNT(o.id) AS orders,
                COUNT(DISTINCT o.customer_id) AS customers
            FROM orders o
            WHERE {where_sql}
            GROUP BY 1
            ORDER BY 1 ASC
            """
        ),
        params,
    ).mappings().all()

    revenue_trend = [
        ExecutiveTrendPoint(
            period=str(r["period"]),
            revenue=round(float(r["revenue"]), 2),
            profit=round(float(r["profit"]), 2),
            cost=round(float(r["cost"]), 2),
            orders=int(r["orders"]),
            customers=int(r["customers"]),
        )
        for r in trend_rows
    ]

    total_rev = curr_kpi["revenue"] or 1.0

    reg_rows = db.execute(
        text(
            f"""
            SELECT
                o.region AS name,
                COALESCE(SUM(o.net_revenue), 0) AS revenue,
                COALESCE(SUM(o.profit), 0) AS profit,
                COUNT(o.id) AS orders
            FROM orders o
            WHERE {where_sql}
            GROUP BY o.region
            ORDER BY revenue DESC
            """
        ),
        params,
    ).mappings().all()

    regional_performance = [
        DimensionBreakdownItem(
            name=str(r["name"]),
            revenue=round(float(r["revenue"]), 2),
            profit=round(float(r["profit"]), 2),
            orders=int(r["orders"]),
            profit_margin_pct=round((float(r["profit"]) / float(r["revenue"])) * 100.0, 2)
            if float(r["revenue"])
            else 0.0,
            revenue_share_pct=round((float(r["revenue"]) / total_rev) * 100.0, 2),
        )
        for r in reg_rows
    ]

    cat_rows = db.execute(
        text(
            f"""
            SELECT
                COALESCE(p.category, 'Uncategorized') AS name,
                COALESCE(SUM(oi.line_revenue), 0) AS revenue,
                COALESCE(SUM(oi.line_profit), 0) AS profit,
                COUNT(DISTINCT o.id) AS orders,
                COALESCE(SUM(oi.quantity), 0) AS units_sold
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            LEFT JOIN products p ON p.id = oi.product_id
            WHERE {where_sql}
            GROUP BY 1
            ORDER BY revenue DESC
            """
        ),
        params,
    ).mappings().all()

    cat_total = sum(float(r["revenue"]) for r in cat_rows) or 1.0
    category_performance = [
        DimensionBreakdownItem(
            name=str(r["name"]),
            revenue=round(float(r["revenue"]), 2),
            profit=round(float(r["profit"]), 2),
            orders=int(r["orders"]),
            units_sold=int(r["units_sold"]),
            profit_margin_pct=round((float(r["profit"]) / float(r["revenue"])) * 100.0, 2)
            if float(r["revenue"])
            else 0.0,
            revenue_share_pct=round((float(r["revenue"]) / cat_total) * 100.0, 2),
        )
        for r in cat_rows
    ]

    meta = AnalyticsPeriod(
        dataset_id=dataset.id,
        dataset_name=dataset.name,
        is_demo=dataset.is_demo,
        source_type=dataset.source_type.value,
        start_date=start_date,
        end_date=end_date,
        previous_start_date=prev_start,
        previous_end_date=prev_end,
    )

    return ExecutiveSummaryResponse(
        meta=meta,
        total_revenue=_build_kpi(curr_kpi["revenue"], prev_kpi["revenue"]),
        total_profit=_build_kpi(curr_kpi["profit"], prev_kpi["profit"]),
        total_orders=_build_kpi(curr_kpi["orders"], prev_kpi["orders"]),
        unique_customers=_build_kpi(curr_kpi["customers"], prev_kpi["customers"]),
        average_order_value=_build_kpi(curr_kpi["aov"], prev_kpi["aov"]),
        profit_margin_pct=_build_kpi(curr_kpi["margin"], prev_kpi["margin"]),
        revenue_trend=revenue_trend,
        regional_performance=regional_performance,
        category_performance=category_performance,
    )


def get_sales_filter_options(db: Session, dataset_id: uuid.UUID) -> SalesFilterOptionsResponse:
    dataset = get_dataset_or_404(db, dataset_id)
    did = {"dataset_id": str(dataset_id)}

    regions = [
        r[0]
        for r in db.execute(
            text("SELECT DISTINCT region FROM orders WHERE dataset_id = :dataset_id ORDER BY 1"), did
        ).all()
    ]
    categories = [
        r[0]
        for r in db.execute(
            text("SELECT DISTINCT category FROM products WHERE dataset_id = :dataset_id ORDER BY 1"), did
        ).all()
    ]
    channels = [
        r[0]
        for r in db.execute(
            text("SELECT DISTINCT channel FROM orders WHERE dataset_id = :dataset_id ORDER BY 1"), did
        ).all()
    ]

    return SalesFilterOptionsResponse(
        regions=regions,
        categories=categories,
        channels=channels,
        date_range_start=dataset.date_range_start,
        date_range_end=dataset.date_range_end,
    )


def get_sales_overview(
    db: Session,
    dataset_id: uuid.UUID,
    start_date: date | None = None,
    end_date: date | None = None,
    region: str | None = None,
    category: str | None = None,
    top_n: int = 10,
) -> SalesOverviewResponse:
    dataset = get_dataset_or_404(db, dataset_id)
    start_date, end_date = resolve_date_range(dataset, start_date, end_date)
    where_sql, params = order_filter_clauses(dataset_id, start_date, end_date, region)

    cat_clause = ""
    if category:
        cat_clause = " AND p.category = :category"
        params["category"] = category

    # Monthly series with MoM growth via LAG window function
    monthly_rows = db.execute(
        text(
            f"""
            WITH monthly AS (
                SELECT
                    TO_CHAR(DATE_TRUNC('month', o.order_date), 'YYYY-MM') AS period,
                    COALESCE(SUM(oi.line_revenue), 0) AS revenue,
                    COALESCE(SUM(oi.line_profit), 0) AS profit,
                    COUNT(DISTINCT o.id) AS orders
                FROM order_items oi
                JOIN orders o ON o.id = oi.order_id
                LEFT JOIN products p ON p.id = oi.product_id
                WHERE {where_sql} {cat_clause}
                GROUP BY 1
            )
            SELECT
                period,
                revenue,
                profit,
                orders,
                LAG(revenue) OVER (ORDER BY period) AS prev_revenue
            FROM monthly
            ORDER BY period ASC
            """
        ),
        params,
    ).mappings().all()

    monthly_series = [
        SalesComparisonPoint(
            period=str(r["period"]),
            revenue=round(float(r["revenue"]), 2),
            profit=round(float(r["profit"]), 2),
            orders=int(r["orders"]),
            growth_pct=pct_change(float(r["revenue"]), float(r["prev_revenue"]))
            if r["prev_revenue"] is not None
            else None,
        )
        for r in monthly_rows
    ]

    # Yearly comparison with YoY growth
    yearly_rows = db.execute(
        text(
            f"""
            WITH yearly AS (
                SELECT
                    EXTRACT(YEAR FROM o.order_date)::int AS year,
                    COALESCE(SUM(oi.line_revenue), 0) AS revenue,
                    COALESCE(SUM(oi.line_profit), 0) AS profit,
                    COUNT(DISTINCT o.id) AS orders,
                    COUNT(DISTINCT o.customer_id) AS customers
                FROM order_items oi
                JOIN orders o ON o.id = oi.order_id
                LEFT JOIN products p ON p.id = oi.product_id
                WHERE {where_sql} {cat_clause}
                GROUP BY 1
            )
            SELECT
                year, revenue, profit, orders, customers,
                LAG(revenue) OVER (ORDER BY year) AS prev_revenue
            FROM yearly
            ORDER BY year ASC
            """
        ),
        params,
    ).mappings().all()

    yearly_comparison = [
        YearlyComparisonItem(
            year=int(r["year"]),
            revenue=round(float(r["revenue"]), 2),
            profit=round(float(r["profit"]), 2),
            orders=int(r["orders"]),
            customers=int(r["customers"]),
            profit_margin_pct=round((float(r["profit"]) / float(r["revenue"])) * 100.0, 2)
            if float(r["revenue"])
            else 0.0,
            yoy_growth_pct=pct_change(float(r["revenue"]), float(r["prev_revenue"]))
            if r["prev_revenue"] is not None
            else None,
        )
        for r in yearly_rows
    ]

    # Regional breakdown
    reg_rows = db.execute(
        text(
            f"""
            SELECT
                o.region AS name,
                COALESCE(SUM(oi.line_revenue), 0) AS revenue,
                COALESCE(SUM(oi.line_profit), 0) AS profit,
                COUNT(DISTINCT o.id) AS orders,
                COALESCE(SUM(oi.quantity), 0) AS units_sold
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            LEFT JOIN products p ON p.id = oi.product_id
            WHERE {where_sql} {cat_clause}
            GROUP BY o.region
            ORDER BY revenue DESC
            """
        ),
        params,
    ).mappings().all()
    reg_total = sum(float(r["revenue"]) for r in reg_rows) or 1.0
    regional_breakdown = [
        DimensionBreakdownItem(
            name=str(r["name"]),
            revenue=round(float(r["revenue"]), 2),
            profit=round(float(r["profit"]), 2),
            orders=int(r["orders"]),
            units_sold=int(r["units_sold"]),
            profit_margin_pct=round((float(r["profit"]) / float(r["revenue"])) * 100.0, 2)
            if float(r["revenue"])
            else 0.0,
            revenue_share_pct=round((float(r["revenue"]) / reg_total) * 100.0, 2),
        )
        for r in reg_rows
    ]

    # Channel breakdown
    ch_rows = db.execute(
        text(
            f"""
            SELECT
                o.channel AS name,
                COALESCE(SUM(oi.line_revenue), 0) AS revenue,
                COALESCE(SUM(oi.line_profit), 0) AS profit,
                COUNT(DISTINCT o.id) AS orders,
                COALESCE(SUM(oi.quantity), 0) AS units_sold
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            LEFT JOIN products p ON p.id = oi.product_id
            WHERE {where_sql} {cat_clause}
            GROUP BY o.channel
            ORDER BY revenue DESC
            """
        ),
        params,
    ).mappings().all()
    ch_total = sum(float(r["revenue"]) for r in ch_rows) or 1.0
    channel_breakdown = [
        DimensionBreakdownItem(
            name=str(r["name"]),
            revenue=round(float(r["revenue"]), 2),
            profit=round(float(r["profit"]), 2),
            orders=int(r["orders"]),
            units_sold=int(r["units_sold"]),
            profit_margin_pct=round((float(r["profit"]) / float(r["revenue"])) * 100.0, 2)
            if float(r["revenue"])
            else 0.0,
            revenue_share_pct=round((float(r["revenue"]) / ch_total) * 100.0, 2),
        )
        for r in ch_rows
    ]

    def _query_products(order_dir: str) -> list[ProductPerformanceItem]:
        p_params = dict(params, top_n=top_n)
        rows = db.execute(
            text(
                f"""
                SELECT
                    p.id AS product_id,
                    p.external_product_id,
                    p.product_name,
                    p.category,
                    p.subcategory,
                    COALESCE(SUM(oi.quantity), 0) AS units_sold,
                    COUNT(DISTINCT o.id) AS orders_count,
                    COALESCE(SUM(oi.line_revenue), 0) AS revenue,
                    COALESCE(SUM(oi.line_cost), 0) AS cost,
                    COALESCE(SUM(oi.line_profit), 0) AS profit
                FROM order_items oi
                JOIN orders o ON o.id = oi.order_id
                JOIN products p ON p.id = oi.product_id
                WHERE {where_sql} {cat_clause}
                GROUP BY p.id, p.external_product_id, p.product_name, p.category, p.subcategory
                ORDER BY revenue {order_dir}
                LIMIT :top_n
                """
            ),
            p_params,
        ).mappings().all()
        return [
            ProductPerformanceItem(
                product_id=r["product_id"],
                external_product_id=str(r["external_product_id"]),
                product_name=str(r["product_name"]),
                category=str(r["category"]),
                subcategory=r["subcategory"],
                units_sold=int(r["units_sold"]),
                orders_count=int(r["orders_count"]),
                revenue=round(float(r["revenue"]), 2),
                cost=round(float(r["cost"]), 2),
                profit=round(float(r["profit"]), 2),
                profit_margin_pct=round((float(r["profit"]) / float(r["revenue"])) * 100.0, 2)
                if float(r["revenue"])
                else 0.0,
            )
            for r in rows
        ]

    meta = AnalyticsPeriod(
        dataset_id=dataset.id,
        dataset_name=dataset.name,
        is_demo=dataset.is_demo,
        source_type=dataset.source_type.value,
        start_date=start_date,
        end_date=end_date,
    )

    return SalesOverviewResponse(
        meta=meta,
        monthly_series=monthly_series,
        yearly_comparison=yearly_comparison,
        regional_breakdown=regional_breakdown,
        channel_breakdown=channel_breakdown,
        top_products=_query_products("DESC"),
        worst_products=_query_products("ASC"),
    )


def list_sales_orders(
    db: Session,
    dataset_id: uuid.UUID,
    start_date: date | None = None,
    end_date: date | None = None,
    region: str | None = None,
    status: str | None = None,
    search: str | None = None,
    sort_by: str = "order_date",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[OrderTableRow]:
    dataset = get_dataset_or_404(db, dataset_id)
    start_date, end_date = resolve_date_range(dataset, start_date, end_date)
    where_sql, params = order_filter_clauses(
        dataset_id, start_date, end_date, region, exclude_cancelled=False
    )

    if status:
        where_sql += " AND o.status = :status"
        params["status"] = status
    if search:
        where_sql += " AND (o.external_order_id ILIKE :search OR COALESCE(c.full_name, '') ILIKE :search)"
        params["search"] = f"%{search.strip()}%"

    allowed_sort = {
        "order_date": "o.order_date",
        "net_revenue": "o.net_revenue",
        "profit": "o.profit",
        "region": "o.region",
        "status": "o.status",
    }
    sort_col = allowed_sort.get(sort_by, "o.order_date")
    order_dir = "ASC" if sort_dir.lower() == "asc" else "DESC"

    total = int(
        db.execute(
            text(
                f"""
                SELECT COUNT(o.id)
                FROM orders o
                LEFT JOIN customers c ON c.id = o.customer_id
                WHERE {where_sql}
                """
            ),
            params,
        ).scalar()
        or 0
    )

    params.update({"limit": page_size, "offset": (page - 1) * page_size})
    rows = db.execute(
        text(
            f"""
            SELECT
                o.id,
                o.external_order_id,
                o.order_date,
                c.full_name AS customer_name,
                c.external_customer_id,
                o.region,
                o.channel,
                o.status::text AS status,
                o.net_revenue,
                o.total_cost,
                o.profit,
                o.is_anomaly_flag
            FROM orders o
            LEFT JOIN customers c ON c.id = o.customer_id
            WHERE {where_sql}
            ORDER BY {sort_col} {order_dir}, o.external_order_id DESC
            LIMIT :limit OFFSET :offset
            """
        ),
        params,
    ).mappings().all()

    items = [
        OrderTableRow(
            id=r["id"],
            external_order_id=str(r["external_order_id"]),
            order_date=r["order_date"],
            customer_name=r["customer_name"],
            external_customer_id=r["external_customer_id"],
            region=str(r["region"]),
            channel=str(r["channel"]),
            status=str(r["status"]),
            net_revenue=round(float(r["net_revenue"]), 2),
            total_cost=round(float(r["total_cost"]), 2),
            profit=round(float(r["profit"]), 2),
            is_anomaly_flag=bool(r["is_anomaly_flag"]),
        )
        for r in rows
    ]

    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )
