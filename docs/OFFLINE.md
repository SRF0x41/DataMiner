# Working offline

Everything for phases 1–7 (FastAPI + PostgreSQL) is on this Mac. It was tested with the internet **blocked** by a macOS sandbox, and these all worked:
- `fastapi dev`
- async SQLAlchemy + asyncpg
- PostgreSQL 18 full-text search
- a self-hosted Swagger UI
- every parsing and NLP library

## Python packages

**How it works.** `offline/wheels/macos-arm64/` is a *wheelhouse*: a folder of 241 pre-built packages (wheels). It covers:
- everything in the three requirements files, plus their dependencies
- pip, setuptools and wheel
- the hatchling and flit-core build backends

The venv's `.venv/pip.conf` tells pip to use the wheelhouse instead of PyPI:

```ini
[global]
no-index = true
find-links = /Users/sergiorodriguez/Desktop/DataMiner/offline/wheels/macos-arm64
disable-pip-version-check = true
```

pip reads this file whenever you run the venv's pip, either with the venv activated or as `.venv/bin/pip`. The system `pip3` outside the venv still tries the internet.

| Task | Command (venv active) |
|---|---|
| install from the requirements files | `pip install -r requirements-dev.txt -r requirements-extra.txt` |
| editable install of your own project (once you add a `pyproject.toml`) | `pip install -e .`, which works offline with the setuptools or hatchling backends |
| **online:** save a new package for offline use | `PIP_NO_INDEX=false pip wheel -w offline/wheels/macos-arm64 <package>` |
| **online:** install straight from PyPI | `PIP_NO_INDEX=false pip install <package>` |
| ignore `pip.conf` completely | `PIP_CONFIG_FILE=/dev/null pip …` |
| use uv instead of pip | `uv pip install --no-index --find-links offline/wheels/macos-arm64 -r requirements.txt` (uv ignores `pip.conf`, so pass the flags) |

**Recreating the venv offline.** Deleting `.venv` deletes `pip.conf` with it, so the last line puts it back:

```bash
deactivate 2>/dev/null; rm -rf .venv
python3.14 -m venv .venv
.venv/bin/pip install --no-index --find-links offline/wheels/macos-arm64 \
    -r requirements-dev.txt -r requirements-extra.txt
printf '[global]\nno-index = true\nfind-links = %s/offline/wheels/macos-arm64\ndisable-pip-version-check = true\n' "$PWD" > .venv/pip.conf
```

The wheels are built for **macOS arm64 with Python 3.14**. A venv on any other Python version won't find compatible wheels for numpy, pydantic-core, asyncpg and friends.

## PostgreSQL

| | |
|---|---|
| Installed | Homebrew `postgresql@18` (18.7) + `pgvector` 1.0.0 |
| Runs as | a `brew services` launch agent (`~/Library/LaunchAgents/sh.brew.postgresql@18.plist`), which starts at login |
| Data directory | `/opt/homebrew/var/postgresql@18`, which also holds `postgresql.conf` and `pg_hba.conf` |
| Log | `/opt/homebrew/var/log/postgresql@18.log` |
| Client tools | `/opt/homebrew/opt/postgresql@18/bin` (`psql`, `pg_dump`, `createdb`, …). Add it to your `PATH`; see the README. |
| Superuser | your macOS user. Plain `psql -d dataminer` connects as the superuser. |
| App role | `dataminer` (password `dataminer`, `LOGIN CREATEDB`), which owns the `dataminer` and `dataminer_test` databases |
| Authentication | `trust` for connections from this Mac, so passwords aren't actually checked locally. That's fine on a laptop; real servers use `scram-sha-256`. Keep the password in your URLs anyway, so nothing changes later. |

```bash
brew services start|stop|restart postgresql@18
psql -d dataminer                                               # as superuser
psql postgresql://dataminer:dataminer@localhost/dataminer       # as the app role
dropdb dataminer_test && createdb -O dataminer dataminer_test   # reset the test database
pg_dump -Fc dataminer > dataminer.dump                          # back up
pg_restore --clean -d dataminer dataminer.dump                  # restore
```

**Extensions.**
- `pg_trgm`, `unaccent` and `btree_gin` are *trusted*, so the `dataminer` role can create them itself, e.g. with `CREATE EXTENSION IF NOT EXISTS pg_trgm` in an Alembic migration.
- `vector` (pgvector) needs a superuser. Create it once per database:

  ```bash
  psql -d dataminer -c 'CREATE EXTENSION vector'
  psql -d dataminer_test -c 'CREATE EXTENSION vector'
  ```

  If your tests drop the `public` schema, the extension is dropped with it.

**Why 18 and not 17?** Homebrew's pgvector only supports PostgreSQL 18 and newer. As a bonus, 18 adds `uuidv7()` and virtual generated columns.

## Swagger UI offline

FastAPI's `/docs` (Swagger UI) and `/redoc` pages load their JavaScript and CSS from `cdn.jsdelivr.net`, so **offline they're blank**. The files are saved in `offline/fastapi-docs-assets/`: `swagger-ui-bundle.js`, `swagger-ui.css`, `redoc.standalone.js` and `favicon.png`.

Follow [FastAPI: Custom Docs UI Static Assets](../offline/reference/fastapi/docs/en/docs/how-to/custom-docs-ui-assets.md), section "Self-hosting JavaScript and CSS for docs":

1. Copy the four files into a `static/` folder in your project.
2. Mount that folder with `StaticFiles`.
3. Create the app with `docs_url=None`.
4. Add your own `/docs` route that returns `get_swagger_ui_html(...)`. Point `swagger_js_url`, `swagger_css_url` **and** `swagger_favicon_url` at `/static/…`; otherwise the favicon still comes from fastapi.tiangolo.com.

