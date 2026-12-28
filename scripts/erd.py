"""Draw the full entity-relationship diagram (docs/diagrams/erd.png) from the Django models.

    pip install -r requirements-analysis.txt
    python scripts/erd.py

The tables, fields, types, and links are read from the models, so the picture always matches the code. Only the place of each
table on the page is fixed here. The script stops if a model has no place or if a foreign key has no line.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from django.apps import apps  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

plt.rcParams["font.family"] = [name for name in ("Liberation Sans", "Arial", "DejaVu Sans") if name in {f.name for f in font_manager.fontManager.ttflist}]
APPS = ["accounts", "dispatch", "loadboard", "copilot", "engine"]
LOGIN_FIELDS = {"password", "last_login", "is_superuser", "is_staff", "date_joined", "first_name", "last_name"}  # of Django's own User
TYPES = {"BigAutoField": "bigint", "BigIntegerField": "bigint", "ForeignKey": "bigint", "OneToOneField": "bigint", "TextField": "text",
         "DecimalField": "decimal", "FloatField": "float", "PositiveIntegerField": "integer", "IntegerField": "integer",
         "BooleanField": "boolean", "DateTimeField": "datetime", "DateField": "date"}
INK, LINE, HEAD = "#1f2937", "#4b5563", "#eef0fb"
ORANGE, BLUE, GREEN, PURPLE, GREY = "#b45309", "#1d5fbf", "#15803d", "#6d28d9", "#8b93a1"
WIDTH, ROW, TITLE = 1.58, 0.122, 0.19
COLUMNS = [0.05, 2.08, 4.11, 6.14, 8.17]
PLACE = {"Driver": (0, 0.2), "ProofOfDelivery": (0, 1.65), "CompanySettings": (0, 3.18), "Assignment": (1, 0.2), "Load": (1, 1.47),
         "Broker": (1, 4.1), "Truck": (2, 0.2), "LoadPosting": (2, 1.17), "TruckPosting": (3, 0.2), "EmailMessage": (3, 3.76),
         "User": (4, 0.2), "RecentSearch": (4, 1.63), "CallLog": (4, 2.96)}

models = {m.__name__: m for m in apps.get_models() if m._meta.app_label in APPS}
assert set(models) == set(PLACE), set(models) ^ set(PLACE)
tables = {}
for name, model in models.items():
    rows = []
    for f in model._meta.concrete_fields:
        if name == "User" and f.name in LOGIN_FIELDS:
            continue
        kind = TYPES.get(f.get_internal_type()) or f"varchar({f.max_length})"
        key = "PK" if f.primary_key else "FK" if f.is_relation else "UK" if f.unique else ""
        rows.append((key, f.column, kind + ("?" if f.null else "")))
    tables[name] = rows

fig = plt.figure(figsize=(9.8, 5.72), dpi=300)
ax = fig.add_axes((0, 0, 1, 1))
ax.set_xlim(0, 9.8)
ax.set_ylim(5.72, 0)
ax.axis("off")
for name, rows in tables.items():
    column, top = PLACE[name]
    x = COLUMNS[column]
    ax.add_patch(Rectangle((x, top), WIDTH, TITLE + ROW * len(rows) + 0.03, fc="white", ec=LINE, lw=0.8, zorder=3))
    ax.add_patch(Rectangle((x, top), WIDTH, TITLE, fc=HEAD, ec=LINE, lw=0.8, zorder=3))
    ax.text(x + WIDTH / 2, top + TITLE / 2 + 0.005, name, fontsize=6.6, weight="bold", ha="center", va="center", color=INK, zorder=4)
    for i, (key, field, kind) in enumerate(rows):
        y = top + TITLE + ROW * (i + 0.5) + 0.012
        ax.text(x + 0.05, y, key, fontsize=4.2, ha="left", va="center", color="#6b7280", zorder=4)
        ax.text(x + 0.2, y, field, fontsize=5.4, ha="left", va="center", color=INK, weight="bold" if key == "PK" else "normal", zorder=4)
        ax.text(x + WIDTH - 0.04, y, kind, fontsize=5, ha="right", va="center", color="#4b5563", zorder=4)

drawn = set()


def end(table, field, side):
    """The point where a line touches a field, and the direction that leads away from the table."""
    column, top = PLACE[table]
    i = [f for _, f, _ in tables[table]].index(field)
    return COLUMNS[column] + (WIDTH if side == "right" else 0), top + TITLE + ROW * (i + 0.5) + 0.012, 1 if side == "right" else -1


def path(points, color):
    ax.plot([p[0] for p in points], [p[1] for p in points], color=color, lw=0.8, solid_joinstyle="miter", zorder=2)


def one(table, side, color):
    """The primary key end: a bar for exactly one."""
    x, y, away = end(table, "id", side)
    path([(x + 0.045 * away, y - 0.035), (x + 0.045 * away, y + 0.035)], color)
    return x, y


def link(table, field, side, color, channel, start, single=False):
    """From the vertical channel to a foreign key: a crow's foot for many, or a bar for one."""
    x, y, away = end(table, field, side)
    path([(channel, start), (channel, y), (x, y)], color)
    if single:
        path([(x + 0.045 * away, y - 0.035), (x + 0.045 * away, y + 0.035)], color)
    else:
        for d in (-0.032, 0.032):
            path([(x + 0.07 * away, y), (x, y + d)], color)
    drawn.add((table, field))


