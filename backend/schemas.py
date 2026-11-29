from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, ConfigDict


class RecoveryStrategy(str, Enum):
    STANDARD_RETRY = "standard_retry"
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    CIRCUIT_BREAKER = "circuit_breaker"


class ExperimentStatus(str, Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ScenarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    failure_probability: float
    min_delay_ms: int
    max_delay_ms: int


class ExperimentCreate(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    hypothesis: str = Field(min_length=10)
    scenario_id: int = Field(gt=0)
    total_requests: int = Field(default=3000, ge=30, le=10000)
    seed: int = Field(default=42, ge=0)


class ExperimentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    hypothesis: str
    scenario_id: int
    status: ExperimentStatus

    seed: int
    total_requests: int
    completed_requests: int

    configuration: dict
    flag_snapshot: dict

    error_message: str | None = None

    created_at: datetime
    started_at: datetime | None = None
    ended_at: datetime | None = None


class RequestEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    experiment_id: str
    user_id: str
    variant: RecoveryStrategy
    scenario: str

    timestamp: datetime

    success: bool
    response_valid: bool
    latency_ms: float

    retry_count: int
    dependency_calls: int

    fallback_used: bool
    fallback_valid: bool | None = None
    error_type: str | None = None