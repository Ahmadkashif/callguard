"""The demo page: each call is a paper ticket, stamped by the inspector."""
from html import escape
import json

CSS = """
*{box-sizing:border-box}body{margin:0;background:#20443c;color:#f6efdc;font:17px/1.55 Rockwell,'Roboto Slab','Bitstream Charter',Georgia,serif}
main{max-width:980px;margin:auto;padding:40px 20px 70px}h1{font-size:clamp(34px,7vw,60px);line-height:1.05;margin:0 0 14px}h2{font-size:26px;margin:52px 0 8px}
p{max-width:66ch}.lede{font-size:20px}.tickets{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:24px;margin-top:22px}
.t{background:#f3e6c4;color:#2a2418;padding:20px 24px 18px;position:relative;-webkit-mask:radial-gradient(circle at 0 50%,#0000 11px,#000 12px) left/51% 100% no-repeat,radial-gradient(circle at 100% 50%,#0000 11px,#000 12px) right/51% 100% no-repeat;mask:radial-gradient(circle at 0 50%,#0000 11px,#000 12px) left/51% 100% no-repeat,radial-gradient(circle at 100% 50%,#0000 11px,#000 12px) right/51% 100% no-repeat}
.t h3{margin:0 96px 10px 0;font-size:19px;line-height:1.25}.t p{margin:0 0 10px}.stamp{position:absolute;right:18px;top:16px;border:3px solid;border-radius:5px;padding:1px 9px;font-weight:700;letter-spacing:.06em;transform:rotate(5deg)}
.ok .stamp{color:#1f6b3c}.check .stamp{color:#9a5200}.block .stamp{color:#a8201a}
code{display:block;font:14px/1.5 ui-monospace,Menlo,Consolas,monospace;border-top:2px dashed #b9a676;border-bottom:2px dashed #b9a676;padding:10px 0;margin:0 0 10px;overflow-wrap:anywhere}
.t ul{margin:0;padding-left:20px;font-size:16px}table{border-collapse:collapse;width:100%;margin:16px 0;font-variant-numeric:tabular-nums}
th,td{text-align:right;padding:9px 8px;border-bottom:1px solid #5b7c72;vertical-align:top}th:first-child,td:first-child{text-align:left}th{font-weight:600;color:#cfdccf}tr.us td{color:#ffd77a;font-weight:700}
.small{font-size:15px;color:#d5dfd2}
"""


def pc(x: float) -> str:
    return f"{100 * x:.0f}%"


def page(d: dict, results: list[dict], m: dict) -> str:
    tickets = []
    for c, r in zip(d["cases"], results):
        name, args = c["calls"][0]
        call = f"{name}({', '.join(f'{k}={json.dumps(v)}' for k, v in args.items())})"
        why = "".join(f"<li>{escape(x)}</li>" for x in r["reasons"][:3]) or "<li>nothing to report</li>"
        tickets.append(f'<article class="t {r["verdict"]}"><h3>{escape(c["title"])}</h3><span class="stamp">{r["verdict"].upper()}</span><p>“{escape(c["request"])}”</p><code>{escape(call)}</code><ul>{why}</ul></article>')
    a, w, g = m["all"], m["without_llama"], m["ranges"]
    rows = "".join(
        f'<tr{" class=us" if k == "callguard" else ""}><td>{t}</td><td>{pc(a[k][0])}</td><td>{pc(a[k][1])}</td><td>{pc(w[k][0])}</td><td>{pc(w[k][1])}</td></tr>'
        for k, t in (("shape", "Format check alone"), ("simple", "Format check, plus “is the value in the request?”"), ("callguard", "callguard")))
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>callguard: tool calls, inspected</title><style>{CSS}</style><main>
<h1>Tool calls, inspected before they run</h1>
<p class="lede">An AI agent can send a perfectly formed call with a booking number it made up. callguard compares each call with what the person asked and with the tools on offer, and says what looks wrong.</p>
<h2>Six made-up calls</h2><p>The last one shows a mistake it does not see: both names are in the request, so the wrong one passes.</p><div class="tickets">{''.join(tickets)}</div>
<h2>How many bad calls does it catch?</h2>
<p>Measured on {a['bad'] + a['good']:,} recorded calls from {m['models']} AI models, on tools never used while building it. A public benchmark had marked {a['bad']} of them wrong.</p>
<table><tr><th></th><th>Bad calls caught</th><th>Good calls flagged</th><th>Caught, one model left out</th><th>Flagged, one model left out</th></tr>{rows}</table>
<p>One model, Llama 3.1 70B, wrote most numbers as text, and any format check sees that. The last two columns leave it out, and they are the fairer picture.</p>
<p>The lead over the simple rule is not certain. When both flag the same share of good calls, callguard catches {pc(a['same_alarms'][0])} against {pc(a['simple'][0])}, and the likely range for that lead runs from {100 * g['lead_same_alarms'][0]:.1f} to {100 * g['lead_same_alarms'][1]:.1f} points.</p>
<p class="small">No language model runs here. The checks are plain code, and their weights were fitted on calls from 8 other models. Many of the benchmark's marks can be argued with: it fails “Tel Aviv, Israel” where it expected “Tel Aviv, IL”. Recorded calls: Berkeley Function Calling Leaderboard, Apache 2.0.</p>
</main></html>"""
