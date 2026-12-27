"""Let six dispatchers press Book on the same load at the same moment, 60 times (report: NFR4).

Uses a temporary database of the configured kind: SQLite by default, PostgreSQL when the POSTGRES_*
variables are set. Your own data is not touched.

    python scripts/booking_race.py
    python scripts/booking_race.py --deferred   (SQLite as in the first version, without the early write lock)
"""

import argparse
import logging
import os
import sys
import tempfile
import threading
from collections import Counter
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection, connections  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402
from django.urls import reverse  # noqa: E402
from django.utils import timezone  # noqa: E402

from accounts.models import User  # noqa: E402
from dispatch.models import Load  # noqa: E402
from loadboard.models import Equipment, LoadPosting  # noqa: E402

ROUNDS, PEOPLE = 60, 6


def post_load(broker, number):
    posting = LoadPosting(posted_by=broker, company_name="Race Broker", reference=f"RACE-{number}", equipment=Equipment.VAN,
                          weight_lbs=30000, rate=Decimal("2500"), pickup_date=timezone.localdate() + timedelta(days=1))
    posting.set_origin("Dallas, TX")
    posting.set_destination("Atlanta, GA")
    posting.save()
    return posting


def press_book(client, url, barrier, answers):
    try:
        barrier.wait()  # everybody starts together
        response = client.post(url, {"rate": "2500", "dh_o": "10"})
        if response.status_code >= 500:
            answers.append("server error")
        else:
            answers.append("refused with a message" if "search" in response["Location"] else "booked")
    finally:
        connection.close()


def race():
    broker = User.objects.create_user("broker", "broker@example.com", role=User.Role.BROKER)
    clients = []
    for number in range(PEOPLE):
        client = Client(raise_request_exception=False)
        client.force_login(User.objects.create_user(f"d{number}", f"d{number}@example.com", role=User.Role.DISPATCHER))
        clients.append(client)

    answers, booked_once = [], 0
    for number in range(ROUNDS):
        posting = post_load(broker, number)
        url, barrier = reverse("book_load", args=[posting.pk]), threading.Barrier(PEOPLE)
        threads = [threading.Thread(target=press_book, args=(c, url, barrier, answers)) for c in clients]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        booked_once += Load.objects.filter(reference=posting.reference).count() == 1
    return Counter(answers), booked_once


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--deferred", action="store_true", help="SQLite only: do not take the write lock at the start.")
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)  # the server errors are counted, not printed
    setup_test_environment()
    database = connection.settings_dict
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        if connection.vendor == "sqlite":
            database["TEST"]["NAME"] = str(Path(folder) / "race.sqlite3")
            if args.deferred:
                database["OPTIONS"].pop("transaction_mode", None)
        name = database["NAME"]
        connection.creation.create_test_db(verbosity=0, autoclobber=True)
        try:
            answers, booked_once = race()
        finally:
            connection.creation.destroy_test_db(name, verbosity=0)
            connections.close_all()
    print(f"{connection.vendor}: {ROUNDS} loads, {PEOPLE} dispatchers each, {ROUNDS * PEOPLE} requests")
    print(f"loads booked exactly once: {booked_once} of {ROUNDS}")
    for answer in ("booked", "refused with a message", "server error"):
        print(f"{answer}: {answers[answer]}")


if __name__ == "__main__":
    main()
