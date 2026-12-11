from datetime import date
from pydantic import BaseModel, ConfigDict, field_serializer


class DocumentCreate(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    content: bytes


PREVIEW_CHARS = 200


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    filename: str
    source_type: str
    word_count: int
    rel_path: str
