# TadbeerIQ System Architecture

## 1. High-Level Architecture

```mermaid
flowchart LR
    UI["React + TS + Tailwind UI"] -->|"REST + JWT"| API["FastAPI Backend (/api/v1)"]
    API --> AUTH["JWT Auth & RBAC"]
    API --> ETL["Python ETL Pipeline\n(Pandas / NumPy / OpenPyXL)"]
    API --> ANALYTICS["Analytics Engine\n(SQL / Pandas)"]
    API --> ML["ML Engine\n(Scikit-learn / XGBoost)"]
    API --> REPORT["Reporting Engine\n(PDF / CSV / Excel)"]
    ETL --> DB[("PostgreSQL 16")]
    ANALYTICS --> DB
    ML --> DB
    REPORT --> DB
    ETL --> FS[("Local Staging\ndata/uploads & data/demo")]
```

## 2. Database Design (Strict PostgreSQL 16)

All primary keys use `UUID` (`gen_random_uuid()` via `pgcrypto` or Python UUIDv4). Semi-structured audit metadata uses `JSONB`. Enumerated domain fields use native PostgreSQL `ENUM` types.

### Core Tables

| Table | Purpose | Key Indexes |
| --- | --- | --- |
| `users` | Registered accounts, bcrypt password hashes, roles (`admin`, `analyst`, `viewer`) | Unique `email` |
| `datasets` | Tracks every ingested dataset; explicitly distinguishes `is_demo` (synthetic sample vs. real upload), `source_type` (`synthetic_demo`, `generic_retail`, `olist`, `rossmann`), row counts, schema info | `(uploaded_by, created_at)`, `is_demo` |
| `etl_jobs` | Full pipeline execution audit log (status, stage metrics, timing, error summary, `quality_report` JSONB) | `(dataset_id, created_at)`, `status` |
| `data_quality_logs` | Granular validation/cleaning events (missing values imputed, duplicates dropped, invalid dates/amounts, outliers flagged) | `(etl_job_id, severity)`, `rule_name` |
| `customers` | Normalized customer master per dataset (external ID, segment, city, state, region, signup date) | Unique `(dataset_id, external_customer_id)`, `(dataset_id, region)` |
| `products` | Normalized product catalog per dataset (SKU, name, category, unit price, unit cost, stock quantity, reorder level) | Unique `(dataset_id, external_product_id)`, `(dataset_id, category)` |
| `orders` | Order headers (order date, status, region, payment method, gross/discount/shipping/net revenue, estimated cost, profit) | Unique `(dataset_id, external_order_id)`, `(dataset_id, order_date)`, `(dataset_id, customer_id)`, `(dataset_id, region)` |
| `order_items` | Order line items linked to `orders` and `products` (quantity, unit price, discount, unit cost, line revenue, line profit) | `(order_id)`, `(product_id)`, `(dataset_id)` |
| `daily_store_metrics` | Daily store-level time series for **Rossmann Store Sales** compatibility (sales, customers, open, promo, holidays) | Unique `(dataset_id, store_id, metric_date)` |
| `expenses` | Operating expenses by category/date for Financial Analytics | `(dataset_id, expense_date)`, `(dataset_id, category)` |
| `inventory_snapshots` | Historical stock movements & reorder tracking for Inventory Intelligence | `(dataset_id, product_id, snapshot_date)` |
| `ml_model_runs` | Persisted ML training runs (model type, hyperparameters JSONB, real evaluation metrics JSONB, feature importances JSONB, artifact path) | `(dataset_id, model_type, created_at)` |
| `predictions` | Persisted forecasts, churn probabilities, and anomaly flags tied to a specific `ml_model_run_id` | `(model_run_id, target_date)`, `(dataset_id, entity_id)` |
| `report_exports` | Generated PDF/CSV/Excel report audit trail & download paths | `(dataset_id, created_at)` |

## 3. ETL Pipeline Design

The ETL pipeline (`backend/app/etl/`) executes 5 strict, logged stages:

1. **Extract (`extractor.py`)**
   - Supports `.csv` (UTF-8, Latin-1 fallback, delimiter detection) and `.xlsx` / `.xls` via `openpyxl`.
   - Enforces file size and extension validation.
