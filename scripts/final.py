"""Score the set-aside part: 8 other models, the 40% of tool families never used for design. Writes data/results.json.

The first run could not read three models' answer format; only scripts/load.py changed before the second.
The rule for invented codes came after that, so its effect is reported on its own: --without-codes gives the score without it."""
import json
import random
import sys
from collections import defaultdict

sys.path[:0] = ["scripts", "src"]
from callguard.facts import INVENTED, look  # noqa: E402
from callguard.model import HERE, score, simple_rule, weights  # noqa: E402
from load import FINAL, recorded  # noqa: E402

rows, skipped = recorded(FINAL, "final")
cut = weights()["check_above"]
CODES = "--without-codes" not in sys.argv  # the rule for invented codes was added after the first scoring
R = []
for r in rows:
    f, said = look(r["request"], r["calls"], r["tools"])
    R.append({"bad": not r["ok"], "shape": f[0] > 0, "s": 3.0 if f[0] else score(f) + (CODES and any(n == INVENTED for n, _ in said)), "simple": f[0] > 0 or simple_rule(f), "fam": r["family"], "group": r["group"], "model": r["model"], "error": str(r["error"])})


def rates(rs):
    bad, good = [r for r in rs if r["bad"]], [r for r in rs if not r["bad"]]
    if not bad or not good:
        return None
    part = lambda xs, f: sum(map(f, xs)) / len(xs)
    fa = part(good, lambda r: r["simple"])
    s = sorted((r["s"] for r in good), reverse=True)
    at = s[min(int(fa * len(good)), len(good) - 1)]
    return {"bad": len(bad), "good": len(good),
            "shape": [part(bad, lambda r: r["shape"]), part(good, lambda r: r["shape"])],
            "simple": [part(bad, lambda r: r["simple"]), fa],
            "callguard": [part(bad, lambda r: r["s"] > cut), part(good, lambda r: r["s"] > cut)],
            "same_alarms": [part(bad, lambda r: r["s"] > at), part(good, lambda r: r["s"] > at)]}


fams = defaultdict(list)
for r in R:
    fams[r["fam"]].append(r)
rnd, draws = random.Random(1), []
for _ in range(1000):
    d = rates([r for f in rnd.choices(list(fams), k=len(fams)) for r in fams[f]])
    draws.append(d)
span = lambda f: [sorted(map(f, draws))[i] for i in (25, 974)]
out = {"all": rates(R), "families": len(fams), "models": len(FINAL), "questions": len({r["id"] for r in rows}),
       "ranges": {"callguard": span(lambda d: d["callguard"][0]), "alarms": span(lambda d: d["callguard"][1]), "shape": span(lambda d: d["shape"][0]), "simple": span(lambda d: d["simple"][0]),
                  "lead_same_alarms": span(lambda d: d["same_alarms"][0] - d["simple"][0])},
       "groups": {g: rates([r for r in R if r["group"] == g]) for g in sorted({r["group"] for r in R})},
       "by_model": {m: rates([r for r in R if r["model"] == m]) for m in FINAL},
       # one model wrote most numbers as text, which any type check catches, so the total is also given without it
       "without_llama": rates([r for r in R if "Llama" not in r["model"]]),
       "kinds": {}, "curve": []}
for e in sorted({r["error"] for r in R if r["bad"]}):
    b = [r for r in R if r["bad"] and r["error"] == e]
    out["kinds"][e] = [len(b), sum(r["shape"] for r in b), sum(r["simple"] for r in b), sum(r["s"] > cut for r in b)]
good, bad = [r["s"] for r in R if not r["bad"]], [r["s"] for r in R if r["bad"]]
for fa in range(1, 41):
    t = sorted(good, reverse=True)[int(fa / 100 * len(good))]
    out["curve"].append([fa, round(100 * sum(s > t for s in bad) / len(bad), 1)])
if CODES:
    before = json.loads((HERE / "before_codes.json").read_text())
    out["before_codes"] = before
    (HERE / "results.json").write_text(json.dumps(out, indent=1))
else:
    (HERE / "before_codes.json").write_text(json.dumps({k: out[k]["callguard"] for k in ("all", "without_llama")}, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != "curve"}, indent=1))