This was tested offline. ReDoc also asks Google Fonts for its fonts, then quietly falls back to system fonts.

## NLP models and data

These are for phase 4. All of them were tested with the network blocked:
- spaCy NER
- NLTK tokenizers, stopwords and VADER
- model2vec embeddings
- Tesseract OCR on `data/edge_cases/scanned_image_only.pdf`

| What | Where | Use offline |
|---|---|---|
| spaCy `en_core_web_sm` 3.8.0 | installed in `.venv` | `spacy.load("en_core_web_sm")` |
| NLTK data: punkt_tab, stopwords, wordnet, omw-1.4, averaged_perceptron_tagger_eng, maxent_ne_chunker_tab, words, vader_lexicon | `offline/nltk_data/` | `export NLTK_DATA=$HOME/Desktop/DataMiner/offline/nltk_data`, or `nltk.data.path.append(...)` in code |
| model2vec `potion-base-8M` (256-dimension embeddings) | `offline/models/potion-base-8M/` | `StaticModel.from_pretrained("<that path>")`, with `HF_HUB_OFFLINE=1` set |
| Tesseract 5.5.1 | Homebrew | `pytesseract` finds it on `PATH` |

## Reference docs

See [REFERENCES.md](REFERENCES.md).

## Parked: Docker and Kubernetes

These are set aside for now. Everything downloaded before that decision is kept, so you can pick them up offline later.

| Item | Where | Size |
|---|---|---|
| Docker images: `python:3.14-slim`, `postgres:17`, `pgvector/pgvector:pg17`, `redis:8-alpine`, `nginx:alpine`, `busybox:1.37`, `curlimages/curl:8.24.0`, `edoburu/pgbouncer:v1.26.1-p0`, `prom/prometheus:v3.13.7`, `grafana/grafana:13.3.3`, `registry.k8s.io/metrics-server/metrics-server:v0.9.1`, `kindest/node` (kind's default node image), `dataminer/python-ocr:3.14-slim` (Python + Tesseract) | Docker Desktop | about 5 GB (Grafana alone is 1.9 GB) |
| Linux wheelhouse (aarch64, Python 3.14) for offline image builds | `offline/wheels/linux-aarch64/` | 207 MB |
| Dockerfile for the OCR base image | `offline/docker/python-ocr.Dockerfile` | |
| metrics-server manifests: upstream, plus a kind-patched copy (`--kubelet-insecure-tls`) | `offline/k8s/` | |
| `kind` 0.33.0, `kubectl` 1.37.4, `helm` 4.3.3, `k9s` 0.60.0 | Homebrew | |

**Current state.** Docker Desktop is stopped to save RAM. Start it with `docker desktop start`; it's set to 4 CPUs / 4 GB.

**Tested:** `kind create cluster` works (Kubernetes 1.37 node), and so do metrics-server and `kubectl top`.

**Not working yet.** `kind load docker-image` failed with `ctr: content digest sha256:… not found`. This is a known clash between kind and Docker Desktop's containerd image store when images are multi-platform. Two options to try when you come back (neither is tested yet):
- `docker save --platform linux/arm64 -o img.tar IMAGE && kind load image-archive img.tar`
- turn off "Use containerd for pulling and storing images" in Docker Desktop, which means pulling the images again while online

**Rules for offline image builds:**
- Never use `:latest`.
- No `apt-get` in Dockerfiles; build on the prebuilt OCR base image instead.
- `pip install --no-index --find-links` from the Linux wheelhouse.
- Set `imagePullPolicy: IfNotPresent` in Kubernetes.
- **Never run `docker system prune -a`.** It deletes the cached images.

**Version note.** Native PostgreSQL is 18, but the cached images are 17, and a dump from 18 won't restore into 17. When you un-park, pull `postgres:18` / `pgvector/pgvector:pg18` while online.

**Reclaiming the space**, if you drop Docker and Kubernetes for good:

```bash
docker desktop start && docker image prune -a     # deletes ALL images not used by a container, yours included
rm -rf offline/wheels/linux-aarch64 offline/docker offline/k8s
brew uninstall kind helm k9s kubernetes-cli
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `No matching distribution found for X` | X isn't in the wheelhouse. When online: `PIP_NO_INDEX=false pip wheel -w offline/wheels/macos-arm64 X` |
| pip tries to reach pypi.org | you're running a pip from outside the venv. Run `source .venv/bin/activate`, then check `which pip`. |
| `psql: command not found` | add `/opt/homebrew/opt/postgresql@18/bin` to `PATH`, or use `pgcli` |
| `connection refused` on port 5432 | run `brew services start postgresql@18`, then read `/opt/homebrew/var/log/postgresql@18.log` |
| `permission denied to create extension "vector"` | create it as the superuser (see the Extensions note above) |
| `/docs` is a blank page | serve Swagger UI yourself ([above](#swagger-ui-offline)) |
| `LookupError: Resource punkt_tab not found` | set `NLTK_DATA` ([above](#nlp-models-and-data)) |
| Hugging Face or model2vec tries to download | load from the local path, and set `HF_HUB_OFFLINE=1` |
| `address already in use` on port 8000 | find the process with `lsof -i :8000`, then `kill <PID>`; or run with `--port 8001` |
| VS Code shows import errors | Cmd+Shift+P → Python: Select Interpreter → `.venv/bin/python` |
| tests can't `import app` | run `python -m pytest` from the project root, or set `pythonpath = ["."]` under `[tool.pytest.ini_options]` in `pyproject.toml` |
