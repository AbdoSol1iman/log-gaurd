"""API endpoints and background scoring task."""

from __future__ import annotations

import json
import math
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal

import pandas as pd
from fastapi import APIRouter, BackgroundTasks, File, Form, Query, Request, UploadFile
from fastapi.responses import JSONResponse

from . import db
from .config import Settings
from .model_store import ModelStore
from .schemas import (
    AnalysisHistoryItem,
    AnalysisStatusResponse,
    BlockDetailResponse,
    CancelAnalysisResponse,
    CreateAnalysisResponse,
    HealthResponse,
    ModelInfoResponse,
    ResultsPageResponse,
)
from .validation import UploadValidationError, validate_counts_csv

router = APIRouter(prefix="/api")


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: dict | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or {},
            }
        },
    )


def _run_scoring_job(
    *,
    analysis_id: str,
    df: pd.DataFrame,
    threshold_used: float,
    store: ModelStore,
    db_path: Path,
    chunk_size: int,
) -> None:
    """Score blocks in chunks, updating progress and checking cancellation."""
    try:
        total_rows = len(df)
        feature_cols = list(store.feature_columns)
        n_flagged = 0

        db.update_progress(
            db_path,
            analysis_id,
            status="scoring",
            progress=5,
            step=f"Scoring {total_rows} blocks",
        )

        for start in range(0, total_rows, chunk_size):
            if db.is_cancelled(db_path, analysis_id):
                return

            end = min(start + chunk_size, total_rows)
            chunk_df = df.iloc[start:end]

            # Build 2D float numpy array strictly in config.json feature_columns order.
            x = chunk_df[feature_cols].to_numpy(dtype=float)
            scores = store.predict(x)

            batch_rows: list[tuple[str, str, float, int, str]] = []
            block_ids = chunk_df["block_id"].tolist()
            count_records = chunk_df[feature_cols].to_dict(orient="records")

            for block_id, score, counts in zip(block_ids, scores, count_records):
                score_val = float(score)
                flagged = int(score_val >= threshold_used)
                n_flagged += flagged
                batch_rows.append(
                    (
                        analysis_id,
                        str(block_id),
                        score_val,
                        flagged,
                        json.dumps({k: int(v) for k, v in counts.items()}),
                    )
                )

            if db.is_cancelled(db_path, analysis_id):
                return

            db.update_progress(
                db_path,
                analysis_id,
                status="saving",
                progress=min(95, int((end / total_rows) * 90) + 5),
                step=f"Saved {end} of {total_rows} blocks",
            )
            db.insert_results_batch(db_path, batch_rows)

        if db.is_cancelled(db_path, analysis_id):
            return

        db.complete_analysis(
            db_path,
            analysis_id,
            n_blocks=total_rows,
            n_flagged=n_flagged,
        )
    except Exception as exc:
        db.fail_analysis(
            db_path,
            analysis_id,
            code="SCORING_FAILED",
            message=f"Scoring failed: {exc}",
        )


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    store: ModelStore = request.app.state.model_store
    return HealthResponse(
        status="ok",
        model_name=store.model_name,
        n_features=len(store.feature_columns),
        threshold=store.threshold,
        sklearn_version=store.sklearn_version,
    )


@router.get("/model", response_model=ModelInfoResponse)
def model_info(request: Request) -> ModelInfoResponse:
    store: ModelStore = request.app.state.model_store
    return ModelInfoResponse(
        model_name=store.model_name,
        score_definition=store.score_definition,
        feature_columns=list(store.feature_columns),
        default_threshold=store.threshold,
        split=store.split,
        seed=store.seed,
        test_metrics=store.test_metrics,
    )


@router.post("/analyses", response_model=CreateAnalysisResponse, status_code=202)
async def create_analysis(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    threshold: Annotated[str | None, Form()] = None,
):
    settings: Settings = request.app.state.settings
    store: ModelStore = request.app.state.model_store

    # Parse optional custom threshold.
    if threshold is not None and threshold.strip() != "":
        try:
            threshold_used = float(threshold)
        except ValueError:
            return error_response(
                400,
                "INVALID_THRESHOLD",
                "Threshold must be a finite number.",
            )
        if not math.isfinite(threshold_used):
            return error_response(
                400,
                "INVALID_THRESHOLD",
                "Threshold must be a finite number.",
            )
        threshold_source = "custom"
    else:
        threshold_used = store.threshold
        threshold_source = "saved"

    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    if len(raw_bytes) > settings.max_upload_bytes:
        return error_response(
            413,
            "FILE_TOO_LARGE",
            f"File exceeds the {settings.max_upload_mb} MB upload limit.",
            {"max_upload_mb": settings.max_upload_mb},
        )

    try:
        validated = validate_counts_csv(raw_bytes, store.feature_columns)
    except UploadValidationError as exc:
        return error_response(400, exc.code, exc.message, exc.details)

    analysis_id = uuid.uuid4().hex
    created_at = datetime.now(timezone.utc).isoformat()
    filename = file.filename or "upload.csv"

    db.create_analysis(
        settings.db_path,
        analysis_id=analysis_id,
        filename=filename,
        created_at=created_at,
        threshold_used=threshold_used,
        threshold_source=threshold_source,
        ignored_columns=validated.ignored_columns,
    )

    background_tasks.add_task(
        _run_scoring_job,
        analysis_id=analysis_id,
        df=validated.df,
        threshold_used=threshold_used,
        store=store,
        db_path=settings.db_path,
        chunk_size=settings.chunk_size,
    )

    return CreateAnalysisResponse(analysis_id=analysis_id, status="queued")


