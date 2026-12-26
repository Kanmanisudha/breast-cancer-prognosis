"""Firestore assessment store with local JSON fallback for dev/demo mode.

Only non-PHI assessment metadata and prediction summaries are persisted.
Raw uploaded gene expression matrices/CSVs are NEVER stored.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Protocol

from .schemas import AssessmentRecord

COLLECTION_NAME = "assessments"


class AssessmentStore(Protocol):
    backend_name: str

    def save(self, record: AssessmentRecord) -> AssessmentRecord: ...
    def list_for_user(self, owner_uid: str, limit: int = 50) -> list[AssessmentRecord]: ...
    def delete_for_user(self, owner_uid: str, assessment_id: str) -> bool: ...


class LocalJsonStore:
    """Thread-safe local JSON store used when Firebase isn't configured yet."""

    backend_name = "local_json"

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("[]", encoding="utf-8")

    def _read_all(self) -> list[dict]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            return raw if isinstance(raw, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _write_all(self, rows: list[dict]) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def save(self, record: AssessmentRecord) -> AssessmentRecord:
        with self._lock:
            rows = self._read_all()
            rows.append(record.model_dump())
            self._write_all(rows)
        return record

    def list_for_user(self, owner_uid: str, limit: int = 50) -> list[AssessmentRecord]:
        with self._lock:
            rows = [r for r in self._read_all() if r.get("owner_uid") == owner_uid]
        rows.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        return [AssessmentRecord(**r) for r in rows[:limit]]

    def delete_for_user(self, owner_uid: str, assessment_id: str) -> bool:
        with self._lock:
            rows = self._read_all()
            remaining = [
                r for r in rows
                if not (r.get("owner_uid") == owner_uid and r.get("assessment_id") == assessment_id)
            ]
            deleted = len(remaining) != len(rows)
            if deleted:
                self._write_all(remaining)
        return deleted


class FirestoreStore:
    """Google Cloud Firestore repository enforcing per-user document ownership."""

    backend_name = "firestore"

    def __init__(self) -> None:
        from firebase_admin import firestore

        self._client = firestore.client()
        self._collection = self._client.collection(COLLECTION_NAME)

    def save(self, record: AssessmentRecord) -> AssessmentRecord:
        self._collection.document(record.assessment_id).set(record.model_dump())
        return record

    def list_for_user(self, owner_uid: str, limit: int = 50) -> list[AssessmentRecord]:
        from firebase_admin import firestore

        docs = (
            self._collection
            .where("owner_uid", "==", owner_uid)
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .limit(limit)
            .stream()
        )
        return [AssessmentRecord(**doc.to_dict()) for doc in docs]

    def delete_for_user(self, owner_uid: str, assessment_id: str) -> bool:
        ref = self._collection.document(assessment_id)
        snap = ref.get()
        if not snap.exists:
            return False
        data = snap.to_dict() or {}
        if data.get("owner_uid") != owner_uid:
            return False
        ref.delete()
        return True
