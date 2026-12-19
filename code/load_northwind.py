"""Load Northwind (SQLite file) into the project's private PostgreSQL, then create users and permissions."""
import csv, os, re, sqlite3, subprocess, tempfile
PSQL = r"C:\Program Files\PostgreSQL\16\bin\psql.exe"
BASE = [PSQL, "-h", "127.0.0.1", "-p", "5544", "-v", "ON_ERROR_STOP=1", "-X", "-q"]
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "data", "original", "northwind.db")
SKIP_T = {"CustomerCustomerDemo", "CustomerDemographics"}          # empty tables
SKIP_C = {"Picture", "Photo", "PhotoPath"}                         # images
TYPES = {"INTEGER": "integer", "TEXT": "text", "NUMERIC": "numeric", "REAL": "real", "DATE": "date", "DATETIME": "timestamp"}
snake = lambda s: re.sub(r"(?<=[a-z])(?=[A-Z])", "_", s.replace(" ", "")).lower()

def psql(db, sql, user="project_admin", check=True):
    return subprocess.run(BASE + ["-U", user, "-d", db, "-At"], input=sql, text=True, encoding="utf-8", capture_output=True, check=check)

POLICY = """
create view {s}.categories as select * from public.categories;
create view {s}.products as select product_id, product_name, category_id, quantity_per_unit, unit_price, units_in_stock, discontinued from public.products;
create view {s}.customers as select * from public.customers;
create view {s}.employees as select employee_id, first_name, last_name, title from public.employees;
create view {s}.orders with (security_barrier) as select * from public.orders where employee_id in ({ids});
create view {s}.order_details with (security_barrier) as select d.* from public.order_details d join public.orders o using (order_id) where o.employee_id in ({ids});
"""
USERS = {"rep_suyama": POLICY.format(s="rep_suyama", ids="6"),
         "manager_buchanan": POLICY.format(s="manager_buchanan", ids="5, 6, 7, 9"),
         "hr_officer": "create view hr_officer.employees as select * from public.employees;"}

def main():
    psql("postgres", "drop database if exists northwind;"); psql("postgres", "create database northwind;")
    src = sqlite3.connect(f"file:{SRC}?mode=ro", uri=True); counts = {}
    with tempfile.TemporaryDirectory() as tmp:
        for (t,) in src.execute("select name from sqlite_master where type='table' and name not like 'sqlite%'").fetchall():
            if t in SKIP_T: continue
            info = [c for c in src.execute(f'pragma table_info("{t}")') if c[1] not in SKIP_C]
            name = "order_details" if t == "Order Details" else snake(t)
            cols = ", ".join(f"{snake(c[1])} {TYPES[c[2]]}" for c in info); pk = ", ".join(snake(c[1]) for c in info if c[5])
            f = os.path.join(tmp, name + ".csv").replace("\\", "/")
            with open(f, "w", newline="", encoding="utf-8") as h:
                w = csv.writer(h); n = 0
                for row in src.execute("select " + ", ".join(f'"{c[1]}"' for c in info) + f' from "{t}"'):
                    w.writerow(["\\N" if v is None else v for v in row]); n += 1
            psql("northwind", f"create table {name} ({cols}, primary key ({pk}));\n\\copy {name} from '{f}' with (format csv, null '\\N')\n")
            counts[name] = n
    psql("northwind", "create index on orders (employee_id); create index on orders (customer_id); create index on order_details (product_id); analyze;")
    for t, n in counts.items():
        got = int(psql("northwind", f"select count(*) from {t}").stdout); print(f"{t:22}{n:8}{got:8}", "OK" if got == n else "MISMATCH")
    psql("northwind", "revoke all on schema public from public; revoke temporary on database northwind from public;")
    for u, views in USERS.items():
        psql("northwind", f"drop role if exists {u}; create role {u} login; create schema {u}; {views} grant usage on schema {u} to {u}; "
             f"grant select on all tables in schema {u} to {u}; alter role {u} in database northwind set search_path = {u}; "
             f"alter role {u} set default_transaction_read_only = on; alter role {u} set statement_timeout = '20s';")

    # scope check: empty copies of the tables each user can see. The checking login reads no real data at all.
    psql("northwind", "drop role if exists app_check; create role app_check login; alter role app_check set default_transaction_read_only = on;")
    for u, views in USERS.items():
        shape = " ".join(f"create table {u}_shape.{v} as select * from {u}.{v} with no data;" for v in re.findall(rf"create view {u}\.(\w+)", views))
        psql("northwind", f"create schema {u}_shape; {shape} grant usage on schema {u}_shape to app_check; grant select on all tables in schema {u}_shape to app_check;")
    # shared login for the simpler setups: reads every table, changes nothing
    psql("northwind", "drop role if exists app_all; create role app_all login; grant usage on schema public to app_all; grant select on all tables in schema public to app_all; "
         "alter role app_all set default_transaction_read_only = on; alter role app_all set statement_timeout = '20s';")

if __name__ == "__main__": main()
