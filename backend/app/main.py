from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import analytics, assistant_reports, auth, datasets, etl, ml
from app.core.config import get_settings
from app.core.database import check_db_connection

settings = get_settings()

app = FastAPI(
    title=f"{settings.APP_NAME} API",
    description=(
        "Enterprise Intelligence & Predictive Analytics Platform. "
        "Strict PostgreSQL 16 backend with JWT authentication, "
        "Python ETL pipelines, analytics, and ML forecasting."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["System"])
def health_check() -> JSONResponse:
    db_ok = False
    db_error = None
    try:
        db_ok = check_db_connection()
    except Exception as exc:
        db_error = str(exc)

    payload = {
        "status": "healthy" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": "postgresql",
        "database_connected": db_ok,
    }
    if db_error:
        payload["database_error"] = db_error

    code = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=code, content=payload)


app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(datasets.router, prefix=settings.API_V1_PREFIX)
app.include_router(etl.router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics.executive_router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics.sales_router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics.customers_router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics.financial_router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics.inventory_router, prefix=settings.API_V1_PREFIX)
app.include_router(ml.router, prefix=settings.API_V1_PREFIX)
app.include_router(assistant_reports.assistant_router, prefix=settings.API_V1_PREFIX)
app.include_router(assistant_reports.reports_router, prefix=settings.API_V1_PREFIX)
