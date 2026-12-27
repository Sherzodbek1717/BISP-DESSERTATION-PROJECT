"""How do the engine's recommendations change with its settings and with the distance method?

Uses the invented demo loads (same random seed every time) in a temporary database, so your own
data is not touched. The results are in the report's evaluation chapter.

    python scripts/engine_experiments.py
"""

import os
import sys
from collections import Counter
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.core.management import call_command  # noqa: E402
from django.db import connection  # noqa: E402

from engine import core  # noqa: E402
from engine.models import CompanySettings  # noqa: E402
from loadboard import geo  # noqa: E402
from loadboard.models import Equipment, LoadPosting  # noqa: E402
from loadboard.search import search_loads  # noqa: E402

VERDICTS = [core.ACCEPT, core.NEGOTIATE, core.REJECT]


def verdicts(loads, settings, deadhead=50, miles=None):
    """One recommendation per load, with the truck `deadhead` miles from every pickup."""
    return [
        core.evaluate(
            core.LoadOffer(
                rate=load.rate, loaded_miles=miles(load) if miles else load.trip_miles, deadhead_miles=deadhead,
                pickup_at=load.pickup_datetime(), delivery_at=load.stated_delivery(), team=load.team_required,
            ),
            settings,
        )
        for load in loads
    ]


def row(label, results, base=None):
    count = Counter(r.recommendation for r in results)
    shares = " | ".join(f"{count[v] * 100 / len(results):.1f}%" for v in VERDICTS)
    changed = ""
    if base:
        n = sum(a.recommendation != b.recommendation for a, b in zip(results, base))
        changed = f"{n} ({n * 100 / len(results):.1f}%)"
    print(f"| {label} | {shares} | {changed} |")


def table(title, first_column):
    print(f"\n### {title}\n\n| {first_column} | Accept | Negotiate | Reject | Changed from default |\n|---|---|---|---|---|")


def straight_line_estimate(load):
    straight = geo.straight_miles(load.origin_lat, load.origin_lon, load.destination_lat, load.destination_lon)
    return max(1, round(straight * geo.ROAD_FACTOR))


def main():
    connection.creation.create_test_db(verbosity=0)
    call_command("seed_marketplace", stdout=open(os.devnull, "w"))
    loads = list(LoadPosting.objects.exclude(rate=None).order_by("pk"))
    settings = CompanySettings.load().to_engine_settings()
    base = verdicts(loads, settings)
    print(f"{len(loads)} demo loads with a posted rate. Defaults: cost ${settings.cost_per_mile}/mi, target profit "
          f"${settings.target_profit_per_mile}/mi, band {settings.negotiate_band_pct}%, 50 deadhead miles.")

    table("Cost per mile", "Cost")
    for cost in ("1.80", "2.00", "2.20", "2.34", "2.40"):
        row(f"${cost}", verdicts(loads, replace(settings, cost_per_mile=Decimal(cost))), base)

    table("Deadhead", "Empty miles to pickup")
    for deadhead in (0, 50, 100, 150):
        row(f"{deadhead} mi", verdicts(loads, settings, deadhead), base)

    table("Negotiation band", "Band")
    for band in (5, 10, 15, 20):
        row(f"{band}%", verdicts(loads, replace(settings, negotiate_band_pct=Decimal(band))), base)

    table("Distance method", "Trip miles")
    row("Road-network table (current)", base)
    estimated = verdicts(loads, settings, miles=straight_line_estimate)
    row("Straight line x 1.17 (first version)", estimated, base)
    money = [abs(a.estimated_profit - b.estimated_profit) for a, b in zip(estimated, base)]
    flips = Counter((b.recommendation, a.recommendation) for a, b in zip(estimated, base) if a.recommendation != b.recommendation)
    print(f"\nMean change in estimated profit: ${sum(money) / len(money):,.0f} per load (largest ${max(money):,.0f}).")
    print("With the estimate instead of the table: " + ", ".join(f"{a} -> {b}: {n}" for (a, b), n in flips.most_common()))

    hos = Counter(r.hos.status for r in base)
    print(f"\nHours-of-service status at the defaults: {dict(hos)}")
    posted = sum(load.rate / load.trip_miles for load in loads) / len(loads)
    real = sum(r.real_rate_per_mile for r in base) / len(base)
    print(f"Average posted rate ${posted:.2f}/loaded mile; average real rate ${real:.2f}/mile with 50 empty miles.")
    misled = sum(
        load.rate / load.trip_miles >= settings.target_rate_per_mile and r.recommendation != core.ACCEPT
        for load, r in zip(loads, base)
    )
    looks_good = sum(load.rate / load.trip_miles >= settings.target_rate_per_mile for load in loads)
    print(f"Loads whose posted rate meets the ${settings.target_rate_per_mile}/mi target: {looks_good}; of these, "
          f"{misled} ({misled * 100 / looks_good:.1f}%) miss it once 50 empty miles are counted.")
    by_trip_length(loads, base, settings)
    best_load(settings)
    rules_only(settings)
    market_averages(settings)


