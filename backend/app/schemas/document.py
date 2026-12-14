from datetime import date
from pydantic import BaseModel, ConfigDict, field_serializer


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    filename: str
    source_type: str
    word_count: int
    rel_path: str


class ListDocuments(BaseModel):
    total: int
    limit: int
    offset: int
    doc_names: list[str]
