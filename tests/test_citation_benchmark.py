"""Offline synthetic cases with human-assigned claim relationships."""

import unittest

from citations import append_citation_audit


CLAIM = "The Riverside trial cut water use by 20 percent."
URL = "https://example.org/riverside-trial"
CASES = (
    ("supported", "The Riverside trial measured a 20 percent reduction in water use."),
    ("unsupported", "The Riverside trial measured water use but published no outcome."),
    ("contradictory", "Water use increased by 5 percent in the Riverside trial."),
    ("irrelevant", "The Riverside library opens at nine on weekdays."),
    ("unreadable", None),
)


def benchmark():
    """Score provenance and excerpt visibility independently of claim support."""
    outcomes = {}
    for relationship, evidence in CASES:
        report = f"{CLAIM} [Trial record]({URL})"
        pages = [{"url": URL, "text": evidence}] if evidence is not None else []
        audit = append_citation_audit(report, pages)[len(report):]
        expected_read_count = int(evidence is not None)
        outcomes[relationship] = {
            "correct_provenance": f"retrieved text for {expected_read_count} of 1" in audit,
            "excerpt_visible": evidence is not None and evidence in audit,
            "unreadable_identified": (
                evidence is None and "Links without a confirmed page read" in audit and URL in audit
            ),
        }
    return outcomes


class CitationBenchmarkTest(unittest.TestCase):
    def test_provenance_matches_the_reader_record_across_claim_relationships(self):
        for relationship, outcome in benchmark().items():
            with self.subTest(relationship=relationship):
                self.assertTrue(outcome["correct_provenance"])

    def test_source_text_is_available_for_manual_review(self):
        for relationship, outcome in benchmark().items():
            with self.subTest(relationship=relationship):
                if relationship == "unreadable":
                    self.assertTrue(outcome["unreadable_identified"])
                    self.assertFalse(outcome["excerpt_visible"])
                else:
                    self.assertTrue(outcome["excerpt_visible"])

    def test_excerpt_budget_preserves_provenance_for_all_links(self):
        pages = [
            {"url": f"https://example.org/trial/{index}", "text": f"Fixture excerpt {index}"}
            for index in range(8)
        ]
        report = "\n\n".join(f"[Trial {index}]({page['url']})" for index, page in enumerate(pages))
        audited = append_citation_audit(report, pages)
        self.assertIn("retrieved text for 8 of 8", audited)
        self.assertEqual(audited.count("Fixture excerpt"), 6)


if __name__ == "__main__":
    for name, result in benchmark().items():
        print(name, result)
