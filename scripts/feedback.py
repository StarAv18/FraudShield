"""Offline audit only. Require BOTH mature labels and an audited sampling design before reuse."""

import hashlib
import json
import os
from pathlib import Path

import sqlalchemy as sa

from fraudshield.pin import VERSION
from fraudshield.stream import NAMES

engine = sa.create_engine(os.environ["DATABASE_URL"])
with engine.connect() as c:
    rows = c.execute(
        sa.text("""SELECT DISTINCT ON (e.sid,e.eid) e.body,r.body
 FROM events e JOIN reviews r USING(sid,eid)
 ORDER BY e.sid,e.eid,r.version DESC""")
    )
    accepted = []
    for event, review in rows:
        if (
            event.get("model_version") == VERSION
            and review.get("source") == "Authenticated analyst"
            and review["outcome"] in ("Fraud", "Legitimate")
            and event.get("label") is None
            and set(NAMES) <= event["features"].keys()
            and review["note"].strip()
        ):
            accepted.append(
                [
                    event["event_time"],
                    *[event["features"][k] for k in NAMES],
                    int(review["outcome"] == "Fraud"),
                ]
            )
data = json.dumps(sorted(accepted), allow_nan=False).encode()
digest = hashlib.sha256(data).hexdigest()
Path("artifacts").mkdir(exist_ok=True)
Path(f"artifacts/review-{digest}.json").write_bytes(data)
print(len(accepted), "quarantined examples", digest)
