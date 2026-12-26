import json
import unittest
from unittest.mock import patch

import requests

from pipeline import _run_searches
from tools import SearchError


def search_response():
    response = requests.Response()
    response.status_code = 200
    evidence = {"title": "Evidence", "url": "https://example.org/evidence", "content": "Source material"}
    response._content = json.dumps({"results": [evidence]}).encode()
    return response


class SearchTimeoutTests(unittest.TestCase):
    @patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"})
    def test_slow_request_uses_explicit_timeout_and_partial_results_survive(self):
        def request(method, url, **kwargs):
            if json.loads(kwargs["data"])["query"] == "slow":
                raise requests.exceptions.ReadTimeout()
            return search_response()

        state = {"plan": ["slow", "working"]}
        with patch.object(requests.Session, "request", side_effect=request) as send:
            summary, results = _run_searches(state)

        self.assertEqual(send.call_count, 2)
        self.assertEqual({call.kwargs["timeout"] for call in send.call_args_list}, {15})
        self.assertEqual(summary, "1 of 2 planned searches returned sources. 1 failed.")
        self.assertIn("https://example.org/evidence", results)
        self.assertEqual(set(state["completed_searches"]), {"working"})

    @patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"})
    def test_timeout_is_retryable_when_it_leaves_no_sources(self):
        state = {"plan": ["slow"]}
        with patch.object(requests.Session, "request", side_effect=requests.exceptions.ReadTimeout()):
            with self.assertRaises(SearchError):
                _run_searches(state)

        with patch.object(requests.Session, "request", return_value=search_response()) as send:
            summary, results = _run_searches(state)

        send.assert_called_once()
        self.assertIn("1 of 1", summary)
        self.assertIn("https://example.org/evidence", results)
