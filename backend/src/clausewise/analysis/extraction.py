import io
import zipfile

from docx import Document
from pypdf import PdfReader
from pypdf.errors import PdfReadError


class UnsupportedDocumentError(ValueError):
    pass


PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TEXT = "text/plain"


def sniff_media_type(filename: str, content: bytes) -> str:
    name = filename.lower()
    if content.startswith(b"%PDF-"):
        return PDF
    if content.startswith(b"PK\x03\x04") and name.endswith(".docx"):
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if "word/document.xml" in archive.namelist():
                return DOCX
    if name.endswith((".txt", ".md")):
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise UnsupportedDocumentError("Text files must be UTF-8 encoded.") from error
        return TEXT
    raise UnsupportedDocumentError("Upload a PDF, DOCX or UTF-8 text file.")


def extract_text(media_type: str, content: bytes) -> str:
    try:
        if media_type == PDF:
            reader = PdfReader(io.BytesIO(content))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif media_type == DOCX:
            document = Document(io.BytesIO(content))
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        elif media_type == TEXT:
            text = content.decode("utf-8")
        else:
            raise UnsupportedDocumentError(f"Unsupported media type {media_type}.")
    except (PdfReadError, zipfile.BadZipFile, KeyError) as error:
        raise UnsupportedDocumentError("The document could not be read.") from error

    cleaned = text.replace("\r\n", "\n").replace("\x00", "").strip()
    if len(cleaned) < 200:
        raise UnsupportedDocumentError("The document has too little text. Scanned PDFs need OCR before upload.")
    return cleaned
