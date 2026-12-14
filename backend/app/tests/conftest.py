"""Shared pytest fixtures.

Tests never touch the real Postgres database or the real storage/ folder:
  * each test gets a brand-new in-memory SQLite database, and
  * STORAGE_DIR is pointed at a temporary folder that pytest deletes afterwards.

Run from the repo root:   .venv/bin/pytest backend/app/tests
"""

import io

import docx
import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.routers.documents as documents_router
import app.services.document_service as document_service
from app.database import Base
from app.dependencies import get_db
from app.main import app

# Importing app.main pulls in every model, so Base.metadata knows all tables.


# ===== Database =====


@pytest.fixture
def engine():
    # "sqlite://" = in-memory database. StaticPool makes every session share one
    # connection; otherwise each new connection would get its own empty database.
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False
        },  # TestClient runs the app in another thread
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False)


@pytest.fixture
def db_session(session_factory):
    """A session for tests that call service functions directly or inspect the DB."""
    with session_factory() as session:
        yield session


# ===== File storage =====


@pytest.fixture
def storage_dir(tmp_path, monkeypatch):
    """Point STORAGE_DIR at a temp folder for the duration of one test.

    The service and the router each did `from app.config import STORAGE_DIR`,
    which copies the value into their own module, so both copies are patched.
    """
    storage = (tmp_path / "documents").resolve()
    storage.mkdir()
    monkeypatch.setattr(document_service, "STORAGE_DIR", storage)
    monkeypatch.setattr(documents_router, "STORAGE_DIR", storage)
    return storage


# ===== HTTP client =====


@pytest.fixture
def client(session_factory, storage_dir):
    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # Deliberately NOT `with TestClient(app) as c:`: the context-manager form runs
    # the lifespan, which calls create_all() on the real Postgres engine.
    yield TestClient(app)
    app.dependency_overrides.clear()


def upload(client, filename, content):
    """POST a file to /documents the way the frontend does (multipart, field 'file')."""
    return client.post("/documents", files={"file": (filename, content)})


# ===== Sample files =====


@pytest.fixture
def pdf_bytes():
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "hello from a pdf")
    data = pdf.tobytes()
    pdf.close()
    return data


@pytest.fixture
def docx_bytes():
    d = docx.Document()
    d.add_paragraph("hello from a docx")
    d.add_paragraph("   ")  # whitespace-only paragraphs should be skipped
    d.add_paragraph("second paragraph")
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
