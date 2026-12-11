# Clausewise

[![CI](https://github.com/lucasf5/clausewise/actions/workflows/ci.yml/badge.svg)](https://github.com/lucasf5/clausewise/actions/workflows/ci.yml)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![React 19](https://img.shields.io/badge/React-19-61DAFB)
![pgvector](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1)

**Contract review for teams that sign more contracts than they can read.** Upload a PDF, DOCX or text contract in English or Portuguese. Clausewise splits it into clauses, checks them against a risk playbook, highlights the exact wording behind every finding, and answers questions with citations to the clause that supports the answer.

<p align="center">
  <img src="docs/screenshots/review-clauses.png" alt="Clause-by-clause review with highlighted evidence and margin findings" width="100%">
</p>

<p align="center">
  <img src="docs/screenshots/review-top.png" alt="Risk summary and a grounded answer with its source clause" width="49%">
  <img src="docs/screenshots/search.png" alt="Hybrid search across all contracts" width="49%">
</p>

## Run it

```bash
docker compose up --build
```

Open <http://localhost:8081> and sign in with `demo@clausewise.dev` / `clausewise-demo-2026`. Two sample contracts from [`backend/samples`](backend/samples) are already analyzed: a risky Portuguese services agreement and a balanced English MSA.

Everything runs locally without API keys. To answer questions with an LLM instead of the built-in extractive answerer, set `ANSWERER=openai` and `OPENAI_API_KEY` before starting the stack.

API docs live at <http://localhost:8081/api/docs>.

## What it checks

| Rule | Severity | Triggered when |
| --- | --- | --- |
| Uncapped liability | High | The liability clause says liability is unlimited or full |
| Auto-renewal | Medium, high above 60 days of notice | The contract renews on its own |
| Short termination notice | Medium | Termination without cause needs less than 30 days of notice |
| Long payment terms | Medium | Payment is due in more than 60 days |
| Non-compete | Medium, high above 24 months | A party is barred from working with competitors |
| High penalty | Medium | A penalty reaches 20% or more |
| Broad IP assignment | Medium | All IP is transferred with no carve-out for pre-existing work |
| Missing liability cap, termination or confidentiality | High, medium, low | The clause type is absent |
| Personal data without data protection terms | High | Personal data is mentioned but no LGPD/GDPR clause exists |

Each finding stores the clause it came from and the evidence text, so the reviewer sees exactly what triggered it. The risk score (0 to 100) weighs findings by severity.

## Architecture

```mermaid
flowchart LR
    user([Reviewer]) --> web[nginx + React SPA]
    web -->|/api| api[FastAPI]
    api --> pg[(PostgreSQL + pgvector)]
    worker[Analysis worker] -->|SELECT ... FOR UPDATE SKIP LOCKED| pg
    subgraph pipeline [Analysis pipeline]
        direction LR
        extract[Extract text] --> segment[Split clauses] --> classify[Classify] --> embed[Embed] --> review[Playbook]
    end
    worker --> pipeline
    api -.optional.-> llm[LLM provider]
```

| Path | What lives there |
| --- | --- |
| `backend/src/clausewise/analysis` | Text extraction, clause segmentation, classification, embeddings and the risk playbook |
| `backend/src/clausewise/retrieval.py` | Hybrid search: pgvector cosine similarity fused with Postgres full-text rank |
| `backend/src/clausewise/answering.py` | `Answerer` contract with extractive and LLM implementations |
| `backend/src/clausewise/worker.py` | Postgres-backed job queue with retries, backoff and stale-lock recovery |
| `frontend/src/features` | Contract list and upload, clause reviewer, question panel, search |

## Engineering decisions

**Answers must cite or they are not shown as answers.** The extractive answerer only returns sentences from retrieved clauses. The LLM answerer receives numbered clauses and must reply with the numbers it used; any answer without a valid citation is replaced by an explicit "the contract does not seem to address this". Tests cover hallucinated clause numbers, malformed JSON and empty answers.

**Hybrid retrieval with reciprocal rank fusion.** Clause embeddings live in a pgvector HNSW index; a generated `tsvector` column with a GIN index covers exact terms. Results from both are merged with RRF, which handles queries like "rescisão sem justa causa" (keyword-heavy) and "how do we get out of this contract" (semantic) without tuning weights.

**No external queue.** Analysis jobs live in Postgres and are claimed with `FOR UPDATE SKIP LOCKED`, so several workers can run safely. Failures from unreadable documents fail fast with a clear message; unexpected errors retry with exponential backoff; jobs locked by a crashed worker are picked up again after ten minutes.

**Tenant isolation and data minimization.** Every query is scoped by organization, including vector and full-text search. Original files are deleted as soon as analysis finishes or fails for good; only the extracted clauses remain. Uploads are checked by content (PDF magic bytes, DOCX structure, UTF-8 text), capped at 10 MB, and deduplicated per organization by SHA-256.

**Runs anywhere, upgrades cleanly.** The default embedder is a deterministic feature-hashing model, so the stack needs no GPU, downloads or keys, and the `Embedder` protocol accepts a hosted embedding model when one is available. Login uses Argon2 hashing and a constant-time path for unknown emails.

## API

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/auth/register`, `/auth/login` | Returns a bearer token |
| `GET` | `/auth/me` | Current user and organization |
| `POST` | `/contracts` | Multipart upload, returns `202` and queues analysis |
| `GET` | `/contracts` | Contracts with status, risk score and finding counts |
| `GET` | `/contracts/{id}` | Clauses and findings |
| `DELETE` | `/contracts/{id}` | Deletes the contract and its analysis |
| `POST` | `/contracts/{id}/questions` | Grounded answer with citations |
| `GET` | `/search?q=` | Hybrid search across the organization's contracts |
| `GET` | `/health` | Liveness and database check |

## Development

Requirements: Python 3.13 with [uv](https://docs.astral.sh/uv/), Node 22 and PostgreSQL 17 with pgvector.

```bash
# API and worker
cd backend
uv sync
cp .env.example .env
uv run alembic upgrade head
uv run uvicorn clausewise.main:app --port 8001 --reload
uv run python -m clausewise.worker

# Web (proxies /api to localhost:8001)
cd frontend
npm install
npm run dev
```

### Quality gates

```bash
cd backend
uv run ruff check . && uv run ruff format --check .
uv run mypy src          # strict mode
uv run pytest            # 34 tests against a real pgvector database

cd frontend
npm run lint && npm run typecheck && npm test
```

CI runs all of the above, a production build, and a `docker compose` smoke test that signs in as the demo user, waits for the worker to analyze both samples and queries search.

## Roadmap

- OCR for scanned PDFs
- Custom playbooks per organization
- Hosted embedding models behind the `Embedder` protocol
- Clause comparison against a company's standard template

## License

[MIT](LICENSE)
