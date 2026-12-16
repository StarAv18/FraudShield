"""Chronological experiment runner. Treat local artifacts as trusted files only."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score as ap
from sklearn.metrics import (
    brier_score_loss,
    log_loss,
    precision_recall_curve,
)
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from .features import vector
from .neural import Network


def digest(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, default=str, allow_nan=False))


def ingest():
    if demo:
        rng = np.random.default_rng(19)
        n = 4000
        a = rng.lognormal(3.6, 1, n).round(2)
        y = rng.random(n) < (0.02 + 0.45 * (a > 160))
        df = pd.DataFrame(
            {
                "t": pd.date_range("2024-01-01", periods=n, freq="30min"),
                "card": rng.integers(0, 30, n),
                "merchant": rng.choice(["Shop", "Air"], n),
                "category": rng.choice(["Food", "Tickets"], n),
                "lat": 40,
                "long": -74,
                "merch_lat": 41,
                "merch_long": -73,
                "amt": a,
                "is_fraud": y.astype(int),
            }
        )
        df.to_pickle(root / "train")
        return
    files = []
    info = []
    if not os.getenv("DATA_TERMS") or not os.getenv("DATA_RETRIEVED"):
        raise SystemExit("Document DATA_TERMS and DATA_RETRIEVED before ingest")
    for name in ["fraudTrain", "fraudTest"]:
        p = Path("data/raw/sparkov") / (name + ".csv")
        cols = [
            "trans_date_trans_time",
            "trans_num",
            "cc_num",
            "amt",
            "category",
            "merchant",
            "lat",
            "long",
            "merch_lat",
            "merch_long",
        ]
        if name == "fraudTrain":
            cols += ["is_fraud"]
        df = pd.read_csv(p, usecols=cols, dtype={"cc_num": str, "trans_num": str})
        df["t"] = pd.to_datetime(df.pop("trans_date_trans_time"), errors="coerce")
        df["card"] = df.pop("cc_num").map(
            lambda x: (
                hashlib.sha256((salt + str(x)).encode()).hexdigest()
                if pd.notna(x)
                else None
            )
        )
        bad = df.isna().any(axis=1) | df.trans_num.duplicated(False)
        for k, lim in [
            ("lat", 90),
            ("long", 180),
            ("merch_lat", 90),
            ("merch_long", 180),
            ("amt", 1e6),
        ]:
            df[k] = pd.to_numeric(df[k], errors="coerce")
            bad |= ~df[k].between(-lim, lim)
        bad |= df.amt <= 0
        if "is_fraud" in df:
            bad |= ~df.is_fraud.isin([0, 1])
        df.loc[bad, ["trans_num"]].to_csv(
            root / (name + "-quarantine.csv"), index=False
        )
        info.append(
            {
                "name": name,
                "sha256": digest(p),
                "schema": cols,
                "rows": len(df),
                "missing": df.isna().sum().to_dict(),
                "duplicates": int(df.trans_num.duplicated().sum()),
                "invalid": int(bad.sum()),
                "start": df.t.min(),
                "end": df.t.max(),
            }
        )
        files.append(df[~bad].sort_values("t", kind="stable").reset_index(drop=True))
    train, test = files
    if train.t.max() >= test.t.min() or set(train.trans_num) & set(test.trans_num):
        raise ValueError("Chronology or ID overlap")
    save(
        out / "data_manifest.json",
        {
            "files": info,
            "source": "https://www.kaggle.com/datasets/kartik2112/fraud-detection",
            "terms": os.environ["DATA_TERMS"],
            "retrieved": os.environ["DATA_RETRIEVED"],
            "prevalence": train.is_fraud.mean(),
        },
    )
    train.to_pickle(root / "train")
    test.to_pickle(root / "test")


def build(df, fallback):
    # Drop old purchases from the numeric windows but retain merchant membership and last time.
    hist = defaultdict(list)
    seen = defaultdict(set)
    previous = {}
    for r in df.itertuples():
        h = hist[r.card]
        if previous.get(r.card) != r.t:
            seen[r.card].update(m for _, _, m in h)
            previous[r.card] = r.t
            if h:
                cutoff = r.t - pd.Timedelta(days=30)
                h[:] = [row for row in h if row[0] >= cutoff] or h[-1:]
        f = vector(
            r.t,
            r.amt,
            r.merchant,
            r.category,
            (r.lat, r.long),
            (r.merch_lat, r.merch_long),
            h,
            fallback,
        )
        f["new"] = int(r.merchant not in seen[r.card])
        yield f
        h.append((r.t, r.amt, r.merchant))


def features():
    df = pd.read_pickle(root / "train")
    cuts = df.t.iloc[[int(len(df) * x) for x in [0.6, 0.75, 0.85]]]
    df["window"] = np.searchsorted(cuts, df.t, side="right")
    fallback = float(df[df.window == 0].amt.median())
    df["target"] = df.is_fraud.astype(int)
    stats = []
    for w, g in df.groupby("window"):
        if g.target.nunique() != 2 or g.target.sum() < 5:
            raise ValueError("Insufficient positives")
        stats.append(
            {
                "window": w,
                "rows": len(g),
                "start": g.t.min(),
                "end": g.t.max(),
                "positives": int(g.target.sum()),
                "hash": hashlib.sha256(g.t.to_numpy().tobytes()).hexdigest(),
            }
        )
    if len(stats) != 4:
        raise ValueError("Insufficient distinct times")
    save(out / "windows.json", stats)
    x = pd.DataFrame(build(df, fallback))
    joblib.dump((df[["t", "amt", "target", "window"]], x, fallback), root / "features")


def fit(x, y, name, seed):
    kind, option, mode = name.split("/")

    def subset(xx, yy):
        if yy.nunique() != 2:
            raise ValueError("Fold missing a class")
        weight = np.sqrt((len(yy) - yy.sum()) / yy.sum()) if mode == "weight" else 1
        if mode == "sample":
            idx = np.sort(
                np.r_[
                    np.where(yy == 1)[0],
                    np.random.default_rng(seed).choice(
                        np.where(yy == 0)[0],
                        min(5 * yy.sum(), len(yy) - yy.sum()),
                        replace=False,
                    ),
                ]
            )
            xx, yy = xx.iloc[idx], yy.iloc[idx]
        return xx, yy, np.where(yy, weight, 1)

    prep = ColumnTransformer(
        [
            ("num", StandardScaler(), list(x.columns.drop("category"))),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                ["category"],
            ),
        ]
    )
    if kind == "RF":
        model = RandomForestClassifier(
            n_estimators=20 if demo else 200,
            max_depth=14,
            min_samples_leaf=int(option),
            random_state=seed,
            n_jobs=2,
        )
    if kind == "LR":
        model = LogisticRegression(max_iter=500, random_state=seed)
    if kind in ("MLP", "XGB"):
        split = int(0.85 * len(y))
        inner_x, inner_y, inner_w = subset(x.iloc[:split], y.iloc[:split])
        z = prep.fit_transform(inner_x)
        val = (prep.transform(x.iloc[split:]), y.iloc[split:])
    if kind == "MLP":
        inner = Network(seed, 10 if demo else 60).fit(z, inner_y, inner_w, val)
        model = Network(seed, inner.best_epoch_)
    if kind == "XGB":
        inner = XGBClassifier(
            n_estimators=150,
            max_depth=int(option),
            learning_rate=0.05,
            tree_method="hist",
            n_jobs=2,
            early_stopping_rounds=10,
            random_state=seed,
        )
        inner.fit(
            z,
            inner_y,
            sample_weight=inner_w,
            eval_set=[val],
            verbose=False,
        )
        model = XGBClassifier(
            n_estimators=inner.best_iteration + 1,
            max_depth=int(option),
            learning_rate=0.05,
            tree_method="hist",
            n_jobs=2,
            random_state=seed,
        )
    x, y, weights = subset(x, y)
    z = prep.fit_transform(x)
    model.fit(z, y, sample_weight=weights)
    return make_pipeline(prep, model)


def train():
    df, x, _fallback = joblib.load(root / "features")
    g = df[df.window == 0]
    names = [
        k + "/" + m
        for k in ["LR/0", "RF/5", "RF/20", "XGB/4", "XGB/6", "MLP/0"]
        for m in ["plain", "weight", "sample"]
    ]
    logs = []

    def test(name, seed):
        for a, b in TimeSeriesSplit(3).split(g.t.unique()):
            dates = g.t.unique()
            i = g.index[g.t <= dates[a[-1]]]
            j = g.index[g.t.between(dates[b[0]], dates[b[-1]])]
            start = time.monotonic()
            xx = x.loc[i.union(j)].copy()
            cold = xx.cold == 1
            xx.loc[cold, "mean"] = g.amt.loc[i].median()
            xx.loc[cold, "ratio"] = g.amt.loc[xx.index[cold]] / xx.loc[cold, "mean"]
            if name == "ablation":
                xx = xx[
                    ["category", "log_amount", "hour_sin", "hour_cos", "weekday", "km"]
                ]
            y = g.target.loc[j].to_numpy()
            s = (
                np.zeros(len(j))
                if name == "zero"
                else fit(
                    xx.loc[i],
                    g.target.loc[i],
                    "LR/0/plain" if name == "ablation" else name,
                    seed,
                ).predict_proba(xx.loc[j])[:, 1]
            )
            logs.append(
                {
                    "name": name,
                    "seed": seed,
                    "n": len(i),
                    "start": g.t.loc[j].min(),
                    "end": g.t.loc[j].max(),
                    "ap": ap(y, s),
                    "recall_1pct": float(
                        y[np.argsort(-s)[: max(1, len(j) // 100)]].sum() / y.sum()
                    )
                    if y.sum() and name != "zero"
                    else 0,
                    "seconds": time.monotonic() - start,
                }
            )

    for name in ["zero", "ablation", *names]:
        test(name, 7)
    scores = pd.DataFrame(logs).groupby("name").ap.mean()
    models = []
    for kind in ["LR", "RF", "XGB", "MLP"]:
        winner = max((n for n in names if n.startswith(kind)), key=scores.get)
        for seed in [17, 27]:
            test(winner, seed)
        models.append(fit(x.loc[g.index], g.target, winner, 7))
    pd.DataFrame(logs).to_csv(out / "experiments.csv", index=False)
    joblib.dump(models, root / "models")
    assert np.allclose(
        predict(models, x.head()), predict(joblib.load(root / "models"), x.head())
    )


def predict(models, x):
    return np.column_stack([m.predict_proba(x)[:, 1] for m in models])


def calibrate():
    df, x, fallback = joblib.load(root / "features")
    models = joblib.load(root / "models")
    b = df.window == 1
    c = df.window == 2
    z = predict(models, x[b])
    options = [[1, 0, 0, 0]] + [
        [0, i / 10, j / 10, (10 - i - j) / 10] for i in range(11) for j in range(11 - i)
    ]
    w = max(options, key=lambda v: ap(df.target[b], z @ v))
    cal = LogisticRegression(C=100).fit(
        (predict(models, x[c]) @ w).reshape(-1, 1), df.target[c]
    )
    joblib.dump((models, w, cal, fallback), root / "calibrated")


def simulate(g, s, l, h):
    block = s >= h
    requested = (s >= l) & ~block
    review = requested & (
        pd.Series(requested, index=g.index).groupby(g.t.dt.date).cumsum().to_numpy()
        <= cfg["capacity"]
    )
    y = g.target.to_numpy().astype(bool)
    flagged = block | requested
    tp = int(sum(flagged & y))
    fp = int(sum(flagged & ~y))
    fn = int(sum(~flagged & y))
    tn = len(y) - tp - fp - fn
    loss = g.amt.to_numpy() * y
    return {
        "low": float(l),
        "high": float(h),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "accuracy": (tp + tn) / len(y) if len(y) else None,
        "approve_all_accuracy": (tn + fp) / len(y) if len(y) else None,
        "above_98_percent_accuracy": (tp + tn) > 0.98 * len(y),
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        "false_per_1000": 1000 * fp / (fp + tn) if fp + tn else None,
        "flagged_usd": float(loss[flagged].sum()),
        "reviews": int(review.sum()),
        "blocks": int(block.sum()),
        "overflow": int(requested.sum() - review.sum()),
        "cost": float(
            loss[~flagged].sum()
            + loss[review].sum() * (1 - cfg["catch"])
            + requested.sum() * cfg["review_cost"]
            + (block & ~y).sum() * cfg["false_block"]
        ),
    }


def select():
    df, x, _ = joblib.load(root / "features")
    models, w, cal, fallback = joblib.load(root / "calibrated")
    g = df[df.window == 3]
    raw = predict(models, x.loc[g.index]) @ w
    s = cal.predict_proba(raw.reshape(-1, 1))[:, 1]
    grid = np.linspace(0, 1, 21)
    best = min(
        (simulate(g, s, l, h) for l in grid for h in grid if h >= l),
        key=lambda d: d["cost"],
    )
    joblib.dump((models, w, cal, fallback, best, cfg), root / "bundle")

    def metrics(v):
        return {
            "brier": float(brier_score_loss(g.target, v)),
            "logloss": float(log_loss(g.target, v)),
            "bins": [
                {
                    "n": int(mask.sum()),
                    "observed": float(g.target[mask].mean()),
                    "score": float(v[mask].mean()),
                }
                for i in range(10)
                if (mask := (np.minimum(9, (v * 10).astype(int)) == i)).any()
            ],
        }

    save(
        out / "policy.json",
        {
            "weights": w,
            "policy": best,
            "raw": metrics(raw),
            "calibrated": metrics(s),
            "assumptions": cfg,
            "bundle": digest(root / "bundle"),
            "script": digest(__file__),
        },
    )


def evaluate():
    if demo:
        raise SystemExit("No fixture evaluation or benchmark claims")
    if (out / "evaluation.json").exists():
        raise SystemExit("Holdout already reported")
    frozen = json.loads((out / "policy.json").read_text())
    if (
        digest(root / "bundle") != frozen["bundle"]
        or digest(__file__) != frozen["script"]
        or cfg != frozen["assumptions"]
    ):
        raise ValueError("Frozen run changed")
    models, w, cal, fallback, best, _ = joblib.load(root / "bundle")
    train = pd.read_pickle(root / "train")
    test = pd.read_pickle(root / "test")
    path = Path("data/raw/sparkov/fraudTest.csv")
    if (
        digest(path)
        != json.loads((out / "data_manifest.json").read_text())["files"][1]["sha256"]
    ):
        raise ValueError("Test file changed")
    x = pd.DataFrame(build(pd.concat([train, test]), fallback)).tail(len(test))
    raw = predict(models, x)
    s = cal.predict_proba((raw @ w).reshape(-1, 1))[:, 1]
    labels = (
        pd.read_csv(path, usecols=["trans_num", "is_fraud"])
        .set_index("trans_num")
        .is_fraud
    )
    test["target"] = test.trans_num.map(labels)
    if not test.target.isin([0, 1]).all():
        raise ValueError("Invalid labels")
    result = simulate(test, s, best["low"], best["high"])
    assert sum(result[k] for k in ["tp", "fp", "tn", "fn"]) == len(test)
    precision, recall, _ = precision_recall_curve(test.target, s)
    pd.DataFrame({"precision": precision, "recall": recall}).to_csv(
        out / "pr.csv", index=False
    )

    # Paired days versus approving every purchase, preserving each day's review cap.
    def subset_stats(keys):
        return {
            str(k): dict(
                n=len(group),
                **simulate(group, s[group.index], best["low"], best["high"]),
            )
            for k, group in test.groupby(keys, observed=True)
        }

    daily = []
    for day, g in test.groupby(test.t.dt.date):
        m = simulate(g, s[g.index], best["low"], best["high"])
        daily.append(
            {
                "day": str(day),
                "reviews": m["reviews"],
                "delta": m["cost"] - float((g.amt * g.target).sum()),
            }
        )
    d = np.array([r["delta"] for r in daily])
    draws = np.random.default_rng(7).choice(d, (1000, len(d))).mean(axis=1)
    save(
        out / "evaluation.json",
        {
            "result": result,
            "daily": daily,
            "mean_daily_cost_minus_approve_all_ci95": np.quantile(
                draws, [0.025, 0.975]
            ).tolist(),
            "month": subset_stats(test.t.dt.strftime("%Y-%m")),
            "amount": subset_stats(pd.cut(test.amt, [0, 25, 100, 500, np.inf])),
            "seen_in_training": subset_stats(test.card.isin(train.card)),
            "category": subset_stats(test.category),
            "ap": ap(test.target, s),
            "logistic_ap": ap(test.target, raw[:, 0]),
            "frozen": frozen,
            "commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
        },
    )


def replay():
    _df, x, _ = joblib.load(root / "features")
    _models, _w, _cal, fallback, _best, _ = joblib.load(root / "bundle")
    batch = x.head(100)
    hist = defaultdict(list)
    rows = []
    for r in pd.read_pickle(root / "train").iloc[:100].itertuples():
        h = hist[r.card]
        rows.append(
            vector(
                r.t,
                r.amt,
                r.merchant,
                r.category,
                (r.lat, r.long),
                (r.merch_lat, r.merch_long),
                h,
                fallback,
            )
        )
        h.append((r.t, r.amt, r.merchant))
    online = pd.DataFrame(rows)
    pd.testing.assert_frame_equal(batch, online, atol=1e-6)
    print("First 100 feature rows match. Bundle", digest(root / "bundle"))


def doctor():
    print(sys.version, cfg["mode"], root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "step",
        choices=[
            "doctor",
            "ingest",
            "features",
            "train",
            "calibrate",
            "select",
            "evaluate",
            "replay",
        ],
    )
    parser.add_argument("--config", choices=["fixture", "full"], default="fixture")
    args = parser.parse_args()
    demo = args.config == "fixture"
    cfg = json.loads(Path("configs/" + args.config + ".json").read_text())
    root = Path("artifacts") / args.config
    out = root if demo else Path("reports")
    root.mkdir(parents=True, exist_ok=True)
    salt = os.urandom(32).hex()
    globals()[args.step]()
