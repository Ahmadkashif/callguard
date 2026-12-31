# callguard: spec

**For:** a developer whose AI agent calls tools (bookings, payments, look-ups) and who wants a cheap check before each call runs.

**Done when:**
1. A call with an unknown tool, a missing or unknown field, a wrong type or a value outside the allowed list is blocked, with the reason.
2. A phone number, booking number or email address that is not in the request is flagged.
3. Values written another way (number words, percentages, dates, 8 pm) count as given.
4. It also hints at a choice the request names but the call leaves out, and at a tool that acts when nobody asked for that act.
5. `callguard check` reads a JSON file, prints a verdict and reasons, and uses the exit code. `callguard demo` works offline.
6. It is measured on recorded calls from models and tools not used to build it, against a format check and a simple tracing rule.

**Out of scope:** running or repairing calls, judging the answer after a call, reading earlier turns or tool results as sources, languages other than English.
