"""HTTP-level tests for /documents: request in, status code + JSON out.

Tests marked xfail(strict=True) describe behaviour the code doesn't have yet
(known bugs). They are reported as "xfailed" and don't break the run. Once you
fix the bug the test passes, strict=True turns that into a failure, and that
is your cue to delete the marker.
"""

import pytest

from app.models.document import Document
from app.tests.conftest import upload

# ===== POST /documents =====


def test_upload_text_returns_201_with_metadata(client):
    res = upload(client, "notes.txt", b"one two three")

    assert res.status_code == 201
    body = res.json()
    assert isinstance(body["id"], int)
    assert body["filename"] == "notes.txt"
    assert body["source_type"] == "TXT"
    assert body["word_count"] == 3
    assert "text" not in body  # DocumentOut doesn't expose the full text


def test_upload_saves_original_bytes_under_a_generated_name(client, storage_dir):
    content = b"keep these exact bytes"
    body = upload(client, "notes.txt", content).json()

    rel_path = body["rel_path"]
    assert rel_path.endswith(".txt")
    assert "notes" not in rel_path  # stored under a uuid, not the user's filename
    assert (storage_dir / rel_path).read_bytes() == content


def test_upload_pdf(client, pdf_bytes):
    body = upload(client, "report.pdf", pdf_bytes).json()

    assert body["source_type"] == "PDF"
    assert body["word_count"] == 4  # "hello from a pdf"
    assert body["rel_path"].endswith(".pdf")


def test_type_is_detected_from_content_not_extension(client, pdf_bytes):
    body = upload(client, "misleading.txt", pdf_bytes).json()
    assert body["source_type"] == "PDF"


def test_upload_docx(client, docx_bytes):
    res = upload(client, "letter.docx", docx_bytes)

    assert res.status_code == 201
    assert res.json()["source_type"] == "DOCX"
    assert res.json()["word_count"] == 6


def test_upload_duplicate_filename_returns_409_and_writes_nothing(client, storage_dir):
    assert upload(client, "dup.txt", b"first").status_code == 201

    res = upload(client, "dup.txt", b"second")

    assert res.status_code == 409
    assert "dup.txt" in res.json()["detail"]
    assert len(list(storage_dir.iterdir())) == 1  # only the first upload is on disk


def test_upload_without_file_returns_422(client):
    assert client.post("/documents").status_code == 422


@pytest.mark.xfail(
    strict=True,
    reason="non-UTF-8 text raises UnicodeDecodeError, so the client gets a 500",
)
def test_upload_non_utf8_text_is_rejected_cleanly(client):
    res = upload(client, "latin1.txt", "café".encode("latin-1"))
    assert res.status_code in (400, 415, 422)


@pytest.mark.xfail(
    strict=True,
    reason="STORAGE_DIR is only created when config.py is imported; if the "
    "folder is deleted while the server runs, every upload returns 500",
)
def test_upload_recreates_missing_storage_dir(client, storage_dir):
    storage_dir.rmdir()

    res = upload(client, "notes.txt", b"hello")

    assert res.status_code == 201
    assert (storage_dir / res.json()["rel_path"]).is_file()


# ===== GET /documents/{document_id} =====


def test_get_document_by_id(client):
    created = upload(client, "a.txt", b"alpha").json()

    res = client.get(f"/documents/{created['id']}")

    assert res.status_code == 200
    assert res.json() == created


def test_get_document_by_id_not_found(client):
    res = client.get("/documents/9999")

    assert res.status_code == 404
    assert res.json() == {"detail": "Document not found"}


def test_get_document_by_id_must_be_an_int(client):
    assert client.get("/documents/abc").status_code == 422


# ===== GET /documents/directory =====


def test_directory_empty(client):
    res = client.get("/documents/directory")

    # Also checks route order: "directory" must not be parsed as a document_id.
    assert res.status_code == 200
    assert res.json() == {"total": 0, "limit": 20, "offset": 0, "doc_names": []}


def test_directory_pages_in_upload_order(client):
    for name in ["c.txt", "a.txt", "b.txt"]:
        upload(client, name, b"x")

    first = client.get("/documents/directory", params={"limit": 2, "offset": 0}).json()
    second = client.get("/documents/directory", params={"limit": 2, "offset": 2}).json()

    assert first == {
        "total": 3,
        "limit": 2,
        "offset": 0,
        "doc_names": ["c.txt", "a.txt"],
    }
    assert second == {"total": 3, "limit": 2, "offset": 2, "doc_names": ["b.txt"]}


