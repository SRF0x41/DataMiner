"""The analyses DataMiner can run on demand.

Each analysis is a function `run(ctx: RunContext) -> dict`. It reads
documents through ctx.db, reports progress through ctx.report_progress, and
returns a JSON-serializable dict that is stored as the run's result.

To add an analysis: write the module, add a member to AnalysisKind, and
register it in ANALYSES below. The API and the run bookkeeping pick it up.
"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from app.analytics import clusters, corpus_stats, entities, search, text_profiles
from app.analytics.common import RunContext


class AnalysisKind(StrEnum):
    CORPUS_STATS = "corpus_stats"
    TEXT_PROFILES = "text_profiles"
    SEARCH_INDEX = "search_index"
    CLUSTERS = "clusters"
    ENTITIES = "entities"


@dataclass(frozen=True)
class Analysis:
    kind: AnalysisKind
    title: str
    description: str
    run: Callable[[RunContext], dict]


ANALYSES: dict[AnalysisKind, Analysis] = {
    a.kind: a
    for a in [
        Analysis(
            AnalysisKind.CORPUS_STATS,
            "Corpus statistics",
            "Document counts by type, word totals and the spread of document sizes.",
            corpus_stats.run,
        ),
        Analysis(
            AnalysisKind.TEXT_PROFILES,
            "Text profiles",
            "Per document: vocabulary, lexical diversity, readability, "
            "most frequent terms and the TF-IDF terms that set it apart.",
            text_profiles.run,
        ),
        Analysis(
            AnalysisKind.SEARCH_INDEX,
            "Search index",
            "Builds the TF-IDF index that full-text search ranks documents with.",
            search.run,
        ),
        Analysis(
            AnalysisKind.CLUSTERS,
            "Similarity & clusters",
            "Related documents by cosine similarity, near-duplicates, and k-means "
            "topic clusters on LSA vectors.",
            clusters.run,
        ),
        Analysis(
            AnalysisKind.ENTITIES,
            "Entity extraction",
            "People, organizations, places and dates (spaCy), plus aircraft types "
            "and phases of flight (regex).",
            entities.run,
        ),
    ]
}
