import math
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.etl.extractor import ExtractionError, validate_file_extension
from app.etl.pipeline import run_demo_seed_pipeline, run_file_etl_pipeline
from app.models.dataset import Dataset, ETLJob
from app.models.enums import ETLStatus, UserRole
from app.models.user import User
from app.services.common import dataset_visibility_filter, ensure_dataset_access
from app.schemas.dataset import (
    DatasetResponse,
    ETLJobDetailResponse,
    ETLJobResponse,
    PaginatedResponse,
    SeedDemoRequest,
)

router = APIRouter(prefix="/etl", tags=["ETL Pipeline"])


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_and_process(
    file: UploadFile = File(...),
    dataset_name: str | None = Form(None),
    description: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> dict:
    settings = get_settings()
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Filename is required.")

    try:
        ext = validate_file_extension(file.filename)
    except ExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    safe_name = f"{uuid.uuid4()}{ext}"
    saved_path = settings.upload_path / safe_name
    saved_path.write_bytes(content)

    resolved_name = (dataset_name or Path(file.filename).stem).strip() or "Uploaded Dataset"

    try:
        dataset, job = run_file_etl_pipeline(
            db=db,
            file_path=saved_path,
            dataset_name=resolved_name,
            original_filename=file.filename,
            description=description,
            triggered_by=current_user.id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"ETL processing failed: {exc}",
        ) from exc

    return {
        "dataset": DatasetResponse.model_validate(dataset),
        "etl_job": ETLJobResponse.model_validate(job),
    }


@router.post("/seed-demo", status_code=status.HTTP_201_CREATED)
def seed_demo_dataset(
    payload: SeedDemoRequest = SeedDemoRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> dict:
    try:
        dataset, job = run_demo_seed_pipeline(
            db=db,
            name=payload.name,
            triggered_by=current_user.id,
            seed=payload.seed,
            num_customers=payload.num_customers,
            num_products=payload.num_products,
            num_months=payload.num_months,
            orders_per_month_base=payload.orders_per_month_base,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to seed demo dataset: {exc}",
        ) from exc

    return {
        "dataset": DatasetResponse.model_validate(dataset),
        "etl_job": ETLJobResponse.model_validate(job),
    }


@router.get("/jobs", response_model=PaginatedResponse[ETLJobResponse])
def list_etl_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    dataset_id: uuid.UUID | None = Query(None),
    status_filter: ETLStatus | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[ETLJobResponse]:
    visibility = dataset_visibility_filter(current_user)
    base_query = select(ETLJob).join(Dataset, ETLJob.dataset_id == Dataset.id).where(visibility)
    count_query = select(func.count(ETLJob.id)).join(Dataset, ETLJob.dataset_id == Dataset.id).where(visibility)

    if dataset_id is not None:
        base_query = base_query.where(ETLJob.dataset_id == dataset_id)
        count_query = count_query.where(ETLJob.dataset_id == dataset_id)
    if status_filter is not None:
        base_query = base_query.where(ETLJob.status == status_filter)
        count_query = count_query.where(ETLJob.status == status_filter)

    total = int(db.scalar(count_query) or 0)
    rows = db.scalars(
        base_query.order_by(ETLJob.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedResponse(
        items=[ETLJobResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )


@router.get("/jobs/{job_id}", response_model=ETLJobDetailResponse)
def get_etl_job(
    job_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ETLJobDetailResponse:
    job = db.scalar(
        select(ETLJob)
        .options(selectinload(ETLJob.quality_logs))
        .where(ETLJob.id == job_id)
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ETL job not found.")
    ensure_dataset_access(db, job.dataset_id, current_user)
    return ETLJobDetailResponse.model_validate(job)
