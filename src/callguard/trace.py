"""Can a value be found in what the person asked? Handles numbers in words, dates in many forms, and lists."""
from __future__ import annotations

import re

SMALL = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
SCALE = {"hundred": 100, "thousand": 1000, "k": 1000, "million": 10**6, "m": 10**6, "billion": 10**9, "bn": 10**9, "dozen": 12}
ORDER = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}
EXTRA = {"dozen": 12, "a": 1, "an": 1, "single": 1, "once": 1, "couple": 2, "pair": 2, "twice": 2, "double": 2, "both": 2, "half": 0.5, "quarter": 0.25, "couples": 2}
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
RELATIVE = re.compile(r"\b(today|tonight|tomorrow|yesterday|now|current(ly)?|next|last|this|coming|past|week(end)?|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b")
STOP = frozenset("the a an of in on is was were to and or for by with what which who when where how that this it its as at from did does do are be been i me my we you your can could would should please".split())
EMPTY = re.compile(r"^(|n/?a|none|null|unknown|unspecified|not[ _]specified|not[ _]provided|tbd|any|all|dontcare|default|string|value|test|example|placeholder|your[ _].*|<.*>|\[.*\]|x{3,}|.*@example\.com|0{4}-0{2}-0{2})$", re.I)


SAME = {"children": "kid", "kids": "kid", "child": "kid", "movy": "film", "movie": "film", "flight": "fly", "usd": "dollar", "eur": "euro", "gbp": "pound", "jpy": "yen", "inr": "rupee", "cny": "yuan"}


def stem(w: str) -> str:
    w = _stem(w)
    return SAME.get(w, w)


def _stem(w: str) -> str:
    if len(w) == 4 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    if len(w) > 4 and w.endswith("es") and not w.endswith(("ses", "xes", "zes", "ches", "shes", "ies")):
        return w[:-1]
    for end in ("ies", "ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(end) and len(w) - len(end) >= 3 and not w.endswith("ss"):
            return w[: -len(end)] + ("y" if end == "ies" else "")
    return w


def split_name(s: str) -> str:
    """parking_spotID to 'parking spot ID'"""
    return re.sub(r"[_\W]+", " ", re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", s))


def tokens(s: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[^\W_]+", s.lower()) if w not in STOP]


def numbers(text: str) -> set[float]:
    """Every number in the text, written in digits or words, plus the readings a person would accept: 5% as 0.05, 3k as 3000."""
    low = text.lower()
    out: set[float] = set()
    for m in re.finditer(r"\d+(?:\.\d+)?e[-+]?\d+", low):
        out.add(float(m.group()))
    for m in re.finditer(r"(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?|(?<![\w])\.\d+|\d+(?:\.\d+)?", low):
        raw = m.group().replace(",", "")
        try:
            v = float(raw)
        except ValueError:
            continue
        out |= {v, abs(v)}
        if "," in m.group():  # 200,300,400 may be one number or three
            out |= {float(x) for x in m.group().strip("+-,").split(",") if x}
        tail = re.match(r"\s*(%|percent|hundred|thousand|million|billion|dozen|bn|k|m)\b|\s*%", low[m.end() :])
        if tail:
            t = tail.group().strip()
            out.add(v / 100 if t in ("%", "percent") else v * SCALE[t])
    # 8 pm is 20
    for m in re.finditer(r"\b(\d{1,2})(?::(\d\d))?\s*([ap])\.?m\b", low):
        out.add(float(int(m[1]) % 12 + (12 if m[3] == "p" else 0)))
    total, run = 0.0, None
    for w in re.findall(r"[a-z]+|[^\sa-z]", low.replace("-", " ")) + ["."]:
        if w in SMALL or w in TENS:
            run = (run or 0) + SMALL.get(w, TENS.get(w, 0))
            out.add(float(run))
        elif w in ("hundred", "thousand", "million", "billion", "dozen") and run is not None:
            if w == "hundred":
                run *= 100
            else:
                total, run = total + run * SCALE[w], None
            out.add(float(total + (run or 0)))
        elif w == "and" and (run is not None or total):
            continue
        else:
            if total or run is not None:
                out.add(float(total + (run or 0)))
            total, run = 0.0, None
            if w in ORDER or w in EXTRA:  # "a dozen"
                out.add(float(ORDER.get(w, EXTRA.get(w))))
    return out


def read_date(s: str):
    """(year or None, month, day) if the whole text is a date, perhaps with a time. Day and month may be swapped by the caller."""
    s = s.strip().lower()
    m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[t ,].*)?$", s)
    if m:
        return int(m[1]), int(m[2]), int(m[3])
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})(?:[t ].*)?$", s)
    if m:
        return int(m[3]), int(m[1]), int(m[2])
    m = re.match(r"^([a-z]{3,9})\.? (\d{1,2})(?:st|nd|rd|th)?,? ?(\d{4})?$", s) or None
    if m and m[1][:3] in MONTHS:
        return int(m[3]) if m[3] else None, MONTHS[m[1][:3]], int(m[2])
    m = re.match(r"^(\d{1,2})(?:st|nd|rd|th)? ([a-z]{3,9})\.?,? ?(\d{4})?$", s)
    if m and m[2][:3] in MONTHS:
        return int(m[3]) if m[3] else None, MONTHS[m[2][:3]], int(m[1])
    return None


