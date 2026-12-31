"""Read the recorded calls with their pass or fail, and set questions aside. Questions that share a tool always land on the same side."""
import hashlib
import json
import re
from pathlib import Path

from fetch import DESIGN, FINAL, GROUPS

DATA = Path(__file__).parent.parent / "data"
UNREADABLE = "unreadable"


def lines(path):
    return [json.loads(line) for line in open(path) if line.strip()]


def questions():
    """id -> group, request text, tools, side"""
    out, parent = {}, {}

    def root(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for g in GROUPS:
        for q in lines(DATA / f"questions/{g}.json"):
            text = "\n".join(m["content"] for turn in q["question"] for m in turn)
            tools = q["function"] if isinstance(q["function"], list) else [q["function"]]
            out[q["id"]] = {"group": g, "request": text, "tools": tools}
            key = "id " + q["id"]
            for t in tools:
                parent[root("tool " + t["name"])] = root(key)
    for i, q in out.items():
        q["family"] = root("id " + i)
        q["side"] = "final" if int(hashlib.sha256(q["family"].encode()).hexdigest(), 16) % 5 < 2 else "design"
    return out


def calls(raw):
    """The recorded answer as a list of (tool, arguments). None if there is no call, UNREADABLE if one was tried and cannot be read."""
    if isinstance(raw, list):
        if all(isinstance(x, str) for x in raw):  # plain text, no call
            return None
        out = []
        for item in raw:
            if not isinstance(item, dict):
                return UNREADABLE
            if "tool_name" in item:
                item = {item["tool_name"]: item.get("parameters") or {}}
            for name, args in item.items():
                if isinstance(args, str):
                    try:
                        args = json.loads(args or "{}")
                    except ValueError:
                        return UNREADABLE
                out.append((name, args))
        return out or None
    if not isinstance(raw, str) or not raw.strip():
        return None
    found = re.findall(r"<tool_call>\s*(.*?)\s*(?:</tool_call>|$)", raw, re.S)
    if not found and re.match(r'\s*(<\|python_tag\|>)?\s*\{\s*"(name|type)"', raw):
        found = re.split(r";\s*(?=\{)", raw.replace("<|python_tag|>", "").replace("<|eot_id|>", "").strip())
    if not found:
        return UNREADABLE if "tool_call" in raw or raw.lstrip().startswith(("[{", "{")) else None
    out = []
    for body in found:
        item = None
        try:
            item = json.loads(body)
        except ValueError:
            pass
        for one in item if isinstance(item, list) else [item]:
            if not isinstance(one, dict) or "name" not in one:
                return UNREADABLE
            out.append((one["name"], one.get("arguments") or one.get("parameters") or {}))
    return out or None


def recorded(models, side):
    """One row for every answer that made a call: request, tools, calls, whether the benchmark passed it."""
    qs, rows, skipped = questions(), [], {}
    for m in models:
        for g in GROUPS:
            bad = {s["id"]: s for s in lines(DATA / f"score/{m}/{g}.json")[1:]}
            for r in lines(DATA / f"result/{m}/{g}.json"):
                q = qs.get(r["id"])
                if q is None or q["side"] != side:
                    continue
                c = calls(r["result"])
                if c is None or c == UNREADABLE:
                    k = (g, "no call" if c is None else UNREADABLE, r["id"] not in bad)
                    skipped[k] = skipped.get(k, 0) + 1
                    continue
                s = bad.get(r["id"])
                if s and "decoder_failed" in str(s.get("error_type")):  # the benchmark could not read it either
                    skipped[g, UNREADABLE, False] = skipped.get((g, UNREADABLE, False), 0) + 1
                    continue
                rows.append({"id": r["id"], "model": m, "group": g, "family": q["family"], "request": q["request"], "tools": q["tools"], "calls": c, "ok": s is None, "error": s and (s.get("error_type") or "called when no tool fits")})
    return rows, skipped


if __name__ == "__main__":
    import collections
    qs = questions()
    print(collections.Counter((q["group"], q["side"]) for q in qs.values()))
    fam = collections.Counter(q["family"] for q in qs.values())
    print("families", len(fam), "largest", fam.most_common(4))
    have = [m for m in DESIGN if (DATA / f"score/{m}/irrelevance.json").exists()]
    rows, skipped = recorded(have, "design")
    print(len(have), "models", len(rows), "answers with a call;", sum(not r["ok"] for r in rows), "failed")
    print(collections.Counter((r["group"], r["ok"]) for r in rows)); print(skipped)
    print(collections.Counter(r["error"] for r in rows if not r["ok"]).most_common(30))
