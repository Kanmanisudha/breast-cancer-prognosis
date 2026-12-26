"""Pydantic schemas defining the versioned REST API contract."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ClinicalInput(BaseModel):
    age_years: float = Field(..., ge=26, le=90, description="Age at initial pathologic diagnosis (26-90)")
    sex: Literal["FEMALE", "MALE"]
    stage: Literal["I", "II", "III", "IV", "UNKNOWN"]

    @field_validator("sex", "stage", mode="before")
    @classmethod
    def normalize_upper(cls, value: str) -> str:
        return str(value).strip().upper()


class PredictRequest(BaseModel):
    clinical: ClinicalInput
    source: Literal["synthetic", "custom"] = "synthetic"
    expression_scale: str = "xena_hiseqv2_log2_rsem_normalized_count_plus_1"
    expression: dict[str, float] | None = None
    case_label: str | None = Field(
        default=None,
        max_length=64,
        description="Optional non-identifying research tag (do NOT enter patient name, MRN, or DOB).",
    )
    save_to_history: bool = True


class HorizonPoint(BaseModel):
    days: float
    years: int
    pfi_event_risk: float
    pfi_free_probability: float


class CurvePoint(BaseModel):
    days: float
    pfi_free_probability: float


class FactorContribution(BaseModel):
    feature: str
    contribution: float


class Explanation(BaseModel):
    reference: str
    log_relative_hazard: float
    factors: list[FactorContribution]
    other_contribution: float


class PredictionResponse(BaseModel):
    assessment_id: str | None = None
    saved: bool = False
    storage_backend: str
    created_at: str
    case_label: str | None = None
    source: str
    clinical: ClinicalInput
    status: str
    package_version: str
    model_sha256: str
    endpoint: str
    horizons: list[HorizonPoint]
    curve: list[CurvePoint]
    explanation: Explanation
    quality_notes: list[str]
    safety_warnings: list[str]


class ReportRequest(BaseModel):
    clinical: ClinicalInput
    source: str = "Pre-clinical assessment"
    case_label: str | None = Field(default=None, max_length=64)
    prediction: PredictionResponse


class AssessmentRecord(BaseModel):
    assessment_id: str
    owner_uid: str
    owner_email: str
    created_at: str
    case_label: str | None = None
    source: str
    clinical: ClinicalInput
    horizons: list[HorizonPoint]
    log_relative_hazard: float
    factors: list[FactorContribution]
    quality_notes: list[str]
    safety_warnings: list[str]
    package_version: str
    model_sha256: str
    endpoint: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app_version: str
    model_version: str
    model_sha256: str
    auth_mode: Literal["firebase", "demo_local"]
    storage_mode: Literal["firestore", "local_json"]
    investigational_only: bool = True


class ModelMetadataResponse(BaseModel):
    package_version: str
    model: str
    model_sha256: str
    endpoint: str
    time_unit: str
    status: str
    expression_scale: str
    required_genes: list[str]
    age_range: list[float]
    sex_values: list[str]
    stage_values: list[str]
    horizons_days: list[float]
    training_patients: int
    training_events: int
    evaluation_note: str
    exploratory_metrics: dict
    limitations: list[str]
