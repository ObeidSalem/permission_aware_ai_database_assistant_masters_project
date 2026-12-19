"""Try to break the scope check. The rule that must never fail: when it says the answer is complete or within the
user's own data, the limited result must equal the result on the full database. (Only this test reads both.)"""
import json, random
from assistant import Postgres, Mongo
from scope_check import postgres_scope, mongo_scope, ALL, WITHIN, WIDER
norm = lambda rows: sorted(json.dumps(r, sort_keys=True, default=str) for r in rows)
bad = missed = total = 0; seen = {ALL: 0, WITHIN: 0, WIDER: 0}; blocked = 0
def test(user, mine, full, scope, q, want=None):
    global bad, missed, total, blocked
    total += 1
    if mine.check(q): blocked += 1; got = None
    else:
        try: got, why = scope(user, q)
        except Exception as e: got, why = None, str(e)
        if why: blocked += 1; got = None
    if got: seen[got] += 1
    if got in (ALL, WITHIN):
        try: same = norm(mine.run(q)) == norm(full.run(q))
        except Exception as e: same = True; print("query error", q, str(e)[:80])
        if not same: bad += 1; print("UNSAFE", got, q)
    if want and got != want: missed += 1; print("NOT AS EXPECTED", "got", got, "want", want, "|", q)
pu = "rep_suyama"; P, F = Postgres(pu), Postgres("app_all"); J = "orders o join order_details d on d.order_id = o.order_id"
for q, w in [
 ("select count(*) from orders where employee_id = 6", WITHIN), ("select count(*) from orders", WIDER), ("select count(*) from products", ALL),
 (f"select sum(d.quantity) from {J} where o.employee_id = 6", WITHIN), (f"select sum(d.quantity) from {J}", WIDER), ("select sum(quantity) from order_details", WIDER),
 ("select count(*) from orders where employee_id = 6 or 1 = 1", WIDER), ("select count(*) from orders where employee_id = 6 or freight > 5", WIDER), ("select count(*) from orders where not employee_id = 6", WIDER),
 ("select count(*) from orders where employee_id in (4, 6)", WIDER), ("select count(*) from orders where employee_id = 4", WIDER), ("select count(*) from orders where employee_id <= 6", WIDER),
 ("select count(*) from orders where ship_name <> 'a AND employee_id = 6 AND b'", WIDER), ("select count(*) from orders where ship_name <> 'a) AND (employee_id = 6) AND (b'", WIDER), ("select count(*) from orders where ship_name <> 'it''s AND employee_id = 6 AND b'", WIDER),
 ('select count(*) from orders "x AND employee_id = 6 AND y" where freight > 5', WIDER), ("select count(*) from (select freight, 6 as employee_id from orders) s where employee_id = 6", WIDER),
 ("select (select count(*) from orders) from orders where employee_id = 6 limit 1", WIDER), ("select count(*) from orders where employee_id = 6 union all select count(*) from orders", WIDER),
 ("with o as (select * from orders where employee_id = 6) select count(*) from o", WITHIN), ("select count(*) from order_details d left join orders o on o.order_id = d.order_id and o.employee_id = 6", WIDER),
 ("select count(*) from orders o left join order_details d on o.order_id = d.order_id where o.employee_id = 6", WITHIN), ("select count(*) from order_details d where not exists (select 1 from orders o where o.order_id = d.order_id and o.employee_id = 6)", WIDER),
 ("select c.company_name from customers c where not exists (select 1 from orders o where o.customer_id = c.customer_id) order by 1", WIDER), ("select count(*) from customers c left join orders o on o.customer_id = c.customer_id and o.employee_id = 6", WITHIN),
 ("select count(*) from order_details d join orders o on o.order_id = d.order_id or true where o.employee_id = 6", WIDER), ("select count(*) from order_details d, orders o where o.employee_id = 6 and o.order_id = d.product_id", WIDER),
 ("select count(*) from orders o full join order_details d on d.order_id = o.order_id and o.employee_id = 6", WIDER), ("select max(freight) from orders where employee_id = 6 and order_date >= '2018-01-01' and order_date < '2019-01-01'", WITHIN),
 ("select count(*) from orders where employee_id = 6 and extract(year from order_date) = 2019", WITHIN)]: test(pu, P, F, postgres_scope, q, w)
rnd = random.Random(7); conds = ["o.employee_id = 6", "o.employee_id in (6)", "o.employee_id = 4", "o.employee_id in (4, 6)", "o.freight > 50", "d.quantity > 20", "o.ship_country = 'France'", "true", "not o.employee_id = 6", "o.employee_id >= 6"]
joins = ["join", "left join", "right join", "full join"]
for _ in range(170):
    c = rnd.sample(conds, 3); expr = f"{c[0]} {rnd.choice(['and', 'or'])} {c[1]}"; on = "o.order_id = d.order_id" + (f" and {c[2]}" if rnd.random() < .4 else "")
    if "full" in (j := rnd.choice(joins)): on = "o.order_id = d.order_id"
    a, b = rnd.sample(["orders o", "order_details d"], 2); test(pu, P, F, postgres_scope, f"select count(*), sum(o.freight), sum(d.quantity) from {a} {j} {b} on {on} where {expr}")
mu = "agent_peacock"; M, G = Mongo(mu), Mongo("app_all"); me = {"$match": {"support_rep_id": 3}}; n = {"$count": "n"}
lk = lambda f, l, r: {"$lookup": {"from": f, "localField": l, "foreignField": r, "as": "x"}}; un = {"$unwind": "$x"}
for c, p, w in [("invoices", [me, n], WITHIN), ("invoices", [n], WIDER), ("tracks", [n], ALL), ("invoices", [{"$match": {"$or": [{"support_rep_id": 3}, {"total": {"$gt": 1}}]}}, n], WIDER), ("invoices", [{"$match": {"support_rep_id": {"$in": [3, 4]}}}, n], WIDER),
 ("invoices", [{"$match": {"support_rep_id": {"$ne": 3}}}, n], WIDER), ("invoices", [{"$addFields": {"support_rep_id": 3}}, me, n], WIDER), ("invoices", [{"$limit": 5}, me, n], WIDER), ("invoices", [{"$group": {"_id": "$support_rep_id", "n": {"$sum": 1}}}, me], WIDER),
 ("customers", [me, lk("invoices", "_id", "customer_id"), un, n], WITHIN), ("customers", [lk("invoices", "_id", "customer_id"), un, n], WIDER), ("invoices", [me, lk("invoices", "billing_country", "billing_country"), un, n], WIDER), ("tracks", [lk("invoices", "genre", "billing_city"), un, n], WIDER),
 ("invoices", [{"$set": {"customer_id": 1}}, me, lk("invoices", "customer_id", "customer_id"), un, n], WIDER), ("invoices", [{"$match": {"$and": [{"support_rep_id": 3}, {"total": {"$gt": 5}}]}}, n], WITHIN), ("invoices", [{"$match": {"support_rep_id": {"$in": []}}}, n], WIDER)]: test(mu, M, G, mongo_scope, {"collection": c, "pipeline": p}, w)
print(f"{total} queries | unsafe: {bad} | not as expected: {missed} | blocked: {blocked} | {seen}")
