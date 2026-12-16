import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from fraudshield import api
from fraudshield.features import action, vector


@pytest.fixture
def c(monkeypatch):
    monkeypatch.setattr(api, "ML", False)
    with TestClient(api.app, headers={"X-Session": str(uuid4())}) as client:
        yield client


def body():
    return {
        "event_id": str(uuid4()),
        "event_time": "2026-01-06T10:00:00Z",
        "amount_cents": 5000,
        "demo_card_id": "Maya Chen",
        "merchant_id": "Green Basket",
    }


def test_history():
    t = datetime.now()
    h = [(t - timedelta(minutes=5), 20, "a"), (t - timedelta(days=1), 40, "b")]

    def f():
        return vector(t, 150, "a", "Food", (0, 0), (0, 0), h)

    x = f()
    assert x["five"] == 1 and x["day"] == 2 and x["ratio"] == 5
    h.extend([(t, 500, "c"), (t + timedelta(days=1), 900, "a")])
    assert x == f()
    h.clear()
    assert f()["cold"]
    h.append((t - timedelta(minutes=1), 0, "b"))
    assert f()["ratio"] == 15000


def test_boundaries():
    assert [action(s, 0.4, 0.8) for s in [0.39, 0.4, 0.8]] == [
        "Approve",
        "Review",
        "Block",
    ]


def test_concurrency(c):
    p = body()
    with ThreadPoolExecutor(20) as pool:
        responses = list(pool.map(lambda _: c.post("/transactions", json=p), range(20)))
    assert all(
        r.status_code == 200 and r.json() == responses[0].json() for r in responses
    )
    assert len(c.get("/transactions").json()) == 1
    assert c.post("/transactions", json=dict(p, amount_cents=22)).status_code == 409
    assert (
        c.post(
            "/transactions", json=dict(body(), event_time="2025-01-01T00:00:00Z")
        ).status_code
        == 409
    )
    assert (
        c.get(
            "/transactions/" + p["event_id"], headers={"X-Session": str(uuid4())}
        ).status_code
        == 404
    )


def test_review(c):
    c.post("/seed")
    c.post("/seed")
    rows = c.get("/transactions").json()
    assert len(rows) == 6
    r = {
        "event_id": rows[0]["event_id"],
        "version": 0,
        "note": "verified",
        "outcome": "Fraud",
    }
    assert c.post("/reviews", json=r).status_code == 403
    c.headers["Authorization"] = "Bearer " + os.environ["ANALYST_KEY"]
    assert c.post("/reviews", json=r).status_code == 200
    assert c.post("/reviews", json=r).status_code == 409


@pytest.mark.parametrize(
    "invalid",
    [
        {"amount_cents": -1},
        {"currency": "INR"},
        {"event_time": "bad"},
        {"merchant_id": "unknown"},
    ],
)
def test_invalid(c, invalid):
    assert c.post("/transactions", json=dict(body(), **invalid)).status_code == 422


def test_failure(c, monkeypatch):
    def broken(_):
        raise ValueError()

    monkeypatch.setattr(api, "fixture", broken)
    assert c.post("/transactions", json=body()).status_code == 503
    assert not c.get("/transactions").json()
