# callguard

An AI agent can send a perfectly formed tool call with a booking number it made up. callguard compares each call with the request and the tools on offer, before it runs, and says what looks wrong.

![Six made-up tool calls, each on a ticket stamped OK, CHECK or BLOCK](demo/screenshot.png)

## Quick start

```sh
uv sync
uv run callguard demo                          # made-up examples, writes demo/index.html
uv run callguard check examples/booking.json
```

```
CHECK  score 0.18
  - phone is '512-555-0142', a code or address that nobody gave
```

The file holds `request`, `tools` (JSON Schema, in the usual styles) and `calls`. The exit code is 0 for ok, 1 for check, 3 for block and 2 for a file it cannot use. From Python:

```python
from callguard.model import check
check(request, [("book_table", {"guests": 4})], tools)   # {"verdict": ..., "score": ..., "reasons": [...]}
```

## How it works

1. **Block:** the tool does not exist, a needed field is missing, a field is unknown, a type is wrong or a value is outside the allowed list.
2. **Trace:** each value is looked for in the request. "Four", "5%", "8 pm" and "May 9th" count as 4, 0.05, 20:00 and 2027-05-09.
3. **Other hints:** a choice the request names but the call leaves out, unused numbers, a tool that acts when nobody asked for it, another tool that fits better.
4. **Check:** the hints are added up with fixed weights. An invented code, phone number or email address is always flagged.

No language model runs. It is plain Python with no packages. The weights are a small logistic fit on 11,894 recorded calls.

## Results

The Berkeley Function Calling Leaderboard publishes what each AI model answered and whether it passed. I fitted on 8 open models and 60% of the tool families. The test is 2,838 calls from 8 other models on the other 40%.

| | Bad calls caught | Good calls flagged | Caught, without Llama | Flagged, without Llama |
|---|---|---|---|---|
| Format check alone | 33.1% | 0.1% | 8.0% | 0.1% |
| Format check, plus "is the value in the request?" | 60.4% | 16.1% | 46.2% | 16.4% |
| **callguard** | **64.5%** | **13.3%** | **51.2%** | **13.6%** |

- **Read the last two columns.** Llama 3.1 70B wrote most numbers as text, which any format check sees, and that lifts every total.
- **The lead over the simple rule is not certain.** With the same share of good calls flagged, callguard catches 68.9% against 60.4%. The likely range of that lead, drawing whole tool families, is -0.1 to 13.7 points.
- **The share of good calls flagged varies a lot by tool**, from 5% to 23% in the same draws. I aimed for 10%.
- **It was scored more than once.** The first run could not read three models' answer format (49.3% caught, 14.1% flagged on the other five). I fixed the reader only, and ran again. The rule for invented codes came later: on practice data it flagged 11 calls, all bad, and it changed no number in the table.
- On the simplest group of questions (one tool, one call) the simple rule caught more: 77.6% against 70.4%, though it flagged 11.1% of good calls against 5.4%.

## Limits

- About half of the wrong calls get through. If the request names two restaurants and the call picks the wrong one, callguard sees nothing.
- It sees only the text you pass as the request. If a value came from an earlier turn or a tool result, include that text, or it will be flagged.
- The benchmark's marks can be argued with. It fails "Tel Aviv, Israel" where it expected "Tel Aviv, IL".
- Answers with no call, and calls the reader or the benchmark could not read, are left out.
- English only. "San Francisco" for "SF" and "17:00" for "5 in the afternoon" are not recognised.
- The recorded models are from March 2025. Newer ones make other mistakes.

## Data

Berkeley Function Calling Leaderboard questions and recorded results, both Apache 2.0. None of it is in this repo; `scripts/fetch.py` downloads it. See [DATA_LICENSES.md](DATA_LICENSES.md). To repeat the measurements: `uv run python scripts/fetch.py`, then `scripts/fit.py`, `scripts/final.py --without-codes` and `scripts/final.py`.

MIT licence for the code.
