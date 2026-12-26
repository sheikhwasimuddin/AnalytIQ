import math
import uuid
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.analytics import (
    AnalyticsPeriod,
    DimensionBreakdownItem,
    ExpenseCategoryItem,
    FinancialSummaryResponse,
    FinancialTrendPoint,
    InventoryProductRow,
    InventorySummaryResponse,
)
from app.schemas.dataset import PaginatedResponse
from app.services.common import get_dataset_or_404, order_filter_clauses, resolve_date_range


# ---------------------------------------------------------------------------
# Financial Analytics Service
# ---------------------------------------------------------------------------
def get_financial_summary(
    db: Session,
    dataset_id: uuid.UUID,
    start_date: date | None = None,
    end_date: date | None = None,
    region: str | None = None,
) -> FinancialSummaryResponse:
    dataset = get_dataset_or_404(db, dataset_id)
    start_date, end_date = resolve_date_range(dataset, start_date, end_date)
    where_sql, params = order_filter_clauses(dataset_id, start_date, end_date, region)

    monthly_rev_rows = db.execute(
        text(
            f"""
            SELECT
                TO_CHAR(DATE_TRUNC('month', o.order_date), 'YYYY-MM') AS period,
                COALESCE(SUM(o.gross_revenue), 0) AS gross_revenue,
                COALESCE(SUM(o.discount_amount), 0) AS discounts,
                COALESCE(SUM(o.net_revenue), 0) AS net_revenue,
                COALESCE(SUM(o.total_cost), 0) AS cogs
            FROM orders o
            WHERE {where_sql}
            GROUP BY 1
            ORDER BY 1 ASC
            """
        ),
        params,
    ).mappings().all()

    exp_params: dict = {"dataset_id": str(dataset_id)}
    exp_where = "e.dataset_id = :dataset_id"
    if start_date is not None:
        exp_where += " AND e.expense_date >= :start_date"
        exp_params["start_date"] = start_date
    if end_date is not None:
        exp_where += " AND e.expense_date <= :end_date"
        exp_params["end_date"] = end_date

    monthly_exp_rows = db.execute(
        text(
            f"""
            SELECT
                TO_CHAR(DATE_TRUNC('month', e.expense_date), 'YYYY-MM') AS period,
                COALESCE(SUM(e.amount), 0) AS opex
            FROM expenses e
            WHERE {exp_where}
            GROUP BY 1
            ORDER BY 1 ASC
            """
        ),
        exp_params,
    ).mappings().all()
    exp_by_month = {str(r["period"]): float(r["opex"]) for r in monthly_exp_rows}

    monthly_pnl: list[FinancialTrendPoint] = []
    tot_gross = tot_disc = tot_net = tot_cogs = tot_opex = 0.0
    for r in monthly_rev_rows:
        period = str(r["period"])
        gross = float(r["gross_revenue"])
        disc = float(r["discounts"])
        net = float(r["net_revenue"])
        cogs = float(r["cogs"])
        gp = net - cogs
        opex = exp_by_month.get(period, 0.0)
        np_val = gp - opex

        tot_gross += gross
        tot_disc += disc
        tot_net += net
        tot_cogs += cogs
        tot_opex += opex

        monthly_pnl.append(
            FinancialTrendPoint(
                period=period,
                gross_revenue=round(gross, 2),
                discounts=round(disc, 2),
                net_revenue=round(net, 2),
                cogs=round(cogs, 2),
                gross_profit=round(gp, 2),
                operating_expenses=round(opex, 2),
                net_profit=round(np_val, 2),
                gross_margin_pct=round((gp / net) * 100.0, 2) if net else 0.0,
                net_margin_pct=round((np_val / net) * 100.0, 2) if net else 0.0,
            )
        )

    exp_cat_rows = db.execute(
        text(
            f"""
            SELECT
                e.category,
                COALESCE(SUM(e.amount), 0) AS total_amount
            FROM expenses e
            WHERE {exp_where}
            GROUP BY e.category
            ORDER BY total_amount DESC
            """
        ),
        exp_params,
    ).mappings().all()

    exp_total_check = sum(float(r["total_amount"]) for r in exp_cat_rows) or 1.0
    expense_breakdown = [
        ExpenseCategoryItem(
            category=str(r["category"]),
            total_amount=round(float(r["total_amount"]), 2),
            share_pct=round((float(r["total_amount"]) / exp_total_check) * 100.0, 2),
        )
        for r in exp_cat_rows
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
            ORDER BY profit DESC
            """
        ),
        params,
    ).mappings().all()

    cat_total = sum(float(r["revenue"]) for r in cat_rows) or 1.0
    category_profitability = [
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

    gross_profit = tot_net - tot_cogs
    net_profit = gross_profit - tot_opex

    meta = AnalyticsPeriod(
        dataset_id=dataset.id,
        dataset_name=dataset.name,
        is_demo=dataset.is_demo,
        source_type=dataset.source_type.value,
        start_date=start_date,
        end_date=end_date,
    )

    return FinancialSummaryResponse(
        meta=meta,
        gross_revenue=round(tot_gross, 2),
        total_discounts=round(tot_disc, 2),
        net_revenue=round(tot_net, 2),
        cogs=round(tot_cogs, 2),
        gross_profit=round(gross_profit, 2),
        gross_margin_pct=round((gross_profit / tot_net) * 100.0, 2) if tot_net else 0.0,
        operating_expenses=round(tot_opex, 2),
        net_profit=round(net_profit, 2),
        net_margin_pct=round((net_profit / tot_net) * 100.0, 2) if tot_net else 0.0,
        has_expense_data=len(exp_cat_rows) > 0,
        monthly_pnl=monthly_pnl,
        expense_breakdown=expense_breakdown,
        category_profitability=category_profitability,
    )


# ---------------------------------------------------------------------------
# Inventory Intelligence Service
# ---------------------------------------------------------------------------
def _compute_inventory_rows(
    db: Session,
    dataset_id: uuid.UUID,
    category: str | None = None,
) -> tuple[list[InventoryProductRow], date | None]:
    dataset = get_dataset_or_404(db, dataset_id)
    max_date = dataset.date_range_end
    cutoff_90d = max_date - timedelta(days=90) if max_date else None

    params: dict = {"dataset_id": str(dataset_id), "cutoff_90d": cutoff_90d}
    cat_clause = ""
    if category:
        cat_clause = " AND p.category = :category"
        params["category"] = category

    rows = db.execute(
        text(
            f"""
            WITH demand AS (
                SELECT
                    oi.product_id,
                    COALESCE(SUM(oi.quantity), 0)::int AS units_sold_90d
                FROM order_items oi
                JOIN orders o ON o.id = oi.order_id
                WHERE o.dataset_id = :dataset_id
                  AND o.status != 'cancelled'
                  AND (:cutoff_90d IS NULL OR o.order_date >= :cutoff_90d)
                GROUP BY oi.product_id
            )
            SELECT
                p.id AS product_id,
                p.external_product_id,
                p.sku,
                p.product_name,
                p.category,
                p.stock_quantity,
                p.reorder_level,
                p.supplier_lead_days,
                p.unit_cost::float AS unit_cost,
                COALESCE(d.units_sold_90d, 0) AS units_sold_90d
            FROM products p
            LEFT JOIN demand d ON d.product_id = p.id
            WHERE p.dataset_id = :dataset_id {cat_clause}
            ORDER BY p.stock_quantity ASC, p.product_name ASC
            """
        ),
        params,
    ).mappings().all()

    result: list[InventoryProductRow] = []
    for r in rows:
        stock = int(r["stock_quantity"])
        reorder = int(r["reorder_level"])
        lead_days = int(r["supplier_lead_days"])
        unit_cost = float(r["unit_cost"])
        sold_90d = int(r["units_sold_90d"])

        avg_daily = sold_90d / 90.0
        proj_30d = int(round(avg_daily * 30.0))
        days_supply = round(stock / avg_daily, 1) if avg_daily > 0 else None
        annual_sold = sold_90d * (365.0 / 90.0)
        turnover = round(annual_sold / max(1.0, float(stock)), 2) if stock > 0 else 0.0

        if stock <= 0:
            status = "out_of_stock"
        elif stock <= reorder:
            status = "low_stock"
        elif days_supply is not None and days_supply > 180:
            status = "overstock"
        else:
            status = "healthy"

        # Recommended reorder = lead-time demand + 30-day safety buffer - stock on hand
        target_stock = max(reorder * 2, int(round(avg_daily * (lead_days + 30))))
        rec_qty = max(0, target_stock - stock) if status in ("out_of_stock", "low_stock") else 0

        result.append(
            InventoryProductRow(
                product_id=r["product_id"],
                external_product_id=str(r["external_product_id"]),
                sku=r["sku"],
                product_name=str(r["product_name"]),
                category=str(r["category"]),
                stock_quantity=stock,
                reorder_level=reorder,
                supplier_lead_days=lead_days,
                unit_cost=round(unit_cost, 2),
                stock_value=round(stock * unit_cost, 2),
                units_sold_90d=sold_90d,
                avg_daily_demand=round(avg_daily, 2),
                days_of_supply=days_supply,
                inventory_turnover_annualized=turnover,
                stock_status=status,
                recommended_reorder_qty=rec_qty,
                projected_30d_demand=proj_30d,
            )
        )
    return result, max_date


def get_inventory_summary(
    db: Session,
    dataset_id: uuid.UUID,
    category: str | None = None,
) -> InventorySummaryResponse:
    dataset = get_dataset_or_404(db, dataset_id)
    rows, _ = _compute_inventory_rows(db, dataset_id, category)

    total_skus = len(rows)
    total_units = sum(r.stock_quantity for r in rows)
    total_value = round(sum(r.stock_value for r in rows), 2)
    out_cnt = sum(1 for r in rows if r.stock_status == "out_of_stock")
    low_cnt = sum(1 for r in rows if r.stock_status == "low_stock")
    healthy_cnt = sum(1 for r in rows if r.stock_status == "healthy")
    over_cnt = sum(1 for r in rows if r.stock_status == "overstock")
    avg_turnover = (
        round(sum(r.inventory_turnover_annualized for r in rows) / total_skus, 2)
        if total_skus
        else 0.0
    )

    cat_map: dict[str, dict] = {}
    for r in rows:
        entry = cat_map.setdefault(
            r.category,
            {"category": r.category, "skus": 0, "units_on_hand": 0, "stock_value": 0.0, "low_stock_skus": 0},
        )
        entry["skus"] += 1
        entry["units_on_hand"] += r.stock_quantity
        entry["stock_value"] = round(entry["stock_value"] + r.stock_value, 2)
        if r.stock_status in ("low_stock", "out_of_stock"):
            entry["low_stock_skus"] += 1

    alerts = sorted(
        [r for r in rows if r.stock_status in ("out_of_stock", "low_stock")],
        key=lambda x: (0 if x.stock_status == "out_of_stock" else 1, x.days_of_supply or 0),
    )

    meta = AnalyticsPeriod(
        dataset_id=dataset.id,
        dataset_name=dataset.name,
        is_demo=dataset.is_demo,
        source_type=dataset.source_type.value,
        start_date=dataset.date_range_start,
        end_date=dataset.date_range_end,
    )

    return InventorySummaryResponse(
        meta=meta,
        total_skus=total_skus,
        total_units_on_hand=total_units,
        total_inventory_value=total_value,
        low_stock_count=low_cnt,
        out_of_stock_count=out_cnt,
        healthy_stock_count=healthy_cnt,
        overstock_count=over_cnt,
        avg_turnover_annualized=avg_turnover,
        category_inventory=sorted(cat_map.values(), key=lambda x: x["stock_value"], reverse=True),
        low_stock_alerts=alerts,
    )


def list_inventory_products(
    db: Session,
    dataset_id: uuid.UUID,
    category: str | None = None,
    stock_status: str | None = None,
    search: str | None = None,
    sort_by: str = "stock_quantity",
    sort_dir: str = "asc",
    page: int = 1,
    page_size: int = 20,
) -> PaginatedResponse[InventoryProductRow]:
    rows, _ = _compute_inventory_rows(db, dataset_id, category)

    if stock_status:
        rows = [r for r in rows if r.stock_status == stock_status]
    if search:
        q = search.strip().lower()
        rows = [
            r
            for r in rows
            if q in r.product_name.lower()
            or q in (r.sku or "").lower()
            or q in r.external_product_id.lower()
        ]

    allowed = {
        "stock_quantity": lambda r: r.stock_quantity,
        "stock_value": lambda r: r.stock_value,
        "units_sold_90d": lambda r: r.units_sold_90d,
        "inventory_turnover_annualized": lambda r: r.inventory_turnover_annualized,
        "days_of_supply": lambda r: r.days_of_supply if r.days_of_supply is not None else 99999.0,
        "recommended_reorder_qty": lambda r: r.recommended_reorder_qty,
    }
    key_fn = allowed.get(sort_by, allowed["stock_quantity"])
    rows.sort(key=key_fn, reverse=(sort_dir.lower() == "desc"))

    total = len(rows)
    start = (page - 1) * page_size
    return PaginatedResponse(
        items=rows[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )
