import uuid
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.dataset import Dataset
from app.models.enums import UserRole
from app.models.user import User


def can_access_dataset(dataset: Dataset, user: User) -> bool:
    """Return True if user may read this dataset (admin, owner, or shared demo)."""
    if user.role == UserRole.ADMIN:
        return True
    if dataset.is_demo:
        return True
    return dataset.uploaded_by == user.id


def dataset_visibility_filter(user: User):
    """SQLAlchemy filter restricting dataset queries to user's own + demo datasets."""
    if user.role == UserRole.ADMIN:
        return True
    return or_(Dataset.is_demo.is_(True), Dataset.uploaded_by == user.id)


def ensure_dataset_access(
    db: Session,
    dataset_id: uuid.UUID,
    user: User,
) -> Dataset:
    dataset = get_dataset_or_404(db, dataset_id)
    if not can_access_dataset(dataset, user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this dataset.",
        )
    return dataset


def get_dataset_or_404(db: Session, dataset_id: uuid.UUID) -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found.",
        )
    return dataset


def resolve_date_range(
    dataset: Dataset,
    start_date: date | None,
    end_date: date | None,
) -> tuple[date | None, date | None]:
    resolved_start = start_date or dataset.date_range_start
    resolved_end = end_date or dataset.date_range_end
    if resolved_start and resolved_end and resolved_start > resolved_end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="start_date must be less than or equal to end_date.",
        )
    return resolved_start, resolved_end


def pct_change(current: float, previous: float) -> float | None:
    if previous == 0:
        return None
    return round(((current - previous) / abs(previous)) * 100.0, 2)


def previous_period(start_date: date, end_date: date) -> tuple[date, date]:
    span_days = (end_date - start_date).days + 1
    from datetime import timedelta

    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span_days - 1)
    return prev_start, prev_end


def order_filter_clauses(
    dataset_id: uuid.UUID,
    start_date: date | None = None,
    end_date: date | None = None,
    region: str | None = None,
    exclude_cancelled: bool = True,
) -> tuple[str, dict]:
    clauses = ["o.dataset_id = :dataset_id"]
    params: dict = {"dataset_id": str(dataset_id)}

    if exclude_cancelled:
        clauses.append("o.status != 'cancelled'")
    if start_date is not None:
        clauses.append("o.order_date >= :start_date")
        params["start_date"] = start_date
    if end_date is not None:
        clauses.append("o.order_date <= :end_date")
        params["end_date"] = end_date
    if region:
        clauses.append("o.region = :region")
        params["region"] = region

    return " AND ".join(clauses), params
