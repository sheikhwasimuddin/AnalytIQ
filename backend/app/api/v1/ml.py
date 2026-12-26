import math
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.ml.anomaly import run_and_persist_anomaly_detection
from app.ml.churn import train_and_persist_churn
from app.ml.forecasting import train_and_persist_forecast
from app.models.enums import UserRole
from app.models.ml_reports import MLModelRun, Prediction
from app.models.user import User
from app.schemas.dataset import PaginatedResponse
from app.schemas.ml import (
    AnomalyDetectRequest,
    ChurnTrainRequest,
    MLModelRunSummary,
    MLRunDetailResponse,
    PredictionItem,
    SalesForecastRequest,
)
from app.services.common import ensure_dataset_access

router = APIRouter(prefix="/ml/{dataset_id}", tags=["Predictive Analytics & ML"])


@router.post("/forecast", response_model=MLRunDetailResponse, status_code=status.HTTP_201_CREATED)
def run_sales_or_demand_forecast(
    dataset_id: uuid.UUID,
    payload: SalesForecastRequest = SalesForecastRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> MLRunDetailResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    try:
        run, preds, curves = train_and_persist_forecast(
            db=db,
            dataset_id=dataset_id,
            user_id=current_user.id,
            granularity=payload.granularity,
            horizon=payload.horizon,
            category=payload.category,
            target_metric=payload.target_metric,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return MLRunDetailResponse(
        run=MLModelRunSummary.model_validate(run),
        predictions=[PredictionItem.model_validate(p) for p in preds],
        evaluation_curves=curves,
    )


@router.post("/churn", response_model=MLRunDetailResponse, status_code=status.HTTP_201_CREATED)
def run_churn_prediction(
    dataset_id: uuid.UUID,
    payload: ChurnTrainRequest = ChurnTrainRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> MLRunDetailResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    try:
        run, preds, curves = train_and_persist_churn(
            db=db,
            dataset_id=dataset_id,
            user_id=current_user.id,
            observation_window_days=payload.observation_window_days,
            test_size=payload.test_size,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return MLRunDetailResponse(
        run=MLModelRunSummary.model_validate(run),
        predictions=[PredictionItem.model_validate(p) for p in preds],
        evaluation_curves=curves,
    )


@router.post("/anomalies", response_model=MLRunDetailResponse, status_code=status.HTTP_201_CREATED)
def run_anomaly_detection(
    dataset_id: uuid.UUID,
    payload: AnomalyDetectRequest = AnomalyDetectRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
) -> MLRunDetailResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    try:
        run, preds, curves = run_and_persist_anomaly_detection(
            db=db,
            dataset_id=dataset_id,
            user_id=current_user.id,
            level=payload.level,
            contamination=payload.contamination,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return MLRunDetailResponse(
        run=MLModelRunSummary.model_validate(run),
        predictions=[PredictionItem.model_validate(p) for p in preds],
        evaluation_curves=curves,
    )


@router.get("/runs", response_model=PaginatedResponse[MLModelRunSummary])
def list_model_runs(
    dataset_id: uuid.UUID,
    model_type: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PaginatedResponse[MLModelRunSummary]:
    ensure_dataset_access(db, dataset_id, current_user)
    base_q = select(MLModelRun).where(MLModelRun.dataset_id == dataset_id)
    cnt_q = select(func.count(MLModelRun.id)).where(MLModelRun.dataset_id == dataset_id)
    if model_type:
        base_q = base_q.where(MLModelRun.model_type == model_type)
        cnt_q = cnt_q.where(MLModelRun.model_type == model_type)

    total = int(db.scalar(cnt_q) or 0)
    rows = db.scalars(
        base_q.order_by(MLModelRun.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return PaginatedResponse(
        items=[MLModelRunSummary.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )


@router.get("/runs/{run_id}", response_model=MLRunDetailResponse)
def get_model_run_detail(
    dataset_id: uuid.UUID,
    run_id: uuid.UUID,
    limit: int = Query(250, ge=1, le=1000),
    only_anomalies: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MLRunDetailResponse:
    ensure_dataset_access(db, dataset_id, current_user)
    run = db.scalar(
        select(MLModelRun).where(
            MLModelRun.id == run_id,
            MLModelRun.dataset_id == dataset_id,
        )
    )
    if run is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ML model run not found.")

    pred_q = select(Prediction).where(Prediction.model_run_id == run_id)
    if only_anomalies:
        pred_q = pred_q.where(Prediction.is_anomaly.is_(True))

    if run.model_type == "churn_prediction":
        pred_q = pred_q.order_by(Prediction.predicted_value.desc())
    elif run.model_type == "anomaly_detection":
        pred_q = pred_q.order_by(Prediction.predicted_value.asc())
    else:
        pred_q = pred_q.order_by(Prediction.target_date.asc())

    preds = db.scalars(pred_q.limit(limit)).all()
    return MLRunDetailResponse(
        run=MLModelRunSummary.model_validate(run),
        predictions=[PredictionItem.model_validate(p) for p in preds],
        evaluation_curves={},
    )
