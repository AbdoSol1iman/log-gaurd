# Log Gaurd — FastAPI Backend

FastAPI service that scores per-block HDFS event count CSVs using a pre-trained `scikit-learn` (`1.6.1`) Random Forest model.

## Setup & Run

Create and activate the Python 3.12 virtual environment (`backend/.venv`):

```bash
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv/bin/python -r requirements.txt
```

Place `model.joblib` and `config.json` in `backend/artifacts/`, then start the API from the repository root:

```bash
backend/.venv/bin/uvicorn backend.app.main:app --reload --port 8000
```

### Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `ARTIFACT_DIR` | `backend/artifacts` | Directory containing `model.joblib` and `config.json` |
| `DB_PATH` | `backend/data/app.db` | SQLite database file |
| `MAX_UPLOAD_MB` | `50` | Maximum CSV upload size in megabytes |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:5173` | Comma-separated allowed origins |

## Running Tests

```bash
backend/.venv/bin/pytest backend/tests
```

> Reference and live-artifact API tests skip automatically until `backend/artifacts/model.joblib`, `backend/artifacts/config.json`, `backend/tests/fixtures/sample_20_blocks.csv`, and `backend/tests/fixtures/expected_scores_20_blocks.csv` are present.

## Model & Threshold Loading

- Loaded **once at startup** in the FastAPI lifespan (`backend/app/model_store.py`).
- Startup checks verify `len(feature_columns) == model.n_features_in_`, no duplicate `feature_columns`, finite numeric `threshold`, and `scikit-learn==1.6.1` (logging a warning on mismatch).
- Sets `model.n_jobs = 1` to avoid thread oversubscription.
- `joblib.load` is used **only** on the trusted `backend/artifacts/model.joblib` file.

## Input Contract & Validation

- Accepts UTF-8 **counts CSV** only (traces/sequences are not supported).
- Requires `block_id` (`BlockId` / `blockid` accepted case-insensitively and normalized) plus every column in `config.json` `feature_columns` matched **by name** (column order does not matter).
- Rejects empty files, invalid CSVs, missing columns (naming every missing column), duplicate/empty `block_id`, non-numeric/NaN/negative/non-integer counts (`3.0` is accepted; `2.5` is rejected with column and row), and files over `MAX_UPLOAD_MB` (HTTP 413).
- Extra columns (e.g. `Label`, `Type`) are ignored and listed in `ignored_columns`.

## Endpoints

1. **`GET /api/health`**
   - Request: `curl http://localhost:8000/api/health`
   - Response (`200`): `{"status":"ok","model_name":"RandomForestClassifier","n_features":29,"threshold":0.5,"sklearn_version":"1.6.1"}`
2. **`GET /api/model`**
   - Request: `curl http://localhost:8000/api/model`
   - Response (`200`): `{"model_name":"...","score_definition":"...","feature_columns":["E1",...],"default_threshold":0.5,"split":{},"seed":42,"test_metrics":{}}`
3. **`POST /api/analyses`**
   - Request: `curl -F file=@sample_20_blocks.csv -F threshold=0.5 http://localhost:8000/api/analyses`
   - Response (`202`): `{"analysis_id":"...","status":"queued"}`
4. **`GET /api/analyses/{id}`**
   - Request: `curl http://localhost:8000/api/analyses/<id>`
   - Response (`200`): `{"analysis_id":"...","status":"done","progress":100,"step":"Results ready","n_blocks":20,"n_flagged":5,"threshold_used":0.5,"threshold_source":"saved","score_definition":"...","ignored_columns":[],"error":null}`
5. **`POST /api/analyses/{id}/cancel`**
   - Request: `curl -X POST http://localhost:8000/api/analyses/<id>/cancel`
   - Response (`200`): `{"analysis_id":"...","status":"cancelled"}`
6. **`GET /api/analyses/{id}/results?page=1&page_size=50&sort=score_desc&flagged_only=false&q=`**
   - Request: `curl "http://localhost:8000/api/analyses/<id>/results?sort=score_desc"`
   - Response (`200`): `{"analysis_id":"...","page":1,"page_size":50,"total":20,"items":[{"block_id":"blk_1","anomaly_score":0.92,"flagged":true}]}`
7. **`GET /api/analyses/{id}/blocks/{block_id}`**
   - Request: `curl http://localhost:8000/api/analyses/<id>/blocks/blk_1`
   - Response (`200`): `{"block_id":"blk_1","anomaly_score":0.92,"flagged":true,"threshold_used":0.5,"counts":{"E1":3,...},"has_sequence":false}`
8. **`GET /api/analyses`**
   - Request: `curl http://localhost:8000/api/analyses`
   - Response (`200`): `[{"analysis_id":"...","filename":"sample_20_blocks.csv","created_at":"...","status":"done","n_blocks":20,"n_flagged":5,"threshold_used":0.5,"threshold_source":"saved"}]`

## Limits

- Counts only, so event order is ignored.
- Labels come from handcrafted rules and the data from one benchmark environment.
- The reported test metrics are for the owner's own split, where almost every test block has a count pattern also present in training, so performance on completely new patterns is untested.
- The score is an `anomaly_score`, not a calibrated probability.

## Citations

- Xu, W., Huang, L., Fox, A., Patterson, D., & Jordan, M. I. (2009). *Detecting Large-Scale System Problems by Mining Console Logs*. SOSP 2009.
- Zhu, J., He, S., He, P., Liu, J., & Lyu, M. R. (2023). *Loghub: A Large Collection of System Log Datasets for AI-driven Log Analytics*. ISSRE 2023.
