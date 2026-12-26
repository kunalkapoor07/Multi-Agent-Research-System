"""Build downloadable, paginated reports without server-side temporary files."""

from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Preformatted, SimpleDocTemplate


def report_pdf(report: str) -> bytes:
    """Render the Markdown source as readable text, including citation URLs."""
    output = BytesIO()
    document = SimpleDocTemplate(output, pagesize=A4, title="ResearchMind report")
    style = getSampleStyleSheet()["Code"]
    document.build([Preformatted(report, style, maxLineLength=80)])
    return output.getvalue()
