from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AnalysisRun(Base):
    """One execution of an analysis, started on demand from the API.

    The row is created as "running" when the run starts, updated with progress
    while it works, and finally marked "succeeded" (with its result) or
    "failed" (with the error). Old runs are kept as history.
    """

    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String, index=True)
    status: Mapped[str] = mapped_column(String)  # running | succeeded | failed
    progress: Mapped[float] = mapped_column(Float, default=0.0)  # 0.0 to 1.0
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    error: Mapped[str | None] = mapped_column(String, nullable=True)
    document_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # The analysis output. JSON works on both Postgres and SQLite (tests).
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