def by_trip_length(loads, base, settings):
    """The same loads that look good on the posted rate, split by trip length."""
    print("\n### Loads that look good on the posted rate, with 50 empty miles\n")
    print("| Loaded miles | Look good | Miss the target | of these Negotiate | of these Reject |\n|---|---|---|---|---|")
    for label, low, high in (("Under 500", 0, 500), ("500 to 999", 500, 1000), ("1,000 and more", 1000, 10**6)):
        good = [r for load, r in zip(loads, base)
                if low <= load.trip_miles < high and load.rate / load.trip_miles >= settings.target_rate_per_mile]
        count = Counter(r.recommendation for r in good)
        missed = len(good) - count[core.ACCEPT]
        print(f"| {label} | {len(good)} | {missed} ({missed * 100 / max(len(good), 1):.1f}%) | {count[core.NEGOTIATE]} | {count[core.REJECT]} |")


def best_load(settings, radius=150):
    """Put an empty van in every city and compare the load that three simple rules would choose."""
    rules = {
        "Highest total rate": lambda r: r.posting.rate,
        "Highest posted rate per loaded mile": lambda r: r.posting.rate / r.posting.trip_miles,
        "Highest real rate per mile": lambda r: r.real_rate_per_mile,
    }
    chosen, places, choices = {name: [] for name in rules}, 0, 0
    for city, state, *_ in geo.CITIES:
        results = [r for r in search_loads({"origin": f"{city}, {state}", "dh_o": radius, "equipment": Equipment.VAN}, settings)
                   if r.verdict and r.verdict.hos.status != core.HOS_INFEASIBLE]
        if len(results) < 2:
            continue
        places, choices = places + 1, choices + len(results)
        for name, key in rules.items():
            chosen[name].append(max(results, key=key))
    best = chosen["Highest real rate per mile"]
    print(f"\n### Which load is chosen? An empty van in {places} cities, loads within {radius} miles "
          f"(on average {choices / places:.0f} to choose from)\n")
    print("| Rule | Same load as the real rate | Average real rate | Reaches the target |\n|---|---|---|---|")
    for name, picks in chosen.items():
        same = sum(a.posting.pk == b.posting.pk for a, b in zip(picks, best))
        real = sum(r.real_rate_per_mile for r in picks) / places
        target = sum(r.verdict.recommendation == core.ACCEPT for r in picks)
        print(f"| {name} | {same} ({same * 100 / places:.1f}%) | ${real:.2f} | {target} ({target * 100 / places:.1f}%) |")


def market_averages(settings):
    """What would the engine say about an average van load? Rates: DAT spot averages (November 2026: $3.05
    a mile, $0.96 more than a year earlier). Cost $2.336: American Transportation Research Institute, 2025 average."""
    print("\n### An average van load of 500 loaded and 50 empty miles\n")
    print("| Month | Rate per loaded mile | Cost per mile | Real rate | Estimated profit | Recommendation |\n|---|---|---|---|---|---|")
    for month, rate in (("November 2025", "2.09"), ("November 2026", "3.05")):
        for cost in ("2.00", "2.336"):
            r = core.evaluate(core.LoadOffer(rate=Decimal(rate) * 500, loaded_miles=500, deadhead_miles=50),
                              replace(settings, cost_per_mile=Decimal(cost)))
            sign = "-" if r.estimated_profit < 0 else ""
            print(f"| {month} | ${rate} | ${cost} | ${r.real_rate_per_mile} | {sign}${abs(r.estimated_profit):.2f} | {r.recommendation} |")


def rules_only(settings):
    """Two results that follow from the rules alone, so they hold for real loads too."""
    empties = (0, 50, 100, 150)
    print(f"\n### Posted rate per loaded mile needed to earn ${settings.target_rate_per_mile} on every mile driven\n")
    print("| Loaded miles | " + " | ".join(f"{e} empty" for e in empties) + " |\n|---|" + "---|" * len(empties))
    for loaded in (200, 500, 1000, 1500):
        print(f"| {loaded:,} | " + " | ".join(f"${core._money(settings.target_rate_per_mile * (loaded + e) / loaded)}" for e in empties) + " |")

    print(f"\n### Longest legal trip for one driver at {settings.average_speed_mph:.0f} mph with {settings.dock_hours:.0f} h at the docks\n")
    print("| Hours from pickup to delivery | Longest trip (miles) |\n|---|---|")
    for window in (12, 24, 36, 48, 72):
        longest = max(
            m for m in range(0, 4000)
            if core.minimum_transit_hours(m / settings.average_speed_mph, settings.dock_hours) <= window
        )
        print(f"| {window} | {longest:,} |")


if __name__ == "__main__":
    main()
