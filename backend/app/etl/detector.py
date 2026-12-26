import re
from typing import Iterable

from app.models.enums import DatasetSourceType

# Normalized column alias groups for Generic Retail datasets
RETAIL_COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "order_id": ("order_id", "invoice_no", "invoiceno", "transaction_id", "order_number", "id"),
    "order_date": (
        "order_date",
        "invoice_date",
        "invoicedate",
        "transaction_date",
        "purchase_date",
        "date",
        "order_purchase_timestamp",
    ),
    "customer_id": (
        "customer_id",
        "customerid",
        "client_id",
        "buyer_id",
        "customer_unique_id",
    ),
    "customer_name": ("customer_name", "full_name", "client_name"),
    "email": ("email", "customer_email"),
    "segment": ("segment", "customer_segment"),
    "region": ("region", "territory", "market", "zone", "area"),
    "city": ("city", "customer_city"),
    "state": ("state", "province", "customer_state"),
    "channel": ("channel", "sales_channel"),
    "payment_method": ("payment_method", "payment_type"),
    "status": ("status", "order_status"),
    "product_id": ("product_id", "stock_code", "stockcode", "sku", "item_id"),
    "product_name": ("product_name", "item_name", "description", "product"),
    "category": ("category", "product_category", "product_category_name", "department"),
    "subcategory": ("subcategory", "sub_category"),
    "quantity": ("quantity", "qty", "units", "units_sold"),
    "unit_price": ("unit_price", "unitprice", "price", "selling_price", "sale_price"),
    "unit_cost": ("unit_cost", "cost_price", "cost", "cogs"),
    "discount_rate": ("discount_rate", "discount", "discount_pct"),
    "shipping_cost": ("shipping_cost", "freight_value", "shipping", "delivery_fee"),
    "total_amount": ("total_amount", "sales", "revenue", "amount", "line_total", "net_revenue"),
    "stock_quantity": ("stock_quantity", "stock", "inventory", "on_hand"),
}

OLIST_SIGNATURE_COLUMNS = {
    "order_id",
    "order_purchase_timestamp",
    "customer_id",
    "price",
    "freight_value",
    "product_id",
}

ROSSMANN_SIGNATURE_COLUMNS = {
    "store",
    "date",
    "sales",
    "customers",
    "open",
    "promo",
}


def normalize_column_name(name: str) -> str:
    """Convert any raw column header into clean snake_case."""
    cleaned = str(name).strip().lower()
    cleaned = re.sub(r"[^\w\s-]", "", cleaned)
    cleaned = re.sub(r"[\s\-]+", "_", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return cleaned or "unnamed_column"


def normalize_columns(columns: Iterable[str]) -> list[str]:
    seen: dict[str, int] = {}
    result: list[str] = []
    for col in columns:
        norm = normalize_column_name(col)
        if norm in seen:
            seen[norm] += 1
            result.append(f"{norm}_{seen[norm]}")
        else:
            seen[norm] = 0
            result.append(norm)
    return result


def detect_source_type(normalized_columns: list[str]) -> DatasetSourceType:
    """Identify dataset schema format (Olist, Rossmann, or Generic Retail)."""
    col_set = set(normalized_columns)

    rossmann_hits = len(col_set & ROSSMANN_SIGNATURE_COLUMNS)
    if rossmann_hits >= 4 and {"store", "date", "sales"}.issubset(col_set):
        return DatasetSourceType.ROSSMANN

    olist_hits = len(col_set & OLIST_SIGNATURE_COLUMNS)
    if olist_hits >= 3 and (
        "order_purchase_timestamp" in col_set
        or "freight_value" in col_set
        or "product_category_name" in col_set
        or "customer_unique_id" in col_set
    ):
        return DatasetSourceType.OLIST

    return DatasetSourceType.GENERIC_RETAIL


def build_column_mapping(normalized_columns: list[str]) -> dict[str, str]:
    """Map canonical AnalytIQ field names to existing normalized column names."""
    col_set = set(normalized_columns)
    mapping: dict[str, str] = {}
    for canonical, aliases in RETAIL_COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in col_set:
                mapping[canonical] = alias
                break
    return mapping
