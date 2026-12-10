from alembic.util import status
from fastapi import APIRouter, Response, UploadFile, File
from fastapi import status as http_status
from datetime import date
from app.services.document_service import store_document

from app.schemas.document import DocumentOut, DocumentCreate
router = APIRouter(
    prefix="/documents", tags=["documents"],
)

# file upload
@router.post("",status_code=http_status.HTTP_201_CREATED, response_model=None)
async def upload_document(file: UploadFile = File(...)):
    content = await file.read()
    store_document(content)
    return {"filename": file.filename, "size": len(content)} 
# Search and fetch a document

@router.get("",response_model=DocumentOut, status_code=http_status.HTTP_200_OK)
def get_documents():
    return {
        "id": 0,
        "filename": "document_one",
        "source_type": "PDF",
        "admitted_at": date(2026,12,10),
        "word_count": 256,
        "rel_path":"/documents/document_one"
        }
    
    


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