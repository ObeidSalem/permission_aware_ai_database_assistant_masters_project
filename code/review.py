"""Everything a reviewer needs, in one program. It is started by Docker (see README.md).
 all: load the data, run the security tests and open the demo | load | test | demo"""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); step = sys.argv[1] if len(sys.argv) > 1 else "all"
def load():
    import psycopg, pymongo, load_northwind, load_chinook
    load_northwind.BASE[0] = os.environ.get("PSQL", load_northwind.PSQL)
    for _ in range(60):
        try: psycopg.connect("host=127.0.0.1 port=5544 dbname=postgres user=project_admin", connect_timeout=3).close(); pymongo.MongoClient("127.0.0.1", 27544, directConnection=True, serverSelectionTimeoutMS=2000).admin.command("hello"); break
        except Exception: time.sleep(1)
    print("== Loading Northwind into PostgreSQL", flush=True); load_northwind.main(); print("== Loading Chinook into MongoDB", flush=True); load_chinook.main()
def test():
    ok = True
    for f, what in (("test_checks.py", "Query checks"), ("test_scope.py", "Scope check against 216 queries"), ("hijack_test.py", "AI model controlled by an attacker"), ("spy_attack.py", "Spying through the warning")):
        print(f"\n== {what} ({f})", flush=True); ok &= subprocess.run([sys.executable, "-B", os.path.join(HERE, f)]).returncode == 0
    print("\nAll four test programs ran." if ok else "\nA test program stopped with an error.", flush=True)
if step in ("all", "load"): load()
if step in ("all", "test"): test()
if step in ("all", "demo"): subprocess.run([sys.executable, "-B", os.path.join(HERE, "demo.py")])
