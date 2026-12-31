import re
import unittest
from unittest.mock import patch

from reportlab.platypus import Table

import report_export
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
        self.assertEqual(pdf.count(f"/URI ({url})".encode()), 2)

    def test_excludes_unsupported_and_credentialed_link_actions(self):
        report = (
            "[relative](/notes) [email](mailto:team@example.org) "
            "[userinfo](https://user:pass@example.org/) "
            "`[literal](https://example.org/sample)`"
        )

        self.assertNotIn(b"/S /URI", report_pdf(report))


def rendered(report):
    """Return the text of each page element in reading order."""
    texts = []
    for element in report_export._story(report, 480):
        if isinstance(element, Table):
            texts.extend([cell.getPlainText() for cell in row] for row in element._cellvalues)
        elif hasattr(element, "getPlainText"):
            texts.append(element.getPlainText())
    return texts


class ReportFormattingTest(unittest.TestCase):
    def setUp(self):
        report_export._register_fonts()

    def test_markdown_syntax_is_not_printed(self):
        report = (
            "# Title\n\n**Bold** and *italic* ([Tech Times](https://example.org/a/long/path)).\n\n"
            "- point\n\n| Name | Value |\n|---|---|\n| One | **1** |"
        )

        self.assertEqual(rendered(report), [
            "Title", "Bold and italic (Tech Times).", "point", ["Name", "Value"], ["One", "1"],
        ])

    def test_html_and_images_are_shown_as_text_and_never_loaded(self):
        with patch("urllib.request.urlopen") as urlopen:
            report = "<img src='https://example.org/a.png'/> ![chart](https://example.org/b.png)"
            self.assertEqual(rendered(report), ["<img src='https://example.org/a.png'/> chart"])
            report_pdf(report)
        urlopen.assert_not_called()

    def test_symbols_outside_the_main_font_use_the_fallback(self):
        self.assertEqual(report_export._text("₹5 → 6"), "<font name='Report-Fallback'>₹</font>5 → 6")

    def test_short_table_columns_keep_words_whole(self):
        report = "| Type | Notes |\n|---|---|\n| Superconducting | " + "a long remark " * 40 + "|"
        table = next(e for e in report_export._story(report, 480) if isinstance(e, Table))
        word = table._cellvalues[1][0]
        self.assertGreaterEqual(table._colWidths[0], word.minWidth() + 12)

    def test_oversized_tables_still_export(self):
        for report in (
            "| a | b |\n|---|---|\n| x | " + "word " * 3000 + "|",
            "|" + "a|" * 25 + "\n|" + "-|" * 25 + "\n|" + "long cell|" * 25,
        ):
            with self.subTest(report=report[:20]):
                self.assertTrue(report_pdf(report).startswith(b"%PDF-"))


if __name__ == "__main__":
    unittest.main()
