from pathlib import Path
import subprocess

from docx import Document
import pdfplumber
from pypdf import PdfReader


class ResumeExtractionError(ValueError):
    """Raised when a resume file cannot produce useful text."""


def clean_extracted_text(text: str) -> str:
    """Normalize extracted resume text while keeping line breaks useful."""
    lines = []

    for line in text.replace("\r", "\n").splitlines():
        clean_line = " ".join(line.split())
        if clean_line:
            lines.append(clean_line)

    return "\n".join(lines)


def require_text(text: str, file_type: str) -> str:
    """Return cleaned text or raise a helpful parsing error."""
    cleaned_text = clean_extracted_text(text)

    if cleaned_text:
        return cleaned_text

    if file_type == "PDF":
        raise ResumeExtractionError(
            "No selectable text was found in this PDF. It may be a scanned/image-only CV; upload a text-based PDF or DOCX."
        )

    raise ResumeExtractionError(f"No readable text was found in this {file_type} resume.")


def extract_text_from_pdf(file_path: str | Path) -> str:
    """Extract text from a PDF resume."""
    reader = PdfReader(file_path)
    text_parts = []

    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text_parts.append(page_text)

    extracted_text = clean_extracted_text("\n".join(text_parts))

    if extracted_text:
        return extracted_text

    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text(x_tolerance=1, y_tolerance=3)
            if page_text:
                text_parts.append(page_text)

    return require_text("\n".join(text_parts), "PDF")


def extract_text_from_docx(file_path: str | Path) -> str:
    """Extract text from a DOCX resume."""
    document = Document(file_path)
    text_parts = []

    for paragraph in document.paragraphs:
        clean_text = paragraph.text.strip()
        if clean_text:
            text_parts.append(clean_text)

    for table in document.tables:
        for row in table.rows:
            cells = []
            for cell in row.cells:
                cell_text = clean_extracted_text(cell.text)
                if cell_text:
                    cells.append(cell_text.replace("\n", " "))

            if cells:
                text_parts.append(" | ".join(cells))

    return require_text("\n".join(text_parts), "DOCX")


def extract_text_from_plain_text(file_path: str | Path) -> str:
    """Extract text from TXT/RTF-like resume files."""
    file_path = Path(file_path)

    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return require_text(file_path.read_text(encoding=encoding), file_path.suffix.upper().lstrip("."))
        except UnicodeDecodeError:
            continue

    raise ResumeExtractionError("Could not decode this resume text file.")


def extract_text_with_textutil(file_path: str | Path) -> str:
    """Use macOS textutil for legacy Word/RTF resumes when available."""
    file_path = Path(file_path)
    result = subprocess.run(
        ["textutil", "-convert", "txt", "-stdout", str(file_path)],
        capture_output=True,
        check=False,
        text=True,
    )

    if result.returncode != 0:
        raise ResumeExtractionError(
            "This resume format could not be converted. Please upload PDF, DOCX, RTF, or TXT."
        )

    return require_text(result.stdout, file_path.suffix.upper().lstrip("."))


def extract_resume_text(file_path: str | Path) -> str:
    """Detect file type and extract resume text."""
    file_path = Path(file_path)
    extension = file_path.suffix.lower()

    if extension == ".pdf":
        return extract_text_from_pdf(file_path)

    if extension == ".docx":
        return extract_text_from_docx(file_path)

    if extension in {".txt", ".text"}:
        return extract_text_from_plain_text(file_path)

    if extension in {".doc", ".rtf"}:
        return extract_text_with_textutil(file_path)

    raise ResumeExtractionError("Unsupported file type. Please upload a PDF, DOCX, DOC, RTF, or TXT resume.")
