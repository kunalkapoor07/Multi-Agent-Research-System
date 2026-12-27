import os
import unittest
from pathlib import Path
from unittest.mock import patch

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from streamlit.testing.v1 import AppTest


def fake_model(name, input_tokens, output_tokens):
    response = AIMessage(
        content="Verified example",
        usage_metadata={
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
        },
        response_metadata={"model_name": name},
    )
    return FakeMessagesListChatModel(responses=[response])


class ModelUsageDashboardTest(unittest.TestCase):
    def setUp(self):
        settings = {
            "OPENAI_API_KEY": "offline-test",
            "TAVILY_API_KEY": "offline-test",
            "ACCESS_CODE": "",
            "RESEARCH_PROVIDER": "openai",
            "RESEARCH_INPUT_USD_PER_MILLION": "2",
            "RESEARCH_OUTPUT_USD_PER_MILLION": "5",
        }
        self.enterContext(patch.dict(os.environ, settings))

    def start_research(self, run):
        self.enterContext(patch("pipeline.run_research", side_effect=run))
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        app = AppTest.from_file(str(app_path)).run(timeout=20)
        app.text_input(key="topic_input").set_value("Example topic")
        next(button for button in app.button if "Run Research Pipeline" in button.label).click().run(timeout=20)
        return app

    def test_shows_reported_tokens_and_configured_cost(self):
        model = fake_model("test-model", 10, 4)

        def run(topic, state, pause_after_plan=False):
            state.update(report=model.invoke(topic).content, critic="Score: 8/10")
            yield "report", "done", ""

        app = self.start_research(run)
        self.assertFalse(app.exception)
        self.assertEqual({metric.label: metric.value for metric in app.metric}, {
            "Input tokens": "10", "Output tokens": "4",
        })
        self.assertTrue(any("$0.000040" in caption.value for caption in app.caption))

    def test_withholds_single_rate_estimate_when_retry_uses_another_model(self):
        first = fake_model("test-primary", 10, 4)
        second = fake_model("test-fallback", 20, 8)

        def run(topic, state, pause_after_plan=False):
            if "plan" not in state:
                first.invoke(topic)
                state["plan"] = [topic]
                yield "plan", "done", ""
                raise RuntimeError("Temporary test failure")
            state.update(report=second.invoke(topic).content, critic="Score: 8/10")
            yield "report", "done", ""

        app = self.start_research(run)
        self.assertTrue(any("$0.000040" in caption.value for caption in app.caption))
        next(button for button in app.button if button.label == "Try again").click().run(timeout=20)

        self.assertFalse(app.exception)
        self.assertEqual({metric.label: metric.value for metric in app.metric}, {
            "Input tokens": "30", "Output tokens": "12",
        })
        captions = [caption.value for caption in app.caption]
        self.assertTrue(any("test-fallback, test-primary" in caption for caption in captions))
        self.assertTrue(any("Cost estimate unavailable" in caption for caption in captions))
        self.assertFalse(any("Estimated model cost" in caption for caption in captions))
