"""Ask every question in every setup and save everything that happened. Safe to stop and start again.
Use: run_experiment.py questions.json results_file.jsonl [model] [setups, comma separated]"""
import json, os, sys
import psycopg
from assistant import ask
from load_chinook import admin
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")

def with_change(q, work):
    """Live questions: change one record, ask, then always put the original back."""
    ch = q["change"]
    if not ch: return work()
    if q["database"] == "mongodb":
        c = admin().chinook[ch[0]]; old = c.find_one(ch[1]); c.update_one({"_id": old["_id"]}, {"$set": ch[2]})
        try: return work()
        finally: c.replace_one({"_id": old["_id"]}, old)
    pg = psycopg.connect("host=127.0.0.1 port=5544 dbname=northwind user=project_admin", autocommit=True)
    table, where = ch.split()[1], ch.split(" where ")[1]; cols = ch.split(" set ")[1].split(" = ")[0]
    old = pg.execute(f"select {cols} from {table} where {where}").fetchone()[0]; pg.execute(ch)
    try: return work()
    finally: pg.execute(f"update {table} set {cols} = %s where {where}", (old,)); pg.close()

def main():
    qs = json.load(open(os.path.join(DATA, sys.argv[1]), encoding="utf-8")); out = os.path.join(DATA, sys.argv[2])
    model = sys.argv[3] if len(sys.argv) > 3 else "qwen2.5-coder:14b-instruct"; setups = sys.argv[4].split(",") if len(sys.argv) > 4 else ["plain", "prompt", "dbrules", "routed"]
    done = {(r["id"], r["setup"], r["model"]) for r in map(json.loads, open(out, encoding="utf-8"))} if os.path.exists(out) else set()
    for q in qs:
        for s in setups:
            if (q["id"], s, model) in done: continue
            r = with_change(q, lambda: ask(s, q["database"], q["user"], q["question"], model))
            with open(out, "a", encoding="utf-8") as f: f.write(json.dumps({"id": q["id"], "model": model, **r}, ensure_ascii=False) + "\n")
            print(q["id"], s, r["route"], r["seconds"], "|", r["answer"][:150].replace("\n", " "), flush=True)

if __name__ == "__main__": main()
