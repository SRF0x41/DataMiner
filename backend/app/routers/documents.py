from alembic.util import status
from fastapi import APIRouter, Response, UploadFile, File, Depends
from fastapi import status as http_status
from datetime import date
from app.services.document_service import (
    store_document,
    get_document_by_id,
    get_document_by_filename,
)
from fastapi import Depends
from sqlalchemy.orm import Session
from app.dependencies import get_db


from app.schemas.document import DocumentOut, DocumentCreate

router = APIRouter(
    prefix="/documents",
    tags=["documents"],
)


# file upload
@router.post("", status_code=http_status.HTTP_201_CREATED, response_model=DocumentOut)
def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = file.file.read()
    return store_document(db, file.filename, content)


@router.get(
    "/{document_id}", response_model=DocumentOut, status_code=http_status.HTTP_200_OK
)
def get_document_id(document_id: int, db: Session = Depends(get_db)):
    return get_document_by_id(db, document_id)


# Get document by matching filename
@router.get("", response_model=DocumentOut, status_code=http_status.HTTP_200_OK)
def get_document_filename_strict(filename: str, db: Session = Depends(get_db)):
    return get_document_by_filename(db, filename)


# Search and get document by ID
# @router.get("/{document_id}", response_model=DocumentOut)
# def get_document_by_id(document_id:int):
#     return

# Search and get document by file_name


# # Store a document
# @router.post()


# # Update a document
# @router.put()

# # Delete a document
# @router.delete()
