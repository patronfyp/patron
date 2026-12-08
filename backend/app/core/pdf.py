"""HTML to PDF, in one place (ADR 0030, decision 8). Only this file knows the
library, so moving to another renderer changes nothing else.

The renderer never reaches outside: every URL in the HTML (stylesheets, fonts,
images, backgrounds) goes through `_refuse`, which hands back nothing. Callers
build their HTML with every user value escaped.
"""

import io
import logging

from pypdf import PdfReader
from xhtml2pdf import pisa

logger = logging.getLogger(__name__)


class PdfRenderError(Exception):
    """The renderer reported errors and the PDF can't be trusted."""


def _refuse(uri: str, _rel: str) -> str:
    """Every outside resource is refused, so a document can't make the server
    request anything."""
    logger.warning("PDF render refused an outside resource", extra={"scheme": uri.split(":")[0]})
    return ""


def render_pdf(html: str) -> bytes:
    """The PDF for `html`. CPU work: call it from a thread, not the event loop."""
    buffer = io.BytesIO()
    result = pisa.CreatePDF(html, dest=buffer, encoding="utf-8", link_callback=_refuse)
    if result.err:
        raise PdfRenderError(f"{result.err} errors while rendering")
    return buffer.getvalue()


def page_count(pdf: bytes) -> int:
    return len(PdfReader(io.BytesIO(pdf)).pages)


def extract_text(pdf: bytes) -> str:
    """Every page's text, in order. Empty for a page with none (a scan, say)."""
    reader = PdfReader(io.BytesIO(pdf))
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)
