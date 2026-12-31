"""The verdict: a hard stop for a broken shape, then a weighted sum of the facts. Plain Python, no outside packages."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from .facts import INVENTED, NAMES, look

HERE = Path(__file__).parent / "data"


@lru_cache
def weights() -> dict:
    return json.loads((HERE / "model.json").read_text())


def score(facts: list[float]) -> float:
    """How likely the call is to be wrong, from 0 to 1, as seen on the recorded calls the weights came from."""
    m = weights()
    return 1 / (1 + math.exp(-(m["base"] + sum(w * x for w, x in zip(m["weights"], facts)))))


def check(request: str, calls: list, tools: list[dict]) -> dict:
    """calls is a list of (tool name, arguments). Gives a verdict of ok, check or block, a score and the reasons, strongest first."""
    facts, said = look(request, calls, tools)
    m = weights()
    if facts[0]:
        return {"verdict": "block", "score": 1.0, "reasons": [t for n, t in said if n == NAMES[0]]}
    s = score(facts)
    by = dict(zip(NAMES, m["weights"])) | {INVENTED: 99}
    coded = {t.split(" is ")[0] for n, t in said if n == INVENTED}
    reasons = [t for n, t in sorted(said, key=lambda p: -by[p[0]]) if by[n] > 0 and (n == INVENTED or not (t.endswith("is in the request") and t.split(" is ")[0] in coded))]
    return {"verdict": "check" if coded or s > m["check_above"] else "ok", "score": round(s, 3), "reasons": list(dict.fromkeys(reasons))}


def simple_rule(facts: list[float]) -> bool:
    """The plain rule we compare with: some value has no trace at all in the request."""
    return any(facts[NAMES.index(n)] for n in ("required value not in the request", "optional value not in the request", "made-up date"))
