"""Tests for pharma-news/check_models.py — the retired-model warning.

Run:  python3 -m unittest discover -s tests -t tests
"""

import datetime as dt
import io
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import fixtures as F

cm = F.load_check_models()

# Shortened copy of the table layout on Google's deprecations page.
PAGE = """
## Models
{% table %}
  * Model
  * Release date
  * Shutdown date
  * Recommended replacement

  ---

  * `model-current`
  * November 12, 2026
  * No shutdown date announced
  * 

  ---

  * `model-rerouted`
  * June 17, 2025
  * December 1, 2026
  * `model-current` (the endpoint automatically routes API requests to `model-current`.)

  ---

  * `model-rerouted-undated`
  * August 13, 2026
  * N/A
  * `model-current` (the endpoint is not shutting down and automatically routes API requests)

  ---

  * `model-ending`
  * October 13, 2026
  * December 15, 2026
  * `model-current` (Effective December 15, 2026, API requests will automatically route.)

  ---

  * `model-later`
  * May 7, 2026
  * May 7, 2027
  * `model-current`
{% /table %}
"""

TODAY = dt.date(2026, 12, 7)


class TestProblems(unittest.TestCase):
    def check(self, model, today=TODAY):
        return cm.problems(cm.parse_deprecations(PAGE), [model], today, 30)

    def test_header_is_not_a_model(self):
        self.assertEqual(sorted(cm.parse_deprecations(PAGE)),
                         ["model-current", "model-ending", "model-later",
                          "model-rerouted", "model-rerouted-undated"])

    def test_healthy_and_distant_models_are_quiet(self):
        self.assertEqual(self.check("model-current"), [])
        self.assertEqual(self.check("model-later"), [])

    def test_rerouted_models_are_reported_with_the_replacement(self):
        for name in ("model-rerouted", "model-rerouted-undated"):
            [msg] = self.check(name)
            self.assertIn("another model", msg)
            self.assertIn("model-current", msg)

    def test_upcoming_shutdown_warns_ahead_of_time(self):
        [msg] = self.check("model-ending")
        self.assertIn("2026-12-15", msg)
        self.assertEqual(self.check("model-ending", today=dt.date(2026, 10, 20)), [])

    def test_unlisted_model_is_reported(self):
        [msg] = self.check("model-typo")
        self.assertIn("not on Google's list", msg)


class TestMain(unittest.TestCase):
    def run_main(self, **fetch):
        out = io.StringIO()
        with mock.patch.object(cm, "fetch_page", **fetch), \
             mock.patch.object(cm, "model_chain", return_value=["model-current"]), \
             redirect_stdout(out), redirect_stderr(out):
            return cm.main(), out.getvalue()

    def test_ok(self):
        self.assertEqual(self.run_main(return_value=PAGE)[0], 0)

    def test_changed_page_layout_fails(self):
        self.assertEqual(self.run_main(return_value="# redesigned")[0], 1)

    def test_moved_page_fails_but_an_outage_does_not(self):
        def error(code):
            return urllib.error.HTTPError(cm.PAGE, code, "x", {}, io.BytesIO())
        self.assertEqual(self.run_main(side_effect=error(404))[0], 1)
        self.assertEqual(self.run_main(side_effect=error(503))[0], 0)
        self.assertEqual(self.run_main(side_effect=urllib.error.URLError("down"))[0], 0)


if __name__ == "__main__":
    unittest.main()
