from dataclasses import dataclass
from io import BytesIO
from zipfile import BadZipFile

import filetype
from bs4 import BeautifulSoup
from charset_normalizer import from_bytes
from docx import Document as DocxDocument
from docx.opc.exceptions import PackageNotFoundError
from pypdf import PdfReader
from pypdf.errors import PyPdfError


# ===== Errors =====
# The service raises its own exceptions; the router decides which HTTP status they become.

class UnsupportedFileType(Exception):
    """The uploaded bytes are not a format we can parse (router: 415)."""


class DocumentParseError(Exception):
    """The format is supported, but the file is corrupt or encrypted (router: 422)."""


# ===== Result of parsing a file =====

@dataclass
class ExtractedText:
    source_type: str  # "pdf" | "docx" | "html" | "txt"
    text: str
    word_count: int


# ===== Ingest document and store to db =====

def store_document(doc_raw: bytes) -> ExtractedText:
    if not doc_raw:
        raise UnsupportedFileType("File is empty")

    source_type = detect_file_type(doc_raw)
    text = _PARSERS[source_type](doc_raw)

    # TODO: save the file to disk (rel_path) and insert a Document row
    return ExtractedText(
        source_type=source_type,
        text=text,
        word_count=len(text.split()),
    )


# ===== File type detection =====

# Binary formats have "magic bytes" at the start of the file; filetype reads them.
_MIME_TO_TYPE = {
    "application/pdf": "pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "docx",
}


def detect_file_type(raw: bytes) -> str:
    kind = filetype.guess(raw)
    if kind is not None:
        if kind.mime in _MIME_TO_TYPE:
            return _MIME_TO_TYPE[kind.mime]
        raise UnsupportedFileType(f"Unsupported file type: {kind.mime}")

    # No magic bytes: it may be a text format (HTML and plain text have no signature).
    head = _decode_text(raw)[:1024].lstrip().lower()
    if head.startswith("<!doctype html") or "<html" in head:
        return "html"
    return "txt"


def _decode_text(raw: bytes) -> str:
    # Text files don't say which encoding they use; charset_normalizer guesses it.
    best = from_bytes(raw).best()
    if best is None:
        raise UnsupportedFileType("File is not a supported binary format or readable text")
    return str(best)


# ===== Parsers: bytes in, plain text out =====

def _parse_pdf(raw: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(raw))
        if reader.is_encrypted:
            raise DocumentParseError("PDF is encrypted")
        # extract_text() returns "" for pages with no text layer (e.g. scanned images).
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except PyPdfError as e:
        raise DocumentParseError(f"Could not read PDF: {e}") from e


def _parse_docx(raw: bytes) -> str:
    try:
        doc = DocxDocument(BytesIO(raw))
    except (BadZipFile, PackageNotFoundError, KeyError) as e:
        raise DocumentParseError(f"Could not read DOCX: {e}") from e
    return "\n".join(p.text for p in doc.paragraphs)


def _parse_html(raw: bytes) -> str:
    soup = BeautifulSoup(_decode_text(raw), "lxml")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()  # drop code and CSS, keep visible text
    return soup.get_text(separator="\n", strip=True)


def _parse_txt(raw: bytes) -> str:
    return _decode_text(raw)


_PARSERS = {
    "pdf": _parse_pdf,
    "docx": _parse_docx,
    "html": _parse_html,
    "txt": _parse_txt,
}
