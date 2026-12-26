"""Build downloadable, paginated reports without server-side temporary files."""

from io import BytesIO
from xml.sax.saxutils import escape, quoteattr

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate

from citations import _report_links, _url_key


def report_pdf(report: str) -> bytes:
    """Render the Markdown source as text and add a clickable source index."""
    output = BytesIO()
    document = SimpleDocTemplate(output, pagesize=A4, title="ResearchMind report")
    styles = getSampleStyleSheet()
    content = [Preformatted(report, styles["Code"], maxLineLength=80)]
    links = dict.fromkeys(url for url in _report_links(report) if _url_key(url) is not None)
    if links:
        content.append(Paragraph("Source links", styles["Heading2"]))
        content.extend(
            Paragraph(
                f"<link href={quoteattr(url)} color='#15549a'>{escape(url)}</link>",
                styles["BodyText"],
            )
            for url in links
        )
    document.build(content)
    return output.getvalue()