2. **Schema Detection (`detector.py`)**
   - Auto-detects dataset layout by matching normalized column signatures:
     - `olist`: Brazilian E-Commerce (Olist) order/item/customer/product files.
     - `rossmann`: Rossmann Store Sales (`Store`, `Date`, `Sales`, `Customers`, `Open`, `Promo`, etc.).
     - `generic_retail`: Standard retail transaction datasets (`order_id`, `order_date`, `customer_id`, `product_id`/`product_name`, `category`, `quantity`, `unit_price`, etc.).
3. **Validate & Clean (`transformer.py`)**
   - Normalizes column headers (snake_case, trimmed, lowercased).
   - Drops exact duplicate rows and logs duplicate counts.
   - Parses dates robustly and drops/logs rows with unparseable mandatory dates.
   - Handles missing values explicitly: numeric cost defaults to category ratio or 0 (logged), missing region/category/city imputed to `"Unknown"` (logged), missing `order_id` or `total_amount`/`quantity` handled per strict rules.
   - Clamps/flags negative quantities or corrupted prices (`severity=warning` or `dropped`).
   - Derives `gross_amount`, `discount_amount`, `line_total`, `line_cost`, `line_profit`, and `profit_margin`.
   - Flags extreme statistical revenue outliers via IQR (`severity=info`, retained for Anomaly Detection).
   - Produces a structured `QualityReport` (`data_quality_logs` + `etl_jobs.quality_report`).
4. **Load (`loader.py`)**
   - Chunked transactional PostgreSQL bulk inserts (`batch_size=1000`) to handle large datasets efficiently without exhausting memory.
   - Strictly isolated by `dataset_id`; rolls back cleanly on fatal DB error while marking `etl_jobs.status = 'failed'`.
5. **Demo Dataset Generator (`demo_generator.py`)**
   - Generates a realistic, reproducible synthetic retail e-commerce dataset (`is_demo=True`, fixed seed) with:
     - **24 months** of orders (seasonality, holiday spikes, YoY growth trend)
     - **600 customers** across **5 regions** with distinct retention & churn profiles
     - **80 products** across **6 categories** with varied margins and realistic stock/reorder levels
     - **~4,500 orders / ~9,000+ line items**
     - Injected **sales anomalies** (for anomaly detection verification)
     - **Operating expenses** by category & month
     - **Inventory snapshots** for turnover analysis

## 4. Security & Configuration

- **Strict PostgreSQL Enforcement:** `Settings.validate_database_url` rejects non-PostgreSQL connection strings (must start with `postgresql://` or `postgresql+psycopg2://`).
- **Authentication:** `bcrypt` password hashing + HS256 JWT access & refresh tokens with explicit expiry and role claims (`admin`, `analyst`, `viewer`).
- **Secrets:** Loaded strictly from environment variables (`.env`), never hardcoded in production.
- **CORS:** Explicitly configured via `CORS_ORIGINS`.
- **Upload Safety:** Sanitized UUID filenames, extension allowlist (`.csv`, `.xlsx`, `.xls`), and configurable max upload size.

## 5. Versioning & API Conventions

All REST endpoints are mounted under `/api/v1`:
- `GET  /health` — Service & DB connectivity health check
- `POST /api/v1/auth/register` — Register user
- `POST /api/v1/auth/login` — OAuth2-compatible or JSON login returning access + refresh JWT
- `POST /api/v1/auth/refresh` — Rotate access token using refresh token
- `GET  /api/v1/auth/me` — Current authenticated user profile
- `POST /api/v1/etl/upload` — Upload CSV/Excel and run full ETL pipeline into PostgreSQL
- `POST /api/v1/etl/seed-demo` — Generate & load synthetic demo dataset (`is_demo=true`)
- `GET  /api/v1/etl/jobs` — Paginated ETL execution history
- `GET  /api/v1/etl/jobs/{job_id}` — Detailed ETL job + data quality logs
- `GET  /api/v1/datasets` — Paginated dataset registry (distinguishing demo vs. uploaded)
- `GET  /api/v1/datasets/{dataset_id}` — Dataset detail & summary stats
- `DELETE /api/v1/datasets/{dataset_id}` — Delete dataset and cascaded rows
