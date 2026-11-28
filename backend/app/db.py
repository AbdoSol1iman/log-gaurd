"""SQLite persistence helpers for analyses and scored block results."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

INTERRUPTED_STATUSES = ("queued", "validating", "scoring", "saving")


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path) -> None:
    """Create tables and indexes if missing, and mark interrupted runs as failed."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL,
                progress INTEGER NOT NULL,
                step TEXT NOT NULL,
                n_blocks INTEGER,
                n_flagged INTEGER,
                threshold_used REAL NOT NULL,
                threshold_source TEXT NOT NULL,
                ignored_columns TEXT NOT NULL,
                error TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS results (
                analysis_id TEXT NOT NULL,
                block_id TEXT NOT NULL,
                anomaly_score REAL NOT NULL,
                flagged INTEGER NOT NULL,
                counts_json TEXT NOT NULL,
                PRIMARY KEY (analysis_id, block_id),
                FOREIGN KEY (analysis_id) REFERENCES analyses(id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_results_analysis_score
            ON results (analysis_id, anomaly_score)
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_results_analysis_block
            ON results (analysis_id, block_id)
            """
        )

        interrupted_error = json.dumps(
            {
                "code": "SERVER_RESTARTED",
                "message": "Server restarted while this analysis was running.",
                "details": {},
            }
        )
        placeholders = ",".join("?" for _ in INTERRUPTED_STATUSES)
        conn.execute(
            f"""
            UPDATE analyses
            SET status = 'failed',
                step = 'Interrupted by server restart',
                error = ?
            WHERE status IN ({placeholders})
            """,
            (interrupted_error, *INTERRUPTED_STATUSES),
        )


def create_analysis(
    db_path: Path,
    *,
    analysis_id: str,
    filename: str,
    created_at: str,
    threshold_used: float,
    threshold_source: str,
    ignored_columns: list[str],
) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO analyses (
                id, filename, created_at, status, progress, step,
                n_blocks, n_flagged, threshold_used, threshold_source,
                ignored_columns, error
            ) VALUES (?, ?, ?, 'queued', 0, 'Queued for scoring', NULL, NULL, ?, ?, ?, NULL)
            """,
            (
                analysis_id,
                filename,
                created_at,
                threshold_used,
                threshold_source,
                json.dumps(ignored_columns),
            ),
        )


def update_progress(db_path: Path, analysis_id: str, *, status: str, progress: int, step: str) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            UPDATE analyses
            SET status = ?, progress = ?, step = ?
            WHERE id = ? AND status != 'cancelled'
            """,
            (status, progress, step, analysis_id),
        )


def insert_results_batch(
    db_path: Path,
    rows: list[tuple[str, str, float, int, str]],
) -> None:
    if not rows:
        return
    with connect(db_path) as conn:
        conn.executemany(
            """
            INSERT INTO results (analysis_id, block_id, anomaly_score, flagged, counts_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            rows,
        )


def complete_analysis(
    db_path: Path,
    analysis_id: str,
    *,
    n_blocks: int,
    n_flagged: int,
) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            UPDATE analyses
            SET status = 'done',
                progress = 100,
                step = 'Results ready',
                n_blocks = ?,
                n_flagged = ?
            WHERE id = ?
            """,
            (n_blocks, n_flagged, analysis_id),
        )


def fail_analysis(
    db_path: Path,
    analysis_id: str,
    *,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> None:
    payload = json.dumps({"code": code, "message": message, "details": details or {}})
    with connect(db_path) as conn:
        conn.execute(
            """
            UPDATE analyses
            SET status = 'failed',
                step = 'Failed',
                error = ?
            WHERE id = ?
            """,
            (payload, analysis_id),
        )


def is_cancelled(db_path: Path, analysis_id: str) -> bool:
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT status FROM analyses WHERE id = ?",
            (analysis_id,),
        ).fetchone()
    return row is not None and row["status"] == "cancelled"


def request_cancel(db_path: Path, analysis_id: str) -> dict[str, Any] | None:
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, status FROM analyses WHERE id = ?",
            (analysis_id,),
        ).fetchone()
        if row is None:
            return None
        if row["status"] in INTERRUPTED_STATUSES:
            conn.execute(
                """
                UPDATE analyses
                SET status = 'cancelled',
                    step = 'Cancelled by user'
                WHERE id = ?
                """,
                (analysis_id,),
            )
            return {"analysis_id": analysis_id, "status": "cancelled"}
        return {"analysis_id": analysis_id, "status": row["status"]}


def get_analysis(db_path: Path, analysis_id: str) -> dict[str, Any] | None:
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM analyses WHERE id = ?",
            (analysis_id,),
        ).fetchone()
    if row is None:
        return None
    return {
        "analysis_id": row["id"],
        "filename": row["filename"],
        "created_at": row["created_at"],
        "status": row["status"],
        "progress": row["progress"],
        "step": row["step"],
        "n_blocks": row["n_blocks"],
        "n_flagged": row["n_flagged"],
        "threshold_used": row["threshold_used"],
        "threshold_source": row["threshold_source"],
        "ignored_columns": json.loads(row["ignored_columns"]),
        "error": json.loads(row["error"]) if row["error"] else None,
    }


def list_analyses(db_path: Path) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, filename, created_at, status, n_blocks, n_flagged,
                   threshold_used, threshold_source
            FROM analyses
            ORDER BY created_at DESC, rowid DESC
            """
        ).fetchall()
    return [
        {
            "analysis_id": row["id"],
            "filename": row["filename"],
            "created_at": row["created_at"],
            "status": row["status"],
            "n_blocks": row["n_blocks"],
            "n_flagged": row["n_flagged"],
            "threshold_used": row["threshold_used"],
            "threshold_source": row["threshold_source"],
        }
        for row in rows
    ]


