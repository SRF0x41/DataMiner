# The dataset

`data/` holds **160 documents (about 133 MB)** about **aviation safety**. It also has two bulk datasets: **28,302 NTSB accident narratives** (investigations since 2008) and **5,996 FAA Airworthiness Directive abstracts**. Twenty of the documents are deliberately tricky files for robustness testing. The folder is git-ignored.

The point of the corpus is that very different kinds of text describe **the same world**:

| Voice | Source | Example |
|---|---|---|
| Investigators | NTSB | a 300-page report on why Colgan 3407 crashed |
| Pilots and controllers, anonymously | NASA ASRS | "We were cleared to cross 4L but I misheard it as hold short…" |
| Safety educators | ASRS CALLBACK newsletter | a monthly digest of lessons from recent reports |
| Regulators | FAA via the Federal Register | "This AD requires inspecting the aft pressure bulkhead…" |
| Researchers | NASA NTRS, arXiv | fatigue studies; topic models of incident stories |
| History | Project Gutenberg | balloon and early-airplane books, 1800s–1910s |

They share aircraft types, operators, airports, hazards (fatigue, icing, runway incursions, bird strikes) and a timeline. That overlap is what makes cross-document analysis possible: entity linking, themes, timelines, and comparing how each voice describes the same problem.

The previous financial/scientific corpus is archived at `offline/archive/data-financial-scientific-2026-12/`.

## Layout

```
data/
├── manifest.csv                  one row per document (start here)
├── metadata/<source>.jsonl       full ground-truth metadata from each source
├── metadata/ntsb_data_dictionary.csv   column meanings + codes for the NTSB bulk data
├── pdf/
│   ├── ntsb/                     19 accident and safety-recommendation reports
│   ├── asrs/report-sets/         30 themed sets of incident narratives
│   ├── asrs/callback/            24 CALLBACK newsletters (Dec 2024 – Nov 2026)
│   ├── nasa/                     12 NASA technical reports
│   └── arxiv/                    10 papers on mining aviation safety text
├── text/
│   ├── faa-ad/                   30 Airworthiness Directives (GPO HTML: <pre>-wrapped text)
│   ├── asrs-callback/            3 CALLBACK issues as HTML (same issues as 3 of the PDFs)
│   └── gutenberg/                12 early-aviation books (UTF-8 .txt)
├── bulk/ntsb_narratives.jsonl    28,302 NTSB investigations, 2008–2026 (text + coded fields, ~180 MB)
├── bulk/faa_ad_abstracts.jsonl   5,996 AD abstracts (metadata only, no files)
└── edge_cases/                   20 tricky files
```

## What's in it

The `domain` column labels the **voice/genre**. It's a ready-made label for a classifier.

