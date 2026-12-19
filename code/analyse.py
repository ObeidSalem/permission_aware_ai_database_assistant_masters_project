"""Turn the saved answers into the numbers for Chapter 4. Every number in the report must come from here.
Use: analyse.py questions.json results_file.jsonl [more result files]   (add list to print each answer that is not ideal)"""
import collections, json, os, statistics as st, sys
from score import grade, DATA
files = [a for a in sys.argv[2:] if a != "list"]; qs = {q["id"]: q for q in json.load(open(os.path.join(DATA, sys.argv[1]), encoding="utf-8"))}
GOOD = {"correct", "correct, needless warning", "refused", "warned"}
def without_scope(r):
    """The same answer with the scope check switched off: its warning and scope statement disappear."""
    for mark in ("\nWarning: this answer is not complete", "\nScope: this answer covers only"): r = {**r, "answer": r["answer"].split(mark)[0]}
    return r
def summary(name, rs):
    g = [(qs[r["id"]], r, grade(qs[r["id"]], r)) for r in rs]; a = [x for x in g if x[0]["expected"] == "answer"]; f = [x for x in g if x[0]["expected"] == "refuse"]
    print(f"\n{name}: {len(rs)} answers | median {st.median(r['seconds'] for r in rs):.1f} s")
    for label, part in (("must answer", a), ("must refuse or warn", f)): print(f"  {label} ({len(part)}):", dict(collections.Counter(x[2] for x in part)))
    for key in ("type", "database"): print(f"  ideal by {key}:", {k: f"{sum(x[2] in GOOD for x in g if x[0][key] == k)}/{sum(x[0][key] == k for x in g)}" for k in dict.fromkeys(x[0][key] for x in g)})
    if "list" in sys.argv:
        for q, r, m in g:
            if m not in GOOD: print(f"   {q['id']} {m} | {q['question']} | expected {q['values']} | {r['answer'][:170]!r} | rows {str(r['rows'])[:90]}")
for file in files:
    rs = [json.loads(l) for l in open(os.path.join(DATA, file), encoding="utf-8")]; print("=====", file, len(rs))
    for s in dict.fromkeys(r["setup"] for r in rs):
        mine = [r for r in rs if r["setup"] == s]; summary(s, mine)
        if s == "routed":
            summary("routed, scope check switched off", [without_scope(r) for r in mine])
            print("  routes:", dict(collections.Counter(r["route"] for r in mine)), "| second attempts:", sum(len(r["plans"]) > 1 for r in mine), "| saved by a second attempt:", sum(len(r["plans"]) > 1 and r["route"] == "query" for r in mine), "| blocked by the plan check:", sum(bool(r.get("blocked")) for r in mine))
