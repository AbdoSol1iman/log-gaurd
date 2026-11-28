# HDFS Log Anomaly Detector: Project Guide and Agent Handoff Spec

Status: learning guide and implementation plan. No model has been trained, no results exist, and nothing here is a finished or graded deliverable. Every number in the UI mockups is demo data.

Unknowns (do not assume): deadline, hardware, team size, grading rubric, backend language choice. Fill these in at "Section 2: Decisions" before starting.

---

## 1. The idea in plain words

HDFS (Hadoop Distributed File System) writes a log line every time something happens to a data block: receiving it, replicating it, serving it, deleting it. Most blocks go through a normal sequence. Some blocks hit problems (exceptions, failed transfers, unexpected deletes).

The project: **given the sequence of events recorded for one block, predict whether that block is Normal or Anomalous.** Then wrap the model in a web app so a user can upload data, see which blocks were flagged, and inspect why.

Key facts about the data (from the loghub README for HDFS_v1):
- Logs come from a private cloud running benchmark workloads, with 11,175,629 log lines (1.47 GiB raw), about 38.7 hours.
- Lines are grouped into **traces by block id**. Each trace has a ground-truth label, **normal or anomaly, per block**, assigned by handcrafted rules.
- So the label belongs to the whole block, not to any single line or event. The UI and the report must never claim a single event "caused" an anomaly unless the model gives an explicit, justified explanation.

## 2. Decisions to make first

Write these down. A coding agent cannot guess them.

| Decision | Options | Default suggestion |
|---|---|---|
| Who trains the model? | (a) you, (b) a coding agent runs the notebook, you review, (c) no training, demo model only | (a)/(b) with a classical baseline first; see Section 6 |
| Backend language | Python (FastAPI) or Java (Spring Boot) | Your choice. If Spring Boot, it calls a small Python model service or loads an exported model. Python-only is simpler |
| Frontend | React (or any framework you already know) | Whatever you know best |
| Hardware | CPU laptop, free Colab/Kaggle GPU, university machine | A CPU laptop is enough for Stage 1 and 2 |
| Deadline / team / rubric | unknown | Ask the instructor, then trim scope to fit |

## 3. What you will deliver (outputs)

Minimum viable (must work end to end):
1. A trained baseline model file plus the script that created it.
2. An evaluation report: confusion matrix, precision, recall, F1, on a held-out test split.
3. A backend API that accepts block data and returns an anomaly score per block.
4. A web UI with: Dashboard (results table plus block detail), Upload and progress, History, and error/empty states.
5. A README explaining how to run everything and how the model was evaluated.

Stretch (only after the minimum works):
- A second, stronger model (sequence model) compared against the baseline.
- Threshold slider in the UI, saved runs in History.
- Parsing raw `HDFS.log` yourself instead of using the preprocessed files.

## 4. System overview

```
Dataset files -> preprocessing script -> per-block features
      -> training script (train / validation / test) -> artifacts (model, vocab, threshold, metrics)
      -> backend API (loads artifacts) <- web UI (upload, results, history)
```

### 4.1 Input contract (what the app accepts)

The app takes dataset-shaped block data, not raw log files. Two input kinds, and the app must detect which one it got:

| Kind | Required | What the UI can show |
|---|---|---|
| **Counts** | `block_id` plus one numeric column per event id in the model's vocabulary (for example `E1`..`E29`) | Score, flagged status, event counts. **No ordered sequence.** |
| **Traces** (optional, needed only for a sequence model) | `block_id` plus `events`, an ordered list of event ids | Everything above plus the ordered event list |

Rules:
- The UI shows the event sequence panel only if the upload was a traces file. For counts files, hide it and show counts only. Never invent or reorder events.
- Counts example (CSV):
  ```
  block_id,E1,E2,E3,...
  blk_-1608999687919862906,3,1,0,...
  ```
- Traces example (JSON lines):
  ```
  {"block_id": "blk_-1608999687919862906", "events": ["E5","E5","E22","E11","E9"]}
  ```
- The exact event id names must come from the training artifacts (`feature_columns.json`), taken from the real dataset files you download. Do not hardcode the examples above.

### 4.2 Schema validation (explicit, no silent fixes)

