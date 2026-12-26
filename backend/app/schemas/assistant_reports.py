import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Natural Language Analytics Assistant
# ---------------------------------------------------------------------------
class AssistantAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


class AssistantAnswerResponse(BaseModel):
    question: str
    intent: str
    answer: str
    sql_executed: str
    columns: list[str]
    rows: list[dict[str, Any]]
    data_source_note: str
    dataset_is_demo: bool
    llm_enhanced: bool = False
    llm_model: str | None = None
    llm_error: str | None = None
    suggestions: list[str] = []


# ---------------------------------------------------------------------------
# Automated Reporting & Exports
# ---------------------------------------------------------------------------
class ReportExportRequest(BaseModel):
    report_type: str = Field(
        "executive_summary",
        pattern="^(executive_summary|sales_orders|customer_rfm|inventory_status)$",
    )
    file_format: str = Field("pdf", pattern="^(pdf|csv|xlsx)$")
    start_date: date | None = None
    end_date: date | None = None
    region: str | None = None


class ReportExportSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dataset_id: uuid.UUID
    report_type: str
    file_format: str
    filters_json: dict[str, Any]
    file_path: str | None
    created_at: datetime
