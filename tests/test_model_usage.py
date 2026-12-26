import os
import unittest
from pathlib import Path
from unittest.mock import patch

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from streamlit.testing.v1 import AppTest


class ModelUsageDashboardTest(unittest.TestCase):
    def test_shows_reported_tokens_and_configured_cost(self):
        response = AIMessage(
            content="Verified example",
            usage_metadata={"input_tokens": 10, "output_tokens": 4, "total_tokens": 14},
            response_metadata={"model_name": "test-model"},
        )
        model = FakeMessagesListChatModel(responses=[response])

        def run(topic, state):
            state.update(report=model.invoke(topic).content, critic="Score: 8/10")
            yield "report", "done", ""

        settings = {
            "OPENAI_API_KEY": "offline-test",
            "TAVILY_API_KEY": "offline-test",
            "ACCESS_CODE": "",
            "RESEARCH_PROVIDER": "openai",
            "RESEARCH_INPUT_USD_PER_MILLION": "2",
            "RESEARCH_OUTPUT_USD_PER_MILLION": "5",
        }
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        with patch.dict(os.environ, settings), patch("pipeline.run_research", side_effect=run):
            app = AppTest.from_file(str(app_path)).run(timeout=20)
            app.text_input(key="topic_input").set_value("Example topic")
            next(button for button in app.button if "Run Research Pipeline" in button.label).click().run(timeout=20)
        self.assertFalse(app.exception)
        self.assertEqual({metric.label: metric.value for metric in app.metric}, {
            "Input tokens": "10", "Output tokens": "4",
        })
        self.assertTrue(any("$0.000040" in caption.value for caption in app.caption))
