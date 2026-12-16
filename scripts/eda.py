import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fraudshield.stream import CATEGORIES, NAMES

d = np.load("artifacts/matrix.npz")
x = pd.DataFrame(d["X"], columns=NAMES)
y = pd.Series(d["y"])
month = pd.to_datetime(d["t"], unit="s").strftime("%Y-%m")
plt.style.use("seaborn-v0_8-whitegrid")


def chart(name, s, title, label):
    fig, ax = plt.subplots(figsize=(10, 4.8), layout="constrained")
    s.plot.bar(
        ax=ax, color=["#127577", "#db7734"] if len(s) == 2 else "#127577", rot=45
    )
    ax.set(title=title, ylabel=label)
    plt.setp(ax.get_xticklabels(), ha="right")
    fig.savefig("reports/eda/" + name + ".png", dpi=125)
    plt.close(fig)


chart(
    "class",
    y.value_counts().rename(index={0: "Legitimate", 1: "Fraud"}),
    "Sparkov • all transactions (linear axis)",
    "Count",
)
for k, g, title in [
    (
        "amount",
        pd.cut(x.amount, [0, 10, 25, 50, 100, 250, 500, 1000, 30000]),
        "Payment value in USD",
    ),
    ("category", x[CATEGORIES].idxmax(axis=1), "Merchant category"),
    ("hour", x.hour.astype(int), "Local hour"),
    ("month", month, "Calendar month"),
    ("geography", d["state"], "Synthetic customer state"),
    (
        "spending",
        pd.qcut(x["mean"], 8, duplicates="drop"),
        "Prior 30-day mean spend • USD",
    ),
    (
        "velocity",
        x.hour_count.clip(upper=6).astype(int),
        "Earlier purchases in 60 minutes • 6 includes higher counts",
    ),
]:
    s = y.groupby(g, observed=True).mean() * 100
    chart(k, s, title, "Fraud rate (%)")
chart(
    "shift",
    x.amount.groupby(month).quantile(0.95),
    "Change in payment size over time",
    "95th percentile • USD",
)
cols = [
    "amount",
    "hour",
    "km",
    "mean",
    "ratio",
    "five",
    "day",
    "week",
    "minutes",
    "previous",
    "peak24",
    "cold",
]
corr = x[cols].assign(fraud=y).corr()
fig, ax = plt.subplots(figsize=(8, 7), layout="constrained")
fig.colorbar(ax.imshow(corr, cmap="BrBG", vmin=-1, vmax=1), ax=ax)
ax.set(
    xticks=range(len(corr)),
    yticks=range(len(corr)),
    yticklabels=corr.columns,
    title="Pearson correlation • all transactions",
)
ax.set_xticklabels(corr.columns, rotation=60, ha="right")
fig.savefig("reports/eda/correlation.png")
x.describe().T.to_csv("reports/eda/distributions.csv")
