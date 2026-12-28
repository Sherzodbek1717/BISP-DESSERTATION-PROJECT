"""Draw the design diagrams used in docs/design.md and the report, sized to be readable on an A4 page.

    pip install -r requirements-analysis.txt
    python scripts/diagrams.py            # all of them
    python scripts/diagrams.py process-to-be
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, Polygon, Rectangle

OUT = Path(__file__).resolve().parent.parent / "docs" / "diagrams"
INK, LINE, SOFT, LANE = "#1f2937", "#4b5563", "#eef0fb", "#f3f4f6"
GREEN, AMBER, RED, BLUE = "#d9f2e0", "#fff0c2", "#fbdcdc", "#dbe7fb"
plt.rcParams["font.family"] = [name for name in ("Liberation Sans", "Arial", "DejaVu Sans") if name in {f.name for f in font_manager.fontManager.ttflist}]


class Page:
    """A drawing area measured in inches from the top left corner."""

    def __init__(self, name, width, height):
        self.name = name
        self.fig = plt.figure(figsize=(width, height), dpi=300)
        self.ax = self.fig.add_axes((0, 0, 1, 1))
        self.ax.set_xlim(0, width)
        self.ax.set_ylim(height, 0)
        self.ax.axis("off")

    def text(self, x, y, text, size=7.6, ha="center", va="center", **kw):
        self.ax.text(x, y, text, fontsize=size, ha=ha, va=va, color=kw.pop("color", INK), linespacing=1.15, zorder=5, **kw)

    def box(self, x, y, text, w=0.98, h=0.52, fill="white", size=7.6, bold=False, edge=LINE):
        self.ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.06",
                                         fc=fill, ec=edge, lw=0.9, zorder=3))
        self.text(x, y, text, size, weight="bold" if bold else "normal")

    def diamond(self, x, y, text, w=0.5, h=0.5, size=7.6, label=None):
        self.ax.add_patch(Polygon([(x - w / 2, y), (x, y - h / 2), (x + w / 2, y), (x, y + h / 2)], fc=SOFT, ec=LINE, lw=0.9, zorder=3))
        if label:
            self.text(x, y, "×", 11, weight="bold")
            self.text(label[0], label[1], text, size, ha=label[2] if len(label) > 2 else "center")
        else:
            self.text(x, y, text, size)

    def event(self, x, y, label, end=False, dy=0.24):
        self.ax.add_patch(Circle((x, y), 0.1, fc="white", ec=INK, lw=2.4 if end else 1, zorder=3))
        self.text(x, y + dy, label, 7.2)

    def arrow(self, *points, label=None, at=None, dashed=False, both=False, ha="center"):
        style = dict(color=LINE, lw=0.9, linestyle="--" if dashed else "-", zorder=2)
        if len(points) > 2:
            self.ax.plot([p[0] for p in points[:-1]], [p[1] for p in points[:-1]], solid_joinstyle="round", **style)
        self.ax.annotate("", xy=points[-1], xytext=points[-2], zorder=2,
                         arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color=LINE, lw=0.9, shrinkA=0, shrinkB=0,
                                         mutation_scale=8, linestyle="--" if dashed else "-"))
        if label:
            self.text(*at, label, 7.2, ha=ha, bbox=dict(fc="white", ec="none", pad=0.6))

    def lane(self, name, top, bottom, width, fill="white"):
        self.ax.add_patch(Rectangle((0.03, top), width - 0.06, bottom - top, fc=fill, ec=LINE, lw=0.9, zorder=0))
        self.ax.add_patch(Rectangle((0.03, top), 0.27, bottom - top, fc=LANE, ec=LINE, lw=0.9, zorder=1))
        self.text(0.165, (top + bottom) / 2, name, 8, rotation=90, weight="bold")

    def note(self, x, y, number):
        self.ax.add_patch(Circle((x, y), 0.085, fc="#c62828", ec="white", lw=0.8, zorder=6))
        self.ax.text(x, y + 0.004, str(number), fontsize=7, color="white", ha="center", va="center", weight="bold", zorder=7)

    def save(self):
        self.fig.savefig(OUT / f"{self.name}.png")
        plt.close(self.fig)


def process_as_is():
    p = Page("process-as-is", 6.3, 4.4)
    p.lane("Dispatcher", 0.03, 2.65, 6.3)
    p.lane("Broker", 2.65, 3.5, 6.3)
    p.lane("Driver", 3.5, 4.37, 6.3)
    p.event(0.62, 0.55, "Truck\nis empty", dy=0.27)
    p.box(1.65, 0.55, "Search several\nload boards in\nseparate tabs")
    p.box(2.85, 0.55, "Work out rate\nper mile by hand")
    p.diamond(3.95, 0.55, "Worth it?\n(a guess)", label=(3.95, 0.96))
    p.box(5.3, 0.55, "Copy broker\ndetails, write an\nemail or call", w=1.05)
    p.box(5.3, 3.07, "Offer or refuse\na rate", w=1.05)
    p.diamond(3.95, 1.5, "Booked?", label=(3.95, 1.86))
    p.box(2.85, 1.5, "Re-type the load\ninto a spreadsheet")
    p.box(1.65, 1.5, "Send details to\nthe driver in a\nchat app")
    p.box(1.65, 3.93, "Drive, and send\nupdates and POD\nin the chat")
    p.box(3.95, 2.3, "Look through\nchats for status\nand POD")
    p.box(2.75, 2.3, "Work out profit\nin a spreadsheet,\nif at all")
    p.event(1.75, 2.24, "Week ends", end=True)
    p.arrow((0.72, 0.55), (1.16, 0.55))
    p.arrow((2.14, 0.55), (2.36, 0.55))
    p.arrow((3.34, 0.55), (3.7, 0.55))
    p.arrow((4.2, 0.55), (4.775, 0.55), label="yes", at=(4.42, 0.46))
    p.arrow((3.95, 0.3), (3.95, 0.14), (1.65, 0.14), (1.65, 0.29), label="no", at=(2.85, 0.14))
    p.arrow((5.3, 0.81), (5.3, 2.81))
    p.arrow((4.775, 3.07), (4.62, 3.07), (4.62, 1.5), (4.2, 1.5))
    p.arrow((3.95, 1.25), (3.95, 1.14), (1.65, 1.14), (1.65, 0.81), label="no", at=(2.85, 1.14))
    p.arrow((3.7, 1.5), (3.34, 1.5), label="yes", at=(3.54, 1.41))
    p.arrow((2.36, 1.5), (2.14, 1.5))
    p.arrow((1.16, 1.5), (0.75, 1.5), (0.75, 3.93), (1.16, 3.93))
    p.arrow((2.14, 3.93), (3.95, 3.93), (3.95, 2.56))
    p.arrow((3.46, 2.3), (3.24, 2.3))
    p.arrow((2.26, 2.24), (1.85, 2.24))
    for x, y, n in [(2.12, 0.3, 1), (3.32, 0.3, 2), (3.32, 1.25, 3), (2.12, 1.25, 4), (4.42, 2.05, 4), (3.22, 2.05, 5)]:
        p.note(x, y, n)
    p.save()


def process_to_be():
    p = Page("process-to-be", 6.3, 5.0)
    p.lane("Dispatcher", 0.03, 1.75, 6.3)
    p.lane("Sean AI", 1.75, 3.4, 6.3, fill="#f7f8fe")
    p.lane("Broker", 3.4, 4.15, 6.3)
    p.lane("Driver", 4.15, 4.97, 6.3)
    p.event(0.62, 0.55, "Truck\nis empty", dy=0.27)
    p.box(1.5, 0.55, "Enter location\nand press\nSearch", w=0.95)
    p.box(1.5, 2.15, "Score each load:\nAccept, Negotiate,\nor Reject", fill=SOFT, w=1.02)
    p.box(2.75, 0.55, "Choose a load", w=0.95)
    p.box(2.75, 2.15, "Draft email or call\nscript with target\nand lowest rate", fill=SOFT, w=1.08)
    p.box(3.97, 0.55, "Check the draft,\nthen send or call", w=0.95)
    p.box(3.97, 3.78, "Agree or refuse\nthe rate", w=0.95)
    p.diamond(5.45, 0.55, "Booked?", label=(5.74, 0.36, "left"))
    p.box(5.45, 1.38, "Press Book, then\npick driver and truck", w=1.2)
    p.box(5.45, 2.25, "Save load, close\nposting, message\nthe driver", fill=SOFT, w=1.1)
    p.box(5.45, 4.55, "Tap In transit and\nDelivered, send\nPOD photo", w=1.1)
    p.box(2.75, 3.02, "Update board,\ndashboard, and\nweekly report", fill=SOFT, w=1.0)
    p.event(1.5, 2.96, "Week ends,\nreport is ready", end=True, dy=0.27)
    p.arrow((0.72, 0.55), (1.025, 0.55))
    p.arrow((1.5, 0.81), (1.5, 1.89))
    p.arrow((2.01, 2.15), (2.12, 2.15), (2.12, 0.55), (2.275, 0.55))
    p.arrow((2.75, 0.81), (2.75, 1.89))
    p.arrow((3.29, 2.15), (3.4, 2.15), (3.4, 0.55), (3.495, 0.55))
    p.arrow((3.97, 0.81), (3.97, 3.52))
    p.arrow((4.445, 3.78), (4.65, 3.78), (4.65, 0.55), (5.2, 0.55))
    p.arrow((5.45, 0.3), (5.45, 0.14), (2.75, 0.14), (2.75, 0.29), label="no", at=(4.1, 0.14))
    p.arrow((5.45, 0.8), (5.45, 1.12), label="yes", at=(5.6, 0.95))
    p.arrow((5.45, 1.64), (5.45, 1.99))
    p.arrow((5.45, 2.51), (5.45, 4.29))
    p.arrow((4.9, 4.55), (2.75, 4.55), (2.75, 3.28))
    p.arrow((2.25, 2.96), (1.6, 2.96))
    p.save()


def engine_decision():
    p = Page("engine-decision", 6.3, 6.35)
    x = 2.35
    p.box(x, 0.3, "Load offer: rate, loaded miles, empty miles,\npickup and delivery times", w=3.3, h=0.42, fill=LANE)
    p.box(x, 0.98, "Real rate per mile = rate ÷ (loaded + empty miles)", w=3.3, h=0.36)
    p.box(x, 1.7, "Cost = total miles × cost per mile. Profit = rate − cost.\nTarget rate = total miles × (cost + target profit),\nrounded up to the next $25", w=3.3, h=0.6)
    p.box(x, 2.6, "Legal time needed = driving time + 30-minute break after\n8 hours + 10 hours off after each 11 hours of driving\n+ loading and unloading", w=3.3, h=0.6)
    p.diamond(x, 3.5, "Fits the delivery window and\nthe driver's 70-hour cycle?", w=2.9, h=0.72)
    p.diamond(x, 4.42, "Real rate at or above\nthe target per mile?", w=2.9, h=0.72)
    p.diamond(x, 5.34, "Rate within 15% of\nthe target rate?", w=2.9, h=0.72)
    p.box(5.15, 3.5, "REJECT\nThe schedule is not legal", w=1.75, h=0.46, fill=RED)
    p.box(5.15, 4.42, "ACCEPT", w=1.75, h=0.46, fill=GREEN, bold=True)
    p.box(5.15, 5.34, "NEGOTIATE\nCounter-offer = target rate", w=1.75, h=0.46, fill=AMBER)
    p.box(x, 6.1, "REJECT: too far below the target", w=2.4, h=0.32, fill=RED)
    p.text(5.15, 6.1, "Every result also lists its reasons, and warns of\na loss, too many empty miles, or little spare time.", 7.2, style="italic")
    for a, b in [(0.51, 0.8), (1.16, 1.4), (2.0, 2.3), (2.9, 3.14)]:
        p.arrow((x, a), (x, b))
    p.arrow((x, 3.86), (x, 4.06), label="yes, or times not given", at=(x + 0.1, 3.95), ha="left")
    p.arrow((x, 4.78), (x, 4.98), label="no", at=(x + 0.1, 4.87), ha="left")
    p.arrow((x, 5.7), (x, 5.94), label="no", at=(x + 0.1, 5.8), ha="left")
    for y, label in [(3.5, "no"), (4.42, "yes"), (5.34, "yes")]:
        p.arrow((x + 1.45, y), (4.275, y), label=label, at=(4.03, y - 0.1))
    p.save()


def architecture():
    p = Page("architecture", 6.3, 5.0)
    w = 4.75
    layers = [("Presentation", 0.03, 1.0), ("Application", 1.12, 2.15), ("Business logic", 2.27, 3.72), ("Data", 3.84, 4.97)]
    for name, top, bottom in layers:
        p.ax.add_patch(Rectangle((0.03, top), w, bottom - top, fc="#f9fafb", ec=LINE, lw=0.9, zorder=0))
        p.ax.add_patch(Rectangle((0.03, top), 0.27, bottom - top, fc=LANE, ec=LINE, lw=0.9, zorder=1))
        p.text(0.165, (top + bottom) / 2, name, 7.8, rotation=90, weight="bold")
    p.ax.add_patch(Rectangle((5.0, 0.03), 1.27, 4.94, fc="white", ec=LINE, lw=0.9, linestyle="--", zorder=0))
    p.text(5.635, 0.24, "External services\n(all optional)", 7.6, weight="bold")
    p.box(1.95, 0.52, "Web pages in the browser\nDjango templates, Bootstrap 5,\nChart.js", w=2.5, h=0.62, fill="white")
    p.box(4.0, 0.52, "Telegram chat\n(drivers)", w=1.2, h=0.62)
    p.box(1.15, 1.64, "Views\nrole checked on\nevery page", w=1.25, h=0.62)
    p.box(2.6, 1.64, "JSON API\nevaluate, search,\nbooked loads", w=1.25, h=0.62)
    p.box(4.0, 1.64, "Bot handlers\ntelegram_bot/", w=1.2, h=0.62)
    p.box(1.08, 2.62, "Decision engine\nengine/core.py", w=1.25, h=0.46, fill=SOFT)
    p.box(2.48, 2.62, "Load, truck search\nloadboard/search.py", w=1.3, h=0.46, fill=SOFT)
    p.box(3.98, 2.62, "Dispatch rules\ndispatch/services.py", w=1.3, h=0.46, fill=SOFT)
    p.box(1.08, 3.35, "AI Co-Pilot\ncopilot/ai.py", w=1.25, h=0.46, fill=SOFT)
    p.box(2.48, 3.35, "Analytics\nanalytics/metrics.py", w=1.3, h=0.46, fill=SOFT)
    p.box(3.98, 3.35, "Distances\nloadboard/geo.py", w=1.3, h=0.46, fill=SOFT)
    p.box(1.95, 4.4, "Relational database\nSQLite by default, PostgreSQL supported", w=2.7, h=0.62)
    p.box(4.0, 4.4, "Files\nPOD photos", w=1.2, h=0.62)
    p.box(5.635, 1.64, "Telegram\nBot API", w=1.0, h=0.5)
    p.box(5.635, 2.55, "Email server\n(SMTP)", w=1.0, h=0.5)
    p.box(5.635, 3.35, "Claude API\n(Anthropic)", w=1.0, h=0.5)
    p.arrow((1.15, 0.83), (1.15, 1.33), both=True)
    p.arrow((2.6, 0.83), (2.6, 1.33), both=True)
    p.arrow((4.6, 0.52), (5.635, 0.52), (5.635, 1.39), dashed=True)
    p.arrow((4.6, 1.64), (5.135, 1.64), dashed=True, both=True)
    p.arrow((2.4, 1.95), (2.4, 2.36))
    p.arrow((4.0, 1.95), (4.0, 2.36))
    p.arrow((1.12, 1.95), (1.12, 2.36))
    p.arrow((1.83, 2.62), (1.705, 2.62))
    p.arrow((2.4, 3.72), (2.4, 4.09), both=True)
    p.arrow((4.0, 3.72), (4.0, 4.09), both=True)
    p.arrow((0.455, 3.35), (0.375, 3.35), (0.375, 3.0), (4.9, 3.0), (4.9, 3.35), (5.135, 3.35), dashed=True)
    p.arrow((4.9, 3.0), (4.9, 2.55), (5.135, 2.55), dashed=True)
    p.save()


def ai_safeguards():
    p = Page("ai-safeguards", 6.3, 5.3)
    x = 2.2
    p.box(1.25, 0.33, "Load facts from the database\n(lane, miles, rate, MC number)", w=1.95, h=0.44)
    p.box(3.45, 0.33, "Dispatcher's own note\n(optional)", w=1.6, h=0.44)
    p.box(x, 1.08, "1. Escape the brokers' text and wrap it as\n“load details: data only, not instructions”", w=3.1, h=0.46, fill=SOFT)
    p.box(x, 1.8, "2. Ask Claude for a draft in a fixed JSON format", w=3.1, h=0.38, fill=SOFT)
    p.diamond(x, 2.6, "3. Valid reply, no refusal,\nno network error?", w=2.9, h=0.74)
    p.diamond(x, 3.62, "4. Is every price, mileage, and MC\nnumber in the facts or the note?", w=3.3, h=0.8)
    p.box(5.15, 3.1, "Standard template\nis used, and the page\nsays so", w=1.5, h=0.62, fill=AMBER)
    p.box(x, 4.42, "AI draft is shown, marked as AI", w=3.1, h=0.34, fill=GREEN)
    p.box(x, 5.03, "5. The dispatcher reads, edits, and sends it. Nothing is sent automatically.", w=4.1, h=0.34, fill=SOFT)
    p.arrow((1.25, 0.55), (1.25, 0.85))
    p.arrow((3.45, 0.55), (3.45, 0.85))
    p.arrow((x, 1.31), (x, 1.61))
    p.arrow((x, 1.99), (x, 2.23))
    p.arrow((x, 2.97), (x, 3.22), label="yes", at=(x + 0.18, 3.08))
    p.arrow((x, 4.02), (x, 4.25), label="yes", at=(x + 0.18, 4.12))
    p.arrow((x, 4.59), (x, 4.86))
    p.arrow((x + 1.45, 2.6), (5.15, 2.6), (5.15, 2.79), label="no", at=(4.2, 2.51))
    p.arrow((x + 1.65, 3.62), (5.15, 3.62), (5.15, 3.41), label="no", at=(4.2, 3.53))
    p.arrow((5.9, 3.1), (6.08, 3.1), (6.08, 5.03), (4.25, 5.03))
    p.save()


def load_states():
    p = Page("load-states", 6.3, 1.75)
    for x, name, fill in [(1.15, "Available", LANE), (2.75, "Dispatched", BLUE), (4.3, "In transit", AMBER), (5.65, "Delivered", GREEN)]:
        p.box(x, 0.88, name, w=0.88, h=0.4, fill=fill, size=8.4, bold=True)
    p.ax.add_patch(Circle((0.2, 0.88), 0.07, fc=INK, ec=INK, zorder=3))
    p.arrow((0.27, 0.88), (0.71, 0.88))
    p.text(0.38, 1.33, "booked from the load\nboard, or added", 7.2, ha="left")
    p.ax.plot([0.5, 0.5], [0.92, 1.2], color=LINE, lw=0.5, linestyle=":")
    p.arrow((1.59, 0.8), (2.31, 0.8))
    p.text(1.95, 0.45, "assign driver\nand truck", 7.2)
    p.arrow((2.31, 0.97), (1.59, 0.97))
    p.text(1.95, 1.22, "unassign", 7.2)
    p.arrow((3.19, 0.8), (3.86, 0.8))
    p.text(3.52, 0.45, "picked up (web\nor Telegram)", 7.2)
    p.arrow((3.86, 0.97), (3.19, 0.97))
    p.text(3.52, 1.22, "correction", 7.2)
    p.arrow((4.74, 0.88), (5.21, 0.88))
    p.text(4.98, 0.45, "delivered (web\nor Telegram)", 7.2)
    p.text(5.65, 1.33, "driver and truck are\nfree, POD requested", 7.2)
    p.save()


def navigation_map():
    p = Page("navigation-map", 6.3, 4.62)
    p.box(3.15, 0.25, "Log in or register", w=1.6, h=0.32, fill=LANE, bold=True)
    columns = [
        ("Marketplace", "+ manager (view)", ["Search Loads", "   Load details", "   Book load", "Search Trucks", "My Truck Posts"]),
        ("AI Co-Pilot", "dispatcher, admin", ["Email broker", "Mailbox", "Call Assistant", "Calls"]),
        ("My Fleet", "+ manager (view)", ["Status Board", "Booked Loads", "   New load offer", "   Assign, status, POD", "Drivers", "Trucks", "Broker Directory"]),
        ("Analytics", "manager, admin", ["Dashboard", "Weekly report"]),
        ("Admin", "admin", ["Users", "Engine Settings"]),
        ("Broker pages", "broker", ["My Load Posts", "   Post a load", "Search Trucks"]),
    ]
    p.ax.plot([0.55, 5.75], [0.62, 0.62], color=LINE, lw=0.9, zorder=2)
    p.ax.plot([3.15, 3.15], [0.41, 0.62], color=LINE, lw=0.9, zorder=2)
    for i, (title, role, pages) in enumerate(columns):
        x = 0.55 + i * 1.04
        p.arrow((x, 0.62), (x, 0.8))
        p.box(x, 1.0, title, w=0.95, h=0.36, fill=SOFT, bold=True)
        p.text(x, 1.29, role, 6.8, style="italic")
        for j, page in enumerate(pages):
            sub = page.startswith("   ")
            p.box(x + (0.06 if sub else 0), 1.62 + j * 0.4, page.strip().replace("Assign, status, POD", "Assign, status,\nPOD"),
                  w=0.83 if sub else 0.95, h=0.32, size=7, edge="#9ca3af" if sub else LINE)
    p.text(3.15, 4.42, "Dispatchers and administrators can use the pages of the first three groups. "
                       "A manager can open the\nmarketplace and fleet pages but cannot change, book, or post anything.", 7.2, style="italic")
    p.save()


def erd_core():
    """Main tables with their key fields. scripts/erd.py generates the full diagram from the models."""
    p = Page("erd-core", 6.3, 5.75)
    tables = {
        "Driver": (0.82, 0.72, "name\nphone\nstatus\ntelegram_chat_id"),
        "Assignment": (2.5, 0.72, "load, driver, truck\nassigned_at\nactive"),
        "Truck": (4.12, 0.72, "unit_number\ntruck_type\nstatus"),
        "TruckPosting": (5.6, 0.72, "origin, destination\navailable_from, _to\nequipment"),
        "ProofOfDelivery": (0.82, 2.35, "file\noriginal_name\nuploaded_at"),
        "Load": (2.5, 2.35, "origin, destination\npickup_at, delivery_at\nrate\nloaded_miles\ndeadhead_miles\nstatus"),
        "LoadPosting": (4.12, 2.35, "origin, destination\ntrip_miles\nequipment, weight\nrate\npickup_date\nstatus"),
        "CallLog": (5.6, 2.02, "outcome\nrate_quoted\nnotes"),
        "EmailMessage": (5.6, 3.12, "subject, body\nai_written\nstatus"),
        "Broker": (2.5, 3.95, "name (unique)\nmc_number\ncontact details\ncity, state"),
        "User": (0.82, 3.95, "username, email\nrole\ncompany_name\nmc_number"),
        "RecentSearch": (0.82, 5.27, "kind\nquery"),
        "CompanySettings": (2.5, 5.27, "cost_per_mile\ntarget_profit_per_mile\nnegotiate_band_pct, ..."),
    }
    edge = {}
    for name, (x, y, fields) in tables.items():
        w, h = 1.22, 0.25 + 0.123 * (fields.count("\n") + 1) + 0.07
        top = y - h / 2
        p.ax.add_patch(Rectangle((x - w / 2, top), w, h, fc="white", ec=LINE, lw=0.9, zorder=3))
        p.ax.add_patch(Rectangle((x - w / 2, top), w, 0.23, fc=SOFT, ec=LINE, lw=0.9, zorder=3))
        p.text(x, top + 0.117, name, 7.8, weight="bold")
        p.text(x - w / 2 + 0.06, top + 0.27, fields, 6.9, ha="left", va="top")
        edge[name] = dict(l=(x - w / 2, y), r=(x + w / 2, y), t=(x, top), b=(x, top + h))

    def link(points, one, many, many_text="*", one_text="1"):
        """A line with 1 at the first end and * at the other; 0..1 marks an optional link."""
        p.ax.plot([q[0] for q in points], [q[1] for q in points], color=LINE, lw=0.9, zorder=2)
        p.text(*one, one_text, 7.6, weight="bold")
        p.text(*many, many_text, 7.6 if many_text != "*" else 10, weight="bold")

    link([edge["Driver"]["r"], edge["Assignment"]["l"]], (1.5, 0.63), (1.83, 0.65))
    link([edge["Truck"]["l"], edge["Assignment"]["r"]], (3.44, 0.63), (3.18, 0.65))
    link([edge["Truck"]["r"], edge["TruckPosting"]["l"]], (4.86, 0.63), (4.93, 0.85), one_text="0..1")
    link([edge["Driver"]["b"], edge["ProofOfDelivery"]["t"]], (0.97, 1.2), (0.92, 1.93), one_text="0..1")
    link([edge["Load"]["t"], edge["Assignment"]["b"]], (2.58, 1.77), (2.6, 1.17))
    link([edge["Load"]["l"], edge["ProofOfDelivery"]["r"]], (1.83, 2.26), (1.5, 2.28))
    link([edge["Load"]["r"], edge["LoadPosting"]["l"]], (3.21, 2.26), (3.41, 2.26), "0..1", "0..1")
    link([edge["Broker"]["t"], edge["Load"]["b"]], (2.58, 3.49), (2.6, 2.98))
    link([(3.11, 3.8), (4.12, 3.8), edge["LoadPosting"]["b"]], (3.24, 3.71), (4.22, 2.98), one_text="0..1")
    link([(4.73, 2.02), (4.99, 2.02)], (4.86, 1.93), (4.92, 2.15), one_text="0..1")
    link([(4.73, 2.6), (4.86, 2.6), (4.86, 3.12), (4.99, 3.12)], (4.86, 2.51), (4.93, 3.05), one_text="0..1")
    link([(3.11, 4.0), (5.6, 4.0), edge["EmailMessage"]["b"]], (3.24, 3.91), (5.7, 3.55), one_text="0..1")
    link([(3.11, 4.2), (6.27, 4.2), (6.27, 2.02), (6.21, 2.02)], (3.24, 4.11), (6.24, 1.88), one_text="0..1")
    link([edge["User"]["b"], edge["RecentSearch"]["t"]], (0.9, 4.42), (0.92, 4.93))
    p.text(4.75, 5.1, "User is also linked to Load, LoadPosting,\nTruckPosting, Assignment, EmailMessage, and\nCallLog, to record who did what.\nCompanySettings holds one row.", 7.2, style="italic")
    p.save()


def use_cases():
    p = Page("use-cases", 6.3, 4.12)
    p.ax.add_patch(Rectangle((0.98, 0.04), 4.32, 3.76, fc="#fafbff", ec=INK, lw=1.1, zorder=0))
    p.text(3.14, 0.18, "Sean AI", 8.4, weight="bold")
    left = ["Judge a load offer", "Search loads", "Book a load", "Email brokers", "Prepare and log a call",
            "Browse the broker directory", "Assign driver and truck", "Post an empty truck"]
    right = ["Update the status in Telegram", "Send the delivery photo", "View the dashboard", "View the weekly report",
             "Change the engine settings", "Manage users and roles", "Post a load"]
    w, h = 1.88, 0.29
    at = {name: (2.03, 0.47 + i * 0.376) for i, name in enumerate(left)}
    at |= {name: (4.25, 0.47 + i * 0.376) for i, name in enumerate(right)}
    at["Search trucks"] = (3.14, 0.47 + 8 * 0.376)
    for name, (x, y) in at.items():
        p.ax.add_patch(Ellipse((x, y), w, h, fc=SOFT, ec=LINE, lw=0.9, zorder=3))
        p.text(x, y, name, 7.4)

    def actor(x, y, name):
        """A stick figure whose arms are at height y."""
        p.ax.add_patch(Circle((x, y - 0.17), 0.07, fc="white", ec=INK, lw=1, zorder=4))
        for a, b in [((x, y - 0.1), (x, y + 0.1)), ((x - 0.12, y - 0.03), (x + 0.12, y - 0.03)),
                     ((x, y + 0.1), (x - 0.09, y + 0.24)), ((x, y + 0.1), (x + 0.09, y + 0.24))]:
            p.ax.plot([a[0], b[0]], [a[1], b[1]], color=INK, lw=1, zorder=4)
        p.text(x, y + 0.33, name, 7.8, weight="bold")

    def line(*points):
        p.ax.plot([q[0] for q in points], [q[1] for q in points], color="#9097a3", lw=0.6, zorder=1)

    actor(0.36, 1.82, "Dispatcher")
    hand = (0.6, 1.79)
    for name in left:
        line(hand, (at[name][0] - w / 2, at[name][1]))
    x, y = at["Search trucks"]
    line(hand, (1.05, y), (x - w / 2, y))
    for name, y, cases in [("Driver", 0.69, right[:2]), ("Manager", 1.54, right[2:4]), ("Administrator", 2.34, right[2:6]), ("Broker", 3.19, right[6:])]:
        actor(5.83, y, name)
        for case in cases:
            line((5.65, y - 0.03), (at[case][0] + w / 2, at[case][1]))
    x, y = at["Search trucks"]
    line((5.65, 3.16), (x + w / 2, y))
    for lower, label in [(1, "«include»"), (2, "«extend»")]:  # searching judges every load; a search may end in a booking
        y = 0.47 + lower * 0.376
        p.arrow((2.66, y - 0.108), (2.66, y - 0.268), dashed=True)
        p.text(2.72, y - 0.188, label, 6, ha="left")
    p.text(3.14, 3.97, "Everyone except the driver logs in first. An administrator can use every web function. A manager can also\n"
                       "search loads and view the fleet without changing anything.", 6.8, style="italic")
    p.save()


def booking_sequence():
    p = Page("booking-sequence", 6.3, 4.28)
    people = [("Dispatcher", 0.55, AMBER), ("Sean AI (web)", 1.94, SOFT), ("Decision engine", 3.05, SOFT),
              ("Broker", 3.98, AMBER), ("Telegram bot", 4.89, SOFT), ("Driver", 5.79, AMBER)]
    at = {name: x for name, x, _ in people}
    for name, x, fill in people:
        p.ax.plot([x, x], [0.34, 4.26], color="#9ca3af", lw=0.8, linestyle="--", zorder=1)
        p.box(x, 0.19, "", w=0.87, h=0.3, fill=fill)
        p.text(x, 0.225, name, 7.4, va="baseline", weight="bold")
    web = "Sean AI (web)"
    messages = [
        ("Dispatcher", web, "Search loads near the truck", False), (web, "Decision engine", "Judge each load", False),
        ("Decision engine", web, "Recommendation", True), (web, "Dispatcher", "Results with the real rate", True),
        ("Dispatcher", web, "Open Email or Call Assistant", False), (web, "Dispatcher", "Draft, target, lowest rate", True),
        ("Dispatcher", "Broker", "Email or phone call", False), ("Broker", "Dispatcher", "Agreed rate", True),
        ("Dispatcher", web, "Book at the agreed rate", False), (web, web, "Create the load and close the posting", False),
        ("Dispatcher", web, "Assign driver and truck", False), (web, "Telegram bot", "Inform the driver", False),
        ("Telegram bot", "Driver", "Load, button", False), ("Driver", "Telegram bot", "Status, photo", False),
        ("Telegram bot", web, "Change the status, store the photo", False), (web, "Dispatcher", "Board and reports updated", True),
    ]
    for i, (sender, receiver, text, reply) in enumerate(messages):
        a, b, y = at[sender], at[receiver], 0.6 + i * 0.235
        if sender == receiver:
            p.arrow((a, y - 0.05), (a + 0.22, y - 0.05), (a + 0.22, y + 0.06), (a, y + 0.06))
            p.text(a + 0.27, y, text, 7.2, ha="left", bbox=dict(fc="white", ec="none", pad=0.4))
        else:
            p.arrow((a, y), (b, y), dashed=reply)
            middle = 3.515 if text == "Inform the driver" else (a + b) / 2  # between two lifelines, not on one
            p.text(middle, y - 0.075, text, 7.2, bbox=dict(fc="white", ec="none", pad=0.2))
    p.save()


DIAGRAMS = {"process-as-is": process_as_is, "process-to-be": process_to_be, "engine-decision": engine_decision,
            "architecture": architecture, "ai-safeguards": ai_safeguards, "load-states": load_states, "navigation-map": navigation_map, "erd-core": erd_core,
            "use-cases": use_cases, "booking-sequence": booking_sequence}

if __name__ == "__main__":
    for name in sys.argv[1:] or DIAGRAMS:
        DIAGRAMS[name]()
        print("drew", OUT / f"{name}.png")