- Required columns missing from a counts file: **reject the upload** with an error naming the missing columns. Do not fill missing required columns with 0 silently.
- Extra or unknown columns: ignore them but list them in the analysis summary ("ignored columns: ...").
- Unknown event ids in a traces file: not in the training vocabulary. Count them per upload, show the number, and map them to a single `UNKNOWN` bucket only if training also defined one. Otherwise reject.
- Non-numeric or negative counts, duplicate `block_id`, empty file: reject with a clear message.
- Zero-valued columns that are present in the file are valid data, only absent required columns are an error.

### 4.3 Score contract

- The model returns an **anomaly score**. Do not call it a probability unless you calibrate it and show calibration results.
- Score definitions differ by model. A Logistic Regression or Random Forest gives a 0 to 1 class score. Isolation Forest gives a raw score that is not 0 to 1 by default. So **the training script must persist the score definition** (model name, how the score is computed, direction: higher means more anomalous, any rescaling or calibration step) and **the chosen threshold** in the artifacts. The backend and UI read the threshold from the artifacts. There is no universal 0.50. The 0.50 in the mockups is demo data.
- A user-adjustable threshold in the UI is allowed, but the default is the saved validation-selected threshold, and the UI must show which one is in use.

## 5. Dataset (verified sources)

- Download: `HDFS_v1.zip` (186.6 MB, md5 `76a24b4d9a6164d543fb275f89773260`) from the Zenodo record https://zenodo.org/records/8196385
- Direct file link seen in search results: https://zenodo.org/records/8196385/files/HDFS_v1.zip?download=1
- Project page and README: https://github.com/logpai/loghub/tree/master/HDFS
- Use **HDFS_v1 only.** HDFS_v2 is unlabelled (about 71M lines, 16 GB). HDFS_v3 (TraceBench) is a different trace dataset.
- Per the README, preprocessed files: `HDFS_templates.csv`, `anomaly_label.csv`, `Event_traces.csv`, `Event_occurrence_matrix.csv`, `HDFS.npz`, plus the raw log.
- Unverified until you unzip: exact folder layout and file sizes. A forum answer says `anomaly_label.csv` is in the zip, in a `preprocessed/` folder. Check yourself and record the real paths.
- Number of blocks and anomalies: not stated here. Compute them in Stage 1 and use your own numbers.
- License and citation: free for research or academic work. Cite the loghub repo and paper (Zhu et al., "Loghub", ISSRE 2023) and Xu et al., "Detecting Large-Scale System Problems by Mining Console Logs", SOSP 2009. Put the citation in your README.

**Which files to use:** start with `Event_occurrence_matrix.csv` (event counts per block) or `Event_traces.csv` (event sequence per block) plus `anomaly_label.csv` (block id to Normal/Anomaly). Ignore the raw log at first.

## 6. Can you train the model yourself? Yes, in stages

You do not need to be a machine learning expert. Each stage ends with a check. Stop at the stage your deadline allows. Later stages are optional. You write the code yourself or with a coding agent, and this guide gives the steps and checks, not finished code.

### Stage 0: Environment
- Python 3.10+, a virtual environment, and `pandas`, `numpy`, `scikit-learn`, `matplotlib`, `jupyter`, `joblib`. Add `torch` only for Stage 3.
- Verify: `python -c "import sklearn, pandas; print('ok')"` prints `ok`.

### Stage 1: Understand the data (no model yet)
- Load the label file and the event files. Join them on block id.
- Compute and record: number of blocks, number of anomalous blocks, anomaly ratio, number of distinct event types, distribution of events per block.
- Verify: every block id in the features has exactly one label, and the numbers in your README are the ones your script printed. The classes are imbalanced, so accuracy alone is misleading. Say so in the report.

### Stage 2: Baseline model (the one to do)

**Split into three sets, by block, stratified by label, fixed seed:** train, validation, test (for example 60/20/20, your choice, written in the README). The dataset has no official split. Never split by log line, because that leaks blocks across sets.

**Fit everything on train only.** This includes the event vocabulary and column order, any scaling or normalization, and any imputation. Apply the saved transforms to validation and test without refitting.

**Validation is for choices.** Use it to compare models (Logistic Regression, Random Forest, optional Isolation Forest), tune hyperparameters, and select the decision threshold (for example the one maximizing F1 or meeting a recall target, state which). Isolation Forest is unsupervised: fit it on train (optionally normal blocks only), and still choose its threshold on validation.

