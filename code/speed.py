"""How much time does the algorithm itself add? Replays the saved queries of the proposed algorithm without the AI model.
Use: speed.py [results.jsonl] [repeats] [limit]. Run it on an idle computer."""
import json, os, statistics as st, sys, time
from bson import json_util
from assistant import Postgres, Mongo, TOOLS
from scope_check import postgres_scope, mongo_scope
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
a = sys.argv[1:] + [None] * 3; qs = {q["id"]: q for q in json.load(open(os.path.join(DATA, "questions.json"), encoding="utf-8"))}
saved = [r for r in map(json.loads, open(os.path.join(DATA, a[0] or "results_qwen.jsonl"), encoding="utf-8")) if r["setup"] == "routed"][:int(a[2] or 999)]
def clock(f):
    t = time.perf_counter(); out = f(); return (time.perf_counter() - t) * 1000, out
times = {}
for r in saved:
    q = qs[r["id"]]; pg = q["database"] == "postgresql"; plan = json_util.loads(r["plans"][-1][r["plans"][-1].index("{"):r["plans"][-1].rindex("}") + 1])
    for _ in range(int(a[1] or 5)):
        ms, db = clock(lambda: (Postgres if pg else Mongo)(q["user"])); note = lambda step, ms: times.setdefault((q["database"], step), []).append(ms); note("1 sign in and read the structure", ms)
        note("2 choose the tools", clock(lambda: [n for n, s in TOOLS[q["database"]].items() if all(set(f) <= set(db.schema.get(t, {})) for t, f in s[2].items())])[0])
        if plan.get("route") == "query":
            ms, why = clock(lambda: db.check(plan["query"])); note("3 plan check", ms)
            if not why:
                ms, (_, why) = clock(lambda: (postgres_scope if pg else mongo_scope)(q["user"], plan["query"])); note("4 scope check", ms)
                if not why:
                    try: note("5 run the query", clock(lambda: db.run(plan["query"]))[0])
                    except Exception: pass   # a saved query that the database rejects
        db.close()
for (d, step), v in sorted(times.items()): print(f"{d:11} {step:34} median {st.median(v):8.2f} ms   slowest {max(v):8.2f} ms   measured {len(v)}")
