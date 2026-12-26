import unittest

from citations import append_citation_audit


class CitationAuditTests(unittest.TestCase):
    def test_checks_reference_and_autolinks_and_deduplicates_fragments(self):
        report = (
            "Evidence is in [the paper][1] and <https://example.org:443/paper#methods>.\n\n"
            "[1]: https://EXAMPLE.org/paper"
        )
        audited = append_citation_audit(report, [{"url": "https://example.org/paper", "text": "Evidence"}])

        self.assertTrue(audited.startswith(report))
        self.assertIn("retrieved text for 1 of 1 unique HTTP(S) links", audited)
        self.assertNotIn("Links without a confirmed page read", audited)

    def test_different_queries_or_schemes_are_not_treated_as_a_read(self):
        audited = append_citation_audit(
            "[Other version](https://example.org/paper?version=other) "
            "[HTTP](http://example.org/paper?version=draft)",
            [{"url": "https://example.org/paper?version=draft", "text": "Draft contents"}],
        )

        self.assertIn("retrieved text for 0 of 2 unique HTTP(S) links", audited)
        self.assertIn("Links without a confirmed page read", audited)
        self.assertIn("https://example.org/paper?version=other", audited)

    def test_ignores_code_images_and_relative_links(self):
        audited = append_citation_audit(
            "`[example](https://example.org)`\n\n"
            "```md\n[a fenced example](https://example.org)\n```\n\n"
            "![logo](https://example.org/logo.png) [local](/help)",
            [],
        )

        self.assertIn("retrieved text for 0 of 0 unique HTTP(S) links", audited)
        self.assertNotIn("Links without a confirmed page read", audited)

    def test_no_successful_reads_leaves_citations_unconfirmed(self):
        audited = append_citation_audit("[Study](https://example.org/study_(2025))", [])

        self.assertIn("retrieved text for 0 of 1 unique HTTP(S) links", audited)
        self.assertIn("- ` https://example.org/study_(2025) `", audited)

    def test_one_source_in_two_claim_contexts_keeps_both_for_review(self):
        url = "https://example.org/study"
        report = f"The trial measured water use [Study]({url}).\n\nThe trial measured costs [Study]({url})."
        audit = append_citation_audit(report, [{"url": url, "text": "The trial measured water use and costs."}])
        self.assertIn("retrieved text for 1 of 1", audit)
        self.assertIn("2 distinct link contexts", audit)
        self.assertEqual(audit.count("Report context:"), 2)
        self.assertIn("not a factual verification score", audit)


if __name__ == "__main__":
    unittest.main()
