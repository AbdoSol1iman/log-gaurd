<p align="center">
  <img src="ml-logo.jpeg" alt="Log Gaurd — HDFS Anomaly Detector" width="460" />
</p>

<h1 align="center">Log Gaurd — HDFS Log Anomaly Detector</h1>

<p align="center">
  Block-level anomaly detection for HDFS logs powered by a trained Random Forest classifier, a FastAPI + SQLite backend, and a React dashboard.
</p>

---

## Overview

**Log Gaurd** scores per-block HDFS event count CSVs (`E1`–`E29`) as **Normal** or **Anomalous** using a pre-trained `scikit-learn` (`1.6.1`) Random Forest model (`model.joblib`).

- **Block-level scoring:** HDFS labels whole blocks, never single events.
- **Honest score semantics:** The model outputs an `anomaly_score` (`predict_proba[:, 1]`, higher = more anomalous), not a calibrated probability.
- **Artifact-driven threshold:** Decisions use `threshold` from `backend/artifacts/config.json` (`0.6683` when formatted to 4 decimals) or an optional user-supplied threshold per run.
- **Persistent history:** Uploads, progress, and per-block results are stored in SQLite (`backend/data/app.db`) and survive server restarts.

---

## Screenshots

### Anomaly Overview (Dashboard)
![Log Gaurd Dashboard](docs/screenshots/dashboard.png)

### Dataset Upload & Live Progress
![Log Gaurd Upload](docs/screenshots/upload.png)

### Block Detail (`E1`–`E29` Event Counts)
![Log Gaurd Block Detail](docs/screenshots/block-detail.png)

### Past Analyses (History)
![Log Gaurd History](docs/screenshots/history.png)

---

## Architecture & Repository Layout

```text
ml/
  eda.py                    Dataset verification and Stage 1 statistics
  model.joblib              Trained Random Forest classifier (scikit-learn 1.6.1)
  config.json               Feature order, threshold, split, seed, and test metrics
  artifacts/                dataset_info.json + event_templates.json
  samples/                  Sample CSV fixtures
backend/
  app/
    main.py                 FastAPI app creation, lifespan model loading, CORS
    config.py               Environment-driven settings
    model_store.py          Startup artifact validation and score prediction
    validation.py           UTF-8 CSV parsing and strict input contract checks
    db.py                   SQLite schema, batch inserts, and restart recovery
    routes.py               REST endpoints and chunked background scoring
    schemas.py              Pydantic v2 response and error models
  artifacts/                model.joblib and config.json served by the API
  tests/                    21 pytest unit, API, and reference-score tests
  requirements.txt          Pinned Python 3.12 dependencies
  README.md                 Detailed backend API reference
frontend/
  src/
    api.js                  Centralized API client (VITE_API_BASE, default :8000)
    model-context.jsx       Shared model metadata provider
    pages/                  DashboardPage, UploadPage, BlockDetailPage, HistoryPage
    components/             AppShell, SummaryCard, ScoreBar, StatusBadge,
                            TerminalBackground, MouseEffects, PageTransition
    styles/                 Design tokens (tokens.css) and UI styles (app.css)
docs/
  screenshots/              Screenshots captured from the running web app
```

---

## Dataset & Model Summary

- **Dataset:** `HDFS_v1` (Loghub) — `575,061` blocks (`558,223` normal, `16,838` anomalous, `2.928%` anomaly ratio), `29` event types (`E1`–`E29`), `11,175,629` total events.
- **Model:** `RandomForest` (`n_features_in_ == 29`, `scikit-learn==1.6.1`), `80/10/10` stratified split by block (`seed = 42`).
- **Stored Test Metrics (`backend/artifacts/config.json`):**
  - Precision: `0.9982195845697329`
  - Recall: `0.998812351543943`
  - F1: `0.9985158800831108`
  - PR-AUC: `0.9991502195548533`
  - Accuracy: `0.9999130540629836`

---

## Quick Start

### 1. Backend (Python 3.12)

```bash
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
cd ..

backend/.venv/bin/uvicorn backend.app.main:app --reload --port 8000
```

### 2. Frontend (Node 20+)

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>.

### 3. Run Tests & Production Build

```bash
# Backend test suite (21 tests: reference scores, validation, DB, API)
backend/.venv/bin/pytest backend/tests -v

# Frontend production build
cd frontend && npm run build
```

---

## API Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Service status, model name, feature count, threshold, sklearn version |
| `GET` | `/api/model` | Model metadata, `feature_columns`, `default_threshold`, `test_metrics` |
| `POST` | `/api/analyses` | Upload counts CSV + optional `threshold` (`202 Accepted`) |
| `GET` | `/api/analyses` | Saved analysis history, newest first |
| `GET` | `/api/analyses/{id}` | Poll status (`queued \| validating \| scoring \| saving \| done \| failed \| cancelled`), progress, and summary |
| `POST` | `/api/analyses/{id}/cancel` | Cancel an in-progress scoring job |
| `GET` | `/api/analyses/{id}/results` | Paged, sorted, and searchable (`q`, `flagged_only`) block scores |
| `GET` | `/api/analyses/{id}/blocks/{block_id}` | Per-block `anomaly_score`, `flagged`, `threshold_used`, and `E1`–`E29` counts (`has_sequence: false`) |

See [backend/README.md](backend/README.md) for full request/response examples and validation rules.

---

## Limits

- Counts only, so event order is ignored (`has_sequence: false`).
- Labels come from handcrafted rules in a single benchmark environment (`HDFS_v1`).
- The reported test metrics are for the owner's own split, where almost every test block has a count pattern also present in training; performance on completely new patterns is untested.
- The score is an `anomaly_score`, not a calibrated probability.

## Citations

- Xu, W., Huang, L., Fox, A., Patterson, D., & Jordan, M. I. (2009). *Detecting Large-Scale System Problems by Mining Console Logs*. SOSP 2009.
- Zhu, J., He, S., He, P., Liu, J., & Lyu, M. R. (2023). *Loghub: A Large Collection of System Log Datasets for AI-driven Log Analytics*. ISSRE 2023.
