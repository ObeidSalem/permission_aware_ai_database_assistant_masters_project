"""Figure 1: how a question moves through the algorithm."""
import os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
plt.rcParams["font.family"] = "Times New Roman"
fig, ax = plt.subplots(figsize=(6.3, 5.5), dpi=300); ax.set_xlim(0, 100); ax.set_ylim(0, 90); ax.axis("off")
ax.add_patch(Rectangle((1, 8.5), 98, 54.5, fc="#F3F7F9", ec="#1F4E5F", lw=1, ls=(0, (4, 3)))); ax.text(3, 59.3, "Trusted backend", fontsize=10.5, color="#1F4E5F", weight="bold")
def box(x, y, w, h, t, fc="white", ec="#1F4E5F"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2", fc=fc, ec=ec, lw=1.1)); ax.text(x + w / 2, y + h / 2, t, ha="center", va="center", fontsize=9.5, linespacing=1.2)
def arrow(a, b, t="", dx=1, dy=0, ha="left"):
    ax.annotate("", b, a, arrowprops=dict(arrowstyle="->", color="#333333", lw=1.1, shrinkA=0, shrinkB=0))
    if t: ax.text((a[0] + b[0]) / 2 + dx, (a[1] + b[1]) / 2 + dy, t, fontsize=8.8, ha=ha, va="center", color="#333333")
box(4, 76, 24, 10, "Question from\nthe signed in user"); box(36, 76, 26, 10, "LLM proposes a plan\n(not trusted)", "#FBE9D9", "#B4601A"); box(76, 76, 22, 10, "Permissions stored\nin the policy")
arrow((28, 81), (36, 81)); arrow((76, 81), (62, 81)); ax.text(69, 82.5, "allowed\nstructure", fontsize=8, ha="center", va="bottom", color="#333333")
box(34, 48, 34, 9, "Choose the route and\ncheck the plan"); arrow((49, 76), (49, 57), "plan", 1.5, 2.5); arrow((87, 76), (68, 54), "rules", 3.5, 2)
box(4, 30, 24, 9, "Approved tool"); box(36, 30, 30, 9, "Scope check on the\nstructure of the query"); box(74, 30, 22, 9, "Refusal")
arrow((40, 48), (16, 39), "tool", -2, 1.5, "right"); arrow((51, 48), (51, 39), "query"); arrow((62, 48), (85, 39), "not allowed", 2, 1.5); arrow((66, 34.5), (74, 34.5))
box(20, 12, 44, 9, "Read only views with permitted data\n(PostgreSQL or MongoDB)"); arrow((16, 30), (30, 21)); arrow((51, 30), (51, 21))
box(70, 11, 27, 11, "LLM words the answer,\nbackend adds warning\nor scope statement"); arrow((64, 16.5), (70, 16.5))
ax.text(50, 3, "The user receives the answer with its warning or scope statement, or a refusal. Every step is logged.", ha="center", fontsize=9, style="italic")
fig.savefig(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures", "figure_1_method.png"), bbox_inches="tight", pad_inches=.05)
