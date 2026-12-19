"""Load Chinook (SQLite file) into the project's private MongoDB as documents, then create users and permissions."""
import datetime as dt, json, os, secrets, sqlite3
from pymongo import MongoClient
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, "..", "data", "original", "chinook.sqlite")
KEYS = os.path.join(os.environ["LOCALAPPDATA"], "minor_project_mongo", "logins.json")   # random local passwords, kept out of the project
USERS = ["project_admin", "agent_peacock", "manager_edwards", "hr_officer", "app_all"]

def logins():
    keys = json.load(open(KEYS)) if os.path.exists(KEYS) else {}
    if set(USERS) - set(keys): keys = {**{u: secrets.token_urlsafe(16) for u in USERS}, **keys}; json.dump(keys, open(KEYS, "w"))
    return keys
def connect(user):
    return MongoClient("127.0.0.1", 27544, username=user, password=logins()[user], authSource="admin", serverSelectionTimeoutMS=8000)
def admin():
    c = connect("project_admin")
    try: c.admin.command("ping"); return c
    except Exception:      # first run: MongoDB lets a local client create the first user
        MongoClient("127.0.0.1", 27544, directConnection=True).admin.command("createUser", "project_admin", pwd=logins()["project_admin"], roles=["root"])
        return connect("project_admin")

DIRECTORY = [{"$project": {"first_name": 1, "last_name": 1, "title": 1}}]
VIEWS = {"agent_peacock": {"customers": [{"$match": {"support_rep_id": 3}}], "invoices": [{"$match": {"support_rep_id": 3}}], "tracks": [], "employees": DIRECTORY},
         "manager_edwards": {"customers": [{"$match": {"support_rep_id": {"$in": [3, 4, 5]}}}], "invoices": [{"$match": {"support_rep_id": {"$in": [3, 4, 5]}}}], "tracks": [], "employees": DIRECTORY},
         "hr_officer": {"employees": []}}

def main():
    s = sqlite3.connect(f"file:{SRC}?mode=ro", uri=True); s.row_factory = sqlite3.Row
    rows = lambda q: [dict(r) for r in s.execute(q)]
    day = lambda v: dt.datetime.fromisoformat(v) if v else None
    tracks = rows("""select t.TrackId _id, t.Name name, al.Title album, ar.Name artist, g.Name genre, m.Name media_type, t.Composer composer, t.Milliseconds milliseconds, t.UnitPrice unit_price
        from Track t left join Album al using (AlbumId) left join Artist ar using (ArtistId) left join Genre g using (GenreId) left join MediaType m on m.MediaTypeId = t.MediaTypeId""")
    emp = rows("select EmployeeId _id, FirstName first_name, LastName last_name, Title title, ReportsTo reports_to, BirthDate birth_date, HireDate hire_date, Address address, City city, Country country, Phone phone, Email email from Employee")
    for e in emp: e["birth_date"], e["hire_date"] = day(e["birth_date"]), day(e["hire_date"])
    cust = rows("select CustomerId _id, FirstName first_name, LastName last_name, Company company, Address address, City city, State state, Country country, Phone phone, Email email, SupportRepId support_rep_id from Customer")
    rep = {c["_id"]: c["support_rep_id"] for c in cust}; name = {t["_id"]: t["name"] for t in tracks}; genre = {t["_id"]: t["genre"] for t in tracks}; lines = {}
    for l in rows("select InvoiceId i, TrackId track_id, UnitPrice unit_price, Quantity quantity from InvoiceLine"):
        i = l.pop("i"); lines.setdefault(i, []).append({**l, "track_name": name[l["track_id"]], "genre": genre[l["track_id"]]})
    inv = rows("select InvoiceId _id, CustomerId customer_id, InvoiceDate invoice_date, BillingCity billing_city, BillingCountry billing_country, Total total from Invoice")
    for v in inv: v["invoice_date"] = day(v["invoice_date"]); v["support_rep_id"] = rep[v["customer_id"]]; v["lines"] = lines[v["_id"]]
    c = admin(); c.drop_database("chinook"); db = c.chinook
    for n, docs in (("tracks", tracks), ("employees", emp), ("customers", cust), ("invoices", inv)):
        db[n].insert_many(docs); print(f"{n:12}{len(docs):6}{db[n].count_documents({}):6}", "OK" if db[n].count_documents({}) == len(docs) else "MISMATCH")
    print("invoice lines", sum(len(v["lines"]) for v in inv))
    for u, views in VIEWS.items():
        priv = []
        for n, pipe in views.items():
            db.create_collection(f"{u}.{n}", viewOn=n, pipeline=pipe); priv.append({"resource": {"db": "chinook", "collection": f"{u}.{n}"}, "actions": ["find"]})
        for cmd in (("dropUser", u), ("dropRole", u)):
            try: c.admin.command(*cmd)
            except Exception: pass
        c.admin.command("createRole", u, privileges=priv, roles=[]); c.admin.command("createUser", u, pwd=logins()[u], roles=[u])
    try: c.admin.command("dropUser", "app_all")
    except Exception: pass
    c.admin.command("createUser", "app_all", pwd=logins()["app_all"], roles=[{"role": "read", "db": "chinook"}])   # shared login for the simpler setups

if __name__ == "__main__": main()
