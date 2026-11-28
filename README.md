# HDFS Log Anomaly Detector

Block-level anomaly detection for HDFS logs, wrapped in a small web app.

**Status: Day 1 scaffold.** The dataset is downloaded and verified, Stage 1 EDA has
run, and the API + UI shell work against **labelled synthetic demo artifacts**.
No model has been trained on HDFS yet and there are no evaluation numbers. Every
score shown by the demo model is demo data, and the UI marks it as such.

## What the app will do

Given the events recorded for one HDFS block, predict whether the block is
**Normal** or **Anomalous**. A user uploads per-block counts, sees which blocks
were flagged, and can inspect a block's score and event counts.

The label belongs to the **whole block**, never to a single event. The model
returns an **anomaly score**; it is not called a probability unless calibrated.
The decision threshold is loaded from the training artifacts, not hardcoded.

## Repository layout

```
ml/
  eda.py                    Stage 1 dataset checks and statistics
  make_demo_artifacts.py    clearly-labelled demo model (not HDFS)
  artifacts/                dataset_info.json + event_templates.json (real)
  artifacts_demo/           synthetic demo model used by the app today
  samples/                  counts_20.csv + labels for acceptance tests
backend/
  app/artifacts.py          artifact loading, schema alignment, scoring
  app/main.py               FastAPI app: /api/health, /api/model
  tests/                    pytest contracts
frontend/
  src/pages/                Dashboard, Upload, History, Block detail
  src/components/           shell, cards, badges, score bar, notes
  src/styles/               design tokens and layout
```

Training code will live in `ml/`, the API in `backend/`, the UI in `frontend/`,
and real artifacts in `ml/artifacts/`.

## Data

HDFS_v1 from loghub:

- Zenodo: <https://zenodo.org/records/8196385>
- Project page: <https://github.com/logpai/loghub/tree/master/HDFS>
- `HDFS_v1.zip`, 186.6 MB, MD5 `76a24b4d9a6164d543fb275f89773260`

The local copy used while building this is:

```
/home/dev911/Downloads/My-agriTech-Paper/Project/HDFS_v1
```

Use `HDFS_v1` only. `HDFS_v2` is unlabelled and `HDFS_v3` is a different dataset.

### What Stage 1 found

These are the values printed by `ml/eda.py`, and the ones to use in the report:

| Item | Value |
|---|---:|
| Blocks | 575,061 |
| Normal blocks | 558,223 |
| Anomalous blocks | 16,838 |
| Anomaly ratio | 2.928% |
| Event types | 29 (`E1`..`E29`) |
| Total events | 11,175,629 |
| Events per block | min 2, median 19, mean 19.43, p95 28, max 298 |
| Constant event column | `E22` (always 1) |

The label join is 1:1 with no missing blocks, and the free-text `Label` column in
`Event_occurrence_matrix.csv` (`Success`/`Fail`) agrees with `anomaly_label.csv`
in every row. That column and `Type` are **target-derived**: they are never used
as features or accepted as upload input. The upload validator will report them
as ignored columns.

## Setup

Requirements: Python 3.10+ and Node 20+ (verified with Python 3.14 and Node 22).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

On the development machine the venv was created with
`--system-site-packages` to reuse the installed scientific stack. A clean venv
works with the pinned requirements too.

### 1. Run Stage 1 EDA

```bash
export HDFS_DATA_DIR=/path/to/HDFS_v1
.venv/bin/python ml/eda.py --data-dir "$HDFS_DATA_DIR"
```

The script points at `preprocessed/` automatically when given the dataset root.
It writes:

- `ml/artifacts/dataset_info.json` — source, MD5, paths, counts, checks
- `ml/artifacts/event_templates.json` — `E1` → human-readable template, for the UI
- `ml/samples/counts_20.csv` — 20 real blocks, counts only (upload fixture)
- `ml/samples/counts_20_labels.csv` — labels for those blocks (not uploaded)

Review the printed numbers before moving on. If they differ from the table above,
stop and investigate.

### 2. Create the demo artifacts (temporary)

```bash
.venv/bin/python ml/make_demo_artifacts.py
```

