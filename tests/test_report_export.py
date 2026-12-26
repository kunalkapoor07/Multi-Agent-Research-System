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
