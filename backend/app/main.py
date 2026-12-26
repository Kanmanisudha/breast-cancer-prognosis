"""FastAPI service wrapping the multimodal breast cancer prognosis package."""
from __future__ import annotations

import io
import json
import sys
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from prognosis.predict import Predictor, read_expression_csv  # noqa: E402
from prognosis.report import make_report  # noqa: E402

from .auth import AuthenticatedUser, get_current_user, init_firebase  # noqa: E402
from .config import Settings, load_settings, verify_model_integrity  # noqa: E402
from .safety import sanitize_case_label, validate_expression_scale_plausibility  # noqa: E402
from .schemas import (  # noqa: E402
    AssessmentRecord,
    ClinicalInput,
    HealthResponse,
    HorizonPoint,
    ModelMetadataResponse,
    PredictionResponse,
    PredictRequest,
    ReportRequest,
)
from .store import AssessmentStore, FirestoreStore, LocalJsonStore  # noqa: E402

EXPLORATORY_METRICS = {
    "cohort": "TCGA-BRCA (1,076 matched patients, 145 PFI events)",
    "split": "860 train (116 events) / 216 held-out test (29 events)",
    "note": "Exploratory internal evaluation (test set inspected during diagnostics). Not externally validated.",
    "models": [
        {"name": "Clinical only", "c_index": 0.686, "ci_low": 0.589, "ci_high": 0.795, "brier_3y": 0.095, "brier_5y": 0.151},
        {"name": "Gene expression only", "c_index": 0.570, "ci_low": 0.459, "ci_high": 0.673, "brier_3y": 0.109, "brier_5y": 0.161},
        {"name": "Combined (deployed v1)", "c_index": 0.723, "ci_low": 0.632, "ci_high": 0.819, "brier_3y": 0.090, "brier_5y": 0.148},
    ],
    "paired_diff_combined_minus_clinical": {"delta_c_index": 0.037, "ci_low": -0.032, "ci_high": 0.097},
}

LIMITATIONS = [
    "Pre-clinical investigational prototype only. Must NOT be used for clinical diagnosis or treatment decisions.",
    "External validation on independent cohorts and regulatory clearance (e.g., CDSCO / FDA / CE-MDR) are required before patient use.",
    "ER/PR/HER2 receptor status and finer T/N pathologic staging are not included as clinical predictors in v1.",
    "PFI (TCGA-CDR progression-free interval) is a composite endpoint and not a pure recurrence measure.",
    "Individual patient confidence intervals are unavailable in v1; only cohort-level bootstrap metrics are reported.",
    "Gene selection used top 100 highest-variance training genes and does not establish biological or causal relevance.",
]