def get_results_page(
    db_path: Path,
    analysis_id: str,
    *,
    page: int,
    page_size: int,
    sort: str,
    flagged_only: bool,
    q: str | None,
) -> tuple[int, list[dict[str, Any]]]:
    order_clause = {
        "score_desc": "anomaly_score DESC, block_id ASC",
        "score_asc": "anomaly_score ASC, block_id ASC",
        "block_id": "block_id ASC",
    }[sort]

    where_parts = ["analysis_id = ?"]
    params: list[Any] = [analysis_id]

    if flagged_only:
        where_parts.append("flagged = 1")
    if q:
        where_parts.append("LOWER(block_id) LIKE ?")
        params.append(f"%{q.strip().lower()}%")

    where_sql = " AND ".join(where_parts)
    offset = (page - 1) * page_size

    with connect(db_path) as conn:
        total_row = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM results WHERE {where_sql}",
            params,
        ).fetchone()
        total = int(total_row["cnt"]) if total_row else 0

        rows = conn.execute(
            f"""
            SELECT block_id, anomaly_score, flagged
            FROM results
            WHERE {where_sql}
            ORDER BY {order_clause}
            LIMIT ? OFFSET ?
            """,
            (*params, page_size, offset),
        ).fetchall()

    items = [
        {
            "block_id": row["block_id"],
            "anomaly_score": float(row["anomaly_score"]),
            "flagged": bool(row["flagged"]),
        }
        for row in rows
    ]
    return total, items


def get_block_detail(
    db_path: Path,
    analysis_id: str,
    block_id: str,
) -> dict[str, Any] | None:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT r.block_id, r.anomaly_score, r.flagged, r.counts_json,
                   a.threshold_used
            FROM results r
            JOIN analyses a ON a.id = r.analysis_id
            WHERE r.analysis_id = ? AND r.block_id = ?
            """,
            (analysis_id, block_id),
        ).fetchone()
    if row is None:
        return None
    return {
        "block_id": row["block_id"],
        "anomaly_score": float(row["anomaly_score"]),
        "flagged": bool(row["flagged"]),
        "threshold_used": float(row["threshold_used"]),
        "counts": json.loads(row["counts_json"]),
        "has_sequence": False,
    }
