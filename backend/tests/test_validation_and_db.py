"""Unit tests for CSV validation and SQLite persistence (no model artifacts needed)."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.app import db
from backend.app.validation import UploadValidationError, validate_counts_csv

FEATURES = ("E1", "E2", "E3")


def test_validation_accepts_case_insensitive_block_id_and_float_integers():
    csv_bytes = b"BlockId,E3,E1,E2,Label\nblk_1,0,3.0,1,Normal\n"
    result = validate_counts_csv(csv_bytes, FEATURES)
    assert result.ignored_columns == ["Label"]
    assert list(result.df.columns) == ["block_id", "E1", "E2", "E3"]
    assert result.df.iloc[0].to_dict() == {"block_id": "blk_1", "E1": 3, "E2": 1, "E3": 0}


@pytest.mark.parametrize(
    ("csv_bytes", "expected_code"),
    [
        (b"", "EMPTY_FILE"),
        (b"block_id,E1,E2\nblk_1,1,2\n", "MISSING_COLUMNS"),
        (b"E1,E2,E3\n1,2,3\n", "MISSING_BLOCK_ID"),
        (b"block_id,E1,E2,E3\nblk_1,abc,0,0\n", "NON_NUMERIC_COUNT"),
        (b"block_id,E1,E2,E3\nblk_1,-2,0,0\n", "NEGATIVE_COUNT"),
        (b"block_id,E1,E2,E3\nblk_1,2.5,0,0\n", "NON_INTEGER_COUNT"),
        (b"block_id,E1,E2,E3\nblk_1,1,0,0\nblk_1,2,0,0\n", "DUPLICATE_BLOCK_ID"),
    ],
)
def test_validation_rejects_invalid_inputs(csv_bytes, expected_code):
    with pytest.raises(UploadValidationError) as exc_info:
        validate_counts_csv(csv_bytes, FEATURES)
    assert exc_info.value.code == expected_code


def test_db_marks_interrupted_analyses_failed_on_restart(tmp_path: Path):
    db_path = tmp_path / "restart.db"
    db.init_db(db_path)
    db.create_analysis(
        db_path,
        analysis_id="run1",
        filename="sample.csv",
        created_at="2026-11-28T00:00:00+00:00",
        threshold_used=0.5,
        threshold_source="saved",
        ignored_columns=[],
    )
    db.update_progress(db_path, "run1", status="scoring", progress=40, step="Scoring")

    # Simulate server restart.
    db.init_db(db_path)
    row = db.get_analysis(db_path, "run1")
    assert row is not None
    assert row["status"] == "failed"
    assert row["error"]["code"] == "SERVER_RESTARTED"
