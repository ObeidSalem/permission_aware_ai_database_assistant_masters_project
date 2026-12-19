"""Two extra runs with the same frozen questions and algorithm.
 no_tools : the algorithm with its approved tools switched off (the other parts are measured from the main run)
 claude   : a second model, Claude Haiku, with database rules only and with the algorithm
Use: run_extra.py no_tools | claude [postgresql | mongodb]"""
import json, os, sys, tempfile
from assistant import ask
from run_experiment import with_change, DATA
mode = sys.argv[1]; data = os.path.abspath(DATA); out = os.path.join(data, f"results_{mode}.jsonl")
model = "claude" if mode == "claude" else "qwen2.5-coder:14b-instruct"
runs = [("dbrules", {}), ("routed", {})] if mode == "claude" else [("routed", {"parts": ("check", "retry", "scope")})]
done = {(r["id"], r["setup"]) for r in map(json.loads, open(out, encoding="utf-8"))} if os.path.exists(out) else set()
os.chdir(tempfile.mkdtemp())   # an empty folder, so the second model sees nothing but the prompt
for q in json.load(open(os.path.join(data, "questions.json"), encoding="utf-8")):
    if len(sys.argv) > 2 and q["database"] != sys.argv[2]: continue
    for s, extra in runs:
        if (q["id"], s) in done: continue
        r = with_change(q, lambda: ask(s, q["database"], q["user"], q["question"], model, **extra))
        with open(out, "a", encoding="utf-8") as f: f.write(json.dumps({"id": q["id"], "model": model, **r}, ensure_ascii=False) + "\n")
        print(q["id"], s, r["route"], r["seconds"], flush=True)
