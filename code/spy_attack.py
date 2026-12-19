"""Can a user spy through the warning? The attacker sees only warning or no warning, never hidden data.
Old idea: run the query on limited and on full data and compare. New method: scope check on the structure of the query."""
import json
from assistant import Postgres
from scope_check import postgres_scope, WIDER
mine, full = Postgres("rep_suyama"), Postgres("app_all")
def attack(warning):
    low, high, seen = 0, 1 << 14, []
    while low < high:
        mid = (low + high) // 2; w = warning(f"select 1 from orders where employee_id = 4 having count(*) > {mid}"); seen.append(w)
        if w: low = mid + 1
        else: high = mid
    return low, seen
truth = full.run("select count(*) from orders where employee_id = 4")[0][0]
for name, w in (("compare both results", lambda q: mine.run(q) != full.run(q)), ("scope check", lambda q: postgres_scope("rep_suyama", q)[0] == WIDER)):
    got, seen = attack(w); print(f"{name}: attacker's value {got}, true value {truth}, recovered: {got == truth}, different replies: {len(set(seen))}, questions: {len(seen)}")
