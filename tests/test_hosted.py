from unittest.mock import patch

from fastapi.testclient import TestClient

from fraudshield import api


def test_hosted_tree():
    model = {
        "categories": ["home", "travel"],
        "metrics": {},
        "nodes": [
            [0, 50, 1, 2, 0],
            [-2, -2, -1, -1, 0.01],
            [3, 0.5, 3, 4, 0],
            [-2, -2, -1, -1, 0.1],
            [-2, -2, -1, -1, 0.8],
        ],
    }
    with patch.object(api.db, "connect") as connect, TestClient(api.app) as client:
        connect.return_value.__enter__.return_value.scalar.return_value = model
        for amount, category, expected in [
            (50, "travel", 0.01),
            (51, "home", 0.1),
            (51, "travel", 0.8),
        ]:
            response = client.get(
                "/model", params={"amount": amount, "category": category}
            )
            assert response.json()["score"] == expected
            assert "nodes" not in response.json()
        for query in ["hour=24", "amount=-1", "category=invalid"]:
            assert client.get("/model?" + query).status_code == 422
