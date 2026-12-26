"""Configuration and startup integrity verification for the Prognosis API."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_DIR = ROOT_DIR / "models" / "deployment" / "v1"
EXPECTED_COMBINED_SHA256 = "10b8246eb49c5dac65e40be62f16db054b49f214f11a61a9ca66101164a9a928"


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    model_dir: Path
    expected_model_sha256: str
    cors_origins: tuple[str, ...]
    allow_demo_mode: bool
    firebase_project_id: str | None
    firebase_credentials_path: str | None
    local_store_path: Path
    max_upload_bytes: int = 2 * 1024 * 1024  # 2 MB
    app_version: str = "1.0.0-preclinical"


def load_settings() -> Settings:
    raw_origins = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080",
    )
    origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
    model_dir = Path(os.getenv("MODEL_DIR", str(DEFAULT_MODEL_DIR)))
    expected_sha = os.getenv("EXPECTED_MODEL_SHA256", EXPECTED_COMBINED_SHA256).strip().lower()
    firebase_creds = os.getenv("FIREBASE_SERVICE_ACCOUNT_PATH") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    return Settings(
        model_dir=model_dir,
        expected_model_sha256=expected_sha,
        cors_origins=origins,
        allow_demo_mode=_parse_bool(os.getenv("ALLOW_DEMO_MODE"), default=True),
        firebase_project_id=os.getenv("FIREBASE_PROJECT_ID") or None,
        firebase_credentials_path=firebase_creds or None,
        local_store_path=Path(os.getenv("LOCAL_STORE_PATH", str(ROOT_DIR / "backend" / ".local_store.json"))),
    )


def compute_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_model_integrity(model_dir: Path, expected_sha256: str) -> str:
    model_path = model_dir / "combined.joblib"
    if not model_path.is_file():
        raise FileNotFoundError(f"Model artifact missing: {model_path}")
    actual = compute_sha256(model_path)
    if expected_sha256 and actual.lower() != expected_sha256.lower():
        raise RuntimeError(
            f"Model checksum mismatch for {model_path.name}: expected {expected_sha256}, got {actual}"
        )
    return actual
