# Learning plan

Build DataMiner in small steps, and make sure each phase ends with something that runs and has tests. Read the pages a phase links to when you start that phase. They're all offline; don't read everything up front.

```
1 FastAPI basics → 2 PostgreSQL → 3 Ingestion → 4 Metadata → 5 Search & fetch → 6 API polish → 7 Performance
                                                       parked for later: 8 Docker → 9 Kubernetes
```

Phases 1–7 run on the Mac with nothing but Python and PostgreSQL. [API_GUIDE.md](API_GUIDE.md) and [SCALABILITY.md](SCALABILITY.md) are the theory that goes with them. The "§" numbers below refer to sections of API_GUIDE.md.

## Phase 0: Check the setup (30 minutes)

- Run `source .venv/bin/activate`, then `pip install -r requirements-dev.txt`. It should finish instantly, with no network.
- Run `pgcli postgresql://dataminer:dataminer@localhost/dataminer`, then `select version();`.
- Open `data/manifest.csv` (in pandas or a spreadsheet) to meet the documents you'll be working with.

## Phase 1: FastAPI basics

- **Build:** a `documents` API that keeps everything in memory (a dict). It needs create, list, get and delete endpoints, with Pydantic models for requests and responses.
- **Learn:**
  - path and query parameters, request bodies
  - response models and status codes, `HTTPException`
  - `APIRouter`, dependencies (`Depends`)
  - settings from environment variables (pydantic-settings)
  - `async def` vs `def`
  - the generated OpenAPI docs
