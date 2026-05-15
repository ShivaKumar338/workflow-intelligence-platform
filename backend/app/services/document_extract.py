"""Extract plain text from PDF, DOCX, or TXT bytes."""

from io import BytesIO

from docx import Document
from pypdf import PdfReader


def extract_text_from_file(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(BytesIO(data))
        parts: list[str] = []
        for page in reader.pages:
            t = page.extract_text() or ""
            parts.append(t)
        return "\n".join(parts).strip()
    if name.endswith(".docx"):
        doc = Document(BytesIO(data))
        return "\n".join(p.text for p in doc.paragraphs if p.text).strip()
    return data.decode("utf-8", errors="ignore").strip()
