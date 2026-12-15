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

from .features import action, fixture, vector
from .hosted import predict
from .sparkov_bundle import VERSION, score_boosted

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
app = FastAPI()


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
    if cfg["mode"] != "FIXTURE" or not os.getenv("ANALYST_KEY"):
        raise HTTPException(503)
    if os.getenv("SPARKOV_V2_PARTS") and load_model(VERSION) is None:
        raise HTTPException(503, "Model not ready")
    return {"mode": "FIXTURE", "cards": cards, "shops": shops, "policy": cfg}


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
    f = vector(t, p.amount_cents / 100, m, shops[m][0], cards[card], shops[m][1:], hist)
    try:
        score, parts = fixture(f)
    except Exception:  # noqa: BLE001 - fail closed on any scorer error
        raise HTTPException(503, "Scoring unavailable") from None
    a = action(score, cfg["low"], cfg["high"])
    overflow = False
    if a == "Review":
        count = sum(
            r["action"] == "Review"
            and datetime.fromisoformat(r["event_time"]).astimezone(UTC).date()
            == t.date()
            for r in c.scalars(sa.select(events.c.body).where(events.c.sid == s))
        )
        if count >= cfg["capacity"]:
            a = "Approve"
            overflow = True
    x.update(
        score=score,
        action=a,
        overflow=overflow,
        score_type="FIXTURE",
        model_version="rules-1",
        policy_version="demo-1",
        features=f,
        reasons=parts,
        label=label,
        elapsed_ms=round((time.perf_counter() - start) * 1000, 2),
    )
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
    outcome: Literal["Legitimate", "Fraud"]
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
