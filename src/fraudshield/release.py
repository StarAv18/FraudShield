"""Portable typed inference. Data-only JSON, no executable deserialization."""

from bisect import bisect_right
from math import comb, copysign, exp, isfinite, log, log1p
from random import Random
from struct import pack, unpack

from .stream import NAMES


def f32(x):
    return unpack("f", pack("f", x))[0]


def sigmoid(x):
    return 1 / (1 + exp(-max(-80, min(80, x))))


def dot(a, b):
    return sum(i * j for i, j in zip(a, b, strict=True))


def branch(node, x, strict):
    i, s, l, r = node
    return l if (x[i] < s if strict else x[i] <= s) else r


def raw(model, x):
    typ = model["kind"]
    if typ in ("MLP", "Logistic"):
        z = [
            (copysign(log1p(abs(v)), v) - m) / s
            for v, m, s in zip(
                x[: len(model["mu"])], model["mu"], model["sd"], strict=True
            )
        ]
        for w, b in model["layers"]:
            z = [dot(row, z) + bias for row, bias in zip(w, b, strict=True)]
            if len(z) > 1:
                z = [max(0, j) for j in z]
        return sigmoid(z[0])
    value = model["bias"]
    for tree in model["trees"]:
        node = tree[0]
        while node[0] != -1:
            node = tree[branch(node, x, typ == "XGBoost")]
        value += node[1]
    return value if typ == "Forest" else sigmoid(value)


def calibrate(c, p):
    if c["kind"] == "platt":
        p = max(1e-7, min(1 - 1e-7, p))
        return sigmoid(c["a"] * log(p / (1 - p)) + c["b"])
    x, y = c["x"], c["y"]
    j = bisect_right(x, p)
    if j == 0:
        return y[0]
    if j == len(x):
        return y[-1]
    return y[j - 1] + (p - x[j - 1]) * (y[j] - y[j - 1]) / (x[j] - x[j - 1])


def explain_tree(model, x, reference):
    # Exact Shapley values relative to one background row. Each leaf requires
    # some features to come from x and others from reference.
    values = [0.0] * len(x)
    strict = model["kind"] == "XGBoost"

    def visit(tree, k, pos, neg):
        node = tree[k]
        if node[0] == -1:
            n = len(pos) + len(neg)
            if not n:
                return
            share = node[1] / comb(n, len(pos))
            for i in pos:
                values[i] += share / len(pos)
            for i in neg:
                values[i] -= share / len(neg)
            return
        i = node[0]
        a, b = branch(node, x, strict), branch(node, reference, strict)
        if a == b or i in pos:
            visit(tree, a, pos, neg)
        elif i in neg:
            visit(tree, b, pos, neg)
        else:
            visit(tree, a, pos | {i}, neg)
            visit(tree, b, pos, neg | {i})

    for tree in model["trees"]:
        visit(tree, 0, set(), set())
    return values


def probability(bundle, x):
    total = sum(
        w * raw(bundle["models"][name], x) for name, w in bundle["weights"].items() if w
    )
    return calibrate(bundle["calibration"]["Ensemble"], total)


def path_scores(bundle, x, path):
    """Evaluate all prefixes of a feature permutation in one traversal per tree."""
    ref = bundle["reference"]
    end = len(path) + 1
    switch = [end] * len(x)
    for step, i in enumerate(path, 1):
        switch[i] = step
    blend = [0.0] * end
    for name, weight in bundle["weights"].items():
        if not weight:
            continue
        model = bundle["models"][name]
        strict = name == "XGBoost"
        if name not in ("XGBoost", "LightGBM"):
            raise ValueError("Unsupported explanation model")
        margins = [model["bias"]] * end

        def visit(tree, k, lo, hi, margins=margins, strict=strict):
            # A split can change direction only when its feature is added.
            # Each leaf thus covers a contiguous interval of prefix lengths.
            node = tree[k]
            if node[0] == -1:
                for step in range(lo, hi):
                    margins[step] += node[1]
                return
            mid = switch[node[0]]
            before = branch(node, ref, strict)
            after = branch(node, x, strict)
            if mid >= hi or before == after:
                visit(tree, before, lo, hi)
            elif mid <= lo:
                visit(tree, after, lo, hi)
            else:
                visit(tree, before, lo, mid)
                visit(tree, after, mid, hi)

        for tree in model["trees"]:
            visit(tree, 0, 0, end)
        for step, m in enumerate(margins):
            blend[step] += weight * sigmoid(m)
    return [calibrate(bundle["calibration"]["Ensemble"], v) for v in blend]


def explain_blend(bundle, x):
    """Paired permutation SHAP estimate on the final calibrated probability."""
    ref = bundle["reference"]
    order = [i for i, v in enumerate(x) if v != ref[i]]
    rng = Random(42)
    values = [0.0] * len(x)
    for _ in range(2):
        rng.shuffle(order)
        for path in (order, order[::-1]):
            scores = path_scores(bundle, x, path)
            for step, i in enumerate(path, 1):
                values[i] += (scores[step] - scores[step - 1]) / 4
    return values


def infer(bundle, features, explain=True):
    x = list(map(f32, features))
    if len(x) != len(bundle["schema"]) or not all(map(isfinite, x)):
        raise ValueError("Invalid feature vector")
    models = bundle["models"]
    scores = {k: raw(m, x) for k, m in models.items()}
    scores["Ensemble"] = sum(scores[k] * v for k, v in bundle["weights"].items())
    name = bundle["champion"]
    reasons = {}
    if explain and name == "Ensemble":
        reasons = dict(zip(bundle["schema"], explain_blend(bundle, x), strict=True))
    if explain and name in models and "trees" in models[name]:
        reasons = dict(
            zip(
                bundle["schema"],
                explain_tree(models[name], x, bundle["reference"]),
                strict=True,
            )
        )
    return {
        "base": bundle.get("base"),
        "score": calibrate(bundle["calibration"][name], scores[name]),
        "individual": scores,
        "reasons": reasons,
        "model_version": bundle["version"],
        "champion": name,
        "weights": bundle["weights"],
    }


def validate(envelope):
    import base64
    import hashlib
    import json
    import zlib

    from .context import EDGES, EXTRA
    from .pin import SHA256, VERSION
    from .stream import CATEGORIES

    data = base64.b64decode(envelope["compressed"], validate=True)
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Model integrity error")
    b = json.loads(zlib.decompress(data))
    if (
        b["version"] != VERSION
        or b["schema"] != NAMES + EXTRA
        or len(b.get("context", [])) != 2 * len(CATEGORIES) * (len(EDGES) + 1)
    ):
        raise ValueError("Release schema mismatch")
    if not all(0 <= v <= 1 for v in b["context"]):
        raise ValueError("Invalid risk table")
    if (
        set(b["weights"]) != {"MLP", "Forest", "XGBoost", "LightGBM"}
        or not all(0 <= w <= 1 for w in b["weights"].values())
        or abs(sum(b["weights"].values()) - 1) > 1e-9
    ):
        raise ValueError("Invalid weights")
    if b["weights"]["Forest"] or b["weights"]["MLP"]:
        raise ValueError("Unsupported explanation model")
    if not 0 < b["policy"]["low"] < b["policy"]["high"] < 1:
        raise ValueError("Invalid thresholds")
    check = infer(b, b["reference"], False)
    if (
        not all(isfinite(v) for v in check["individual"].values())
        or not abs(check["score"] - b["base"]) < 1e-7
    ):
        raise ValueError("Invalid baseline")
    return b