- **Test:** pytest + `TestClient`. Run `python -m pytest` from the project root so `import app` works.
- **Done when:** the tests pass, and `/docs` works offline with a self-hosted Swagger UI ([how](OFFLINE.md#swagger-ui-offline)).
- **Read:**
  - FastAPI tutorial, in this order: [first steps](../offline/reference/fastapi/docs/en/docs/tutorial/first-steps.md) → [path params](../offline/reference/fastapi/docs/en/docs/tutorial/path-params.md) → [query params](../offline/reference/fastapi/docs/en/docs/tutorial/query-params.md) → [body](../offline/reference/fastapi/docs/en/docs/tutorial/body.md) → [response model](../offline/reference/fastapi/docs/en/docs/tutorial/response-model.md) → [handling errors](../offline/reference/fastapi/docs/en/docs/tutorial/handling-errors.md) → [dependencies](../offline/reference/fastapi/docs/en/docs/tutorial/dependencies/index.md) → [bigger applications](../offline/reference/fastapi/docs/en/docs/tutorial/bigger-applications.md) → [testing](../offline/reference/fastapi/docs/en/docs/tutorial/testing.md)
  - [async and await](../offline/reference/fastapi/docs/en/docs/async.md) and [settings](../offline/reference/fastapi/docs/en/docs/advanced/settings.md)
  - API_GUIDE §1–3

## Phase 2: PostgreSQL integration

- **Build:** move the documents into a Postgres table, keeping the same endpoints and the same tests.
- **Learn:**
  - SQLAlchemy 2.0-style models (or SQLModel)
  - one session per request, provided by a dependency
  - an async engine (asyncpg or psycopg)
  - Alembic migrations: autogenerate, upgrade, downgrade
  - transactions and constraints (e.g. a unique SHA-256)
  - a separate test database
- **Done when:** `alembic upgrade head` creates the schema in an empty database, and the tests run against `dataminer_test`.
- **Read:**
  - FastAPI [SQL databases](../offline/reference/fastapi/docs/en/docs/tutorial/sql-databases.md), which uses SQLModel
  - SQLAlchemy [unified tutorial](../offline/reference/sqlalchemy/doc/build/tutorial/index.rst) and [asyncio](../offline/reference/sqlalchemy/doc/build/orm/extensions/asyncio.rst)
  - Alembic [tutorial](../offline/reference/alembic/docs/build/tutorial.rst) and [autogenerate](../offline/reference/alembic/docs/build/autogenerate.rst)
  - [PostgreSQL manual](../offline/reference/postgresql-18-manual.pdf), ch. 5 (Data Definition) and ch. 8 (Data Types)

## Phase 3: Ingestion

- **Build:** `POST /documents` takes an uploaded file. It saves the file to disk under its SHA-256 name (which deduplicates for free), extracts the text, and records a status. Also write a small script that bulk-uploads `data/pdf/` and `data/text/` through your API.
- **Learn:**
  - multipart uploads (`UploadFile`), size limits, streaming to disk
  - detecting the file type from its magic bytes (`filetype`) rather than trusting the extension
  - `BackgroundTasks`
  - `201 Created` vs `202 Accepted` plus a job-status resource
  - making retries safe
- **Done when:** all 20 files in `data/edge_cases/` get a sensible response, with no 500s. Each file's expected behaviour is in `data/metadata/edge_cases.jsonl`.
- **Read:**
  - FastAPI [request files](../offline/reference/fastapi/docs/en/docs/tutorial/request-files.md) and [background tasks](../offline/reference/fastapi/docs/en/docs/tutorial/background-tasks.md)
  - API_GUIDE §6–7 and §10

## Phase 4: Metadata mining

- **Build:** extract the fields below. Store the main ones as columns and the rest in a JSONB column.
  - title, authors, dates, language
  - page and word counts
  - keywords, named entities, readability
- **Learn:**
  - PDF Info dictionaries vs heuristics on the text
  - encoding detection (charset-normalizer)
  - langdetect, YAKE, spaCy, textstat
  - falling back to OCR (pytesseract) for scanned PDFs
- **Done when:** you have an accuracy table per source, comparing your title, author and date with the ground truth in `data/manifest.csv`, and you can explain the misses.
- **Read:** [DATASET.md](DATASET.md) (especially "Things you'll run into") and [PostgreSQL manual](../offline/reference/postgresql-18-manual.pdf) §8.14 (JSON Types).

## Phase 5: Search and fetch

- **Build:**
  - `GET /search?q=`, returning ranked hits with highlighted snippets
  - filters: source, domain, type, date range
  - pagination
  - `GET /documents/{id}/content`, which downloads the original file
  - the bulk data, loaded too: 5,996 FAA AD abstracts and 28,302 NTSB accident narratives
- **Learn:**
  - Postgres full-text search: `tsvector`, `websearch_to_tsquery`, `ts_rank`, `ts_headline`
  - generated columns and GIN indexes
  - `pg_trgm` for fuzzy title matching
  - offset vs cursor pagination
  - `FileResponse`, `ETag`/`304`, `Range`/`206`
- **Done when:** search feels instant (p95 under 50 ms on your data), and paging through results never skips or repeats a row.
- **Read:**
  - [PostgreSQL manual](../offline/reference/postgresql-18-manual.pdf), ch. 12 (Full Text Search) and ch. 11 (Indexes)
  - API_GUIDE §5 and §8
- **Stretch:** semantic search with pgvector + model2vec embeddings, then hybrid ranking (full-text + vector). See [pgvector](../offline/reference/pgvector/README.md).

## Phase 6: API polish

- **Build:**
  - one error format everywhere (RFC 9457 `application/problem+json`)
  - a `/v1` prefix
  - an API key on the write endpoints, then JWT
  - rate limits (slowapi)
  - a request ID in every log line (structlog)
  - `/healthz`, `/readyz` and `/metrics`
- **Done when:** the [checklist](API_GUIDE.md#checklist) at the end of API_GUIDE.md passes.

## Phase 7: Performance and scalability, on one machine

- **Build:** a Locust load test, then the [experiments](SCALABILITY.md#experiments) in SCALABILITY.md.
- **Learn:**
  - latency percentiles and throughput
  - workers and connection pools
  - `EXPLAIN ANALYZE` and indexes
  - N+1 queries and bulk loading
  - caching and back-pressure
- **Done when:** you have a before/after table for at least four experiments, and can explain every result.

## Parked: Docker and Kubernetes

Come back to these once phases 1–7 feel solid. Everything they need is already downloaded ([details](OFFLINE.md#parked-docker-and-kubernetes)).

- **Phase 8, Docker and Compose:**
  - a Dockerfile for the API, built offline from the Linux wheelhouse
  - Compose with Postgres
  - nginx in front of several API containers
  - Redis and Celery workers for ingestion
  - PgBouncer
  - Prometheus + Grafana
- **Phase 9, Kubernetes on kind:**
  - Deployments, Services, ConfigMaps and Secrets
  - probes, and resource requests and limits
  - a HorizontalPodAutoscaler driven by metrics-server

## Stretch ideas

- a GraphQL (Strawberry) or gRPC API next to REST
- live ingestion progress with Server-Sent Events
- near-duplicate detection (datasketch MinHash)
- a small Python client SDK for your own API (httpx + tenacity)
- a "related documents" endpoint using TF-IDF or embeddings

## A layout that grows well

```
app/
  main.py        create the FastAPI app, include the routers
  config.py      settings (pydantic-settings)
  db.py          engine + session dependency
  models.py      SQLAlchemy tables
  schemas.py     Pydantic request/response models
  routers/       documents.py, search.py, jobs.py
  services/      ingest.py, extract.py, mine.py
alembic/         migrations
tests/
```
