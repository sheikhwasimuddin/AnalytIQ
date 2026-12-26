import uuid
from decimal import Decimal
from typing import Any

import pandas as pd
from sqlalchemy import insert
from sqlalchemy.orm import Session

from app.etl.types import TransformedDataset
from app.models.analytics import (
    Customer,
    DailyStoreMetric,
    Expense,
    InventorySnapshot,
    Order,
    OrderItem,
    Product,
)
from app.models.dataset import DataQualityLog
from app.models.enums import OrderStatus


def _chunked_records(df: pd.DataFrame, batch_size: int):
    records = df.to_dict(orient="records")
    for idx in range(0, len(records), batch_size):
        yield records[idx : idx + batch_size]


def _dec(val: Any) -> Decimal:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return Decimal("0")
    return Decimal(str(round(float(val), 2)))


def load_quality_logs(db: Session, etl_job_id: uuid.UUID, transformed: TransformedDataset) -> None:
    rows = [
        {
            "id": uuid.uuid4(),
            "etl_job_id": etl_job_id,
            "severity": issue.severity,
            "rule_name": issue.rule_name,
            "column_name": issue.column_name,
            "affected_rows": issue.affected_rows,
            "message": issue.message,
            "sample_values": issue.sample_values[:5],
        }
        for issue in transformed.quality_report.issues
    ]
    if rows:
        db.execute(insert(DataQualityLog), rows)
        db.flush()