def fan(target, side, color, channel, *links):
    x, y = one(target, side, color)
    path([(x, y), (channel, y)], color)
    for table, field, field_side, *single in links:
        link(table, field, field_side, color, channel, y, bool(single))


fan("Driver", "right", ORANGE, 1.775, ("Assignment", "driver_id", "left"), ("ProofOfDelivery", "driver_id", "right"))
fan("Load", "left", BLUE, 1.965, ("Assignment", "load_id", "left"), ("ProofOfDelivery", "load_id", "right"))
fan("Truck", "left", ORANGE, 3.79, ("Assignment", "truck_id", "right"))
fan("Truck", "right", ORANGE, 5.97, ("TruckPosting", "truck_id", "left"))
fan("Broker", "left", GREEN, 1.87, ("Load", "broker_id", "left"))
fan("Load", "right", BLUE, 3.775, ("LoadPosting", "booked_load_id", "left", "one"))
fan("Broker", "right", GREEN, 3.86, ("LoadPosting", "broker_id", "left"))
fan("LoadPosting", "right", PURPLE, 5.89, ("EmailMessage", "posting_id", "left"), ("CallLog", "posting_id", "left"))
# The broker's line to the emails and calls runs below the tables, and the user's line to the loads above them.
bottom, y = 5.62, end("Broker", "id", "right")[1]
path([(3.86, y), (3.86, bottom), (7.95, bottom)], GREEN)
link("EmailMessage", "broker_id", "left", GREEN, 6.03, bottom)
link("CallLog", "broker_id", "left", GREEN, 7.95, bottom)
top = 0.07
x, y = one("User", "left", GREY)
path([(x, y), (8.03, y), (8.03, top), (3.94, top)], GREY)
for table, field, side, channel, start in [("Assignment", "assigned_by_id", "right", 3.94, top), ("Load", "created_by_id", "right", 3.94, top),
                                           ("LoadPosting", "posted_by_id", "right", 5.8, top), ("LoadPosting", "booked_by_id", "right", 5.8, top),
                                           ("TruckPosting", "posted_by_id", "right", 8.03, y), ("RecentSearch", "user_id", "left", 8.03, y),
                                           ("CallLog", "user_id", "left", 8.03, y), ("EmailMessage", "user_id", "right", 8.03, y)]:
    link(table, field, side, GREY, channel, start)
wanted = {(name, f.column) for name, m in models.items() for f in m._meta.concrete_fields if f.is_relation}
assert drawn == wanted, drawn ^ wanted
ax.text(0.07, 4.42, "PK primary key, FK foreign key, UK unique\n? may be empty\nCrow's foot: many; bar: one\nA line starts at the foreign key and ends\n"
                    "at the primary key of the other table.\nDjango's own login fields of User are\nleft out.", fontsize=5.6, style="italic", va="top", color=INK, linespacing=1.25)
out = ROOT / "docs" / "diagrams" / "erd.png"
fig.savefig(out)
print(f"drew {out.relative_to(ROOT)}: {len(tables)} tables, {sum(map(len, tables.values()))} fields, {len(drawn)} links")
