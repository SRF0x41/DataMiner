"""Unit tests for the analyses in app/analytics: call each run() directly with
a database session, no HTTP or background tasks involved.
"""

import pytest

from app.analytics import clusters, corpus_stats, entities, search, text_profiles
from app.analytics.common import RunContext, strip_html
from app.analytics.text_profiles import lexical_diversity, readability
from app.tests.conftest import AVIATION_TEXTS, COOKING_TEXTS, add_document


def make_ctx(db, run_id=1):
    progress = []
    ctx = RunContext(db=db, run_id=run_id, report_progress=progress.append)
    return ctx, progress


def topic(filename):
    return "aviation" if filename in AVIATION_TEXTS else "cooking"


# ===== Shared helpers =====


def test_strip_html_removes_tags_scripts_and_entities():
    page = "<html><head><style>p {color: red}</style></head><body><p>Fish &amp; chips</p><script>track()</script></body></html>"
    assert strip_html(page).split() == ["Fish", "&", "chips"]


def test_strip_html_leaves_plain_text_alone():
    text = "Altitude < 500 ft and speed > 120 kt"
    assert strip_html(text) == text


# ===== 1. Corpus statistics =====


def test_corpus_stats(db_session, corpus):
    ctx, progress = make_ctx(db_session)
    result = corpus_stats.run(ctx)

    word_counts = [len(t.split()) for t in {**AVIATION_TEXTS, **COOKING_TEXTS}.values()] + [0]
    assert result["document_count"] == 7
    assert result["total_words"] == sum(word_counts)
    assert result["empty_documents"] == 1
    assert result["by_type"] == [{"source_type": "TXT", "documents": 7, "words": sum(word_counts)}]
    assert sum(b["count"] for b in result["word_count_histogram"]) == 7
    assert result["smallest"][0]["filename"] == "empty.txt"
    assert progress  # it reported progress at least once


def test_corpus_stats_on_empty_corpus(db_session):
    ctx, _ = make_ctx(db_session)
    result = corpus_stats.run(ctx)

    assert result["document_count"] == 0
    assert result["total_words"] == 0
    assert result["largest"] == []


# ===== 2. Text profiles =====


def test_lexical_diversity_is_comparable_across_lengths():
    varied = [f"word{i}" for i in range(3_000)]  # never repeats
    repetitive = ["the", "cat"] * 1_500

    assert lexical_diversity(varied) == 1.0
    assert lexical_diversity(repetitive) < 0.01
    assert lexical_diversity([]) is None


def test_readability_of_normal_text():
    scores = readability("The pilot landed. The crew was fine. Everyone went home.")
    assert scores["avg_sentence_length"] == pytest.approx(3.3, abs=0.1)
    assert scores["flesch_reading_ease"] > 60  # short words, short sentences


def test_readability_is_unknown_without_sentences():
    # 5,000 words and not one full stop: the formulas would return nonsense.
    assert readability("word " * 5_000) == {
        "flesch_reading_ease": None,
        "grade_level": None,
        "avg_sentence_length": None,
    }


def test_text_profiles(db_session, corpus):
    ctx, _ = make_ctx(db_session)
    result = text_profiles.run(ctx)

    assert result["document_count"] == 7
    profiles = {p["filename"]: p for p in result["documents"]}

    cake = profiles["cake.txt"]
    assert cake["top_terms"][0] == {"term": "cake", "count": 2}
    assert "the" not in [t["term"] for t in cake["top_terms"]]  # stop words removed
    # "cake" appears in no other document, so TF-IDF ranks it as distinctive.
    assert "cake" in [t["term"] for t in cake["distinctive_terms"]][:3]
    assert cake["flesch_reading_ease"] is not None

    empty = profiles["empty.txt"]
    assert empty["unique_words"] == 0
    assert empty["flesch_reading_ease"] is None
    assert empty["top_terms"] == [] and empty["distinctive_terms"] == []

    corpus_terms = {t["term"]: t for t in result["corpus_top_terms"]}
    assert corpus_terms["aircraft"]["documents"] == 3


# ===== 3. Search =====


def test_search_index_and_query(db_session, corpus, analysis_dir):
    ctx, _ = make_ctx(db_session, run_id=7)
    built = search.run(ctx)

    assert built["document_count"] == 7
    assert (analysis_dir / built["index_file"]).is_file()

    found = search.search(db_session, run_id=7, query="golden bread", limit=10)

    assert found["terms"] == ["bread", "golden"]
    assert found["results"][0]["filename"] == "bread.txt"  # matches both words
    assert {r["filename"] for r in found["results"]} == {"bread.txt", "cake.txt", "cookies.txt"}
    assert "golden" in found["results"][0]["snippet"]


def test_search_keeps_only_the_newest_index_file(db_session, corpus, analysis_dir):
    search.run(make_ctx(db_session, run_id=1)[0])
    search.run(make_ctx(db_session, run_id=2)[0])

    assert [p.name for p in analysis_dir.iterdir()] == ["search_index_2.joblib"]


