import hashlib
import json
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from fraudshield.stream import CATEGORIES, NAMES, replay

Path("artifacts").mkdir(exist_ok=True)
z = zipfile.ZipFile(sys.argv[1])
report = {}
frames = []
for name in ["fraudTrain.csv", "fraudTest.csv"]:
    with z.open(name) as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    with z.open(name) as f:
        d = pd.read_csv(f)
    dt = pd.to_datetime(d.trans_date_trans_time)
    report[name] = {
        "sha256": sha,
        "rows": len(d),
        "frauds": int(d.is_fraud.sum()),
        "rate": d.is_fraud.mean(),
        "nulls": int(d.isna().sum().sum()),
        "inversions": int((dt.diff().dt.total_seconds() < 0).sum()),
        "start": str(dt.min()),
        "end": str(dt.max()),
    }
    assert (
        not d.isna().any().any()
        and d.trans_num.is_unique
        and set(d.category) == set(CATEGORIES)
    )
    d["t"] = dt.to_numpy(dtype="datetime64[s]").astype("int64")
    frames.append(
        d[
            [
                "t",
                "amt",
                "merchant",
                "category",
                "lat",
                "long",
                "merch_lat",
                "merch_long",
                "cc_num",
                "trans_num",
                "is_fraud",
                "state",
            ]
        ].sort_values("t", kind="stable")
    )
assert [len(x) for x in frames] == [1296675, 555719]
assert frames[0].t.max() <= frames[1].t.min()
df = pd.concat(frames, ignore_index=True)
assert df.trans_num.is_unique
report["duplicate_ids"] = 0
Path("reports/eda/integrity.json").write_text(json.dumps(report, indent=2))
X = np.empty((len(df), len(NAMES)), np.float32)
for idx in df.groupby("cc_num", sort=False).indices.values():
    X[idx] = list(replay(df.iloc[idx, :8].itertuples(index=False, name=None)))
np.savez(
    "artifacts/matrix.npz",
    X=X,
    y=df.is_fraud.values,
    t=df.t.values,
    state=df.state.to_numpy(dtype="U2"),
)
