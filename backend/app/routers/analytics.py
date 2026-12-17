from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from fastapi import status as http_status
from sqlalchemy.orm import Session, sessionmaker

from app.analytics import AnalysisKind, search
from app.dependencies import get_db, get_session_factory
from app.schemas.analysis import (
    AnalysisRunOut,
    AnalysisRunWithResult,
    AnalyticsOverview,
    SearchResponse,
)
from app.services import analysis_service

router = APIRouter(
    prefix="/analytics",
    tags=["analytics"],
)

# Route order matters: the fixed paths (/search, /runs/...) are declared before
# /{kind}, or FastAPI would try to read "search" as an AnalysisKind.


# Status of every analysis (the frontend polls this while runs are going)
@router.get("", response_model=AnalyticsOverview)
def get_overview(db: Session = Depends(get_db)):
    return analysis_service.get_overview(db)


# Full-text search over the latest search index
@router.get("/search", response_model=SearchResponse)
def search_documents(
    q: str = Query(min_length=1, max_length=200),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    index_run = analysis_service.get_latest_run(
        db, AnalysisKind.SEARCH_INDEX, status=analysis_service.SUCCEEDED
    )
    if index_run is None:
        # 409 Conflict: the request is fine, the server isn't in a state to answer it.
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="The search index hasn't been built yet. Run the search_index analysis first.",
        )
    try:
        found = search.search(db, index_run.id, q, limit)
    except search.SearchIndexMissing:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail="The search index file is missing. Run the search_index analysis again.",
        )
    return {
        "query": q,
        **found,
        "index_run_id": index_run.id,
        "index_built_at": index_run.finished_at,
        "indexed_documents": index_run.document_count,
    }


# One run, with its result
@router.get("/runs/{run_id}", response_model=AnalysisRunWithResult)
def get_run(run_id: int, db: Session = Depends(get_db)):
    run = analysis_service.get_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Run not found")
    return run


# Latest successful result of one analysis
@router.get("/{kind}", response_model=AnalysisRunWithResult)
def get_latest_result(kind: AnalysisKind, db: Session = Depends(get_db)):
    run = analysis_service.get_latest_run(db, kind, status=analysis_service.SUCCEEDED)
    if run is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"No successful {kind} run yet",
        )
    return run


# Start an analysis. Returns at once; the work happens in the background.
@router.post(
    "/{kind}/runs",
    status_code=http_status.HTTP_202_ACCEPTED,  # accepted, not finished
    response_model=AnalysisRunOut,
)
def start_analysis(
    kind: AnalysisKind,
    response: Response,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    session_factory: sessionmaker = Depends(get_session_factory),
):
    run = analysis_service.start_run(db, kind)
    if run is None:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail=f"A {kind} run is already in progress",
        )
    # Runs after the response is sent, in FastAPI's thread pool.
    background_tasks.add_task(analysis_service.execute_run, run.id, session_factory)
    # Where the client can follow this run: the usual pairing with 202.
    response.headers["Location"] = f"/analytics/runs/{run.id}"
    return run
