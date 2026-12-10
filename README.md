# DataMiner

A small document-mining API built with FastAPI. Takes a corpus of unstructured documents and performs basic 
data analytics. 

## Tech Stack

## Endpoints

| Method | Path | Description | Success |
|---|---|---|---|
| `POST` | `/documents` | Store a document | `201 Created` |
| `GET` | `/documents` | Fetch documents | `200 OK` |

Interactive docs are served at `/docs` while the app is running.
