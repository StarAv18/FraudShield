import asyncio
import json
import os
import secrets
import time
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Literal
from uuid import UUID

import sqlalchemy as sa
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from .context import contexts
from .features import action, fixture, vector
from .hosted import predict
from .pin import VERSION as ACTIVE
from .release import infer, validate
from .sparkov_bundle import VERSION, score_boosted
from .stream import replay

db = sa.create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
meta = sa.MetaData()
sessions = sa.Table(
    "sessions",
    meta,
    sa.Column("id", sa.String, primary_key=True),
    sa.Column("revision", sa.Integer, nullable=False),
)
events = sa.Table(
    "events",
    meta,
    sa.Column("sid", sa.String, primary_key=True),
    sa.Column("eid", sa.String, primary_key=True),
    sa.Column("body", sa.JSON, nullable=False),
)
reviews = sa.Table(
    "reviews",
    meta,
    sa.Column("sid", sa.String, primary_key=True),
    sa.Column("eid", sa.String, primary_key=True),
    sa.Column("version", sa.Integer, primary_key=True),
    sa.Column("body", sa.JSON, nullable=False),
)
cards = {
    "Maya Chen": [40.73, -74],
    "Leo Patel": [40.76, -74],
    "Zoe Park": [40.75, -73.97],
}
shops = {
    "Green Basket": ["Grocery", 40.72, -74.01],
    "Blue Bottle": ["Coffee", 40.74, -74],
    "Apple Store": ["Electronics", 40.76, -73.97],
    "Pacific Air": ["Travel", 34, -118],
    "Nova Market": ["Retail", 37, -122],
}
with open("configs/fixture.json") as policy_file:
    cfg = json.load(policy_file)
ML = os.getenv("FRAUDSHIELD_MODE", "ML") != "FIXTURE"
categories = dict(
    zip(
        shops,
        ["grocery_pos", "food_dining", "shopping_pos", "travel", "misc_pos"],
        strict=True,
    )
)
app = FastAPI()
failures = 0
requests = {}


