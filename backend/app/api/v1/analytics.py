import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.analytics import (
    CustomerIntelligenceResponse,
    CustomerRFMRow,
    ExecutiveSummaryResponse,
    FinancialSummaryResponse,
    InventoryProductRow,
    InventorySummaryResponse,
    OrderTableRow,
    SalesFilterOptionsResponse,
    SalesOverviewResponse,
)
from app.schemas.dataset import PaginatedResponse
from app.services.common import ensure_dataset_access
from app.services.customer_service import (
    get_customer_intelligence_summary,
    list_customer_rfm,
)
from app.services.executive_sales_service import (
    get_executive_summary,
    get_sales_filter_options,
    get_sales_overview,
    list_sales_orders,
)
from app.services.financial_inventory_service import (
    get_financial_summary,
    get_inventory_summary,
    list_inventory_products,
)

executive_router = APIRouter(prefix="/analytics/{dataset_id}/executive", tags=["Executive Dashboard"])
sales_router = APIRouter(prefix="/analytics/{dataset_id}/sales", tags=["Sales Analytics"])
customers_router = APIRouter(prefix="/analytics/{dataset_id}/customers", tags=["Customer Intelligence"])
financial_router = APIRouter(prefix="/analytics/{dataset_id}/financial", tags=["Financial Analytics"])
inventory_router = APIRouter(prefix="/analytics/{dataset_id}/inventory", tags=["Inventory Intelligence"])


# ---------------------------------------------------------------------------
# 1. Executive Dashboard
# ---------------------------------------------------------------------------
@executive_router.get("/summary", response_model=ExecutiveSummaryResponse)
def executive_summary(
    dataset_id: uuid.UUID,
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    region: str | None = Query(None),
    granularity: str = Query("month", pattern="^(day|week|month|quarter|year)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExecutiveSummaryResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    return get_executive_summary(
        db=db,
        dataset_id=dataset_id,
        start_date=start_date,
        end_date=end_date,
        region=region,
        granularity=granularity,
    )


# ---------------------------------------------------------------------------
# 2. Sales Analytics
# ---------------------------------------------------------------------------
@sales_router.get("/filters", response_model=SalesFilterOptionsResponse)
def sales_filters(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SalesFilterOptionsResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    return get_sales_filter_options(db=db, dataset_id=dataset_id)


@sales_router.get("/overview", response_model=SalesOverviewResponse)
def sales_overview(
    dataset_id: uuid.UUID,
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    region: str | None = Query(None),
    category: str | None = Query(None),
    top_n: int = Query(10, ge=3, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SalesOverviewResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    return get_sales_overview(
        db=db,
        dataset_id=dataset_id,
        start_date=start_date,
        end_date=end_date,
        region=region,
        category=category,
        top_n=top_n,
    )


@sales_router.get("/orders", response_model=PaginatedResponse[OrderTableRow])
def sales_orders(
    dataset_id: uuid.UUID,
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    region: str | None = Query(None),
    status: str | None = Query(None),
    search: str | None = Query(None),
    sort_by: str = Query("order_date"),
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[OrderTableRow]:
    ensure_dataset_access(db, dataset_id, current_user)
    return list_sales_orders(
        db=db,
        dataset_id=dataset_id,
        start_date=start_date,
        end_date=end_date,
        region=region,
        status=status,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


# ---------------------------------------------------------------------------
# 3. Customer Intelligence
# ---------------------------------------------------------------------------
@customers_router.get("/summary", response_model=CustomerIntelligenceResponse)
def customer_intelligence_summary(
    dataset_id: uuid.UUID,
    end_date: date | None = Query(None),
    region: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CustomerIntelligenceResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    return get_customer_intelligence_summary(
        db=db,
        dataset_id=dataset_id,
        end_date=end_date,
        region=region,
    )


@customers_router.get("/rfm", response_model=PaginatedResponse[CustomerRFMRow])
def customer_rfm_table(
    dataset_id: uuid.UUID,
    region: str | None = Query(None),
    segment: str | None = Query(None),
    search: str | None = Query(None),
    sort_by: str = Query("monetary"),
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[CustomerRFMRow]:
    ensure_dataset_access(db, dataset_id, current_user)
    return list_customer_rfm(
        db=db,
        dataset_id=dataset_id,
        region=region,
        segment=segment,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


# ---------------------------------------------------------------------------
# 4. Financial Analytics
# ---------------------------------------------------------------------------
@financial_router.get("/summary", response_model=FinancialSummaryResponse)
def financial_summary(
    dataset_id: uuid.UUID,
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    region: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FinancialSummaryResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    return get_financial_summary(
        db=db,
        dataset_id=dataset_id,
        start_date=start_date,
        end_date=end_date,
        region=region,
    )


# ---------------------------------------------------------------------------
# 5. Inventory Intelligence
# ---------------------------------------------------------------------------
@inventory_router.get("/summary", response_model=InventorySummaryResponse)
def inventory_summary(
    dataset_id: uuid.UUID,
    category: str | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> InventorySummaryResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    return get_inventory_summary(db=db, dataset_id=dataset_id, category=category)


@inventory_router.get("/products", response_model=PaginatedResponse[InventoryProductRow])
def inventory_products(
    dataset_id: uuid.UUID,
    category: str | None = Query(None),
    stock_status: str | None = Query(None, pattern="^(out_of_stock|low_stock|healthy|overstock)$"),
    search: str | None = Query(None),
    sort_by: str = Query("stock_quantity"),
    sort_dir: str = Query("asc", pattern="^(asc|desc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[InventoryProductRow]:
    ensure_dataset_access(db, dataset_id, current_user)
    return list_inventory_products(
        db=db,
        dataset_id=dataset_id,
        category=category,
        stock_status=stock_status,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )
