"""Offline only. Run with OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1."""

import copy
import json
import time
from pathlib import Path

import joblib
import numpy as np
import torch
from lightgbm import LGBMClassifier, early_stopping
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score as ap
from torch import nn
from xgboost import XGBClassifier

torch.set_num_threads(3)
root = Path("artifacts")
d = np.load(root / "matrix.npz")
X, y, t = d["X"], d["y"], d["t"]
cuts = [
    int(t.searchsorted(t[int(1296675 * r)]))
    for r in [0.4, 0.54, 0.68, 0.76, 0.84, 0.90, 0.95, 1]
]
a, b, end, *_ = cuts
names = ["XGBoost", "Forest", "MLP", "LightGBM", "Logistic", "NoHistory"]
log = {"cuts": cuts, "trials": []}


def fit(name, i, n, final=False):
    torch.manual_seed(42)
    rng = np.random.default_rng(42)
    ids = np.arange(n)
    if not final or (name == "Forest" and i):
        ids = ids[(y[:n] == 1) | (rng.random(n) < (0.35 if final else 0.12))]
    val = ids[int(len(ids) * 0.9) :]
    train = ids if final else ids[: int(len(ids) * 0.9)]
    cols = (
        list(range(X.shape[1]))
        if name != "NoHistory"
        else [*range(10), *range(33, X.shape[1])]
    )
    x = X[train][:, cols]
    v = X[val][:, cols]
    z = y[train]
    w = [1, 4][i]
    rounds = log.get(name, {}).get("rounds", [85, 125][i])
    if name in ["XGBoost", "LightGBM", "NoHistory"]:
        params = {
            "n_estimators": rounds,
            "learning_rate": [0.12, 0.085][i],
            "max_depth": [5, 7][i],
            "subsample": [0.9, 0.8][i],
            "colsample_bytree": [0.9, 0.75][i],
            "reg_alpha": [0.01, 0.08][i],
            "reg_lambda": [1, 3][i],
            "scale_pos_weight": w,
            "n_jobs": 3,
            "random_state": 42,
        }
        if name == "XGBoost":
            m = XGBClassifier(
                **params,
                min_child_weight=[3, 6][i],
                base_score=0.02,
                tree_method="hist",
                early_stopping_rounds=None if final else 10,
            )
            m.fit(x, z, eval_set=None if final else [(v, y[val])], verbose=False)
            if not final:
                rounds = m.best_iteration + 1
        else:
            m = LGBMClassifier(
                **params,
                num_leaves=[24, 48][i],
                min_child_samples=[30, 65][i],
                subsample_freq=1,
                max_delta_step=2,
                verbosity=-1,
            )
            m.fit(
                x,
                z,
                eval_set=None if final else [(v, y[val])],
                callbacks=[] if final else [early_stopping(10, verbose=False)],
            )
            if not final:
                rounds = m.best_iteration_
        return m, rounds
    if name == "Forest":
        return RandomForestClassifier(
            n_estimators=[32, 52][i],
            max_depth=[11, 15][i],
            min_samples_leaf=[6, 10][i],
            max_features=["sqrt", 0.45][i],
            class_weight={0: 1, 1: w},
            max_leaf_nodes=180,
            random_state=42,
            n_jobs=3,
        ).fit(x, z), 0

    def transform(u):
        return np.sign(u) * np.log1p(abs(u))

    u = transform(x)
    mu, sd = (
        u.mean(0, dtype=float).astype("f"),
        np.maximum(0.001, u.std(0, dtype=float)).astype("f"),
    )
    u = (u - mu) / sd
    if name == "Logistic":
        return (
            mu,
            sd,
            LogisticRegression(max_iter=300, class_weight={0: 1, 1: w}).fit(u, z),
        ), 0
    h = [32, 48][i]
    m = nn.Sequential(
        nn.Linear(len(cols), h),
        nn.ReLU(),
        nn.Dropout([0.1, 0.2][i]),
        nn.Linear(h, 16),
        nn.ReLU(),
        nn.Linear(16, 1),
    )
    opt = torch.optim.AdamW(
        m.parameters(), lr=[0.004, 0.002][i], weight_decay=[0.001, 0.01][i]
    )
    loss = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(float(w)))
    u = torch.from_numpy(u)
    target = torch.tensor(z, dtype=torch.float32)
    best = -1
    for epoch in range(rounds if final else 10):
        m.train()
        for j in torch.randperm(len(u)).split([2048, 1024][i]):
            opt.zero_grad()
            loss(m(u[j]).flatten(), target[j]).backward()
            opt.step()
        m.eval()
        if final:
            continue
        with torch.no_grad():
            score = ap(
                y[val], m(torch.from_numpy((transform(v) - mu) / sd)).flatten().numpy()
            )
        if score > best:
            best, rounds, state = score, epoch + 1, copy.deepcopy(m.state_dict())
        elif epoch + 1 - rounds >= 2:
            break
    if not final:
        m.load_state_dict(state)
    return (mu, sd, m), rounds


def pred(name, m, x):
    if name in ["MLP", "Logistic"]:
        mu, sd, net = m
        z = (np.sign(x) * np.log1p(abs(x)) - mu) / sd
        if name == "MLP":
            with torch.no_grad():
                return torch.sigmoid(net(torch.from_numpy(z))).flatten().numpy()
        return net.predict_proba(z)[:, 1]
    if name == "NoHistory":
        x = x[:, [*range(10), *range(33, X.shape[1])]]
    if name in ["LightGBM", "NoHistory"]:
        return m.booster_.predict(x)
    return m.predict_proba(x)[:, 1]


for name in names:
    trials = []
    for i in range(2):
        scores = []
        iterations = []
        for l, r in [(a, b), (b, end)]:
            start = time.time()
            m, k = fit(name, i, l)
            scores.append(float(ap(y[l:r], pred(name, m, X[l:r]))))
            iterations.append(k)
            print(name, i, l, scores[-1], k, round(time.time() - start, 1), flush=True)
        trials.append(
            {
                "name": name,
                "index": i,
                "ap": scores,
                "rounds": max(1, round(np.mean(iterations))),
            }
        )
    log["trials"].extend(trials)
    log[name] = max(trials, key=lambda trial: np.mean(trial["ap"]))
    Path("reports/trials.json").write_text(json.dumps(log, indent=2))
    m, _ = fit(name, log[name]["index"], end, True)
    joblib.dump(m, root / name)
    np.save(root / (name + ".npy"), pred(name, m, X[end:]))
