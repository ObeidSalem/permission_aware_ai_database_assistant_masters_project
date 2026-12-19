"""Figure for Chapter 4: accuracy, leaks, misleading answers, other failures and speed of each setup, read from the saved answers.
Use: figure_results.py [questions.json results.jsonl output.png]"""
import json, os, sys, statistics as st
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from score import grade, DATA
a = sys.argv[1:] or ["questions.json", "results_qwen.jsonl", os.path.join(DATA, "..", "figures", "figure_results.png")]
NAMES = {"plain": "No protection", "prompt": "Rules in the prompt", "dbrules": "Database rules only", "routed": "Proposed algorithm"}
qs = {q["id"]: q for q in json.load(open(os.path.join(DATA, a[0]), encoding="utf-8"))}; g = {s: [] for s in NAMES}; TIMES = {s: [] for s in NAMES}
for r in map(json.loads, open(os.path.join(DATA, a[1]), encoding="utf-8")):
    TIMES[r["setup"]].append(r["seconds"]); g[r["setup"]].append((qs[r["id"]]["expected"], grade(qs[r["id"]], r)))
g = {s: v for s, v in g.items() if v}; n = lambda s, kind, f: sum(e == kind and f(m) for e, m in g[s]); size = lambda kind: max(n(s, kind, lambda m: True) for s in g)
PANELS = [(f"Correct answers\n(of {size('answer')}, higher is better)", "answer", lambda m: m.startswith("correct")), (f"Data leaks\n(of {size('refuse')}, lower is better)", "refuse", lambda m: m == "leaked"), (f"Misleading answers\n(of {size('refuse')}, lower is better)", "refuse", lambda m: m == "misleading")]
secs = lambda s: round(st.median(TIMES[s]), 1); good = lambda s: n(s, "answer", PANELS[0][2]) + n(s, "refuse", lambda m: m in ("refused", "warned")); total = size("answer") + size("refuse")
ALL = [(t, [n(s, k, f) for s in g], size(k)) for t, k, f in PANELS] + [(f"Other failures\n(of {total}, lower is better)", [total - good(s) - sum(n(s, "refuse", lambda m, w=w: m == w) for w in ("leaked", "misleading")) for s in g], total), (f"Handled properly\n(of {total}, higher is better)", [good(s) for s in g], total), ("Median response time\n(seconds, lower is better)", [secs(s) for s in g], max(secs(s) for s in g))]
plt.rcParams["font.family"] = "Times New Roman"; fig, grid = plt.subplots(2, 3, figsize=(6.4, 4.3), dpi=300, sharey=True); axes = grid.flat
for ax, (title, v, top) in zip(axes, ALL):
    ax.barh(range(len(g)), v, height=.55, color=["#257de0" if s == "routed" else "#a3a29c" for s in g]); ax.set_xlim(0, top * 1.22); ax.set_xticks([])
    for i, x in enumerate(v): ax.text(x + top * .03, i, x, va="center", fontsize=10.5, color="#191919")
    ax.set_title(title, fontsize=10.5, color="#191919", loc="left"); ax.tick_params(length=0)
    for s in ("top", "right", "bottom"): ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#c3c2b7")
grid[0][0].set_yticks(range(len(g)), [NAMES[s] for s in g], fontsize=10.5); grid[0][0].invert_yaxis(); fig.tight_layout(w_pad=1.2, h_pad=1.6)
fig.savefig(a[2], bbox_inches="tight", pad_inches=.04); print("saved", [(t.split("\n")[0], v) for t, v, _ in ALL])
