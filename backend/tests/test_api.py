"""End-to-end API tests (run against real artifacts and reference fixtures)."""

from __future__ import annotations

import io
import json
import random

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.tests.conftest import ARTIFACTS_DIR, FIXTURES_DIR, has_reference_fixtures


def _upload_csv(client: TestClient, csv_text: str, filename: str = "blocks.csv", threshold: str | None = None):
    data = {}
    if threshold is not None:
        data["threshold"] = threshold
    files = {"file": (filename, io.BytesIO(csv_text.encode("utf-8")), "text/csv")}
    return client.post("/api/analyses", files=files, data=data)


def _require_fixtures():
    if not has_reference_fixtures():
        pytest.skip(
            "Reference fixtures missing: place sample_20_blocks.csv and "
            "expected_scores_20_blocks.csv in backend/tests/fixtures/."
        )


def test_health_returns_ok_and_model_name(real_client):
    client, _ = real_client
    config = json.loads((ARTIFACTS_DIR / "config.json").read_text(encoding="utf-8"))
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["model_name"] == config["model"]
    assert body["n_features"] == len(config["feature_columns"])
    assert body["threshold"] == pytest.approx(config["threshold"])


def test_reference_20_blocks_match_expected_scores(real_client):
    _require_fixtures()
    client, _ = real_client

    sample_bytes = (FIXTURES_DIR / "sample_20_blocks.csv").read_bytes()
    expected_df = pd.read_csv(FIXTURES_DIR / "expected_scores_20_blocks.csv")

    resp = client.post(
        "/api/analyses",
        files={"file": ("sample_20_blocks.csv", io.BytesIO(sample_bytes), "text/csv")},
    )
    assert resp.status_code == 202
    analysis_id = resp.json()["analysis_id"]

    status_resp = client.get(f"/api/analyses/{analysis_id}")
    assert status_resp.status_code == 200
    status_body = status_resp.json()
    assert status_body["status"] == "done"
    assert status_body["n_blocks"] == len(expected_df)
    assert status_body["threshold_source"] == "saved"

    results_resp = client.get(f"/api/analyses/{analysis_id}/results?page_size=100")
    assert results_resp.status_code == 200
    items = {item["block_id"]: item for item in results_resp.json()["items"]}

    for _, row in expected_df.iterrows():
        got = items[str(row["block_id"])]
        assert got["anomaly_score"] == pytest.approx(float(row["score"]), abs=1e-9)
        assert got["flagged"] is bool(row["flagged"])


def test_column_order_does_not_matter(real_client):
    _require_fixtures()
    client, _ = real_client

    df = pd.read_csv(FIXTURES_DIR / "sample_20_blocks.csv")
    cols = list(df.columns)
    rng = random.Random(123)
    rng.shuffle(cols)
    shuffled_csv = df[cols].to_csv(index=False)

    expected_df = pd.read_csv(FIXTURES_DIR / "expected_scores_20_blocks.csv")
    resp = _upload_csv(client, shuffled_csv, "shuffled.csv")
    assert resp.status_code == 202
    analysis_id = resp.json()["analysis_id"]

    items = {
        item["block_id"]: item
        for item in client.get(f"/api/analyses/{analysis_id}/results?page_size=100").json()["items"]
    }
    for _, row in expected_df.iterrows():
        assert items[str(row["block_id"])]["anomaly_score"] == pytest.approx(
            float(row["score"]), abs=1e-9
        )


def test_missing_column_rejected_with_name(real_client):
    client, _ = real_client
    features = client.get("/api/model").json()["feature_columns"]
    missing_col = features[-1]
    present = features[:-1]
    csv_text = f"block_id,{','.join(present)}\nblk_1,{','.join(['0'] * len(present))}\n"

    resp = _upload_csv(client, csv_text)
    assert resp.status_code == 400
    err = resp.json()["error"]
    assert err["code"] == "MISSING_COLUMNS"
    assert missing_col in err["message"]


