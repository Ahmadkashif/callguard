import json
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

from callguard.cli import main, read
from callguard.facts import NAMES, look
from callguard.model import HERE, check, weights
from callguard.schema import check as shape
from callguard.trace import date_known, numbers, read_date

TOOLS = json.loads((HERE / "example.json").read_text())["tools"]
ASK = "Book a table at Luna Verde for four people on May 9th, 2027."
GOOD = {"restaurant": "Luna Verde", "date": "2027-05-09", "guests": 4}


def verdict(args, ask=ASK, name="book_table"):
    return check(ask, [(name, args)], TOOLS)


# 1. broken shapes are stopped
@pytest.mark.parametrize("name,args,word", [
    ("book_tables", GOOD, "no tool called"), ("book_table", {"restaurant": "Luna Verde", "guests": 4}, "missing"),
    ("book_table", GOOD | {"guests": "four"}, "integer"), ("book_table", GOOD | {"guests": True}, "integer"),
    ("book_table", GOOD | {"mood": "happy"}, "not a field"), ("find_table", {"city": "Austin, TX", "date": "2027-05-09", "guests": 4, "seating": "roof"}, "allowed values"),
    ("book_table", None, "not a set of named values")])
def test_broken_shapes_block(name, args, word):
    r = verdict(args, name=name)
    assert r["verdict"] == "block" and word in " ".join(r["reasons"])


def test_nested_values_and_other_tool_styles():
    tool = {"type": "function", "function": {"name": "order", "parameters": {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"]}}}}}}
    assert shape("order", {"items": [{"n": 1}]}, [tool]) == []
    assert shape("order", {"items": [{"n": 1}, {"n": "2"}]}, [tool]) == ["items[1].n should be integer, not str"]
    assert shape("order", {"items": [{}]}, [tool]) == ["items[0].n is needed and missing"]
    assert shape("a_b", {}, [{"name": "a.b", "input_schema": {"type": "object", "properties": {}}}]) == []


# 2. made-up values are pointed out
def test_good_call_is_ok():
    assert verdict(GOOD) == {"verdict": "ok", "score": verdict(GOOD)["score"], "reasons": []}


@pytest.mark.parametrize("extra", [{"phone": "512-555-0142"}, {"phone": "guest@lunaverde.test"}])
def test_invented_code_is_checked(extra):
    r = verdict(GOOD | extra)
    assert r["verdict"] == "check" and "nobody gave" in r["reasons"][0]


def test_code_in_the_request_is_fine():
    assert verdict(GOOD | {"phone": "512-555-0142"}, ASK + " My phone is 512-555-0142.")["verdict"] == "ok"
    assert verdict({"booking_id": "BK-20417"}, "Cancel booking BK-20417", "cancel_booking")["verdict"] == "ok"


# 3. values written another way still count as given
@pytest.mark.parametrize("text,value", [("twenty five guests", 25), ("two hundred and ten", 210), ("a 5% rate", 0.05), ("3k steps", 3000), ("$1,250.50 please", 1250.5), ("at 8 pm", 20), ("[200,300,400]", 300), ("1.5 million", 1.5e6), ("a dozen eggs", 12), ("1e-9 C", 1e-9)])
def test_numbers(text, value):
    assert any(abs(value - x) < 1e-12 * max(1, value) for x in numbers(text)), numbers(text)


def test_dates():
    assert read_date("2027-05-09") == (2027, 5, 9) and read_date("May 9th, 2027") == (2027, 5, 9) and read_date("Luna 9") is None
    assert date_known((2027, 5, 9), ASK) == "yes"
    assert date_known((2027, 5, 9), "on 9/5/2027") == "yes"
    assert date_known((2027, 5, 9), "on May 9") == "year"
    assert date_known((2027, 5, 9), "for tomorrow") == "relative"
    assert date_known((2024, 1, 15), "a table with patio seating") == "no"


# 4. other hints: a named choice left out, the wrong kind of tool
def test_other_hints():
    f, said = look("Is there a free table in Austin, TX on 2027-05-09 for 2 with patio seating?", [("find_table", {"city": "Austin, TX", "date": "2027-05-09", "guests": 2})], TOOLS)
    assert any("patio" in t for _, t in said)
    f, said = look("What is on the menu at Luna Verde?", [("cancel_booking", {"booking_id": "Luna Verde"})], TOOLS)
    assert f[NAMES.index("tool acts but the request asks for no such act")]


def test_known_miss_is_still_a_miss():
    """The README and page say this one gets through. If that changes, they must change."""
    d = json.loads((HERE / "example.json").read_text())["cases"][-1]
    assert check(d["request"], [tuple(c) for c in d["calls"]], TOOLS)["verdict"] == "ok"


# 5. command line
def test_exit_codes(tmp_path, capsys):
    f = tmp_path / "c.json"
    for args, code in ((GOOD, 0), (GOOD | {"phone": "512-555-0142"}, 1), (GOOD | {"guests": "four"}, 3), ("{broken", 3)):
        f.write_text(json.dumps({"request": ASK, "tools": TOOLS, "calls": [{"name": "book_table", "arguments": args}]}))
        assert main(["check", str(f), "--json"]) == code
        json.loads(capsys.readouterr().out)
    f.write_text("[]")
    assert main(["check", str(f)]) == 2 and main(["check", str(tmp_path / "none.json")]) == 2


def test_call_styles():
    base = {"request": ASK, "tools": TOOLS}
    for c in (["book_table", GOOD], {"name": "book_table", "input": GOOD}, {"function": {"name": "book_table", "arguments": json.dumps(GOOD)}}):
        assert read(json.dumps(base | {"calls": [c]}))[1] == [("book_table", GOOD)]
    with pytest.raises(ValueError):
        read(json.dumps(base | {"calls": []}))


def test_demo_page_is_self_contained(tmp_path, monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: pytest.fail("network used"))
    out = tmp_path / "x/index.html"
    assert main(["demo", "--out", str(out)]) == 0
    page = out.read_text()
    assert "http" not in page and "<script" not in page and all(s in page for s in ("BLOCK", "CHECK", "OK"))


# 6. the published numbers and weights fit the code
def test_results_and_weights():
    assert weights()["names"] == NAMES and len(weights()["weights"]) == len(NAMES)
    r = json.loads((HERE / "results.json").read_text())
    readme = (Path(__file__).parent.parent / "README.md").read_text()
    for part in ("all", "without_llama"):
        for k in ("shape", "simple", "callguard"):
            for x in r[part][k]:
                assert f"{100 * x:.1f}%" in readme, (part, k, x)


@pytest.mark.skipif(not Path("data/questions").exists(), reason="recorded calls not downloaded")
def test_no_question_or_tool_on_both_sides():
    sys.path.insert(0, "scripts")
    from load import questions
    side = {}
    for q in questions().values():
        for t in q["tools"]:
            assert side.setdefault(t["name"], q["side"]) == q["side"]


def test_no_outside_packages():
    code = "import sys, callguard.cli; print([m for m in ('numpy','sklearn') if m in sys.modules])"
    assert subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.strip() == "[]"
