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

    def test_critic_receives_source_evidence_and_failed_audit_is_retryable(self):
        agents = MagicMock()
        agents.critic_chain.stream.return_value = ["Score: 7/10"]
        agents.revision_chain.stream.side_effect = lambda inputs: iter(["Final with evidence"])
        state = {
            "plan": ["topic"], "search": "sources", "search_results": "search result",
            "reader": "reader summary", "pages": [{"url": "https://example.org/study", "text": "Measured outcome"}],
            "draft": "draft",
        }
        with patch.dict(sys.modules, {"agents": agents}):
            with patch("pipeline.append_citation_audit", side_effect=RuntimeError("audit failed")):
                with self.assertRaisesRegex(RuntimeError, "audit failed"):
                    list(run_research("topic", state))
            self.assertNotIn("report", state)
            self.assertIn("Measured outcome", agents.critic_chain.stream.call_args.args[0]["research"])
            list(run_research("topic", state))
            self.assertIn("Citation check", state["report"])
        self.assertEqual(agents.critic_chain.stream.call_count, 1)
        self.assertEqual(agents.revision_chain.stream.call_count, 2)

    def test_completed_checkpoint_does_not_import_live_agents(self):
        state = {"search": "sources", "reader": "notes", "draft": "draft", "critic": "review", "report": "finished"}
        with patch.dict(sys.modules, {"agents": None}):
            self.assertEqual(list(run_research("topic", state)), [])


if __name__ == "__main__":
    unittest.main()
