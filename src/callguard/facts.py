"""Everything callguard can say about a call from the request and the tools alone. Each fact is a number, and most have a plain sentence."""
from __future__ import annotations

import math
import re
from collections import Counter

from . import schema
from .trace import EMPTY, RELATIVE, date_known, numbers, read_date, share, split_name, stem, tokens

# a booking number, phone number or email address: nobody can work these out, so one with no trace in the request is always worth a look
CODE = re.compile(r"^(?=.*\d)(?=.*[a-z])[\w#/.-]{5,}$|^(?=(?:.*\d){7})[+\d() .-]+$|^[\w.+-]+@[\w-]+\.[\w.]+$", re.I)
INVENTED = "invented code"

PLACE = re.compile(r"\bstate\b.{0,40}\b(city|abbrev|country)|\bcity\b.{0,40}\b(state|country)|\bcity, ?st", re.I)

NAMES = [
    "broken shape", "required value not in the request", "optional value not in the request", "made-up number", "made-up date", "date worked out from a word such as tomorrow",
    "year added to a date", "stand-in value", "value copied from the tool's own description", "place not written as the tool asks", "yes or no guessed for an optional field",
    "optional value set to its default", "optional field left out that the request names", "choice named in the request but not used", "number in the request not used",
    "date in the request not used", "same call twice", "tool acts but the request asks for no such act", "request asks for an act the tool does not do", "zero not in the request", "request shares no word with the tool", "share of the tool's words in the request",
    "another tool fits the request better", "lowest share of a value found in the request", "values part found in the request", "required choice guessed", "text rewritten",
    "optional fields left out", "optional fields set",
]


ACTS = {
    "buy": "buy purchase book reserve order rent get ticket arrange", "play": "play stream listen hear watch start put", "pay": "send pay transfer make give",
    "ask": "request ask collect charge", "remove": "delete remove cancel clear drop stop", "make": "create add make generate new write build register insert open post upload draw",
    "change": "update change set modify edit rename replace switch adjust turn move", "send": "send share email message notify forward reply",
}
ACT_OF = {"buy": "buy", "purchase": "buy", "book": "buy", "reserve": "buy", "order": "buy", "play": "play", "stream": "play", "pay": "pay", "payment": "pay", "transfer": "pay",
          "request": "ask", "delete": "remove", "remove": "remove", "cancel": "remove", "create": "make", "add": "make", "generate": "make", "insert": "make", "register": "make",
          "update": "change", "change": "change", "set": "change", "modify": "change", "edit": "change", "send": "send", "share": "send", "forward": "send"}
CLEAR = {"buy": "buy purchase reserve book", "play": "play stream", "remove": "delete remove cancel"}
LOOK = frozenset("find search get list look lookup show check browse fetch retrieve view read query".split())


def acts(name: str) -> list[str]:
    """What a tool does, read from the first verb in its name. Empty if the name has none we know, or if it only looks things up."""
    for w in split_name(name).lower().split():
        if w in LOOK:
            return ["look"]
        if w in ACT_OF:
            return [ACT_OF[w]]
    return []


def leaves(name: str, value, spec):
    """Each single value with its field name and description."""
    spec = spec if isinstance(spec, dict) else {}
    if isinstance(value, dict):
        inner = spec.get("properties") or {}
        for k, v in value.items():
            yield from leaves(f"{name}.{k}", v, inner.get(k, {}))
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from leaves(name, v, spec.get("items") or {})
    else:
        yield name, value, spec


