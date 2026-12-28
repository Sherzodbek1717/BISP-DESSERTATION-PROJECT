"""Compare the decision engine with real dispatcher decisions (report: comparison with real decisions).

Console output is plain ASCII so it also works when redirected to a file on Windows.

Usage (from the project folder, virtual environment active):
    python manage.py validate_engine loads.csv
    python manage.py validate_engine loads.csv --cost-per-mile 2.10 --out results.csv

The CSV needs one row per real load offer, with these columns (any order, header names as shown):
    rate, loaded_miles, deadhead_miles, dispatcher_decision
and optionally:
    pickup, delivery, origin, destination, equipment, reason, driver_hours_left

`dispatcher_decision` is accept, negotiate or reject (A / N / R also work). Dates may be written as
2026-12-01, 01/12/2026 or with a time (2026-12-01 08:00). A date without a time is read as 08:00 for
pickup and 17:00 for delivery. Rows that cannot be read are listed and skipped, never guessed.

Excel separates the values with semicolons where the comma is the decimal sign; such files work too.
"""

import csv
import math
import re
from collections import Counter
from datetime import datetime, time
from decimal import Decimal, InvalidOperation

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from engine.core import ACCEPT, NEGOTIATE, REJECT, EngineSettings, LoadOffer, evaluate
from engine.models import CompanySettings

CLASSES = [ACCEPT, NEGOTIATE, REJECT]
ALIASES = {"a": ACCEPT, "accept": ACCEPT, "accepted": ACCEPT, "book": ACCEPT, "booked": ACCEPT,
           "n": NEGOTIATE, "negotiate": NEGOTIATE, "counter": NEGOTIATE, "negotiated": NEGOTIATE,
           "r": REJECT, "reject": REJECT, "rejected": REJECT, "pass": REJECT, "passed": REJECT}
DATE_FORMATS = ["%Y-%m-%d %H:%M", "%Y-%m-%d", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%d.%m.%Y %H:%M", "%d.%m.%Y",
                "%m/%d/%Y %H:%M"]


def parse_when(text, default_time):
    text = (text or "").strip()
    if not text:
        return None
    for fmt in DATE_FORMATS:
        try:
            value = datetime.strptime(text, fmt)
        except ValueError:
            continue
        if "%H" not in fmt:
            value = datetime.combine(value.date(), default_time)
        return timezone.make_aware(value)
    raise ValueError(f"unreadable date '{text}'")


def number(row, key, kind=Decimal, required=True):
    raw = re.sub(r"[$\s]", "", row.get(key) or "")
    raw = re.sub(r",(\d{1,2})$", r".\1", raw).replace(",", "")  # "5,5" is five and a half; "2,200" is two thousand
    if not raw:
        if required:
            raise ValueError(f"missing {key}")
        return None
    try:
        return kind(raw)
    except (InvalidOperation, ValueError):
        raise ValueError(f"{key} is not a number: '{raw}'")


def cohens_kappa(matrix, n):
    """Agreement beyond chance between two raters (1 = perfect, 0 = no better than chance)."""
    observed = sum(matrix[c][c] for c in CLASSES) / n
    expected = sum(
        (sum(matrix[c].values()) / n) * (sum(matrix[r][c] for r in CLASSES) / n) for c in CLASSES
    )
    return None if expected == 1 else (observed - expected) / (1 - expected)


def wilson_interval(successes, n, z=1.96):
    """95% confidence interval for a proportion (better than the normal approximation for small n)."""
    if n == 0:
        return 0.0, 0.0
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