def test_search_with_only_stop_words_finds_nothing(db_session, corpus):
    search.run(make_ctx(db_session)[0])

    assert search.search(db_session, 1, "the and of", 10) == {"terms": [], "total": 0, "results": []}


def test_search_index_needs_documents(db_session):
    with pytest.raises(ValueError, match="no documents"):
        search.run(make_ctx(db_session)[0])


def test_snippet_is_centered_on_the_match():
    text = "x " * 500 + "the ENGINE failed " + "y " * 500
    snippet = search.make_snippet(text, ["engine"])

    assert snippet.startswith("…") and snippet.endswith("…")
    assert "ENGINE failed" in snippet
    assert len(snippet) <= search.SNIPPET_CHARS + 2


# ===== 4. Similarity & clusters =====


def test_clusters_separate_topics(db_session, corpus):
    ctx, _ = make_ctx(db_session)
    result = clusters.run(ctx)

    assert result["document_count"] == 7
    assert result["clustered_documents"] == 6
    assert result["excluded"] == [{"id": corpus["empty.txt"], "filename": "empty.txt", "source_type": "TXT"}]

    docs = {d["filename"]: d for d in result["documents"]}
    for name, doc in docs.items():
        # The most similar document is always about the same topic...
        assert topic(doc["similar"][0]["filename"]) == topic(name)
        # ...and no cluster mixes the two topics.
        for other_name, other in docs.items():
            if doc["cluster"] == other["cluster"]:
                assert topic(other_name) == topic(name)

    assert sum(c["size"] for c in result["clusters"]) == 6
    assert result["near_duplicates"] == []


def test_clusters_find_near_duplicates(db_session, corpus):
    copy_id = add_document(db_session, "cake-copy.txt", COOKING_TEXTS["cake.txt"])

    result = clusters.run(make_ctx(db_session)[0])

    [pair] = result["near_duplicates"]
    assert {pair["a"]["id"], pair["b"]["id"]} == {corpus["cake.txt"], copy_id}
    assert pair["similarity"] == pytest.approx(1.0)


def test_clusters_need_three_documents(db_session):
    add_document(db_session, "a.txt", "engine runway pilot")
    add_document(db_session, "b.txt", "flour sugar oven")

    with pytest.raises(ValueError, match="at least 3 documents"):
        clusters.run(make_ctx(db_session)[0])


# ===== 5. Entities =====


@pytest.mark.parametrize(
    "text, expected",
    [
        ("a Boeing 737-800 and a B737 and a B-737", {"Boeing 737": 3}),
        ("the A320 and an Airbus A321-200", {"Airbus A320": 1, "Airbus A321": 1}),
        ("a Cessna 172, a C182 and a PA-28", {"Cessna 172": 1, "Cessna 182": 1, "Piper PA-28": 1}),
        ("a CRJ-200, an ERJ145 and an MD-80", {"CRJ-200": 1, "ERJ-145": 1, "MD-80": 1}),
        ("737 people sat in row A3", {}),  # bare numbers aren't aircraft
    ],
)
def test_find_aircraft(text, expected):
    assert entities.find_aircraft(text) == expected


def test_find_flight_phases():
    text = "Taxiing out, then takeoff. During the approach and on final approach we had a hard landing."

    assert entities.find_flight_phases(text) == {"Taxi": 1, "Takeoff": 1, "Approach": 2, "Landing": 1}


def test_entities(db_session, corpus):
    ctx, _ = make_ctx(db_session)
    result = entities.run(ctx)

    assert result["document_count"] == 7
    aircraft = {a["name"]: a for a in result["corpus"]["aircraft"]}
    assert set(aircraft) == {"Boeing 737", "Cessna 172", "Airbus A320"}
    assert all(a["documents"] == 1 and a["mentions"] == 1 for a in aircraft.values())

    phases = {p["phase"]: p for p in result["corpus"]["flight_phases"]}
    assert list(phases) == list(entities.FLIGHT_PHASES)  # in flight order
    assert phases["Takeoff"]["documents"] == 1
    # "On final approach" counts; "a second approach" has no qualifier, so it doesn't.
    assert phases["Approach"]["mentions"] == 1

    # spaCy's model: exact labels can vary, so only check something was found.
    places = {e["text"] for e in result["corpus"]["entities"]["GPE"]}
    assert places & {"Texas", "Chicago", "Denver"}

    cake = next(d for d in result["documents"] if d["filename"] == "cake.txt")
    assert cake["aircraft"] == [] and cake["flight_phases"] == []


def test_entities_rank_by_documents_not_mentions(db_session):
    add_document(db_session, "a.txt", "B737 B737 B737 B737 B737 and an A320.")
    add_document(db_session, "b.txt", "Another A320.")

    aircraft = entities.run(make_ctx(db_session)[0])["corpus"]["aircraft"]

    assert [a["name"] for a in aircraft] == ["Airbus A320", "Boeing 737"]
    assert aircraft[1] == {"name": "Boeing 737", "mentions": 5, "documents": 1}
