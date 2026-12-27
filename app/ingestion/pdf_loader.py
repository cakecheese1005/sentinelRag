"""Turns untrusted upload bytes into page text.

The PDF is parsed in memory and never written to disk, so there is no file path
for an attacker to influence.
"""

from dataclasses import dataclass
from threading import Lock

import pymupdf

from app.config import get_settings

# PyMuPDF is not thread-safe and FastAPI runs sync routes in a thread pool.
_pymupdf_lock = Lock()


class InvalidPdfError(Exception):
    """The upload is not a usable PDF. The message is safe to show to the client."""


@dataclass(frozen=True)
class PageText:
    page: int  # 1-based, as shown to users
    text: str


def extract_pages(content: bytes) -> list[PageText]:
    """Return every page that contains text."""
    if not content:
        raise InvalidPdfError("The file is empty")
    if not content.startswith(b"%PDF-"):
        raise InvalidPdfError("The file is not a PDF")

    with _pymupdf_lock:
        try:
            with pymupdf.open(stream=content, filetype="pdf") as pdf:
                pages = _read_pages(pdf)
        except (RuntimeError, ValueError) as exc:  # PyMuPDF's parsing errors
            raise InvalidPdfError("The PDF is malformed") from exc

    if not pages:
        raise InvalidPdfError("The PDF has no extractable text (scanned PDFs need OCR)")
    return pages


def _read_pages(pdf: pymupdf.Document) -> list[PageText]:
    settings = get_settings()
    if pdf.needs_pass:
        raise InvalidPdfError("Password-protected PDFs are not supported")
    if pdf.page_count == 0:
        raise InvalidPdfError("The PDF has no pages")
    if pdf.page_count > settings.max_pdf_pages:
        raise InvalidPdfError(f"The PDF has more than {settings.max_pdf_pages} pages")

    pages: list[PageText] = []
    total_characters = 0
    for number, page in enumerate(pdf, start=1):
        text = page.get_text().strip()
        total_characters += len(text)
        # A small compressed file can expand into a huge amount of text.
        if total_characters > settings.max_pdf_characters:
            raise InvalidPdfError("The PDF contains too much text")
        if text:
            pages.append(PageText(page=number, text=text))
    return pages
