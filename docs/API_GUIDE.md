# API guide

This guide covers how to design a good HTTP API, using DataMiner as the running example. [PLAN.md](PLAN.md) refers to these sections as §1, §2, and so on. Every **Read** link points into the offline library (`offline/reference/`).

## 1. HTTP in one page

| Method | Use it to | Safe | Idempotent | Usual success |
|---|---|:-:|:-:|---|
| `GET` | read | ✓ | ✓ | `200` |
| `POST` | create something, or start an action | | | `201` + `Location`, or `202` |
| `PUT` | replace a whole resource | | ✓ | `200` / `204` |
| `PATCH` | change part of a resource | | | `200` |
| `DELETE` | remove | | ✓ | `204` |

*Safe* means the request changes nothing on the server. *Idempotent* means sending it twice has the same effect as sending it once, so clients can retry it.

**Status codes you'll actually use**

- **2xx, success:**
  - `200` OK
  - `201` Created (also send `Location`)
  - `202` Accepted (the work was queued)
  - `204` No Content
- **3xx:** `304` Not Modified (the client's cached copy is still good)
- **4xx, the client got something wrong:**
  - `400` malformed request
  - `401` not authenticated
  - `403` authenticated but not allowed
  - `404` not found
  - `409` conflict, such as a duplicate
  - `413` content too large
  - `415` unsupported media type
  - `422` validation failed (FastAPI's default)
  - `429` too many requests (send `Retry-After`)
- **5xx, the server failed:**
  - `500` a bug
  - `503` overloaded, or a dependency is down (send `Retry-After`)

**Headers worth knowing:**
- `Content-Type` / `Accept`
- `Location`
- `ETag` / `If-None-Match`
- `Cache-Control`
- `Range` / `Content-Range`
- `Retry-After`
- `Idempotency-Key`
- `X-Request-ID` (a convention, not a standard)

**Read:**
- MDN [HTTP overview](../offline/reference/mdn-http/files/en-us/web/http/guides/overview/index.md), [status codes](../offline/reference/mdn-http/files/en-us/web/http/reference/status/index.md), [headers](../offline/reference/mdn-http/files/en-us/web/http/reference/headers/index.md)
- [RFC 9110](../offline/reference/rfc/rfc9110.txt) §9 (methods) and §15 (status codes)

## 2. Resources and URLs for DataMiner

Use nouns, not verbs. Use plural names for collections, put IDs in the path, and put options in the query string.

| Endpoint | Purpose | Success |
|---|---|---|
| `POST /v1/documents` | upload a file (`multipart/form-data`) | `201` + `Location`, or `202` + a job link if processing is asynchronous |
| `GET /v1/documents` | list and filter (`?source=&domain=&doc_type=&date_from=&date_to=`), paginated | `200` |
| `GET /v1/documents/{id}` | metadata | `200` / `404` |
| `GET /v1/documents/{id}/content` | the original file | `200` / `206` / `304` |
| `GET /v1/documents/{id}/text` | the extracted text | `200` |
| `PATCH /v1/documents/{id}` | correct metadata (JSON Merge Patch, RFC 7396) | `200` |
| `DELETE /v1/documents/{id}` | delete | `204` |
| `GET /v1/search?q=…` | ranked full-text search with snippets | `200` |
| `GET /v1/jobs/{id}` | status of an ingestion job | `200` |
| `GET /healthz`, `GET /readyz` | the process is alive; it's ready to serve (database reachable) | `200` / `503` |

Decide what a duplicate upload (same SHA-256) returns, then document it. Either return `200` with the existing document, or `409 Conflict` with a link to it.

**Read:**
- Google AIPs: [AIP-121](../offline/reference/google-aip/aip/general/0121.md) (resource-oriented design), [AIP-122](../offline/reference/google-aip/aip/general/0122.md) (resource names), [AIP-131](../offline/reference/google-aip/aip/general/0131.md) to [AIP-135](../offline/reference/google-aip/aip/general/0135.md) (standard methods)
- Zalando: [URLs](../offline/reference/zalando-api-guidelines/chapters/urls.adoc), [HTTP requests](../offline/reference/zalando-api-guidelines/chapters/http-requests.adoc)

## 3. Request and response bodies

- **Separate models.** Keep input models (`DocumentCreate`, `DocumentUpdate`), output models (`DocumentRead`) and database models apart, and return only output models. That way you never leak internal fields, or accept fields you didn't mean to.
- **Timestamps** follow RFC 3339 with a timezone: `2026-12-09T23:47:07Z`.
- **IDs** are opaque strings. UUIDv7 values sort by creation time, and PostgreSQL 18 has `uuidv7()`.
- **Naming:** pick snake_case or camelCase and use it everywhere.
- **Lists** return an object, such as `{"items": [...], "next_cursor": "..."}`, never a bare array, so fields can be added later.

**Read:**
- FastAPI [response model](../offline/reference/fastapi/docs/en/docs/tutorial/response-model.md) and [extra models](../offline/reference/fastapi/docs/en/docs/tutorial/extra-models.md)
- Pydantic [models](../offline/reference/pydantic/docs/concepts/models.md)
- [RFC 3339](../offline/reference/rfc/rfc3339.txt) (timestamps), [RFC 9562](../offline/reference/rfc/rfc9562.txt) (UUIDs)

## 4. Errors

Every error should have the same shape. Use **Problem Details (RFC 9457)**, with the media type `application/problem+json`:

```json
{
  "type": "https://dataminer.local/problems/unsupported-file-type",
  "title": "Unsupported file type",
  "status": 415,
  "detail": "Expected PDF, plain text, HTML, Markdown or DOCX; the upload looks like image/png.",
  "instance": "/v1/documents"
}
```

In FastAPI, register exception handlers for three cases:
- `HTTPException`.
- `RequestValidationError` (422). This one can list the bad fields in an extra `errors` member.
- A catch-all `Exception` (500). Log the stack trace with the request ID, and never send it to the client.

**Read:**
- [RFC 9457](../offline/reference/rfc/rfc9457.txt)
- FastAPI [handling errors](../offline/reference/fastapi/docs/en/docs/tutorial/handling-errors.md)
- [AIP-193](../offline/reference/google-aip/aip/general/0193.md)
- Zalando [status codes and errors](../offline/reference/zalando-api-guidelines/chapters/http-status-codes-and-errors.adoc)

## 5. Pagination, filtering, sorting

- **Always paginate lists.** Set a default `limit` (e.g. 20) and a maximum (e.g. 100).
- **Offset** (`?limit=20&offset=40`) is simple, but it slows down on deep pages, and rows get skipped or repeated if data changes between requests.
- **Cursor, or keyset** (`?limit=20&cursor=…`):
  - Query with `WHERE (created_at, id) < (:last_created_at, :last_id) ORDER BY created_at DESC, id DESC`.
  - It's equally fast on every page, and the pages stay stable.
  - Encode the cursor (e.g. base64 of a small JSON) so clients treat it as opaque.
- **Next page:** return `next_cursor` in the body, a `Link: <…>; rel="next"` header (RFC 8288), or both.
- **Filters** are explicit query parameters.
- **Sorting** looks like `?sort=-date,title`. Only allow sorting on indexed columns.

**Read:**
- Google AIPs: [AIP-158](../offline/reference/google-aip/aip/general/0158.md) (pagination), [AIP-132](../offline/reference/google-aip/aip/general/0132.md) (List), [AIP-160](../offline/reference/google-aip/aip/general/0160.md) (filtering)
- Zalando [pagination](../offline/reference/zalando-api-guidelines/chapters/pagination.adoc)
- [RFC 8288](../offline/reference/rfc/rfc8288.txt)

## 6. Long-running work

Parsing a big PDF, or running OCR, can take seconds. Don't keep the request waiting:

```
POST /v1/documents   → 202 Accepted, Location: /v1/jobs/42
GET  /v1/jobs/42     → {"status": "running"}            (the client polls; Retry-After says how often)
GET  /v1/jobs/42     → {"status": "succeeded", "document": "/v1/documents/01J…"}
```

Start with FastAPI's `BackgroundTasks`. It runs in the same process, so the work is lost if that process dies. A real queue (Celery + Redis) belongs to the parked Docker phase.

**Read:**
- [AIP-151](../offline/reference/google-aip/aip/general/0151.md) (long-running operations)
- FastAPI [background tasks](../offline/reference/fastapi/docs/en/docs/tutorial/background-tasks.md)

## 7. Idempotency and safe retries

Clients retry after timeouts, so expect to receive the same request twice.

- `GET`, `PUT` and `DELETE` are idempotent by definition. Make sure your implementation keeps that promise.
- `POST` is not.
  - **Uploads:** deduplicate on the SHA-256 of the content.
  - **Other POSTs:** accept an `Idempotency-Key` header, store `key → response` for a day, and replay the stored response when the key comes back.

**Read:**
- [AIP-155](../offline/reference/google-aip/aip/general/0155.md) (request identification)
- [RFC 9110](../offline/reference/rfc/rfc9110.txt) §9.2.2

## 8. Caching and conditional requests

A stored document never changes, which makes it easy to cache:

- **ETag:** send `ETag: "<sha256>"` on `/content`. When a client sends that value back in `If-None-Match`, answer `304` with no body.
- **Cache-Control:** use `private, max-age=86400` for document content. Search results get a short `max-age`, or none.
- **Range:** `Range` requests let a client fetch part of a large PDF (`206 Partial Content`). Starlette's `FileResponse` already handles `Range`.

**Read:**
- MDN [caching](../offline/reference/mdn-http/files/en-us/web/http/guides/caching/index.md), [conditional requests](../offline/reference/mdn-http/files/en-us/web/http/guides/conditional_requests/index.md), [range requests](../offline/reference/mdn-http/files/en-us/web/http/guides/range_requests/index.md)
- [RFC 9111](../offline/reference/rfc/rfc9111.txt)

## 9. Versioning and evolution

- Prefix every path with `/v1`.
- **Non-breaking changes don't need a new version:**
  - new endpoints
  - new optional fields or parameters

  (Clients must ignore fields they don't know.)
- **Breaking changes go in `/v2`:**
  - removing or renaming a field
  - changing a type or meaning
  - adding a required parameter

  Keep `/v1` running for a while, and announce its end with `Deprecation` / `Sunset` headers (RFC 8594).

**Read:**
- [AIP-180](../offline/reference/google-aip/aip/general/0180.md) (backwards compatibility), [AIP-185](../offline/reference/google-aip/aip/general/0185.md) (versioning)
- Zalando [compatibility](../offline/reference/zalando-api-guidelines/chapters/compatibility.adoc) and [deprecation](../offline/reference/zalando-api-guidelines/chapters/deprecation.adoc)
- [RFC 8594](../offline/reference/rfc/rfc8594.txt)

## 10. Security basics

- **Authentication:**
  - Start with an API key in a header, checked by a dependency.
  - Then move to FastAPI's OAuth2 password flow with JWTs, hashing passwords with pwdlib (Argon2).
  - Secrets come from environment variables or `.env` (pydantic-settings), never from code.
- **Validation:** Pydantic checks types. You add the limits: upload size, page count, query length, and a maximum `limit`.
- **Files:**
  - Never trust the extension or the client's `Content-Type`; sniff the magic bytes (`filetype`).
  - Store files under generated names, never the user's filename (that invites path traversal).
  - Put a time limit on parsing.
- **SQL:** always use bound parameters, which SQLAlchemy does for you. Never build SQL with f-strings.
- **CORS:** enable it only if a browser app on another origin calls the API.

**Read:**
- FastAPI [security](../offline/reference/fastapi/docs/en/docs/tutorial/security/index.md)
- [RFC 6749](../offline/reference/rfc/rfc6749.txt) and [RFC 6750](../offline/reference/rfc/rfc6750.txt) (OAuth 2)
- [RFC 7519](../offline/reference/rfc/rfc7519.txt) (JWT) and [RFC 8725](../offline/reference/rfc/rfc8725.txt) (JWT best practices)
- Zalando [security](../offline/reference/zalando-api-guidelines/chapters/security.adoc)
- MDN [CORS](../offline/reference/mdn-http/files/en-us/web/http/guides/cors/index.md)

## 11. Rate limiting

- When a client goes over its limit, return `429 Too Many Requests` with `Retry-After`.
- Limit per API key, or per IP address for anonymous callers.
- slowapi adds limits with a decorator. **Watch out:** its default in-memory counters are *per process*. With 4 workers, "10/minute" really allows 40 a minute. Shared counters need Redis, which is parked along with Docker.

**Read:**
- [RFC 6585](../offline/reference/rfc/rfc6585.txt) §4
- the docstrings in `.venv/lib/python3.14/site-packages/slowapi/extension.py`

## 12. Documentation (OpenAPI)

FastAPI generates an OpenAPI 3.1 document from your code and serves it at `/openapi.json`. Make it better with:
- `summary` and `description`
- `tags`
- `response_model`
- `responses={404: {"model": Problem}}`
- examples on your models

That document is your contract with clients, and client SDKs can be generated from it.

**Read:**
- FastAPI: [metadata](../offline/reference/fastapi/docs/en/docs/tutorial/metadata.md), [path operation configuration](../offline/reference/fastapi/docs/en/docs/tutorial/path-operation-configuration.md), [schema examples](../offline/reference/fastapi/docs/en/docs/tutorial/schema-extra-example.md)
- the [OpenAPI 3.1.1 spec](../offline/reference/openapi-spec/versions/3.1.1.md)

## 13. Testing an API

- **Clients:**
  - Sync tests use `TestClient`.
  - Async tests use `httpx.AsyncClient(transport=httpx.ASGITransport(app=app))` with pytest-asyncio.
  - Add `asgi-lifespan` when startup and shutdown must run.
- **Overrides:** `app.dependency_overrides` swaps the database session or auth in tests.
- **Database:** run tests against `dataminer_test`. Either wrap each test in a transaction and roll it back, or recreate the tables per test session.
- **Edge cases:** write one test per file in `data/edge_cases/`.
- **Fakes:** respx fakes outgoing HTTP calls, and Faker makes fake data.

**Read:**
- FastAPI: [testing](../offline/reference/fastapi/docs/en/docs/tutorial/testing.md), [async tests](../offline/reference/fastapi/docs/en/docs/advanced/async-tests.md), [testing dependencies](../offline/reference/fastapi/docs/en/docs/advanced/testing-dependencies.md)
- pytest: [getting started](../offline/reference/pytest/doc/en/getting-started.rst), [fixtures](../offline/reference/pytest/doc/en/how-to/fixtures.rst)
- [pytest-asyncio](../offline/reference/pytest-asyncio/docs/index.rst)

## 14. Calling other APIs

Your API will depend on others someday. For a working example, see how `offline/tools/fetch_corpus.py` downloads from the NTSB, NASA, the Federal Register and arXiv. Good clients do the following:

- **Always set timeouts,** e.g. `httpx.Timeout(10.0, connect=5.0)`. A missing timeout is how one slow dependency takes everything down.
- **Reuse one client,** which pools connections. Create it at startup (lifespan) and close it at shutdown.
- **Retry only what's safe:**
  - only idempotent requests
  - only transient failures: connection errors, `429`, `502`, `503`, `504`
  - with exponential backoff plus jitter (tenacity)
  - honoring `Retry-After`
  - giving up after a few tries
- **Use a circuit breaker.** After N failures in a row, stop calling for a while and fail fast.
- **Be polite.** Respect rate limits, and send a `User-Agent` that identifies you.
- **Validate responses** with Pydantic models, because remote data is untrusted input.

**Read:**
- httpx: [quickstart](../offline/reference/httpx/docs/quickstart.md), [timeouts](../offline/reference/httpx/docs/advanced/timeouts.md), [clients](../offline/reference/httpx/docs/advanced/clients.md)
- [tenacity](../offline/reference/tenacity/doc/source/index.rst)
- FastAPI [lifespan](../offline/reference/fastapi/docs/en/docs/advanced/lifespan.md)

## Checklist

- [ ] Every list endpoint is paginated, with a maximum `limit`
- [ ] One error format (problem+json), including validation errors and 500s
- [ ] The right status codes: `201` + `Location`, `202`, `204`, `404`, `409`, `413`, `415`, `422`, `429`
- [ ] Separate input, output and database models
- [ ] Write endpoints require auth, and secrets come from the environment
- [ ] Upload size limit, file-type sniffing, and a time limit on parsing
- [ ] Timeouts on every outgoing call; retries only where safe
- [ ] `/healthz` and `/readyz`, and a request ID in every log line
- [ ] The OpenAPI document has summaries, tags, examples and error responses
- [ ] A test for every happy path and every edge-case file
