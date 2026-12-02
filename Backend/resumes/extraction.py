"""
Text extraction for resumes: PDF + DOCX only (DOCX primary).

Extraction failures are non-fatal: the resume row is still stored,
just without searchable `content` text (the caller flags it).
"""

from __future__ import annotations

_DPX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def extract_text(
    filename: str | None,
    mime_type: str | None,
    data: bytes,
) -> str | None:
    """
    Best-effort plain-text extraction for a resume file.

    Detection order: extension, then mime type. Returns None when the
    format is unsupported or parsing fails — never raises for content
    problems.
    """
    name = (filename or "").lower()

    if name.endswith(".docx") or mime_type == _DPX_MIME:
        return _extract_docx(data)

    if name.endswith(".pdf") or mime_type == "application/pdf":
        return _extract_pdf(data)

    return None


def _extract_docx(data: bytes) -> str | None:
    try:
        import io

        from docx import Document

        document = Document(io.BytesIO(data))
        parts = [
            paragraph.text.strip()
            for paragraph in document.paragraphs
            if paragraph.text and paragraph.text.strip()
        ]
        text = "\n".join(parts).strip()
        return text or None

    except Exception:
        return None


def _extract_pdf(data: bytes) -> str | None:
    try:
        import io

        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        parts = [
            (page.extract_text() or "").strip()
            for page in reader.pages
        ]
        text = "\n".join(p for p in parts if p).strip()
        return text or None

    except Exception:
        return None
