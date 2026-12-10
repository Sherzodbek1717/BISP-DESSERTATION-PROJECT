"""Tests for the engine validation command (report Section 8.2)."""

import csv
import io
import tempfile
from pathlib import Path

from django.core.management import CommandError, call_command
from django.test import TestCase

from engine.management.commands.validate_engine import cohens_kappa, wilson_interval

HEADER = ["origin", "destination", "pickup", "delivery", "rate", "loaded_miles", "deadhead_miles",
          "dispatcher_decision", "reason"]
ROWS = [
    ["Dallas, TX", "Atlanta, GA", "2026-12-01", "2026-12-03", "2500", "1000", "0", "accept", ""],
    ["Dallas, TX", "Memphis, TN", "2026-12-01", "2026-12-03", "$2,200", "1000", "0", "N", ""],
    ["Houston, TX", "Chicago, IL", "01/12/2026", "03/12/2026", "1500", "1000", "0", "accept", "regular broker"],
    ["Bad", "Row", "2026-12-01", "2026-12-03", "abc", "1000", "0", "reject", ""],
]


class ValidateEngineTests(TestCase):
    def run_command(self, rows=ROWS, *args):
        folder = tempfile.mkdtemp()
        path = Path(folder) / "loads.csv"
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(HEADER)
            writer.writerows(rows)
        out, err = io.StringIO(), io.StringIO()
        call_command("validate_engine", str(path), *args, stdout=out, stderr=err)
        return out.getvalue(), err.getvalue(), folder

    def test_agreement_matrix_and_disagreements(self):
        out, err, _ = self.run_command()
        self.assertIn("Loads compared: 3 (1 skipped)", out)
        self.assertIn("Agreement: 2/3 = 66.7%", out)
        self.assertIn("row 4: Houston, TX -> Chicago, IL: dispatcher accept, engine reject", out)
        self.assertIn("dispatcher's reason: regular broker", out)
        self.assertIn("Skipped row 5: rate is not a number: 'abc'", err)

    def test_settings_override_changes_result(self):
        out, _, _ = self.run_command(ROWS[:1], "--cost-per-mile", "2.40")
        self.assertIn("cost $2.40/mi", out)
        self.assertIn("Agreement: 0/1", out)  # $2.50/mi no longer meets a $2.90 target

    def test_results_file(self):
        folder = tempfile.mkdtemp()
        target = Path(folder) / "results.csv"
        self.run_command(ROWS, "--out", str(target))
        with open(target, encoding="utf-8") as handle:
            written = list(csv.DictReader(handle))
        self.assertEqual([r["engine"] for r in written], ["accept", "negotiate", "reject"])

    def test_blank_rows_are_ignored(self):
        out, err, _ = self.run_command(ROWS[:1] + [[""] * len(HEADER)] * 5)
        self.assertIn("Loads compared: 1\n", out)
        self.assertEqual(err, "")

    def test_no_usable_rows(self):
        with self.assertRaises(CommandError):
            self.run_command([ROWS[3]])

    def test_statistics(self):
        perfect = {"accept": {"accept": 5}, "negotiate": {"negotiate": 3}, "reject": {"reject": 2}}
        from collections import Counter
        matrix = {k: Counter(v) for k, v in perfect.items()}
        self.assertAlmostEqual(cohens_kappa(matrix, 10), 1.0)
        low, high = wilson_interval(8, 10)
        self.assertTrue(0.49 < low < 0.5 and 0.94 < high < 0.95)
