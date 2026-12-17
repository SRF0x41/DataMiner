"""2. Text profile of every document: vocabulary, readability, key terms."""

from collections import Counter

import textstat

from app.analytics.common import (
    RunContext,
    content_words,
    doc_ref,
    finite_or_none,
    load_corpus,
    make_tfidf_vectorizer,
    top_weighted_terms,
    words,
)

TOP_TERMS = 10
# Readability needs sentence and syllable counts, which are slow on whole
# books. The first 200K characters (~35K words) give a stable estimate.
READABILITY_CHAR_LIMIT = 200_000
# Lexical diversity is measured over fixed-size windows; see below.
DIVERSITY_WINDOW = 1_000
# Readability formulas assume real sentences. Text without sentence
# punctuation (data dumps, one huge line) gives absurd scores like -18,000,
# so above this average sentence length the scores are reported as unknown.
MAX_PLAUSIBLE_SENTENCE_WORDS = 100


def lexical_diversity(tokens: list[str]) -> float | None:
    """Standardized type-token ratio: unique/total words, averaged over
    1,000-word windows.

    Plain unique/total always drops as a text gets longer (common words keep
    repeating), so a book would look "less varied" than a memo just for being
    long. Measuring equal-size windows makes documents comparable.
    """
    if not tokens:
        return None
    if len(tokens) < DIVERSITY_WINDOW:
        return len(set(tokens)) / len(tokens)
    windows = [
        tokens[i : i + DIVERSITY_WINDOW]
        for i in range(0, len(tokens) - DIVERSITY_WINDOW + 1, DIVERSITY_WINDOW)
    ]
    return sum(len(set(w)) / DIVERSITY_WINDOW for w in windows) / len(windows)


def readability(sample: str) -> dict:
    """Reading ease, grade level and sentence length, or None for each when
    the text has no words or no plausible sentence structure."""
    unknown = {"flesch_reading_ease": None, "grade_level": None, "avg_sentence_length": None}
    if not words(sample):
        return unknown
    words_per_sentence = textstat.words_per_sentence(sample)
    if words_per_sentence > MAX_PLAUSIBLE_SENTENCE_WORDS:
        return unknown
    return {
        # Flesch reading ease: ~0-100, higher = easier.
        # 60-70 is plain English; under 30 is academic.
        "flesch_reading_ease": finite_or_none(textstat.flesch_reading_ease(sample), 1),
        # Approximate US school grade needed to follow the text.
        "grade_level": finite_or_none(textstat.flesch_kincaid_grade(sample), 1),
        "avg_sentence_length": finite_or_none(words_per_sentence, 1),
    }


def run(ctx: RunContext) -> dict:
    corpus = load_corpus(ctx.db)
    if not corpus:
        return {"document_count": 0, "corpus_top_terms": [], "documents": []}

    # TF-IDF over the whole corpus gives each document's *distinctive* terms.
    vectorizer = make_tfidf_vectorizer()
    tfidf = vectorizer.fit_transform(doc.text for doc in corpus)
    feature_names = vectorizer.get_feature_names_out()
    ctx.report_progress(0.2)

    corpus_counts = Counter()  # total uses of each term
    corpus_doc_freq = Counter()  # number of documents using each term
    profiles = []

    for i, doc in enumerate(corpus):
        tokens = words(doc.text)
        counts = Counter(content_words(doc.text))
        corpus_counts.update(counts)
        corpus_doc_freq.update(counts.keys())

        profiles.append(
            {
                **doc_ref(doc),
                "word_count": doc.word_count,
                "unique_words": len(set(tokens)),
                "lexical_diversity": finite_or_none(lexical_diversity(tokens), 3),
                **readability(doc.text[:READABILITY_CHAR_LIMIT]),
                "top_terms": [
                    {"term": t, "count": c} for t, c in counts.most_common(TOP_TERMS)
                ],
                "distinctive_terms": top_weighted_terms(
                    tfidf[i].toarray(), feature_names, TOP_TERMS
                ),
            }
        )
        ctx.report_progress(0.2 + 0.8 * (i + 1) / len(corpus))

    return {
        "document_count": len(corpus),
        "readability_char_limit": READABILITY_CHAR_LIMIT,
        "corpus_top_terms": [
            {"term": t, "count": c, "documents": corpus_doc_freq[t]}
            for t, c in corpus_counts.most_common(25)
        ],
        "documents": profiles,
    }
