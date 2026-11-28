"""Load and validate model artifacts once at API startup."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import joblib
import numpy as np
import pandas as pd

from .config import REQUIRED_ARTIFACT_FILES


class ArtifactError(RuntimeError):
    """Artifacts are missing, unreadable, or inconsistent."""


class SchemaError(ValueError):
    """An uploaded block frame does not match the trained feature schema."""


@dataclass(frozen=True)
class ScoreResult:
    scores: np.ndarray
    flagged: np.ndarray
    ignored_columns: list[str]


def _read_json(path: Path) -> Any:
    if not path.exists():
        raise ArtifactError(f"Missing artifact file: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ArtifactError(f"Artifact is not valid JSON: {path}") from exc


def _load_feature_schema(path: Path) -> tuple[tuple[str, ...], str, bool]:
    raw = _read_json(path)
    if isinstance(raw, list):
        event_ids = raw
        block_id_column = "BlockId"
        has_unknown_bucket = False
    elif isinstance(raw, dict):
        event_ids = raw.get("event_ids")
        block_id_column = raw.get("block_id_column", "BlockId")
        has_unknown_bucket = bool(raw.get("has_unknown_bucket", False))
    else:
        raise ArtifactError(
            "feature_columns.json must be a list of event ids or an object "
            "with an event_ids list."
        )

    if not isinstance(event_ids, list) or not event_ids:
        raise ArtifactError("feature_columns.json has no event ids.")
    if not all(isinstance(item, str) and item for item in event_ids):
        raise ArtifactError("feature_columns.json event ids must be non-empty strings.")
    if len(set(event_ids)) != len(event_ids):
        raise ArtifactError("feature_columns.json contains duplicate event ids.")
    if not isinstance(block_id_column, str) or not block_id_column:
        raise ArtifactError("feature_columns.json block_id_column must be a string.")

    return tuple(event_ids), block_id_column, has_unknown_bucket


def _load_score_config(path: Path) -> dict[str, Any]:
    raw = _read_json(path)
    if not isinstance(raw, dict):
        raise ArtifactError("score_config.json must be an object.")

    required = ("model_name", "threshold", "score_kind", "direction")
    missing = [key for key in required if key not in raw]
    if missing:
        raise ArtifactError(
            "score_config.json is missing required keys: " + ", ".join(missing)
        )

    try:
        threshold = float(raw["threshold"])
    except (TypeError, ValueError) as exc:
        raise ArtifactError("score_config.json threshold must be a number.") from exc
    if not math.isfinite(threshold):
        raise ArtifactError("score_config.json threshold must be finite.")

    if raw["direction"] != "higher_is_anomalous":
        raise ArtifactError(
            "Only direction='higher_is_anomalous' is supported. "
            f"Got {raw['direction']!r}; convert the score in training first."
        )
    if raw["score_kind"] != "predict_proba":
        raise ArtifactError(
            "Only score_kind='predict_proba' is supported for now. "
            f"Got {raw['score_kind']!r}; persist an explicit rescale in training."
        )
    if not isinstance(raw["model_name"], str) or not raw["model_name"]:
        raise ArtifactError("score_config.json model_name must be a non-empty string.")

    return raw


def _load_templates(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    raw = _read_json(path)
    if not isinstance(raw, dict):
        raise ArtifactError("event_templates.json must be an object mapping ids to text.")
    return {str(key): str(value) for key, value in raw.items()}


@dataclass(frozen=True)
class Artifacts:
    directory: Path
    model: Any
    event_ids: tuple[str, ...]
    block_id_column: str
    has_unknown_bucket: bool
    score_config: Mapping[str, Any]
    metrics: Mapping[str, Any]
    dataset_info: Mapping[str, Any]
    event_templates: Mapping[str, str]
    demo: bool

    @property
    def model_name(self) -> str:
        return str(self.score_config["model_name"])

    @property
    def threshold(self) -> float:
        return float(self.score_config["threshold"])

    @property
    def threshold_selection(self) -> Mapping[str, Any]:
        value = self.score_config.get("threshold_selection", {})
        return value if isinstance(value, dict) else {}

    @property
    def score_definition(self) -> str:
        return str(self.score_config.get("score_definition", ""))

    @property
    def score_kind(self) -> str:
        return str(self.score_config["score_kind"])

    @property
    def direction(self) -> str:
        return str(self.score_config["direction"])

    def score_frame(self, frame: pd.DataFrame) -> ScoreResult:
        """Score a validated counts frame.

        Columns are aligned by name against the training vocabulary. Missing
        feature columns raise; extra columns are reported, never used.
        """
        duplicated = frame.columns[frame.columns.duplicated()].tolist()
        if duplicated:
            raise SchemaError("Duplicate column names: " + ", ".join(duplicated))

        missing = [event for event in self.event_ids if event not in frame.columns]
        if missing:
            raise SchemaError("Missing required columns: " + ", ".join(missing))

        ignored = [
            str(column)
            for column in frame.columns
            if column not in self.event_ids and column != self.block_id_column
        ]

        selected = frame.loc[:, list(self.event_ids)]
        try:
            numeric = selected.astype(float)
        except (TypeError, ValueError) as exc:
            non_numeric = [
                str(column)
                for column in self.event_ids
                if not pd.api.types.is_numeric_dtype(selected[column])
            ]
            raise SchemaError(
                "Count columns must be numeric. Problem columns: "
                + ", ".join(non_numeric or list(self.event_ids))
            ) from exc

        values = numeric.to_numpy()
        if not np.isfinite(values).all():
            raise SchemaError("Count columns must not contain NaN or infinite values.")
        if (values < 0).any():
            negative = [
                str(column)
                for column in self.event_ids
                if (numeric[column].to_numpy() < 0).any()
            ]
            raise SchemaError(
                "Count columns must be non-negative. Negative columns: "
                + ", ".join(negative)
            )

        scores = self._predict(numeric)
        flagged = scores >= self.threshold
        return ScoreResult(scores=scores, flagged=flagged, ignored_columns=ignored)

    def _predict(self, frame: pd.DataFrame) -> np.ndarray:
        if not hasattr(self.model, "predict_proba"):
            raise ArtifactError(
                f"Model {self.model_name!r} has no predict_proba; "
                "the saved score_kind requires it."
            )
        try:
            probabilities = np.asarray(self.model.predict_proba(frame))
        except Exception as exc:  # noqa: BLE001 - surfaced as a clear API error
            raise ArtifactError(f"Model scoring failed: {exc}") from exc

        if probabilities.ndim != 2 or probabilities.shape[1] < 2:
            raise ArtifactError(
                "predict_proba did not return two-class probabilities; "
                "the artifact is not a binary classifier."
            )
        scores = probabilities[:, 1].astype(float)
        if not np.isfinite(scores).all():
            raise ArtifactError("Model returned non-finite scores.")
        if ((scores < 0.0) | (scores > 1.0)).any():
            raise ArtifactError(
                "predict_proba returned scores outside [0, 1]. "
                "Rescale or calibrate in training and persist it in score_config.json."
            )
        return scores


def load_artifacts(directory: str | Path) -> Artifacts:
    path = Path(directory).expanduser().resolve()
    if not path.is_dir():
        raise ArtifactError(f"Artifact directory does not exist: {path}")

    missing = [name for name in REQUIRED_ARTIFACT_FILES if not (path / name).exists()]
    if missing:
        raise ArtifactError(
            f"Missing artifact files in {path}: {', '.join(missing)}. "
            "Run `python ml/train.py` for real artifacts, or "
            "`python ml/make_demo_artifacts.py` for the labelled demo set."
        )

    event_ids, block_id_column, has_unknown_bucket = _load_feature_schema(
        path / "feature_columns.json"
    )
    score_config = _load_score_config(path / "score_config.json")
    metrics = _read_json(path / "metrics.json")
    if not isinstance(metrics, dict):
        raise ArtifactError("metrics.json must be an object.")

    dataset_info: Mapping[str, Any] = {}
    if (path / "dataset_info.json").exists():
        raw_dataset = _read_json(path / "dataset_info.json")
        if isinstance(raw_dataset, dict):
            dataset_info = raw_dataset

    templates = _load_templates(path / "event_templates.json")

    try:
        model = joblib.load(path / "model.joblib")
    except Exception as exc:  # noqa: BLE001 - surfaced with the path
        raise ArtifactError(f"Could not load model.joblib: {exc}") from exc

    return Artifacts(
        directory=path,
        model=model,
        event_ids=event_ids,
        block_id_column=block_id_column,
        has_unknown_bucket=has_unknown_bucket,
        score_config=score_config,
        metrics=metrics,
        dataset_info=dataset_info,
        event_templates=templates,
        demo=bool(score_config.get("demo", False)),
    )
