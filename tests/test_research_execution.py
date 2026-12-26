import sys
from threading import Barrier
import unittest
from unittest.mock import MagicMock, patch

from pipeline import SearchError, _run_searches, _search_queries, run_research


def search_result(query):
    return f"Title: {query}\nURL: https://example.org/{query}\nContent: Source material"


class ResearchExecutionTests(unittest.TestCase):
    def test_plan_is_bounded_and_deduplicates_queries(self):
        response = "1. first\n- FIRST\n* second\n3) third\nfourth"
        self.assertEqual(_search_queries("topic", response), ["first", "second", "third"])

    def test_blank_plan_falls_back_to_normalized_topic(self):
        self.assertEqual(_search_queries("  my\n topic  ", "\n"), ["my topic"])

    def test_searches_start_in_parallel_and_assemble_in_plan_order(self):
        queries = ["first", "second", "third"]
        ready = Barrier(len(queries), timeout=5)

        def search(query):
            ready.wait()
            return search_result(query)

        with patch("pipeline.web_search", side_effect=search):
            summary, results = _run_searches({"plan": queries})

        self.assertIn("3 of 3", summary)
        self.assertEqual(results.split("\n\n---\n\n"), [search_result(query) for query in queries])

    def test_retry_reuses_completed_searches_after_failure(self):
        state = {"plan": ["empty", "retry"]}

        def search(query):
            if query == "empty":
                return "No results found."
            raise SearchError("Temporary failure.")

        with patch("pipeline.web_search", side_effect=search):
            with self.assertRaisesRegex(SearchError, "Temporary failure"):
                _run_searches(state)

        with patch("pipeline.web_search", return_value=search_result("retry")) as repeat:
            summary, results = _run_searches(state)

        repeat.assert_called_once_with("retry")
        self.assertIn("1 of 2", summary)
        self.assertEqual(results, search_result("retry"))

    def test_partial_results_survive_search_failure(self):
        state = {"plan": ["working", "failing"]}

        def search(query):
            if query == "failing":
                raise SearchError("Temporary failure.")
            return search_result(query)

        with patch("pipeline.web_search", side_effect=search):
            summary, results = _run_searches(state)

        self.assertEqual(summary, "1 of 2 planned searches returned sources. 1 failed.")
        self.assertEqual(results, search_result("working"))

    def test_empty_results_can_be_retried(self):
        state = {"plan": ["retry"]}
        with patch("pipeline.web_search", return_value="No results found."):
            with self.assertRaisesRegex(SearchError, "found nothing"):
                _run_searches(state)

        with patch("pipeline.web_search", return_value=search_result("retry")):
            _, results = _run_searches(state)

        self.assertEqual(results, search_result("retry"))

    def test_pipeline_checkpoints_plan_before_search_and_reuses_it(self):
        agents = MagicMock()
        agents.planner_chain.invoke.return_value = "evidence"
        state = {"reader": "Existing notes", "pages": [], "draft": "Draft", "critic": "Review", "report": "Report"}
        with patch.dict(sys.modules, {"agents": agents}):
            with patch("pipeline.web_search", side_effect=SearchError("Temporary failure.")):
                events = run_research("topic", state)
                self.assertEqual(next(events), ("plan", "running", ""))
                self.assertEqual(next(events), ("plan", "done", ""))
                self.assertEqual(next(events), ("search", "running", ""))
                with self.assertRaises(SearchError):
                    next(events)

            with patch("pipeline.web_search", return_value=search_result("evidence")):
                self.assertEqual(
                    list(run_research("topic", state)),
                    [("search", "running", ""), ("search", "done", "")],
                )
        agents.planner_chain.invoke.assert_called_once_with({"topic": "topic"})


if __name__ == "__main__":
    unittest.main()
