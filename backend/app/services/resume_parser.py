import io
import os

import pymupdf
from docx import Document

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class ResumeParseError(ValueError):
    pass


def validate_and_extract_resume(
    filename: str,
    content: bytes,
    max_bytes: int = 10 * 1024 * 1024,
) -> str:
    """Validate file size, extension, and magic bytes, then extract clean text."""
    if not content:
        raise ResumeParseError("Uploaded resume file is empty.")
    if len(content) > max_bytes:
        raise ResumeParseError(f"Resume exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.")

    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ResumeParseError(f"Unsupported file type '{ext}'. Allowed: PDF, DOCX, TXT.")

    if ext == ".pdf":
        if not content.startswith(b"%PDF"):
            raise ResumeParseError("Invalid PDF file header.")
        return _extract_pdf(content)

    if ext == ".docx":
        if not content.startswith(b"PK"):
            raise ResumeParseError("Invalid DOCX archive header.")
        return _extract_docx(content)

    return content.decode("utf-8", errors="ignore").strip()


def _extract_pdf(content: bytes) -> str:
    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
        pages = [str(doc[i].get_text("text")) for i in range(len(doc))]
        doc.close()
        text = "\n".join(p.strip() for p in pages if p.strip()).strip()
        if not text:
            raise ResumeParseError("PDF contains no extractable text.")
        return text
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError(f"Failed to parse PDF: {exc}") from exc


def _extract_docx(content: bytes) -> str:
    try:
        doc = Document(io.BytesIO(content))
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)
        text = "\n".join(parts).strip()
        if not text:
            raise ResumeParseError("DOCX contains no extractable text.")
        return text
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError(f"Failed to parse DOCX: {exc}") from exc