@app.middleware("http")
async def guard(request, call_next):
    global failures
    if request.method == "POST":
        key = (request.headers.get("x-session", "")[:40], int(time.monotonic() // 60))
        if len(requests) > 5000:
            for old in list(requests):
                if old[1] != key[1]:
                    requests.pop(old, None)
            if len(requests) > 5000:
                return JSONResponse({"detail": "Busy. Retry later."}, 429)
        requests[key] = requests.get(key, 0) + 1
        if requests[key] > 120:
            return JSONResponse({"detail": "Slow down. Retry next minute."}, 429)
    response = await call_next(request)
    if response.status_code >= 400:
        failures += 1
    return response


@lru_cache(maxsize=1)
def release():
    with db.connect() as c:
        payload = c.scalar(
            sa.text("SELECT payload FROM sparkov_models WHERE version=:v"),
            {"v": ACTIVE},
        )
    try:
        return validate(payload)
    except Exception:  # noqa: BLE001
        raise HTTPException(503, "Model unavailable. Payment held.") from None


def profile():
    if not ML:
        return {
            "mode": "FIXTURE",
            "version": "rules-1",
            "policy": cfg,
            "champion": "Fixture",
        }
    b = release()
    return {
        k: b[k] for k in ("version", "champion", "weights", "policy", "trained", "base")
    } | {"mode": "ML", "calibration": b["calibration"][b["champion"]]["kind"]}


@app.get("/model/info")
def info():
    return profile() | {
        "shops": shops,
        "categories": categories,
        "cards": cards,
        "evaluation": release()["evaluation"] if ML else {},
    }


@app.get("/model/version")
def version_info():
    return profile()


class Purchase(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: UUID
    event_time: AwareDatetime
    amount_cents: int = Field(strict=True, gt=0, le=100000000)
    merchant_id: str
    demo_card_id: str
    currency: Literal["USD"] = "USD"


def session(x_session: UUID = Header()):
    return str(x_session)


def analyst(authorization: str = Header(default="")):
    key = os.getenv("ANALYST_KEY")
    if not key or not secrets.compare_digest(
        authorization.encode(), ("Bearer " + key).encode()
    ):
        raise HTTPException(403, "Analyst key required")


@app.exception_handler(sa.exc.SQLAlchemyError)
async def outage(request, exc):
    return JSONResponse(
        {"detail": "Database unavailable. Retry with the same event ID."}, 503
    )


@app.get("/health/live")
def live():
    return {"live": True}


@app.get("/health/ready")
def ready():
    with db.connect() as c:
        for table in meta.tables.values():
            c.execute(table.select().limit(0))
        c.execute(sa.text("SELECT 1 FROM verification LIMIT 0"))
    if not os.getenv("ANALYST_KEY"):
        raise HTTPException(503)
    if os.getenv("SPARKOV_V2_PARTS") and load_model(VERSION) is None:
        raise HTTPException(503, "Model not ready")
    return profile() | {"cards": cards, "shops": shops}


def lock(c, s):
    c.execute(
        sa.text("INSERT INTO sessions VALUES (:s,0) ON CONFLICT DO NOTHING"), {"s": s}
    )
    c.execute(sessions.select().where(sessions.c.id == s).with_for_update()).first()


def bump(c, s):
    c.execute(
        sessions.update()
        .where(sessions.c.id == s)
        .values(revision=sessions.c.revision + 1)
    )


def get(c, s, e):
    return c.scalar(
        sa.select(events.c.body).where(events.c.sid == s, events.c.eid == e)
    )


def classify(card, m, t, amount, hist):
    b = release()

    def row(at, a, merchant):
        return (
            int(at.timestamp()),
            a,
            merchant,
            categories[merchant],
            *cards[card],
            *shops[merchant][1:],
        )

    rows = [
        row(at, a, k) for at, a, k in hist if int(at.timestamp()) < int(t.timestamp())
    ]
    rows.sort(key=lambda q: (q[0], q[2], q[1]))
    rows.append(row(t, amount, m))
    vectors = list(replay(rows))
    extra = list(
        contexts(((r[0], x) for r, x in zip(rows, vectors, strict=True)), b["context"])
    )[-1]
    values = vectors[-1] + extra
    result = infer(b, values)
    policy = b["policy"]
    result.update(
        features=dict(zip(b["schema"], values, strict=True))
        | {"category": categories[m]},
        action=action(result["score"], policy["low"], policy["high"]),
        score_type="ML",
        policy_version=ACTIVE,
        overflow=False,
    )
    return result


@app.post("/model/compare")
def compare(p: Purchase, s=Depends(session)):
    if not ML:
        raise HTTPException(503, "Fixture mode")
    if p.demo_card_id not in cards or p.merchant_id not in shops:
        raise HTTPException(422, "Unknown profile")
    with db.connect() as c:
        hist = [
            (
                datetime.fromisoformat(r["event_time"]),
                r["amount_cents"] / 100,
                r["merchant_id"],
            )
            for r in c.scalars(sa.select(events.c.body).where(events.c.sid == s))
            if r["demo_card_id"] == p.demo_card_id
        ]
    return classify(
        p.demo_card_id,
        p.merchant_id,
        p.event_time.astimezone(UTC),
        p.amount_cents / 100,
        hist,
    )


def create(c, s, p, label=None):
    start = time.perf_counter()
    card, m = p.demo_card_id, p.merchant_id
    if card not in cards or m not in shops:
        raise HTTPException(422, "Unknown demo profile or merchant")
    x = p.model_dump(mode="json")
    e = x["event_id"]
    old = get(c, s, e)
    if old:
        if any(old[k] != v for k, v in x.items()):
            raise HTTPException(409, "Event ID already used")
        return old
    t = p.event_time.astimezone(UTC)
    hist = [
        (
            datetime.fromisoformat(r["event_time"]),
            r["amount_cents"] / 100,
            r["merchant_id"],
        )
        for r in c.scalars(
            sa.select(events.c.body).where(
                events.c.sid == s, events.c.body["demo_card_id"].as_string() == card
            )
        )
    ]
    if any(a > t for a, *_ in hist):
        raise HTTPException(409, "Advance the clock for this card")
    if ML:
        try:
            prediction = classify(card, m, t, p.amount_cents / 100, hist)
        except Exception:  # noqa: BLE001
            prediction = None
            c.execute(
                sa.text(
                    "INSERT INTO model_health VALUES (:v,current_date,1) ON CONFLICT(version,day) DO UPDATE SET errors=model_health.errors+1"
                ),
                {"v": ACTIVE},
            )
        if prediction is None:
            x.update(
                score=None,
                action="Hold",
                status="Model unavailable · held",
                overflow=False,
                score_type="UNAVAILABLE",
                model_version=ACTIVE,
                features={},
                reasons={},
                label=label,
            )
        else:
            x.update(prediction, label=label)
    else:
        f = vector(
            t, p.amount_cents / 100, m, shops[m][0], cards[card], shops[m][1:], hist
        )
        try:
            score, parts = fixture(f)
        except Exception:  # noqa: BLE001
            raise HTTPException(503, "Scoring unavailable") from None
        x.update(
            score=score,
            action=action(score, cfg["low"], cfg["high"]),
            overflow=False,
            score_type="FIXTURE",
            model_version="rules-1",
            policy_version="demo-1",
            features=f,
            reasons=parts,
            label=label,
        )
    if x["action"] == "Review":
        count = sum(
            r["action"] == "Review"
            and datetime.fromisoformat(r["event_time"]).astimezone(UTC).date()
            == t.date()
            for r in c.scalars(sa.select(events.c.body).where(events.c.sid == s))
        )
        x["overflow"] = count >= (release()["policy"] if ML else cfg)["capacity"]
        x["status"] = (
            "Overflow · pending analyst" if x["overflow"] else "Verification pending"
        )
        x["expires"] = (datetime.now(UTC) + timedelta(minutes=5)).isoformat()
    x["elapsed_ms"] = round((time.perf_counter() - start) * 1000, 2)
    c.execute(events.insert().values(sid=s, eid=e, body=x))
    bump(c, s)
    return x


@app.post("/transactions")
def buy(p: Purchase, s=Depends(session)):
    with db.begin() as c:
        lock(c, s)
        return create(c, s, p)


@app.post("/seed")
def seed(s=Depends(session)):
    with db.begin() as c:
        lock(c, s)
        if c.scalar(sa.select(events.c.eid).where(events.c.sid == s)):
            return
        for i, (minute, shop, amt, card, fraud) in enumerate(
            [
                (0, 0, 37, 0, 0),
                (130, 1, 8, 1, 0),
                (260, 2, 949, 0, 0),
                (390, 3, 736, 2, 1),
                (470, 0, 42, 0, 0),
                (510, 4, 285, 1, 1),
            ]
        ):
            create(
                c,
                s,
                Purchase(
                    event_id=UUID(int=i + 1),
                    event_time=datetime(2026, 1, 5, 8, tzinfo=UTC)
                    + timedelta(minutes=minute),
                    amount_cents=amt * 100,
                    merchant_id=list(shops)[shop],
                    demo_card_id=list(cards)[card],
                ),
                fraud,
            )


@app.get("/transactions")
def feed(
    s=Depends(session), offset: int = 0, limit: int = 100, action: str = "", q: str = ""
):
    with db.connect() as c:
        rows = list(c.scalars(sa.select(events.c.body).where(events.c.sid == s)))
        audit = {}
        for r in c.scalars(
            sa.select(reviews.c.body)
            .where(reviews.c.sid == s)
            .order_by(reviews.c.version)
        ):
            audit.setdefault(r["event_id"], []).append(r)
        by_id = {row["event_id"]: row for row in rows}
        for eid, body in c.execute(
            sa.text("SELECT eid,body FROM verification WHERE sid=:s ORDER BY attempt"),
            {"s": s},
        ):
            row = by_id[eid]
            row["status"] = body["outcome"]
            row.setdefault("checks", []).append(body)
    for row in rows:
        if row.get("status") == "Verification pending" and datetime.fromisoformat(
            row["expires"]
        ) <= datetime.now(UTC):
            row["status"] = "Expired · pending analyst"
    rows.sort(key=lambda r: datetime.fromisoformat(r["event_time"]), reverse=True)
    return [
        dict(r, audit=audit.get(r["event_id"], []))
        for r in rows
        if (not action or action == r["action"])
        and q.lower() in (r["demo_card_id"] + r["merchant_id"] + r["event_id"]).lower()
    ][offset : offset + min(500, max(0, limit))]


@app.get("/transactions/{eid}")
def detail(eid: str, s=Depends(session)):
    with db.connect() as c:
        row = get(c, s, eid)
        if not row:
            raise HTTPException(404)
        row["checks"] = list(
            c.scalars(
                sa.text(
                    "select body from verification where sid=:s and eid=:e order by attempt"
                ),
                {"s": s, "e": eid},
            )
        )
        if row["checks"]:
            row["status"] = row["checks"][-1]["outcome"]
        if row.get("status") == "Verification pending" and datetime.fromisoformat(
            row["expires"]
        ) <= datetime.now(UTC):
            row["status"] = "Expired · pending analyst"
        return dict(
            row,
            audit=list(
                c.scalars(
                    sa.select(reviews.c.body)
                    .where(reviews.c.sid == s, reviews.c.eid == eid)
                    .order_by(reviews.c.version)
                )
            ),
        )


class Review(BaseModel):
    event_id: UUID
    version: int
    outcome: Literal["Legitimate", "Fraud", "Investigate", "Verification pending"]
    note: str = Field(min_length=1, max_length=500)


@app.post("/reviews", dependencies=[Depends(analyst)])
def review(r: Review, s=Depends(session)):
    e = str(r.event_id)
    with db.begin() as c:
        lock(c, s)
        if not get(c, s, e):
            raise HTTPException(404)
        n = c.scalar(
            sa.select(sa.func.count())
            .select_from(reviews)
            .where(reviews.c.sid == s, reviews.c.eid == e)
        )
        if n != r.version:
            raise HTTPException(409, "Refresh stale review")
        body = dict(**r.model_dump(mode="json"), at=datetime.now(UTC).isoformat())
        body.update(
            source="Authenticated analyst", model_version=get(c, s, e)["model_version"]
        )
        c.execute(reviews.insert().values(sid=s, eid=e, version=n, body=body))
        bump(c, s)
        return body


@app.get("/stream")
async def stream(
    request: Request, workspace: UUID, last_event_id: str = Header(default="")
):
    async def changes():
        last = last_event_id
        while not await request.is_disconnected():
            with db.connect() as c:
                rev = str(
                    c.scalar(
                        sa.select(sessions.c.revision).where(
                            sessions.c.id == str(workspace)
                        )
                    )
                )
            if rev != last:
                yield f"id: {rev}\ndata: {rev}\n\n"
                last = rev
            else:
                yield ": ping\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(
        changes(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@lru_cache(maxsize=3)
def load_model(version):
    with db.connect() as connection:
        return connection.scalar(
            sa.text("SELECT payload FROM sparkov_models WHERE version = :v"),
            {"v": version},
        )


@app.get("/model")
def sparkov(
    amount: float = 100,
    hour: int = 12,
    category: str = "grocery_pos",
    engine: Literal["default", "lightgbm", "history"] = "default",
    minutes: int = -1,
    previous: float = 0,
    recent: int = 0,
    week: int = 0,
    average: float = 0,
    day: int = 0,
    peak_day: float = 0,
    peak_week: float = 0,
):
    """Score a synthetic example with the active versioned Neon model."""
    if not (0 <= amount <= 1_000_000 and 0 <= hour <= 23):
        raise HTTPException(422, "Invalid amount or hour")
    version = VERSION if os.getenv("SPARKOV_V2_PARTS") else "tree-1"
    if engine == "lightgbm":
        version = "boost-2"
    history = ()
    if engine == "history":
        version = "history-3"
        history = (minutes, previous, recent, week, average, day, peak_day, peak_week)
        if not (
            -1 <= minutes <= 100000000
            and 0 <= previous <= 1000000
            and 0 <= recent <= day <= week <= 1000000
            and 0 <= average <= peak_week <= 1000000
            and 0 <= peak_day <= peak_week
            and (minutes != -1 or previous == 0)
            and (bool(recent) == (0 <= minutes < 360) or minutes == 360)
            and (bool(day) == (0 <= minutes < 1440) or minutes == 1440)
            and (bool(week) == (0 <= minutes < 10080) or minutes == 10080)
            and (peak_day >= previous if day else peak_day == 0)
            and (peak_week >= previous if week else peak_week == 0)
        ):
            raise HTTPException(422, "Check previous amounts, counts and time windows")
    model = load_model(version)
    if not model:
        load_model.cache_clear()
        raise HTTPException(503, "Model unavailable")
    categories = model["categories"]
    if category not in categories:
        raise HTTPException(422, "Unknown category")
    if version in ("boost-2", "history-3"):
        m = model["metrics"]
        return {
            "score": predict(model, amount, hour, category, history),
            "categories": categories,
            "version": version,
            "threshold": model.get("cutoff", 0.5),
            "metrics": {
                **m,
                "precision": m["tp"] / (m["tp"] + m["fp"]),
                "recall": m["tp"] / (m["tp"] + m["fn"]),
            },
        }
    if version == VERSION:
        return {
            "score": score_boosted(model, amount, hour, category),
            "categories": categories,
            "metrics": model["metrics"],
            "version": version,
            "threshold": model["cutoff"],
        }
    values = [amount, hour, *(category == c for c in categories)]
    index = 0
    while True:
        feature, threshold, left, right, score = model["nodes"][index]
        if left == -1:
            return {
                "score": score,
                "categories": categories,
                "metrics": model["metrics"],
                "version": version,
                "threshold": 0.5,
            }
        index = left if values[feature] <= threshold else right


class Check(BaseModel):
    event_id: UUID
    result: Literal["pass", "fail"]
    attempt: int = Field(ge=1, le=3)


@app.post("/verify")
def verify(data: Check, s=Depends(session)):
    e = str(data.event_id)
    with db.begin() as c:
        lock(c, s)
        row = get(c, s, e)
        if (
            not row
            or row["action"] != "Review"
            or row["overflow"]
            or not row.get("expires")
        ):
            raise HTTPException(409, "Not eligible for simulated verification")
        checks = list(
            c.scalars(
                sa.text(
                    "SELECT body FROM verification WHERE sid=:s AND eid=:e ORDER BY attempt"
                ),
                {"s": s, "e": e},
            )
        )
        if (
            len(checks) != data.attempt - 1
            or (checks and checks[-1]["outcome"] != "Verification pending")
            or c.scalar(
                sa.select(reviews.c.version)
                .where(reviews.c.sid == s, reviews.c.eid == e)
                .limit(1)
            )
            is not None
        ):
            raise HTTPException(409, "Already handled or stale. Refresh.")
        now = datetime.now(UTC)
        outcome = "Verification pending"
        if now >= datetime.fromisoformat(row["expires"]):
            outcome = "Expired · pending analyst"
        elif data.result == "pass":
            outcome = "Verified · simulated approval"
        elif data.attempt == 3:
            outcome = "Failed · pending analyst"
        body = dict(**data.model_dump(mode="json"), at=now.isoformat(), outcome=outcome)
        c.execute(
            sa.text("INSERT INTO verification VALUES (:s,:e,:n,CAST(:b AS jsonb))"),
            {"s": s, "e": e, "n": data.attempt, "b": json.dumps(body)},
        )
        bump(c, s)
        return body


@app.get("/monitoring")
def monitoring(s=Depends(session)):
    from bisect import bisect_right
    from math import log

    data = feed(s, limit=500)
    with db.connect() as c:
        outages = (
            c.scalar(
                sa.text(
                    "select errors from model_health where version=:v and day=current_date"
                ),
                {"v": ACTIVE},
            )
            or 0
        )
    live = [
        r for r in data if r.get("model_version") == ACTIVE and r["score"] is not None
    ]
    bins = [0] * 6
    for r in live:
        bins[bisect_right([10, 50, 100, 250, 500], r["amount_cents"] / 100)] += 1
    b = release()["baseline"] if ML else bins

    def norm(x):
        return [(v + 0.5) / (sum(x) + 3) for v in x]

    psi = sum((u - v) * log(u / v) for u, v in zip(norm(b), norm(bins), strict=True))
    labels = [
        (r["score"], int(r["audit"][-1]["outcome"] == "Fraud"))
        for r in live
        if r["audit"] and r["audit"][-1]["outcome"] in ("Fraud", "Legitimate")
    ]
    return profile() | {
        "rows": len(data),
        "amount_bins": bins,
        "amount_psi": round(psi, 4) if live else None,
        "api_errors_since_start": failures,
        "holds_today": outages,
        "health": "Ready" if ML else "Fixture",
        "reviewed": len(labels),
        "review_brier": sum((a - b) ** 2 for a, b in labels) / len(labels)
        if labels
        else None,
        "missing_rate": sum(r["score"] is None for r in data) / len(data)
        if data
        else None,
        "unknown_categories": sum(
            r["features"].get("category") not in categories.values() for r in live
        ),
        "latency_ms": sum(r["elapsed_ms"] for r in data) / len(data) if data else None,
    }
