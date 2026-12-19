"""Record a fingerprint of every file that decides the results. Use: freeze.py save | freeze.py check"""
import datetime, hashlib, json, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); F = os.path.join(ROOT, "data", "frozen.json")
FILES = ["code/assistant.py", "code/scope_check.py", "code/run_experiment.py", "code/score.py", "code/load_northwind.py", "code/load_chinook.py", "data/questions.json"]
now = {f: hashlib.sha256(open(os.path.join(ROOT, f), "rb").read()).hexdigest() for f in FILES}
if sys.argv[1] == "save":
    if os.path.exists(F): sys.exit("already frozen")
    json.dump({"frozen_at": datetime.datetime.now().isoformat(timespec="seconds"), "files": now}, open(F, "w"), indent=1); print("frozen", len(now), "files")
else:
    old = json.load(open(F))["files"]; print("changed since freeze:", [f for f in FILES if old[f] != now[f]] or "nothing")
