"""Shared pytest fixtures for backend tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app

BACKEND_ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = BACKEND_ROOT / "artifacts"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def has_real_artifacts() -> bool:
    return (ARTIFACTS_DIR / "model.joblib").is_file() and (
        ARTIFACTS_DIR / "config.json"
    ).is_file()


def has_reference_fixtures() -> bool:
    return (FIXTURES_DIR / "sample_20_blocks.csv").is_file() and (
        FIXTURES_DIR / "expected_scores_20_blocks.csv"
    ).is_file()


@pytest.fixture
def real_client(tmp_path: Path):
    """TestClient backed by real artifacts in backend/artifacts/ and an isolated DB."""
    if not has_real_artifacts():
        pytest.skip(
            "Real artifacts missing: place model.joblib and config.json in backend/artifacts/."
        )
    db_path = tmp_path / "test_app.db"
    with TestClient(create_app(artifact_dir=ARTIFACTS_DIR, db_path=db_path)) as client:
        yield client, db_path