def _run_prediction(
    app_state,
    user: AuthenticatedUser,
    clinical: ClinicalInput,
    source: str,
    expression: dict[str, float],
    expression_scale: str,
    case_label: str | None,
    save_to_history: bool,
) -> PredictionResponse:
    predictor: Predictor = app_state.predictor
    manifest = predictor.manifest
    model_sha256: str = app_state.model_sha256
    store: AssessmentStore = app_state.store

    try:
        clean_label = sanitize_case_label(case_label)
        safety_warnings = validate_expression_scale_plausibility(expression, manifest["required_genes"])
        payload = {
            "clinical": clinical.model_dump(),
            "expression_scale": expression_scale,
            "expression": expression,
        }
        raw = predictor.predict(payload)
    except (ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None

    horizons = [
        HorizonPoint(
            days=h["days"],
            years=round(h["days"] / 365.25),
            pfi_event_risk=h["pfi_event_risk"],
            pfi_free_probability=h["pfi_free_probability"],
        )
        for h in raw["horizons"]
    ]
    now_iso = datetime.now(timezone.utc).isoformat()
    assessment_id = str(uuid.uuid4()) if save_to_history else None

    response = PredictionResponse(
        assessment_id=assessment_id,
        saved=False,
        storage_backend=store.backend_name,
        created_at=now_iso,
        case_label=clean_label,
        source=source,
        clinical=clinical,
        status=raw["status"],
        package_version=raw["package_version"],
        model_sha256=model_sha256,
        endpoint=raw["endpoint"],
        horizons=horizons,
        curve=raw["curve"],
        explanation=raw["explanation"],
        quality_notes=raw["quality_notes"],
        safety_warnings=safety_warnings,
    )

    if save_to_history and assessment_id:
        record = AssessmentRecord(
            assessment_id=assessment_id,
            owner_uid=user.uid,
            owner_email=user.email,
            created_at=now_iso,
            case_label=clean_label,
            source=source,
            clinical=clinical,
            horizons=horizons,
            log_relative_hazard=response.explanation.log_relative_hazard,
            factors=response.explanation.factors,
            quality_notes=response.quality_notes,
            safety_warnings=response.safety_warnings,
            package_version=response.package_version,
            model_sha256=model_sha256,
            endpoint=response.endpoint,
        )
        store.save(record)
        response.saved = True

    return response


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or load_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        sha = verify_model_integrity(cfg.model_dir, cfg.expected_model_sha256)
        predictor = Predictor(cfg.model_dir)
        synthetic_example = json.loads((cfg.model_dir / "synthetic_example.json").read_text(encoding="utf-8"))
        firebase_ready = init_firebase(cfg)
        store: AssessmentStore = FirestoreStore() if firebase_ready else LocalJsonStore(cfg.local_store_path)

        app.state.settings = cfg
        app.state.model_sha256 = sha
        app.state.predictor = predictor
        app.state.synthetic_example = synthetic_example
        app.state.firebase_ready = firebase_ready
        app.state.store = store
        yield

    app = FastAPI(
        title="Breast Cancer Prognosis API (Pre-Clinical)",
        version=cfg.app_version,
        description=(
            "Pre-clinical research API wrapping the multimodal TCGA-BRCA elastic-net Cox model. "
            "NOT validated or cleared for clinical decision-making."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
    def health(request: Request):
        return HealthResponse(
            status="ok",
            app_version=cfg.app_version,
            model_version=request.app.state.predictor.manifest["package_version"],
            model_sha256=request.app.state.model_sha256,
            auth_mode="firebase" if request.app.state.firebase_ready else "demo_local",
            storage_mode=request.app.state.store.backend_name,
        )

    @app.get("/api/v1/model/metadata", response_model=ModelMetadataResponse, tags=["model"])
    def model_metadata(request: Request):
        m = request.app.state.predictor.manifest
        return ModelMetadataResponse(
            package_version=m["package_version"],
            model=m["model"],
            model_sha256=request.app.state.model_sha256,
            endpoint=m["endpoint"],
            time_unit=m["time_unit"],
            status=m["status"],
            expression_scale=m["expression_scale"],
            required_genes=m["required_genes"],
            age_range=m["age_range"],
            sex_values=m["sex_values"],
            stage_values=m["stage_values"],
            horizons_days=m["horizons_days"],
            training_patients=m["training_patients"],
            training_events=m["training_events"],
            evaluation_note=m["evaluation_note"],
            exploratory_metrics=EXPLORATORY_METRICS,
            limitations=LIMITATIONS,
        )

    @app.get("/api/v1/examples/synthetic.csv", tags=["model"])
    def download_synthetic_csv(request: Request):
        csv_bytes = (request.app.state.settings.model_dir / "synthetic_expression.csv").read_bytes()
        return Response(
            content=csv_bytes,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="synthetic_expression.csv"'},
        )

    @app.post("/api/v1/predict", response_model=PredictionResponse, tags=["inference"])
    def predict(
        body: PredictRequest,
        request: Request,
        user: AuthenticatedUser = Depends(get_current_user),
    ):
        if body.source == "synthetic" and body.expression is None:
            expression = request.app.state.synthetic_example["expression"]
            scale = request.app.state.predictor.manifest["expression_scale"]
        else:
            if body.expression is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Expression values are required when source is 'custom'.",
                )
            expression = body.expression
            scale = body.expression_scale

        return _run_prediction(
            request.app.state,
            user=user,
            clinical=body.clinical,
            source=body.source,
            expression=expression,
            expression_scale=scale,
            case_label=body.case_label,
            save_to_history=body.save_to_history,
        )

    @app.post("/api/v1/predict/csv", response_model=PredictionResponse, tags=["inference"])
    async def predict_csv(
        request: Request,
        age_years: float = Form(...),
        sex: str = Form(...),
        stage: str = Form(...),
        confirm_scale: bool = Form(...),
        case_label: str | None = Form(None),
        save_to_history: bool = Form(True),
        file: UploadFile = File(...),
        user: AuthenticatedUser = Depends(get_current_user),
    ):
        if not confirm_scale:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Confirm that the uploaded CSV uses Xena HiSeqV2 log2(RSEM normalized counts + 1).",
            )
        if not (file.filename or "").lower().endswith(".csv"):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Only .csv files are accepted.",
            )
        raw_bytes = await file.read(cfg.max_upload_bytes + 1)
        if len(raw_bytes) > cfg.max_upload_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"CSV exceeds maximum size of {cfg.max_upload_bytes // (1024 * 1024)} MB.",
            )
        try:
            clinical = ClinicalInput(age_years=age_years, sex=sex, stage=stage)
            text = raw_bytes.decode("utf-8-sig")
            expression = read_expression_csv(io.StringIO(text))
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None

        scale = request.app.state.predictor.manifest["expression_scale"]
        return _run_prediction(
            request.app.state,
            user=user,
            clinical=clinical,
            source="csv_upload",
            expression=expression,
            expression_scale=scale,
            case_label=case_label,
            save_to_history=save_to_history,
        )

    @app.post("/api/v1/report/pdf", tags=["reports"])
    def generate_pdf_report(
        body: ReportRequest,
        request: Request,
        user: AuthenticatedUser = Depends(get_current_user),
    ):
        raw_result = {
            "package_version": body.prediction.package_version,
            "horizons": [h.model_dump() for h in body.prediction.horizons],
            "curve": [p.model_dump() for p in body.prediction.curve],
            "explanation": body.prediction.explanation.model_dump(),
            "quality_notes": list(body.prediction.quality_notes) + list(body.prediction.safety_warnings),
        }
        source_label = body.source
        if body.case_label:
            source_label = f"{source_label} | Tag: {body.case_label}"
        pdf_bytes = make_report(raw_result, body.clinical.model_dump(), source=source_label)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="breast_cancer_prognosis_preclinical.pdf"'},
        )

    @app.get("/api/v1/assessments", response_model=list[AssessmentRecord], tags=["history"])
    def list_assessments(
        request: Request,
        limit: int = 50,
        user: AuthenticatedUser = Depends(get_current_user),
    ):
        safe_limit = max(1, min(limit, 200))
        return request.app.state.store.list_for_user(user.uid, limit=safe_limit)

    @app.delete("/api/v1/assessments/{assessment_id}", tags=["history"])
    def delete_assessment(
        assessment_id: str,
        request: Request,
        user: AuthenticatedUser = Depends(get_current_user),
    ):
        deleted = request.app.state.store.delete_for_user(user.uid, assessment_id)
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found.")
        return {"deleted": True, "assessment_id": assessment_id}

    return app


app = create_app()
