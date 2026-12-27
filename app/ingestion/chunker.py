"""Splits page text into chunks that remember where they came from."""

from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import get_settings
from app.ingestion.pdf_loader import PageText


@dataclass(frozen=True)
class Chunk:
    document_id: str
    page: int
    text: str


def chunk_pages(document_id: str, pages: list[PageText]) -> list[Chunk]:
    """Split page by page, so that each chunk has exactly one page number to cite."""
    settings = get_settings()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap
    )
    return [
        Chunk(document_id=document_id, page=page.page, text=text)
        for page in pages
        for text in splitter.split_text(page.text)
    ]
