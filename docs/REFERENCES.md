# Offline reference library

Everything listed here lives under `offline/reference/` (166 MB). That folder is git-ignored, so these links only work on this Mac.
- Markdown (`.md`) and reStructuredText (`.rst`) files read fine in VS Code; Cmd+Shift+V previews Markdown.
- Open the Python docs and the PostgreSQL PDF outside the editor.

## Building the API (FastAPI + PostgreSQL)

| Topic | Start here | Then |
|---|---|---|
| FastAPI | [tutorial/first-steps.md](../offline/reference/fastapi/docs/en/docs/tutorial/first-steps.md) | the tutorial in order, [async.md](../offline/reference/fastapi/docs/en/docs/async.md), `advanced/`, `how-to/`. Code included as `{* ../../docs_src/… *}` lives in `fastapi/docs_src/`. |
| Pydantic | [concepts/models.md](../offline/reference/pydantic/docs/concepts/models.md) | `concepts/fields.md`, `concepts/validators.md`, [pydantic-settings](../offline/reference/pydantic/docs/concepts/pydantic_settings.md) |
| Starlette (what FastAPI is built on) | [requests.md](../offline/reference/starlette/docs/requests.md), [responses.md](../offline/reference/starlette/docs/responses.md) | `staticfiles.md`, `middleware.md`, `testclient.md` |
| Uvicorn | [settings.md](../offline/reference/uvicorn/docs/settings.md) | [deployment](../offline/reference/uvicorn/docs/deployment/index.md) |
| SQLAlchemy 2.x | [unified tutorial](../offline/reference/sqlalchemy/doc/build/tutorial/index.rst) | [ORM quickstart](../offline/reference/sqlalchemy/doc/build/orm/quickstart.rst), [asyncio](../offline/reference/sqlalchemy/doc/build/orm/extensions/asyncio.rst), [pooling](../offline/reference/sqlalchemy/doc/build/core/pooling.rst), [querying guide](../offline/reference/sqlalchemy/doc/build/orm/queryguide/index.rst) |
| SQLModel | [FastAPI tutorial](../offline/reference/sqlmodel/docs/tutorial/fastapi/simple-hero-api.md) | the rest of `tutorial/fastapi/` |
| Alembic | [tutorial](../offline/reference/alembic/docs/build/tutorial.rst) | [autogenerate](../offline/reference/alembic/docs/build/autogenerate.rst), `cookbook.rst` |
| psycopg 3 | [basic usage](../offline/reference/psycopg/docs/basic/usage.rst) | [COPY](../offline/reference/psycopg/docs/basic/copy.rst), [async](../offline/reference/psycopg/docs/advanced/async.rst), [pool](../offline/reference/psycopg/docs/advanced/pool.rst) |
| asyncpg | [usage](../offline/reference/asyncpg/docs/usage.rst) | `api/` |
| PostgreSQL 18 | [manual (PDF)](../offline/reference/postgresql-18-manual.pdf) | ch. 5 Data Definition (p. 105), ch. 8 Data Types with JSON at §8.14 (p. 199/237), ch. 11 Indexes (p. 524), ch. 12 Full Text Search (p. 541), ch. 13 Concurrency Control (p. 585), ch. 14 Performance Tips (p. 601), ch. 27 Monitoring (p. 926) |
| pgvector | [README](../offline/reference/pgvector/README.md) | |
| Python 3.14 | [index.html](../offline/reference/python-3.14-docs-html/index.html) (browser) | [asyncio](../offline/reference/python-3.14-docs-html/library/asyncio.html), [concurrent.futures](../offline/reference/python-3.14-docs-html/library/concurrent.futures.html), [hashlib](../offline/reference/python-3.14-docs-html/library/hashlib.html) |

## Testing and calling APIs

