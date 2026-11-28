#!/usr/bin/env python3
"""Stage 1: understand HDFS_v1 before training anything.

This script reads the preprocessed HDFS_v1 files, checks that the labels and
the per-block event counts line up, computes the dataset statistics, and writes:

  ml/artifacts/dataset_info.json   metadata for the report and the backend
  ml/artifacts/event_templates.json  E1 -> human-readable template (for the UI)
  ml/samples/counts_20.csv        20 real blocks, counts only (upload fixture)
  ml/samples/counts_20_labels.csv labels for those 20 blocks (not uploaded)

It never trains a model and never modifies the dataset.

Usage:
  python ml/eda.py --data-dir /path/to/HDFS_v1/preprocessed
  python ml/eda.py --data-dir /path/to/HDFS_v1          # auto-finds preprocessed/
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_MD5 = "76a24b4d9a6164d543fb275f89773260"
EVENT_RE = re.compile(r"^E(\d+)$")

LABEL_FILE = "anomaly_label.csv"
MATRIX_FILE = "Event_occurrence_matrix.csv"
TRACES_FILE = "Event_traces.csv"
TEMPLATES_FILE = "HDFS.log_templates.csv"
NPZ_FILE = "HDFS.npz"


class EdaError(RuntimeError):
    """A problem that stops the EDA before it can produce sensible output."""


def fail(message: str) -> None:
    raise EdaError(message)


def check(condition: bool, message: str, failures: list[str]) -> bool:
    if condition:
        print(f"  [ok]   {message}")
    else:
        print(f"  [FAIL] {message}")
        failures.append(message)
    return condition


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def find_zip(data_dir: Path, explicit: str | None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    candidates.extend(
        [
            data_dir.parent / "HDFS_v1.zip",
            data_dir.parent.parent / "HDFS_v1.zip",
        ]
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    return None


def event_columns(columns: list[str]) -> list[str]:
    found: list[tuple[int, str]] = []
    for column in columns:
        match = EVENT_RE.match(column)
        if match:
            found.append((int(match.group(1)), column))
    return [column for _, column in sorted(found)]


def read_csv(path: Path, **kwargs) -> pd.DataFrame:
    if not path.exists():
        fail(f"Missing required file: {path}")
    return pd.read_csv(path, **kwargs)


def print_header(data_dir: Path) -> None:
    print("HDFS_v1 - Stage 1 EDA")
    print(f"Data dir: {data_dir}")
    print()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        default=os.environ.get("HDFS_DATA_DIR"),
        help="HDFS_v1 folder or its preprocessed/ folder (or set HDFS_DATA_DIR)",
    )
    parser.add_argument(
        "--out-dir",
        default=str(REPO_ROOT / "ml" / "artifacts"),
        help="Where dataset_info.json and event_templates.json are written",
    )
    parser.add_argument(
        "--samples-dir",
        default=str(REPO_ROOT / "ml" / "samples"),
        help="Where the 20-block sample files are written",
    )
    parser.add_argument(
        "--zip",
        default=None,
        help="Optional path to HDFS_v1.zip for the MD5 check",
    )
    args = parser.parse_args()

    if not args.data_dir:
        fail(
            "No data directory. Pass --data-dir /path/to/HDFS_v1/preprocessed "
            "or set HDFS_DATA_DIR."
        )

    data_dir = Path(args.data_dir).expanduser().resolve()
    if (data_dir / "preprocessed" / LABEL_FILE).exists():
        data_dir = data_dir / "preprocessed"
    if not data_dir.is_dir():
        fail(f"Not a directory: {data_dir}")

    out_dir = Path(args.out_dir).expanduser().resolve()
    samples_dir = Path(args.samples_dir).expanduser().resolve()

    print_header(data_dir)

    label_path = data_dir / LABEL_FILE
    matrix_path = data_dir / MATRIX_FILE
    traces_path = data_dir / TRACES_FILE
    templates_path = data_dir / TEMPLATES_FILE
    npz_path = data_dir / NPZ_FILE
    raw_log_path = data_dir.parent / "HDFS.log"

    for required in (label_path, matrix_path, templates_path):
        if not required.exists():
            fail(f"Missing required dataset file: {required}")

    failures: list[str] = []

    print("Files")
    labels = read_csv(label_path, dtype={"BlockId": "string"})
    matrix = read_csv(matrix_path, dtype={"BlockId": "string"})
    templates = read_csv(
        templates_path, dtype={"EventId": "string", "EventTemplate": "string"}
    )
    print(f"  labels      {label_path}  ({len(labels):,} rows)")
    print(f"  matrix      {matrix_path}  ({len(matrix):,} rows)")
    print(f"  templates   {templates_path}  ({len(templates):,} rows)")
    print()

    print("Schema and label checks")
    check(
        {"BlockId", "Label"}.issubset(labels.columns),
        "anomaly_label.csv has BlockId and Label columns",
        failures,
    )
    check(
        {"BlockId", "Label"}.issubset(matrix.columns),
        "Event_occurrence_matrix.csv has BlockId and Label columns",
        failures,
    )
    check(
        {"EventId", "EventTemplate"}.issubset(templates.columns),
        "HDFS.log_templates.csv has EventId and EventTemplate columns",
        failures,
    )

    events = event_columns(list(matrix.columns))
    check(len(events) > 0, f"event columns detected: {len(events)}", failures)
    if not events:
        fail("No event columns (E1, E2, ...) found in the matrix.")

    valid_labels = {"Normal", "Anomaly"}
    observed_labels = set(labels["Label"].dropna().unique())
    check(
        observed_labels <= valid_labels,
        f"label values are Normal/Anomaly (observed: {sorted(observed_labels)})",
        failures,
    )
    check(
        int(labels["BlockId"].isna().sum()) == 0,
        "no null block ids in the label file",
        failures,
    )
    check(
        int(labels["Label"].isna().sum()) == 0,
        "no null labels",
        failures,
    )

    duplicate_labels = int(labels["BlockId"].duplicated().sum())
    duplicate_matrix = int(matrix["BlockId"].duplicated().sum())
    check(duplicate_labels == 0, "block ids are unique in the label file", failures)
    check(duplicate_matrix == 0, "block ids are unique in the matrix", failures)

    if duplicate_labels or duplicate_matrix:
        fail("Duplicate block ids make the join ambiguous; fix the data first.")

    merged = labels.merge(
        matrix[["BlockId", "Label", "Type"]].rename(
            columns={"Label": "matrix_label", "Type": "matrix_type"}
        ),
        on="BlockId",
        how="outer",
        validate="one_to_one",
        indicator=True,
    )
    only_labels = int((merged["_merge"] == "left_only").sum())
    only_matrix = int((merged["_merge"] == "right_only").sum())
    check(only_labels == 0, "every labelled block exists in the matrix", failures)
    check(only_matrix == 0, "every matrix block has a label", failures)

    matrix_map = {"Success": "Normal", "Fail": "Anomaly"}
    mapped = merged["matrix_label"].map(matrix_map)
    mismatches = int((mapped != merged["Label"]).sum())
    check(
        mismatches == 0,
        f"matrix Label column agrees with anomaly_label.csv ({mismatches} mismatches)",
        failures,
    )

    counts = matrix[events]
    check(
        int(counts.isna().sum().sum()) == 0,
        "event counts contain no missing values",
        failures,
    )
    non_integer = [c for c in events if not pd.api.types.is_integer_dtype(counts[c])]
    check(
        not non_integer,
        f"event counts are integers (non-integer columns: {non_integer or 'none'})",
        failures,
    )
    negative = int((counts.to_numpy() < 0).sum())
    check(negative == 0, f"event counts are non-negative ({negative} negatives)", failures)
    print()

    # Type is the handcrafted failure subtype. It is populated only for Fail
    # blocks, so it must never be used as a feature.
    type_present = int(matrix["Type"].notna().sum())
    type_on_normal = int(
        matrix.loc[matrix["Label"].eq("Success"), "Type"].notna().sum()
    )
    print("Leakage check")
    print(f"  matrix 'Type' values present: {type_present:,}")
    print(f"  'Type' present on Normal rows: {type_on_normal:,}")
    print("  -> Label and Type are target-derived; they are not features.")
    print()

    label_counts = labels["Label"].value_counts()
    n_normal = int(label_counts.get("Normal", 0))
    n_anomaly = int(label_counts.get("Anomaly", 0))
    n_blocks = int(len(labels))
    anomaly_ratio = n_anomaly / n_blocks if n_blocks else 0.0

    row_sums = counts.sum(axis=1)
    total_events = int(row_sums.sum())
    events_per_block = {
        "min": int(row_sums.min()),
        "median": float(row_sums.median()),
        "mean": round(float(row_sums.mean()), 4),
        "p95": float(row_sums.quantile(0.95)),
        "max": int(row_sums.max()),
    }
    constant_columns = [c for c in events if int(counts[c].nunique()) == 1]
    event_totals = {c: int(counts[c].sum()) for c in events}

    print("Numbers (these are the values for the README/report)")
    print(f"  blocks                 {n_blocks:>10,}")
    print(f"  normal blocks          {n_normal:>10,}")
    print(f"  anomalous blocks       {n_anomaly:>10,}")
    print(f"  anomaly ratio          {anomaly_ratio:>10.4%}")
    print(f"  distinct event types   {len(events):>10,}")
    print(f"  total events           {total_events:>10,}")
    print(
        "  events per block       "
        f"min={events_per_block['min']} median={events_per_block['median']:.0f} "
        f"mean={events_per_block['mean']:.2f} p95={events_per_block['p95']:.0f} "
        f"max={events_per_block['max']}"
    )
    print(f"  constant event columns {constant_columns or 'none'}")
    print()

    template_map = dict(zip(templates["EventId"], templates["EventTemplate"]))
    missing_templates = [e for e in events if not template_map.get(e, "").strip()]
    check(
        not missing_templates,
        f"every event has a template (missing: {missing_templates or 'none'})",
        failures,
    )

    zip_path = find_zip(data_dir, args.zip)
    zip_md5 = None
    zip_matches = None
    if zip_path is None:
        print("  [warn] HDFS_v1.zip not found; MD5 check skipped")
    else:
        print(f"  hashing {zip_path.name} ...")
        zip_md5 = md5_file(zip_path)
        zip_matches = zip_md5 == EXPECTED_MD5
        check(
            zip_matches,
            f"HDFS_v1.zip MD5 {zip_md5} (expected {EXPECTED_MD5})",
            failures,
        )

    if failures:
        print()
        print(f"EDA failed with {len(failures)} problem(s); no artifacts written.")
        return 1

    # --- write outputs -----------------------------------------------------
    out_dir.mkdir(parents=True, exist_ok=True)
    samples_dir.mkdir(parents=True, exist_ok=True)

    sample_normal = labels[labels["Label"].eq("Normal")].sample(
        n=min(10, n_normal), random_state=42
    )
    sample_anomaly = labels[labels["Label"].eq("Anomaly")].sample(
        n=min(10, n_anomaly), random_state=42
    )
    sample_labels = pd.concat(
        [sample_normal, sample_anomaly], ignore_index=True
    ).sort_values("BlockId")
    sample_counts = sample_labels[["BlockId"]].merge(
        matrix[["BlockId", *events]],
        on="BlockId",
        how="left",
        validate="one_to_one",
    )

    counts_sample_path = samples_dir / "counts_20.csv"
    labels_sample_path = samples_dir / "counts_20_labels.csv"
    sample_counts.to_csv(counts_sample_path, index=False)
    sample_labels.to_csv(labels_sample_path, index=False)

    ordered_templates = {e: template_map[e] for e in events}
    templates_out_path = out_dir / "event_templates.json"
    templates_out_path.write_text(
        json.dumps(ordered_templates, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    file_info = {
        "anomaly_label": {
            "path": str(label_path),
            "size_bytes": label_path.stat().st_size,
            "rows": int(len(labels)),
        },
        "event_occurrence_matrix": {
            "path": str(matrix_path),
            "size_bytes": matrix_path.stat().st_size,
            "rows": int(len(matrix)),
        },
        "log_templates": {
            "path": str(templates_path),
            "size_bytes": templates_path.stat().st_size,
            "rows": int(len(templates)),
        },
    }
    if traces_path.exists():
        file_info["event_traces"] = {
            "path": str(traces_path),
            "size_bytes": traces_path.stat().st_size,
            "rows": None,
            "note": "not read in Stage 1; sequence model is optional",
        }
    if npz_path.exists():
        file_info["hdfs_npz"] = {
            "path": str(npz_path),
            "size_bytes": npz_path.stat().st_size,
            "rows": None,
        }
    if raw_log_path.exists():
        file_info["raw_log"] = {
            "path": str(raw_log_path),
            "size_bytes": raw_log_path.stat().st_size,
            "rows": None,
            "note": "not parsed; Stage 4 is optional",
        }

    dataset_info = {
        "dataset": "HDFS_v1",
        "source": {
            "zenodo": "https://zenodo.org/records/8196385",
            "loghub": "https://github.com/logpai/loghub/tree/master/HDFS",
            "zip_path": str(zip_path) if zip_path else None,
            "zip_md5": zip_md5,
            "zip_md5_expected": EXPECTED_MD5,
            "zip_md5_matches": zip_matches,
        },
        "data_dir": str(data_dir),
        "files": file_info,
        "counts": {
            "blocks": n_blocks,
            "normal": n_normal,
            "anomaly": n_anomaly,
            "anomaly_ratio": round(anomaly_ratio, 6),
            "event_types": len(events),
            "event_columns": events,
            "total_events": total_events,
            "events_per_block": events_per_block,
            "constant_event_columns": constant_columns,
            "event_totals": event_totals,
        },
        "label_mapping": {
            "anomaly_label.csv": {"Normal": "Normal", "Anomaly": "Anomaly"},
            "Event_occurrence_matrix.csv": {"Success": "Normal", "Fail": "Anomaly"},
        },
        "leakage_warning": (
            "Event_occurrence_matrix.csv and Event_traces.csv contain Label and "
            "Type columns that are derived from the target. Never use them as "
            "features or as upload input."
        ),
        "sample": {
            "counts_path": str(counts_sample_path),
            "labels_path": str(labels_sample_path),
            "blocks": int(len(sample_counts)),
            "normal": int(sample_normal.shape[0]),
            "anomaly": int(sample_anomaly.shape[0]),
        },
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "environment": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "platform": platform.platform(),
        },
    }
    dataset_info_path = out_dir / "dataset_info.json"
    dataset_info_path.write_text(
        json.dumps(dataset_info, indent=2) + "\n", encoding="utf-8"
    )

    print()
    print("Wrote")
    print(f"  {dataset_info_path}")
    print(f"  {templates_out_path}")
    print(f"  {counts_sample_path}")
    print(f"  {labels_sample_path}")
    print()
    print("Stage 1 complete. Review the numbers above before moving to training.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except EdaError as exc:
        print(f"\nEDA error: {exc}", file=sys.stderr)
        sys.exit(1)
