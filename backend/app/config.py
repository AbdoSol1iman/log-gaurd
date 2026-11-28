"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARTIFACT_DIR = BACKEND_ROOT / "artifacts"
DEFAULT_DB_PATH = BACKEND_ROOT / "data" / "app.db"
DEFAULT_CORS_ORIGINS = ("http://localhost:3000", "http://localhost:5173")
EXPECTED_SKLEARN_VERSION = "1.6.1"
SCORE_CHUNK_SIZE = 10_000


def _parse_cors_origins(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return DEFAULT_CORS_ORIGINS
    origins = tuple(item.strip() for item in raw.split(",") if item.strip())
    return origins or DEFAULT_CORS_ORIGINS


@dataclass(frozen=True)
class Settings:
    artifact_dir: Path
    db_path: Path
    max_upload_mb: int
    cors_origins: tuple[str, ...]
    expected_sklearn_version: str = EXPECTED_SKLEARN_VERSION
    chunk_size: int = SCORE_CHUNK_SIZE

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


def load_settings(
    artifact_dir: str | Path | None = None,
    db_path: str | Path | None = None,
) -> Settings:
    """Build Settings from environment variables with explicit overrides for tests."""
    resolved_artifacts = (
        Path(artifact_dir).expanduser().resolve()
        if artifact_dir is not None
        else Path(os.environ.get("ARTIFACT_DIR", DEFAULT_ARTIFACT_DIR))
        .expanduser()
        .resolve()
    )
    resolved_db = (
        Path(db_path).expanduser().resolve()
        if db_path is not None
        else Path(os.environ.get("DB_PATH", DEFAULT_DB_PATH))
        .expanduser()
        .resolve()
    )

    raw_max_mb = os.environ.get("MAX_UPLOAD_MB", "50")
    try:
        max_upload_mb = int(raw_max_mb)
    except ValueError:
        max_upload_mb = 50
    if max_upload_mb <= 0:
        max_upload_mb = 50

    return Settings(
        artifact_dir=resolved_artifacts,
        db_path=resolved_db,
        max_upload_mb=max_upload_mb,
        cors_origins=_parse_cors_origins(os.environ.get("CORS_ORIGINS")),
    )
