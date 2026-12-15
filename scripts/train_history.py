"""Train a compact Sparkov boosted ensemble and export private JSON for Neon."""

import json
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.metrics import (
    average_precision_score,
    precision_recall_curve,
    roc_auc_score,
)

from fraudshield.hosted import predict


def read(archive, split, expected):
    with archive.open(f"fraud{split}.csv") as stream:
        frame = pd.read_csv(
            stream,
            usecols=["cc_num", "amt", "category", "trans_date_trans_time", "is_fraud"],
        )
    if len(frame) != expected or frame.isna().any().any():
        raise ValueError("Unexpected Sparkov split")
    frame["time"] = pd.to_datetime(frame.pop("trans_date_trans_time"))
    frame["hour"] = frame.time.dt.hour
    frame = frame.sort_values("time", kind="stable").reset_index(drop=True)
    return frame, frame.pop("is_fraud")


def history(frame):
    if not frame.time.is_monotonic_increasing:
        raise ValueError("Expected chronological transactions")
    t = frame.time.to_numpy(dtype="datetime64[s]").astype("int64")
    a = frame.amt.to_numpy()
    features = np.zeros((len(frame), 8))
    for ids in frame.groupby("cc_num", sort=False).indices.values():
        times = t[ids]
        amounts = a[ids]
        # All simultaneous payments share the same strictly earlier history.
        end = times.searchsorted(times)
        start = times.searchsorted(times - 7 * 86400)
        recent = times.searchsorted(times - 6 * 3600)
        total = np.r_[0, np.cumsum(amounts)]
        day = times.searchsorted(times - 86400)
        stream = pd.Series(amounts, index=pd.to_datetime(times, unit="s"))

        def peak(window, stream=stream, end=end):
            return stream.rolling(window, closed="left").max().fillna(0).to_numpy()[end]

        features[ids] = np.column_stack(
            [
                np.where(end, (times - times[end - 1]) // 60, -1),
                np.where(end, amounts[end - 1], 0),
                end - recent,
                end - start,
                np.round((total[end] - total[start]) / np.maximum(1, end - start), 2),
                end - day,
                peak("24h"),
                peak("7D"),
            ]
        )
    frame[
        [
            "minutes",
            "previous",
            "recent",
            "week",
            "average",
            "day",
            "peak_day",
            "peak_week",
        ]
    ] = features
    return frame


def matrix(frame, categories):
    return np.column_stack(
        [
            frame.amt,
            frame.hour,
            ((frame.hour >= 22) | (frame.hour < 4)),
            *(frame.category == c for c in categories),
            frame.minutes,
            frame.previous,
            frame.recent,
            frame.week,
            frame.average,
            frame.day,
            frame.peak_day,
            frame.peak_week,
        ]
    )


def check_history():
    # Another card, a tie and a future purchase cannot affect the third row.
    sample = pd.DataFrame(
        {
            "cc_num": [1, 2, 1, 1, 1],
            "amt": [20, 700, 50, 90, 800],
            "time": pd.to_datetime([0, 60, 3600, 3600, 7200], unit="s"),
        }
    )
    values = history(sample).iloc[2:4, -8:].to_numpy()
    np.testing.assert_equal(values, [[60, 20, 1, 1, 20, 1, 20, 20]] * 2)


check_history()
with ZipFile(sys.argv[1]) as archive:
    train, labels = read(archive, "Train", 1296675)
    categories = sorted(train.category.unique().tolist())
    clf = LGBMClassifier(
        n_estimators=110,
        num_leaves=24,
        min_child_samples=80,
        max_bin=2047,
        learning_rate=0.1,
        max_delta_step=2,
        reg_lambda=1,
        random_state=42,
        n_jobs=5,
        verbosity=-1,
    )
    train = history(train)
    x = matrix(train, categories)
    split = int(len(train) * 0.85)
    clf.fit(x[:split], labels.iloc[:split])
    validation = clf.booster_.predict(x[split:])
    p, r, t = precision_recall_curve(labels.iloc[split:], validation)
    f = 2 * p * r / np.maximum(p + r, 1e-12)
    cutoff = float(t[np.argmax(f[:-1])])
    print("validation", cutoff, float(f.max()), file=sys.stderr)
    clf.fit(x, labels)
    test, truth = read(archive, "Test", 555719)
    test = (
        history(pd.concat([train, test], ignore_index=True))
        .iloc[len(train) :]
        .reset_index(drop=True)
    )


def flatten(node, nodes):
    index = len(nodes)
    nodes.append(None)
    if "leaf_value" in node:
        nodes[index] = [-1, node["leaf_value"]]
    else:
        assert node["decision_type"] == "<="
        nodes[index] = [
            node["split_feature"],
            node["threshold"],
            flatten(node["left_child"], nodes),
            flatten(node["right_child"], nodes),
        ]
    return index


trees = []
for tree in clf.booster_.dump_model()["tree_info"]:
    nodes = []
    flatten(tree["tree_structure"], nodes)
    trees.append(nodes)

scores = clf.booster_.predict(matrix(test, categories))
model = {"trees": trees, "categories": categories}
sample = test.iloc[::101]
np.testing.assert_allclose(
    [
        predict(
            model,
            r.amt,
            r.hour,
            r.category,
            (
                r.minutes,
                r.previous,
                r.recent,
                r.week,
                r.average,
                r.day,
                r.peak_day,
                r.peak_week,
            ),
        )
        for r in sample.itertuples()
    ],
    scores[::101],
    atol=1e-12,
    rtol=0,
)
metrics = {
    "low_total": int(((truth == 1) & (test.amt < 50)).sum()),
    "low_tp": int(((truth == 1) & (test.amt < 50) & (scores >= cutoff)).sum()),
    "low_fp": int(((truth == 0) & (test.amt < 50) & (scores >= cutoff)).sum()),
    "training_rows": len(train),
    "test_rows": len(test),
    "roc_auc": roc_auc_score(truth, scores),
    "average_precision": average_precision_score(truth, scores),
    "prevalence": float(truth.mean()),
    "tp": int(((scores >= cutoff) & (truth == 1)).sum()),
    "fp": int(((scores >= cutoff) & (truth == 0)).sum()),
    "fn": int(((scores < cutoff) & (truth == 1)).sum()),
}
print(json.dumps(metrics), file=sys.stderr)
print(
    json.dumps(
        {"categories": categories, "trees": trees, "metrics": metrics, "cutoff": cutoff}
    )
)
