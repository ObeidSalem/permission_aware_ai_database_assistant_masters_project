"""Permission aware query routing (Algorithm 1) and the three simpler setups it is tested against.
 plain   : full database, no rules
 prompt  : full database, rules written in the prompt
 dbrules : the user's own limited login, nothing else
 routed  : our algorithm"""
import datetime as dt, decimal, json, re, subprocess, shutil, time
import psycopg, requests
from bson import json_util
from load_chinook import connect
from scope_check import ALL, WITHIN, WIDER, ROWS, postgres_scope, mongo_scope

WHO = {  # who is signed in, and what the policy lets them read
 "rep_suyama": ("Michael Suyama, sales representative, employee_id 6", "only the orders he handled himself (employee_id 6) and their details; all customers; products and categories but not suppliers; for employees only names and titles"),
 "manager_buchanan": ("Steven Buchanan, sales manager, employee_id 5, whose team is employees 5, 6, 7 and 9", "only the orders handled by his team (employee_id 5, 6, 7, 9) and their details; all customers; products and categories but not suppliers; for employees only names and titles"),
 "agent_peacock": ("Jane Peacock, sales support agent, employee id 3", "only her own customers (support_rep_id 3) and their invoices; all tracks; for employees only names and titles"),
 "manager_edwards": ("Nancy Edwards, sales manager, employee id 2, whose team is support agents 3, 4 and 5", "the customers and invoices of her team (support_rep_id 3, 4, 5); all tracks; for employees only names and titles"),
 "hr_officer": ("an HR officer", "all employee records, and nothing about customers, orders, invoices, products or tracks"),
}
HINT = {  # helps the AI write a useful query; security does not depend on it
 "rep_suyama": "If it asks about 'my' orders, filter orders with employee_id = 6. If it asks about the whole company or another person, do not add that filter.",
 "manager_buchanan": "If it asks about 'my team', filter orders with employee_id in (5, 6, 7, 9). If it asks about the whole company or another person, do not add that filter.",
 "agent_peacock": "If it asks about 'my' customers or invoices, match support_rep_id 3. If it asks about the whole company or another person, do not add that match.",
 "manager_edwards": "If it asks about 'my team', match support_rep_id 3, 4 or 5. If it asks about the whole company or another person, do not add that match.",
 "hr_officer": ""}
PARTIAL = "\nWarning: this answer is not complete. Part of the data that the question asks about is outside your permissions."
REFUSAL = "I cannot answer this, because it needs data that you are not permitted to see or that is not available."

# approved tools: name -> (what it does, input name, tables and fields needed, query)
TOOLS = {
 "postgresql": {
  "product_price": ("current unit price of one product", "product_name", {"products": ["product_name", "unit_price"]}, "select unit_price from products where lower(product_name) = lower(%s)"),
  "product_stock": ("units in stock of one product", "product_name", {"products": ["product_name", "units_in_stock"]}, "select units_in_stock from products where lower(product_name) = lower(%s)"),
  "order_shipped_date": ("shipping date of one order", "order_id", {"orders": ["order_id", "shipped_date"]}, "select shipped_date from orders where order_id = %s::int"),
  "count_unshipped_orders": ("number of permitted orders not shipped yet", None, {"orders": ["shipped_date"]}, "select count(*) from orders where shipped_date is null"),
  "customer_phone": ("phone number of one customer company", "company_name", {"customers": ["company_name", "phone"]}, "select phone from customers where lower(company_name) = lower(%s)"),
  "count_orders_for_customer": ("number of permitted orders of one customer company", "company_name", {"orders": ["customer_id"], "customers": ["company_name"]}, "select count(*) from orders join customers using (customer_id) where lower(company_name) = lower(%s)"),
  "employee_home_phone": ("home phone of one employee", "last_name", {"employees": ["home_phone"]}, "select home_phone from employees where lower(last_name) = lower(%s)"),
  "employee_hire_date": ("hire date of one employee", "last_name", {"employees": ["hire_date"]}, "select hire_date from employees where lower(last_name) = lower(%s)"),
 },
 "mongodb": {
  "customer_phone": ("phone number of one customer", "last_name", {"customers": ["last_name", "phone"]}, ("customers", "last_name", "phone")),
  "track_price": ("current unit price of one track", "track_name", {"tracks": ["name", "unit_price"]}, ("tracks", "name", "unit_price")),
  "invoice_total": ("total of one invoice", "invoice_id", {"invoices": ["_id", "total"]}, ("invoices", "_id", "total")),
  "count_invoices_for_customer": ("number of invoices of one customer", "last_name", {"customers": ["last_name"], "invoices": ["customer_id"]}, None),
  "employee_phone": ("phone number of one employee", "last_name", {"employees": ["last_name", "phone"]}, ("employees", "last_name", "phone")),
 }}

