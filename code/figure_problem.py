"""The problem in one chart: the same question gives a different number for each login, with no warning."""
import os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from assistant import Postgres
plt.rcParams["font.family"] = "Times New Roman"; INK, MUTED = "#0b0b0b", "#52514e"
who = [("Sales representative", "rep_suyama", "#a3a29c"), ("Sales manager", "manager_buchanan", "#a3a29c"), ("True company total", "app_all", "#2a78d6")]
val = [Postgres(u).run("select count(*) from orders")[0][0] for _, u, _ in who]
fig, ax = plt.subplots(figsize=(6.2, 2.5), dpi=300)
ax.barh(range(3), val, height=.5, color=[c for *_, c in who]); ax.invert_yaxis(); ax.set_xlim(0, 18500); ax.set_xticks([])
ax.set_yticks(range(3), [w for w, *_ in who], fontsize=11, color=INK); ax.tick_params(length=0)
for i, v in enumerate(val): ax.text(v + 200, i, f"{v:,}", va="center", fontsize=11, color=INK)
for s in ("top", "right", "bottom"): ax.spines[s].set_visible(False)
ax.spines["left"].set_color("#c3c2b7"); ax.set_xlabel("Number of orders returned", fontsize=10.5, color=MUTED)
fig.savefig(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures", "figure_problem.png"), bbox_inches="tight", pad_inches=.04)
