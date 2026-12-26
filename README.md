# AnalytIQ — Enterprise Intelligence & Predictive Analytics Platform

AnalytIQ is an end-to-end enterprise data analytics and predictive intelligence platform built with **FastAPI**, **PostgreSQL**, **React + TypeScript + Tailwind CSS**, **Pandas/NumPy**, and **Scikit-learn/XGBoost**.

> **Build Status:** Module 1 (Foundation — Architecture, Strict PostgreSQL Schema, Docker Setup, JWT Auth, ETL Pipeline & Demo Dataset Generator) is implemented and unit-tested. Subsequent modules (Executive Dashboard, Sales, Customer Intelligence, Predictive ML, Financial, Inventory, NL Assistant, Automated Reporting, and React Frontend) will be built and tested one module at a time.

## Tech Stack

- **Database:** PostgreSQL 16 (strict PostgreSQL — SQLAlchemy 2.0 + Alembic + `psycopg2-binary`, UUID/JSONB/ENUM types, B-tree/composite indexes)
- **Backend:** Python 3.10+, FastAPI, Pydantic v2, JWT (`python-jose`), `bcrypt`/`passlib`, Pandas, NumPy, OpenPyXL
- **ML & Forecasting (Upcoming Module):** Scikit-learn, XGBoost
- **Frontend (Upcoming Module):** React 18, TypeScript, Vite, Tailwind CSS, Recharts, Plotly
- **Infrastructure:** Docker & Docker Compose, Swagger/OpenAPI at `/docs`

## Project Structure

```text
analytiq/
├── ARCHITECTURE.md               # System architecture, ERD, ETL & API design
├── docker-compose.yml            # PostgreSQL 16 + FastAPI backend + Vite frontend
├── .env.example                  # Environment variable template
├── .gitignore
├── database/
│   └── schema.sql                # Reference PostgreSQL 16 DDL schema
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/                  # Database migrations
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 0001_initial_schema.py
│   ├── app/
│   │   ├── main.py               # FastAPI application entrypoint
│   │   ├── core/
│   │   │   ├── config.py         # Settings (strict PostgreSQL validation)
│   │   │   ├── database.py       # SQLAlchemy engine & session management
│   │   │   ├── security.py       # JWT tokens & bcrypt password hashing
│   │   │   └── deps.py           # Auth & DB FastAPI dependencies
│   │   ├── models/               # SQLAlchemy PostgreSQL ORM models
│   │   ├── schemas/              # Pydantic request/response schemas
│   │   ├── api/v1/               # Versioned REST API routers
│   │   ├── etl/                  # Extract, Detect, Validate, Clean, Transform, Load
│   │   └── services/             # Business logic services
│   └── tests/                    # Pytest unit tests
├── data/
│   ├── demo/                     # Generated synthetic retail demo CSVs (is_demo=true)
│   └── uploads/                  # Uploaded CSV/Excel staging directory
└── frontend/                     # React + TypeScript + Tailwind (scaffolded for UI modules)
```

## Quick Start (Docker — Recommended)

1. Copy environment variables:
   ```bash
   cp .env.example .env
   ```
   Update `SECRET_KEY` and PostgreSQL credentials in `.env`.

2. Start PostgreSQL and the backend API:
   ```bash
   docker compose up --build -d db backend
   ```

3. Run Alembic migrations (creates all tables, enums, indexes):
   ```bash
   docker compose exec backend alembic upgrade head
   ```

4. Generate & load the synthetic demo dataset (`is_demo=true`):
   - Open Swagger UI: `http://localhost:8000/docs`
   - Register a user via `POST /api/v1/auth/register`
   - Authorize with the returned JWT access token
   - Call `POST /api/v1/etl/seed-demo`

## Local Development (Without Docker)

Requires **PostgreSQL 16** running locally.

```bash
# 1. Create PostgreSQL database
psql -U postgres -c "CREATE DATABASE analytiq;"

# 2. Configure backend environment
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Set DATABASE_URL in ../.env (must start with postgresql://)
alembic upgrade head

# 4. Run API server
uvicorn app.main:app --reload --port 8000
```

## Running Unit Tests

```bash
cd backend
pytest -v
```

> **Note on Demo vs. Real Data:** Every dataset record is tagged with `datasets.is_demo` (`true` for generated sample data, `false` for user-uploaded CSV/Excel files such as Olist, Rossmann, or custom retail datasets). AnalytIQ never mixes or mislabels demo data as real business data.

## Roadmap (One Module at a Time)

1. **Module 1 (Current):** Architecture, PostgreSQL Schema, Docker, JWT Auth, ETL Pipeline & Demo Dataset Generator
2. **Module 2:** Frontend Shell (Auth UI, Dark/Light Theme, Collapsible Sidebar, Reusable DataTable/KPI Components)
3. **Module 3:** Executive Dashboard & Sales Analytics (SQL aggregations + interactive charts)
4. **Module 4:** Customer Intelligence (RFM segmentation, CLV, repeat rate, retention & cohorts)
5. **Module 5:** Predictive Analytics (Sales/demand forecasting, XGBoost churn model, anomaly detection + real evaluation metrics)
6. **Module 6:** Financial & Inventory Intelligence
7. **Module 7:** Natural Language Analytics Assistant (verified SQL/analytics engine — zero hallucinated numbers)
8. **Module 8:** Automated Reporting (PDF, CSV, Excel exports) & End-to-End Integration Verification
