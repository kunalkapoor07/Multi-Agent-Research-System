import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from checkpoint import load_checkpoint, save_checkpoint


class CheckpointTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "run.json"

    def test_round_trip_and_topic_isolation(self):
        state = {"plan": ["research"], "completed_searches": {"research": "source material"}}
        save_checkpoint(self.path, "Research topic", state)
        self.assertEqual(load_checkpoint(self.path, "Research topic"), state)
        with self.assertRaisesRegex(ValueError, "different research topic"):
            load_checkpoint(self.path, "Different topic")
        if os.name == "posix":
            self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

    def test_rejects_malformed_state_and_unknown_version(self):
        for doc in [{"version": 2}, {"version": 1, "topic": "topic", "state": {"report": "partial"}},
                    {"version": 1, "topic": "topic", "state": {"api_key": "never store"}}]:
            self.path.write_text(json.dumps(doc))
            with self.assertRaises(ValueError):
                load_checkpoint(self.path, "topic")
        self.path.write_text("not json")
        with self.assertRaisesRegex(ValueError, "valid JSON"):
            load_checkpoint(self.path, "topic")

    def test_failed_atomic_replace_preserves_previous_checkpoint(self):
        save_checkpoint(self.path, "topic", {"plan": ["old"]})
        with patch("checkpoint.os.replace", side_effect=OSError("failure")):
            with self.assertRaises(OSError):
                save_checkpoint(self.path, "topic", {"plan": ["new"]})
        self.assertEqual(load_checkpoint(self.path, "topic"), {"plan": ["old"]})
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
