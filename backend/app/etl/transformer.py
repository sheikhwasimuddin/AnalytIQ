from decimal import Decimal
import numpy as np
import pandas as pd

from app.etl.detector import build_column_mapping, detect_source_type, normalize_columns
from app.etl.types import QualityIssue, QualityReport, TransformedDataset
from app.models.enums import DatasetSourceType, OrderStatus, QualitySeverity

ORDER_STATUS_MAP: dict[str, str] = {
    "delivered": OrderStatus.DELIVERED.value,
    "completed": OrderStatus.DELIVERED.value,
    "complete": OrderStatus.DELIVERED.value,
    "paid": OrderStatus.DELIVERED.value,
    "shipped": OrderStatus.SHIPPED.value,
    "invoiced": OrderStatus.PROCESSING.value,
    "processing": OrderStatus.PROCESSING.value,
    "approved": OrderStatus.PROCESSING.value,
    "pending": OrderStatus.PROCESSING.value,
    "cancelled": OrderStatus.CANCELLED.value,
    "canceled": OrderStatus.CANCELLED.value,
    "unavailable": OrderStatus.CANCELLED.value,
    "returned": OrderStatus.RETURNED.value,
    "refunded": OrderStatus.RETURNED.value,
}


def _to_numeric(series: pd.Series) -> pd.Series:
    cleaned = series.astype(str).str.replace(r"[,$\u20b9\u20ac\u00a3\s]", "", regex=True)
    cleaned = cleaned.replace({"nan": np.nan, "None": np.nan, "": np.nan, "null": np.nan})
    return pd.to_numeric(cleaned, errors="coerce")


def _clean_text_series(series: pd.Series, default: str) -> tuple[pd.Series, int]:
    is_missing = series.isna() | series.astype(str).str.strip().isin(("", "nan", "None", "null"))
    imputed_count = int(is_missing.sum())
    cleaned = series.astype(str).str.strip().where(~is_missing, default)
    return cleaned, imputed_count


def _flag_iqr_anomalies(values: pd.Series) -> pd.Series:
    if len(values) < 10:
        return pd.Series(False, index=values.index)
    q1 = values.quantile(0.25)
    q3 = values.quantile(0.75)
    iqr = q3 - q1
    if iqr <= 0:
        return pd.Series(False, index=values.index)
    upper_fence = q3 + 3.0 * iqr
    return values > upper_fence


