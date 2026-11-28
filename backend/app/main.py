"""FastAPI app for the HDFS Log Anomaly Detector.

Run from the repository root:
  uvicorn backend.app.main:app --reload --port 8000
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .artifacts import Artifacts, load_artifacts
from .config import resolve_artifacts_dir

APP_VERSION = "0.1.0"


def create_app(artifacts_dir: str | Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Load once at startup. A bad artifact set fails fast with a clear
        # message instead of producing wrong scores later.
        app.state.artifacts = load_artifacts(resolve_artifacts_dir(artifacts_dir))
        yield

    app = FastAPI(
        title="HDFS Log Anomaly Detector API",
        description="Scores per-block HDFS event counts as normal or anomalous.",
        version=APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    def artifacts(request: Request) -> Artifacts:
        return request.app.state.artifacts

    @app.get("/")
    def root() -> dict[str, str]:
        return {
            "service": "HDFS Log Anomaly Detector API",
            "version": APP_VERSION,
            "docs": "/docs",
            "health": "/api/health",
        }

    @app.get("/api/health")
    def health(request: Request) -> dict:
        loaded = artifacts(request)
        return {
            "status": "ok",
            "model_name": loaded.model_name,
            "demo": loaded.demo,
            "threshold": loaded.threshold,
            "artifacts_dir": str(loaded.directory),
            "version": APP_VERSION,
        }

    @app.get("/api/model")
    def model_info(request: Request) -> dict:
        loaded = artifacts(request)
        dataset = loaded.dataset_info
        return {
            "model_name": loaded.model_name,
            "demo": loaded.demo,
            "score_definition": loaded.score_definition,
            "score_kind": loaded.score_kind,
            "direction": loaded.direction,
            "threshold": loaded.threshold,
            "threshold_selection": loaded.threshold_selection,
            "metrics": loaded.metrics,
            "feature_columns": list(loaded.event_ids),
            "block_id_column": loaded.block_id_column,
            "has_unknown_bucket": loaded.has_unknown_bucket,
            "event_templates": dict(loaded.event_templates),
            "dataset": {
                "name": dataset.get("dataset") if dataset else None,
                "counts": dataset.get("counts") if dataset else None,
            },
        }

    return app


app = create_app()
