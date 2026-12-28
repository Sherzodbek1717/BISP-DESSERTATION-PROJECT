"""Tests for scripts/analyse_survey.py on a tiny synthetic export (not real survey data)."""

import contextlib
import csv
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path

from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parent.parent
HAS_MATPLOTLIB = importlib.util.find_spec("matplotlib") is not None

HEADER = [
    "Timestamp",
    "1. I am 18 or older, I have read the information above and I agree to take part.",
    "2. What is your role?",
    "3. Do you work with US trucking loads?",
    "4. How many trucks do you dispatch or own?",
    "7. Which tools do you use to find loads?",
    "10. When you judge if a rate is good, do you include the empty (deadhead) miles to the pickup?",
    "13. What takes the most time in your working day?",
    "14. How useful would each feature be? [Load search that shows if each load is profitable after deadhead (Accept / Negotiate / Reject)]",
    "14. How useful would each feature be? [AI that writes the email to the broker for you]",
    "18. What is the most you would pay per month?",
]
ROWS = [
    ["t", "Yes, I agree", "Owner-operator", "Yes", "11 or more trucks", "DAT One, An AI tool (e.g. Neblo AI, Numeo AI)", "Always", "Calling brokers", "5", "3", "$25-75"],
    ["t", "Yes, I agree", "Dispatcher (company or independent)", "Yes", "2 to 5 trucks", "DAT One, Emails from brokers, Facebook groups", "Sometimes", "", "4", "2", "Only if free"],
    ["t", "Yes, I agree", "Dispatcher (company or independent)", "No", "1 truck", "DAT One", "Always", "", "5", "5", "Only if free"],
    ["t", "No", "", "", "", "", "", "", "", "", ""],
]


@unittest.skipUnless(HAS_MATPLOTLIB, "matplotlib not installed (pip install -r requirements-analysis.txt)")
class AnalyseSurveyTests(SimpleTestCase):
    def run_script(self):
        spec = importlib.util.spec_from_file_location("analyse_survey", ROOT / "scripts" / "analyse_survey.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        folder = Path(tempfile.mkdtemp())
        with open(folder / "export.csv", "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(HEADER)
            writer.writerows(ROWS)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = module.main([str(folder / "export.csv"), "--out", str(folder / "out")])
        return code, (folder / "out")

    def test_counts_only_valid_responses(self):
        code, out = self.run_script()
        self.assertEqual(code, 0)
        summary = (out / "summary.md").read_text(encoding="utf-8")
        self.assertIn("Responses received: 4. Valid (consented and work with US loads): **2**.", summary)
        self.assertIn("| 2 to 5 trucks | 1 (50.0%) |", summary)
        self.assertIn("| $25–75 | 1 (50.0%) |", summary)  # "$25-75" with a hyphen still matches
        self.assertIn("Small: 1 respondents. Larger: 1 respondents.", summary)
        # An option that contains a comma is counted once, and unknown answers go to Other.
        self.assertIn("| An AI tool (e.g. Neblo AI, Numeo AI) | 1 (50.0%) |", summary)
        self.assertIn("| Other | 1 (50.0%) |", summary)
        self.assertIn("| AI that writes the email to the broker for you | 2.50 | 2 | 0% |", summary)
        self.assertTrue((out / "features.png").exists())
        self.assertIn("- Calling brokers", (out / "quotes.md").read_text(encoding="utf-8"))
