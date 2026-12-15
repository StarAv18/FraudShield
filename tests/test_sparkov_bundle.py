import base64
import gzip
import hashlib
import json

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from fraudshield import api
from fraudshield.sparkov_bundle import VERSION, install, score_boosted, validate


def bundle():
    return {
        "categories": ["home", "travel"],
        "cutoff": 0.5,
        "base_margin": 0.0,
        "calibration": "sigmoid",
        "calibrator": {"coef": 1.0, "intercept": 0.0},
        "trees": [[[0, 50.0, 1, 2], [-1, -1.0, -1, -1], [-1, 1.0, -1, -1]]],
        "metrics": {"average_precision": 0.8},
    }


def test_bundle_score_and_strict_xgboost_boundary():
    model = bundle()
    validate(model)
    assert score_boosted(model, 49, 12, "home") == pytest.approx(0.2689414)
    assert score_boosted(model, 50, 12, "home") == pytest.approx(0.7310586)
    model["trees"][0][0][-1] = 0
    with pytest.raises(ValueError, match="Invalid tree"):
        validate(model)


def test_private_model_install_and_api(monkeypatch):
    with api.db.begin() as c:
        c.execute(
            sa.text(
                "CREATE TABLE IF NOT EXISTS sparkov_models (version text PRIMARY KEY,payload jsonb NOT NULL)"
            )
        )
        c.execute(
            sa.text("DELETE FROM sparkov_models WHERE version=:v"), {"v": VERSION}
        )
    data = json.dumps(bundle()).encode()
    monkeypatch.setenv("SPARKOV_V2_PARTS", "1")
    monkeypatch.setenv(
        "SPARKOV_V2_PART_00", base64.b64encode(gzip.compress(data)).decode()
    )
    monkeypatch.setenv("SPARKOV_V2_SHA256", "invalid")
    with pytest.raises(ValueError, match="checksum"):
        install()
    monkeypatch.setenv("SPARKOV_V2_SHA256", hashlib.sha256(data).hexdigest())
    try:
        install()
        install()
        api.load_model.cache_clear()
        with TestClient(api.app) as client:
            result = client.get("/model", params={"amount": 50, "category": "home"})
            assert result.status_code == 200
            assert result.json()["version"] == VERSION
            assert result.json()["score"] == pytest.approx(0.7310586)
            assert result.json()["threshold"] == 0.5
            assert "trees" not in result.json()
    finally:
        with api.db.begin() as c:
            c.execute(
                sa.text("DELETE FROM sparkov_models WHERE version=:v"), {"v": VERSION}
            )
        api.load_model.cache_clear()
