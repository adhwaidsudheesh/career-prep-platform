from pathlib import Path
from tempfile import NamedTemporaryFile
from fastapi import UploadFile
from docx import Document


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


class DocumentParsingError(ValueError):
    pass


def validate_upload(file: UploadFile, max_bytes: int) -> None:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise DocumentParsingError("Unsupported file type. Upload PDF, DOCX, or TXT.")
    if file.size and file.size > max_bytes:
        raise DocumentParsingError("File is too large.")


async def extract_upload_text(file: UploadFile, max_bytes: int) -> str:
    validate_upload(file, max_bytes)
    suffix = Path(file.filename or "").suffix.lower()
    content = await file.read()
    if len(content) > max_bytes:
        raise DocumentParsingError("File is too large.")
    if suffix == ".txt":
        return content.decode("utf-8", errors="ignore")
    with NamedTemporaryFile(delete=False, suffix=suffix) as temp:
        temp.write(content)
        temp_path = Path(temp.name)
    try:
        if suffix == ".pdf":
            return extract_pdf_text(temp_path)
        if suffix == ".docx":
            return extract_docx_text(temp_path)
        raise DocumentParsingError("Unsupported file type.")
    finally:
        temp_path.unlink(missing_ok=True)


def extract_pdf_text(path: Path) -> str:
    # Try PyMuPDF first (spec default), fall back to pure-Python pypdf if DLL policy blocks _mupdf.
    try:
        import fitz  # type: ignore
        with fitz.open(path) as doc:
            return "\n".join(page.get_text("text") for page in doc)
    except Exception as fitz_exc:
        try:
            from pypdf import PdfReader  # type: ignore
            reader = PdfReader(str(path))
            return "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception as pypdf_exc:
            raise DocumentParsingError("Could not parse PDF.") from (pypdf_exc or fitz_exc)


def extract_docx_text(path: Path) -> str:
    try:
        doc = Document(path)
        paragraphs = [p.text for p in doc.paragraphs]
        tables = [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
        return "\n".join(paragraphs + tables)
    except Exception as exc:
        raise DocumentParsingError("Could not parse DOCX.") from exc
