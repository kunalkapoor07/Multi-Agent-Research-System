import re
import unittest

from report_export import report_pdf


class ReportPdfTest(unittest.TestCase):
    def test_exports_a_pdf_from_markdown(self):
        pdf = report_pdf("# Café\n\nFindings <evidence>\n\n[Source](https://example.org)")
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))

    def test_long_reports_span_multiple_pages(self):
        pdf = report_pdf(("A finding and its supporting evidence.\n" * 200).rstrip())
        self.assertGreater(len(re.findall(rb"/Type /Page\b", pdf)), 1)

    def test_http_sources_remain_clickable_after_pagination(self):
        url = "https://example.org/research?topic=wind&year=2026"
        report = ("A finding and its supporting evidence.\n" * 200) + (
            f"\nRead the [source][ref] or <{url}>.\n\n[ref]: {url}"
        )

        pdf = report_pdf(report)

        self.assertGreater(len(re.findall(rb"/Type /Page\b", pdf)), 1)
        self.assertEqual(pdf.count(f"/URI ({url})".encode()), 1)

    def test_excludes_unsupported_and_credentialed_link_actions(self):
        report = (
            "[relative](/notes) [email](mailto:team@example.org) "
            "[userinfo](https://user:pass@example.org/) "
            "`[literal](https://example.org/sample)`"
        )

        self.assertNotIn(b"/S /URI", report_pdf(report))
