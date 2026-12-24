"""Tests for engine/checks.py — article text and the figure check (offline).

Run:  python3 -m unittest discover -s tests -t tests
"""

import unittest
from unittest import mock

import fixtures as F

checks = F.load_checks()


def item(title, summary="", link="https://pub.example/a"):
    return {"title": title, "summary": summary, "link": link}


class TestFigures(unittest.TestCase):
    ITEMS = [item("Sales jump 163% to top seller", "Deal worth US$1.5bn across twelve markets"),
             item("Other story", "Costs 2,400 euros")]

    def run_check(self, line, **kw):
        return checks.unmatched_figures(line, self.ITEMS, kw.pop("articles", {}), **kw)

    def test_found_figures_including_words_and_other_formats(self):
        self.assertEqual(self.run_check("Sales rose 163%, a $1.5 billion deal in 12 markets [1]"), (3, []))

    def test_wrong_figure_is_reported_as_written(self):
        self.assertEqual(self.run_check("A $3 billion deal [1]")[1], ["$3 billion"])

    def test_figure_must_be_in_the_source_cited_on_that_line(self):
        self.assertEqual(self.run_check("Sales rose 163% [2]")[1], ["163%"])
        self.assertEqual(self.run_check("Costs 2400 euros [1] [2]")[1], [])
        self.assertEqual(self.run_check("Costs 2,400 euros [2]\nSo 163% matters")[1], ["163%"])
        self.assertEqual(self.run_check("Costs 2,400 euros [1, 2]")[1], [])

    def test_page_text_and_calendar_count_as_sources(self):
        self.assertEqual(self.run_check("Up 45% [2]", articles={2: "rose 45 per cent"})[1], [])
        self.assertEqual(self.run_check("Decision on the 18th, 25 sites [2]", extra="25 sites")[1], [])

    def test_names_labels_years_and_small_counts_are_not_figures(self):
        line = "### 2. GLP-1 and RGB-17 in Phase 3, 2 filings in Q4 2027, a 1st for CD19 [1]"
        self.assertEqual(self.run_check(line), (0, []))

    def test_subtitle_and_sources_list_are_ignored(self):
        text = "*Window: last 24 hours · 160 articles*\n## Sources\n1. 999% thing"
        self.assertEqual(self.run_check(text), (0, []))


class TestFalseAlarmsAndQualifiers(unittest.TestCase):
    ITEMS = [item("Vaccine trial with 27k participants", "weight loss of 25.7% was seen"),
             item("AstraZeneca to buy Rhythm in deal worth up to $11.2bn")]

    def missing(self, line):
        return checks.unmatched_figures(line, self.ITEMS, {})[1]

    def test_thousands_written_as_k(self):
        self.assertEqual(self.missing("A ~27,000-person trial [1]"), [])

    def test_over_x_is_supported_by_a_slightly_higher_figure(self):
        self.assertEqual(self.missing("Weight loss of over 25% [1]"), [])
        self.assertEqual(self.missing("Weight loss of 25% [1]"), ["25%"])
        self.assertEqual(self.missing("Weight loss of over 24% [1]"), ["24%"])

    def test_dates_and_time_windows_are_skipped(self):
        self.assertEqual(self.missing("Filing before December 31, two deals within 24 hours [1]"), [])

    def test_dropped_up_to_is_reported(self):
        self.assertEqual(checks.dropped_up_to("An $11.2 billion buyout [2]", self.ITEMS, {}), ["$11.2 billion"])
        self.assertEqual(checks.dropped_up_to("A buyout worth up to $11.2 billion [2]", self.ITEMS, {}), [])


class TestArticles(unittest.TestCase):
    PAGE = ("<script><p>" + "junk " * 200 + "</p></script><p>short</p><p>"
            + "The trial met its goal in adults &amp; teenagers. " * 20 + "</p>")

    def test_keeps_prose_only(self):
        text = checks.extract_text(self.PAGE)
        self.assertIn("adults & teenagers", text)
        self.assertNotIn("junk", text)
        self.assertNotIn("short", text)

    def test_thin_page_is_not_an_article(self):
        self.assertEqual(checks.extract_text("<p>Please accept cookies to continue reading this page now.</p>"), "")

    def test_only_cited_openable_sources_are_fetched(self):
        items = [item("a"), item("b", link="https://news.google.com/rss/x"), item("uncited")]
        with mock.patch.object(checks, "fetch_article", return_value="text") as fetch:
            self.assertEqual(checks.read_articles("x [1] [2] [9]", items), {1: "text"})
        self.assertEqual(fetch.call_count, 1)


if __name__ == "__main__":
    unittest.main()
