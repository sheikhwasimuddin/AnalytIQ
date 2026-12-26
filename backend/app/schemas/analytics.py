import uuid
from datetime import date
from typing import Any

from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Shared Metadata
# ---------------------------------------------------------------------------
class AnalyticsPeriod(BaseModel):
    dataset_id: uuid.UUID
    dataset_name: str
    is_demo: bool
    source_type: str
    start_date: date | None
    end_date: date | None
    previous_start_date: date | None = None
    previous_end_date: date | None = None


class KPIMetric(BaseModel):
    current: float
    previous: float
    change_pct: float | None


# ---------------------------------------------------------------------------
# 1. Executive Dashboard
# ---------------------------------------------------------------------------
class ExecutiveTrendPoint(BaseModel):
    period: str
    revenue: float
    profit: float
    cost: float
    orders: int
    customers: int


class DimensionBreakdownItem(BaseModel):
    name: str
    revenue: float
    profit: float
    orders: int
    units_sold: int | None = None
    profit_margin_pct: float
    revenue_share_pct: float


class ExecutiveSummaryResponse(BaseModel):
    meta: AnalyticsPeriod
    total_revenue: KPIMetric
    total_profit: KPIMetric
    total_orders: KPIMetric
    unique_customers: KPIMetric
    average_order_value: KPIMetric
    profit_margin_pct: KPIMetric
    revenue_trend: list[ExecutiveTrendPoint]
    regional_performance: list[DimensionBreakdownItem]
    category_performance: list[DimensionBreakdownItem]


# ---------------------------------------------------------------------------
# 2. Sales Analytics
# ---------------------------------------------------------------------------
class SalesFilterOptionsResponse(BaseModel):
    regions: list[str]
    categories: list[str]
    channels: list[str]
    date_range_start: date | None
    date_range_end: date | None


class ProductPerformanceItem(BaseModel):
    product_id: uuid.UUID
    external_product_id: str
    product_name: str
    category: str
    subcategory: str | None
    units_sold: int
    orders_count: int
    revenue: float
    cost: float
    profit: float
    profit_margin_pct: float


class SalesComparisonPoint(BaseModel):
    period: str
    revenue: float
    profit: float
    orders: int
    growth_pct: float | None


class YearlyComparisonItem(BaseModel):
    year: int
    revenue: float
    profit: float
    orders: int
    customers: int
    profit_margin_pct: float
    yoy_growth_pct: float | None


class SalesOverviewResponse(BaseModel):
    meta: AnalyticsPeriod
    monthly_series: list[SalesComparisonPoint]
    yearly_comparison: list[YearlyComparisonItem]
    regional_breakdown: list[DimensionBreakdownItem]
    channel_breakdown: list[DimensionBreakdownItem]
    top_products: list[ProductPerformanceItem]
    worst_products: list[ProductPerformanceItem]


class OrderTableRow(BaseModel):
    id: uuid.UUID
    external_order_id: str
    order_date: date
    customer_name: str | None
    external_customer_id: str | None
    region: str
    channel: str
    status: str
    net_revenue: float
    total_cost: float
    profit: float
    is_anomaly_flag: bool


# ---------------------------------------------------------------------------
# 3. Customer Intelligence
# ---------------------------------------------------------------------------
class RFMSegmentSummary(BaseModel):
    segment: str
    customers: int
    share_pct: float
    total_revenue: float
    avg_monetary: float
    avg_frequency: float
    avg_recency_days: float
    avg_estimated_clv: float


class CustomerRFMRow(BaseModel):
    customer_id: uuid.UUID
    external_customer_id: str
    full_name: str | None
    region: str
    recency_days: int
    frequency: int
    monetary: float
    r_score: int
    f_score: int
    m_score: int
    rfm_code: str
    rfm_segment: str
    estimated_clv: float
    churn_risk_score: float
    is_repeat_customer: bool


class CohortRow(BaseModel):
    cohort_month: str
    cohort_size: int
    retention_by_month: dict[str, float]


class CustomerIntelligenceResponse(BaseModel):
    meta: AnalyticsPeriod
    total_customers: int
    active_customers: int
    repeat_customers: int
    repeat_purchase_rate_pct: float
    churn_rate_estimate_pct: float
    churn_definition: str
    avg_clv: float
    avg_orders_per_customer: float
    segments: list[RFMSegmentSummary]
    cohorts: list[CohortRow]


# ---------------------------------------------------------------------------
# 4. Financial Analytics
# ---------------------------------------------------------------------------
class FinancialTrendPoint(BaseModel):
    period: str
    gross_revenue: float
    discounts: float
    net_revenue: float
    cogs: float
    gross_profit: float
    operating_expenses: float
    net_profit: float
    gross_margin_pct: float
    net_margin_pct: float


class ExpenseCategoryItem(BaseModel):
    category: str
    total_amount: float
    share_pct: float


class FinancialSummaryResponse(BaseModel):
    meta: AnalyticsPeriod
    gross_revenue: float
    total_discounts: float
    net_revenue: float
    cogs: float
    gross_profit: float
    gross_margin_pct: float
    operating_expenses: float
    net_profit: float
    net_margin_pct: float
    has_expense_data: bool
    monthly_pnl: list[FinancialTrendPoint]
    expense_breakdown: list[ExpenseCategoryItem]
    category_profitability: list[DimensionBreakdownItem]


# ---------------------------------------------------------------------------
# 5. Inventory Intelligence
# ---------------------------------------------------------------------------
class InventoryProductRow(BaseModel):
    product_id: uuid.UUID
    external_product_id: str
    sku: str | None
    product_name: str
    category: str
    stock_quantity: int
    reorder_level: int
    supplier_lead_days: int
    unit_cost: float
    stock_value: float
    units_sold_90d: int
    avg_daily_demand: float
    days_of_supply: float | None
    inventory_turnover_annualized: float
    stock_status: str
    recommended_reorder_qty: int
    projected_30d_demand: int


class InventorySummaryResponse(BaseModel):
    meta: AnalyticsPeriod
    total_skus: int
    total_units_on_hand: int
    total_inventory_value: float
    low_stock_count: int
    out_of_stock_count: int
    healthy_stock_count: int
    overstock_count: int
    avg_turnover_annualized: float
    category_inventory: list[dict[str, Any]]
    low_stock_alerts: list[InventoryProductRow]
