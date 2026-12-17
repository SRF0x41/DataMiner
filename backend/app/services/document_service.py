from docx import Document as DocxDocument  # python-docx, renamed so it doesn't clash with the model
import pymupdf
import io
import logging
from sqlalchemy.orm import Session
from app.models.document import Document
from sqlalchemy import exists, func, select
import uuid
from app.schemas.document import ListDocuments
from app.config import STORAGE_DIR

logger = logging.getLogger(__name__)

# ===== Ingest document and store to db ====


# In the future, build a method that yields text chunks into the db so its not all in memory
def store_document(db: Session, filename: str, doc_raw: bytes):

    # Check to see if the filename is already in the db
    already_there = db.scalar(select(exists().where(Document.filename == filename)))
    if already_there:
        return None

    text: str = None
    source_type: str = None
    if doc_raw.startswith(b"%PDF"):
        text = _parse_pdf(doc_raw)
        source_type = "PDF"
    elif doc_raw.startswith(b"PK\x03\x04"):
        text = _parse_docx(doc_raw)
        source_type = "DOCX"
    else:
        source_type = "TXT"
        text = doc_raw.decode("utf-8")

    EXTENSIONS = {"PDF": ".pdf", "DOCX": ".docx", "TXT": ".txt"}
    rel_path = f"{uuid.uuid4().hex}{EXTENSIONS[source_type]}"

    doc = Document(
        filename=filename,
        source_type=source_type,
        word_count=len(text.split()),
        rel_path=rel_path,
        text=text,
    )
    try:
        path = STORAGE_DIR / rel_path
        path.write_bytes(doc_raw)
        db.add(doc)
        db.commit()
    except Exception:
        path.unlink(missing_ok=True)  # don't leave an orphaned file behind
        raise
    return doc


def get_document_by_id(db: Session, document_id: int) -> Document | None:
    return db.get(Document, document_id)


def get_document_by_filename(db: Session, filename: str) -> Document | None:
    stmt = select(Document).where(Document.filename == filename)
    return db.scalars(stmt).first()  # scalars gives objects


def _parse_pdf(doc_raw: bytes) -> str:
    text_chunks = []
    with pymupdf.open(stream=doc_raw, filetype="pdf") as doc:
        for page in doc:
            text_chunks.append(page.get_text())

    return "\n".join(text_chunks)


def _parse_docx(doc_raw: bytes) -> str:
    doc = DocxDocument(io.BytesIO(doc_raw))

    # Extract all body paragraphs
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]

    # Extract all tables as lists of rows
    tables = []
    for table in doc.tables:
        table_data = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        tables.append(table_data)

    return "\n".join(paragraphs)


# Delete document by filename
def delete_document_by_filename(db: Session, filename: str) -> bool:
    doc = get_document_by_filename(db, filename)
    if doc is None:
        return False

    path = (STORAGE_DIR / doc.rel_path).resolve()

    # Row first: if the commit fails, the file is still on disk, so no row
    # ever points at a missing file. The worst case is an orphaned file.
    db.delete(doc)
    db.commit()

    # Never delete anything outside the storage folder, even if rel_path is bad.
    if not path.is_relative_to(STORAGE_DIR):
        logger.warning("refusing to delete %s: outside %s", path, STORAGE_DIR)
        return True
    try:
        path.unlink(missing_ok=True)
    except OSError as e:
        # The document is already gone from the DB, so the delete succeeded.
        logger.warning("could not delete %s: %s", path, e)
    return True


# List documents by name
def list_documents_by_name(db: Session, offset: int, limit: int) -> ListDocuments:
    stmt = select(Document.filename).order_by(Document.id).offset(offset).limit(limit)
    total = db.scalar(select(func.count()).select_from(Document))
    names = db.scalars(stmt).all()

    return ListDocuments(
        total=total,
        limit=limit,
        offset=offset,
        doc_names=names,
    )
