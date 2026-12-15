"""Extraction du texte d'un PDF et découpage en passages (chunks) en conservant le numéro de page."""
from io import BytesIO

from pypdf import PdfReader


def extract_pages(data: bytes) -> list[tuple[int, str]]:
    """Retourne [(numéro_de_page, texte)] pour les pages contenant du texte."""
    reader = PdfReader(BytesIO(data))
    pages = []
    for number, page in enumerate(reader.pages, start=1):
        text = " ".join((page.extract_text() or "").split())
        if text:
            pages.append((number, text))
    return pages


def chunk_text(text: str, size: int = 1000, overlap: int = 150) -> list[str]:
    if len(text) <= size:
        return [text]
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = text.rfind(" ", start + size // 2, end)  # coupe à un espace
            if cut != -1:
                end = cut
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [c for c in chunks if c]


def chunk_pages(pages: list[tuple[int, str]], size: int = 1000, overlap: int = 150) -> list[dict]:
    return [
        {"page": number, "content": piece}
        for number, text in pages
        for piece in chunk_text(text, size, overlap)
    ]
