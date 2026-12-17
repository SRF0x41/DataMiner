"""Bookkeeping for analysis runs: start, execute, look up.

How a run flows:
  1. POST /analytics/{kind}/runs -> start_run() inserts a row with status
     "running" and returns it right away (202 Accepted).
  2. FastAPI then calls execute_run() as a background task. It runs the
     analysis, updating `progress` as it goes.
  3. The row ends as "succeeded" (with its result) or "failed" (with the error).
The client polls GET /analytics (or /analytics/runs/{id}) to follow along.
"""

import logging
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.analytics import ANALYSES, AnalysisKind
from app.analytics.common import RunContext
from app.models.analysis import AnalysisRun
from app.models.document import Document

logger = logging.getLogger(__name__)

RUNNING, SUCCEEDED, FAILED = "running", "succeeded", "failed"


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ===== Starting and executing =====


def start_run(db: Session, kind: AnalysisKind) -> AnalysisRun | None:
    """Create a run, or return None if one of this kind is already running."""
    if get_latest_run(db, kind, status=RUNNING) is not None:
        return None
    run = AnalysisRun(kind=kind.value, status=RUNNING, progress=0.0, started_at=_now())
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def execute_run(run_id: int, session_factory: sessionmaker[Session]) -> None:
    """Do the work of one run. Called as a background task.

    Uses its own session: the request's session is closed by the time this
    runs. Never raises: any error is recorded on the run instead, because an
    exception in a background task has no client to go to.
    """
    with session_factory() as db:
        run = db.get(AnalysisRun, run_id)
        analysis = ANALYSES[AnalysisKind(run.kind)]
        last_reported = 0.0

        def report_progress(fraction: float) -> None:
            nonlocal last_reported
            fraction = min(max(fraction, 0.0), 1.0)
            # Only write every whole percent; a commit per document is wasteful.
            if fraction - last_reported >= 0.01:
                run.progress = round(fraction, 3)
                db.commit()
                last_reported = fraction

        try:
            result = analysis.run(RunContext(db=db, run_id=run_id, report_progress=report_progress))
        except Exception as e:
            db.rollback()  # discard anything half-done in this session
            logger.exception("analysis run %s (%s) failed", run_id, run.kind)
            run.status = FAILED
            run.error = f"{type(e).__name__}: {e}"
            run.finished_at = _now()
            db.commit()
            return

        run.status = SUCCEEDED
        run.progress = 1.0
        run.result = result
        run.document_count = result.get("document_count")
        run.finished_at = _now()
        db.commit()


def fail_interrupted_runs(db: Session) -> int:
    """Mark runs left "running" by a server stop or reload as failed.

    Background tasks live inside the server process, so a restart kills them
    and their rows would otherwise say "running" forever (and block new runs).
    Called once at startup.
    """
    result = db.execute(
        update(AnalysisRun)
        .where(AnalysisRun.status == RUNNING)
        .values(status=FAILED, error="Interrupted: the server restarted", finished_at=_now())
    )
    db.commit()
    return result.rowcount


# ===== Lookups =====


def get_run(db: Session, run_id: int) -> AnalysisRun | None:
    return db.get(AnalysisRun, run_id)


def get_latest_run(
    db: Session, kind: AnalysisKind, status: str | None = None
) -> AnalysisRun | None:
    stmt = select(AnalysisRun).where(AnalysisRun.kind == kind.value)
    if status is not None:
        stmt = stmt.where(AnalysisRun.status == status)
    return db.scalars(stmt.order_by(AnalysisRun.id.desc()).limit(1)).first()


def get_overview(db: Session) -> dict:
    """Every analysis with its latest run and latest successful run."""
    return {
        "document_count": db.scalar(select(func.count(Document.id))),
        "analyses": [
            {
                "kind": analysis.kind,
                "title": analysis.title,
                "description": analysis.description,
                "latest_run": get_latest_run(db, kind),
                "last_success": get_latest_run(db, kind, status=SUCCEEDED),
            }
            for kind, analysis in ANALYSES.items()
        ],
    }
