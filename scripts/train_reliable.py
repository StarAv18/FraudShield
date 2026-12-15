"""Train Sparkov v2; keep its input ZIP and model outputs private."""

import json
import sys
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_recall_curve,
    r2_score,
    roc_auc_score,
)

folder = Path(sys.argv[2])
folder.mkdir(mode=0o700)


def read(z, which):
    with z.open(f"fraud{which}.csv") as s:
        f = pd.read_csv(
            s,
            usecols=[
                "amt",
                "category",
                "trans_date_trans_time",
                "trans_num",
                "is_fraud",
            ],
            dtype={"trans_num": str},
        )
    assert not f.isna().any().any() and not f.trans_num.duplicated().any()
    f["hour"] = f.trans_date_trans_time.str[11:13].astype(np.int32)
    return f.sort_values("trans_date_trans_time", kind="stable").reset_index(drop=True)


def inputs(f, categories):
    # Exactly the fields accepted by the deployed synthetic Model Lab.
    return np.column_stack(
        [
            f.amt,
            f.hour,
            ((f.amt * 100).round().astype(np.int64) % 100),
            *(f.category == c for c in categories),
        ]
    ).astype(np.float32)


def metrics(y, p, cutoff):
    hit = p >= cutoff
    y = np.asarray(y, bool)
    tp = int(np.sum(hit & y))
    fp = int(np.sum(hit & ~y))
    fn = int(np.sum(~hit & y))
    tn = int(np.sum(~hit & ~y))
    return {
        "accuracy": (tp + tn) / len(y),
        "precision": tp / max(1, tp + fp),
        "recall": tp / max(1, tp + fn),
        "average_precision": average_precision_score(y, p),
        "roc_auc": roc_auc_score(y, p),
        "r2_probability": r2_score(y, p),
        "brier": brier_score_loss(y, p),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
    }


with ZipFile(sys.argv[1]) as z:
    train = read(z, "Train")
    bound = train.trans_date_trans_time.iloc[
        (np.array([0.66, 0.78, 0.89]) * len(train)).astype(int)
    ].tolist()
    time = train.trans_date_trans_time
    fit = train[time < bound[0]]
    val = train[(time >= bound[0]) & (time < bound[1])]
    cal = train[(time >= bound[1]) & (time < bound[2])]
    select = train[time >= bound[2]]
    categories = sorted(fit.category.unique())
    xfit = xgb.DMatrix(inputs(fit, categories), label=fit.is_fraud, nthread=6)
    xval = xgb.DMatrix(inputs(val, categories), label=val.is_fraud, nthread=6)
    runs = []
    for d, w in [(4, 1), (6, 1), (8, 1)]:
        params = {
            "objective": "binary:logistic",
            "eval_metric": "aucpr",
            "tree_method": "hist",
            "max_depth": d,
            "max_bin": 2048,
            "learning_rate": 0.1,
            "min_child_weight": 12,
            "nthread": 6,
            "seed": 27,
            "scale_pos_weight": w,
        }
        b = xgb.train(
            params,
            xfit,
            240,
            evals=[(xval, "val")],
            early_stopping_rounds=22,
            verbose_eval=False,
        )
        b = b[: b.best_iteration + 1]
        ap = average_precision_score(val.is_fraud, b.predict(xval))
        runs.append((ap, b, params))
        print("validate", d, w, b.num_boosted_rounds(), ap, flush=True)
    ap, b, params = max(runs, key=lambda r: r[0])

    def raw(f):
        return b.inplace_predict(inputs(f, categories), predict_type="margin")

    c = raw(cal)
    v = raw(select)
    iso = IsotonicRegression(out_of_bounds="clip").fit(c, cal.is_fraud)
    lr = LogisticRegression(C=100).fit(c[:, None], cal.is_fraud)
    transforms = {
        "isotonic": iso.predict,
        "sigmoid": lambda x: lr.predict_proba(x[:, None])[:, 1],
    }
    name = min(
        transforms, key=lambda n: brier_score_loss(select.is_fraud, transforms[n](v))
    )
    transform = transforms[name]
    decision = transform(v)
    pr, rc, thr = precision_recall_curve(select.is_fraud, decision)
    valid = np.flatnonzero(rc[:-1] >= 0.73)
    cutoff = float(thr[max(valid, key=lambda i: (pr[i], rc[i]))])
    b.save_model(folder / "booster.json")
    meta = {
        "categories": categories,
        "cutoff": cutoff,
        "calibration": name,
        "model_parameters": params,
        "validation_ap": ap,
        "candidate_runs": [
            {
                "validation_ap": a,
                "rounds": m.num_boosted_rounds(),
                "depth": p["max_depth"],
                "weight": p["scale_pos_weight"],
            }
            for a, m, p in runs
        ],
        "partitions": {
            k: len(f)
            for k, f in [
                ("fit", fit),
                ("selection", val),
                ("calibration", cal),
                ("threshold", select),
            ]
        },
        "cut_dates": bound,
        "threshold_metrics": metrics(select.is_fraud, decision, cutoff),
    }
    if name == "isotonic":
        meta["calibrator"] = {
            "x": iso.X_thresholds_.tolist(),
            "y": iso.y_thresholds_.tolist(),
        }
    else:
        meta["calibrator"] = {
            "coef": float(lr.coef_[0, 0]),
            "intercept": float(lr.intercept_[0]),
        }
    (folder / "frozen.json").write_text(json.dumps(meta, indent=2))
    print("Frozen cutoff:", cutoff, "calibrator:", name, flush=True)
    test = read(z, "Test")
    assert train.trans_date_trans_time.max() < test.trans_date_trans_time.min()
    assert pd.Index(train.trans_num).intersection(test.trans_num).empty
    out = metrics(test.is_fraud, transform(raw(test)), cutoff)
    print("test", json.dumps(out), flush=True)
    (folder / "evaluation.json").write_text(json.dumps(out, indent=2))
