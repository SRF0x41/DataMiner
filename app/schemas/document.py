from datetime import date
from pydantic import BaseModel, ConfigDict


class Document(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    filename:str
    source_type:str
    word_count:int
    rel_path:str


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    filename:str
    source_type:str
    word_count:int
    rel_path:str
    
