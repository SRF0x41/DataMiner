"""HTTP-level tests for /analytics: starting runs, following them, results, search.

TestClient runs background tasks before client.post() returns, so by the time
a POST to /analytics/{kind}/runs comes back, the run has already finished.
"""

from datetime import datetime, timezone

import pytest

from app.analytics import ANALYSES
from app.models.analysis import AnalysisRun
from app.services.analysis_service import fail_interrupted_runs


def start(client, kind):
    return client.post(f"/analytics/{kind}/runs")


def add_running_run(db, kind):
    run = AnalysisRun(kind=kind, status="running", progress=0.3, started_at=datetime.now(timezone.utc))
    db.add(run)
    db.commit()
    return run


# ===== GET /analytics =====


def test_overview_before_any_run(client, corpus):
    res = client.get("/analytics")

    assert res.status_code == 200
    body = res.json()
    assert body["document_count"] == 7
    assert [a["kind"] for a in body["analyses"]] == list(ANALYSES)
    assert all(a["latest_run"] is None and a["last_success"] is None for a in body["analyses"])


def test_overview_shows_latest_and_last_successful_run(client, corpus, db_session):
    first = start(client, "corpus_stats").json()
    running = add_running_run(db_session, "corpus_stats")

    stats = next(a for a in client.get("/analytics").json()["analyses"] if a["kind"] == "corpus_stats")

    assert stats["latest_run"]["id"] == running.id
    assert stats["latest_run"]["status"] == "running"
    assert stats["last_success"]["id"] == first["id"]


# ===== POST /analytics/{kind}/runs =====


@pytest.mark.parametrize("kind", ["corpus_stats", "text_profiles", "search_index", "clusters"])
def test_run_succeeds_and_result_is_served(client, corpus, kind):
    res = start(client, kind)

    assert res.status_code == 202
    run = res.json()
    assert res.headers["location"] == f"/analytics/runs/{run['id']}"
    assert "result" not in run  # the 202 body is just the run's status

    done = client.get(f"/analytics/runs/{run['id']}").json()
    assert done["status"] == "succeeded", done["error"]
    assert done["progress"] == 1.0
    assert done["finished_at"] is not None
    assert done["result"]["document_count"] == done["document_count"]

    latest = client.get(f"/analytics/{kind}")
    assert latest.status_code == 200
    assert latest.json()["id"] == run["id"]


def test_entities_run(client, corpus):
    # Separate from the parametrized test above: loads the spaCy model.
    run = start(client, "entities").json()

    assert client.get(f"/analytics/runs/{run['id']}").json()["status"] == "succeeded"


def test_start_while_running_returns_409(client, corpus, db_session):
    add_running_run(db_session, "clusters")

    res = start(client, "clusters")

    assert res.status_code == 409
    assert res.json() == {"detail": "A clusters run is already in progress"}


def test_a_running_run_only_blocks_its_own_kind(client, corpus, db_session):
    add_running_run(db_session, "clusters")
    assert start(client, "corpus_stats").status_code == 202


def test_unknown_kind_returns_422(client):
    assert start(client, "astrology").status_code == 422
    assert client.get("/analytics/astrology").status_code == 422


def test_failing_run_records_the_error(client):
    # An empty corpus can't be clustered: the run fails, the request doesn't.
    res = start(client, "clusters")
    assert res.status_code == 202

    run = client.get(f"/analytics/runs/{res.json()['id']}").json()
    assert run["status"] == "failed"
    assert "at least 3 documents" in run["error"]
    assert run["result"] is None
    assert client.get("/analytics/clusters").status_code == 404


def test_interrupted_runs_are_marked_failed(db_session):
    run = add_running_run(db_session, "entities")

    assert fail_interrupted_runs(db_session) == 1

    db_session.refresh(run)
    assert run.status == "failed"
    assert "restarted" in run.error


# ===== GET /analytics/{kind}, /analytics/runs/{id} =====


def test_result_before_any_run_returns_404(client):
    res = client.get("/analytics/corpus_stats")

    assert res.status_code == 404
    assert res.json() == {"detail": "No successful corpus_stats run yet"}


def test_unknown_run_returns_404(client):
    assert client.get("/analytics/runs/999").status_code == 404


# ===== GET /analytics/search =====


def test_search_before_index_returns_409(client, corpus):
    res = client.get("/analytics/search", params={"q": "engine"})

    assert res.status_code == 409
    assert "search index" in res.json()["detail"]


def test_search(client, corpus):
    run = start(client, "search_index").json()

    res = client.get("/analytics/search", params={"q": "engine runway", "limit": 2})

    assert res.status_code == 200
    body = res.json()
    assert body["query"] == "engine runway"
    assert body["terms"] == ["engine", "runway"]
    assert body["total"] == 3  # all three aviation documents match
    assert len(body["results"]) == 2  # but only `limit` are returned
    assert body["index_run_id"] == run["id"]
    assert body["indexed_documents"] == 7
    scores = [r["score"] for r in body["results"]]
    assert scores == sorted(scores, reverse=True)


def test_search_skips_documents_deleted_after_indexing(client, corpus, db_session):
    start(client, "search_index")
    from app.models.document import Document

    db_session.delete(db_session.get(Document, corpus["bread.txt"]))
    db_session.commit()

    body = client.get("/analytics/search", params={"q": "dough"}).json()
    assert body["results"] == [] and body["total"] == 0


def test_search_with_missing_index_file_returns_409(client, corpus, analysis_dir):
    start(client, "search_index")
    for f in analysis_dir.iterdir():
        f.unlink()

    res = client.get("/analytics/search", params={"q": "engine"})

    assert res.status_code == 409
    assert "missing" in res.json()["detail"]


@pytest.mark.parametrize("params", [{}, {"q": ""}, {"q": "engine", "limit": 0}, {"q": "engine", "limit": 51}])
def test_search_validates_parameters(client, params):
    assert client.get("/analytics/search", params=params).status_code == 422
