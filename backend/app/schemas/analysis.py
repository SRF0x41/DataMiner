from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.analytics import AnalysisKind


class AnalysisRunOut(BaseModel):
    """A run without its result: small enough to poll every second."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    kind: AnalysisKind
    status: Literal["running", "succeeded", "failed"]
    progress: float
    started_at: datetime
    finished_at: datetime | None
    error: str | None
    document_count: int | None


class AnalysisRunWithResult(AnalysisRunOut):
    # Each kind has its own result shape; see the modules in app/analytics.
    result: dict[str, Any] | None


class AnalysisStatus(BaseModel):
    kind: AnalysisKind
    title: str
    description: str
    latest_run: AnalysisRunOut | None
    last_success: AnalysisRunOut | None


class AnalyticsOverview(BaseModel):
    document_count: int  # documents in the corpus now, to spot stale results
    analyses: list[AnalysisStatus]


class SearchHit(BaseModel):
    id: int
    filename: str
    source_type: str
    score: float
    snippet: str


class SearchResponse(BaseModel):
    query: str
    terms: list[str]  # the query words the index knows, after stop-word removal
    total: int  # documents matching at least one term
    results: list[SearchHit]
    index_run_id: int
    index_built_at: datetime | None
    indexed_documents: int | None
