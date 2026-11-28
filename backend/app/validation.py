"""CSV parsing and strict input contract validation."""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


class UploadValidationError(Exception):
    """Structured 400 validation error matching the API error schema."""

    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


@dataclass(frozen=True)
class ValidatedUpload:
    df: pd.DataFrame
    ignored_columns: list[str]


def _find_block_id_column(columns: list[str]) -> str | None:
    for col in columns:
        if col.strip().lower() in {"block_id", "blockid"}:
            return col
    return None


def validate_counts_csv(
    raw_bytes: bytes,
    feature_columns: tuple[str, ...],
) -> ValidatedUpload:
    """Parse UTF-8 counts CSV and enforce all input rules without silent fixes."""
    if not raw_bytes or not raw_bytes.strip():
        raise UploadValidationError("EMPTY_FILE", "Uploaded file is empty.")

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UploadValidationError(
            "INVALID_ENCODING",
            "Uploaded file must be UTF-8 encoded.",
            {"reason": str(exc)},
        ) from exc

    try:
        # Read everything as strings first so we can report exact offending rows/values.
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except Exception as exc:
        raise UploadValidationError(
            "INVALID_CSV",
            f"Could not parse file as CSV: {exc}",
        ) from exc

    if df.columns.empty:
        raise UploadValidationError("EMPTY_FILE", "CSV has no header row.")

    if len(df) == 0:
        raise UploadValidationError("EMPTY_DATA", "CSV contains headers but no data rows.")

    columns = [str(col) for col in df.columns]
    if len(set(columns)) != len(columns):
        raise UploadValidationError(
            "DUPLICATE_COLUMNS",
            "CSV contains duplicate column names.",
        )

    block_col = _find_block_id_column(columns)
    if block_col is None:
        raise UploadValidationError(
            "MISSING_BLOCK_ID",
            "Missing required block_id column (accepted: block_id, BlockId, blockid).",
        )

    if block_col != "block_id":
        df = df.rename(columns={block_col: "block_id"})

    missing = [col for col in feature_columns if col not in df.columns]
    if missing:
        raise UploadValidationError(
            "MISSING_COLUMNS",
            f"Missing required event columns: {', '.join(missing)}.",
            {"missing_columns": missing},
        )

    # Validate block_id values (non-empty, unique).
    block_series = df["block_id"].astype(str).str.strip()
    empty_mask = block_series == ""
    if empty_mask.any():
        first_row = int(empty_mask.idxmax()) + 2  # 1-based CSV line incl. header
        raise UploadValidationError(
            "EMPTY_BLOCK_ID",
            f"Empty block_id value at row {first_row}.",
            {"row": first_row},
        )

    dup_mask = block_series.duplicated(keep=False)
    if dup_mask.any():
        examples = list(dict.fromkeys(block_series[dup_mask].tolist()))[:5]
        raise UploadValidationError(
            "DUPLICATE_BLOCK_ID",
            f"Duplicate block_id values found (examples: {', '.join(examples)}).",
            {"examples": examples},
        )

    df["block_id"] = block_series

    # Validate each required event count column strictly.
    numeric_data: dict[str, np.ndarray] = {}
    for col in feature_columns:
        raw_vals = df[col].astype(str).str.strip()
        empty_cell = raw_vals == ""
        if empty_cell.any():
            first_row = int(empty_cell.idxmax()) + 2
            raise UploadValidationError(
                "INVALID_COUNT",
                f"Empty value in column '{col}' at row {first_row}.",
                {"column": col, "row": first_row},
            )

        parsed = pd.to_numeric(raw_vals, errors="coerce")
        invalid_mask = parsed.isna() | ~np.isfinite(parsed.to_numpy(dtype=float))
        if invalid_mask.any():
            first_row = int(invalid_mask.idxmax()) + 2
            raise UploadValidationError(
                "NON_NUMERIC_COUNT",
                f"Non-numeric value in column '{col}' at row {first_row}.",
                {"column": col, "row": first_row},
            )

        values = parsed.to_numpy(dtype=float)
        neg_mask = values < 0
        if neg_mask.any():
            first_row = int(np.argmax(neg_mask)) + 2
            raise UploadValidationError(
                "NEGATIVE_COUNT",
                f"Negative count in column '{col}' at row {first_row}.",
                {"column": col, "row": first_row},
            )

        non_int_mask = values != np.floor(values)
        if non_int_mask.any():
            first_row = int(np.argmax(non_int_mask)) + 2
            raise UploadValidationError(
                "NON_INTEGER_COUNT",
                f"Non-integer count in column '{col}' at row {first_row}.",
                {"column": col, "row": first_row},
            )

        numeric_data[col] = values.astype(int)

    required_set = {"block_id", *feature_columns}
    ignored_columns = [str(col) for col in df.columns if col not in required_set]

    clean_df = pd.DataFrame({"block_id": df["block_id"], **numeric_data})
    return ValidatedUpload(df=clean_df, ignored_columns=ignored_columns)
