"""FastAPI app for the HDFS Log Anomaly Detector.

Run from the repository root:
  backend/.venv/bin/uvicorn backend.app.main:app --reload --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import db
from .config import load_settings
from .model_store import load_model_store
from .routes import router

APP_VERSION = "0.1.0"


def create_app(
    artifact_dir: str | Path | None = None,
    db_path: str | Path | None = None,
) -> FastAPI:
    settings = load_settings(artifact_dir=artifact_dir, db_path=db_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Load the model once at startup and initialize SQLite before serving.
        app.state.settings = settings
        app.state.model_store = load_model_store(
            settings.artifact_dir,
            expected_sklearn_version=settings.expected_sklearn_version,
        )
        db.init_db(settings.db_path)
        yield

    app = FastAPI(
        title="Log Gaurd — HDFS Anomaly Detector API",
        description="Scores per-block HDFS event counts as normal or anomalous.",
        version=APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    app.include_router(router)

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "service": "Log Gaurd API",
            "version": APP_VERSION,
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