**Test is touched once.** After the model and threshold are frozen, compute test metrics one time: precision, recall, F1 for the anomaly class, confusion matrix, PR-AUC. Do not go back and tune after seeing test results. If you do, say so in the report.

**Reference rows:** also report "predict everything Normal" and a random scorer. These show what the model must beat.

**Honest results:** report whatever you get. A baseline that does not beat a trivial reference, or a sequence model that does not beat the baseline, is a valid finding. Explain it, do not hide it. Do not claim results in advance.

Save the artifacts listed in Section 6.1.

- Verify: re-load the saved artifacts in a fresh process and reproduce the same validation and test metrics.

### 6.1 Artifact manifest (`ml/artifacts/`)

| File | Contents |
|---|---|
| `model.joblib` | The trained model |
| `feature_columns.json` | Ordered event ids from the training vocabulary, plus whether an `UNKNOWN` bucket exists |
| `transforms.joblib` | Fitted scaler or other transforms, if any (can be empty) |
| `score_config.json` | Model name, how the score is computed, direction, any calibration, and the **chosen threshold** with how it was chosen (metric, split) |
| `metrics.json` | Validation and test metrics, split sizes, anomaly counts per split, seed, date, library versions |
| `split_ids.json` or the seed and rule | So the split can be reproduced |
| `dataset_info.json` | Source URL, zip md5, file paths used |

### Stage 3 (optional): Sequence model
- Idea: an LSTM that reads the ordered event sequence of a block. Two framings: next-event prediction trained on normal blocks only (DeepLog style), or supervised sequence classification.
- Needs `Event_traces.csv` ordering, padding or truncation rules, a vocabulary fitted on train only, and ideally a GPU (free Colab or Kaggle). Same train/validation/test rules as Stage 2. A sequence model also needs traces as app input (see Section 4.1).
- Verify: compare against the Stage 2 baseline on the same test split. Report the real outcome.
- You can skip this stage.

### Stage 4 (optional): Raw log parsing
- Parse `HDFS.log` into templates (a log parser such as Drain), extract the block id from each line, group by block id, build features. Verify against the provided preprocessed files by checking that template counts roughly match.

### If you decide not to train at all
Use a clearly labelled demo model (a stub returning fixed scores) so the app can be built and shown. Label it "demo, not trained" in the UI and report. Never present demo numbers as results.

### 6.2 How you train the baseline yourself, step by step (no full code)

1. Unzip `HDFS_v1.zip`, find the label file and the counts or traces file, write their paths in `dataset_info.json`.
2. Read both with pandas. Check one row of each against the dataset README.
3. Merge on block id. Print counts per label.
4. Split three ways by block, stratified. Print counts per label in each split.
5. Fit the vocabulary and columns from train. Build matrices for all three splits with that same vocabulary.
6. Fit a Logistic Regression on train. Score validation. Pick a threshold on validation. Write down the validation precision and recall.
7. Repeat for a Random Forest. Pick the better model on validation by the metric you stated in advance.
8. Freeze model and threshold. Evaluate on test once. Save artifacts and the report.
9. Re-run from a fresh Python process to confirm you get the same numbers.

If any step is unclear, ask a coding agent to explain that step and write only that step, then read the code and run it yourself.

## 7. Backend spec (for a coding agent)

API (suggested, JSON):
- `POST /api/analyses` upload CSV or JSON of block rows, optional `threshold`. Returns `analysis_id`, status.
- `GET /api/analyses/{id}` status and progress (checked, grouped, scoring, done, failed).
- `GET /api/analyses/{id}/results` list of `{block_id, score, flagged}`, paging and sorting.
- `GET /api/analyses/{id}/blocks/{block_id}` the block's event info and score.
- `GET /api/analyses` history: file name, date, blocks, flagged count, threshold.
- `GET /api/health`.

