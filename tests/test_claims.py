import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from claims import FIGURE, FOUND, MISSING, PARTLY, UNCITED, UNREAD, check_claims, feedback_for
from evaluation import compare, score_claims
from pipeline import edited_queries, run_research
from sample_report import example_results

URL = "https://example.org/a"
PAGES = [{"url": URL, "text": "Rail trips rose by 12% in 2021. Bus trips did not change."}]


def labels(report, pages=PAGES):
    return [claim.label for claim in check_claims(report, pages)]


class ClaimTests(unittest.TestCase):
    def test_each_label(self):
        for report, label in (
            (f"Rail trips rose by 12% in 2021. [A]({URL})", FOUND),
            (f"Rail trips rose by 21% in 2021. [A]({URL})", FIGURE),
            (f"Bus trips did change. [A]({URL})", PARTLY),
            (f"Volcanoes shape coastlines. [A]({URL})", MISSING),
            ("Rail trips rose. [B](https://example.org/b)", UNREAD),
            ("Rail trips rose by 12%.", UNCITED),
        ):
            with self.subTest(report=report):
                self.assertEqual(labels(report), [label])

    def test_a_link_covers_earlier_sentences_but_not_later_ones(self):
        claims = check_claims(f"Rail trips rose by 12%. Bus trips did not change. [A]({URL}) Trams grew by 5%.", PAGES)
        self.assertEqual([(claim.url, claim.label) for claim in claims], [(URL, FOUND), (URL, FOUND), ("", UNCITED)])

    def test_headings_and_source_lists_are_not_statements(self):
        self.assertEqual(labels(f"# Rail in 2021\n\n## Sources\n\n- [Rail 2021]({URL})\n\n## Citation check\n\n1 of 1 links."), [])

    def test_thousands_separators_match_and_decimals_stay_whole(self):
        pages = [{"url": URL, "text": "The survey covered 1204 adults and cost 3.5 million."}]
        self.assertEqual(labels(f"The survey covered 1,204 adults. [A]({URL})", pages), [FOUND])
        self.assertEqual(labels(f"The survey cost 5 million. [A]({URL})", pages), [FIGURE])

    def test_published_scores(self):
        counts = score_claims.score()
        self.assertEqual((counts[True][FOUND], counts[False][FOUND]), (6, 5))

    def test_sample_shows_a_figure_that_does_not_match(self):
        sample = example_results()
        self.assertIn(FIGURE, [claim.label for claim in check_claims(sample["report"], sample["pages"])])

    def test_feedback_lists_only_problems(self):
        self.assertEqual(feedback_for(check_claims(f"Rail trips rose by 12% in 2021. [A]({URL})", PAGES)), "")
        self.assertIn("Rail trips rose by 21%", feedback_for(check_claims(f"Rail trips rose by 21%. [A]({URL})", PAGES)))


class PipelineTests(unittest.TestCase):
    def test_revision_is_told_which_statements_did_not_match(self):
        agents = MagicMock()
        agents.revision_chain.stream.return_value = ["# Final"]
        state = {"plan": ["q"], "search": "s", "search_results": "r", "reader": "n", "pages": PAGES,
                 "draft": f"Rail trips rose by 21%. [A]({URL})", "critic": "Good."}
        with patch.dict("sys.modules", agents=agents):
            list(run_research("rail", state))
        self.assertIn(f"{FIGURE}: Rail trips rose by 21%.", agents.revision_chain.stream.call_args[0][0]["feedback"])

    def test_pause_stops_before_any_search(self):
        agents = MagicMock()
        agents.planner_chain.invoke.return_value = "one\ntwo"
        state = {}
        with patch.dict("sys.modules", agents=agents), patch("pipeline.web_search") as search:
            list(run_research("rail", state, pause_after_plan=True))
        search.assert_not_called()
        self.assertEqual(state, {"plan": ["one", "two"]})

    def test_edited_searches_are_bounded(self):
        self.assertEqual(edited_queries(" a \n\nb\nc\nd"), ["a", "b", "c"])
        self.assertEqual(edited_queries(" \n "), [])


class ComparisonTests(unittest.TestCase):
    def test_questions_are_usable(self):
        self.assertEqual(len({question["topic"] for question in compare.QUESTIONS}), 20)
        self.assertTrue(all(question["facts"] for question in compare.QUESTIONS))

    def test_run_saves_carries_on_and_summarises(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "results.json"
            with patch("sys.argv", ["compare", "--limit", "1", "--out", str(out)]), patch("builtins.print") as shown, \
                    patch.object(compare, "with_pipeline", return_value=("CFC 1987 1989", [])) as pipeline, \
                    patch.object(compare, "with_one_call", return_value=("1987", [])):
                compare.main()
                compare.main()
            pipeline.assert_called_once()
            row, = json.loads(out.read_text(encoding="utf-8")).values()
        self.assertEqual(row["pipeline"]["facts"], 1)
        self.assertIn("| 1.00 | 0.33 |", shown.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
