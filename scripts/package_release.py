"""Build the immutable portable envelope and aggregate evidence."""

import base64
import hashlib
import json
import zlib
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.special import expit, logit
from sklearn.metrics import precision_recall_curve

from fraudshield.release import explain_blend, probability

data = Path("artifacts")
report = Path("reports")
bundle = json.loads((data / "release.json").read_text())
champ = bundle["champion"]
assert champ == "Ensemble"
cal = bundle["calibration"][champ]
d = np.load(data / "matrix.npz")
_, _, start, b, c, p, v, test = bundle["trials"]["cuts"]
X = np.load(data / "extended.npy", mmap_mode="r")
NAMES = bundle["schema"]
y = d["y"]
s = sum(
    w * np.load(data / (k + ".npy")).astype(float)
    for k, w in bundle["weights"].items()
    if w
)
assert cal["kind"] == "platt"
z = expit(cal["a"] * logit(s.clip(1e-7, 1 - 1e-7)) + cal["b"])
pr, r, t = precision_recall_curve(y[c:p], z[c - start : p - start])
cut = t[np.argmax(2 * pr[:-1] * r[:-1] / np.maximum(pr[:-1] + r[:-1], 1e-12))]
pred = z[test - start :]
truth = y[test:] == 1
metrics = json.loads((report / "comparison.json").read_text())
for name, l in [("diagnostic", cut), ("block", bundle["policy"]["high"])]:
    mask = pred >= l
    tp = int(sum(mask & truth))
    metrics[champ][name] = {
        "threshold": float(l),
        "tp": tp,
        "fp": int(mask.sum() - tp),
        "fn": int(truth.sum() - tp),
        "precision": tp / int(mask.sum()),
        "recall": tp / int(truth.sum()),
        "f1": 2 * tp / int(mask.sum() + truth.sum()),
    }
    print(name, metrics[champ][name])
# Single-reference interventional SHAP. Same algorithm as checkout.
sample = X[test::1000]
reference = bundle["reference"]
base = probability(bundle, reference)
shap = np.array([explain_blend(bundle, row.tolist()) for row in sample])
np.testing.assert_allclose(
    base + shap.sum(1), [probability(bundle, row.tolist()) for row in sample], atol=1e-7
)
ranking = abs(shap).mean(0)
idx = ranking.argsort()[-12:]
metrics[champ]["importance"] = {NAMES[i]: ranking[i] for i in idx[::-1]}
plt.style.use("seaborn-v0_8-whitegrid")
fig, axes = plt.subplots(1, 3, figsize=(16, 6), layout="constrained")
axes[0].barh(np.array(NAMES)[idx], ranking[idx], color="#10877e")
axes[0].set_title("Approx. SHAP • mean absolute probability change")
for j, i in enumerate(idx):
    axes[1].scatter(
        shap[:, i],
        np.full(len(shap), j) + np.random.default_rng(i).normal(0, 0.08, len(shap)),
        c=sample[:, i],
        s=5,
        cmap="coolwarm",
        alpha=0.6,
    )
axes[1].set(
    yticks=range(len(idx)),
    yticklabels=np.array(NAMES)[idx],
    title="Single reference • red = higher value",
)
row = shap[shap.sum(1).argmax()]
order = abs(row).argsort()[::-1][:9]
vals = np.r_[row[order], row.sum() - row[order].sum()]
axes[2].barh(
    [*[NAMES[i] for i in order], "other"],
    vals,
    left=base + np.cumsum(vals) - vals,
    color=np.where(vals > 0, "#c64d54", "#158375"),
)
axes[2].invert_yaxis()
axes[2].set_title(f"Highest sampled score • {base:.2f} → {base + row.sum():.2f}")
fig.savefig(report / "shap.png", dpi=125)
fig, ax = plt.subplots(1, 3, figsize=(14, 4), layout="constrained")
for axis, key, title in zip(
    ax,
    ["pr", "roc", "bins"],
    ["Recall → precision", "False positive rate → recall", "Predicted → observed"],
    strict=True,
):
    for k in ["XGBoost", "Forest", "LightGBM", "MLP", "Ensemble"]:
        q = np.array(metrics[k][key])
        axis.plot(q[:, 0], q[:, 1], label=k)
    axis.set_title(title)
ax[0].legend()
fig.savefig(report / "curves.png", dpi=120)
bundle["evaluation"] = metrics
bundle["base"] = float(base)
payload = zlib.compress(json.dumps(bundle, allow_nan=False).encode(), 9)
sha = hashlib.sha256(payload).hexdigest()
(data / "envelope.json").write_text(
    json.dumps({"compressed": base64.b64encode(payload).decode()})
)
manifest = {
    k: bundle[k]
    for k in [
        "version",
        "source",
        "trained",
        "schema",
        "champion",
        "weights",
        "policy",
        "dataset",
        "trials",
    ]
}
manifest.update(sha256=sha, bytes=len(payload), metrics=metrics[champ])
(report / "release.json").write_text(json.dumps(manifest, indent=2))
Path("src/fraudshield/pin.py").write_text(
    f'VERSION = "{bundle["version"]}"\nSHA256 = "{sha}"\n'
)
