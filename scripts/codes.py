"""How the rule for invented codes does on the design side: flagged calls, right and wrong."""
import sys
from collections import Counter

sys.path[:0] = ["scripts", "src"]
from callguard.facts import INVENTED, look  # noqa: E402
from load import DESIGN, recorded  # noqa: E402

c = Counter()
for r in recorded(DESIGN, "design")[0]:
    f, said = look(r["request"], r["calls"], r["tools"])
    t = [x for n, x in said if n == INVENTED]
    if t and not f[0]:
        c["good" if r["ok"] else "bad"] += 1
        if "-v" in sys.argv:
            print(r["ok"], t[0], "|", r["request"][-90:].replace("\n", " "))
print("flagged by the rule for invented codes:", dict(c))
