from fastapi import Depends
from sqlalchemy.orm import Session, sessionmaker

from app.database import SessionLocal

# ===== DATABASE DEPENDENCIES =====


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_session_factory() -> sessionmaker[Session]:
    """For work that outlives the request, such as a background analysis run.

    The request's own session (get_db) is closed once the response is sent, so
    background work opens its own sessions from this factory. Being a
    dependency means tests can swap in their own factory.
    """
    return SessionLocal
