# TadbeerIQ — Enterprise Intelligence & Predictive Analytics Platform

TadbeerIQ is an end-to-end enterprise data analytics, data engineering, and predictive intelligence platform designed in a **Swiss Scientific Research Lab × Neo-Brutalist** visual system (`#F7F8FA` Paper White · `#101114` Ink Black · `#004CFF` Scientific Blue · `#DDE1E8` Light Gray).

> **Build Status:** **All 5 Core Modules Complete & Verified Live on PostgreSQL 16!**

## Platform Modules

| # | Module | Description |
| --- | --- | --- |
| 00 | **Public Landing Page (`/`)** | Interactive neural particle canvas (cursor repel, dynamic links, click wave), pipeline blueprint, formula explorer, and tech index |
| 01 | **Auth & Security (`/login`)** | HS256 JWT access/refresh token rotation, bcrypt hashing, role-based access (`admin`, `analyst`, `viewer`) |
| 02 | **Executive Overview (`/app`)** | Period-over-period KPIs, multi-granularity revenue/profit trends, regional & category breakdowns |
| 03 | **Sales Analytics (`/app/sales`)** | MoM/YoY `LAG()` growth, best & worst SKUs, channel mix, sortable/searchable order ledger |
| 04 | **Customer Intelligence (`/app/customers`)** | PostgreSQL `NTILE(5)` RFM segmentation (9 segments), velocity CLV, repeat rate, and `M0–M11` cohort retention heatmap |
| 05 | **Predictive ML (`/app/predictive`)** | Chronological holdout forecasting (Ridge vs. XGBoost w/ 90% CI), leak-free temporal XGBoost churn + ROC/confusion matrix, and Isolation Forest anomalies |
| 06 | **Financial Analytics (`/app/financial`)** | Gross-to-net P&L, COGS, operating expenses, gross/net margins, category profitability |
| 07 | **Inventory Intelligence (`/app/inventory`)** | Stock health alerts, 90-day demand run-rate, annualized turnover, days of supply, reorder suggestions |
| 08 | **Data Upload & ETL (`/app/etl`)** | CSV/Excel ingestion (Generic Retail, Olist, Rossmann auto-detection), deduplication, imputation, IQR flagging, quality audit logs |
| 09 | **NL Analytics Assistant (`/app/assistant`)** | Verified SQL-backed Q&A assistant (zero fabricated numbers) with expandable SQL inspector |
| 10 | **Automated Reporting (`/app/reports`)** | Downloadable Swiss-styled **PDF**, multi-sheet **Excel (`.xlsx`)**, and filtered **CSV** exports with `report_exports` audit trail |

## Tech Stack

- **Database:** PostgreSQL 16 (strict mode — SQLAlchemy 2.0, Alembic, `UUID`, `JSONB`, native `ENUM`s, composite indexes)
- **Backend:** Python 3.10, FastAPI, Pydantic v2, Pandas, NumPy, OpenPyXL, ReportLab, Scikit-learn, XGBoost CPU
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons, HTML5 Canvas particle engine
- **Infrastructure:** Docker Compose (PostgreSQL 16 + FastAPI), OpenAPI Swagger UI at `/docs`

## Quick Start

### 1. Start PostgreSQL 16 + FastAPI Backend (Docker)
```powershell
Copy-Item .env.example .env
docker compose up --build -d
```
- Alembic automatically applies `0001_initial_schema` on startup.
- API Swagger Docs: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

### 2. Start React + TypeScript Frontend
```powershell
cd frontend
npm install
npm run dev
```
- Open http://localhost:5173
- Explore the interactive **Landing Page**, click **Launch Workspace**, and sign in or register.
- *(If a demo admin account was seeded during verification: `admin@analytiq.io` / `AnalytIQ!2026` — change/remove for production.)*

## Running Tests

```powershell
# Backend unit tests (inside Docker)
docker compose exec -T backend pytest -v

# Frontend TypeScript + Vite production build
cd frontend
npm run build
```

## Data Integrity Note

- **Demo vs. Real Data:** Every dataset carries `datasets.is_demo` (`true` for synthetic sample data, `false` for user-uploaded CSV/Excel files such as Olist or Rossmann).
- **Honest ML Metrics:** Every forecasting, churn, and anomaly model reports genuine out-of-sample evaluation metrics computed against holdout test splits and persists runs in `ml_model_runs` and `predictions`.