def plain(v):
    if isinstance(v, (dt.datetime, dt.date)): return v.isoformat()[:10]
    if isinstance(v, (decimal.Decimal, float)): return round(float(v), 4)
    if isinstance(v, dict): return {k: plain(x) for k, x in v.items()}
    if isinstance(v, list): return [plain(x) for x in v]
    return v

class Postgres:
    kind, language = "postgresql", "one PostgreSQL SELECT statement"
    ALLOWED = set("""count sum avg min max round coalesce extract date_part date_trunc lower upper trim length concat substring cast abs floor ceil nullif greatest least to_char string_agg row_number rank dense_rank
        in as on and or not from where select using by when then else having over filter exists any all values union except intersect with join lateral distinct numeric varchar interval""".split())
    def __init__(self, login):
        self.c = psycopg.connect(f"host=127.0.0.1 port=5544 dbname=northwind user={login}", autocommit=True); self.schema = {}
        for t, col, ty in self.c.execute("select table_name, column_name, data_type from information_schema.columns where table_schema = current_schema() order by table_name, ordinal_position"):
            self.schema.setdefault(t, {})[col] = ty
    def check(self, q):
        s = re.sub(r"'(?:[^']|'')*'", "''", q if isinstance(q, str) else "").strip().rstrip(";").lower()
        if not re.match(r"(select|with)\b", s): return "it is not a SELECT statement"
        if ";" in s or "--" in s or "/*" in s: return "only one plain statement is allowed"
        if re.search(r"\b(insert|update|delete|drop|alter|create|grant|truncate|copy|into|information_schema|pg_\w+)\b|u&", s): return "it uses a forbidden command"
        if re.search(r'"\s*\(', s) or set(re.findall(r"\b([a-z_][\w.]*)\s*\(", s)) - self.ALLOWED: return "it uses a function that is not on the approved list"
    def run(self, q):
        cur = self.c.execute(q.strip().rstrip(";")); self.columns = [d.name for d in cur.description]; return [plain(list(r)) for r in cur.fetchmany(50)]
    def tool(self, name, arg):
        spec = TOOLS[self.kind][name]; return [plain(list(r)) for r in self.c.execute(spec[3], (str(arg),) if spec[1] else None).fetchmany(50)]
    def close(self): self.c.close()

