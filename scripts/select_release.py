import datetime
import itertools
import json
import subprocess
import time
from pathlib import Path

import joblib
import numpy as np
from scipy.special import expit, logit
from sklearn import metrics as sk
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from fraudshield.context import EXTRA
from fraudshield.release import raw
from fraudshield.stream import NAMES

root = Path("artifacts")
d = np.load(root / "matrix.npz")
trials = json.loads(Path("reports/trials.json").read_text())
_, _, start, b, c, p, v, test = trials["cuts"]
X, y, t = [d[k][start:] for k in ("X", "y", "t")]
X = np.load(root / "extended.npy", mmap_mode="r")[start:]
b, c, p, v, test = [j - start for j in (b, c, p, v, test)]
names = ["XGBoost", "Forest", "MLP", "LightGBM"]
scores = {
    k: np.load(root / (k + ".npy")).astype(float)
    for k in [*names, "Logistic", "NoHistory"]
}
A = np.column_stack([scores[k] for k in names])
weights = max(
    (np.array(q) / 8 for q in itertools.product(range(9), repeat=4) if sum(q) == 8),
    key=lambda w: sk.average_precision_score(y[:b], A[:b] @ w),
)
scores["Ensemble"] = A @ weights
scores["Equal"] = A.mean(1)
for j, k in enumerate(names):
    scores["Without" + k] = (A.sum(1) - A[:, j]) / 3
print("weights", weights, flush=True)


def export(name):
    model = joblib.load(root / name)
    if name in ["Logistic", "MLP"]:
        mu, sd, m = model
        layers = (
            [[m.coef_.tolist(), m.intercept_.tolist()]]
            if name == "Logistic"
            else [
                [l.weight.tolist(), l.bias.tolist()] for l in m if hasattr(l, "weight")
            ]
        )
        return {"kind": name, "layers": layers, "mu": mu.tolist(), "sd": sd.tolist()}
    trees = []
    if name == "Forest":
        for e in model.estimators_:
            tr = e.tree_
            trees.append(
                [
                    [
                        -1,
                        float(
                            tr.value[i, 0, 1]
                            / tr.value[i, 0].sum()
                            / len(model.estimators_)
                        ),
                    ]
                    if l == -1
                    else [
                        int(tr.feature[i]),
                        float(tr.threshold[i]),
                        int(l),
                        int(tr.children_right[i]),
                    ]
                    for i, l in enumerate(tr.children_left)
                ]
            )
    else:

        def flatten(node, tree):
            i = len(tree)
            tree.append(None)
            if "leaf" in node or "leaf_value" in node:
                tree[i] = [-1, node.get("leaf", node.get("leaf_value"))]
            elif name == "XGBoost":
                left, right = node["children"]
                assert node["yes"] == left["nodeid"]
                tree[i] = [
                    int(node["split"][1:]),
                    float(np.float32(node["split_condition"])),
                    flatten(left, tree),
                    flatten(right, tree),
                ]
            else:
                tree[i] = [
                    node["split_feature"],
                    node["threshold"],
                    flatten(node["left_child"], tree),
                    flatten(node["right_child"], tree),
                ]
            return i

        items = (
            [json.loads(j) for j in model.get_booster().get_dump(dump_format="json")]
            if name == "XGBoost"
            else [j["tree_structure"] for j in model.booster_.dump_model()["tree_info"]]
        )
        for item in items:
            tree = []
            flatten(item, tree)
            trees.append(tree)
    return {
        "kind": name,
        "trees": trees,
        "bias": float(logit(0.02)) if name == "XGBoost" else 0.0,
    }


models = {k: export(k) for k in [*names, "Logistic"]}
perf = {}
for k, m in models.items():
    st = time.perf_counter()
    z = [raw(m, row.tolist()) for row in X[::5000]]
    err = max(abs(scores[k][::5000] - z))
    perf[k] = {
        "ms": (time.perf_counter() - st) * 1000 / len(z),
        "bytes": len(json.dumps(m)),
        "max_error": err,
    }
    print(k, perf[k], flush=True)
    assert err < 0.00005


