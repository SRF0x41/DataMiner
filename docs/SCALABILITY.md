# Making it scalable

An API is *scalable* when it keeps responding well as traffic and data grow, and you get there by adding resources rather than rewriting it. Rule one is **measure first**:
1. Find the real bottleneck with numbers.
2. Change one thing.
3. Measure again.

## Vocabulary

- **Latency** is how long one request takes. Report percentiles (p50, p95, p99), not the average, because users feel the slow tail.
- **Throughput** is successful requests per second (RPS).
- **Saturation** is when some resource (CPU, database connections, threads) is maxed out. Requests start queueing and latency shoots up.
- **Little's law:** requests in flight = throughput × latency. At 200 RPS × 0.1 s there are 20 requests in progress at any moment, and each one needs a worker slot and usually a database connection.
- **Vertical vs horizontal scaling:** a bigger machine, or more copies behind a load balancer. Horizontal scaling only works if the API is **stateless**, meaning anything shared or lasting lives in Postgres, the file store or Redis, not in process memory.

## Where DataMiner will hurt first

| Hot spot | Symptom | Levers |
|---|---|---|
| PDF parsing and OCR (CPU) | uploads are slow, and *every* request slows down while one is parsing | keep it off the event loop (`def` endpoint, thread or process pool); `202` + background work; later, a queue with separate workers |
| Search queries | slower as rows grow | a GIN index on a stored `tsvector`; `EXPLAIN ANALYZE`; cap `limit`; keyset pagination |
| Database connections | `QueuePool limit … reached`, timeouts | size the pools so workers × (`pool_size` + `max_overflow`) stays under `max_connections` (100); later, PgBouncer |
| Large downloads | memory spikes | stream files (`FileResponse`), support `Range`, `ETag`/`304` |
| Repeated reads | the same work done over and over | HTTP caching; an in-process TTL cache; later, Redis |
| Spikes and abuse | everything slows down | rate limits (`429`), size limits, timeouts, shedding load (`503` + `Retry-After`) |

## `async` in FastAPI, briefly

- **`async def`** endpoints run on the event loop. That's great for *waiting*, such as on an async database driver or httpx. But one blocking call inside (`time.sleep`, pypdf, a sync driver, `requests`) freezes **every** request on that worker until it returns.
- **`def`** endpoints run in a thread pool (40 threads by default). That suits blocking libraries.
- **CPU-heavy work** (parsing, OCR, embeddings) barely speeds up with threads, because of the GIL. Use more processes instead: workers, a `ProcessPoolExecutor`, or a job queue.

**Read:**
- FastAPI [concurrency and async/await](../offline/reference/fastapi/docs/en/docs/async.md)
- Python [asyncio](../offline/reference/python-3.14-docs-html/library/asyncio.html) and [concurrent.futures](../offline/reference/python-3.14-docs-html/library/concurrent.futures.html) (open in a browser)

## Workers: more processes

```bash
fastapi run app/main.py --workers 4      # or: uvicorn app.main:app --workers 4
```

- Each worker is a separate process, with its own memory, database pool, in-process cache and rate-limit counters.
- Start with one worker per CPU core, then measure.
- On an 8 GB Mac, watch memory, especially if every worker loads a spaCy model.

**Read:** FastAPI [server workers](../offline/reference/fastapi/docs/en/docs/deployment/server-workers.md); Uvicorn [deployment](../offline/reference/uvicorn/docs/deployment/index.md)

## Database

- **Indexes:**
  - B-tree for equality, ranges and sorting
  - GIN for `tsvector`, JSONB and trigrams (`pg_trgm`)
  - partial and expression indexes for special cases

  An index nobody uses only slows down writes.
- **Query plans:** run `EXPLAIN ANALYZE <query>`. PostgreSQL 18 includes buffer statistics automatically. Look for:
  - `Seq Scan` on big tables
  - estimated and actual row counts that differ wildly
  - sorts that spill to disk
- **N+1 queries:** loading a list, then running one more query per item. Fix them with a join or `selectinload`.
- **Bulk loading:** use a multi-row `INSERT` (pass SQLAlchemy a list of rows) or `COPY` (psycopg `cursor.copy()`, asyncpg `copy_records_to_table`). Either is 10–100× faster than inserting row by row.
- **Pagination:** use keyset (cursor) pagination, not a deep `OFFSET`.
- **Connection pools:** SQLAlchemy defaults to `pool_size=5, max_overflow=10` per engine, and every worker has its own engine. 4 workers × 15 = 60 connections, under Postgres's limit of 100.
- **Finding slow queries** with `pg_stat_statements` takes a one-time setup:
  1. Add `shared_preload_libraries = 'pg_stat_statements'` to `/opt/homebrew/var/postgresql@18/postgresql.conf`.
  2. Run `brew services restart postgresql@18`.
  3. Run `psql -d dataminer -c 'CREATE EXTENSION pg_stat_statements'` (as superuser).
  4. Query the slowest:
     ```sql
     SELECT calls, round(mean_exec_time::numeric, 2) AS avg_ms, query
     FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 10;
     ```

