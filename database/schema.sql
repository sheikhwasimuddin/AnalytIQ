# AnalytIQ — Reference PostgreSQL 16 Schema (DDL)
# Executed automatically on fresh Docker DB startup and mirrored by Alembic migration 0001.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- ---------------------------------------------------------------------------
-- Enumerated Types
-- ---------------------------------------------------------------------------
DO $$ BEGIN
    CREATE TYPE user_role AS ENUM ('admin', 'analyst', 'viewer');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE dataset_source_type AS ENUM ('synthetic_demo', 'generic_retail', 'olist', 'rossmann');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE etl_status AS ENUM ('pending', 'running', 'completed', 'completed_with_warnings', 'failed');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE quality_severity AS ENUM ('info', 'warning', 'error');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE order_status AS ENUM ('delivered', 'shipped', 'processing', 'cancelled', 'returned');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- ---------------------------------------------------------------------------
-- Users & Authentication
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(255) NOT NULL UNIQUE,
    full_name       VARCHAR(255) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role            user_role NOT NULL DEFAULT 'analyst',
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_users_role ON users (role);

-- ---------------------------------------------------------------------------
-- Datasets & ETL Audit Trail
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS datasets (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(255) NOT NULL,
    description         TEXT,
    source_type         dataset_source_type NOT NULL DEFAULT 'generic_retail',
    is_demo             BOOLEAN NOT NULL DEFAULT FALSE,
    original_filename   VARCHAR(512),
    file_format         VARCHAR(16),
    row_count           INTEGER NOT NULL DEFAULT 0,
    date_range_start    DATE,
    date_range_end      DATE,
    detected_columns    JSONB NOT NULL DEFAULT '[]'::jsonb,
    metadata_json       JSONB NOT NULL DEFAULT '{}'::jsonb,
    uploaded_by         UUID REFERENCES users (id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_datasets_uploaded_by_created ON datasets (uploaded_by, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_datasets_is_demo ON datasets (is_demo);
CREATE INDEX IF NOT EXISTS ix_datasets_source_type ON datasets (source_type);

CREATE TABLE IF NOT EXISTS etl_jobs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id          UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    triggered_by        UUID REFERENCES users (id) ON DELETE SET NULL,
    status              etl_status NOT NULL DEFAULT 'pending',
    stage               VARCHAR(64) NOT NULL DEFAULT 'initialized',
    file_path           VARCHAR(1024),
    rows_extracted      INTEGER NOT NULL DEFAULT 0,
    rows_valid          INTEGER NOT NULL DEFAULT 0,
    rows_loaded         INTEGER NOT NULL DEFAULT 0,
    rows_dropped        INTEGER NOT NULL DEFAULT 0,
    duplicates_removed  INTEGER NOT NULL DEFAULT 0,
    missing_imputed     INTEGER NOT NULL DEFAULT 0,
    duration_ms         INTEGER,
    error_message       TEXT,
    quality_report      JSONB NOT NULL DEFAULT '{}'::jsonb,
    started_at          TIMESTAMPTZ,
    completed_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_etl_jobs_dataset_created ON etl_jobs (dataset_id, created_at DESC);
CREATE INDEX IF NOT EXISTS ix_etl_jobs_status ON etl_jobs (status);

CREATE TABLE IF NOT EXISTS data_quality_logs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    etl_job_id          UUID NOT NULL REFERENCES etl_jobs (id) ON DELETE CASCADE,
    severity            quality_severity NOT NULL DEFAULT 'info',
    rule_name           VARCHAR(128) NOT NULL,
    column_name         VARCHAR(128),
    affected_rows       INTEGER NOT NULL DEFAULT 0,
    message             TEXT NOT NULL,
    sample_values       JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_data_quality_logs_job_severity ON data_quality_logs (etl_job_id, severity);
CREATE INDEX IF NOT EXISTS ix_data_quality_logs_rule ON data_quality_logs (rule_name);

-- ---------------------------------------------------------------------------
-- Analytical Entities (Customers, Products, Orders, Items)
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customers (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id              UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    external_customer_id    VARCHAR(128) NOT NULL,
    full_name               VARCHAR(255),
    email                   VARCHAR(255),
    segment                 VARCHAR(64),
    city                    VARCHAR(128) NOT NULL DEFAULT 'Unknown',
    state                   VARCHAR(128) NOT NULL DEFAULT 'Unknown',
    region                  VARCHAR(128) NOT NULL DEFAULT 'Unknown',
    signup_date             DATE,
    is_churned_ground_truth BOOLEAN,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_customers_dataset_external UNIQUE (dataset_id, external_customer_id)
);

CREATE INDEX IF NOT EXISTS ix_customers_dataset_region ON customers (dataset_id, region);
CREATE INDEX IF NOT EXISTS ix_customers_dataset_signup ON customers (dataset_id, signup_date);

CREATE TABLE IF NOT EXISTS products (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id              UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    external_product_id     VARCHAR(128) NOT NULL,
    sku                     VARCHAR(128),
    product_name            VARCHAR(255) NOT NULL,
    category                VARCHAR(128) NOT NULL DEFAULT 'Uncategorized',
    subcategory             VARCHAR(128),
    unit_price              NUMERIC(14, 2) NOT NULL DEFAULT 0,
    unit_cost               NUMERIC(14, 2) NOT NULL DEFAULT 0,
    stock_quantity          INTEGER NOT NULL DEFAULT 0,
    reorder_level           INTEGER NOT NULL DEFAULT 15,
    supplier_lead_days      INTEGER NOT NULL DEFAULT 7,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_products_dataset_external UNIQUE (dataset_id, external_product_id)
);

CREATE INDEX IF NOT EXISTS ix_products_dataset_category ON products (dataset_id, category);
CREATE INDEX IF NOT EXISTS ix_products_dataset_stock ON products (dataset_id, stock_quantity, reorder_level);

CREATE TABLE IF NOT EXISTS orders (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id              UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    external_order_id       VARCHAR(128) NOT NULL,
    customer_id             UUID REFERENCES customers (id) ON DELETE SET NULL,
    order_date              DATE NOT NULL,
    order_timestamp         TIMESTAMPTZ,
    status                  order_status NOT NULL DEFAULT 'delivered',
    region                  VARCHAR(128) NOT NULL DEFAULT 'Unknown',
    city                    VARCHAR(128) NOT NULL DEFAULT 'Unknown',
    state                   VARCHAR(128) NOT NULL DEFAULT 'Unknown',
    channel                 VARCHAR(64) NOT NULL DEFAULT 'Online',
    payment_method          VARCHAR(64) NOT NULL DEFAULT 'Credit Card',
    gross_revenue           NUMERIC(14, 2) NOT NULL DEFAULT 0,
    discount_amount         NUMERIC(14, 2) NOT NULL DEFAULT 0,
    shipping_cost           NUMERIC(14, 2) NOT NULL DEFAULT 0,
    net_revenue             NUMERIC(14, 2) NOT NULL DEFAULT 0,
    total_cost              NUMERIC(14, 2) NOT NULL DEFAULT 0,
    profit                  NUMERIC(14, 2) NOT NULL DEFAULT 0,
    is_anomaly_flag         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_orders_dataset_external UNIQUE (dataset_id, external_order_id)
);

CREATE INDEX IF NOT EXISTS ix_orders_dataset_date ON orders (dataset_id, order_date);
CREATE INDEX IF NOT EXISTS ix_orders_dataset_customer ON orders (dataset_id, customer_id);
CREATE INDEX IF NOT EXISTS ix_orders_dataset_region ON orders (dataset_id, region);
CREATE INDEX IF NOT EXISTS ix_orders_dataset_status ON orders (dataset_id, status);

CREATE TABLE IF NOT EXISTS order_items (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id              UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    order_id                UUID NOT NULL REFERENCES orders (id) ON DELETE CASCADE,
    product_id              UUID REFERENCES products (id) ON DELETE SET NULL,
    quantity                INTEGER NOT NULL DEFAULT 1,
    unit_price              NUMERIC(14, 2) NOT NULL DEFAULT 0,
    unit_cost               NUMERIC(14, 2) NOT NULL DEFAULT 0,
    discount_rate           NUMERIC(6, 4) NOT NULL DEFAULT 0,
    line_gross              NUMERIC(14, 2) NOT NULL DEFAULT 0,
    line_discount           NUMERIC(14, 2) NOT NULL DEFAULT 0,
    line_revenue            NUMERIC(14, 2) NOT NULL DEFAULT 0,
    line_cost               NUMERIC(14, 2) NOT NULL DEFAULT 0,
    line_profit             NUMERIC(14, 2) NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS ix_order_items_order_id ON order_items (order_id);
CREATE INDEX IF NOT EXISTS ix_order_items_product_id ON order_items (product_id);
CREATE INDEX IF NOT EXISTS ix_order_items_dataset_id ON order_items (dataset_id);

-- ---------------------------------------------------------------------------
-- Rossmann Store Sales Time-Series Compatibility
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS daily_store_metrics (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id              UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    store_id                INTEGER NOT NULL,
    metric_date             DATE NOT NULL,
    sales                   NUMERIC(14, 2) NOT NULL DEFAULT 0,
    customers_count         INTEGER NOT NULL DEFAULT 0,
    is_open                 BOOLEAN NOT NULL DEFAULT TRUE,
    has_promo               BOOLEAN NOT NULL DEFAULT FALSE,
    state_holiday           VARCHAR(16) NOT NULL DEFAULT '0',
    school_holiday          BOOLEAN NOT NULL DEFAULT FALSE,
    day_of_week             INTEGER,
    CONSTRAINT uq_daily_store_dataset_store_date UNIQUE (dataset_id, store_id, metric_date)
);

CREATE INDEX IF NOT EXISTS ix_daily_store_dataset_date ON daily_store_metrics (dataset_id, metric_date);

-- ---------------------------------------------------------------------------
-- Financial Expenses & Inventory History
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS expenses (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id              UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    expense_date            DATE NOT NULL,
    category                VARCHAR(128) NOT NULL,
    region                  VARCHAR(128) NOT NULL DEFAULT 'Corporate',
    amount                  NUMERIC(14, 2) NOT NULL DEFAULT 0,
    description             TEXT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_expenses_dataset_date ON expenses (dataset_id, expense_date);
CREATE INDEX IF NOT EXISTS ix_expenses_dataset_category ON expenses (dataset_id, category);

CREATE TABLE IF NOT EXISTS inventory_snapshots (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id              UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    product_id              UUID NOT NULL REFERENCES products (id) ON DELETE CASCADE,
    snapshot_date           DATE NOT NULL,
    stock_on_hand           INTEGER NOT NULL DEFAULT 0,
    units_sold_period       INTEGER NOT NULL DEFAULT 0,
    units_received_period   INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT uq_inventory_snapshot_unique UNIQUE (dataset_id, product_id, snapshot_date)
);

CREATE INDEX IF NOT EXISTS ix_inventory_snapshots_dataset_date ON inventory_snapshots (dataset_id, snapshot_date);

-- ---------------------------------------------------------------------------
-- ML Model Runs, Predictions & Reports
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ml_model_runs (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id              UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    model_type              VARCHAR(64) NOT NULL,
    algorithm               VARCHAR(128) NOT NULL,
    target_column           VARCHAR(128),
    hyperparameters         JSONB NOT NULL DEFAULT '{}'::jsonb,
    metrics                 JSONB NOT NULL DEFAULT '{}'::jsonb,
    feature_importances     JSONB NOT NULL DEFAULT '[]'::jsonb,
    training_rows           INTEGER NOT NULL DEFAULT 0,
    test_rows               INTEGER NOT NULL DEFAULT 0,
    artifact_path           VARCHAR(1024),
    trained_by              UUID REFERENCES users (id) ON DELETE SET NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_ml_model_runs_dataset_type ON ml_model_runs (dataset_id, model_type, created_at DESC);

CREATE TABLE IF NOT EXISTS predictions (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id              UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    model_run_id            UUID NOT NULL REFERENCES ml_model_runs (id) ON DELETE CASCADE,
    prediction_type         VARCHAR(64) NOT NULL,
    entity_id               VARCHAR(128),
    target_date             DATE,
    predicted_value         DOUBLE PRECISION,
    lower_bound             DOUBLE PRECISION,
    upper_bound             DOUBLE PRECISION,
    actual_value            DOUBLE PRECISION,
    is_anomaly              BOOLEAN NOT NULL DEFAULT FALSE,
    explanation             JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_predictions_model_date ON predictions (model_run_id, target_date);
CREATE INDEX IF NOT EXISTS ix_predictions_dataset_entity ON predictions (dataset_id, entity_id);

CREATE TABLE IF NOT EXISTS report_exports (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_id              UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    report_type             VARCHAR(64) NOT NULL,
    file_format             VARCHAR(16) NOT NULL,
    filters_json            JSONB NOT NULL DEFAULT '{}'::jsonb,
    file_path               VARCHAR(1024),
    generated_by            UUID REFERENCES users (id) ON DELETE SET NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_report_exports_dataset_created ON report_exports (dataset_id, created_at DESC);