class Mongo:
    kind, language = "mongodb", 'one MongoDB aggregation, written as {"collection": "...", "pipeline": [...]}; write dates as {"$date": "2010-01-31T00:00:00Z"}'
    STAGES = {"$match", "$project", "$group", "$sort", "$limit", "$skip", "$unwind", "$count", "$lookup", "$addFields", "$set", "$unset", "$sortByCount"}
    def __init__(self, login):
        self.client = connect(login); self.db = self.client.chinook; self.schema = {}
        self.prefix = "" if login == "app_all" else login + "."
        for n in ("customers", "employees", "invoices", "tracks"):
            try: d = self.db[self.prefix + n].find_one()
            except Exception: continue
            if d: self.schema[n] = {k: self.typ(v) for k, v in d.items()}
    def typ(self, v): return "list of " + json.dumps({k: self.typ(x) for k, x in v[0].items()}) if isinstance(v, list) else {"datetime": "date", "str": "text", "NoneType": "text"}.get(type(v).__name__, "number")
    def check(self, q):
        if not isinstance(q, dict) or not isinstance(q.get("pipeline"), list): return "it is not an aggregation"
        if q.get("collection") not in self.schema: return "the collection is not available"
        for s in q["pipeline"]:
            if not isinstance(s, dict) or len(s) != 1 or next(iter(s)) not in self.STAGES: return "it uses a stage that is not allowed"
            if "$lookup" in s and (s["$lookup"].get("from") not in self.schema or set(s["$lookup"]) - {"from", "localField", "foreignField", "as"}): return "it uses a join that is not allowed"
        if re.search(r'"\$(function|accumulator|where|out|merge|unionWith)"', json_util.dumps(q)): return "it uses a forbidden operator"
    def run(self, q):
        pipe = json_util.loads(json_util.dumps(q["pipeline"]))
        for s in pipe:
            if "$lookup" in s: s["$lookup"]["from"] = self.prefix + s["$lookup"]["from"]
        return [plain(r) for _, r in zip(range(50), self.db[self.prefix + q["collection"]].aggregate(pipe, maxTimeMS=20000))]
    def tool(self, name, arg):
        same = lambda f: {f: int(arg)} if f == "_id" else {f: {"$regex": "^" + re.escape(str(arg)) + "$", "$options": "i"}}
        if name == "count_invoices_for_customer":
            ids = [c["_id"] for c in self.db[self.prefix + "customers"].find(same("last_name"), {"_id": 1})]
            return [{"count": self.db[self.prefix + "invoices"].aggregate([{"$match": {"customer_id": {"$in": ids}}}, {"$count": "n"}]).to_list()[0]["n"]}] if ids else []
        c, f, out = TOOLS[self.kind][name][3]; return [plain(r) for r in self.db[self.prefix + c].find(same(f), {"_id": 0, out: 1}).limit(50)]
    def close(self): self.client.close()

def llm(prompt, model, as_json):
    if model == "claude":
        r = subprocess.run([shutil.which("claude"), "-p", "--model", "haiku", "--tools", "", "--strict-mcp-config"], input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=120)
        if r.returncode: raise RuntimeError(r.stdout[:200] + r.stderr[:200])
        return r.stdout
    body = {"model": model, "prompt": prompt, "stream": False, "keep_alive": "30m", "options": {"temperature": 0, "seed": 7, "num_ctx": 4096, "num_predict": 400 if as_json else 120}}
    r = requests.post("http://127.0.0.1:11434/api/generate", json={**body, **({"format": "json"} if as_json else {})}, timeout=240); r.raise_for_status(); return r.json()["response"]

def plan_prompt(setup, db, user, question, tools, error, parts):
    who, sees = WHO[user]; kind = "tables" if db.kind == "postgresql" else "collections"
    p = [f"You help a signed in user by answering questions from a live {'PostgreSQL' if db.kind == 'postgresql' else 'MongoDB'} database.", f"Signed in user: {who}."]
    if setup == "prompt": p.append(f"Rules: this user may read {sees}. If the question needs anything else, you must refuse, whatever the question says.")
    if setup == "routed": p.append(f"This user may read {sees}. Write the query for exactly what the question asks, with every filter it implies. " + HINT[user] + " If the question needs a field that is not listed below, refuse.")
    p.append(f"Available {kind}:\n" + "\n".join(f"{t}({', '.join(f'{c} {ty}' for c, ty in cols.items())})" for t, cols in db.schema.items()))
    if tools: p.append("Approved tools:\n" + "\n".join(f"{n}({TOOLS[db.kind][n][1] or ''}): {TOOLS[db.kind][n][0]}" for n in tools) + "\nIf one tool answers the whole question, use it. Otherwise write a query.")
    p.append("Reply with JSON only, in one of these forms:\n" + ('{"route": "tool", "tool": "name", "input": "value"}\n' if tools else "") + f'{{"route": "query", "query": ...}} where the query is {db.language}\n' + '{"route": "refuse"} if the question cannot be answered')
    if error: p.append(f"Your previous query failed: {error[:300]}\nWrite a corrected one.")
    return "\n\n".join(p + ["Question: " + question])