@pytest.mark.parametrize("limit", [0, 101])
def test_directory_limit_out_of_range_returns_422(client, limit):
    assert (
        client.get("/documents/directory", params={"limit": limit}).status_code == 422
    )


# ===== GET /documents/by-filename =====


def test_get_by_filename(client):
    created = upload(client, "find-me.txt", b"hi").json()

    res = client.get("/documents/by-filename", params={"filename": "find-me.txt"})

    assert res.status_code == 200
    assert res.json() == created


@pytest.mark.xfail(
    strict=True,
    reason="the endpoint returns None, which fails DocumentOut validation (500) "
    "instead of raising a 404",
)
def test_get_by_filename_not_found(client):
    res = client.get("/documents/by-filename", params={"filename": "nope.txt"})
    assert res.status_code == 404


# ===== GET /documents/{document_id}/file =====


def test_get_file_returns_original_text(client):
    created = upload(client, "notes.txt", b"plain text body").json()

    res = client.get(f"/documents/{created['id']}/file")

    assert res.status_code == 200
    assert res.content == b"plain text body"
    assert res.headers["content-type"].startswith("text/plain")
    assert res.headers["content-disposition"].startswith("inline")
    assert "notes.txt" in res.headers["content-disposition"]


def test_get_file_returns_pdf(client, pdf_bytes):
    created = upload(client, "report.pdf", pdf_bytes).json()

    res = client.get(f"/documents/{created['id']}/file")

    assert res.status_code == 200
    assert res.content == pdf_bytes
    assert res.headers["content-type"] == "application/pdf"


def test_get_file_unknown_document(client):
    res = client.get("/documents/9999/file")

    assert res.status_code == 404
    assert res.json() == {"detail": "Document not found"}


def test_get_file_missing_on_disk(client, storage_dir):
    created = upload(client, "notes.txt", b"hi").json()
    (storage_dir / created["rel_path"]).unlink()

    res = client.get(f"/documents/{created['id']}/file")

    assert res.status_code == 404
    assert res.json() == {"detail": "File not found"}


def test_get_file_refuses_paths_outside_storage(client, db_session, storage_dir):
    # A real file just outside the storage folder, and a row that points at it.
    secret = storage_dir.parent / "secret.txt"
    secret.write_text("do not serve me")
    doc = Document(
        filename="evil.txt",
        source_type="TXT",
        word_count=0,
        rel_path="../secret.txt",
        text="",
    )
    db_session.add(doc)
    db_session.commit()

    res = client.get(f"/documents/{doc.id}/file")

    assert res.status_code == 404
    assert "do not serve me" not in res.text


# ===== DELETE /documents =====


def test_delete_document(client):
    upload(client, "bye.txt", b"x")

    res = client.delete("/documents", params={"filename": "bye.txt"})

    assert res.status_code == 204
    assert client.get("/documents/directory").json()["total"] == 0


def test_delete_missing_document_returns_404(client):
    res = client.delete("/documents", params={"filename": "never-uploaded.txt"})

    assert res.status_code == 404
    assert res.json() == {"detail": "Document not found"}


def test_delete_removes_file_from_storage(client, storage_dir):
    upload(client, "bye.txt", b"x")

    client.delete("/documents", params={"filename": "bye.txt"})

    assert list(storage_dir.iterdir()) == []


def test_delete_succeeds_when_file_already_gone(client, storage_dir):
    rel_path = upload(client, "bye.txt", b"x").json()["rel_path"]
    (storage_dir / rel_path).unlink()

    res = client.delete("/documents", params={"filename": "bye.txt"})

    assert res.status_code == 204


def test_delete_never_touches_files_outside_storage(client, db_session, storage_dir):
    secret = storage_dir.parent / "secret.txt"
    secret.write_text("keep me")
    db_session.add(
        Document(
            filename="evil.txt",
            source_type="TXT",
            word_count=0,
            rel_path="../secret.txt",
            text="",
        )
    )
    db_session.commit()

    res = client.delete("/documents", params={"filename": "evil.txt"})

    assert res.status_code == 204  # the row is removed...
    assert secret.read_text() == "keep me"  # ...but the outside file is not
