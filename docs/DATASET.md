# The dataset

`data/` holds **278 documents (about 430 MB)** of real financial and scientific material, plus **4,898 arXiv abstracts** for bulk loading. Twenty of the documents are deliberately tricky files for robustness testing. The folder is git-ignored.

## Layout

```
data/
├── manifest.csv                one row per document (start here)
├── metadata/<source>.jsonl     full ground-truth metadata from each source
├── pdf/
│   ├── financial/   arxiv/  berkshire/  federal-reserve/  plos/
│   └── scientific/  arxiv/  nasa/  plos/
├── text/
│   ├── berkshire/              shareholder letters 1977–2003 (HTML)
│   ├── gutenberg/              24 public-domain books (UTF-8 .txt)
│   └── sec-10k/                12 annual reports (HTML)
├── bulk/arxiv_abstracts.jsonl  4,898 abstracts (metadata only, no PDFs)
└── edge_cases/                 20 tricky files
```

## What's in it

| Source | Docs | Format | Domain | What |
|---|--:|---|---|---|
| arXiv | 97 | PDF | 65 scientific, 32 financial | see below |
| Federal Reserve | 45 | PDF | financial | FOMC minutes (15), Beige Books (8), Financial Stability Reports (4), Monetary Policy Reports (3), FEDS working papers (15) |
| Berkshire Hathaway | 48 | 21 PDF + 27 HTML | financial | Warren Buffett's shareholder letters, 1977–2024 |
| SEC EDGAR | 12 | HTML | financial | latest 10-K annual reports for AAPL, MSFT, GOOGL, AMZN, NVDA, JPM, BRK-B, XOM, JNJ, KO, WMT and TSLA: large, messy inline-XBRL HTML |
| PLOS ONE | 22 | PDF | 10 financial, 12 scientific | open-access papers on finance, economics, climate change, neuroscience, genomics and ecology |
| NASA NTRS | 10 | PDF | scientific | technical reports on Mars rovers, climate, aerodynamics, propulsion and materials |
| Project Gutenberg | 24 | TXT | 12 financial, 12 scientific | classics, listed below |
| generated | 20 | mixed | edge-case | tricky files (see [Edge cases](#edge-cases)) |

**arXiv** contains:
- **20 landmark papers:** Attention Is All You Need, BERT, ResNet, Adam, word2vec, GANs, VAE, diffusion models, scaling laws, knowledge distillation, DQN, ViT, RAG, Sentence-BERT, HNSW, FAISS, BEIR, and the Higgs boson and gravitational-wave discoveries.
- **Recent papers:** up to three each from q-fin.\* and econ.\*, plus cs.CL/LG/DB/DC/IR, astrophysics, materials science, quantum physics, particle physics, neuroscience, genomics, atmospheric physics, statistics and numerical analysis.

**Gutenberg** contains:
- **Economics:** Smith (*Wealth of Nations*, *Theory of Moral Sentiments*), Malthus, Mill, Keynes, Bagehot's *Lombard Street*, Veblen, George, Brandeis, *Reminiscences of a Stock Operator*, Mackay's *Extraordinary Popular Delusions*.
- **Science:** Darwin, Faraday, Franklin, Newton's *Opticks*, Galileo's *Sidereal Messenger*, Einstein's *Relativity*, William James.
- **Other languages:** one book each in Spanish, Italian and French. These were picked to test language detection, not for their topic.

## manifest.csv

There's one row per document, with these columns: `doc_id, path, format, domain, source, doc_type, title, authors, date, language, url, license, bytes, sha256`

- **`path`** is relative to `data/`.
- **`authors`** are separated by `; `.
- **`date`** is `YYYY-MM-DD` where known; Berkshire letters are just `YYYY`. Some dates mean something specific:
  - SEC: the filing date (the fiscal year end is `report_date` in the metadata file)
  - Gutenberg: when the e-book was released, not when the book was first published
  - arXiv: first submission
- **`language`** is only filled in for Gutenberg books; everything else is English.
- **`domain`** (`financial`, `scientific`, `edge-case`) is a ready-made label for a classifier.
- **`sha256`** lets you check your deduplication.

Use the manifest to drive bulk ingestion, and as **ground truth**: compare the titles, authors and dates you extract against it.

## Ground-truth metadata

The files in `metadata/*.jsonl` carry more detail than the manifest:

| File | Extra fields |
|---|---|
| `arxiv.jsonl` | `arxiv_id`, `abstract`, `categories`, `primary_category`, `published`, `updated`, `doi`, `journal_ref`, `comment`, `selection` (landmark or recent) |
| `federal_reserve.jsonl` | `series`, `abstract` (working papers) |
| `sec.jsonl` | `ticker`, `cik`, `company`, `accession`, `report_date`, and **`xbrl_facts`**: revenue, net income, assets and more, as reported to the SEC. For example, Apple's fiscal 2026 revenue is 478,834,000,000. |
| `plos.jsonl` | `doi`, `journal`, `abstract`, `subjects` |
| `nasa.jsonl` | `abstract`, `center`, `subjects`, `copyright` |
| `gutenberg.jsonl` | `gutenberg_id`, `language`, `subjects`, `bookshelves`, `locc` |
| `berkshire.jsonl` | nothing beyond the manifest fields |
| `edge_cases.jsonl` | `challenge`, `expected_behavior` |

Ideas for using them:
- Pull numbers out of the 10-K text and check them against `xbrl_facts`.
- Score keyword extraction against PLOS `subjects` and arXiv `categories`.
- Test language detection on the Spanish, Italian and French books.
- Train a financial-vs-scientific classifier, using `domain` as the label.
- Find out which source is hardest for title, author and date extraction, and why.

## Things you'll run into

These came up while testing the libraries on this data:

- **PDF metadata titles are often wrong.** Only 133 of the 195 corpus PDFs have a `/Title` that matches the real title.
  - 22 have none: 18 of them are arXiv papers, including *Attention Is All You Need*.
  - 40 have a title that doesn't match, e.g. "printmgr file" on 17 of the 21 Berkshire PDFs.

  So you'll need heuristics on the text, and the metadata title should be a hint, not the truth.
- **Boilerplate first.** Page 1 of some arXiv PDFs starts with a license notice ("Provided proper attribution is provided, …") before the title. YAKE then picks "Provided proper attribution" as a keyword, so clean up boilerplate first.
- **Encoding guesses aren't certain.** charset-normalizer reads the short Latin-1 test file as cp1250, which is close but not exact. Short texts are ambiguous.
- **`filetype` doesn't recognise plain text.** It returns `None` for plain text, including `not_really_a.pdf`. "Unknown binary" and "probably text" need separate handling.
- **Big HTML.** SEC 10-Ks are several MB of inline-XBRL HTML, so strip the tags before indexing.

## Edge cases

The `edge_cases/` folder holds these files:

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
| `scanned_image_only.pdf` | no text layer, so it needs OCR (Tesseract reads it fine) |
| `zero_pages.pdf` | a valid PDF with no pages |
| `truncated.pdf` | the first 60% of a real PDF |
| `duplicate_of_2612.04096v2.pdf` | a byte-identical copy of a corpus PDF |
| `near_duplicate_excerpt.txt` | an edited excerpt of a Gutenberg book |
| `with_core_properties.docx` | a Word file with author and title metadata |
| `article.html`, `notes.md` | HTML full of boilerplate; Markdown |

The expected behaviour for each file is in `metadata/edge_cases.jsonl`. For example: *"check magic bytes (%PDF-), not the extension"*.

## Bulk abstracts

`bulk/arxiv_abstracts.jsonl` holds 4,898 records, about 350 recent papers from each of 15 arXiv categories. Each record has a `title`, `authors`, `abstract`, `categories`, `published`, `doi` and more. There are no PDFs, which makes it well suited to:
- bulk-insert speed (row by row vs `COPY`)
- search relevance
- deep pagination
- embeddings and semantic search
- load tests (copy it ×10 for about 49k rows)

## Gaps

- **arXiv:**
  - 2612.14578 was skipped because it's 32.6 MB, over the 15 MB cap.
  - q-fin.EC had no recent papers.
- **Gutenberg:**
  - Six wished-for titles aren't in the catalog: Ricardo's *Principles of Political Economy and Taxation*, *Principles of Economics*, *The Theory of Business Enterprise*, *The ABC of Stock Speculation*, Newton's *Principia* and Galileo's *Two New Sciences*.
  - Four more downloads returned 404.
  - There's no German book.

## Terms of use

This data is for personal learning on this machine; don't republish it. The `license` column gives the details for each row.
- **Free to reuse:** PLOS (CC BY 4.0), U.S. government works (Federal Reserve, NASA, SEC filings) and Gutenberg texts. Gutenberg texts are public domain in the U.S.; keep the Project Gutenberg header, or remove all PG branding.
- **Copyrighted:** arXiv papers and the Berkshire letters. They're fine to read and mine locally, but don't redistribute them.

## Rebuilding (needs internet)

The scripts are in `offline/tools/`:

```bash
.venv/bin/python -I offline/tools/fetch_corpus.py SOURCE data   # SOURCE: arxiv | fed | berkshire | plos | nasa | gutenberg | sec
.venv/bin/python -I offline/tools/make_edge_cases.py data
.venv/bin/python -I offline/tools/build_manifest.py data
```

`fetch_corpus.py` skips files that already exist. `build_manifest.py` rebuilds `manifest.csv` from `metadata/*.jsonl` and removes duplicate entries.
