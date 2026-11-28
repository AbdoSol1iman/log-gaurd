"""Model loading, startup validation, and score inference."""

from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import sklearn

from .config import EXPECTED_SKLEARN_VERSION

logger = logging.getLogger(__name__)


class ArtifactLoadError(RuntimeError):
    """Raised when model.joblib or config.json is missing or invalid."""


@dataclass(frozen=True)
class ModelStore:
    model: Any
    model_name: str
    feature_columns: tuple[str, ...]
    threshold: float
    score_definition: str
    split: Any
    seed: Any
    test_metrics: Any
    sklearn_version: str

    def predict(self, x: np.ndarray) -> np.ndarray:
        """Return raw anomaly scores (class-1 output) for a 2D float array."""
        scores = self.model.predict_proba(x)[:, 1]
        return np.asarray(scores, dtype=float)


def load_model_store(
    artifact_dir: Path,
    expected_sklearn_version: str = EXPECTED_SKLEARN_VERSION,
) -> ModelStore:
    """Load and validate model.joblib and config.json once at startup."""
    model_path = artifact_dir / "model.joblib"
    config_path = artifact_dir / "config.json"

    if not model_path.is_file():
        raise ArtifactLoadError(f"Missing model file: {model_path}")
    if not config_path.is_file():
        raise ArtifactLoadError(f"Missing config file: {config_path}")

    installed_sklearn = sklearn.__version__
    if installed_sklearn != expected_sklearn_version:
        logger.warning(
            "scikit-learn version mismatch: installed=%s, expected=%s",
            installed_sklearn,
            expected_sklearn_version,
        )

    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ArtifactLoadError(f"Failed to read {config_path}: {exc}") from exc

    if not isinstance(config, dict):
        raise ArtifactLoadError("config.json must be a JSON object.")

    raw_features = config.get("feature_columns")
    if not isinstance(raw_features, list) or not raw_features:
        raise ArtifactLoadError("config.json 'feature_columns' must be a non-empty list.")
    if not all(isinstance(col, str) and col.strip() for col in raw_features):
        raise ArtifactLoadError("config.json 'feature_columns' must contain non-empty strings.")
    if len(set(raw_features)) != len(raw_features):
        raise ArtifactLoadError("config.json 'feature_columns' contains duplicate entries.")

    raw_threshold = config.get("threshold")
    if isinstance(raw_threshold, bool) or not isinstance(raw_threshold, (int, float)):
        raise ArtifactLoadError("config.json 'threshold' must be a number.")
    threshold = float(raw_threshold)
    if not math.isfinite(threshold):
        raise ArtifactLoadError("config.json 'threshold' must be finite.")

    # Only trusted files in artifacts/ are ever loaded with joblib.load.
    model = joblib.load(model_path)
    n_features_in = getattr(model, "n_features_in_", None)
    if n_features_in is None:
        raise ArtifactLoadError("Loaded model has no n_features_in_ attribute.")
    if len(raw_features) != int(n_features_in):
        raise ArtifactLoadError(
            f"Feature count mismatch: config has {len(raw_features)}, "
            f"model expects {n_features_in}."
        )

    # Avoid thread oversubscription inside the FastAPI worker process.
    if hasattr(model, "n_jobs"):
        model.n_jobs = 1

    model_name = str(config.get("model") or type(model).__name__)
    score_definition = str(
        config.get("score") or "model.predict_proba(X)[:, 1] (higher = more anomalous)"
    )

    return ModelStore(
        model=model,
        model_name=model_name,
        feature_columns=tuple(raw_features),
        threshold=threshold,
        score_definition=score_definition,
        split=config.get("split"),
        seed=config.get("seed"),
        test_metrics=config.get("test_metrics"),
        sklearn_version=installed_sklearn,
    )
