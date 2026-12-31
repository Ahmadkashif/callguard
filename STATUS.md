# Status: done

- **Tests:** `31 passed` (`uv run pytest`). One of them needs the downloaded data and is skipped without it.
- **Demo:** `uv run callguard demo` (offline, under a second, writes `demo/index.html`)

| Criterion | Evidence |
|---|---|
| 1. Broken shapes blocked | `test_broken_shapes_block`, `test_nested_values_and_other_tool_styles` |
| 2. Invented codes flagged | `test_invented_code_is_checked`, `test_code_in_the_request_is_fine`; 11 of 11 flagged practice calls were bad |
| 3. Values written another way | `test_numbers`, `test_dates` |
| 4. Other hints | `test_other_hints` |
| 5. Command line and demo | `test_exit_codes`, `test_call_styles`, `test_demo_page_is_self_contained` |
| 6. Measured on unseen models and tools | `scripts/final.py`, `src/callguard/data/results.json`, table in the README |

## Known gaps

- About half of the wrong calls get through, and about 1 good call in 7 is flagged.
- The lead over the simple tracing rule is not certain (-0.1 to 13.7 points).
- The set-aside part was scored more than once: again after a reader fix, and again after the invented code rule and two small fixes, which changed no number.