| Topic | Start here | Then |
|---|---|---|
| pytest | [getting started](../offline/reference/pytest/doc/en/getting-started.rst) | [fixtures](../offline/reference/pytest/doc/en/how-to/fixtures.rst), [parametrize](../offline/reference/pytest/doc/en/how-to/parametrize.rst), [monkeypatch](../offline/reference/pytest/doc/en/how-to/monkeypatch.rst) |
| pytest-asyncio | [index](../offline/reference/pytest-asyncio/docs/index.rst) | `how-to-guides/` |
| httpx | [quickstart](../offline/reference/httpx/docs/quickstart.md) | [async](../offline/reference/httpx/docs/async.md), [timeouts](../offline/reference/httpx/docs/advanced/timeouts.md), [clients](../offline/reference/httpx/docs/advanced/clients.md) |
| tenacity | [index](../offline/reference/tenacity/doc/source/index.rst) | |
| Locust | [quickstart](../offline/reference/locust/docs/quickstart.rst) | [writing a locustfile](../offline/reference/locust/docs/writing-a-locustfile.rst), `configuration.rst` |

## API design and HTTP

| Topic | Where |
|---|---|
| HTTP, readable | MDN: [overview](../offline/reference/mdn-http/files/en-us/web/http/guides/overview/index.md), [status codes](../offline/reference/mdn-http/files/en-us/web/http/reference/status/index.md), [headers](../offline/reference/mdn-http/files/en-us/web/http/reference/headers/index.md), [caching](../offline/reference/mdn-http/files/en-us/web/http/guides/caching/index.md), [conditional requests](../offline/reference/mdn-http/files/en-us/web/http/guides/conditional_requests/index.md), [range requests](../offline/reference/mdn-http/files/en-us/web/http/guides/range_requests/index.md), [CORS](../offline/reference/mdn-http/files/en-us/web/http/guides/cors/index.md) |
| HTTP, the spec | [RFC 9110](../offline/reference/rfc/rfc9110.txt) semantics, [RFC 9111](../offline/reference/rfc/rfc9111.txt) caching, [RFC 9112](../offline/reference/rfc/rfc9112.txt) HTTP/1.1, [RFC 9113](../offline/reference/rfc/rfc9113.txt) HTTP/2 |
| Design guidelines | Google AIPs in `google-aip/aip/general/`: [121](../offline/reference/google-aip/aip/general/0121.md) resources, [122](../offline/reference/google-aip/aip/general/0122.md) names, [131](../offline/reference/google-aip/aip/general/0131.md)–[136](../offline/reference/google-aip/aip/general/0136.md) standard and custom methods, [151](../offline/reference/google-aip/aip/general/0151.md) long-running operations, [155](../offline/reference/google-aip/aip/general/0155.md) request IDs, [158](../offline/reference/google-aip/aip/general/0158.md) pagination, [160](../offline/reference/google-aip/aip/general/0160.md) filtering, [180](../offline/reference/google-aip/aip/general/0180.md) compatibility, [185](../offline/reference/google-aip/aip/general/0185.md) versioning, [193](../offline/reference/google-aip/aip/general/0193.md) errors. Also the Zalando RESTful API guidelines: `zalando-api-guidelines/chapters/*.adoc`, e.g. [pagination](../offline/reference/zalando-api-guidelines/chapters/pagination.adoc). |
| OpenAPI | [OpenAPI 3.1.1](../offline/reference/openapi-spec/versions/3.1.1.md) |
| Other RFCs in `rfc/` | 9457 problem details · 6749 / 6750 OAuth 2 · 7519 JWT · 8725 JWT best practices · 8259 JSON · 3339 timestamps · 9562 UUIDs · 3986 URIs · 6570 URI templates · 7578 multipart/form-data · 7396 JSON Merge Patch · 6902 JSON Patch · 8288 Link header · 6585 status 429 · 8594 Sunset header · 9205 building protocols on HTTP · 9651 structured header fields · 6455 WebSocket · 2119 MUST/SHOULD · 7231 (older HTTP/1.1 semantics, replaced by 9110) |
| Architecture | [System Design Primer](../offline/reference/system-design-primer/README.md), [The Twelve-Factor App](../offline/reference/twelve-factor/content/intro.md) |

## Parked (Docker and Kubernetes)

- `docker-docs/`: Engine, Build, Compose, the Dockerfile and Compose file references, the Python guide
- `kubernetes-docs/`: concepts, tasks, tutorials, kubectl
- `kind/`
- `helm-docs/`
- `celery/`

## Refreshing (needs internet)

```bash
bash offline/tools/fetch_reference_docs.sh offline/reference
```

The script skips folders that already exist, so delete a folder to download it again.
