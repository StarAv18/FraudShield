"""Install a private, pinned release without overwriting any prior version."""

import json
import os
from pathlib import Path

import sqlalchemy as sa

from fraudshield.release import validate

payload = Path("artifacts/envelope.json").read_text()
bundle = validate(json.loads(payload))
with sa.create_engine(os.environ["DATABASE_URL"]).begin() as c:
    c.execute(
        sa.text(
            "INSERT INTO sparkov_models(version,payload) VALUES (:v,CAST(:p AS jsonb)) ON CONFLICT DO NOTHING"
        ),
        {"v": bundle["version"], "p": payload},
    )
    current = c.scalar(
        sa.text("SELECT payload FROM sparkov_models WHERE version=:v"),
        {"v": bundle["version"]},
    )
    if current != json.loads(payload):
        raise ValueError("Version already assigned to different bytes")
    print("Verified", bundle["version"])
