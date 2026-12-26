import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Request Payloads
# ---------------------------------------------------------------------------
class SalesForecastRequest(BaseModel):
    granularity: str = Field("month", pattern="^(week|month)$")
    horizon: int = Field(6, ge=1, le=24)
    category: str | None = None
    target_metric: str = Field("revenue", pattern="^(revenue|demand)$")


class ChurnTrainRequest(BaseModel):
    observation_window_days: int = Field(90, ge=30, le=180)
    test_size: float = Field(0.2, ge=0.1, le=0.4)


class AnomalyDetectRequest(BaseModel):
    level: str = Field("order", pattern="^(order|daily)$")
    contamination: float = Field(0.03, ge=0.005, le=0.2)


# ---------------------------------------------------------------------------
# Shared ML Responses
# ---------------------------------------------------------------------------
class FeatureImportanceItem(BaseModel):
    feature: str
    importance: float


class MLModelRunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dataset_id: uuid.UUID
    model_type: str
    algorithm: str
    target_column: str | None
    hyperparameters: dict[str, Any]
    metrics: dict[str, Any]
    feature_importances: list[dict[str, Any]]
    training_rows: int
    test_rows: int
    created_at: datetime


class PredictionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    prediction_type: str
    entity_id: str | None
    target_date: date | None
    predicted_value: float | None
    lower_bound: float | None
    upper_bound: float | None
    actual_value: float | None
    is_anomaly: bool
    explanation: dict[str, Any]


class MLRunDetailResponse(BaseModel):
    run: MLModelRunSummary
    predictions: list[PredictionItem]
    evaluation_curves: dict[str, Any] = {}
