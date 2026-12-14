from docx import Document
import pymupdf
import io
from sqlalchemy.orm import Session
from app.models.document import Document
from sqlalchemy import delete, func, select

from app.schemas.document import ListDocuments

# ===== Ingest document and store to db ====


# In the future, build a method that yields text chunks into the db so its not all in memory
def store_document(db: Session, filename: str, doc_raw: bytes):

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

    doc = Document(
        filename=filename,
        source_type=source_type,
        word_count=len(text.split()),
        rel_path=f"/documents/{filename}",
        text=text,
    )
    db.add(doc)  # stage the new row in the session
    db.commit()  # run the INSERT and commit the transaction
    db.refresh(doc)  # reload from the DB so doc.id (and any DB defaults) are filled in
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
    doc = Document(io.BytesIO(doc_raw))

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
    stmt = delete(Document).where(Document.filename == filename)
    result = db.execute(stmt)
    db.commit()

    if result.rowcount > 0:
        return True
    return False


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
