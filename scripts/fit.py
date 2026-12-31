"""Fit the weights on the open side only: 8 open models' recorded calls, 60% of the tool families. Writes data/model.json."""
import json
import sys

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path[:0] = ["scripts", "src"]
from callguard.facts import NAMES, look  # noqa: E402
from callguard.model import HERE  # noqa: E402
from load import DESIGN, recorded  # noqa: E402

rows, _ = recorded(DESIGN, "design")
X = np.array([look(r["request"], r["calls"], r["tools"])[0] for r in rows])
y = np.array([not r["ok"] for r in rows])
g = np.array([r["family"] for r in rows])
keep = X[:, 0] == 0
X, y, g = X[keep], y[keep], g[keep]
new = lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, C=0.03))
p = np.zeros(len(y))
for a, b in GroupKFold(8).split(X, y, g):
    p[b] = new().fit(X[a], y[a]).predict_proba(X[b])[:, 1]
cut = float(np.quantile(p[~y], 0.9))
m = new().fit(X, y)
w = m[1].coef_[0] / m[0].scale_
HERE.mkdir(exist_ok=True)
(HERE / "model.json").write_text(json.dumps({"names": NAMES, "weights": [float(f"{v:.6g}") for v in w], "base": float(m[1].intercept_[0] - (w * m[0].mean_).sum()), "check_above": cut, "calls": len(y), "bad": int(y.sum())}, indent=1))
print("calls", len(y), "bad", int(y.sum()), "cut", round(cut, 3), "caught, whole families held out", round(float((p[y] > cut).mean()), 3))
