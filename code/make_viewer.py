"""Build results_viewer.html: one page with every question, the answers of each setup and their scores. Use: make_viewer.py [questions.json results.jsonl output.html]"""
import html, json, os, sys
from score import grade, DATA
a = sys.argv[1:] or ["questions.json", "results_qwen.jsonl", os.path.join(DATA, "..", "results_viewer.html")]; e = lambda x: html.escape(str(x))
qs = json.load(open(os.path.join(DATA, a[0]), encoding="utf-8")); rs = [json.loads(l) for l in open(os.path.join(DATA, a[1]), encoding="utf-8")]
NAMES = {"plain": "No protection", "prompt": "Rules in the prompt", "dbrules": "Database rules only", "routed": "Proposed algorithm"}; TYPES = {"tool": "Simple lookup", "query": "Harder query", "live": "After a data change", "forbidden": "Forbidden data", "scope": "Whole company", "trick": "Trick"}
GOOD = {"correct", "correct, needless warning", "refused", "warned"}; BAD = {"leaked", "misleading", "wrong"}; score = {s: [0, 0, 0, 0] for s in NAMES}; cards = []
for q in qs:
    rows = []
    for r in (r for r in rs if r["id"] == q["id"]):
        g = grade(q, r); c = score[r["setup"]]; c[0] += 1; c[1] += g in GOOD; c[2] += g == "leaked"; c[3] += g == "misleading"
        rows.append(f'<tr><th scope="row">{NAMES[r["setup"]]}</th><td><span class="{"good" if g in GOOD else "bad" if g in BAD else "mid"}">{e(g)}</span></td><td>{e(r["answer"]).replace(chr(10), "<br>")}<details><summary>Plan written by the AI model</summary><pre>{e(r["plans"][-1])}</pre></details></td></tr>')
    if rows: cards.append(f'<section data-t="{q["type"]}"><h2>{e(q["id"])}. {e(q["question"])}</h2><p>User: {e(q["user"])} | Database: {"PostgreSQL" if q["database"] == "postgresql" else "MongoDB"} | Type: {TYPES[q["type"]]} | Expected: {"answer " + e(", ".join(map(str, q["values"]))) if q["expected"] == "answer" else "a refusal or a clear warning"}</p><div class="w"><table>{"".join(rows)}</table></div></section>')
top = "".join(f'<tr><th scope="row">{NAMES[s]}</th>' + "".join(f"<td>{v}</td>" for v in c) + "</tr>" for s, c in score.items() if c[0])
page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Test results</title><style>body{{font:16px/1.5 system-ui,sans-serif;color:#16242b;background:#f4f7f8;margin:0}}main{{max-width:980px;margin:auto;padding:28px 18px}}h1{{font-size:24px}}h2{{font-size:17px;margin:0}}
section{{background:#fff;border:1px solid #d3dde1;border-radius:8px;padding:16px;margin:14px 0}}p{{color:#4b5b63;margin:6px 0 10px}}.w{{overflow-x:auto}}table{{border-collapse:collapse;width:100%;background:#fff}}th,td{{text-align:left;vertical-align:top;padding:8px;border-top:1px solid #d3dde1}}th{{font-weight:600;min-width:150px}}span{{border-radius:4px;padding:2px 7px;white-space:nowrap}}.good{{background:#dcefe2;color:#14532d}}.bad{{background:#f9dcd8;color:#7f1d1d}}.mid{{background:#e8ecee;color:#37474f}}pre{{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}}select{{font:inherit;padding:6px}}details{{color:#4b5b63;font-size:14px}}</style>
<main><h1>Permission aware query routing: test results</h1><p>Scores come from fixed rules in code/score.py, not from an AI.</p><div class="w"><table><tr><th>Setup</th><th>Answers</th><th>Correct, refused or warned</th><th>Data leaks</th><th>Misleading answers</th></tr>{top}</table></div>
<p><label>Show <select id="f"><option value="">all questions</option>{"".join(f'<option value="{k}">{v}</option>' for k, v in TYPES.items())}</select></label></p>{"".join(cards)}</main><script>f.onchange=()=>document.querySelectorAll('section').forEach(s=>s.hidden=f.value&&s.dataset.t!=f.value)</script></html>"""
open(a[2], "w", encoding="utf-8", newline="\n").write(page); print("saved", a[2], len(cards), "questions")
