import uuid
from datetime import date, datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict

from app.models.enums import DatasetSourceType, ETLStatus, QualitySeverity

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class DatasetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    source_type: DatasetSourceType
    is_demo: bool
    original_filename: str | None
    file_format: str | None
    row_count: int
    date_range_start: date | None
    date_range_end: date | None
    detected_columns: list[str]
    metadata_json: dict[str, Any]
    uploaded_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class DataQualityLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    severity: QualitySeverity
    rule_name: str
    column_name: str | None
    affected_rows: int
    message: str
    sample_values: list[Any]
    created_at: datetime


class ETLJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dataset_id: uuid.UUID
    triggered_by: uuid.UUID | None
    status: ETLStatus
    stage: str
    rows_extracted: int
    rows_valid: int
    rows_loaded: int
    rows_dropped: int
    duplicates_removed: int
    missing_imputed: int
    duration_ms: int | None
    error_message: str | None
    quality_report: dict[str, Any]
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class ETLJobDetailResponse(ETLJobResponse):
    quality_logs: list[DataQualityLogResponse] = []


class SeedDemoRequest(BaseModel):
    name: str = "TadbeerIQ Retail Demo Dataset"
    seed: int = 42
    num_customers: int = 600
    num_products: int = 80
    num_months: int = 24
    orders_per_month_base: int = 160