@router.get("/analyses", response_model=list[AnalysisHistoryItem])
def list_analyses(request: Request) -> list[AnalysisHistoryItem]:
    settings: Settings = request.app.state.settings
    rows = db.list_analyses(settings.db_path)
    return [AnalysisHistoryItem(**row) for row in rows]


@router.get("/analyses/{analysis_id}", response_model=AnalysisStatusResponse)
def get_analysis_status(request: Request, analysis_id: str):
    settings: Settings = request.app.state.settings
    store: ModelStore = request.app.state.model_store
    row = db.get_analysis(settings.db_path, analysis_id)
    if row is None:
        return error_response(
            404,
            "ANALYSIS_NOT_FOUND",
            f"Analysis '{analysis_id}' was not found.",
        )

    return AnalysisStatusResponse(
        analysis_id=row["analysis_id"],
        status=row["status"],
        progress=row["progress"],
        step=row["step"],
        filename=row["filename"],
        created_at=row["created_at"],
        n_blocks=row["n_blocks"],
        n_flagged=row["n_flagged"],
        threshold_used=row["threshold_used"],
        threshold_source=row["threshold_source"],
        score_definition=store.score_definition if row["status"] == "done" else None,
        ignored_columns=row["ignored_columns"] if row["status"] == "done" else None,
        error=row["error"],
    )


@router.post("/analyses/{analysis_id}/cancel", response_model=CancelAnalysisResponse)
def cancel_analysis(request: Request, analysis_id: str):
    settings: Settings = request.app.state.settings
    result = db.request_cancel(settings.db_path, analysis_id)
    if result is None:
        return error_response(
            404,
            "ANALYSIS_NOT_FOUND",
            f"Analysis '{analysis_id}' was not found.",
        )
    return CancelAnalysisResponse(**result)


@router.get("/analyses/{analysis_id}/results", response_model=ResultsPageResponse)
def get_analysis_results(
    request: Request,
    analysis_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    sort: Literal["score_desc", "score_asc", "block_id"] = "score_desc",
    flagged_only: bool = False,
    q: str | None = None,
):
    settings: Settings = request.app.state.settings
    analysis = db.get_analysis(settings.db_path, analysis_id)
    if analysis is None:
        return error_response(
            404,
            "ANALYSIS_NOT_FOUND",
            f"Analysis '{analysis_id}' was not found.",
        )
    if analysis["status"] != "done":
        return error_response(
            409,
            "ANALYSIS_NOT_READY",
            f"Results are not ready while analysis status is '{analysis['status']}'.",
            {"status": analysis["status"]},
        )

    total, items = db.get_results_page(
        settings.db_path,
        analysis_id,
        page=page,
        page_size=page_size,
        sort=sort,
        flagged_only=flagged_only,
        q=q,
    )
    return ResultsPageResponse(
        analysis_id=analysis_id,
        page=page,
        page_size=page_size,
        total=total,
        items=items,
    )


@router.get(
    "/analyses/{analysis_id}/blocks/{block_id}",
    response_model=BlockDetailResponse,
)
def get_block_detail(request: Request, analysis_id: str, block_id: str):
    settings: Settings = request.app.state.settings
    analysis = db.get_analysis(settings.db_path, analysis_id)
    if analysis is None:
        return error_response(
            404,
            "ANALYSIS_NOT_FOUND",
            f"Analysis '{analysis_id}' was not found.",
        )
    if analysis["status"] != "done":
        return error_response(
            409,
            "ANALYSIS_NOT_READY",
            f"Block detail is not ready while analysis status is '{analysis['status']}'.",
            {"status": analysis["status"]},
        )

    detail = db.get_block_detail(settings.db_path, analysis_id, block_id)
    if detail is None:
        return error_response(
            404,
            "BLOCK_NOT_FOUND",
            f"Block '{block_id}' was not found in analysis '{analysis_id}'.",
        )
    return BlockDetailResponse(**detail)
