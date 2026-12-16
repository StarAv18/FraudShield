"""Run after prepare.py and candidates.py. Keep reference metadata private."""

import json
import sys
import zipfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.metrics import average_precision_score

from fraudshield.context import EDGES, EXTRA, bucket, contexts
from fraudshield.stream import CATEGORIES

root = Path("artifacts")
d = np.load(root / "matrix.npz")
X, y, t = d["X"], d["y"], d["t"]
parts = []
with zipfile.ZipFile(sys.argv[1]) as z:
    for name in ["fraudTrain.csv", "fraudTest.csv"]:
        with z.open(name) as f:
            parts.append(
                pd.read_csv(f, usecols=["cc_num", "trans_date_trans_time", "amt"])
            )
frame = (
    pd.concat(parts, ignore_index=True)
    .sort_values("trans_date_trans_time", kind="stable")
    .reset_index(drop=True)
)
assert np.array_equal(frame.amt.to_numpy(dtype="f"), X[:, 0])
assert np.array_equal(
    pd.to_datetime(frame.trans_date_trans_time)
    .to_numpy(dtype="datetime64[s]")
    .astype("int64"),
    t,
)
prefix = t.searchsorted(t[280000])
ids = np.array([bucket(x) for x in X[:prefix]])
n = np.bincount(ids, minlength=2 * len(CATEGORIES) * (len(EDGES) + 1))
table = (
    (np.bincount(ids, weights=y[:prefix], minlength=len(n)) + 10 * y[:prefix].mean())
    / (n + 10)
).tolist()
(root / "context.json").write_text(json.dumps(table))
extra = np.empty((len(X), len(EXTRA)), np.float32)
for idx in frame.groupby("cc_num", sort=False).indices.values():
    extra[idx] = list(contexts(zip(t[idx].tolist(), X[idx], strict=True), table))
X = np.column_stack((X, extra))
np.save(root / "extended.npy", X)
cuts = json.loads(Path("reports/trials.json").read_text())["cuts"]
a, b, end = cuts[:3]
trials = []
for depth, leaves, rounds in [(5, 24, 110), (7, 44, 150)]:
    params = {
        "max_depth": depth,
        "num_leaves": leaves,
        "n_estimators": rounds,
        "max_bin": 2047,
        "min_child_samples": 60,
        "learning_rate": 0.085,
        "reg_lambda": 1,
        "max_delta_step": 2,
        "random_state": 42,
        "n_jobs": 4,
        "verbosity": -1,
    }
    aps = []
    for l, r in [(a, b), (b, end)]:
        m = LGBMClassifier(**params).fit(X[prefix:l], y[prefix:l])
        aps.append(average_precision_score(y[l:r], m.booster_.predict(X[l:r])))
    trials.append({"params": params, "ap": aps})
    print(aps, flush=True)
params = max(trials, key=lambda u: np.mean(u["ap"]))["params"]
Path("reports/context_trials.json").write_text(
    json.dumps(
        {"prefix": int(prefix), "candidates": trials, "selected": params}, indent=2
    )
)
m = LGBMClassifier(**params).fit(X[prefix:end], y[prefix:end])
joblib.dump(m, root / "LightGBM")
np.save(root / "LightGBM.npy", m.booster_.predict(X[end:]))
