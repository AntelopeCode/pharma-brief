"""Tests for pharma-news/set_schedule.py — rewriting the workflow schedule.

Run:  python3 -m unittest discover -s tests
"""

import unittest

import fixtures as F

ss = F.load_set_schedule()


WORKFLOW = """on:
  schedule:
    # note
    - cron: "30 3 * * 1-5"
    - cron: "30 3 * * 6"
  workflow_dispatch:
env:
  TZ: "Europe/Rome"
"""


class TestRewriteWorkflow(unittest.TestCase):
    def test_writes_three_attempts_in_the_timezone(self):
        out = ss.rewrite_workflow(WORKFLOW, 2, 17, "America/New_York")
        for cron in ("17 2 * * *", "47 3 * * *", "17 5 * * *"):
            self.assertIn(f'- cron: "{cron}"\n      timezone: "America/New_York"', out)
        self.assertNotIn("30 3", out)
        self.assertIn('  TZ: "America/New_York"', out)
        self.assertEqual(ss.rewrite_workflow(out, 2, 17, "America/New_York"), out)

    def test_unexpected_workflow_is_refused(self):
        with self.assertRaises(ValueError):
            ss.rewrite_workflow("name: x\n", 2, 17, "Europe/Rome")

    def test_real_workflow_is_rewritable(self):
        ss.rewrite_workflow(ss.WORKFLOW.read_text(encoding="utf-8"), 2, 17, "Europe/Rome")


if __name__ == "__main__":
    unittest.main()
