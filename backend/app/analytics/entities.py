"""5. Information extraction: named entities, aircraft types, flight phases.

Two techniques side by side:
  * spaCy's statistical named-entity recognizer (people, organizations,
    places, dates...). It generalizes to names it has never seen.
  * Hand-written regular expressions for domain facts spaCy doesn't know
    about: aircraft models and phases of flight. Precise, but they only find
    what you thought to write a pattern for.
"""

import functools
import re
from collections import Counter

from app.analytics.common import RunContext, doc_ref, load_corpus

MODEL = "en_core_web_sm"
# spaCy processes roughly 10-50K words a second on a laptop. Capping each
# document keeps a run over books to a minute or so; regexes see the full text.
ENTITY_CHAR_LIMIT = 100_000
TOP_PER_DOCUMENT = 8
TOP_IN_CORPUS = 15

ENTITY_LABELS = {
    "PERSON": "People",
    "ORG": "Organizations",
    "GPE": "Countries & cities",
    "LOC": "Other locations",
    "FAC": "Facilities",
    "PRODUCT": "Products",
    "DATE": "Dates",
}

# (pattern, function turning a match into one normalized name). Normalizing
# means "B737-800", "Boeing 737" and "b-737" all count as "Boeing 737".
AIRCRAFT_PATTERNS = [
    (re.compile(r"\b(?:Boeing\s*|B-?)(7[1-8]7)(?:-\d{1,3}[A-Z]{0,2})?\b", re.I), lambda m: f"Boeing {m[1]}"),
    (re.compile(r"\b(?:Airbus\s*)?A-?(3[0-8]\d)(?:-\d{3})?\b"), lambda m: f"Airbus A{m[1]}"),
    (re.compile(r"\b(?:Cessna\s*|C-?)(1[5-9]\d|2[01]\d)\b"), lambda m: f"Cessna {m[1]}"),
    (re.compile(r"\b(?:Piper\s*)?PA-?(\d{2})\b"), lambda m: f"Piper PA-{m[1]}"),
    (re.compile(r"\b(CRJ|ERJ|EMB)-?(\d{3})\b", re.I), lambda m: f"{m[1].upper()}-{m[2]}"),
    (re.compile(r"\bMD-?(\d{2})\b"), lambda m: f"MD-{m[1]}"),
    (re.compile(r"\bDHC-?(\d)\b"), lambda m: f"DHC-{m[1]}"),
]  # fmt: skip

# Phrases that signal each phase of flight. Heuristic: "climb" also matches
# "climb the stairs" in a novel, which is why approach needs a qualifier.
FLIGHT_PHASES = {
    "Taxi": r"\btaxi(?:ing|ed)?\b",
    "Takeoff": r"\btake-?offs?\b",
    "Climb": r"\b(?:initial climb|climb(?:ing|out)?)\b",
    "Cruise": r"\bcruis(?:e|ing)\b",
    "Descent": r"\bdescen(?:t|ding)\b",
    "Approach": r"\b(?:final|missed|visual|instrument|ILS|RNAV|on|during(?: the)?)\s+approach\b",
    "Landing": r"\b(?:landings?|touchdown)\b",
}
_PHASE_RES = {phase: re.compile(p, re.I) for phase, p in FLIGHT_PHASES.items()}


@functools.cache
def load_nlp():
    # Imported here rather than at the top: loading spaCy and its model takes
    # a couple of seconds, which only this analysis should pay for.
    import spacy

    # Only named-entity recognition is needed; skipping the parser, tagger and
    # lemmatizer makes it several times faster.
    return spacy.load(MODEL, exclude=["parser", "tagger", "attribute_ruler", "lemmatizer", "senter"])


def clean_entity(text: str, label: str) -> str | None:
    text = " ".join(text.split()).strip(" .,;:'\"()[]{}")
    if len(text) < 2:
        return None
    # Outside dates, a "name" with no letters is PDF noise (page numbers etc.).
    if label != "DATE" and not any(ch.isalpha() for ch in text):
        return None
    return text


def find_aircraft(text: str) -> Counter:
    found = Counter()
    for pattern, normalize in AIRCRAFT_PATTERNS:
        for match in pattern.finditer(text):
            found[normalize(match)] += 1
    return found


def find_flight_phases(text: str) -> Counter:
    return Counter(
        {phase: n for phase, regex in _PHASE_RES.items() if (n := len(regex.findall(text)))}
    )


def run(ctx: RunContext) -> dict:
    corpus = load_corpus(ctx.db)
    nlp = load_nlp()
    ctx.report_progress(0.05)

    corpus_entities = {label: Counter() for label in ENTITY_LABELS}
    entity_doc_freq = {label: Counter() for label in ENTITY_LABELS}
    corpus_aircraft, aircraft_doc_freq = Counter(), Counter()
    corpus_phases, phase_doc_freq = Counter(), Counter()
    documents = []

    texts = (doc.text[:ENTITY_CHAR_LIMIT] for doc in corpus)
    # nlp.pipe processes documents in batches, faster than calling nlp() on each.
    for i, (doc, parsed) in enumerate(zip(corpus, nlp.pipe(texts, batch_size=4))):
        entities = {label: Counter() for label in ENTITY_LABELS}
        for ent in parsed.ents:
            if ent.label_ in entities and (name := clean_entity(ent.text, ent.label_)):
                entities[ent.label_][name] += 1

        aircraft = find_aircraft(doc.text)
        phases = find_flight_phases(doc.text)

        for label, counts in entities.items():
            corpus_entities[label].update(counts)
            entity_doc_freq[label].update(counts.keys())
        corpus_aircraft.update(aircraft)
        aircraft_doc_freq.update(aircraft.keys())
        corpus_phases.update(phases)
        phase_doc_freq.update(phases.keys())

        documents.append(
            {
                **doc_ref(doc),
                "entities": {
                    label: [{"text": t, "count": c} for t, c in counts.most_common(TOP_PER_DOCUMENT)]
                    for label, counts in entities.items()
                    if counts
                },
                "aircraft": [{"name": a, "count": c} for a, c in aircraft.most_common()],
                "flight_phases": [{"phase": p, "count": c} for p, c in phases.most_common()],
            }
        )
        ctx.report_progress(0.05 + 0.95 * (i + 1) / max(len(corpus), 1))

    # Corpus-wide lists are ranked by how many documents mention something,
    # not total mentions, so one long document repeating a name can't dominate.
    return {
        "document_count": len(corpus),
        "model": MODEL,
        "entity_char_limit": ENTITY_CHAR_LIMIT,
        "labels": ENTITY_LABELS,
        "corpus": {
            "entities": {
                label: [
                    {"text": t, "mentions": corpus_entities[label][t], "documents": d}
                    for t, d in doc_freq.most_common(TOP_IN_CORPUS)
                ]
                for label, doc_freq in entity_doc_freq.items()
            },
            "aircraft": [
                {"name": a, "mentions": corpus_aircraft[a], "documents": d}
                for a, d in aircraft_doc_freq.most_common(TOP_IN_CORPUS)
            ],
            # In the fixed order of a flight, not by count.
            "flight_phases": [
                {"phase": p, "mentions": corpus_phases[p], "documents": phase_doc_freq[p]}
                for p in FLIGHT_PHASES
            ],
        },
        "documents": documents,
    }
