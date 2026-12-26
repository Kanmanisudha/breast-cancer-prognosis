"""Automated API tests for the pre-clinical prognosis FastAPI service."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import EXPECTED_COMBINED_SHA256, Settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path):
    cfg = Settings(
        model_dir=ROOT / "models" / "deployment" / "v1",
        expected_model_sha256=EXPECTED_COMBINED_SHA256,
        cors_origins=("http://localhost:5173",),
        allow_demo_mode=True,
        firebase_project_id=None,
        firebase_credentials_path=None,
        local_store_path=tmp_path / "store.json",
    )
    app = create_app(cfg)
    with TestClient(app) as tc:
        yield tc


def test_health_and_metadata(client: TestClient):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    data = h.json()
    assert data["status"] == "ok"
    assert data["model_sha256"] == EXPECTED_COMBINED_SHA256
    assert data["auth_mode"] == "demo_local"
    assert data["storage_mode"] == "local_json"
    assert data["investigational_only"] is True

    meta = client.get("/api/v1/model/metadata")
    assert meta.status_code == 200
    m = meta.json()
    assert len(m["required_genes"]) == 100
    assert m["training_patients"] == 860
    assert len(m["limitations"]) >= 4


def test_synthetic_prediction_and_history_lifecycle(client: TestClient):
    resp = client.post(
        "/api/v1/predict",
        json={
            "clinical": {"age_years": 58, "sex": "FEMALE", "stage": "II"},
            "source": "synthetic",
            "case_label": "DEMO-001",
            "save_to_history": True,
        },
    )
    assert resp.status_code == 200
    pred = resp.json()
    assert pred["saved"] is True
    assert pred["assessment_id"]
    assert len(pred["horizons"]) == 2
    assert round(pred["horizons"][0]["pfi_event_risk"] * 100, 1) == 7.1
    assert round(pred["horizons"][1]["pfi_event_risk"] * 100, 1) == 13.9

    # PDF generation
    pdf_resp = client.post(
        "/api/v1/report/pdf",
        json={
            "clinical": {"age_years": 58, "sex": "FEMALE", "stage": "II"},
            "source": "Synthetic example",
            "case_label": "DEMO-001",
            "prediction": pred,
        },
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")

    # History list and delete
    hist = client.get("/api/v1/assessments")
    assert hist.status_code == 200
    rows = hist.json()
    assert len(rows) == 1
    assert rows[0]["case_label"] == "DEMO-001"
    assert "expression" not in rows[0]  # Raw gene vectors are never persisted

    del_resp = client.delete(f"/api/v1/assessments/{pred['assessment_id']}")
    assert del_resp.status_code == 200
    assert client.get("/api/v1/assessments").json() == []


def test_csv_upload_matches_synthetic_json(client: TestClient):
    csv_bytes = (ROOT / "models" / "deployment" / "v1" / "synthetic_expression.csv").read_bytes()
    resp = client.post(
        "/api/v1/predict/csv",
        data={
            "age_years": "58",
            "sex": "FEMALE",
            "stage": "II",
            "confirm_scale": "true",
            "case_label": "CSV-CHECK",
            "save_to_history": "false",
        },
        files={"file": ("synthetic_expression.csv", csv_bytes, "text/csv")},
    )
    assert resp.status_code == 200
    pred = resp.json()
    assert pred["saved"] is False
    assert round(pred["horizons"][0]["pfi_event_risk"] * 100, 1) == 7.1
    assert round(pred["horizons"][1]["pfi_event_risk"] * 100, 1) == 13.9


def test_safety_guardrails(client: TestClient):
    example = json.loads((ROOT / "models" / "deployment" / "v1" / "synthetic_example.json").read_text())

    # Reject raw-count-like values
    raw_expr = dict(example["expression"])
    first_gene = next(iter(raw_expr))
    raw_expr[first_gene] = 5000.0
    r1 = client.post(
        "/api/v1/predict",
        json={"clinical": example["clinical"], "source": "custom", "expression": raw_expr, "save_to_history": False},
    )
    assert r1.status_code == 422
    assert "raw counts" in r1.json()["detail"].lower()

    # Reject negative z-scored values
    neg_expr = dict(example["expression"])
    neg_expr[first_gene] = -1.5
    r2 = client.post(
        "/api/v1/predict",
        json={"clinical": example["clinical"], "source": "custom", "expression": neg_expr, "save_to_history": False},
    )
    assert r2.status_code == 422
    assert "negative" in r2.json()["detail"].lower()

    # Reject email or long numeric ID in case label
    r3 = client.post(
        "/api/v1/predict",
        json={"clinical": example["clinical"], "source": "synthetic", "case_label": "patient@example.com"},
    )
    assert r3.status_code == 422

    r4 = client.post(
        "/api/v1/predict",
        json={"clinical": example["clinical"], "source": "synthetic", "case_label": "MRN 123456789"},
    )
    assert r4.status_code == 422


def test_demo_mode_disabled_fails_closed(tmp_path: Path):
    cfg = Settings(
        model_dir=ROOT / "models" / "deployment" / "v1",
        expected_model_sha256=EXPECTED_COMBINED_SHA256,
        cors_origins=("http://localhost:5173",),
        allow_demo_mode=False,
        firebase_project_id=None,
        firebase_credentials_path=None,
        local_store_path=tmp_path / "store.json",
    )
    with TestClient(create_app(cfg)) as tc:
        resp = tc.post(
            "/api/v1/predict",
            json={"clinical": {"age_years": 58, "sex": "FEMALE", "stage": "II"}, "source": "synthetic"},
        )
        assert resp.status_code == 503
