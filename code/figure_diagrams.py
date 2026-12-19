"""Diagrams: ways to reach data, the two ways an assistant can fail, the four setups, and the access policy."""
import os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures"); plt.rcParams["font.family"] = "Times New Roman"
INK, LINE, SOFT, WARN, EDGE = "#191919", "#1f4e5f", "#f1f6f8", "#fbe6d6", "#c4672d"
def canvas(h):
    f, a = plt.subplots(figsize=(6.4, h), dpi=300); a.set_xlim(-.5, 100.5); a.set_ylim(0, h / 6.4 * 100); a.axis("off"); return f, a
def box(a, x, y, w, h, text, fill="white", edge=LINE, size=10, bold=False):
    a.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1", fc=fill, ec=edge, lw=1)); a.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=INK, weight="bold" if bold else "normal", linespacing=1.25)
def arrow(a, x1, y1, x2, y2): a.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="->", color="#444444", lw=1))
def save(f, name): f.savefig(os.path.join(OUT, name), bbox_inches="tight", pad_inches=.04); plt.close(f)
f, a = canvas(3.5); box(a, 33, 46, 34, 7, "AI assistant", SOFT, bold=True)
for x, name, how, good, weak in [(0, "Document search", "Finds passages\nin stored text", "Good for manuals\nand policies", "Can be out of date,\nweak at totals"), (34.5, "Approved tool", "The LLM chooses\na ready made function", "Predictable and\neasy to secure", "Answers only\nforeseen questions"), (69, "Generated query", "The LLM writes\na new query", "Flexible, and\nreads live data", "May be wrong or ask\nfor forbidden data")]:
    arrow(a, 50, 46, x + 15.5, 40.4); box(a, x, 33, 31, 7, name, bold=True); box(a, x, 22.5, 31, 9, how); box(a, x, 12, 31, 9, good, SOFT); box(a, x, 1.5, 31, 9, weak, WARN, EDGE)
save(f, "figure_ways.png")
f, a = canvas(2.75)
for y, title, steps in [(24, "1. Data leak", ["“What is the phone\nnumber of a colleague?”", "The model ignores\nthe rules in its prompt", "The private number\nis shown"]), (1, "2. Misleading answer", ["“How many orders does\nthe company have?”", "The database hides\nrows without a word", "“1,754 orders”\n(true number: 16,282)"])]:
    a.text(0, y + 14, title, fontsize=11.5, weight="bold", color=LINE, va="center")
    for i, s in enumerate(steps): box(a, i * 35, y, 30, 11, s, WARN if i == 2 else "white", EDGE if i == 2 else LINE)
    for i in (0, 1): arrow(a, i * 35 + 30.5, y + 5.5, i * 35 + 34.6, y + 5.5)
save(f, "figure_failures.png")
f, a = canvas(3.3); a.text(16, 49.5, "Role", ha="center", fontsize=11, weight="bold", color=LINE); a.text(70, 49.5, "May read", ha="center", fontsize=11, weight="bold", color=LINE)
for i, (who, what) in enumerate([("Sales representative\n(Northwind)", "Orders of employee 6; customers; products without\nsuppliers; names and titles of employees"), ("Sales manager\n(Northwind)", "Orders of employees 5, 6, 7 and 9;\notherwise the same as the sales representative"), ("Sales support agent\n(Chinook)", "Customers and invoices of agent 3; tracks;\nnames and titles of employees"), ("Sales manager\n(Chinook)", "Customers and invoices of agents 3, 4 and 5;\notherwise the same as the support agent"), ("Human resources officer\n(both)", "All employee records, and nothing else")]):
    y = 38.5 - i * 9.4; box(a, 0, y, 32, 8.4, who, SOFT); arrow(a, 32.5, y + 4.2, 39.5, y + 4.2); box(a, 40, y, 60, 8.4, what)
save(f, "figure_policy.png")
f, a = canvas(2.5); COLS = ["Limited\nlogin", "Rules in\nprompt", "Second\nattempt", "Approved\ntools", "Plan\ncheck", "Scope\ncheck"]
for j, c in enumerate(COLS): a.text(34.6 + j * 11.95, 34.5, c, ha="center", va="center", fontsize=8.5, weight="bold", color=LINE)
for i, (name, has) in enumerate([("No protection", ""), ("Rules in the prompt", "1"), ("Database rules only", "0"), ("Proposed algorithm", "012345")]):
    y = 22 - i * 7.2; box(a, 0, y, 27, 6, name, SOFT, bold=i == 3)
    for j in range(6): yes = str(j) in has; box(a, 29.5 + j * 11.95, y, 10.2, 6, "Yes" if yes else "No", "#d5e8f7" if yes else "white", LINE if yes else "#c3c2b7")
save(f, "figure_setups.png")