def transform_rossmann(raw_df: pd.DataFrame, normalized_cols: list[str]) -> TransformedDataset:
    report = QualityReport(
        source_type=DatasetSourceType.ROSSMANN,
        rows_extracted=len(raw_df),
        detected_columns=normalized_cols,
    )
    df = raw_df.copy()
    df.columns = normalized_cols

    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        df = df.drop_duplicates().copy()
        report.duplicates_removed = dup_count
        report.issues.append(
            QualityIssue(
                severity=QualitySeverity.WARNING,
                rule_name="duplicate_rows_removed",
                affected_rows=dup_count,
                message=f"Removed {dup_count} exact duplicate rows.",
            )
        )

    df["metric_date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    bad_dates = int(df["metric_date"].isna().sum())
    if bad_dates > 0:
        df = df.dropna(subset=["metric_date"]).copy()
        report.rows_dropped += bad_dates
        report.issues.append(
            QualityIssue(
                severity=QualitySeverity.WARNING,
                rule_name="invalid_dates_dropped",
                column_name="date",
                affected_rows=bad_dates,
                message=f"Dropped {bad_dates} rows with unparseable dates.",
            )
        )

    df["store_id"] = pd.to_numeric(df["store"], errors="coerce")
    bad_stores = int(df["store_id"].isna().sum())
    if bad_stores > 0:
        df = df.dropna(subset=["store_id"]).copy()
        report.rows_dropped += bad_stores
    df["store_id"] = df["store_id"].astype(int)

    df["sales"] = _to_numeric(df["sales"]).fillna(0.0).clip(lower=0.0).round(2)
    df["customers_count"] = (
        _to_numeric(df["customers"]).fillna(0).clip(lower=0).astype(int)
        if "customers" in df.columns
        else 0
    )
    df["is_open"] = (
        pd.to_numeric(df["open"], errors="coerce").fillna(1).astype(int).astype(bool)
        if "open" in df.columns
        else True
    )
    df["has_promo"] = (
        pd.to_numeric(df["promo"], errors="coerce").fillna(0).astype(int).astype(bool)
        if "promo" in df.columns
        else False
    )
    df["state_holiday"] = (
        df["stateholiday"].astype(str).str.strip().replace({"nan": "0"})
        if "stateholiday" in df.columns
        else "0"
    )
    df["school_holiday"] = (
        pd.to_numeric(df["schoolholiday"], errors="coerce").fillna(0).astype(int).astype(bool)
        if "schoolholiday" in df.columns
        else False
    )
    df["day_of_week"] = (
        pd.to_numeric(df["dayofweek"], errors="coerce").fillna(0).astype(int)
        if "dayofweek" in df.columns
        else pd.to_datetime(df["metric_date"]).dt.dayofweek + 1
    )

    df = df.drop_duplicates(subset=["store_id", "metric_date"], keep="last")
    report.rows_valid = len(df)

    # Also emit daily aggregated synthetic orders? No — keep Rossmann strictly in daily_store_metrics
    date_start = df["metric_date"].min() if not df.empty else None
    date_end = df["metric_date"].max() if not df.empty else None

    out_cols = [
        "store_id",
        "metric_date",
        "sales",
        "customers_count",
        "is_open",
        "has_promo",
        "state_holiday",
        "school_holiday",
        "day_of_week",
    ]
    return TransformedDataset(
        source_type=DatasetSourceType.ROSSMANN,
        quality_report=report,
        date_range_start=date_start,
        date_range_end=date_end,
        daily_store_metrics_df=df[out_cols].reset_index(drop=True),
    )


def transform_retail_dataframe(
    raw_df: pd.DataFrame,
    source_type_override: DatasetSourceType | None = None,
) -> TransformedDataset:
    """Validate, clean, normalize, and split a raw retail/Olist/Rossmann DataFrame."""
    normalized_cols = normalize_columns(raw_df.columns)
    source_type = source_type_override or detect_source_type(normalized_cols)

    if source_type == DatasetSourceType.ROSSMANN:
        return transform_rossmann(raw_df, normalized_cols)

    report = QualityReport(
        source_type=source_type,
        rows_extracted=len(raw_df),
        detected_columns=normalized_cols,
    )

    if raw_df.empty:
        report.issues.append(
            QualityIssue(
                severity=QualitySeverity.ERROR,
                rule_name="empty_dataset",
                message="Uploaded dataset contains zero rows.",
            )
        )
        return TransformedDataset(source_type=source_type, quality_report=report)

    df = raw_df.copy()
    df.columns = normalized_cols
    mapping = build_column_mapping(normalized_cols)

    # 1. Remove exact duplicate rows
    dup_count = int(df.duplicated().sum())
    if dup_count > 0:
        df = df.drop_duplicates().copy()
        report.duplicates_removed = dup_count
        report.issues.append(
            QualityIssue(
                severity=QualitySeverity.WARNING,
                rule_name="duplicate_rows_removed",
                affected_rows=dup_count,
                message=f"Removed {dup_count} exact duplicate rows.",
            )
        )

    # 2. Mandatory date parsing
    if "order_date" not in mapping:
        raise ValueError(
            "Dataset is missing a recognizable order date column "
            "(expected one of: order_date, invoice_date, date, order_purchase_timestamp)."
        )

    date_col = mapping["order_date"]
    parsed_ts = pd.to_datetime(df[date_col], errors="coerce", utc=True)
    bad_dates_mask = parsed_ts.isna()
    bad_dates_count = int(bad_dates_mask.sum())
    if bad_dates_count > 0:
        samples = df.loc[bad_dates_mask, date_col].astype(str).head(5).tolist()
        df = df.loc[~bad_dates_mask].copy()
        parsed_ts = parsed_ts.loc[~bad_dates_mask]
        report.rows_dropped += bad_dates_count
        report.issues.append(
            QualityIssue(
                severity=QualitySeverity.WARNING,
                rule_name="invalid_dates_dropped",
                column_name=date_col,
                affected_rows=bad_dates_count,
                message=f"Dropped {bad_dates_count} rows with unparseable dates in '{date_col}'.",
                sample_values=samples,
            )
        )

    df["_order_timestamp"] = parsed_ts
    df["_order_date"] = parsed_ts.dt.date

    # 3. Order ID
    if "order_id" in mapping:
        raw_oid = df[mapping["order_id"]]
        oid_clean, missing_oid = _clean_text_series(raw_oid, "")
        generated_mask = oid_clean == ""
        if int(generated_mask.sum()) > 0:
            generated_ids = [f"ORD-AUTO-{i}" for i in df.index[generated_mask]]
            oid_clean.loc[generated_mask] = generated_ids
            report.missing_imputed += missing_oid
            report.issues.append(
                QualityIssue(
                    severity=QualitySeverity.WARNING,
                    rule_name="missing_order_id_generated",
                    column_name=mapping["order_id"],
                    affected_rows=missing_oid,
                    message=f"Generated surrogate order IDs for {missing_oid} rows missing order_id.",
                )
            )
        df["_order_id"] = oid_clean
    else:
        df["_order_id"] = [f"ORD-{i + 1:06d}" for i in range(len(df))]
        report.issues.append(
            QualityIssue(
                severity=QualitySeverity.INFO,
                rule_name="surrogate_order_id_column",
                affected_rows=len(df),
                message="No order_id column detected; generated row-level order IDs.",
            )
        )

    # 4. Quantity, Unit Price, Total Amount, Cost, Discount, Shipping
    if "quantity" in mapping:
        qty = _to_numeric(df[mapping["quantity"]])
        neg_qty_mask = qty.notna() & (qty <= 0)
        if int(neg_qty_mask.sum()) > 0:
            samples = qty.loc[neg_qty_mask].head(5).tolist()
            report.rows_dropped += int(neg_qty_mask.sum())
            report.issues.append(
                QualityIssue(
                    severity=QualitySeverity.WARNING,
                    rule_name="non_positive_quantity_dropped",
                    column_name=mapping["quantity"],
                    affected_rows=int(neg_qty_mask.sum()),
                    message=f"Dropped {int(neg_qty_mask.sum())} rows with zero or negative quantity.",
                    sample_values=samples,
                )
            )
            df = df.loc[~neg_qty_mask].copy()
            qty = qty.loc[~neg_qty_mask]
        missing_qty = int(qty.isna().sum())
        if missing_qty > 0:
            qty = qty.fillna(1)
            report.missing_imputed += missing_qty
            report.issues.append(
                QualityIssue(
                    severity=QualitySeverity.INFO,
                    rule_name="missing_quantity_imputed",
                    column_name=mapping["quantity"],
                    affected_rows=missing_qty,
                    message=f"Imputed {missing_qty} missing quantity values to 1.",
                )
            )
        df["_quantity"] = qty.round().astype(int)
    else:
        df["_quantity"] = 1

    if "unit_price" in mapping:
        price = _to_numeric(df[mapping["unit_price"]])
    elif "total_amount" in mapping:
        total = _to_numeric(df[mapping["total_amount"]])
        price = total / df["_quantity"].replace(0, 1)
    else:
        raise ValueError(
            "Dataset must contain a price or revenue column "
            "(expected one of: unit_price, price, total_amount, sales, revenue, amount)."
        )

    bad_price_mask = price.isna() | (price < 0)
    if int(bad_price_mask.sum()) > 0:
        bad_count = int(bad_price_mask.sum())
        samples = price.loc[bad_price_mask].fillna(-999).head(5).tolist()
        df = df.loc[~bad_price_mask].copy()
        price = price.loc[~bad_price_mask]
        report.rows_dropped += bad_count
        report.issues.append(
            QualityIssue(
                severity=QualitySeverity.WARNING,
                rule_name="invalid_price_dropped",
                column_name=mapping.get("unit_price") or mapping.get("total_amount"),
                affected_rows=bad_count,
                message=f"Dropped {bad_count} rows with missing or negative prices.",
                sample_values=samples,
            )
        )

    df["_unit_price"] = price.round(2)

    if "discount_rate" in mapping:
        disc = _to_numeric(df[mapping["discount_rate"]]).fillna(0.0)
        # Convert percentages > 1 (e.g., 15 -> 0.15)
        disc = disc.where(disc <= 1.0, disc / 100.0).clip(lower=0.0, upper=0.95)
        df["_discount_rate"] = disc.round(4)
    else:
        df["_discount_rate"] = 0.0

    if "shipping_cost" in mapping:
        ship = _to_numeric(df[mapping["shipping_cost"]]).fillna(0.0).clip(lower=0.0)
        df["_shipping_cost"] = ship.round(2)
    else:
        df["_shipping_cost"] = 0.0

    if "unit_cost" in mapping:
        cost = _to_numeric(df[mapping["unit_cost"]])
        missing_cost = int(cost.isna().sum())
        if missing_cost > 0:
            cost = cost.fillna(df["_unit_price"] * 0.62)
            report.missing_imputed += missing_cost
            report.issues.append(
                QualityIssue(
                    severity=QualitySeverity.INFO,
                    rule_name="missing_unit_cost_estimated",
                    column_name=mapping["unit_cost"],
                    affected_rows=missing_cost,
                    message=f"Estimated {missing_cost} missing unit_cost values at 62% of unit_price.",
                )
            )
        df["_unit_cost"] = cost.clip(lower=0.0).round(2)
    else:
        df["_unit_cost"] = (df["_unit_price"] * 0.62).round(2)
        report.issues.append(
            QualityIssue(
                severity=QualitySeverity.INFO,
                rule_name="unit_cost_estimated",
                affected_rows=len(df),
                message=(
                    "Source file had no unit_cost column; estimated unit_cost as 62% of unit_price "
                    "for margin calculations (flagged explicitly)."
                ),
            )
        )

    # Compute line-level financial metrics
    df["_line_gross"] = (df["_quantity"] * df["_unit_price"]).round(2)
    df["_line_discount"] = (df["_line_gross"] * df["_discount_rate"]).round(2)
    df["_line_revenue"] = (df["_line_gross"] - df["_line_discount"]).round(2)
    df["_line_cost"] = (df["_quantity"] * df["_unit_cost"]).round(2)
    df["_line_profit"] = (df["_line_revenue"] - df["_line_cost"]).round(2)

    # 5. Text dimensions with imputation logging
    dim_defaults = [
        ("customer_id", "_customer_id", "GUEST"),
        ("customer_name", "_customer_name", "Unknown Customer"),
        ("email", "_email", ""),
        ("segment", "_segment", "Consumer"),
        ("region", "_region", "Unknown"),
        ("city", "_city", "Unknown"),
        ("state", "_state", "Unknown"),
        ("channel", "_channel", "Online"),
        ("payment_method", "_payment_method", "Credit Card"),
        ("product_id", "_product_id", "UNKNOWN-SKU"),
        ("product_name", "_product_name", "Unnamed Product"),
        ("category", "_category", "Uncategorized"),
        ("subcategory", "_subcategory", "General"),
    ]
    for canonical, target_col, default_val in dim_defaults:
        if canonical in mapping:
            cleaned, imp_count = _clean_text_series(df[mapping[canonical]], default_val)
            df[target_col] = cleaned
            if imp_count > 0:
                report.missing_imputed += imp_count
                report.issues.append(
                    QualityIssue(
                        severity=QualitySeverity.INFO,
                        rule_name="missing_dimension_imputed",
                        column_name=mapping[canonical],
                        affected_rows=imp_count,
                        message=f"Imputed {imp_count} missing values in '{mapping[canonical]}' with '{default_val}'.",
                    )
                )
        else:
            if canonical == "customer_id":
                df[target_col] = "CUST-ANON"
            elif canonical == "product_id" and "product_name" in mapping:
                df[target_col] = df[mapping["product_name"]].astype(str).str.strip().str.upper().str[:64]
            else:
                df[target_col] = default_val

    if "status" in mapping:
        raw_status = df[mapping["status"]].astype(str).str.strip().str.lower()
        df["_status"] = raw_status.map(ORDER_STATUS_MAP).fillna(OrderStatus.DELIVERED.value)
    else:
        df["_status"] = OrderStatus.DELIVERED.value

    if "stock_quantity" in mapping:
        df["_stock_quantity"] = _to_numeric(df[mapping["stock_quantity"]]).fillna(50).clip(lower=0).astype(int)
    else:
        df["_stock_quantity"] = 50

    if df.empty:
        report.issues.append(
            QualityIssue(
                severity=QualitySeverity.ERROR,
                rule_name="no_valid_rows",
                message="Zero valid rows remained after validation and cleaning.",
            )
        )
        return TransformedDataset(source_type=source_type, quality_report=report)

    # 6. Build normalized dimension & fact DataFrames
    customers_df = (
        df.sort_values("_order_date")
        .groupby("_customer_id", as_index=False)
        .agg(
            full_name=("_customer_name", "first"),
            email=("_email", "first"),
            segment=("_segment", "first"),
            city=("_city", "first"),
            state=("_state", "first"),
            region=("_region", "first"),
            signup_date=("_order_date", "min"),
        )
        .rename(columns={"_customer_id": "external_customer_id"})
    )
    customers_df["email"] = customers_df["email"].replace({"": None})
    customers_df["is_churned_ground_truth"] = None

    products_df = (
        df.groupby("_product_id", as_index=False)
        .agg(
            product_name=("_product_name", "first"),
            category=("_category", "first"),
            subcategory=("_subcategory", "first"),
            unit_price=("_unit_price", "median"),
            unit_cost=("_unit_cost", "median"),
            stock_quantity=("_stock_quantity", "last"),
        )
        .rename(columns={"_product_id": "external_product_id"})
    )
    products_df["sku"] = products_df["external_product_id"]
    products_df["unit_price"] = products_df["unit_price"].round(2)
    products_df["unit_cost"] = products_df["unit_cost"].round(2)
    products_df["reorder_level"] = 15
    products_df["supplier_lead_days"] = 7

    orders_df = (
        df.groupby("_order_id", as_index=False)
        .agg(
            external_customer_id=("_customer_id", "first"),
            order_date=("_order_date", "first"),
            order_timestamp=("_order_timestamp", "first"),
            status=("_status", "first"),
            region=("_region", "first"),
            city=("_city", "first"),
            state=("_state", "first"),
            channel=("_channel", "first"),
            payment_method=("_payment_method", "first"),
            gross_revenue=("_line_gross", "sum"),
            discount_amount=("_line_discount", "sum"),
            shipping_cost=("_shipping_cost", "sum"),
            net_revenue=("_line_revenue", "sum"),
            total_cost=("_line_cost", "sum"),
            profit=("_line_profit", "sum"),
        )
        .rename(columns={"_order_id": "external_order_id"})
    )
    for col in ("gross_revenue", "discount_amount", "shipping_cost", "net_revenue", "total_cost", "profit"):
        orders_df[col] = orders_df[col].round(2)

    anomaly_mask = _flag_iqr_anomalies(orders_df["net_revenue"])
    orders_df["is_anomaly_flag"] = anomaly_mask.astype(bool)
    anomaly_count = int(anomaly_mask.sum())
    report.anomalies_flagged = anomaly_count
    if anomaly_count > 0:
        report.issues.append(
            QualityIssue(
                severity=QualitySeverity.INFO,
                rule_name="revenue_outliers_flagged",
                column_name="net_revenue",
                affected_rows=anomaly_count,
                message=(
                    f"Flagged {anomaly_count} high-value order outliers (IQR 3x rule) "
                    "for anomaly detection review; rows retained."
                ),
            )
        )

    order_items_df = df[
        [
            "_order_id",
            "_product_id",
            "_quantity",
            "_unit_price",
            "_unit_cost",
            "_discount_rate",
            "_line_gross",
            "_line_discount",
            "_line_revenue",
            "_line_cost",
            "_line_profit",
        ]
    ].rename(
        columns={
            "_order_id": "external_order_id",
            "_product_id": "external_product_id",
            "_quantity": "quantity",
            "_unit_price": "unit_price",
            "_unit_cost": "unit_cost",
            "_discount_rate": "discount_rate",
            "_line_gross": "line_gross",
            "_line_discount": "line_discount",
            "_line_revenue": "line_revenue",
            "_line_cost": "line_cost",
            "_line_profit": "line_profit",
        }
    ).reset_index(drop=True)

    report.rows_valid = len(order_items_df)
    date_start = orders_df["order_date"].min()
    date_end = orders_df["order_date"].max()

    # Keep Decimal-friendly floats clean
    _ = Decimal("0")

    return TransformedDataset(
        source_type=source_type,
        quality_report=report,
        date_range_start=date_start,
        date_range_end=date_end,
        customers_df=customers_df.reset_index(drop=True),
        products_df=products_df.reset_index(drop=True),
        orders_df=orders_df.reset_index(drop=True),
        order_items_df=order_items_df,
    )