def test_extra_columns_ignored_and_listed(real_client):
    client, _ = real_client
    features = client.get("/api/model").json()["feature_columns"]
    csv_text = (
        f"block_id,{','.join(features)},Label,Type\n"
        f"blk_1,{','.join(['0'] * len(features))},Normal,test\n"
    )

    resp = _upload_csv(client, csv_text)
    assert resp.status_code == 202
    analysis_id = resp.json()["analysis_id"]
    status = client.get(f"/api/analyses/{analysis_id}").json()
    assert status["ignored_columns"] == ["Label", "Type"]


@pytest.mark.parametrize(
    ("bad_value", "expected_code"),
    [
        ("abc", "NON_NUMERIC_COUNT"),
        ("-1", "NEGATIVE_COUNT"),
        ("2.5", "NON_INTEGER_COUNT"),
    ],
)
def test_invalid_count_values_rejected(real_client, bad_value, expected_code):
    client, _ = real_client
    features = client.get("/api/model").json()["feature_columns"]
    values = ["0"] * len(features)
    values[0] = bad_value
    csv_text = f"block_id,{','.join(features)}\nblk_1,{','.join(values)}\n"

    resp = _upload_csv(client, csv_text)
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == expected_code


def test_duplicate_block_id_and_empty_file_rejected(real_client):
    client, _ = real_client
    features = client.get("/api/model").json()["feature_columns"]
    row = f"blk_dup,{','.join(['0'] * len(features))}"
    dup_csv = f"block_id,{','.join(features)}\n{row}\n{row}\n"

    resp_dup = _upload_csv(client, dup_csv)
    assert resp_dup.status_code == 400
    assert resp_dup.json()["error"]["code"] == "DUPLICATE_BLOCK_ID"

    resp_empty = _upload_csv(client, "")
    assert resp_empty.status_code == 400
    assert resp_empty.json()["error"]["code"] == "EMPTY_FILE"


def test_all_zero_blocks_no_anomalies_flagged(real_client):
    client, _ = real_client
    features = client.get("/api/model").json()["feature_columns"]
    csv_text = f"block_id,{','.join(features)}\nblk_zero,{','.join(['0'] * len(features))}\n"

    resp = _upload_csv(client, csv_text, threshold="1.1")
    assert resp.status_code == 202
    analysis_id = resp.json()["analysis_id"]
    status = client.get(f"/api/analyses/{analysis_id}").json()
    assert status["status"] == "done"
    assert status["n_flagged"] == 0


def test_custom_threshold_and_results_query_and_block_detail(real_client):
    _require_fixtures()
    client, _ = real_client

    sample_bytes = (FIXTURES_DIR / "sample_20_blocks.csv").read_bytes()
    resp = client.post(
        "/api/analyses",
        files={"file": ("sample_20_blocks.csv", io.BytesIO(sample_bytes), "text/csv")},
        data={"threshold": "0.0"},
    )
    assert resp.status_code == 202
    analysis_id = resp.json()["analysis_id"]

    status = client.get(f"/api/analyses/{analysis_id}").json()
    assert status["threshold_source"] == "custom"
    assert status["n_flagged"] == 20

    page1 = client.get(
        f"/api/analyses/{analysis_id}/results?page=1&page_size=5&sort=score_desc&flagged_only=true"
    ).json()
    assert page1["total"] == 20
    assert len(page1["items"]) == 5
    scores = [item["anomaly_score"] for item in page1["items"]]
    assert scores == sorted(scores, reverse=True)

    first_block = page1["items"][0]["block_id"]
    detail = client.get(f"/api/analyses/{analysis_id}/blocks/{first_block}").json()
    assert detail["block_id"] == first_block
    assert detail["has_sequence"] is False
    assert isinstance(detail["counts"], dict)


def test_restart_persistence(real_client):
    client, db_path = real_client
    features = client.get("/api/model").json()["feature_columns"]
    csv_text = f"block_id,{','.join(features)}\nblk_persist,{','.join(['0'] * len(features))}\n"

    resp = _upload_csv(client, csv_text, filename="persist.csv")
    assert resp.status_code == 202
    analysis_id = resp.json()["analysis_id"]

    # Build a new app instance pointing at the same SQLite DB.
    with TestClient(create_app(artifact_dir=ARTIFACTS_DIR, db_path=db_path)) as client2:
        history = client2.get("/api/analyses").json()
        assert any(item["analysis_id"] == analysis_id for item in history)
