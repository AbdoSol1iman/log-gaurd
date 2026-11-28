#!/usr/bin/env python3
"""Create clearly-labelled DEMO artifacts for app development.

These artifacts exist only so the backend and UI can be built before the real
Stage 2 model is trained. The model is a small Random Forest fitted on synthetic
counts - not on HDFS - and every artifact says "demo": true. The UI must show a
"Demo data, not real results" badge while these are loaded.

Usage:
  python ml/make_demo_artifacts.py
  python ml/make_demo_artifacts.py --out-dir ml/artifacts_demo
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = REPO_ROOT / "ml" / "artifacts_demo"
DATASET_INFO = REPO_ROOT / "ml" / "artifacts" / "dataset_info.json"
EVENT_TEMPLATES = REPO_ROOT / "ml" / "artifacts" / "event_templates.json"
DEFAULT_EVENTS = [f"E{i}" for i in range(1, 30)]


def load_events() -> tuple[list[str], str]:
    if DATASET_INFO.exists():
        info = json.loads(DATASET_INFO.read_text(encoding="utf-8"))
        events = info.get("counts", {}).get("event_columns", [])
        if events:
            return list(events), str(DATASET_INFO)
    return DEFAULT_EVENTS, "built-in E1..E29 fallback"


def load_templates(events: list[str]) -> dict[str, str]:
    if EVENT_TEMPLATES.exists():
        raw = json.loads(EVENT_TEMPLATES.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return {event: str(raw.get(event, f"Event {event}")) for event in events}
    return {event: f"Event {event}" for event in events}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        default=str(DEFAULT_OUT),
        help="Artifact directory to create (default: ml/artifacts_demo)",
    )
    args = parser.parse_args()
    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    events, source = load_events()
    templates = load_templates(events)
    print(f"Event vocabulary: {len(events)} ids ({source})")

    # Synthetic counts. A few events carry a weak signal so scores are varied
    # enough to exercise the UI; this is not a model of HDFS.
    rng = np.random.default_rng(42)
    n_rows = 800
    counts = rng.poisson(0.8, size=(n_rows, len(events))).astype(np.int64)
    signal_columns = [i for i, event in enumerate(events) if event in {"E4", "E7", "E9", "E13"}]
    signal = counts[:, signal_columns].sum(axis=1) if signal_columns else counts.sum(axis=1)
    logits = -1.3 + 0.9 * signal
    probabilities = 1.0 / (1.0 + np.exp(-logits))
    labels = rng.binomial(1, probabilities)

    if labels.min() == labels.max():
        labels[::2] = 0
        labels[1::2] = 1

    frame = pd.DataFrame(counts, columns=events)
    model = RandomForestClassifier(
        n_estimators=200,
        max_depth=4,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(frame, labels)

    threshold = 0.5
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    joblib.dump(model, out_dir / "model.joblib")
    joblib.dump(None, out_dir / "transforms.joblib")

    (out_dir / "feature_columns.json").write_text(
        json.dumps(
            {
                "block_id_column": "BlockId",
                "event_ids": events,
                "has_unknown_bucket": False,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    (out_dir / "score_config.json").write_text(
        json.dumps(
            {
                "demo": True,
                "model_name": "demo-random-forest-synthetic",
                "score_definition": (
                    "RandomForestClassifier.predict_proba on synthetic demo counts; "
                    "higher means more anomalous."
                ),
                "score_kind": "predict_proba",
                "direction": "higher_is_anomalous",
                "calibration": None,
                "threshold": threshold,
                "threshold_selection": {
                    "split": "none",
                    "metric": "none",
                    "note": "Demo artifacts. No HDFS data was used.",
                },
                "created_at": created_at,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    (out_dir / "metrics.json").write_text(
        json.dumps(
            {
                "demo": True,
                "validation": None,
                "test": None,
                "note": (
                    "Demo artifacts have no evaluation metrics. The UI must show "
                    "'--' and the demo badge, not numbers."
                ),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    (out_dir / "dataset_info.json").write_text(
        json.dumps(
            {
                "demo": True,
                "note": "Synthetic demo artifacts. Not the HDFS_v1 dataset.",
                "real_dataset_info": str(DATASET_INFO) if DATASET_INFO.exists() else None,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    (out_dir / "event_templates.json").write_text(
        json.dumps(templates, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    (out_dir / "split.json").write_text(
        json.dumps(
            {
                "demo": True,
                "note": "The demo model uses synthetic rows, not a dataset split.",
                "seed": 42,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    (out_dir / "README.txt").write_text(
        "DEMO ARTIFACTS - NOT TRAINED ON HDFS\n"
        "Generated by ml/make_demo_artifacts.py for app development only.\n"
        "Replace this folder with ml/artifacts from ml/train.py before reporting results.\n",
        encoding="utf-8",
    )

    print(f"Wrote demo artifacts to {out_dir}")
    print("These are NOT results. The UI must label them as demo.")


if __name__ == "__main__":
    main()
