"""Export a trusted local Sparkov v2 booster as a private Render model bundle."""

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import xgboost as xgb

from fraudshield.sparkov_bundle import float32, score_boosted, validate


def export(run):
    meta = json.loads((run / "frozen.json").read_text())
    metrics = json.loads((run / "evaluation.json").read_text())
    b = xgb.Booster(params={"nthread": 2})
    b.load_model(run / "booster.json")
    categories = meta["categories"]
    raw_base = json.loads(b.save_config())["learner"]["learner_model_param"][
        "base_score"
    ]
    probability = float32(json.loads(raw_base)[0])
    base = float32(-math.log(1 / probability - 1))
    trees = []
    for dumped in b.get_dump(dump_format="json"):
        flat = []

        def visit(node, flat=flat):
            idx = len(flat)
            flat.append(None)
            if "leaf" in node:
                flat[idx] = [-1, float32(node["leaf"]), -1, -1]
            else:
                children = {item["nodeid"]: item for item in node["children"]}
                children_idx = [visit(children[node[name]]) for name in ("yes", "no")]
                flat[idx] = [
                    int(node["split"].removeprefix("f")),
                    float32(node["split_condition"]),
                    *children_idx,
                ]
            return idx

        visit(json.loads(dumped))
        trees.append(flat)
    payload = {
        "base_margin": base,
        "categories": categories,
        "trees": trees,
        "cutoff": meta["cutoff"],
        "calibration": meta["calibration"],
        "calibrator": meta["calibrator"],
        "metrics": {
            **metrics,
            "test_rows": sum(metrics[k] for k in ("tp", "fp", "fn", "tn")),
        },
    }
    validate(payload)
    random = np.random.default_rng(848)
    cases = [
        (
            round(float(random.lognormal(4.5, 1.4)), 2),
            int(random.integers(24)),
            str(random.choice(categories)),
        )
        for _ in range(4000)
    ]
    X = np.asarray(
        [
            [
                amount,
                hour,
                round(amount * 100) % 100,
                *(category == c for c in categories),
            ]
            for amount, hour, category in cases
        ],
        dtype=np.float32,
    )
    expected = b.inplace_predict(X, predict_type="margin")
    cal = meta["calibrator"]
    if meta["calibration"] == "sigmoid":
        expected = 1 / (
            1 + np.exp(-np.clip(expected * cal["coef"] + cal["intercept"], -700, 700))
        )
    else:
        expected = np.interp(expected, cal["x"], cal["y"])
    actual = np.array([score_boosted(payload, *case) for case in cases])
    error = float(np.max(np.abs(expected - actual)))
    if error > 2e-6 or not np.array_equal(
        expected >= payload["cutoff"], actual >= payload["cutoff"]
    ):
        raise ValueError(
            f"Serving model is not numerically identical at cutoff: {error}"
        )
    data = json.dumps(payload, separators=(",", ":"), allow_nan=False).encode()
    (run / "private-bundle.json").write_bytes(data)
    print(f"Parity: {len(cases)} synthetic inputs; max score difference {error:.2g}.")
    print("SHA-256:", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    export(Path(sys.argv[1]))
