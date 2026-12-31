"""callguard check FILE, or callguard demo"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .model import HERE, check


def read(raw: str) -> tuple[str, list, list[dict]]:
    """A JSON file with request, tools and calls. A call is [name, arguments] or {"name": ..., "arguments": ...}."""
    d = json.loads(raw)
    if not isinstance(d, dict) or not all(k in d for k in ("request", "tools", "calls")):
        raise ValueError("the file needs request, tools and calls")
    calls = []
    for c in d["calls"]:
        if isinstance(c, dict):
            c = c.get("function", c)
            args = c.get("arguments", c.get("input", {}))
            c = [c.get("name", ""), args]
        name, args = c
        if isinstance(args, str):
            try:
                args = json.loads(args or "{}")
            except ValueError:
                args = None  # reported as a broken shape
        calls.append((name, args))
    if not calls:
        raise ValueError("there is no call to check")
    return str(d["request"]), calls, d["tools"]


def show(result: dict) -> str:
    lines = [f"{result['verdict'].upper()}  score {result['score']:.2f}"]
    return "\n".join(lines + [f"  - {r}" for r in result["reasons"][:5]])


def demo(out: Path) -> str:
    from .page import page

    d = json.loads((HERE / "example.json").read_text())
    results = [check(c["request"], [tuple(x) for x in c["calls"]], d["tools"]) for c in d["cases"]]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page(d, results, json.loads((HERE / "results.json").read_text())))
    text = ["Made-up examples:"]
    for c, r in zip(d["cases"], results):
        text += ["", c["title"], "  " + c["request"], "  " + json.dumps(c["calls"][0]), "  " + show(r).replace("\n", "\n  ")]
    return "\n".join(text + ["", f"Page written to {out}"])


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="callguard", description="Check an AI tool call before it runs.")
    sub = p.add_subparsers(dest="do", required=True)
    c = sub.add_parser("check", help="check the calls in a JSON file (use - for standard input)")
    c.add_argument("file")
    c.add_argument("--json", action="store_true", help="print the result as JSON")
    d = sub.add_parser("demo", help="run made-up examples and write demo/index.html")
    d.add_argument("--out", default="demo/index.html")
    a = p.parse_args(argv)
    if a.do == "demo":
        print(demo(Path(a.out)))
        return 0
    try:
        result = check(*read(sys.stdin.read() if a.file == "-" else Path(a.file).read_text()))
    except (OSError, ValueError, TypeError) as e:
        print(f"callguard: {e}", file=sys.stderr)
        return 2
    print(json.dumps(result) if a.json else show(result))
    return {"ok": 0, "check": 1, "block": 3}[result["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
