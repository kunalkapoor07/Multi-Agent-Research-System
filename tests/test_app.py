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
