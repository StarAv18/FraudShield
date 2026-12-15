"""Train a compact Sparkov boosted ensemble and export private JSON for Neon."""

import json
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

from fraudshield.hosted import predict


def read(archive, split, expected):
    with archive.open(f"fraud{split}.csv") as stream:
        frame = pd.read_csv(
            stream, usecols=["amt", "category", "trans_date_trans_time", "is_fraud"]
        )
    if len(frame) != expected or frame.isna().any().any():
        raise ValueError("Unexpected Sparkov split")
    frame["hour"] = frame.pop("trans_date_trans_time").str[11:13].astype(int)
    return frame, frame.pop("is_fraud")


def matrix(frame, categories):
    return np.column_stack(
        [
            frame.amt,
            frame.hour,
            ((frame.hour >= 22) | (frame.hour < 4)),
            *(frame.category == c for c in categories),
        ]
    )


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
    clf.fit(matrix(train, categories), labels)
    test, truth = read(archive, "Test", 555719)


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
    [predict(model, r.amt, r.hour, r.category) for r in sample.itertuples()],
    scores[::101],
    atol=1e-12,
    rtol=0,
)
metrics = {
    "training_rows": len(train),
    "test_rows": len(test),
    "roc_auc": roc_auc_score(truth, scores),
    "average_precision": average_precision_score(truth, scores),
    "prevalence": float(truth.mean()),
    "tp": int(((scores >= 0.5) & (truth == 1)).sum()),
    "fp": int(((scores >= 0.5) & (truth == 0)).sum()),
    "fn": int(((scores < 0.5) & (truth == 1)).sum()),
}
print(json.dumps(metrics), file=sys.stderr)
print(json.dumps({"categories": categories, "trees": trees, "metrics": metrics}))