Rules:
- Validate input exactly as in Section 4.2. Return a clear, specific error instead of crashing. The mockup shows a 50 MB limit, a placeholder you can change.
- Load artifacts once at startup (Section 6.1). Align uploaded columns to `feature_columns.json` by name, never by position.
- Use the threshold from `score_config.json` as the default. Return the score definition name in the analysis summary.
- Store analyses (SQLite is enough). Long scoring runs in a background task, and the UI polls progress.
- "No anomalies flagged" is a valid result, not an error.
- Block detail returns counts always, and the ordered event list only when the upload was a traces file.
- Do not expose per-event "unusual" labels. Explanations, if you add them, are labelled model-derived hints.

### Acceptance steps for the backend
1. Start the service with the real artifacts, `GET /api/health` returns ok and the model name.
2. Upload a small counts file made from 20 real blocks. Scores match the offline scoring from the training environment for the same rows.
3. Upload a file missing one required column. Expect a rejection naming that column.
4. Upload a file with an extra column. Expect success and the column listed as ignored.
5. Upload a counts file. Block detail shows no sequence. Upload a traces file (only if supported). Block detail shows the sequence.
6. Upload a file where nothing is flagged. Expect a normal result with zero flagged.
7. Restart the service. History is still there.

Tests a coding agent should write: input validation, column alignment, score ordering, a known tiny file with an expected flagged count, empty-result handling.

## 8. Frontend spec

Five screens (concept designs exist in Figma, as editable SVG-derived concepts without auto-layout or prototype links, so rebuild them as real components):
1. Dashboard: summary cards (blocks analysed, flagged, threshold, test-set metrics), results table (block id, status, score bar), block detail panel.
2. Upload and progress: drop zone, expected format box, step progress with cancel.
3. Block detail: score against the saved threshold, event counts, event sequence only when the upload had traces, and a how-to-read note. Say "HDFS labels whole blocks, not single events".
4. History: past analyses, empty state.
5. States: file could not be read, no anomalies flagged, scoring in progress.

Content rules: "anomaly score", never "probability". Test-set metrics show real numbers only after you have evaluated them, and show "--" until then. Demo data must be visibly marked as demo. Dark charcoal theme, bold headings.

## 9. Build order (so something always works)

1. Stage 0 and 1 (environment, data understanding).
2. Stage 2 baseline plus saved artifacts.
3. Backend with the real baseline model, tested with a small sample file.
4. Frontend wired to the backend, starting with Upload then Dashboard.
5. History, error and empty states.
6. Evaluation write-up and README.
7. Only then: Stage 3 or Stage 4.

## 10. Verification checklist

- [ ] Dataset downloaded, md5 matches, file paths recorded.
- [ ] Block and anomaly counts computed by you and stated in the report.
- [ ] Train/validation/test split written down, seeded, reproducible, no block in more than one set.
- [ ] Vocabulary, scaling and other transforms fitted on train only.
- [ ] Model and threshold chosen on validation. Test evaluated once after freezing.
- [ ] Artifacts saved per the manifest, including score definition and threshold.
- [ ] Test metrics produced once from saved artifacts, with trivial reference rows. Results reported as measured, including disappointing ones.
- [ ] Missing-column, extra-column and counts-only uploads behave as in Section 4.2 and the backend acceptance steps.
- [ ] Backend loads the model and reproduces offline predictions for a sample.
- [ ] UI shows real metrics only where measured, otherwise "--".
- [ ] Error, empty and no-anomaly states work.
- [ ] README has run instructions, citations and honest limits.

## 11. Limits to state in your report

- Labels come from handcrafted rules, not human review of every block.
- The data is from one benchmark environment. Results may not carry over to other systems.
- The app takes preprocessed block data, not raw logs (unless you do Stage 4).
- Metrics apply to your own split, so compare with published numbers only with care.

## 12. Instructions for coding agents

- Read Sections 4 to 8 and 10 first. Do not invent results, metrics or dataset counts. Compute and print them.
- Keep training code in scripts or notebooks under `ml/`, the API under `backend/`, the UI under `frontend/`. Save artifacts to `ml/artifacts/`.
- Pin dependency versions. Set random seeds. Add a command that runs the whole pipeline from the raw download.
- Ask the owner before choosing the backend language, adding paid services, or sharing data externally.
- The owner must understand and be able to explain every part. Prefer simple code with comments over clever code. This is a learning project, so explain the choices in the README.

## 13. Where to ask for help

If the instructor or rubric requires something this guide leaves out (a specific model type, report format, team split, presentation), follow that and adjust the stages above.
