"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_ARTIFACTS = REPO_ROOT / "ml" / "artifacts_demo"


@pytest.fixture(scope="session")
def demo_dir() -> Path:
    assert (DEMO_ARTIFACTS / "model.joblib").exists(), (
        "Demo artifacts missing. Run: python ml/make_demo_artifacts.py"
    )
    return DEMO_ARTIFACTS


@pytest.fixture(scope="session")
def client(demo_dir: Path):
    with TestClient(create_app(demo_dir)) as test_client:
        yield test_client
