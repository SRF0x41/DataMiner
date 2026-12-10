from enum import Enum
from datetime import date





class Document:
    def __init__(self,
                 ):
        id:int
        filename:str
        source_type:str
        admitted_at:date
        word_count:int
        rel_path:str
        