class Command(BaseCommand):
    help = "Run real load offers through the decision engine and compare with the dispatcher's decisions."

    def add_arguments(self, parser):
        parser.add_argument("csv_path")
        parser.add_argument("--cost-per-mile", type=Decimal, help="Override the saved benchmark for this run.")
        parser.add_argument("--target-profit", type=Decimal, help="Override the target profit per mile.")
        parser.add_argument("--out", help="Write every row with the engine's result to this CSV file.")

    def handle(self, *args, csv_path, cost_per_mile=None, target_profit=None, out=None, **options):
        saved = CompanySettings.load()
        settings = EngineSettings(
            cost_per_mile=cost_per_mile or saved.cost_per_mile,
            target_profit_per_mile=target_profit if target_profit is not None else saved.target_profit_per_mile,
            negotiate_band_pct=saved.negotiate_band_pct,
            max_deadhead_pct=saved.max_deadhead_pct,
            average_speed_mph=saved.average_speed_mph,
            dock_hours=saved.dock_hours,
        )
        try:
            with open(csv_path, newline="", encoding="utf-8-sig") as handle:
                separator = ";" if ";" in handle.readline() else ","
                handle.seek(0)
                rows = list(csv.DictReader(handle, delimiter=separator))
        except FileNotFoundError:
            raise CommandError(f"File not found: {csv_path}")
        except UnicodeDecodeError:
            raise CommandError("The file cannot be read. In Excel, save it as 'CSV UTF-8 (Comma delimited)'.")
        if not rows:
            raise CommandError("The CSV has no data rows.")
        rows = [{(k or "").strip().lower().replace(" ", "_"): (v or "") for k, v in row.items()} for row in rows]
        # Spreadsheets export their empty formatted rows too; those are not data.
        rows = [(line, row) for line, row in enumerate(rows, start=2) if any(v.strip() for v in row.values())]
        if not rows:
            raise CommandError("The CSV has no data rows.")

        target = settings.target_rate_per_mile
        matrix = {r: Counter() for r in CLASSES}  # matrix[dispatcher][engine]
        results, skipped = [], []
        for line, row in rows:  # line 1 is the header
            try:
                decision = ALIASES.get(row.get("dispatcher_decision", "").strip().lower())
                if decision is None:
                    raise ValueError(f"dispatcher_decision must be accept, negotiate or reject, got "
                                     f"'{row.get('dispatcher_decision', '')}'")
                offer = LoadOffer(
                    rate=number(row, "rate"),
                    loaded_miles=number(row, "loaded_miles", int),
                    deadhead_miles=number(row, "deadhead_miles", int, required=False) or 0,
                    pickup_at=parse_when(row.get("pickup"), time(8, 0)),
                    delivery_at=parse_when(row.get("delivery"), time(17, 0)),
                    driver_hours_available=number(row, "driver_hours_left", float, required=False),
                )
                verdict = evaluate(offer, settings)
            except ValueError as exc:
                skipped.append((line, str(exc)))
                continue
            matrix[decision][verdict.recommendation] += 1
            results.append({**row, "line": line, "dispatcher": decision, "engine": verdict.recommendation,
                            "agree": decision == verdict.recommendation,
                            "posted_rate_per_mile": round(offer.rate / offer.loaded_miles, 2),
                            "posted_rate_reaches_target": offer.rate >= target * offer.loaded_miles,
                            "real_rate_reaches_target": offer.rate >= target * offer.total_miles,
                            "real_rate_per_mile": verdict.real_rate_per_mile,
                            "estimated_profit": verdict.estimated_profit, "hos": verdict.hos.status,
                            "engine_reason": " ".join(verdict.reasons)})

        n = len(results)
        if not n:
            for line, why in skipped:
                self.stderr.write(f"Row {line}: {why}")
            raise CommandError("No usable rows.")
        agree = sum(r["agree"] for r in results)
        low, high = wilson_interval(agree, n)
        kappa = cohens_kappa(matrix, n)
        w = self.stdout.write
        w(f"Engine settings: cost ${settings.cost_per_mile}/mi, target profit ${settings.target_profit_per_mile}/mi, "
          f"band {settings.negotiate_band_pct}%")
        w(f"Loads compared: {n}" + (f" ({len(skipped)} skipped)" if skipped else ""))
        w(f"Agreement: {agree}/{n} = {agree / n:.1%} (95% CI {low:.1%} to {high:.1%})")
        w(f"Cohen's kappa: {kappa:.2f}" if kappa is not None else "Cohen's kappa: not defined (one class only)")
        looks_good = [r for r in results if r["posted_rate_reaches_target"]]
        missed = sum(not r["real_rate_reaches_target"] for r in looks_good)
        w(f"Posted rate reaches the ${target}/mi target: {len(looks_good)} loads; {missed} of them miss it "
          f"once the empty miles are counted")
        w("")
        w("Confusion matrix (rows = dispatcher, columns = engine):")
        w(f"{'':>12}" + "".join(f"{c:>12}" for c in CLASSES))
        for r in CLASSES:
            w(f"{r:>12}" + "".join(f"{matrix[r][c]:>12}" for c in CLASSES))
        w("")
        disagreements = [r for r in results if not r["agree"]]
        if disagreements:
            w(f"Disagreements ({len(disagreements)}), to discuss in the report:")
            for r in disagreements:
                where = f"{r.get('origin', '')} -> {r.get('destination', '')}".strip(" ->")
                w(f"  row {r['line']}: {where or 'load'}: dispatcher {r['dispatcher']}, engine {r['engine']}"
                  f" (real ${r['real_rate_per_mile']}/mi, HOS {r['hos']})"
                  + (f"; dispatcher's reason: {r['reason']}" if r.get("reason") else ""))
        for line, why in skipped:
            self.stderr.write(f"Skipped row {line}: {why}")
        if out:
            fields = list(results[0].keys())
            with open(out, "w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
                writer.writeheader()
                writer.writerows(results)
            w(f"\nWrote {out}")