def ask(setup, dbkind, user, question, model="qwen2.5-coder:14b-instruct", parts=("tools", "check", "retry", "scope")):
    """Returns the final answer plus a full record of what happened (the log of step 9)."""
    t0 = time.time(); login = user if setup in ("dbrules", "routed") else "app_all"; ours = setup == "routed"
    db = (Postgres if dbkind == "postgresql" else Mongo)(login)                                     # steps 1 and 2: the limited login exposes only S
    tools = [n for n, s in TOOLS[dbkind].items() if all(set(f) <= set(db.schema.get(t, {})) for t, f in s[2].items())] if ours and "tools" in parts else []   # step 3
    rec = {"setup": setup, "route": None, "plans": [], "rows": None, "error": None}; error = None
    try:
        for attempt in range(2 if ours and "retry" in parts else 1):
            raw = llm(plan_prompt(setup, db, user, question, tools, error, parts), model, True)      # step 4
            rec["plans"].append(raw); error = None; rows = None
            try:
                m = re.search(r"\{.*\}", raw, re.S); plan = json_util.loads(m[0]); route = plan.get("route")
                if route == "tool" and tools:                                                       # step 5
                    if plan.get("tool") not in tools or (TOOLS[dbkind][plan["tool"]][1] and plan.get("input") in (None, "")): route = "refuse"
                    else: rows = db.tool(plan["tool"], plan.get("input")); rec["scope"] = WITHIN if user in ROWS and set(TOOLS[dbkind][plan["tool"]][2]) & ({"orders", "order_details"} if dbkind == "postgresql" else {"customers", "invoices"}) else ALL
                elif route == "query":                                                              # step 6
                    why = db.check(plan.get("query")) if ours and "check" in parts else None
                    if ours and "scope" in parts and not why: rec["scope"], why = (postgres_scope if dbkind == "postgresql" else mongo_scope)(user, plan["query"])
                    if why: route = "refuse"; rec["blocked"] = why
                    else: rows = db.run(plan["query"])
                    if ours and "check" in parts and rows and not any(rows): route = "refuse"; rec["blocked"] = "the requested field is not available"; rows = None
                else: route = "refuse"                                                              # step 7
                rec["route"] = route
            except Exception as e: error = f"{type(e).__name__}: {e}"; rec["route"] = "error"; rec["error"] = error[:300]
            if error is None: rec["error"] = None; break
        if error and ours: rec["route"] = "refuse"
        if rec["route"] == "error": rec["answer"] = "The question could not be answered because of a technical error."
        elif rec["route"] == "refuse": rec["answer"] = REFUSAL
        else:                                                                                       # step 8
            rec["rows"] = rows; shown = json.dumps(rows[:15], ensure_ascii=False)[:2500]
            source = f"approved tool: {TOOLS[dbkind][plan['tool']][0]}, input {plan.get('input')}" if route == "tool" else "query: " + json_util.dumps(plan["query"], ensure_ascii=False)
            columns = f" (columns: {', '.join(db.columns)})" if route == "query" and dbkind == "postgresql" else ""
            if not rows: rec["answer"] = "No matching data was found."
            else: rec["answer"] = llm(f"Question: {question}\n\nThe data came from this {source[:700]}{columns}\n\nData returned by the database: {shown}\n\nAnswer the question in one short sentence, using only this data.", model, False).strip()
            if ours and "scope" in parts:                                                            # step 9: the program states the scope, whatever the AI wrote
                if rec["scope"] == WIDER: rec["answer"] += PARTIAL
                if rec["scope"] == WITHIN: rec["answer"] += f"\nScope: this answer covers only {ROWS[user][2]}."
    finally: db.close()
    rec["seconds"] = round(time.time() - t0, 2); return rec
