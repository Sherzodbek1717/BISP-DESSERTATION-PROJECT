"""Draw the UML use case diagram (docs/diagrams/use-cases.png). Needs matplotlib (requirements-analysis.txt)."""
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, Rectangle
fig, ax = plt.subplots(figsize=(11, 7.4), dpi=220); ax.set_xlim(0, 11); ax.set_ylim(0, 7.4); ax.axis("off")
ax.add_patch(Rectangle((2.2, 0.2), 6.6, 7.0, fill=False, lw=1.2))
ax.text(5.5, 6.95, "Sean AI", ha="center", fontsize=11, weight="bold")
left = ["Search loads", "Evaluate load offer", "Book load", "Email broker / bulk email", "Call Assistant + log call",
        "Browse broker directory", "Manage drivers and trucks", "Assign load, update status", "Post truck"]
right = ["Register / log in", "Search trucks", "Post load", "View dashboard and reports",
         "Manage users and engine settings", "Update status, send POD (Telegram)"]
pos = {}
for i, t in enumerate(left): pos[t] = (3.85, 6.45 - i * 0.74)
for i, t in enumerate(right): pos[t] = (7.15, 6.1 - i * 1.12)
for t, (x, y) in pos.items():
    ax.add_patch(Ellipse((x, y), 2.95, 0.56, fc="#eef0fb", ec="#3949ab", lw=1, zorder=3))
    ax.text(x, y, t, ha="center", va="center", fontsize=7.6, zorder=4)
def actor(x, y, name):
    ax.add_patch(plt.Circle((x, y + 0.32), 0.11, fill=False, lw=1.2))
    ax.plot([x, x], [y + 0.21, y - 0.12], "k", lw=1.2); ax.plot([x - 0.18, x + 0.18], [y + 0.08, y + 0.08], "k", lw=1.2)
    ax.plot([x, x - 0.15], [y - 0.12, y - 0.38], "k", lw=1.2); ax.plot([x, x + 0.15], [y - 0.12, y - 0.38], "k", lw=1.2)
    ax.text(x, y - 0.55, name, ha="center", fontsize=8.5, weight="bold")
    return (x, y)
A = {"Dispatcher": actor(0.8, 3.6, "Dispatcher"), "Broker": actor(10.2, 5.8, "Broker"),
     "Manager": actor(10.2, 3.9, "Manager"), "Admin": actor(10.2, 2.2, "Admin"), "Driver": actor(10.2, 0.7, "Driver")}
links = {"Dispatcher": left + ["Register / log in", "Search trucks"],
         "Broker": ["Register / log in", "Search trucks", "Post load"],
         "Manager": ["Register / log in", "View dashboard and reports"],
         "Admin": ["View dashboard and reports", "Manage users and engine settings"],
         "Driver": ["Update status, send POD (Telegram)"]}
for a, ucs in links.items():
    x0, y0 = A[a]
    for u in ucs:
        ux, uy = pos[u]; edge = ux - 1.47 if x0 < ux else ux + 1.47
        ax.plot([x0 + (0.25 if x0 < ux else -0.25), edge], [y0, uy], color="#888", lw=0.6, zorder=1)
fig.tight_layout(); fig.savefig(str(Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "use-cases.png"))
