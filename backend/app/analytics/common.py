"""Pieces shared by every analysis: loading the corpus, tokenizing, TF-IDF."""

import html
import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.document import Document


@dataclass
class RunContext:
    """What an analysis function receives when it runs."""

    db: Session
    run_id: int
    # Call with a number from 0.0 to 1.0 to update the run's progress bar.
    report_progress: Callable[[float], None]


class CorpusDocument(NamedTuple):
    id: int
    filename: str
    source_type: str
    word_count: int
    text: str


def load_corpus(db: Session) -> list[CorpusDocument]:
    """Every document with its full text, oldest first.

    Fine for a few thousand documents; past that you'd stream in batches
    instead of holding all the text in memory at once.
    """
    rows = db.execute(
        select(
            Document.id,
            Document.filename,
            Document.source_type,
            Document.word_count,
            Document.text,
        ).order_by(Document.id)
    )
    return [
        CorpusDocument(id, filename, source_type, word_count, strip_html(text))
        for id, filename, source_type, word_count, text in rows
    ]


# HTML files are stored as TXT with their markup, so tags, attributes and
# scripts would otherwise show up as "words" (href, div, cdn...).
_HTML_HINT = re.compile(r"<(?:!doctype|html|head|body|div|p|span|a)\b", re.IGNORECASE)
_SCRIPT_OR_STYLE = re.compile(r"<(script|style)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_TAG = re.compile(r"<[^>]+>")


def strip_html(text: str) -> str:
    """Plain text from HTML; anything that doesn't look like HTML is unchanged."""
    if not _HTML_HINT.search(text[:5_000]):
        return text
    text = _SCRIPT_OR_STYLE.sub(" ", text)
    text = _TAG.sub(" ", text)
    return html.unescape(text)  # &amp; -> &, &nbsp; -> space, ...


def doc_ref(doc: CorpusDocument) -> dict:
    """The small identifying part of a document that results refer to."""
    return {"id": doc.id, "filename": doc.filename, "source_type": doc.source_type}


# ===== Tokenizing =====

# A "word" is 3+ letters. This drops numbers, single letters and most of the
# symbol noise that PDF extraction leaves behind (equations, page numbers).
WORD_PATTERN = r"(?u)\b[a-zA-Z][a-zA-Z]{2,}\b"
_WORD_RE = re.compile(WORD_PATTERN)

# scikit-learn's English list, plus words that are everywhere in papers and
# reports but say nothing about what a document is about.
STOP_WORDS = frozenset(
    ENGLISH_STOP_WORDS
    | {
        "also", "can", "may", "use", "used", "using", "one", "two", "three",
        "et", "al", "fig", "figure", "table", "section", "page", "pp", "vol",
        "eq", "doi", "http", "https", "www", "com", "org", "html", "pdf",
    }
)  # fmt: skip


def words(text: str) -> list[str]:
    """All words in the text, lowercased, stop words included."""
    return [w.lower() for w in _WORD_RE.findall(text)]


def content_words(text: str) -> list[str]:
    """Words with the stop words removed."""
    return [w for w in words(text) if w not in STOP_WORDS]


# ===== TF-IDF =====


def make_tfidf_vectorizer() -> TfidfVectorizer:
    """The one TF-IDF configuration used by profiles, search and clustering.

    TF-IDF scores a word in a document highly when it is frequent in that
    document (TF) but rare across the corpus (IDF). sublinear_tf uses
    1 + log(count) instead of the raw count, so a word that appears 500 times
    isn't scored as 500x more important than one that appears once.
    Each row is L2-normalized, so the dot product of two rows is their cosine
    similarity.
    """
    return TfidfVectorizer(
        token_pattern=WORD_PATTERN,
        lowercase=True,
        stop_words=sorted(STOP_WORDS),
        sublinear_tf=True,
        dtype=np.float32,
    )


def top_weighted_terms(weights, feature_names, n: int) -> list[dict]:
    """The n highest-weighted terms of one TF-IDF row (or any 1-D weights)."""
    weights = np.asarray(weights).ravel()
    if not weights.any():
        return []
    top = np.argsort(weights)[::-1][:n]
    return [
        {"term": str(feature_names[i]), "score": round(float(weights[i]), 4)}
        for i in top
        if weights[i] > 0
    ]


def finite_or_none(value, digits: int = 2) -> float | None:
    """Round a float for JSON; NaN and infinity become None (JSON has neither)."""
    if value is None:
        return None
    value = float(value)
    return round(value, digits) if math.isfinite(value) else None
