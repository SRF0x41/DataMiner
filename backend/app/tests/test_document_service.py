"""Unit tests for document_service: call the functions directly with a session,
no HTTP involved. Useful for behaviour the router can't easily trigger, such as
a failing commit.
"""

import pytest

from app.models.document import Document
from app.schemas.document import ListDocuments
from app.services.document_service import (
    _parse_docx,
    _parse_pdf,
    delete_document_by_filename,
    get_document_by_filename,
    get_document_by_id,
    list_documents_by_name,
    store_document,
)

# ===== store_document =====


def test_store_document_saves_row_and_file(db_session, storage_dir):
    doc = store_document(db_session, "notes.txt", b"one two")

    assert doc.id is not None
    assert doc.text == "one two"
    assert doc.word_count == 2
    assert (storage_dir / doc.rel_path).read_bytes() == b"one two"


def test_store_document_returns_none_for_duplicate_filename(db_session, storage_dir):
    store_document(db_session, "notes.txt", b"first")

    assert store_document(db_session, "notes.txt", b"second") is None
    assert len(list(storage_dir.iterdir())) == 1


def test_store_document_removes_file_when_commit_fails(
    db_session, storage_dir, monkeypatch
):
    def broken_commit():
        raise RuntimeError("database went away")

    monkeypatch.setattr(db_session, "commit", broken_commit)

    with pytest.raises(RuntimeError):
        store_document(db_session, "notes.txt", b"hello")

    assert list(storage_dir.iterdir()) == []  # no orphaned file left behind


# ===== lookups =====


def test_get_document_by_id_and_filename(db_session, storage_dir):
    doc = store_document(db_session, "notes.txt", b"hi")

    assert get_document_by_id(db_session, doc.id) is doc
    assert get_document_by_filename(db_session, "notes.txt") is doc


def test_lookups_return_none_when_missing(db_session):
    assert get_document_by_id(db_session, 123) is None
    assert get_document_by_filename(db_session, "nope.txt") is None


# ===== list / delete =====


def test_list_documents_by_name(db_session, storage_dir):
    for name in ["first.txt", "second.txt", "third.txt"]:
        store_document(db_session, name, b"x")

    result = list_documents_by_name(db_session, offset=1, limit=1)

    assert result == ListDocuments(total=3, limit=1, offset=1, doc_names=["second.txt"])


def test_delete_document_by_filename(db_session, storage_dir):
    store_document(db_session, "bye.txt", b"x")

    assert delete_document_by_filename(db_session, "bye.txt") is True
    assert db_session.query(Document).count() == 0
    assert delete_document_by_filename(db_session, "bye.txt") is False


# ===== parsers =====


def test_parse_pdf(pdf_bytes):
    assert "hello from a pdf" in _parse_pdf(pdf_bytes)


@pytest.mark.xfail(
    strict=True,
    reason="`Document` is imported from docx and then from app.models.document; "
    "the second import wins, so this calls the SQLAlchemy model",
)
def test_parse_docx_skips_blank_paragraphs(docx_bytes):
    assert _parse_docx(docx_bytes) == "hello from a docx\nsecond paragraph"
