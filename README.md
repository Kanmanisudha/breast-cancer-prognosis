<<<<<<< HEAD
# OncoPrognosis Workbench (Pre-Clinical Web Application)

> **Important:** Pre-clinical research prototype — **not validated or cleared for clinical diagnosis or treatment decisions.** Use synthetic or de-identified data only.

Full-stack web application wrapping the multimodal TCGA-BRCA breast cancer prognosis package (`src/prognosis/` and `models/deployment/v1/`) with:

- **Backend (`backend/`):** FastAPI REST API (`/api/v1`) with strict Pydantic validation, `combined.joblib` SHA-256 verification at startup, biological expression scale guardrails (rejecting negative z-scores or suspected raw counts), in-memory CSV parsing, ReportLab PDF report generation, and optional **Firebase Admin (Auth + Firestore)** with graceful local demo fallback.
- **Frontend (`frontend/`):** React + TypeScript + Vite with a clinical design system, interactive SVG PFI-free probability curve, log-hazard contribution chart, case history table, model validation transparency view, and Firebase Email/Password sign-in modal.
- **Deployment:** One-command `docker-compose.yml` (non-root Python 3.12 backend + Nginx reverse proxy frontend) plus `firestore.rules` and `FIREBASE_SETUP.md`.

## Quick Start (Local)

### 1. Backend
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
PYTHONPATH=src:backend uvicorn app.main:app --reload --port 8000
```
API docs: `http://127.0.0.1:8000/docs`

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### 3. Docker Compose (single command)
```bash
cp .env.example .env
docker compose up --build
```
Open `http://localhost:8080`.

### 4. Connecting Firebase
See [FIREBASE_SETUP.md](FIREBASE_SETUP.md).

## Running Tests
```bash
PYTHONPATH=src .venv/bin/pytest tests/ backend/tests/ -v
cd frontend && npm run build
```

## API Endpoints
| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Service status, SHA-256, auth & storage mode |
| `GET` | `/api/v1/model/metadata` | Model manifest, gene panel, exploratory metrics, limitations |
| `GET` | `/api/v1/examples/synthetic.csv` | Download sample 100-gene expression CSV |
| `POST` | `/api/v1/predict` | Run assessment (synthetic or JSON expression vector) |
| `POST` | `/api/v1/predict/csv` | Run assessment on uploaded single-sample CSV (in memory) |
| `POST` | `/api/v1/report/pdf` | Generate downloadable pre-clinical A4 PDF report |
| `GET` | `/api/v1/assessments` | List current user's saved non-PHI assessment summaries |
| `DELETE` | `/api/v1/assessments/{id}` | Delete an assessment owned by the current user |
