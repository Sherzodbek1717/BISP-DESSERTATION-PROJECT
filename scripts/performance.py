"""Time the load search as the board grows (report: non-functional requirement NFR6).

Uses a temporary database. Each figure is for the whole page: login check, search, decision
engine on every result, and HTML.

    python scripts/performance.py
"""

import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.core.management import call_command  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402
from django.urls import reverse  # noqa: E402

from accounts.models import User  # noqa: E402
from loadboard.models import LoadPosting  # noqa: E402

REPEATS = 20
SEARCHES = {
    "Dallas, 100 mi, any destination": {"origin": "Dallas, TX", "dh_o": 100, "dh_d": 100},
    "Dallas to Atlanta, 150 mi, van": {"origin": "Dallas, TX", "dh_o": 150, "destination": "Atlanta, GA", "dh_d": 150, "equipment": "V"},
    "Chicago, 500 mi, any destination": {"origin": "Chicago, IL", "dh_o": 500, "dh_d": 100},
}


def main():
    setup_test_environment(debug=False)  # debug off, as on a real server
    connection.creation.create_test_db(verbosity=0)
    client = Client()
    client.force_login(User.objects.create_user("perf", "perf@example.com", "x", role=User.Role.DISPATCHER))
    print("| Open loads | Search | Results | Median ms | Slowest ms |\n|---|---|---|---|---|")
    for size in (900, 5000, 20000):
        call_command("seed_marketplace", loads=size, stdout=open(os.devnull, "w"))
        for name, query in SEARCHES.items():
            times = []
            for _ in range(REPEATS + 1):
                start = time.perf_counter()
                response = client.get(reverse("load_search"), query)
                times.append((time.perf_counter() - start) * 1000)
            assert response.status_code == 200, response.status_code
            times = times[1:]  # the first request also loads templates
            print(f"| {LoadPosting.objects.filter(status='open').count():,} | {name} | {response.context['total']:,} "
                  f"| {statistics.median(times):.0f} | {max(times):.0f} |")


if __name__ == "__main__":
    main()
