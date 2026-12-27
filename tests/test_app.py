import os
import unittest
from pathlib import Path
from unittest.mock import patch

from starlette.testclient import TestClient
from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


class AppSmokeTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "ACCESS_CODE": "",
                    "ANTHROPIC_API_KEY": "",
                    "OPENAI_API_KEY": "",
                    "TAVILY_API_KEY": "",
                },
            )
        )

    def test_vercel_entrypoint_reports_healthy_after_startup(self):
        from asgi import app

        with TestClient(app) as client:
            response = client.get("/_stcore/health")

        self.assertEqual(response.status_code, 200)

    def test_missing_keys_keep_research_from_starting(self):
        app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
        self.assertFalse(app.exception)

        app.text_input(key="topic_input").set_value("ResearchMind smoke test")
        app.button[0].click().run()

        self.assertFalse(app.exception)
        self.assertIn("Missing settings", app.error[0].value)
        self.assertFalse(app.session_state.running)

    def test_access_code_gates_the_research_form(self):
        with patch.dict(os.environ, {"ACCESS_CODE": "test-code"}):
            app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
            self.assertFalse(app.exception)
            self.assertEqual([widget.label for widget in app.text_input], ["Access Code"])

            app.text_input[0].set_value("test-code")
            app.button[0].click().run()

        self.assertFalse(app.exception)
        self.assertEqual(app.text_input(key="topic_input").label, "Research Topic")

    def test_example_renders_and_never_calls_the_research_pipeline(self):
        with patch("pipeline.run_research") as run:
            app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
            next(button for button in app.button if button.label == "Explore an example report").click().run()

        run.assert_not_called()
        self.assertFalse(app.exception)
        self.assertFalse(app.text_input)
        self.assertEqual(app.session_state.history, [])
        self.assertTrue(any("fictional sources" in item.value for item in app.info))
        self.assertTrue(any("Retrieved excerpts for manual review" in item.value for item in app.markdown))

    def test_topic_suggestion_prefills_without_starting_a_run(self):
        with patch("pipeline.run_research") as run:
            app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
            next(button for button in app.button if button.label == "Heat pumps in public libraries").click().run()
        run.assert_not_called()
        self.assertEqual(app.text_input(key="topic_input").value, "Heat pumps in public libraries")

    def test_history_archive_controls_render_without_live_models(self):
        with patch("pipeline.run_research") as run:
            app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
            app.session_state.workspace_view = "History"
            app.run()
            run.assert_not_called()
            self.assertFalse(app.exception)
            self.assertTrue(any("Save or restore history" == item.label for item in app.expander))

    def test_example_lists_the_statement_that_needs_a_look(self):
        app = AppTest.from_file(str(APP_PATH), default_timeout=15)
        app.session_state.workspace_view = "Example report"
        app.run()
        self.assertFalse(app.exception)
        self.assertIn("Claims", [tab.label for tab in app.tabs])

    def test_planned_searches_can_be_edited_before_they_run(self):
        seen = []

        def research(topic, state, pause_after_plan=False):
            if "plan" not in state:
                state["plan"] = ["first search"]
                yield "plan", "done", ""
                return
            seen.append(list(state["plan"]))
            raise RuntimeError("stop here")

        keys = {"OPENAI_API_KEY": "test", "TAVILY_API_KEY": "test"}
        with patch.dict(os.environ, keys), patch("pipeline.run_research", side_effect=research):
            app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
            app.text_input(key="topic_input").set_value("Rail")
            app.checkbox(key="review_plan_input").check()
            app.button(key="run_research_button").click().run()
            self.assertEqual(app.text_area(key="plan_input").value, "first search")
            self.assertEqual(app.session_state.history, [])
            app.text_area(key="plan_input").set_value("my own search")
            next(button for button in app.button if button.label == "Run these searches").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(seen, [["my own search"]])