def cost(y, s, amt, t, l, h):
    verify = (s >= l) & (s < h)
    counts = np.bincount(t[verify] // 86400)
    overflow = np.maximum(counts - 20, 0).sum()
    return float(
        (amt * y * (s < l)).sum()
        + 150 * ((s >= h) & (y == 0)).sum()
        + verify.sum() * 12
        + 0.1 * (amt * y * verify).sum()
        + 30 * overflow
    )


def reliability(y, s):
    bins = np.minimum((s * 10).astype(int), 9)
    points = [
        [float(s[bins == j].mean()), float(y[bins == j].mean()), int((bins == j).sum())]
        for j in np.unique(bins)
    ]
    return {
        "brier": float(np.mean((s - y) ** 2)),
        "logloss": float(sk.log_loss(y, s)),
        "ece": sum(abs(a - bb) * n for a, bb, n in points) / len(y),
        "bins": points,
    }


cal, policy, validation, results = {}, {}, {}, {}
pred = {}
for k, s in scores.items():
    logits = logit(s.clip(1e-7, 1 - 1e-7))
    pl = LogisticRegression(C=100).fit(logits[b:c, None], y[b:c])
    iso = IsotonicRegression(out_of_bounds="clip").fit(s[b:c], y[b:c])
    options = {
        "platt": expit(pl.coef_[0, 0] * logits + pl.intercept_[0]),
        "isotonic": iso.predict(s),
    }
    r = {kind: reliability(y[c:p], z[c:p]) for kind, z in {"raw": s, **options}.items()}
    kind = min(options, key=lambda j: r[j]["brier"])
    cal[k] = (
        {"kind": kind, "a": pl.coef_[0, 0], "b": pl.intercept_[0]}
        if kind == "platt"
        else {
            "kind": kind,
            "x": iso.X_thresholds_.tolist(),
            "y": iso.y_thresholds_.tolist(),
        }
    )
    z = pred[k] = options[kind]
    _, l, h = min(
        (cost(y[c:p], z[c:p], X[c:p, 0], t[c:p], l, h), l, h)
        for l in [0.03, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5]
        for h in [0.55, 0.65, 0.75, 0.85, 0.9, 0.95, 0.99]
    )
    policy[k] = {"low": l, "high": h, "capacity": 20}
    val = slice(p, v)
    validation[k] = dict(
        calibration=r,
        method=kind,
        policy=policy[k],
        cost=cost(y[val], z[val], X[val, 0], t[val], l, h),
        ap=sk.average_precision_score(y[val], z[val]),
        **reliability(y[val], z[val]),
    )
# Rank using only the selection period. Penalize large, slow or poorly calibrated releases.
perf["Ensemble"] = {
    "ms": sum(perf[k]["ms"] for k in names),
    "bytes": sum(perf[k]["bytes"] for k in names),
}
for k in [*names, "Ensemble", "Logistic"]:
    row = validation[k]
    row["objective"] = (
        row["cost"]
        + 1e6 * row["brier"]
        + 100 * perf[k]["ms"]
        + perf[k]["bytes"] / 10000
    )
champ = min([*names, "Ensemble", "Logistic"], key=lambda k: validation[k]["objective"])
print("champion", champ, policy[champ], flush=True)
Path("reports/validation.json").write_text(json.dumps(validation, indent=2))


def stats(y, z, a, l):
    mask = z >= l
    tp = int((mask & (y == 1)).sum())
    fp = int(mask.sum() - tp)
    fn = int(y.sum() - tp)
    tn = len(y) - tp - fp - fn
    return {
        "n": len(y),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": tp / max(tp + fp, 1),
        "recall": tp / max(tp + fn, 1),
        "f1": 2 * tp / max(1, 2 * tp + fp + fn),
        "f2": 5 * tp / max(1, 5 * tp + 4 * fn + fp),
        "accuracy": (tp + tn) / len(y),
        "specificity": tn / max(tn + fp, 1),
        "false_per_1000": 1000 * fp / max(tn + fp, 1),
        "captured": float(a[mask & (y == 1)].sum()),
        "missed": float(a[~mask & (y == 1)].sum()),
    }


def thin(a, b):
    return [
        [float(a[i]), float(b[i])]
        for i in np.linspace(0, len(a) - 1, min(120, len(a)), dtype=int)
    ]


Y = y[test:]
amt = X[test:, 0]
pred["ApproveAll"] = np.zeros(len(X))
for k, z in pred.items():
    s = z[test:]
    l = policy.get(k, {"low": 0.3})["low"]
    pr, rc, _ = sk.precision_recall_curve(Y, s)
    fpr, tpr, _ = sk.roc_curve(Y, s)
    results[k] = {
        **stats(Y, s, amt, l),
        **reliability(Y, s),
        "mcc": sk.matthews_corrcoef(Y, s >= l),
        "balanced": sk.balanced_accuracy_score(Y, s >= l),
        "roc_auc": sk.roc_auc_score(Y, s),
        "ap": sk.average_precision_score(Y, s),
        "roc": thin(fpr, tpr),
        "pr": thin(rc, pr),
        "policy": policy.get(k),
        "perf": perf.get(k),
    }
    print(
        k, results[k]["precision"], results[k]["recall"], results[k]["ap"], flush=True
    )
Path("reports/comparison.json").write_text(json.dumps(results, indent=2))
S = pred[champ][test:]
l = policy[champ]["low"]
groups = {}
for title, keys in [
    ("month", t[test:].astype("datetime64[s]").astype("datetime64[M]").astype(str)),
    ("category", np.array(NAMES[33:])[X[test:, 33 : len(NAMES)].argmax(1)]),
    ("cold", X[test:, 31]),
    ("high", amt >= 500),
    ("low", amt < 50),
]:
    for key in np.unique(keys):
        m = keys == key
        groups[title + str(key)] = stats(Y[m], S[m], amt[m], l)
days = t[test:] // 86400
blocks = np.array(
    [
        [stats(Y[g], S[g], amt[g], l)[key] for key in ("tp", "fp", "fn")]
        for g in [days == day for day in np.unique(days)]
    ]
)
rng = np.random.default_rng(42)
idx = (
    rng.integers(len(blocks), size=(1000, (len(blocks) + 6) // 7, 1)) + np.arange(7)
) % len(blocks)
tp, fp, fn = blocks[idx.reshape(1000, -1)[:, : len(blocks)]].sum(1).T
groups["95pct"] = {
    k: np.quantile(v, [0.025, 0.975]).tolist()
    for k, v in {
        "precision": tp / (tp + fp),
        "recall": tp / (tp + fn),
        "f1": 2 * tp / (2 * tp + fp + fn),
    }.items()
}
Path("reports/slices.json").write_text(json.dumps(groups, indent=2))
bundle = {
    "version": "sparkov-5",
    "schema": NAMES + EXTRA,
    "context": json.loads((root / "context.json").read_text()),
    "context_trials": json.loads(Path("reports/context_trials.json").read_text()),
    "models": models,
    "champion": champ,
    "weights": dict(zip(names, weights.tolist(), strict=True)),
    "calibration": cal,
    "policy": policy[champ],
    "reference": X[0].tolist(),
    "baseline": np.histogram(X[:b, 0], bins=[0, 10, 50, 100, 250, 500, np.inf])[
        0
    ].tolist(),
    "trained": datetime.datetime.now(datetime.UTC).isoformat(),
    "source": subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip(),
    "dataset": json.loads(Path("reports/eda/integrity.json").read_text()),
    "trials": trials,
}
Path(root / "release.json").write_text(json.dumps(bundle, allow_nan=False))
