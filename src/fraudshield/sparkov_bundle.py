"""Load a private boosted model into Neon. Raw data never reaches Render."""

import base64
import gzip
import hashlib
import itertools
import json
import math
import os
import struct
from bisect import bisect_right

import sqlalchemy as sa

VERSION = "boosted-2"


def float32(x):
    return struct.unpack(">f", struct.pack(">f", x))[0]


def score_boosted(payload, amount, hour, category):
    """Evaluate XGBoost's numeric splits exactly on the serving input schema."""
    values = [float32(amount), hour, round(amount * 100) % 100]
    values.extend(category == c for c in payload["categories"])
    margin = float32(payload["base_margin"])
    for tree in payload["trees"]:
        index = 0
        while True:
            feat, split, yes, no = tree[index]
            if yes == -1:
                margin = float32(margin + split)
                break
            index = yes if values[feat] < split else no
    curve = payload["calibrator"]
    if payload["calibration"] == "sigmoid":
        z = curve["coef"] * margin + curve["intercept"]
        return 1 / (1 + math.exp(-max(-700.0, min(700.0, z))))
    x, y = curve["x"], curve["y"]
    i = bisect_right(x, margin)
    if i == 0:
        return y[0]
    if i == len(x):
        return y[-1]
    return y[i - 1] + (margin - x[i - 1]) * (y[i] - y[i - 1]) / (x[i] - x[i - 1])


def validate(payload):
    trees = payload["trees"]
    categories = payload["categories"]
    if not 1 <= len(trees) <= 256 or not 1 <= len(categories) <= 32:
        raise ValueError("Unexpected model dimensions")
    if len(set(categories)) != len(categories):
        raise ValueError("Duplicate category")
    if not math.isfinite(payload["base_margin"]) or not 0 < payload["cutoff"] < 1:
        raise ValueError("Invalid score configuration")
    for tree in trees:
        if not 1 <= len(tree) <= 600:
            raise ValueError("Unexpected tree size")
        for pos, (feat, split, yes, no) in enumerate(tree):
            if not math.isfinite(split):
                raise ValueError("Invalid split or leaf")
            if (yes, no) == (-1, -1):
                continue
            if not (
                0 <= feat < 3 + len(categories)
                and pos < yes < len(tree)
                and pos < no < len(tree)
            ):
                raise ValueError("Invalid tree structure")
    curve = payload["calibrator"]
    if payload["calibration"] == "sigmoid":
        if (
            not math.isfinite(curve["coef"])
            or curve["coef"] <= 0
            or not math.isfinite(curve["intercept"])
        ):
            raise ValueError("Invalid sigmoid")
    elif payload["calibration"] == "isotonic":
        x, y = curve["x"], curve["y"]
        if len(x) != len(y) or not 2 <= len(x) <= 100_000:
            raise ValueError("Invalid calibration dimensions")
        if any(not math.isfinite(v) for v in x) or any(not 0 <= v <= 1 for v in y):
            raise ValueError("Invalid calibration knots")
        if any(a >= b for a, b in itertools.pairwise(x)) or any(
            a > b for a, b in itertools.pairwise(y)
        ):
            raise ValueError("Calibration must be monotonic")
    else:
        raise ValueError("Unsupported calibration")
    score_boosted(payload, 100, 12, categories[0])


def install():
    count = int(os.environ["SPARKOV_V2_PARTS"])
    if not 1 <= count <= 48:
        raise ValueError("Invalid private bundle part count")
    data = gzip.decompress(
        base64.b64decode(
            "".join(os.environ[f"SPARKOV_V2_PART_{i:02d}"] for i in range(count)),
            validate=True,
        )
    )
    sha = hashlib.sha256(data).hexdigest()
    if sha != os.environ["SPARKOV_V2_SHA256"]:
        raise ValueError("Model bundle checksum mismatch")
    payload = json.loads(data)
    validate(payload)
    engine = sa.create_engine(os.environ["DATABASE_URL"])
    with engine.begin() as conn:
        conn.execute(
            sa.text(
                "INSERT INTO sparkov_models(version,payload) VALUES (:v,CAST(:p AS jsonb)) ON CONFLICT (version) DO NOTHING"
            ),
            {"v": VERSION, "p": data.decode("utf-8")},
        )
        current = conn.scalar(
            sa.text("SELECT payload FROM sparkov_models WHERE version=:v"),
            {"v": VERSION},
        )
        if current != payload:
            raise ValueError("An incompatible model already uses this version")
    print("Verified private Sparkov model in Neon")


if __name__ == "__main__":
    try:
        install()
    except Exception:  # noqa: BLE001 - never emit private model or database details
        raise SystemExit(
            "Private Sparkov model install failed; check the bundle and database."
        ) from None