def _same(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    return a == b or str(a).strip().lower() == str(b).strip().lower()


def look(request: str, calls: list, tools: list[dict]) -> tuple[list[float], list[tuple[str, str]]]:
    """The facts, and (fact name, sentence) for those worth telling a person."""
    f = dict.fromkeys(NAMES, 0.0)
    f["lowest share of a value found in the request"] = 1.0
    say: list[tuple[str, str]] = []

    def note(name, text, by=1.0):
        f[name] += by
        say.append((name, text))

    low = request.lower()
    words = set(tokens(request)) | set(tokens(split_name(request)))
    nums = numbers(request)
    squash = re.sub(r"\s+", " ", low)
    plain_script = sum(c.isascii() for c in request) > 0.7 * len(request)
    names = [schema.about(t) for t in tools]
    bags = [Counter(tokens(split_name(n) + " " + d)) for n, d in names]
    seen = Counter(w for b in bags for w in b)
    weight = lambda w: math.log(1 + len(tools) / seen[w])
    fit = [sum(weight(w) for w in b if w in words) / (sum(map(weight, b)) or 1) for b in bags]
    hits = [sum(weight(w) for w in b if w in words) for b in bags]
    used_numbers: set = set()
    used_text = ""
    dates = 0
    done: list = []
    for name, args in calls:
        for problem in schema.check(name, args, tools):
            note("broken shape", problem)
        tool = schema.find(name, tools)
        if tool is None or not isinstance(args, dict):
            continue
        props, needed = schema.shape(tool)
        i = next(j for j, t in enumerate(tools) if t is tool)
        if not hits[i] and plain_script:
            note("request shares no word with the tool", f"the request shares no word with {name}")
        f["share of the tool's words in the request"] = max(f["share of the tool's words in the request"], fit[i])
        for act in acts(name):
            if act != "look" and not any(stem(w) in words for w in ACTS[act].split()):
                note("tool acts but the request asks for no such act", f"{name} does something, but the request has no word such as {', '.join(ACTS[act].split()[:3])}")
            if act == "look" and len(tools) > 1:
                for other, _ in names:
                    a = acts(other)
                    if a and a[0] in CLEAR and any(stem(w) in words for w in CLEAR[a[0]].split()):
                        note("request asks for an act the tool does not do", f"the request has a word such as {', '.join(CLEAR[a[0]].split()[:2])}, and {other} does that, but {name} only looks things up")
                        break
        if len(tools) > 1:
            j = max((k for k in range(len(tools)) if k != i), key=lambda k: hits[k])
            gap = hits[j] - hits[i]
            if gap > 0:
                note("another tool fits the request better", f"{names[j][0]} shares more words with the request than {name}", gap / (max(hits) or 1))
        if any(n == name and a == args for n, a in done):
            note("same call twice", f"{name} is called twice with the same values")
        done.append((name, args))
        for field, spec in props.items():
            if field in args or not isinstance(spec, dict):
                continue
            f["optional fields left out"] += 1
            if field in needed:
                continue
            choice = next((c for c in spec.get("enum") or [] if isinstance(c, str) and len(c) > 1 and re.search(rf"\b{re.escape(c.lower().replace('_', ' '))}", squash)), None)
            if choice is not None and not _same(choice, spec.get("default")):
                note("choice named in the request but not used", f"the request says {choice!r}, but {field} is not set")
            elif all(w in words for w in tokens(split_name(field))) and tokens(split_name(field)):
                note("optional field left out that the request names", f"the request mentions {split_name(field).strip().lower()}, but {field} is not set")
        for top, whole in args.items():
            spec = props.get(top, {})
            spec = spec if isinstance(spec, dict) else {}
            optional = top not in needed
            f["optional fields set"] += optional
            if optional and "default" in spec and _same(whole, spec["default"]):
                f["optional value set to its default"] += 1
                continue
            for field, v, s in leaves(top, whole, spec):
                note_about = f"{spec.get('description') or ''} {s.get('description') or ''}"
                kind = "optional" if optional else "required"
                if isinstance(v, str) and v.strip().lower() in ("true", "false"):
                    v = v.strip().lower() == "true"
                if isinstance(v, str) and re.fullmatch(r"-?\d+(\.\d+)?", v.strip()) and len(v) < 12:
                    v = float(v)
                if isinstance(v, bool):
                    if optional and share(split_name(field), words) == 0:
                        note("yes or no guessed for an optional field", f"nothing in the request is about {field}, but it is set to {str(v).lower()}")
                    continue
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    used_numbers.add(abs(float(v)))
                    if v == 0 and 0.0 not in nums:
                        f["zero not in the request"] += 1
                        continue
                    if abs(float(v)) not in nums and not any(x and math.isclose(abs(v), x, rel_tol=1e-3) for x in nums):
                        note("made-up number", f"{field} is {v if isinstance(v, int) else format(v, "g")}, a number that is not in the request")
                        f[f"{kind} value not in the request"] += 1
                        if abs(v) >= 10000 and float(v).is_integer() and re.search(r"(id|number|no|code|phone|zip|account)s?$", field.lower()):
                            say.append((INVENTED, f"{field} is {v:.0f}, a code or address that nobody gave"))
                    continue
                text = str(v)
                used_text += " " + text.lower()
                if EMPTY.match(text.strip()) and text.strip().lower() not in squash:
                    offered = [*map(str, spec.get("enum") or []), *map(str, s.get("enum") or []), str(spec.get("default"))]
                    if text in offered or text and re.search(rf"\b{re.escape(text)}\b", note_about):
                        f["optional value set to its default"] += 1
                        continue
                    note("stand-in value", f"{field} is {text!r}, which looks like a stand-in and not a real value")
                    continue
                clock = re.fullmatch(r"(\d{1,2}):(\d\d)(?::\d\d)?(?: ?[ap]\.?m\.?)?", text.strip().lower())
                if clock and numbers(text) & nums:
                    used_numbers |= numbers(text)
                    continue
                d = read_date(text)
                if d:
                    dates += 1
                    used_numbers |= {float(x) for x in d if x}
                    known = date_known(d, request)
                    if known == "no":
                        note("made-up date", f"{field} is {text}, a date that is not in the request")
                    elif known == "relative":
                        note("date worked out from a word such as tomorrow", f"{field} is {text}, but the request has no such date, and a model may not know today's date")
                    elif known == "year":
                        note("year added to a date", f"{field} is {text}, but the request gives no year")
                    continue
                used_numbers |= numbers(text)
                if re.sub(r"\s+", " ", text.lower()).strip() in squash:
                    part = 1.0
                else:
                    part = share(text, words)
                if PLACE.search(note_about) and "," not in text and "," in note_about:
                    note("place not written as the tool asks", f"{field} is {text!r}, but the tool asks for city and state or country")
                f["lowest share of a value found in the request"] = min(f["lowest share of a value found in the request"], part)
                if part and "@" in text and " " not in text and text.lower() not in low:
                    say.append((INVENTED, f"{field} is {text[:60]!r}, a code or address that nobody gave"))
                if part == 0:
                    if s.get("enum") or spec.get("enum"):
                        if not optional:
                            f["required choice guessed"] += 1
                    note(f"{kind} value not in the request", f"{field} is {text[:60]!r}, and no word of it is in the request")
                    if CODE.match(text.strip()) and not (s.get("enum") or spec.get("enum")) and text.strip().lower() not in note_about.lower():
                        say.append((INVENTED, f"{field} is {text[:60]!r}, a code or address that nobody gave"))
                    if text.lower() in note_about.lower():
                        f["value copied from the tool's own description"] += 1
                elif part < 1:
                    f["values part found in the request"] += 1
                elif re.sub(r"\s+", " ", text.lower()).strip() not in squash and len(tokens(text)) > 2:
                    f["text rewritten"] += 1
    if not f["broken shape"]:
        plain = re.sub(r"\b\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}\b", " ", low)
        spare = {n for n in numbers(re.sub(r"[a-z]+", " ", plain)) if n not in used_numbers and n > 1 and f"{n:g}" not in used_text and str(int(n)) not in used_text}
        for n in sorted(spare)[:3] if len(request) < 600 else []:
            note("number in the request not used", f"the request says {n:g}, but no value in the call does")
    if RELATIVE.search(low) is None and not dates and re.search(r"\b(19|20)\d\d-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b", low):
        f["date in the request not used"] = 1.0
    return [f[n] for n in NAMES], say
