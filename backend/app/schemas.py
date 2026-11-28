"""Pydantic v2 response schemas for the HDFS Log Anomaly Detector API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = {}


class ErrorResponse(BaseModel):
    error: ErrorDetail


class HealthResponse(BaseModel):
    status: Literal["ok"]
    model_name: str
    n_features: int
    threshold: float
    sklearn_version: str


class ModelInfoResponse(BaseModel):
    model_name: str
    score_definition: str
    feature_columns: list[str]
    default_threshold: float
    split: Any = None
    seed: Any = None
    test_metrics: Any = None


class CreateAnalysisResponse(BaseModel):
    analysis_id: str
    status: str


class AnalysisStatusResponse(BaseModel):
    analysis_id: str
    status: str
    progress: int
    step: str
    filename: str | None = None
    created_at: str | None = None
    n_blocks: int | None = None
    n_flagged: int | None = None
    threshold_used: float | None = None
    threshold_source: Literal["saved", "custom"] | None = None
    score_definition: str | None = None
    ignored_columns: list[str] | None = None
    error: ErrorDetail | None = None


class CancelAnalysisResponse(BaseModel):
    analysis_id: str
    status: str


class BlockResultItem(BaseModel):
    block_id: str
    anomaly_score: float
    flagged: bool


class ResultsPageResponse(BaseModel):
    analysis_id: str
    page: int
    page_size: int
    total: int
    items: list[BlockResultItem]


class BlockDetailResponse(BaseModel):
    block_id: str
    anomaly_score: float
    flagged: bool
    threshold_used: float
    counts: dict[str, int]
    has_sequence: Literal[False] = False


class AnalysisHistoryItem(BaseModel):
    analysis_id: str
    filename: str
    created_at: str
    status: str
    n_blocks: int | None
    n_flagged: int | None
    threshold_used: float
    threshold_source: Literal["saved", "custom"]
