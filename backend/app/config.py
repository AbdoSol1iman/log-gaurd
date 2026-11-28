"""Paths and environment for the API."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
REAL_ARTIFACTS_DIR = REPO_ROOT / "ml" / "artifacts"
DEMO_ARTIFACTS_DIR = REPO_ROOT / "ml" / "artifacts_demo"

REQUIRED_ARTIFACT_FILES = (
    "model.joblib",
    "feature_columns.json",
    "score_config.json",
    "metrics.json",
)


def is_complete(path: Path) -> bool:
    return all((path / name).exists() for name in REQUIRED_ARTIFACT_FILES)


def resolve_artifacts_dir(explicit: str | Path | None = None) -> Path:
    """Pick the artifact directory.

    Priority: explicit argument, ARTIFACTS_DIR, real trained artifacts, demo
    artifacts. The fallback to demo keeps the UI runnable before training, and
    the demo flag in score_config.json drives the UI warning badge.
    """
    if explicit is not None:
        return Path(explicit).expanduser().resolve()

    env = os.environ.get("ARTIFACTS_DIR")
    if env:
        return Path(env).expanduser().resolve()

    if is_complete(REAL_ARTIFACTS_DIR):
        return REAL_ARTIFACTS_DIR.resolve()
    if is_complete(DEMO_ARTIFACTS_DIR):
        return DEMO_ARTIFACTS_DIR.resolve()
    return REAL_ARTIFACTS_DIR.resolve()
