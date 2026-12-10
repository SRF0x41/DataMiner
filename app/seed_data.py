from app.database import SessionLocal
from app.models.document import Document
from datetime import date
from .database import engine


db = SessionLocal()

db.add_all(
    [
        Document(
            id=0,
            filename="file_1",
            source_type="PDF",
            admitted_at=date(2026,12,10),
            word_count=64,
            rel_path="database/documents/file_1.pdf"
        )
    ]
)

db.commit()
db.close()