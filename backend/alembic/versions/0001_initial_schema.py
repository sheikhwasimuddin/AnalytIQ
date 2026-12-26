"""Initial AnalytIQ PostgreSQL schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-26
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    user_role = postgresql.ENUM("admin", "analyst", "viewer", name="user_role", create_type=False)
    dataset_source_type = postgresql.ENUM(
        "synthetic_demo",
        "generic_retail",
        "olist",
        "rossmann",
        name="dataset_source_type",
        create_type=False,
    )
    etl_status = postgresql.ENUM(
        "pending",
        "running",
        "completed",
        "completed_with_warnings",
        "failed",
        name="etl_status",
        create_type=False,
    )
    quality_severity = postgresql.ENUM(
        "info", "warning", "error", name="quality_severity", create_type=False
    )
    order_status = postgresql.ENUM(
        "delivered",
        "shipped",
        "processing",
        "cancelled",
        "returned",
        name="order_status",
        create_type=False,
    )

    bind = op.get_bind()
    user_role.create(bind, checkfirst=True)
    dataset_source_type.create(bind, checkfirst=True)
    etl_status.create(bind, checkfirst=True)
    quality_severity.create(bind, checkfirst=True)
    order_status.create(bind, checkfirst=True)

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", user_role, nullable=False, server_default="analyst"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "datasets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("source_type", dataset_source_type, nullable=False, server_default="generic_retail"),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("original_filename", sa.String(512), nullable=True),
        sa.Column("file_format", sa.String(16), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("date_range_start", sa.Date(), nullable=True),
        sa.Column("date_range_end", sa.Date(), nullable=True),
        sa.Column("detected_columns", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_datasets_uploaded_by_created", "datasets", ["uploaded_by", "created_at"])
    op.create_index("ix_datasets_is_demo", "datasets", ["is_demo"])
    op.create_index("ix_datasets_source_type", "datasets", ["source_type"])

    op.create_table(
        "etl_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("triggered_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", etl_status, nullable=False, server_default="pending"),
        sa.Column("stage", sa.String(64), nullable=False, server_default="initialized"),
        sa.Column("file_path", sa.String(1024), nullable=True),
        sa.Column("rows_extracted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_valid", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_loaded", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rows_dropped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicates_removed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("missing_imputed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("quality_report", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_etl_jobs_dataset_created", "etl_jobs", ["dataset_id", "created_at"])
    op.create_index("ix_etl_jobs_status", "etl_jobs", ["status"])

    op.create_table(
        "data_quality_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("etl_job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("etl_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("severity", quality_severity, nullable=False, server_default="info"),
        sa.Column("rule_name", sa.String(128), nullable=False),
        sa.Column("column_name", sa.String(128), nullable=True),
        sa.Column("affected_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("sample_values", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_data_quality_logs_job_severity", "data_quality_logs", ["etl_job_id", "severity"])
    op.create_index("ix_data_quality_logs_rule", "data_quality_logs", ["rule_name"])

    op.create_table(
        "customers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_customer_id", sa.String(128), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("segment", sa.String(64), nullable=True),
        sa.Column("city", sa.String(128), nullable=False, server_default="Unknown"),
        sa.Column("state", sa.String(128), nullable=False, server_default="Unknown"),
        sa.Column("region", sa.String(128), nullable=False, server_default="Unknown"),
        sa.Column("signup_date", sa.Date(), nullable=True),
        sa.Column("is_churned_ground_truth", sa.Boolean(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("dataset_id", "external_customer_id", name="uq_customers_dataset_external"),
    )
    op.create_index("ix_customers_dataset_region", "customers", ["dataset_id", "region"])
    op.create_index("ix_customers_dataset_signup", "customers", ["dataset_id", "signup_date"])

    op.create_table(
        "products",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_product_id", sa.String(128), nullable=False),
        sa.Column("sku", sa.String(128), nullable=True),
        sa.Column("product_name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(128), nullable=False, server_default="Uncategorized"),
        sa.Column("subcategory", sa.String(128), nullable=True),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("unit_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("stock_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reorder_level", sa.Integer(), nullable=False, server_default="15"),
        sa.Column("supplier_lead_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("dataset_id", "external_product_id", name="uq_products_dataset_external"),
    )
    op.create_index("ix_products_dataset_category", "products", ["dataset_id", "category"])
    op.create_index("ix_products_dataset_stock", "products", ["dataset_id", "stock_quantity", "reorder_level"])

    op.create_table(
        "orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("external_order_id", sa.String(128), nullable=False),
        sa.Column("customer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("customers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("order_date", sa.Date(), nullable=False),
        sa.Column("order_timestamp", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", order_status, nullable=False, server_default="delivered"),
        sa.Column("region", sa.String(128), nullable=False, server_default="Unknown"),
        sa.Column("city", sa.String(128), nullable=False, server_default="Unknown"),
        sa.Column("state", sa.String(128), nullable=False, server_default="Unknown"),
        sa.Column("channel", sa.String(64), nullable=False, server_default="Online"),
        sa.Column("payment_method", sa.String(64), nullable=False, server_default="Credit Card"),
        sa.Column("gross_revenue", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("discount_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("shipping_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("net_revenue", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("total_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("profit", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("is_anomaly_flag", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("dataset_id", "external_order_id", name="uq_orders_dataset_external"),
    )
    op.create_index("ix_orders_dataset_date", "orders", ["dataset_id", "order_date"])
    op.create_index("ix_orders_dataset_customer", "orders", ["dataset_id", "customer_id"])
    op.create_index("ix_orders_dataset_region", "orders", ["dataset_id", "region"])
    op.create_index("ix_orders_dataset_status", "orders", ["dataset_id", "status"])

    op.create_table(
        "order_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="SET NULL"), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("unit_price", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("unit_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("discount_rate", sa.Numeric(6, 4), nullable=False, server_default="0"),
        sa.Column("line_gross", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("line_discount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("line_revenue", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("line_cost", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("line_profit", sa.Numeric(14, 2), nullable=False, server_default="0"),
    )
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"])
    op.create_index("ix_order_items_product_id", "order_items", ["product_id"])
    op.create_index("ix_order_items_dataset_id", "order_items", ["dataset_id"])

    op.create_table(
        "daily_store_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("metric_date", sa.Date(), nullable=False),
        sa.Column("sales", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("customers_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_open", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("has_promo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("state_holiday", sa.String(16), nullable=False, server_default="0"),
        sa.Column("school_holiday", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("day_of_week", sa.Integer(), nullable=True),
        sa.UniqueConstraint("dataset_id", "store_id", "metric_date", name="uq_daily_store_dataset_store_date"),
    )
    op.create_index("ix_daily_store_dataset_date", "daily_store_metrics", ["dataset_id", "metric_date"])

    op.create_table(
        "expenses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("expense_date", sa.Date(), nullable=False),
        sa.Column("category", sa.String(128), nullable=False),
        sa.Column("region", sa.String(128), nullable=False, server_default="Corporate"),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_expenses_dataset_date", "expenses", ["dataset_id", "expense_date"])
    op.create_index("ix_expenses_dataset_category", "expenses", ["dataset_id", "category"])

    op.create_table(
        "inventory_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("stock_on_hand", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("units_sold_period", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("units_received_period", sa.Integer(), nullable=False, server_default="0"),
        sa.UniqueConstraint("dataset_id", "product_id", "snapshot_date", name="uq_inventory_snapshot_unique"),
    )
    op.create_index("ix_inventory_snapshots_dataset_date", "inventory_snapshots", ["dataset_id", "snapshot_date"])

    op.create_table(
        "ml_model_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_type", sa.String(64), nullable=False),
        sa.Column("algorithm", sa.String(128), nullable=False),
        sa.Column("target_column", sa.String(128), nullable=True),
        sa.Column("hyperparameters", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("metrics", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("feature_importances", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("training_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("test_rows", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("artifact_path", sa.String(1024), nullable=True),
        sa.Column("trained_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ml_model_runs_dataset_type", "ml_model_runs", ["dataset_id", "model_type", "created_at"])

    op.create_table(
        "predictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("model_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("ml_model_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("prediction_type", sa.String(64), nullable=False),
        sa.Column("entity_id", sa.String(128), nullable=True),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("predicted_value", sa.Float(), nullable=True),
        sa.Column("lower_bound", sa.Float(), nullable=True),
        sa.Column("upper_bound", sa.Float(), nullable=True),
        sa.Column("actual_value", sa.Float(), nullable=True),
        sa.Column("is_anomaly", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("explanation", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_predictions_model_date", "predictions", ["model_run_id", "target_date"])
    op.create_index("ix_predictions_dataset_entity", "predictions", ["dataset_id", "entity_id"])

    op.create_table(
        "report_exports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("dataset_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("report_type", sa.String(64), nullable=False),
        sa.Column("file_format", sa.String(16), nullable=False),
        sa.Column("filters_json", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("file_path", sa.String(1024), nullable=True),
        sa.Column("generated_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_report_exports_dataset_created", "report_exports", ["dataset_id", "created_at"])


def downgrade() -> None:
    op.drop_table("report_exports")
    op.drop_table("predictions")
    op.drop_table("ml_model_runs")
    op.drop_table("inventory_snapshots")
    op.drop_table("expenses")
    op.drop_table("daily_store_metrics")
    op.drop_table("order_items")
    op.drop_table("orders")
    op.drop_table("products")
    op.drop_table("customers")
    op.drop_table("data_quality_logs")
    op.drop_table("etl_jobs")
    op.drop_table("datasets")
    op.drop_table("users")

    bind = op.get_bind()
    postgresql.ENUM(name="order_status").drop(bind, checkfirst=True)
    postgresql.ENUM(name="quality_severity").drop(bind, checkfirst=True)
    postgresql.ENUM(name="etl_status").drop(bind, checkfirst=True)
    postgresql.ENUM(name="dataset_source_type").drop(bind, checkfirst=True)
    postgresql.ENUM(name="user_role").drop(bind, checkfirst=True)
