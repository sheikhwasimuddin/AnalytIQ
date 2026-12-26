export type UserRole = "admin" | "analyst" | "viewer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface Dataset {
  id: string;
  name: string;
  description: string | null;
  source_type: "synthetic_demo" | "generic_retail" | "olist" | "rossmann";
  is_demo: boolean;
  original_filename: string | null;
  file_format: string | null;
  row_count: number;
  date_range_start: string | null;
  date_range_end: string | null;
  detected_columns: string[];
  metadata_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface DataQualityLog {
  id: string;
  severity: "info" | "warning" | "error";
  rule_name: string;
  column_name: string | null;
  affected_rows: number;
  message: string;
  sample_values: unknown[];
  created_at: string;
}

export interface ETLJob {
  id: string;
  dataset_id: string;
  status: "pending" | "running" | "completed" | "completed_with_warnings" | "failed";
  stage: string;
  rows_extracted: number;
  rows_valid: number;
  rows_loaded: number;
  rows_dropped: number;
  duplicates_removed: number;
  missing_imputed: number;
  duration_ms: number | null;
  error_message: string | null;
  quality_report: Record<string, unknown>;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  quality_logs?: DataQualityLog[];
}

export interface AnalyticsPeriod {
  dataset_id: string;
  dataset_name: string;
  is_demo: boolean;
  source_type: string;
  start_date: string | null;
  end_date: string | null;
  previous_start_date?: string | null;
  previous_end_date?: string | null;
}

export interface KPIMetric {
  current: number;
  previous: number;
  change_pct: number | null;
}

export interface DimensionBreakdownItem {
  name: string;
  revenue: number;
  profit: number;
  orders: number;
  units_sold?: number | null;
  profit_margin_pct: number;
  revenue_share_pct: number;
}

export interface ExecutiveSummary {
  meta: AnalyticsPeriod;
  total_revenue: KPIMetric;
  total_profit: KPIMetric;
  total_orders: KPIMetric;
  unique_customers: KPIMetric;
  average_order_value: KPIMetric;
  profit_margin_pct: KPIMetric;
  revenue_trend: {
    period: string;
    revenue: number;
    profit: number;
    cost: number;
    orders: number;
    customers: number;
  }[];
  regional_performance: DimensionBreakdownItem[];
  category_performance: DimensionBreakdownItem[];
}

export interface SalesFilters {
  regions: string[];
  categories: string[];
  channels: string[];
  date_range_start: string | null;
  date_range_end: string | null;
}

export interface ProductPerformanceItem {
  product_id: string;
  external_product_id: string;
  product_name: string;
  category: string;
  subcategory: string | null;
  units_sold: number;
  orders_count: number;
  revenue: number;
  cost: number;
  profit: number;
  profit_margin_pct: number;
}

export interface SalesOverview {
  meta: AnalyticsPeriod;
  monthly_series: {
    period: string;
    revenue: number;
    profit: number;
    orders: number;
    growth_pct: number | null;
  }[];
  yearly_comparison: {
    year: number;
    revenue: number;
    profit: number;
    orders: number;
    customers: number;
    profit_margin_pct: number;
    yoy_growth_pct: number | null;
  }[];
  regional_breakdown: DimensionBreakdownItem[];
  channel_breakdown: DimensionBreakdownItem[];
  top_products: ProductPerformanceItem[];
  worst_products: ProductPerformanceItem[];
}

export interface OrderTableRow {
  id: string;
  external_order_id: string;
  order_date: string;
  customer_name: string | null;
  external_customer_id: string | null;
  region: string;
  channel: string;
  status: string;
  net_revenue: number;
  total_cost: number;
  profit: number;
  is_anomaly_flag: boolean;
}

export interface CustomerSummary {
  meta: AnalyticsPeriod;
  total_customers: number;
  active_customers: number;
  repeat_customers: number;
  repeat_purchase_rate_pct: number;
  churn_rate_estimate_pct: number;
  churn_definition: string;
  avg_clv: number;
  avg_orders_per_customer: number;
  segments: {
    segment: string;
    customers: number;
    share_pct: number;
    total_revenue: number;
    avg_monetary: number;
    avg_frequency: number;
    avg_recency_days: number;
    avg_estimated_clv: number;
  }[];
  cohorts: {
    cohort_month: string;
    cohort_size: number;
    retention_by_month: Record<string, number>;
  }[];
}

export interface CustomerRFMRow {
  customer_id: string;
  external_customer_id: string;
  full_name: string | null;
  region: string;
  recency_days: number;
  frequency: number;
  monetary: number;
  r_score: number;
  f_score: number;
  m_score: number;
  rfm_code: string;
  rfm_segment: string;
  estimated_clv: number;
  churn_risk_score: number;
  is_repeat_customer: boolean;
}

export interface FinancialSummary {
  meta: AnalyticsPeriod;
  gross_revenue: number;
  total_discounts: number;
  net_revenue: number;
  cogs: number;
  gross_profit: number;
  gross_margin_pct: number;
  operating_expenses: number;
  net_profit: number;
  net_margin_pct: number;
  has_expense_data: boolean;
  monthly_pnl: {
    period: string;
    gross_revenue: number;
    discounts: number;
    net_revenue: number;
    cogs: number;
    gross_profit: number;
    operating_expenses: number;
    net_profit: number;
    gross_margin_pct: number;
    net_margin_pct: number;
  }[];
  expense_breakdown: {
    category: string;
    total_amount: number;
    share_pct: number;
  }[];
  category_profitability: DimensionBreakdownItem[];
}

export interface InventoryProductRow {
  product_id: string;
  external_product_id: string;
  sku: string | null;
  product_name: string;
  category: string;
  stock_quantity: number;
  reorder_level: number;
  supplier_lead_days: number;
  unit_cost: number;
  stock_value: number;
  units_sold_90d: number;
  avg_daily_demand: number;
  days_of_supply: number | null;
  inventory_turnover_annualized: number;
  stock_status: "out_of_stock" | "low_stock" | "healthy" | "overstock";
  recommended_reorder_qty: number;
  projected_30d_demand: number;
}

export interface InventorySummary {
  meta: AnalyticsPeriod;
  total_skus: number;
  total_units_on_hand: number;
  total_inventory_value: number;
  low_stock_count: number;
  out_of_stock_count: number;
  healthy_stock_count: number;
  overstock_count: number;
  avg_turnover_annualized: number;
  category_inventory: {
    category: string;
    skus: number;
    units_on_hand: number;
    stock_value: number;
    low_stock_skus: number;
  }[];
  low_stock_alerts: InventoryProductRow[];
}

export interface MLModelRunSummary {
  id: string;
  dataset_id: string;
  model_type: string;
  algorithm: string;
  target_column: string | null;
  hyperparameters: Record<string, unknown>;
  metrics: Record<string, unknown>;
  feature_importances: { feature: string; importance: number }[];
  training_rows: number;
  test_rows: number;
  created_at: string;
}

export interface PredictionItem {
  id: string;
  prediction_type: string;
  entity_id: string | null;
  target_date: string | null;
  predicted_value: number | null;
  lower_bound: number | null;
  upper_bound: number | null;
  actual_value: number | null;
  is_anomaly: boolean;
  explanation: Record<string, unknown>;
}

export interface MLRunDetail {
  run: MLModelRunSummary;
  predictions: PredictionItem[];
  evaluation_curves: Record<string, unknown>;
}
