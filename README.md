# DataMiner

A small document-mining API, built to learn **FastAPI**, **PostgreSQL**, **HTTP API design** and **scalability**. It ingests PDFs and text documents, mines their metadata, and lets you search and fetch them.

> **Current focus:** FastAPI + PostgreSQL, running directly on the Mac.
> Docker and Kubernetes are **parked**. Their downloads are kept but you don't need them now ([details](docs/OFFLINE.md#parked-docker-and-kubernetes)).

Everything in the quick guide works **with no internet**.

## Quick guide

### 1. Activate the virtual environment

This makes `python` and `pip` point at the project's own environment.

```bash
cd ~/Desktop/DataMiner
source .venv/bin/activate     # your prompt now starts with (.venv)
python --version              # Python 3.14.8
which pip                     # .../DataMiner/.venv/bin/pip
deactivate                    # when you're done
```

In VS Code, press **Cmd+Shift+P**, choose **Python: Select Interpreter**, then pick `.venv/bin/python`. New terminals will then activate the venv by themselves.

### 2. pip works offline

The venv has a `pip.conf` that points pip at a local folder of downloaded packages: the *wheelhouse*, `offline/wheels/macos-arm64/`. pip never goes to the internet. With the venv active:

```bash
pip install -r requirements.txt     # works offline (already installed, so it finishes instantly)
pip list                            # 234 packages
pip install <package>               # works only if <package> is in the wheelhouse
```

`ERROR: No matching distribution found for X` means X isn't in the wheelhouse. Next time you're online:

```bash
PIP_NO_INDEX=false pip wheel -w offline/wheels/macos-arm64 X   # save X and its dependencies for offline use
pip install X                                                  # now installs offline
```

Then add `X` to the right requirements file. For recreating the venv, `uv` and `pip install -e .`, see [docs/OFFLINE.md](docs/OFFLINE.md#python-packages).

### 3. PostgreSQL 18 is already running

It runs in the background as a Homebrew service and starts again when you log in.

| | |
|---|---|
| Server | `localhost:5432` |
| User / password | `dataminer` / `dataminer` |
| Databases | `dataminer` (development), `dataminer_test` (tests) |
| SQLAlchemy URL, psycopg 3 | `postgresql+psycopg://dataminer:dataminer@localhost:5432/dataminer` |
| SQLAlchemy URL, asyncpg | `postgresql+asyncpg://dataminer:dataminer@localhost:5432/dataminer` |

```bash
pgcli postgresql://dataminer:dataminer@localhost/dataminer   # SQL shell with autocomplete (from the venv)
brew services stop postgresql@18                             # stop it (also turns off auto-start)
brew services start postgresql@18                            # start it again
```

`psql` isn't on your PATH yet, because Homebrew installs PostgreSQL 18 as "keg-only". Add this line to `~/.zshrc`:

```bash
export PATH="/opt/homebrew/opt/postgresql@18/bin:$PATH"
```

### 4. Start building

```bash
fastapi dev app/main.py     # the file that creates `app = FastAPI()`; reloads when you save
```

Then open http://127.0.0.1:8000/docs. **Offline, that page is blank**, because Swagger UI loads its code from a CDN. The files are saved in `offline/fastapi-docs-assets/`, and [this section](docs/OFFLINE.md#swagger-ui-offline) shows how to serve them yourself. `/openapi.json` always works.

Next, follow **[docs/PLAN.md](docs/PLAN.md)**.

## What was installed

### On the Mac (Homebrew)

| Tool | Version | Used for |
|---|---|---|
| `postgresql@18` | 18.7 | the database (background service) |
| `pgvector` | 1.0.0 | vector similarity search, optional and for later |
| `kind`, `kubectl`, `helm`, `k9s` | 0.33.0, 1.37.4, 4.3.3, 0.60.0 | Kubernetes, **parked** |

Also used by this project, but already on the Mac:
- Python 3.14.8 (Homebrew)
- Tesseract 5.5.1, for OCR
- uv
- VS Code with the Python extensions
- Docker Desktop (parked, currently stopped)

### Python packages

These live in `.venv/` (234 packages), installed from the wheelhouse. All three requirements files are installed.

| File | Contents |
|---|---|
| `requirements.txt` | **API:** FastAPI 0.166 (with Uvicorn 0.56 and the `fastapi` CLI), Pydantic 2.14, pydantic-settings, orjson · **Database:** SQLAlchemy 2.1, SQLModel, Alembic 1.20, psycopg 3.3, asyncpg 0.32 · **Parsing:** pypdf, pdfplumber, PyMuPDF, python-docx, BeautifulSoup + lxml, charset-normalizer, filetype · **Mining:** langdetect, YAKE, scikit-learn · **HTTP clients:** httpx, tenacity · **Security:** PyJWT, pwdlib · **Ops:** structlog, Prometheus instrumentator, slowapi, gunicorn · **Jobs, for later:** Celery, redis |
| `requirements-dev.txt` | pytest (+ pytest-asyncio, pytest-cov), respx, asgi-lifespan, Faker · Locust · Ruff, mypy · IPython, pgcli, HTTPie, pandas |
| `requirements-extra.txt` | spaCy 3.8 + `en_core_web_sm`, NLTK, dateparser, textstat, RapidFuzz, pytesseract, datasketch · pgvector, model2vec · Strawberry GraphQL, gRPC, sse-starlette · Flower |

### Files

The `offline/` and `data/` folders are git-ignored.

| Path | Size | What |
|---|---|---|
| `offline/wheels/macos-arm64/` | 227 MB | the wheelhouse pip installs from |
| `offline/reference/` | 166 MB | offline docs for every library, plus HTTP RFCs and API design guides ([index](docs/REFERENCES.md)) |
| `offline/fastapi-docs-assets/` | 3 MB | Swagger UI + ReDoc files, so `/docs` works offline |
| `offline/nltk_data/` | 80 MB | NLTK data (point `NLTK_DATA` at it) |
| `offline/models/potion-base-8M/` | 59 MB | small text-embedding model for model2vec |
| `offline/tools/` | | the scripts that downloaded the corpus and the docs (they need internet) |
| `data/` | 433 MB | the corpus: 278 documents + 4,898 abstracts ([details](docs/DATASET.md)) |
| `offline/wheels/linux-aarch64/`, `offline/docker/`, `offline/k8s/`, ~5 GB of Docker images | | parked, for Docker and Kubernetes later ([details](docs/OFFLINE.md#parked-docker-and-kubernetes)) |

## Documentation

| Doc | Read it for |
|---|---|
| [docs/PLAN.md](docs/PLAN.md) | the learning plan, phase by phase |
| [docs/API_GUIDE.md](docs/API_GUIDE.md) | how to design (and call) a good HTTP API |
| [docs/SCALABILITY.md](docs/SCALABILITY.md) | how to make it fast and scalable, with experiments to run |
| [docs/DATASET.md](docs/DATASET.md) | what's in `data/` and how to use it |
| [docs/OFFLINE.md](docs/OFFLINE.md) | how the offline setup works, and troubleshooting |
| [docs/REFERENCES.md](docs/REFERENCES.md) | where to find the offline docs for each topic |
