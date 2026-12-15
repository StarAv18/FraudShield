"""Dependency-free inference for the exported Sparkov LightGBM ensemble."""

from math import exp


def predict(model, amount, hour, category, history=()):
    values = [
        amount,
        hour,
        hour >= 22 or hour < 4,
        *(category == c for c in model["categories"]),
        *history,
    ]
    margin = 0.0
    for nodes in model["trees"]:
        node = nodes[0]
        while node[0] != -1:
            feature, threshold, left, right = node
            node = nodes[left if values[feature] <= threshold else right]
        margin += node[1]
    return 1 / (1 + exp(-margin))
