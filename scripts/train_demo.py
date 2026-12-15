"""Train a compact Sparkov decision tree and export private JSON for Neon."""

import json
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.tree import DecisionTreeClassifier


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
        [frame.amt, frame.hour, *(frame.category == c for c in categories)]
    )


with ZipFile(sys.argv[1]) as archive:
    train, labels = read(archive, "Train", 1296675)
    categories = sorted(train.category.unique().tolist())
    clf = DecisionTreeClassifier(max_depth=12, min_samples_leaf=100, random_state=42)
    clf.fit(matrix(train, categories), labels)
    test, truth = read(archive, "Test", 555719)

tree = clf.tree_
nodes = []
for i in range(tree.node_count):
    counts = tree.value[i, 0]
    nodes.append(
        [
            int(tree.feature[i]),
            float(tree.threshold[i]),
            int(tree.children_left[i]),
            int(tree.children_right[i]),
            float(counts[1] / counts.sum()),
        ]
    )
scores = clf.predict_proba(matrix(test, categories))[:, 1]
metrics = {
    "training_rows": len(train),
    "test_rows": len(test),
    "roc_auc": roc_auc_score(truth, scores),
    "average_precision": average_precision_score(truth, scores),
    "prevalence": float(truth.mean()),
}
print(json.dumps(metrics), file=sys.stderr)
print(json.dumps({"categories": categories, "nodes": nodes, "metrics": metrics}))