| Source | Docs | Format | `domain` | What |
|---|--:|---|---|---|
| NTSB | 19 | PDF | investigation | 16 major accident reports (TWA 800, Alaska 261, AA 587, Comair 5191, Colgan 3407, US Airways 1549, Asiana 214, UPS 1354, Southwest 1380, Atlas 3591, the Calabasas S-76, SpaceShipTwo, the JFK runway incursion…) + 3 short safety-recommendation reports (including the 2025 DCA midair) |
| NASA ASRS report sets | 30 | PDF | incident-reports | about 50 de-identified first-person narratives each, grouped by theme: fatigue, icing, controller reports, cabin fumes, checklists, near midair collisions, GPS, animal strikes… |
| NASA ASRS CALLBACK | 27 | 24 PDF + 3 HTML | safety-newsletter | the monthly safety newsletter, Dec 2024 – Nov 2026 |
| FAA (Federal Register) | 30 | HTML | regulation | 20 final Airworthiness Directives + 10 proposed ADs (NPRMs), the most recent |
| NASA NTRS | 12 | PDF | research | 2 each on ASRS, pilot fatigue, runway incursions, crew resource management, icing, controller workload |
| arXiv | 10 | PDF | research | NLP/ML papers that analyse aviation incident narratives (topic models, classifiers, LLMs) |
| Project Gutenberg | 12 | TXT | history | 10 English books (airships, balloons, *A History of Aeronautics*, *Flying Machines*, plus fiction such as *Tom Swift and His Sky Racer*), 1 French (Verne, *Cinq semaines en ballon*), 1 German (*Die Brüder Wright*) |
| generated | 20 | mixed | edge-case | tricky files (see [Edge cases](#edge-cases)) |

## manifest.csv

There's one row per document, with these columns: `doc_id, path, format, domain, source, doc_type, title, authors, date, language, url, license, bytes, sha256`

- **`path`** is relative to `data/`.
- **`authors`** are separated by `; `. For agency documents the author is the agency.
- **`date`** is `YYYY-MM-DD` where known. Some dates mean something specific:
  - NTSB accident reports: the **accident** date, not the publication date. Safety-recommendation reports use the PDF's creation date.
  - CALLBACK: `YYYY-MM`, the issue month.
  - ASRS report sets: empty. The publisher gives no date.
  - FAA: the Federal Register publication date (`effective_on` is in the metadata file).
  - Gutenberg: when the e-book was released, not when the book was first published.
  - arXiv: first submission.
- **`language`** is only filled in for Gutenberg books; everything else is English.
- **`sha256`** lets you check your deduplication.

Use the manifest to drive bulk ingestion, and as **ground truth**: compare the titles, authors and dates you extract against it.

## Ground-truth metadata

The files in `metadata/*.jsonl` carry more detail than the manifest:

| File | Extra fields |
|---|---|
| `ntsb.jsonl` | `report_number`, `short_title`, `event_date`, `operator`, `aircraft`, `registration`, `location`, `pages` |
| `asrs.jsonl` | `description` (report sets), `issue` (CALLBACK) |
| `faa.jsonl` | `document_number`, `abstract`, `action`, `effective_on`, `comments_close_on`, `docket_ids`, `cfr_references`, `citation` |
| `nasa.jsonl` | `abstract`, `subjects`, `keywords`, `center`, `copyright`, `query` |
| `arxiv.jsonl` | `arxiv_id`, `abstract`, `categories`, `primary_category`, `published`, `updated`, `doi` |
| `gutenberg.jsonl` | `gutenberg_id`, `language`, `subjects`, `bookshelves`, `locc` |
| `edge_cases.jsonl` | `challenge`, `expected_behavior` |

Ideas for using them:
- **Entity extraction:** pull aircraft types, registrations (N-numbers) and locations out of the NTSB text and check them against `ntsb.jsonl`.
- **Cross-source linking:**
  - Which Airworthiness Directives mention the aircraft models in the NTSB reports?
  - Which CALLBACK issues discuss the same hazard as an ASRS report set?
- **Themes:** cluster the ASRS narratives, then see whether NTSB, NASA and CALLBACK documents land in the same clusters.
- **Timelines:** plot when each hazard (fatigue, runway incursions) shows up in each voice.
- **Classification:** train a classifier on `domain` (investigation vs incident-reports vs regulation…).
- **Language detection:** the French and German books.
- **Keyword extraction:** score it against NASA `keywords` and `subjects`.
- **Cross-format near-duplicates:** 3 CALLBACK issues exist as both PDF and HTML.

## Things you'll run into

These came from checking the PDFs' embedded `/Title` against the real title:

- **PDF metadata titles are often wrong.**
  - 6 of the 10 arXiv PDFs say *"Paper Title (use style: paper title)"* or *"Preparation of Papers for AIAA Journals"*. The authors never replaced the template title.
  - NASA PDFs say things like *"Microsoft Word - NASA_TM_2018_219934.docx"*, *"sv-lncs"*, *"1548"*, or nothing at all (7 of 12).
  - One NTSB PDF says *"Crash Durning a Nighttime Nonprecision Instrument Approack"* (sic). Another just says *"CONTENTS"*.

  So use the metadata title as a hint, not the truth.
- **NTSB cover pages are dense.** The title, flight, aircraft, registration, location, date and report number all appear on one page. That's a good test for structured extraction.
- **Federal Register "text" is HTML.** The full text is plain text inside `<pre>`, with page headers and `[[Page 75784]]` markers in the middle of sentences. Strip those before indexing.
- **AD boilerplate.** ADs and NPRMs repeat long legal paragraphs (Regulatory Flexibility Act, "Authority for This Rulemaking"…). Remove the boilerplate before keyword extraction or clustering, or every AD will look the same.
- **ASRS narratives are informal.** Expect abbreviations (ATC, FO, TCAS, ILS), redactions such as `ZZZ`, and first-person voice. That's very different from NTSB prose.
- **Gutenberg books keep the Project Gutenberg header and footer.** Strip them before analysis.

## Edge cases

The `edge_cases/` folder holds these files. Their content is aviation-themed:

| File | Challenge |
|---|---|
| `empty.txt` | zero bytes |
| `binary_garbage.txt` | random bytes with a `.txt` name |
| `latin1_encoded.txt`, `windows1252_smart_quotes.txt`, `utf16_with_bom.txt`, `utf8_mixed_scripts.txt` | encodings other than plain UTF-8; several scripts in one file |
| `one_huge_line.txt` | 1.5 MB with no line breaks |
| `file with spaces & ünïcödé — 2026.txt` | a hostile filename |
| `not_really_a.pdf` | a text file with a `.pdf` extension |
| `metadata_rich.pdf` / `no_metadata.pdf` | a full PDF Info dictionary vs an empty one |
| `encrypted_password_secret.pdf` | AES-256 encrypted, password `secret` |
| `scanned_image_only.pdf` | no text layer, so it needs OCR |
| `zero_pages.pdf` | a valid PDF with no pages |
| `truncated.pdf` | the first 60% of a real corpus PDF |
| `duplicate_of_1401.4436v1.pdf` | a byte-identical copy of a corpus PDF |
| `near_duplicate_excerpt.txt` | an edited excerpt of a Gutenberg book (the German one) |
| `with_core_properties.docx` | a Word file with author and title metadata |
| `article.html`, `notes.md` | HTML full of boilerplate; Markdown |

The expected behaviour for each file is in `metadata/edge_cases.jsonl`.

## Bulk data

These two files have no documents behind them, so they're **not in `manifest.csv`**. Load them directly.

### NTSB narratives

`bulk/ntsb_narratives.jsonl` holds one record per NTSB aviation investigation from 2008 to now: 28,302 events with narrative text, 1,448 of them incidents rather than accidents. It's exported from the NTSB's monthly Access database (`avall.mdb`). This is the dataset for themes, clustering and classification at scale. The narratives total about 131 million characters.

| Field | What |
|---|---|
| `ev_id`, `ntsb_number` | NTSB's internal id and its public case number (e.g. `DCA09MA027`, `WPR13FA010`) |
| `event_type` | `Accident` or `Incident` |
| `event_date_utc`, `event_time_utc` | **in UTC**, see below |
| `city`, `state`, `country`, `latitude`, `longitude`, `airport_id`, `airport_name` | where it happened |
| `highest_injury`, `injuries` | `Fatal`/`Serious`/`Minor`/`None`, plus counts |
| `weather`, `light` | `VMC`/`IMC`; `Day`, `Night/Dark`, `Dusk`… |
| `aircraft` | a list (collisions have 2+): registration, make, model, category, amateur-built, engines, regulation (e.g. `Part 91: General Aviation`), flight purpose, damage, operator, departure/destination airport |
| `narrative_factual` | what happened, in order. Often several pages, with headings like HISTORY OF FLIGHT and PILOT INFORMATION. |
| `narrative_summary` | the shorter account released with the final report. For full investigations it's the NTSB's analysis. About 4,200 records have only this narrative, and in about 2,100 it's identical to `narrative_factual`. |
| `probable_cause` | usually one or two sentences |
| `findings` | coded conclusions, each with a `description` path such as `Personnel issues-Physical-Alertness/Fatigue-Lack of sleep-Pilot`, its top-level `category` and a `role` (`cause`, `factor` or null) |
| `occurrences`, `defining_event` | the coded event sequence, e.g. `Enroute-cruise Loss of control in flight` |
| `report_numbers` | NTSB report numbers mentioned in the text (46 records) |
| `corpus_path` | the matching PDF in `pdf/ntsb/`, if there is one (12 records) |

Codes are decoded with the database's own dictionary, saved as `metadata/ntsb_data_dictionary.csv`.

**Analysis ideas:**
- Predict `findings` categories or `defining_event` from the narrative. Train on `narrative_factual` only: `probable_cause` and `narrative_summary` state the answer.
- Cluster the narratives and compare the clusters with the coded findings.
- Track hazards over time (e.g. the share of findings mentioning fatigue each year).
- Link events to ADs on the same make and model, or to ASRS report sets on the same theme.
- Compare the 12 events that have a full NTSB report PDF with their short database summaries.

**Things you'll run into:**
- **Dates are UTC.** The narratives use local time ("On October 14, 2012, at 1908 mountain standard time"), but `event_date_utc` is 2012-10-15. About 13% of events with a dated narrative show the next day, nearly all of them evening accidents. Expect this when you compare extracted dates with this field, or link to the PDFs (which use local dates).
- **Glued headings.** About 2,700 narratives start with "HISTORY OF FLIGHTOn October…", with no space or newline after the heading. That's in the source data.
- **Report numbers aren't always about this event.** Some narratives cite a related report: a 2011 Gulfstream accident cites the East Coast Jets report. One is simply wrong: the JAL 787 battery fire (`DCA13IA037`) says "NTSB/AAR-14/01", which is the Asiana 214 report. That's why `corpus_path` is matched on registration + date instead.
- **Collisions.** The database stores one narrative per aircraft, often identical. Distinct texts are kept once each and joined with a blank line.
- **Coordinates are DMS strings.** For example `321926N` / `1112715W` means 32°19'26"N 111°27'15"W. About 16% don't parse as DMS (e.g. `040276N`: 76 can't be seconds), so parse them defensively.
- **Finding descriptions end in ` - C` or ` - F`** for causes and factors. The suffix repeats `role`.
- **Privacy:** aircraft owner names and addresses (often private people) were left out. `operator` is empty when the operator is an individual.
- **Skipped events:** 3,249 events with no narrative text at all aren't included.

### FAA AD abstracts

`bulk/faa_ad_abstracts.jsonl` holds 5,996 Airworthiness Directives: about 4,000 final rules and 2,000 proposals, newest first. Each record has a `title` (e.g. "Airworthiness Directives; The Boeing Company Airplanes"), `abstract`, `document_number`, `action`, `date`, `effective_on`, `docket_ids`, `cfr_references` and `citation`. There are no files, which makes it well suited to:
- bulk-insert speed (row by row vs `COPY`)
- search relevance ("which ADs cover 737 fuel pumps?")
- deep pagination
- embeddings and semantic search
- load tests (copy it ×10 for about 60k rows)

## Gaps

- **NTSB:** there's no listing API, so the report numbers are hard-coded in the fetcher. Each download is checked against the registration on its cover page.
- **NTSB bulk data before 2008:** the NTSB publishes 1982–2007 as a separate database (`Pre2008.zip`, 155 MB), which isn't included. It would cover TWA 800, Alaska 261, AA 587 and Comair 5191, the four accident-report PDFs that have no bulk record.
- **ASRS:** there's no bulk download of individual reports. The report sets and CALLBACK are the curated, downloadable form.
- **FAA Advisory Circulars:** faa.gov blocks automated downloads (403).
- **Gutenberg:** no Spanish or Italian aviation book matched the subject filter, so language detection only has French and German.

## Terms of use

This data is for personal learning on this machine; don't republish it. The `license` column gives the details for each row.
- **Free to reuse:** NTSB, NASA ASRS, NASA NTRS and FAA documents are U.S. government works. Gutenberg texts are public domain in the U.S.; keep the Project Gutenberg header, or remove all PG branding.
- **Copyrighted:** the arXiv papers. They're fine to read and mine locally, but don't redistribute them.

## Rebuilding (needs internet)

The scripts are in `offline/tools/`:

```bash
.venv/bin/python -I offline/tools/fetch_corpus.py SOURCE data   # SOURCE: ntsb | asrs | faa | nasa | arxiv | gutenberg
.venv/bin/python -I offline/tools/fetch_corpus.py ntsb-bulk data   # after ntsb (for corpus_path); needs: brew install mdbtools
.venv/bin/python -I offline/tools/make_edge_cases.py data
.venv/bin/python -I offline/tools/build_manifest.py data
```

`fetch_corpus.py` skips files that already exist. `build_manifest.py` rebuilds `manifest.csv` from `metadata/*.jsonl` and removes duplicate entries.

`ntsb-bulk` keeps the downloaded `avall.zip` (97 MB) in `offline/cache/ntsb/`, so re-running it works offline. Delete the zip to get the latest monthly database. The export takes about 15 seconds.