**Read:**
- [PostgreSQL manual](../offline/reference/postgresql-18-manual.pdf): ch. 11 Indexes (p. 524), 12 Full Text Search (p. 541), 14 Performance Tips (p. 601), 27 Monitoring Database Activity (p. 926)
- SQLAlchemy [connection pooling](../offline/reference/sqlalchemy/doc/build/core/pooling.rst) and the [ORM querying guide](../offline/reference/sqlalchemy/doc/build/orm/queryguide/index.rst)
- psycopg [COPY](../offline/reference/psycopg/docs/basic/copy.rst)

## Caching

From cheapest to most complex:

1. **Don't send** what the client already has (`ETag`/`304`, `Cache-Control`).
2. **Don't recompute** what you just computed: an in-process TTL cache. It's per worker, so workers don't share it.
3. **A shared cache** (Redis), parked along with Docker.

Every cache needs an answer to "when does this go stale?" Documents never change, so they're easy. Search results change whenever something new is ingested.

## Protecting the service (back-pressure)

- **Timeouts everywhere:** client → API, API → database (`statement_timeout`), API → other APIs.
- **Limits:** upload size, page size, query length, requests per key (`429`).
- **Fail fast:** when a dependency is down, answer `503` + `Retry-After` quickly instead of piling up waiting requests.
- **Separate the slow path:** ingestion goes through `202` + background work, so it can't starve search.

## Observability: you can't fix what you can't see

- **Logs:** structured JSON logs via structlog, with a request ID on every line. Generate the ID in middleware and return it as `X-Request-ID`.
- **Metrics:** prometheus-fastapi-instrumentator adds `/metrics` (request counts, latency histograms). It's plain text you can read without a Prometheus server.
- **Database:** `pg_stat_statements`, plus `pg_stat_activity`, which shows who's connected and what they're running.
- **Load tests:** Locust's web UI shows live RPS, failures and percentiles.

## Load testing with Locust

You describe simulated users in a `locustfile.py`; see the Locust [quickstart](../offline/reference/locust/docs/quickstart.rst) and [writing a locustfile](../offline/reference/locust/docs/writing-a-locustfile.rst). The web UI works offline.

```bash
locust -f locustfile.py --host http://127.0.0.1:8000        # web UI at http://localhost:8089
locust -f locustfile.py --host http://127.0.0.1:8000 --headless -u 50 -r 10 -t 1m --csv results/run1
```

Tips for this 8 GB Mac:
- Locust and the API share the CPU, so keep users modest (≤ 100).
- Close heavy apps, and leave Docker stopped.
- Warm up first, then run each configuration 2–3 times.
- Change one thing at a time, and write the numbers down.

## Experiments

Do these roughly in order. For each one, record RPS, p50, p95, error rate and a note.

| # | Experiment | Compare | What it teaches |
|---|---|---|---|
| 1 | Baseline | 1 worker, no extra indexes | your starting numbers |
| 2 | Block the event loop | `time.sleep(0.2)` (or a PDF parse) in an `async def` endpoint vs a `def` endpoint, while watching an *unrelated* endpoint's p95 | why blocking code inside `async def` hurts everyone |
| 3 | Grow the data | load the 28,302 NTSB narratives (~180 MB) row by row vs with `COPY`, then ×2 for ~57k rows | bulk loading; data size changes everything |
| 4 | Index the search | search before and after a GIN index on the `tsvector`, checking `EXPLAIN ANALYZE` | usually the biggest single win |
| 5 | Deep pagination | `OFFSET 40000` vs a keyset cursor | why deep `OFFSET` gets slow |
| 6 | Workers | 1 → 2 → 4 workers | scaling out with processes, and where it stops helping (CPU, database) |
| 7 | Pool size | `pool_size` 1 vs 5 vs 20 with 4 workers | a pool is a shared, limited resource |
| 8 | Caching | `ETag`/`304` on `/content`; a TTL cache on a popular search | the fastest request is the one you don't do |
| 9 | Rate limits | slowapi at 10/minute, with Locust going over it | `429`s; per-process counters × workers |
| 10 | Move ingestion off the request | parse inside the request vs `202` + `BackgroundTasks` | upload latency vs total throughput |

## Beyond one machine (parked)

When Docker and Kubernetes come back:

- **Docker Compose:**
  - nginx load-balancing several API containers
  - PgBouncer in front of Postgres
  - Redis for caching, rate limits and as the Celery broker
  - Celery workers for ingestion
  - Prometheus + Grafana dashboards
- **Kubernetes on kind:**
  - a Deployment with N replicas
  - readiness and liveness probes
  - resource requests and limits
  - a HorizontalPodAutoscaler that scales on CPU through metrics-server

**Read:**
- [System Design Primer](../offline/reference/system-design-primer/README.md)
- [The Twelve-Factor App](../offline/reference/twelve-factor/content/intro.md)
- [Kubernetes HPA walkthrough](../offline/reference/kubernetes-docs/content/en/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough.md)