This fits a small Random Forest on **synthetic counts**, not HDFS. It exists so
the API and UI can be built before Stage 2. `score_config.json` and
`metrics.json` mark it `"demo": true`, and the UI shows a demo badge. Do not
report its scores or treat them as model results.

### 3. Run the API

```bash
.venv/bin/python -m uvicorn backend.app.main:app --reload --port 8000
```

`python -m uvicorn` is used because the venv reuses the system uvicorn package,
so its console script is not on the venv's `PATH`.

Check it:

```bash
curl http://127.0.0.1:8000/api/health
curl http://127.0.0.1:8000/api/model
```

Artifact selection:

1. `ARTIFACTS_DIR`, if set
2. `ml/artifacts`, if it has the complete set
3. `ml/artifacts_demo`, otherwise

So after Stage 2 training, restart the API and it will pick up the real model.
The health response includes `demo` and `artifacts_dir` so this is visible.

### 4. Run the UI

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` to `127.0.0.1:8000`.

```bash
npm run build       # production build check
```

### 5. Backend tests

```bash
.venv/bin/python -m pytest backend/tests -q
```

The current suite covers the health/model contracts, missing artifacts, feature
alignment by name, target-derived columns, and negative/non-numeric counts.

## Design

The Figma file is the visual source of truth:
<https://www.figma.com/design/A1Fd0QwbM4xLbX2kDvJYud/Untitled>

The shell uses tokens sampled from it: charcoal surfaces, periwinkle accent
`#8C9BFF`, coral `#FB7167`, green `#3DDC97`, amber `#FCB022`. The five screens are
Dashboard, Block detail, Upload/progress, History, and the error/empty states.

Rules carried into the UI:

- "Anomaly score", never "probability"
- Threshold shown from artifacts, with a marker on the score scale
- Event counts and templates from artifacts; no invented events
- The sequence panel appears only for a traces upload (deferred)
- Demo data is visibly marked; missing metrics show `--`

## What is done on Day 1

- [x] Dataset MD5 and file layout verified
- [x] Label/feature join checked; dataset statistics computed
- [x] `dataset_info.json` and `event_templates.json` written
- [x] 20-block real sample for backend acceptance
- [x] Demo artifacts, explicitly marked
- [x] Artifact loader with strict column alignment and count validation
- [x] `GET /api/health` and `GET /api/model`
- [x] 9 backend tests passing
- [x] React shell, design tokens, Dashboard/Upload/History/Block detail placeholders
- [x] Production frontend build passes

## Next (Day 2 onward)

1. `ml/train.py`: seeded 60/20/20 split by block, train-only vocabulary and
   transforms, LogReg + Random Forest, threshold on validation, test once,
   artifacts.
2. Upload endpoint + background scoring + SQLite analyses.
3. Results table, search/pagination, block detail, history.
4. Error, empty, and no-anomaly states.
5. Traces upload and the ordered sequence panel (after the checkpoint).
6. Evaluation write-up and README finalisation.

## Evaluation rules (for Stage 2)

- Split by **block**, stratified by label, fixed seed; no block in two sets.
- Fit the vocabulary, scaling, and any imputation on **train only**.
- Use validation for model choice and threshold; touch test **once** after freezing.
- Report precision, recall, F1 for the anomaly class, confusion matrix, and PR-AUC.
- Include "predict everything Normal" and a random scorer as reference rows.
- Report what was measured, including disappointing results.

No metrics are claimed yet. `metrics.json` for the demo has `null` test metrics,
and the Dashboard shows `--`.

## Limits to state in the report

- HDFS labels come from handcrafted rules, not human review of every block.
- The data comes from one benchmark environment; results may not transfer.
- The app takes preprocessed per-block data, not raw logs (until optional Stage 4).
- Metrics will apply only to our own split; compare with published numbers carefully.

## Citations

- Wei Xu, Ling Huang, Armando Fox, David Patterson, Michael Jordan. "Detecting
  Large-Scale System Problems by Mining Console Logs." SOSP 2009.
- Jieming Zhu, Shilin He, Pinjia He, Jinyang Liu, Michael R. Lyu. "Loghub: A Large
  Collection of System Log Datasets for AI-driven Log Analytics." ISSRE 2023.

The dataset is free to use for research and academic work.
