import json
import unittest

from history_archive import MAX_ARCHIVE_BYTES, export_history, import_history, merge_history


def report(index):
    return {"topic": f"Research {index}", "finished": "2026-01-01 00:00 UTC", "report": f"# Research {index}\nEvidence."}


class HistoryArchiveTest(unittest.TestCase):
    def test_round_trip_preserves_only_expected_fields(self):
        reports = [report(1), report(2)]
        self.assertEqual(import_history(export_history(reports)), reports)
        self.assertEqual(import_history(export_history([])), [])

    def test_rejects_malformed_and_oversized_archives(self):
        bad_archives = [b"broken", b"{}", b'{"version": 999, "reports": []}',
                        json.dumps({"version": 1, "reports": [{**report(1), "api_key": "private"}]}).encode(),
                        b" " * (MAX_ARCHIVE_BYTES + 1)]
        for data in bad_archives:
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                import_history(data)
        with self.assertRaises(ValueError):
            export_history([report(i) for i in range(11)])

    def test_merge_does_not_overwrite_local_history_or_duplicate_reports(self):
        local = [report(i) for i in range(6)]
        imported = [report(3), *[report(i) for i in range(6, 14)]]
        merged = merge_history(local, imported)
        self.assertEqual(merged, [report(i) for i in range(10)])
        self.assertEqual(local, [report(i) for i in range(6)])
