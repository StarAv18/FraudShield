import math
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from fraudshield import api
from fraudshield.context import EDGES, EXTRA, contexts
from fraudshield.release import infer, validate
from fraudshield.stream import CATEGORIES, NAMES, replay


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api, "ML", True)
    with TestClient(api.app, headers={"X-Session": str(uuid4())}) as c:
        yield c


def payload():
    return {
        "event_id": str(uuid4()),
        "amount_cents": 60000,
        "merchant_id": "Blue Bottle",
        "demo_card_id": "Maya Chen",
        "event_time": "2026-01-06T23:00:00Z",
    }


def test_ties():
    x = [
        (j, a, "m", "home", 0, 0, 0, 1)
        for j, a in [(0, 1), (300, 4), (300, 8), (301, 7)]
    ]
    rows = [dict(zip(NAMES, f, strict=True)) for f in replay(x)]
    assert rows[0]["cold"] == 1 and rows[2]["mean"] == 1
    assert rows[-1]["five"] == 2 and rows[-1]["day"] == 3 and rows[-1]["peak7"] == 8
    assert rows[-1]["km"] == pytest.approx(111.195, rel=0.001)


def test_integrity(client, monkeypatch):
    with pytest.raises(ValueError):
        validate({"compressed": "YmFk"})

    def unavailable():
        raise ValueError

    monkeypatch.setattr(api, "release", unavailable)
    p = payload()
    r = client.post("/transactions", json=p).json()
    assert r["action"] == "Hold" and r["score"] is None
    assert client.post("/transactions", json=p).json() == r


@pytest.mark.parametrize("outcome", ["pass", "fail", "overflow", "expired"])
def test_verify(client, monkeypatch, outcome):
    monkeypatch.setattr(
        api,
        "classify",
        lambda *args: {
            "action": "Review",
            "score": 0.2,
            "model_version": "test",
            "overflow": False,
        },
    )
    monkeypatch.setattr(
        api,
        "release",
        lambda: {"policy": {"capacity": 0 if outcome == "overflow" else 2}},
    )
    p = payload()
    r = client.post("/transactions", json=p).json()
    assert r["action"] == "Review"
    if outcome == "expired":
        import datetime

        class Future(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return super().now(tz) + datetime.timedelta(minutes=6)

        monkeypatch.setattr(api, "datetime", Future)
    for n in range(1, 4 if outcome == "fail" else 2):
        data = {
            "event_id": p["event_id"],
            "attempt": n,
            "result": "fail" if outcome == "fail" else "pass",
        }
        response = client.post("/verify", json=data)
        if outcome == "overflow":
            assert r["overflow"] and response.status_code == 409
            return
        assert response.status_code == 200
        assert client.post("/verify", json=data).status_code == 409
    assert (
        client.get("/transactions")
        .json()[0]["status"]
        .startswith(
            {"pass": "Verified", "fail": "Failed", "expired": "Expired"}[outcome]
        )
    )


@pytest.mark.skipif(
    not Path("artifacts/envelope.json").exists(), reason="Private release integration"
)
def test_live_model(client):
    b = api.release()
    assert math.isclose(sum(b["weights"].values()), 1)
    p = payload()
    for a in [60000, 90000, 100]:
        p = payload() | {"amount_cents": a}
        before = client.post("/model/compare", json=p).json()
        row = client.post("/transactions", json=p).json()
        assert row["score"] == before["score"]
        assert row["model_version"] == api.ACTIVE
        assert row["action"] == {60000: "Review", 90000: "Block", 100: "Approve"}[a]
        assert set(row["reasons"]) == set(NAMES + EXTRA)
        assert sum(row["reasons"].values()) + row["base"] == pytest.approx(row["score"])
        assert (
            infer(b, [row["features"][i] for i in b["schema"]], False)["score"]
            == row["score"]
        )
    with pytest.raises(ValueError):
        infer(b, [math.nan] * len(b["schema"]))
    assert client.get("/monitoring").json()["rows"] == 3


def test_interruption(client, monkeypatch):
    def offline():
        raise api.sa.exc.OperationalError("offline", {}, TimeoutError())

    monkeypatch.setattr(api.db, "connect", offline)
    assert client.get("/health/ready").status_code == 503
    assert client.get("/transactions").status_code == 503


def test_incompatible(monkeypatch):
    import base64
    import hashlib
    import json
    import zlib

    from fraudshield import pin

    for field, value in (
        ("version", "old"),
        ("schema", ["wrong"]),
        ("weights", {"Forest": -1}),
    ):
        raw_bytes = zlib.compress(
            json.dumps(
                {
                    "version": pin.VERSION,
                    "schema": NAMES + EXTRA,
                    "context": [0.0] * (2 * len(CATEGORIES) * (len(EDGES) + 1)),
                    "weights": {"MLP": 1},
                    field: value,
                }
            ).encode()
        )
        monkeypatch.setattr(pin, "SHA256", hashlib.sha256(raw_bytes).hexdigest())
        with pytest.raises(ValueError):
            validate({"compressed": base64.b64encode(raw_bytes)})


def test_ml_boundaries():
    from fraudshield.features import action

    assert [action(v, 0.05, 0.75) for v in [0.049, 0.05, 0.749, 0.75]] == [
        "Approve",
        "Review",
        "Review",
        "Block",
    ]


def test_risk_windows():
    x = [(t, 550, "m", "home", 0, 0, 0, 1) for t in [0, 0, 86400, 259201]]
    table = [0.2] * (2 * len(CATEGORIES) * (len(EDGES) + 1))
    rows = list(contexts(zip([r[0] for r in x], replay(x), strict=True), table))
    assert rows[1][1:] == [0] * 7
    assert rows[2][4:] == [0.4, 2, 1, 2]
    assert rows[3][2:] == [0, 0.2, 0, 1, 1, 1]


@pytest.mark.skipif(
    not Path("artifacts/envelope.json").exists(), reason="Private release integration"
)
def test_path_matches_independent_rescoring(client):
    from random import Random

    from fraudshield.release import path_scores, probability

    b = api.release()
    ref = b["reference"]
    rng = Random(173)
    for _ in range(10):
        x = [
            rng.uniform(-10, 1000) if i < 33 else rng.randrange(2)
            for i in range(len(ref))
        ]
        path = list(range(len(x)))
        rng.shuffle(path)
        row = ref.copy()
        expected = [probability(b, row)]
        for i in path:
            row[i] = x[i]
            expected.append(probability(b, row))
        assert path_scores(b, x, path) == expected
