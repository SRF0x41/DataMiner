from fastapi import APIRouter
from fastapi import status as http_status
from datetime import date

from app.schemas.document import DocumentOut, Document
router = APIRouter(
    prefix="/documents", tags=["documents"],
)


@router.post("",response_model=DocumentOut, status_code=http_status.HTTP_201_CREATED)
def store_document(doc:Document):
    return  DocumentOut.model_validate(doc)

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