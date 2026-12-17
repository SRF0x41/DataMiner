from alembic.util import status
from fastapi import APIRouter, HTTPException, Query, Response, UploadFile, File, Depends
from fastapi import status as http_status
from datetime import date
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from app.services.document_service import (
    list_documents_by_name,
    store_document,
    get_document_by_id,
    get_document_by_filename,
    delete_document_by_filename,
)
from fastapi import Depends
from sqlalchemy.orm import Session
from app.dependencies import get_db


from app.schemas.document import DocumentOut, ListDocuments
from app.config import STORAGE_DIR

router = APIRouter(
    prefix="/documents",
    tags=["documents"],
)


# file upload
@router.post("", status_code=http_status.HTTP_201_CREATED, response_model=DocumentOut)
def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = file.file.read()
    doc = store_document(db, file.filename, content)
    if doc:
        return doc
    # store_document returns None when a document with this filename already exists
    raise HTTPException(
        status_code=http_status.HTTP_409_CONFLICT,
        detail=f"A document named '{file.filename}' already exists",
    )


# List all the documents
@router.get(
    "/directory", response_model=ListDocuments, status_code=http_status.HTTP_200_OK
)
def list_documents(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0),
    db: Session = Depends(get_db),
):
    return list_documents_by_name(db, offset, limit)


# Get document by matching filename
@router.get(
    "/by-filename", response_model=DocumentOut, status_code=http_status.HTTP_200_OK
)
def get_document_filename_strict(filename: str, db: Session = Depends(get_db)):
    return get_document_by_filename(db, filename)


@router.get(
    "/{document_id}", response_model=DocumentOut, status_code=http_status.HTTP_200_OK
)
def get_document_id(document_id: int, db: Session = Depends(get_db)):
    doc = get_document_by_id(db, document_id)
    if doc:
        return doc
    raise HTTPException(
        status_code=http_status.HTTP_404_NOT_FOUND, detail="Document not found"
    )


MEDIA_TYPES = {
    "PDF": "application/pdf",
    "DOCX": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "TXT": "text/plain; charset=utf-8",
}


@router.get("/{document_id}/file")
def get_document_file(document_id: int, db: Session = Depends(get_db)):
    doc = get_document_by_id(db, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")

    path = (STORAGE_DIR / doc.rel_path).resolve()
    if not path.is_relative_to(STORAGE_DIR) or not path.is_file():
        raise HTTPException(status_code=404, detail="File not found")

    return FileResponse(
        path,
        media_type=MEDIA_TYPES[doc.source_type],
        filename=doc.filename,  # name shown if the user downloads it
        content_disposition_type="inline",  # display in the browser, don't force a download
    )


# Delete a document by filename
@router.delete("", response_model=None, status_code=http_status.HTTP_200_OK)
def delete_document(filename: str, db: Session = Depends(get_db)):
    if delete_document_by_filename(db, filename):
        return Response(status_code=http_status.HTTP_204_NO_CONTENT)
    raise HTTPException(
        status_code=http_status.HTTP_404_NOT_FOUND, detail="Document not found"
    )
