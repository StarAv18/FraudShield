from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from fraudshield import api


def test_hosted_tree():
    model = {
        "categories": ["home", "travel"],
        "metrics": {"tp": 1, "fp": 1, "fn": 1},
        "trees": [
            [[0, 50, 1, 2], [-1, -2], [4, 0.5, 3, 4], [-1, 0], [-1, 2]],
            [[2, 0.5, 1, 2], [-1, 0], [-1, 1]],
        ],
    }
    with (
        patch.object(api, "load_model", return_value=model),
        TestClient(api.app) as client,
    ):
        assert client.get(
            "/model?engine=lightgbm&hour=23&amount=51&category=home"
        ).json()["score"] == pytest.approx(0.73105858)
        for amount, category, expected in [
            (50, "travel", 0.11920292),
            (51, "home", 0.5),
            (51, "travel", 0.88079708),
        ]:
            response = client.get(
                "/model",
                params={"engine": "lightgbm", "amount": amount, "category": category},
            )
            assert response.json()["score"] == pytest.approx(expected)
            assert "trees" not in response.json()
        for query in ["hour=24", "amount=-1", "category=invalid"]:
            assert client.get("/model?engine=lightgbm&" + query).status_code == 422


def test_history_api():
    model = {
        "categories": ["home"],
        "cutoff": 0.4,
        "metrics": {"tp": 1, "fp": 1, "fn": 1},
        "trees": [[[10, 100, 1, 2], [-1, -2], [-1, 2]]],
    }
    with (
        patch.object(api, "load_model", return_value=model),
        TestClient(api.app) as client,
    ):
        url = "/model?engine=history&category=home"
        assert client.get(url).json()["score"] < 0.4
        assert client.get(url + "&recent=3").status_code == 422
        response = client.get(
            url
            + "&minutes=10&previous=200&recent=1&week=1&day=1&average=200&peak_day=200&peak_week=200"
        )
        assert response.json()["score"] > 0.4
        assert response.json()["threshold"] == 0.4