def load_transformed_dataset(
    db: Session,
    dataset_id: uuid.UUID,
    transformed: TransformedDataset,
    batch_size: int = 1000,
) -> int:
    """Bulk-load a TransformedDataset into PostgreSQL using batched INSERT statements.

    Using SQLAlchemy Core insert() avoids per-row round trips over remote cloud
    PostgreSQL links (e.g., Neon Serverless Postgres).
    """
    rows_loaded = 0

    # Rossmann time-series path
    if not transformed.daily_store_metrics_df.empty:
        for chunk in _chunked_records(transformed.daily_store_metrics_df, batch_size):
            rows = [
                {
                    "id": uuid.uuid4(),
                    "dataset_id": dataset_id,
                    "store_id": int(row["store_id"]),
                    "metric_date": row["metric_date"],
                    "sales": _dec(row["sales"]),
                    "customers_count": int(row["customers_count"]),
                    "is_open": bool(row["is_open"]),
                    "has_promo": bool(row["has_promo"]),
                    "state_holiday": str(row["state_holiday"]),
                    "school_holiday": bool(row["school_holiday"]),
                    "day_of_week": int(row["day_of_week"]) if row.get("day_of_week") is not None else None,
                }
                for row in chunk
            ]
            db.execute(insert(DailyStoreMetric), rows)
            rows_loaded += len(rows)
        db.flush()
        return rows_loaded

    # 1. Customers
    customer_id_map: dict[str, uuid.UUID] = {}
    if not transformed.customers_df.empty:
        for chunk in _chunked_records(transformed.customers_df, batch_size):
            rows = []
            for row in chunk:
                cid = uuid.uuid4()
                ext_id = str(row["external_customer_id"])
                customer_id_map[ext_id] = cid
                churn_val = row.get("is_churned_ground_truth")
                rows.append(
                    {
                        "id": cid,
                        "dataset_id": dataset_id,
                        "external_customer_id": ext_id,
                        "full_name": row.get("full_name"),
                        "email": row.get("email"),
                        "segment": row.get("segment"),
                        "city": str(row.get("city") or "Unknown"),
                        "state": str(row.get("state") or "Unknown"),
                        "region": str(row.get("region") or "Unknown"),
                        "signup_date": row.get("signup_date"),
                        "is_churned_ground_truth": None if pd.isna(churn_val) else bool(churn_val),
                    }
                )
            db.execute(insert(Customer), rows)
        db.flush()

    # 2. Products
    product_id_map: dict[str, uuid.UUID] = {}
    if not transformed.products_df.empty:
        for chunk in _chunked_records(transformed.products_df, batch_size):
            rows = []
            for row in chunk:
                pid = uuid.uuid4()
                ext_id = str(row["external_product_id"])
                product_id_map[ext_id] = pid
                rows.append(
                    {
                        "id": pid,
                        "dataset_id": dataset_id,
                        "external_product_id": ext_id,
                        "sku": row.get("sku"),
                        "product_name": str(row.get("product_name") or ext_id),
                        "category": str(row.get("category") or "Uncategorized"),
                        "subcategory": row.get("subcategory"),
                        "unit_price": _dec(row.get("unit_price")),
                        "unit_cost": _dec(row.get("unit_cost")),
                        "stock_quantity": int(row.get("stock_quantity", 0)),
                        "reorder_level": int(row.get("reorder_level", 15)),
                        "supplier_lead_days": int(row.get("supplier_lead_days", 7)),
                    }
                )
            db.execute(insert(Product), rows)
        db.flush()

    # 3. Orders
    order_id_map: dict[str, uuid.UUID] = {}
    if not transformed.orders_df.empty:
        for chunk in _chunked_records(transformed.orders_df, batch_size):
            rows = []
            for row in chunk:
                oid = uuid.uuid4()
                ext_oid = str(row["external_order_id"])
                order_id_map[ext_oid] = oid
                ext_cid = str(row.get("external_customer_id", ""))
                status_str = str(row.get("status", OrderStatus.DELIVERED.value))
                rows.append(
                    {
                        "id": oid,
                        "dataset_id": dataset_id,
                        "external_order_id": ext_oid,
                        "customer_id": customer_id_map.get(ext_cid),
                        "order_date": row["order_date"],
                        "order_timestamp": row.get("order_timestamp"),
                        "status": OrderStatus(status_str),
                        "region": str(row.get("region") or "Unknown"),
                        "city": str(row.get("city") or "Unknown"),
                        "state": str(row.get("state") or "Unknown"),
                        "channel": str(row.get("channel") or "Online"),
                        "payment_method": str(row.get("payment_method") or "Credit Card"),
                        "gross_revenue": _dec(row.get("gross_revenue")),
                        "discount_amount": _dec(row.get("discount_amount")),
                        "shipping_cost": _dec(row.get("shipping_cost")),
                        "net_revenue": _dec(row.get("net_revenue")),
                        "total_cost": _dec(row.get("total_cost")),
                        "profit": _dec(row.get("profit")),
                        "is_anomaly_flag": bool(row.get("is_anomaly_flag", False)),
                    }
                )
            db.execute(insert(Order), rows)
        db.flush()

    # 4. Order Items
    if not transformed.order_items_df.empty:
        for chunk in _chunked_records(transformed.order_items_df, batch_size):
            rows = []
            for row in chunk:
                order_uuid = order_id_map.get(str(row["external_order_id"]))
                if order_uuid is None:
                    continue
                rows.append(
                    {
                        "id": uuid.uuid4(),
                        "dataset_id": dataset_id,
                        "order_id": order_uuid,
                        "product_id": product_id_map.get(str(row.get("external_product_id", ""))),
                        "quantity": int(row.get("quantity", 1)),
                        "unit_price": _dec(row.get("unit_price")),
                        "unit_cost": _dec(row.get("unit_cost")),
                        "discount_rate": Decimal(str(round(float(row.get("discount_rate", 0.0)), 4))),
                        "line_gross": _dec(row.get("line_gross")),
                        "line_discount": _dec(row.get("line_discount")),
                        "line_revenue": _dec(row.get("line_revenue")),
                        "line_cost": _dec(row.get("line_cost")),
                        "line_profit": _dec(row.get("line_profit")),
                    }
                )
            if rows:
                db.execute(insert(OrderItem), rows)
                rows_loaded += len(rows)
        db.flush()

    # 5. Expenses
    if not transformed.expenses_df.empty:
        for chunk in _chunked_records(transformed.expenses_df, batch_size):
            rows = [
                {
                    "id": uuid.uuid4(),
                    "dataset_id": dataset_id,
                    "expense_date": row["expense_date"],
                    "category": str(row["category"]),
                    "region": str(row.get("region") or "Corporate"),
                    "amount": _dec(row["amount"]),
                    "description": row.get("description"),
                }
                for row in chunk
            ]
            db.execute(insert(Expense), rows)
        db.flush()

    # 6. Inventory Snapshots
    if not transformed.inventory_snapshots_df.empty:
        for chunk in _chunked_records(transformed.inventory_snapshots_df, batch_size):
            rows = []
            for row in chunk:
                prod_uuid = product_id_map.get(str(row["external_product_id"]))
                if prod_uuid is None:
                    continue
                rows.append(
                    {
                        "id": uuid.uuid4(),
                        "dataset_id": dataset_id,
                        "product_id": prod_uuid,
                        "snapshot_date": row["snapshot_date"],
                        "stock_on_hand": int(row.get("stock_on_hand", 0)),
                        "units_sold_period": int(row.get("units_sold_period", 0)),
                        "units_received_period": int(row.get("units_received_period", 0)),
                    }
                )
            if rows:
                db.execute(insert(InventorySnapshot), rows)
        db.flush()

    return rows_loaded
