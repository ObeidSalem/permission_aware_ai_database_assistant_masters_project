"""Backend scope check. It reads only the structure of a query, never real data, and it does not trust the AI.
 ALL    : the query uses no row limited data, so the answer is complete
 WITHIN : every row limited table is filtered to rows the user may read, so the answer is the same as on the full database
 WIDER  : the query asks for more rows than the user may read, or this cannot be ruled out (fail safe)"""
import json, re
import psycopg
ALL, WITHIN, WIDER = "all", "within", "wider"
ROWS = {  # user -> (filter field, permitted values, description); this is the policy, not AI output
 "rep_suyama": ("employee_id", {6}, "orders handled by employee 6"), "manager_buchanan": ("employee_id", {5, 6, 7, 9}, "orders handled by employees 5, 6, 7 and 9"),
 "agent_peacock": ("support_rep_id", {3}, "customers and invoices of support agent 3"), "manager_edwards": ("support_rep_id", {3, 4, 5}, "customers and invoices of support agents 3, 4 and 5")}

# ---------- PostgreSQL: ask the planner for the query plan on empty copies of the tables ----------
def conjuncts(f):
    """Split a condition at its top level ANDs. Quoted text is skipped, so a text value cannot imitate a filter."""
    f = f.strip()
    def depths(s):
        d, quote, out = 0, None, []
        for ch in s:
            if quote: quote = None if ch == quote else quote
            elif ch in "'\"": quote = ch
            else: d += (ch == "(") - (ch == ")")
            out.append(99 if quote else d)
        return out
    while f.startswith("(") and 0 not in depths(f)[:-1] and depths(f)[-1] == 0: f = f[1:-1].strip()
    ds, parts, start = depths(f), [], 0
    for i in range(len(f)):
        if ds[i] == 0 and f.startswith(" AND ", i): parts.append(f[start:i]); start = i + 5
    return [f] if not parts else [c for p in parts + [f[start:]] for c in conjuncts(p)]

def filtered(node, field, allowed):
    for c in conjuncts(node.get("Filter", "")):
        m = re.fullmatch(rf"(?:\w+\.)?{field} = (\d+)", c) or re.fullmatch(rf"(?:\w+\.)?{field} = ANY \('\{{([\d,]+)\}}'::integer\[\]\)", c)
        if m and {int(x) for x in m[1].split(",")} <= allowed: return True
    return False

def plan(user, query):
    with psycopg.connect("host=127.0.0.1 port=5544 dbname=northwind user=app_check", autocommit=True) as c:
        c.execute(f"set search_path = {user}_shape"); c.execute("set enable_nestloop = off"); c.execute("set max_parallel_workers_per_gather = 0"); c.execute("set statement_timeout = '5s'")
        return c.execute("explain (format json, verbose) " + query.strip().rstrip(";")).fetchone()[0][0]["Plan"]

def postgres_scope(user, query):
    """Returns (scope, reason to block or None)."""
    root = plan(user, query); nodes = []
    def walk(n, path): nodes.append((n, path)); [walk(k, path + [(n, k)]) for k in n.get("Plans", [])]
    walk(root, [])
    for n, _ in nodes:
        if "Relation Name" in n and n.get("Schema") != f"{user}_shape": return WIDER, "it reads a table that is not available"
        if n["Node Type"] in ("Function Scan", "Table Function Scan", "Foreign Scan", "ModifyTable"): return WIDER, "it uses a source that is not allowed"
    used = [(n, p) for n, p in nodes if n.get("Relation Name") in ("orders", "order_details")]
    if not used or user not in ROWS: return ALL, None
    field, allowed, _ = ROWS[user]; good = {n["Alias"] for n, _ in used if n["Relation Name"] == "orders" and filtered(n, field, allowed)}
    under = lambda n: [n] + [x for k in n.get("Plans", []) for x in under(k)]
    def joined(n, path):      # order_details is safe when joined by order_id to orders that are already filtered
        for parent, child in reversed(path):
            kind = parent.get("Join Type")
            if kind:
                side = child.get("Parent Relationship"); cond = parent.get("Hash Cond") or parent.get("Merge Cond") or ""
                ok = kind in ("Inner", "Semi") or (kind in ("Left", "Anti") and side == "Inner") or (kind in ("Right", "Right Anti") and side == "Outer")
                others = {x.get("Alias") for k in parent["Plans"] if k is not child for x in under(k) if x.get("Relation Name") == "orders"}
                for a in others & good:
                    if ok and any(c in (f"{n['Alias']}.order_id = {a}.order_id", f"{a}.order_id = {n['Alias']}.order_id") for c in conjuncts(cond)): return True
                if not ok: return False
            elif child is not n and child["Node Type"] not in ("Hash", "Sort", "Materialize", "Incremental Sort", "Hash Join", "Merge Join"): return False
            elif parent["Node Type"] not in ("Hash", "Sort", "Materialize", "Incremental Sort"): return False
        return False
    return (WITHIN if all(n["Alias"] in good if n["Relation Name"] == "orders" else joined(n, p) for n, p in used) else WIDER), None

# ---------- MongoDB: read the aggregation stages ----------
def mongo_scope(user, q):
    if user not in ROWS: return ALL, None
    field, allowed, _ = ROWS[user]; rows = {"customers", "invoices"}; coll, pipe = q["collection"], q["pipeline"]
    def match_ok(m):
        v = m.get(field)
        if isinstance(v, dict): v = v.get("$eq") if set(v) == {"$eq"} else v.get("$in") if set(v) == {"$in"} else None
        vals = v if isinstance(v, list) else [v]
        return (bool(vals) and all(isinstance(x, int) and not isinstance(x, bool) and x in allowed for x in vals)) or any(match_ok(x) for x in m.get("$and", []) if isinstance(x, dict))
    covered = coll not in rows; touched = coll in rows; intact = True; link = {"invoices": {"customer_id"}, "customers": {"_id"}}.get(coll, set())
    for s in pipe:
        op, v = next(iter(s.items()))
        if op == "$match": covered = covered or (intact and match_ok(v))
        elif op == "$lookup":
            if v.get("from") in rows:
                touched = True
                safe = covered and coll in rows and v.get("localField") in link and (v["from"], v.get("foreignField")) in (("customers", "_id"), ("invoices", "customer_id"))
                if not safe: return WIDER, None
            if v.get("as") in link | {field}: intact = False; link = link - {v.get("as")}
        elif op in ("$sort", "$unwind"): pass
        elif op in ("$limit", "$skip"): intact = False
        elif op == "$group": intact = False; link = {"_id"} if isinstance(v.get("_id"), str) and v["_id"][1:] in link else set()
        else: intact = False; link = set()
    return (ALL if not touched else WITHIN if covered else WIDER), None
