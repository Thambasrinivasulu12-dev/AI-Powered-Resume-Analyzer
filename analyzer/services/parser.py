"""Resume file parsing utilities using PyMuPDF (PDF) and python-docx (DOCX)."""

import os
import re
import zipfile
from io import BytesIO


class ResumeParsingError(Exception):
    """Raised when a resume file cannot be validated or parsed."""


def _clean_extracted_text(raw_text: str) -> str:
    """Normalize line endings, whitespace, and bullet symbols while preserving structure."""
    if not raw_text:
        return ""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00a0", " ").replace("\ufeff", "")
    # Normalize common bullet characters to a consistent dash prefix
    text = re.sub(r"[•●▪▸‣◦]", "- ", text)
    lines = []
    for line in text.split("\n"):
        cleaned = re.sub(r"[ \t]+", " ", line).strip()
        lines.append(cleaned)
    # Collapse 3+ consecutive blank lines into at most one blank line
    normalized = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return normalized


def _validate_file_signature(file_bytes: bytes, ext: str) -> None:
    """Perform basic magic-byte validation to guard against spoofed extensions."""
    if not file_bytes:
        raise ResumeParsingError("The uploaded file is empty.")

    if ext == ".pdf":
        if not file_bytes.lstrip().startswith(b"%PDF"):
            raise ResumeParsingError(
                "Invalid PDF file content. Please upload a genuine, uncorrupted PDF document."
            )
    elif ext == ".docx":
        if not zipfile.is_zipfile(BytesIO(file_bytes)):
            raise ResumeParsingError(
                "Invalid DOCX file content. Legacy .doc files are not supported; please save as .docx."
            )
    else:
        raise ResumeParsingError("Unsupported file format. Only PDF and DOCX files are allowed.")


def _extract_pdf_text(file_bytes: bytes) -> str:
    """Extract text page-by-page from a PDF byte stream using PyMuPDF."""
    try:
        import pymupdf
    except ImportError:
        try:
            import fitz as pymupdf  # Fallback for older PyMuPDF releases
        except ImportError as exc:
            raise ResumeParsingError(
                "PyMuPDF is not installed. Run 'pip install PyMuPDF' to enable PDF parsing."
            ) from exc

    doc = None
    try:
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
        if doc.needs_pass:
            raise ResumeParsingError(
                "The uploaded PDF is password-protected. Please upload an unlocked copy."
            )
        pages_text = []
        for page in doc:
            # 'sort=True' keeps multi-column and top-to-bottom reading order cleaner
            page_text = page.get_text("text", sort=True)
            if page_text and page_text.strip():
                pages_text.append(page_text)
        return "\n\n".join(pages_text)
    except ResumeParsingError:
        raise
    except Exception as exc:
        raise ResumeParsingError(f"Could not read PDF file: {exc}") from exc
    finally:
        if doc is not None:
            doc.close()


def _extract_docx_text(file_bytes: bytes) -> str:
    """Extract text from paragraphs, tables, and headers of a DOCX document."""
    try:
        from docx import Document
    except ImportError as exc:
        raise ResumeParsingError(
            "python-docx is not installed. Run 'pip install python-docx' to enable DOCX parsing."
        ) from exc

    try:
        document = Document(BytesIO(file_bytes))
    except Exception as exc:
        raise ResumeParsingError(f"Could not read DOCX file: {exc}") from exc

    parts = []

    # Include headers (often contain contact details and candidate name)
    seen_headers = set()
    for section in document.sections:
        for paragraph in section.header.paragraphs:
            text = paragraph.text.strip()
            if text and text not in seen_headers:
                seen_headers.add(text)
                parts.append(text)

    # Body paragraphs
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            parts.append(text)

    # Tables (frequently used for skills matrices or two-column layouts)
    for table in document.tables:
        for row in table.rows:
            row_cells = []
            seen_cell_texts = set()
            for cell in row.cells:
                cell_text = " ".join(p.text.strip() for p in cell.paragraphs if p.text.strip())
                if cell_text and cell_text not in seen_cell_texts:
                    seen_cell_texts.add(cell_text)
                    row_cells.append(cell_text)
            if row_cells:
                parts.append(" | ".join(row_cells))

    return "\n".join(parts)


def extract_text_from_file(uploaded_file) -> tuple[str, str]:
    """
    Validate and extract clean text from an uploaded Django UploadedFile or file-like object.

    Returns:
        (cleaned_text, file_type) where file_type is 'pdf' or 'docx'.
    """
    filename = getattr(uploaded_file, "name", "")
    _, ext = os.path.splitext(filename)
    ext = ext.lower()

    if ext not in (".pdf", ".docx"):
        raise ResumeParsingError("Unsupported file format. Please upload a .pdf or .docx file.")

    # Safely read bytes without permanently advancing the pointer for Django FileField saving
    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else None
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)
    file_bytes = uploaded_file.read()
    if pos is not None and hasattr(uploaded_file, "seek"):
        uploaded_file.seek(pos)
    elif hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    _validate_file_signature(file_bytes, ext)

    if ext == ".pdf":
        raw_text = _extract_pdf_text(file_bytes)
        file_type = "pdf"
    else:
        raw_text = _extract_docx_text(file_bytes)
        file_type = "docx"

    cleaned = _clean_extracted_text(raw_text)
    if len(cleaned) < 30:
        raise ResumeParsingError(
            "No readable text could be extracted from this file. If it is a scanned image PDF, "
            "please export a text-based PDF or DOCX file and try again."
        )

    return cleaned, file_type
