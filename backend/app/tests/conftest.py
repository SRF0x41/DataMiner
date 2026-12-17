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

import app.analytics.search as search_module
import app.routers.documents as documents_router
import app.services.document_service as document_service
from app import config
from app.database import Base
from app.dependencies import get_db, get_session_factory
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


@pytest.fixture(autouse=True)
def analysis_dir(tmp_path, monkeypatch):
    """Search index files go to a temp folder too (autouse: every test).

    The search module caches the loaded index by run id. Each test's fresh
    database starts run ids at 1 again, so the cache is cleared as well, or
    one test could search another test's index.
    """
    folder = tmp_path / "analysis"
    monkeypatch.setattr(config, "ANALYSIS_DIR", folder)
    search_module._cache.clear()
    yield folder
    search_module._cache.clear()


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
    # Background analysis runs open their own sessions from this factory.
    app.dependency_overrides[get_session_factory] = lambda: session_factory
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


# ===== A small corpus for the analytics tests =====

# Two clearly different topics, so similarity and clustering have a right answer.
AVIATION_TEXTS = {
    "takeoff.txt": "During takeoff the Boeing 737-800 lost power in the left engine. "
    "The pilot rejected the takeoff and the aircraft stopped on the runway. "
    "Delta Air Lines inspected the engine at Denver after the aircraft taxied back.",
    "cruise.txt": "In cruise over Texas the Cessna 172 engine ran rough. The pilot "
    "declared an emergency and the aircraft made a precautionary landing on the runway. "
    "The engine had a cracked cylinder.",
    "approach.txt": "On final approach to Chicago the A320 met wind shear. The pilot "
    "flew a go-around, and the aircraft landed on the runway after a second approach. "
    "The engine and the aircraft were undamaged.",
}
COOKING_TEXTS = {
    "cake.txt": "Whisk the eggs with sugar and butter, then fold in the flour. Bake "
    "the cake in the oven until golden, and let the cake cool before frosting it.",
    "bread.txt": "Knead the dough with flour, yeast, salt and water. Let the dough "
    "rise, shape the loaf, and bake the bread in a hot oven until golden.",
    "cookies.txt": "Cream the butter and sugar, add the eggs and flour, and stir in "
    "chocolate. Bake the cookies in the oven until golden at the edges.",
}


def add_document(db, filename, text, source_type="TXT"):
    """Insert a document row directly (no file on disk) and return its id."""
    from app.models.document import Document

    doc = Document(
        filename=filename,
        source_type=source_type,
        word_count=len(text.split()),
        rel_path=f"{filename}.missing",
        text=text,
    )
    db.add(doc)
    db.commit()
    return doc.id


@pytest.fixture
def corpus(db_session):
    """The six sample documents above plus an empty one. Returns {filename: id}."""
    ids = {
        name: add_document(db_session, name, text)
        for name, text in {**AVIATION_TEXTS, **COOKING_TEXTS}.items()
    }
    ids["empty.txt"] = add_document(db_session, "empty.txt", "")
    return ids
