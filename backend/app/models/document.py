from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import String, Integer, DateTime, func

from app.database import Base

class Document(Base):
    __tablename__ = "documents"
    
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String)
    source_type: Mapped[str] = mapped_column(String)
    word_count: Mapped[int] = mapped_column(Integer)
    rel_path: Mapped[str] = mapped_column(String)
    
    text: Mapped[str] = mapped_column(String)
    
    