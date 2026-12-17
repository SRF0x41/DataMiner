"""1. Corpus statistics: counts and sizes, computed mostly in SQL."""

import statistics

from sqlalchemy import func, select

from app.analytics.common import RunContext
from app.models.document import Document

# Word-count buckets on a log scale: document sizes range from empty files
# to whole books, so equal-width buckets would put almost everything in one.
BUCKETS = [
    ("0", 0, 0),
    ("1–99", 1, 99),
    ("100–999", 100, 999),
    ("1K–10K", 1_000, 9_999),
    ("10K–100K", 10_000, 99_999),
    ("100K+", 100_000, None),
]


def run(ctx: RunContext) -> dict:
    db = ctx.db

    # One aggregate query instead of loading every row into Python.
    total, total_words, avg_words = db.execute(
        select(
            func.count(Document.id),
            func.coalesce(func.sum(Document.word_count), 0),
            func.avg(Document.word_count),
        )
    ).one()

    by_type = db.execute(
        select(
            Document.source_type,
            func.count(Document.id),
            func.sum(Document.word_count),
        )
        .group_by(Document.source_type)
        .order_by(func.count(Document.id).desc())
    ).all()
    ctx.report_progress(0.4)

    # Median and buckets need every value; word counts are small ints, so fine.
    word_counts = db.scalars(select(Document.word_count)).all()
    histogram = []
    for label, low, high in BUCKETS:
        count = sum(1 for w in word_counts if w >= low and (high is None or w <= high))
        histogram.append({"label": label, "min": low, "max": high, "count": count})
    ctx.report_progress(0.7)

    def extremes(order_by):
        rows = db.execute(
            select(Document.id, Document.filename, Document.source_type, Document.word_count)
            .order_by(order_by, Document.id)
            .limit(5)
        )
        return [
            {"id": i, "filename": f, "source_type": t, "word_count": w}
            for i, f, t, w in rows
        ]

    return {
        "document_count": total,
        "total_words": int(total_words),
        "average_words": round(float(avg_words), 1) if avg_words is not None else 0,
        "median_words": statistics.median(word_counts) if word_counts else 0,
        "empty_documents": sum(1 for w in word_counts if w == 0),
        "by_type": [
            {"source_type": t, "documents": n, "words": int(w or 0)}
            for t, n, w in by_type
        ],
        "word_count_histogram": histogram,
        "largest": extremes(Document.word_count.desc()),
        "smallest": extremes(Document.word_count.asc()),
    }
