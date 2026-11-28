"""Tests for artifact loading and column alignment."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backend.app.artifacts import (
    ArtifactError,
    SchemaError,
    load_artifacts,
)


def test_missing_artifacts_fail_with_clear_message(tmp_path: Path) -> None:
    with pytest.raises(ArtifactError, match="Missing artifact files"):
        load_artifacts(tmp_path)


def test_scoring_accepts_all_feature_columns(demo_dir: Path) -> None:
    artifacts = load_artifacts(demo_dir)
    row = {event: 0 for event in artifacts.event_ids}
    frame = pd.DataFrame(
        [
            {**row, "BlockId": "blk_a"},
            {**row, "BlockId": "blk_b", "E4": 3, "E7": 2},
        ]
    )

    result = artifacts.score_frame(frame)

    assert len(result.scores) == 2
    assert len(result.flagged) == 2
    assert result.flagged.dtype == bool
    assert (result.scores >= 0).all()
    assert (result.scores <= 1).all()
    assert result.ignored_columns == []


def test_missing_feature_column_is_rejected_by_name(demo_dir: Path) -> None:
    artifacts = load_artifacts(demo_dir)
    row = {event: 0 for event in artifacts.event_ids if event != "E7"}
    frame = pd.DataFrame([{**row, "BlockId": "blk_a"}])

    with pytest.raises(SchemaError, match="E7"):
        artifacts.score_frame(frame)


def test_target_derived_columns_are_ignored_and_reported(demo_dir: Path) -> None:
    artifacts = load_artifacts(demo_dir)
    row = {event: 0 for event in artifacts.event_ids}
    frame = pd.DataFrame(
        [{**row, "BlockId": "blk_a", "Label": "Success", "Type": "5"}]
    )

    result = artifacts.score_frame(frame)

    assert set(result.ignored_columns) == {"Label", "Type"}


def test_column_order_does_not_change_scores(demo_dir: Path) -> None:
    artifacts = load_artifacts(demo_dir)
    row = {event: (index % 3) for index, event in enumerate(artifacts.event_ids)}
    frame = pd.DataFrame([{**row, "BlockId": "blk_a"}])
    reordered = frame[list(reversed(frame.columns))]

    original_scores = artifacts.score_frame(frame).scores
    reordered_scores = artifacts.score_frame(reordered).scores

    assert np.allclose(original_scores, reordered_scores)


def test_negative_counts_are_rejected(demo_dir: Path) -> None:
    artifacts = load_artifacts(demo_dir)
    row = {event: 0 for event in artifacts.event_ids}
    frame = pd.DataFrame([{**row, "BlockId": "blk_a", "E3": -1}])

    with pytest.raises(SchemaError, match="non-negative"):
        artifacts.score_frame(frame)


def test_non_numeric_counts_are_rejected(demo_dir: Path) -> None:
    artifacts = load_artifacts(demo_dir)
    row = {event: 0 for event in artifacts.event_ids}
    frame = pd.DataFrame([{**row, "BlockId": "blk_a", "E3": "not-a-count"}])

    with pytest.raises(SchemaError, match="numeric"):
        artifacts.score_frame(frame)
