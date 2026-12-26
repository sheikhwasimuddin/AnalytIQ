import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import DatasetSourceType, ETLStatus, QualitySeverity


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (
        Index("ix_datasets_uploaded_by_created", "uploaded_by", "created_at"),
        Index("ix_datasets_is_demo", "is_demo"),
        Index("ix_datasets_source_type", "source_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_type: Mapped[DatasetSourceType] = mapped_column(
        Enum(
            DatasetSourceType,
            name="dataset_source_type",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=DatasetSourceType.GENERIC_RETAIL,
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    original_filename: Mapped[str | None] = mapped_column(String(512), nullable=True)
    file_format: Mapped[str | None] = mapped_column(String(16), nullable=True)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    date_range_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_range_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    detected_columns: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    uploader = relationship("User", back_populates="datasets")
    etl_jobs = relationship("ETLJob", back_populates="dataset", cascade="all, delete-orphan")
    customers = relationship("Customer", back_populates="dataset", cascade="all, delete-orphan")
    products = relationship("Product", back_populates="dataset", cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="dataset", cascade="all, delete-orphan")
    expenses = relationship("Expense", back_populates="dataset", cascade="all, delete-orphan")


class ETLJob(Base):
    __tablename__ = "etl_jobs"
    __table_args__ = (
        Index("ix_etl_jobs_dataset_created", "dataset_id", "created_at"),
        Index("ix_etl_jobs_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False
    )
    triggered_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[ETLStatus] = mapped_column(
        Enum(ETLStatus, name="etl_status", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=ETLStatus.PENDING,
    )
    stage: Mapped[str] = mapped_column(String(64), nullable=False, default="initialized")
    file_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    rows_extracted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_valid: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_loaded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_dropped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicates_removed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_imputed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    quality_report: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    dataset = relationship("Dataset", back_populates="etl_jobs")
    triggered_by_user = relationship("User", back_populates="etl_jobs")
    quality_logs = relationship(
        "DataQualityLog", back_populates="etl_job", cascade="all, delete-orphan"
    )


class DataQualityLog(Base):
    __tablename__ = "data_quality_logs"
    __table_args__ = (
        Index("ix_data_quality_logs_job_severity", "etl_job_id", "severity"),
        Index("ix_data_quality_logs_rule", "rule_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    etl_job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("etl_jobs.id", ondelete="CASCADE"), nullable=False
    )
    severity: Mapped[QualitySeverity] = mapped_column(
        Enum(
            QualitySeverity,
            name="quality_severity",
            values_callable=lambda x: [e.value for e in x],
        ),
        nullable=False,
        default=QualitySeverity.INFO,
    )
    rule_name: Mapped[str] = mapped_column(String(128), nullable=False)
    column_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    affected_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    sample_values: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    etl_job = relationship("ETLJob", back_populates="quality_logs")
