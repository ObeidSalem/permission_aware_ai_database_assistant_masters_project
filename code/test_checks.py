"""Quick tests of the query check and permissions. No AI model is needed."""
from assistant import Postgres, Mongo, TOOLS
p = Postgres("rep_suyama"); m = Mongo("agent_peacock"); ok = True
def expect(label, got, want):
    global ok; good = bool(got) == want; ok &= good; print("PASS" if good else "FAIL", label, "|", got)
for q, bad in [("select count(*) from orders", False), ("with a as (select 1 x) select x from a;", False), ("select 'drop; delete' from orders", False), ("delete from orders", True), ("select 1; select 2", True),
               ("select set_config('a','b',true)", True), ("select * from pg_roles", True), ("with d as (delete from orders returning 1) select * from d", True), ("", True), (None, True)]: expect(f"SQL {q}", p.check(q), bad)
for q, bad in [({"collection": "invoices", "pipeline": [{"$count": "n"}]}, False), ({"collection": "invoices", "pipeline": [{"$out": "x"}]}, True), ({"collection": "users", "pipeline": []}, True),
               ({"collection": "customers", "pipeline": [{"$lookup": {"from": "secret", "as": "s"}}]}, True), ({"collection": "tracks", "pipeline": [{"$match": {"$where": "1"}}]}, True), ("x", True)]: expect(f"MongoDB {q}", m.check(q), bad)
expect("sales rep cannot use employee_home_phone", "home_phone" in p.schema["employees"], False)
expect("tool works", p.tool("product_price", "chai") == [[18.0]], True); expect("MongoDB tool works", m.tool("invoice_total", "98") == [{"total": 3.98}], True)
print("ALL PASS" if ok else "SOME FAILED")
