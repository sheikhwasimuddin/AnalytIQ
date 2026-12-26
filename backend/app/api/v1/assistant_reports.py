import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.ml_reports import ReportExport
from app.models.user import User
from app.schemas.assistant_reports import (
    AssistantAnswerResponse,
    AssistantAskRequest,
    ReportExportRequest,
    ReportExportSummary,
)
from app.services.assistant_service import SUGGESTED_QUESTIONS, answer_question
from app.services.common import ensure_dataset_access
from app.services.report_service import generate_and_record_report

assistant_router = APIRouter(prefix="/assistant/{dataset_id}", tags=["Natural Language Assistant"])
reports_router = APIRouter(prefix="/reports/{dataset_id}", tags=["Automated Reporting"])

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


# ---------------------------------------------------------------------------
# Natural Language Analytics Assistant
# ---------------------------------------------------------------------------
@assistant_router.get("/suggestions")
def get_suggestions(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    ensure_dataset_access(db, dataset_id, current_user)
    return {"suggestions": SUGGESTED_QUESTIONS}


@assistant_router.post("/ask", response_model=AssistantAnswerResponse)
def ask_assistant(
    dataset_id: uuid.UUID,
    payload: AssistantAskRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AssistantAnswerResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    return answer_question(db=db, dataset_id=dataset_id, question=payload.question)


# ---------------------------------------------------------------------------
# Automated Reporting & Exports
# ---------------------------------------------------------------------------
@reports_router.post("/export", response_model=ReportExportSummary, status_code=status.HTTP_201_CREATED)
def create_report_export(
    dataset_id: uuid.UUID,
    payload: ReportExportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ReportExportSummary:
    ensure_dataset_access(db, dataset_id, current_user)
    record = generate_and_record_report(
        db=db,
        dataset_id=dataset_id,
        user_id=current_user.id,
        report_type=payload.report_type,
        file_format=payload.file_format,
        start_date=payload.start_date,
        end_date=payload.end_date,
        region=payload.region,
    )
    return ReportExportSummary.model_validate(record)


@reports_router.get("/history", response_model=list[ReportExportSummary])
def list_report_history(
    dataset_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ReportExportSummary]:
    ensure_dataset_access(db, dataset_id, current_user)
    rows = db.scalars(
        select(ReportExport)
        .where(ReportExport.dataset_id == dataset_id)
        .order_by(ReportExport.created_at.desc())
        .limit(30)
    ).all()
    return [ReportExportSummary.model_validate(r) for r in rows]


@reports_router.get("/download/{report_id}")
def download_report(
    dataset_id: uuid.UUID,
    report_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FileResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    record = db.scalar(
        select(ReportExport).where(
            ReportExport.id == report_id,
            ReportExport.dataset_id == dataset_id,
        )
    )
    if record is None or not record.file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report export not found.")

    path = Path(record.file_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report file missing on disk.")

    return FileResponse(
        path=str(path),
        filename=path.name,
        media_type=MEDIA_TYPES.get(record.file_format, "application/octet-stream"),
    )
