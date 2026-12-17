"""3. Full-text search.

Building the index is the analysis run: TF-IDF vectors for every document,
saved to disk. Searching turns the query into a vector with the same
vectorizer and ranks documents by cosine similarity to it (the classic
"vector space model" behind early search engines).

Documents uploaded after the index was built aren't searchable until the
index is rebuilt; deleted ones are filtered out of results.
"""

import re
import threading
from pathlib import Path

import joblib
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.analytics.common import RunContext, load_corpus, make_tfidf_vectorizer, strip_html
from app.models.document import Document

SNIPPET_CHARS = 240


class SearchIndexMissing(Exception):
    """The latest index run succeeded but its file is gone from disk."""


def index_path(run_id: int) -> Path:
    # Read config.ANALYSIS_DIR at call time (not `from app.config import ...`
    # at import time), so tests can point it somewhere else with monkeypatch.
    return config.ANALYSIS_DIR / f"search_index_{run_id}.joblib"


# ===== Build (the analysis run) =====


def run(ctx: RunContext) -> dict:
    corpus = load_corpus(ctx.db)
    if not corpus:
        raise ValueError("There are no documents to index")

    vectorizer = make_tfidf_vectorizer()
    matrix = vectorizer.fit_transform(doc.text for doc in corpus)
    ctx.report_progress(0.7)

    path = index_path(ctx.run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    # joblib is pickle with better handling of large arrays. Only ever load
    # files your own code wrote: unpickling untrusted data can run code.
    joblib.dump(
        {"vectorizer": vectorizer, "matrix": matrix, "doc_ids": [d.id for d in corpus]},
        path,
    )
    # Only the newest index is ever used; remove older ones.
    for old in path.parent.glob("search_index_*.joblib"):
        if old != path:
            old.unlink(missing_ok=True)

    return {
        "document_count": len(corpus),
        "vocabulary_size": len(vectorizer.vocabulary_),
        "index_file": path.name,
        "index_bytes": path.stat().st_size,
    }


# ===== Query =====

# Loading the index from disk on every search would be slow, so the most
# recently used one is kept in memory. The lock stops two requests from
# loading it at the same time.
_cache: dict[int, dict] = {}
_cache_lock = threading.Lock()


def _load_index(run_id: int) -> dict:
    with _cache_lock:
        if run_id not in _cache:
            path = index_path(run_id)
            if not path.is_file():
                raise SearchIndexMissing(path.name)
            _cache.clear()
            _cache[run_id] = joblib.load(path)
        return _cache[run_id]


def make_snippet(text: str, terms: list[str]) -> str:
    """A short passage around the first place any query term appears."""
    match = None
    if terms:
        pattern = r"\b(?:" + "|".join(map(re.escape, terms)) + r")\b"
        match = re.search(pattern, text, re.IGNORECASE)
    start = max(0, match.start() - SNIPPET_CHARS // 3) if match else 0
    end = min(len(text), start + SNIPPET_CHARS)
    passage = " ".join(text[start:end].split())  # collapse newlines and runs of spaces
    return ("…" if start > 0 else "") + passage + ("…" if end < len(text) else "")


def search(db: Session, run_id: int, query: str, limit: int) -> dict:
    index = _load_index(run_id)
    vectorizer = index["vectorizer"]

    query_vector = vectorizer.transform([query])
    feature_names = vectorizer.get_feature_names_out()
    terms = [str(feature_names[i]) for i in query_vector.indices]
    if not terms:
        # Every query word is a stop word or unknown to the index.
        return {"terms": [], "total": 0, "results": []}

    # Both sides are L2-normalized, so the dot product is cosine similarity.
    scores = (index["matrix"] @ query_vector.T).toarray().ravel()
    ranked = [(index["doc_ids"][i], float(scores[i])) for i in np.argsort(-scores) if scores[i] > 0]

    # Drop documents deleted since the index was built.
    existing = set(
        db.scalars(select(Document.id).where(Document.id.in_([d for d, _ in ranked])))
    )
    ranked = [(d, s) for d, s in ranked if d in existing]
    top = ranked[:limit]

    docs = {
        row.id: row
        for row in db.execute(
            select(Document.id, Document.filename, Document.source_type, Document.text)
            .where(Document.id.in_([d for d, _ in top]))
        )
    }
    results = [
        {
            "id": doc_id,
            "filename": docs[doc_id].filename,
            "source_type": docs[doc_id].source_type,
            "score": round(score, 4),
            "snippet": make_snippet(strip_html(docs[doc_id].text), terms),
        }
        for doc_id, score in top
    ]
    return {"terms": terms, "total": len(ranked), "results": results}
