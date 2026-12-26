import math
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.dataset import Dataset
from app.models.enums import DatasetSourceType, UserRole
from app.models.user import User
from app.schemas.dataset import DatasetResponse, PaginatedResponse
from app.services.common import dataset_visibility_filter, ensure_dataset_access

router = APIRouter(prefix="/datasets", tags=["Datasets"])


@router.get("", response_model=PaginatedResponse[DatasetResponse])
def list_datasets(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    is_demo: bool | None = Query(None),
    source_type: DatasetSourceType | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[DatasetResponse]:
    visibility = dataset_visibility_filter(current_user)
    base_query = select(Dataset).where(visibility)
    count_query = select(func.count(Dataset.id)).where(visibility)

    if is_demo is not None:
        base_query = base_query.where(Dataset.is_demo == is_demo)
        count_query = count_query.where(Dataset.is_demo == is_demo)
    if source_type is not None:
        base_query = base_query.where(Dataset.source_type == source_type)
        count_query = count_query.where(Dataset.source_type == source_type)

    total = int(db.scalar(count_query) or 0)
    rows = db.scalars(
        base_query.order_by(Dataset.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedResponse(
        items=[DatasetResponse.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )


@router.get("/{dataset_id}", response_model=DatasetResponse)
def get_dataset(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DatasetResponse:
    dataset = ensure_dataset_access(db, dataset_id, current_user)
    return DatasetResponse.model_validate(dataset)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> None:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    if current_user.role != UserRole.ADMIN and dataset.uploaded_by != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the dataset owner or an admin can delete this dataset.",
        )
    db.delete(dataset)
    db.commit()