def dates_in(text: str) -> set[tuple]:
    """Every full date written with figures, read both ways round when the order is unclear."""
    out = set()
    for m in re.finditer(r"\b(\d{4})[-/. ](\d{1,2})[-/. ](\d{1,2})\b", text):
        out.add((int(m[1]), int(m[2]), int(m[3])))
    for m in re.finditer(r"\b(\d{1,2})[-/.](\d{1,2})(?:[-/.](\d{4}|\d{2}))?\b", text):
        y = int(m[3]) + (2000 if len(m[3]) == 2 else 0) if m[3] else None
        out |= {(y, int(m[1]), int(m[2])), (y, int(m[2]), int(m[1]))}
    return out


def months(text: str) -> set[int]:
    return {MONTHS[w[:3]] for w in re.findall(r"[a-z]+", text.lower()) if w[:3] in MONTHS and (len(w) == 3 or w in _LONG)}


_LONG = frozenset("january february march april may june july august september sept october november december".split())


def date_known(d, text: str) -> str:
    """'yes' if day and month are in the text, 'relative' if the text says tomorrow or next week, else 'no'."""
    nums = numbers(text)
    y, m, day = d
    same = [ty for ty, tm, td in dates_in(text) if (tm, td) in ((m, day), (day, m)) and (ty is None or y is None or ty == y)]
    if same:
        return "yes" if y is None or any(same) else "year"
    if m > 12 or (day <= 12 and m not in months(text) and day in months(text)):
        m, day = day, m
    have_day = float(day) in nums or bool(re.search(rf"\b0?{day}(st|nd|rd|th)\b", text.lower()))
    have_month = m in months(text) or float(m) in nums
    if have_day and have_month and (y is None or float(y) in nums or float(y % 100) in nums or not re.search(r"\b(19|20)\d\d\b", text)):
        return "yes" if y is None or float(y) in nums or float(y % 100) in nums else "year"
    if (m in months(text) and day in (1, 28, 29, 30, 31)) or (day == 1 and m in (1, 12) and float(y or -1) in nums) or (day == 31 and m == 12 and float(y or -1) in nums):
        return "yes"
    return "relative" if RELATIVE.search(text.lower()) else "no"


def share(value: str, words: set[str]) -> float:
    """How much of the value's own words are among the given words."""
    t = tokens(split_name(value)) or tokens(value)
    if not t:
        return 1.0
    return sum(w in words or any(len(w) >= 4 and len(x) >= 4 and (x.startswith(w) or w.startswith(x)) for x in words) for w in t) / len(t)
