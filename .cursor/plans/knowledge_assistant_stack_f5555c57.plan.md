---
name: Knowledge assistant stack
overview: Next.js, Express, and a Python AI service, with PostgreSQL (pgvector) as the only database, git ignoring secrets and data volumes, and Docker Compose running frontend, backend, AI, and Postgres.
todos:
  - id: git-setup
    content: Add .gitignore, .env.example, and a README so secrets, dependencies, and database volumes stay out of git
    status: completed
  - id: db-schema
    content: Add PostgreSQL migrations for documents, sections with pgvector embeddings, API key hashes, and audit events
    status: completed
  - id: corpus-ingest
    content: Create ai/documents with a format README. Chunking runs only after the developer has copied markdown files into that folder
    status: completed
  - id: acl-retrieve
    content: Implement metadata-filtered search, rerank, and identical not-found for missing vs forbidden sections inside the AI service
    status: completed
  - id: mcp-tools
    content: Expose MCP tools and resources; resolve team from the API key inside the MCP server
    status: completed
  - id: langgraph-agent
    content: Build the LangGraph route/grade/single-rewrite/answer-or-refuse flow with citations
    status: completed
  - id: express-api
    content: Add login that issues a JWT from email and team, POST /ask that reads the team from that token, and audit logging
    status: completed
  - id: chat-ui
    content: Add /login and /chat. ChatPanel shows cited answers, the allowed-sources list, I don't know, and logout
    status: completed
  - id: api-docker
    content: Add Dockerfiles and a compose file for frontend, backend, AI, and Postgres, including ingest and eval commands
    status: completed
  - id: eval-report
    content: Add a golden set and an evaluation report for retrieval accuracy, answer accuracy, and cross-team non-disclosure
    status: completed
isProject: false
---

# Company knowledge assistant

Empty repo. Employees sign in through a Next.js login page or connect through Claude. Express is the company HTTP API. The Python AI service owns embeddings, reranking, the LangGraph agent, and the MCP server. The browser sends the team only on login. Later questions send the JWT, and Express reads the team from that token.

## Tech stack

### Frontend — Next.js

- Next.js App Router, React, TypeScript.
- Two pages. `/login` has an email field and a dropdown for `general`, `hr`, or `finance`. `/chat` is the chat page: `ChatPanel` plus a logout button. `/` redirects to `/chat` when the cookie is present and to `/login` otherwise.
- Submit on `/login` calls `POST /login`. Express checks that the team is one of those three values, signs a JWT with `email` and `team`, and stores it in an HttpOnly cookie. Page scripts cannot read the token.
- The chat page calls `POST /ask` with that cookie and the question only. Logout calls `POST /logout`, clears the cookie, and returns to `/login`. A missing or expired token redirects to `/login`. See "How the stack communicates".

### Backend — Express (Node)

- Node.js, Express, TypeScript.
- `POST /login` accepts `{ "email", "team" }` and returns a signed JWT (`email`, `team`, expiry) in an HttpOnly cookie. `team` must be `general`, `hr`, or `finance`.
- `POST /ask` verifies the JWT and forwards that token's `team` to the AI service. A `team` field on the question body is ignored.
- Writes one row to `audit_events` per public call, including `email` and `team`. Does not store the JWT or any document text.
- Claude's MCP connection still uses an API key. The web app does not.

### AI — Python service

- Python 3.12.
- LangGraph agent. Claude via `langchain-anthropic` (current Sonnet) for grading, one query rewrite, and the cited answer. Needs `ANTHROPIC_API_KEY`. The model does not decide permissions.
- Embeddings: local `BAAI/bge-small-en-v1.5` (`sentence-transformers`), 384 dimensions.
- Rerank: local `BAAI/bge-reranker-base` on the top vector hits.
- MCP: official Python `mcp` SDK, Streamable HTTP, for Claude. Tools and resources take no team argument.
- Internal HTTP used only by Express. Not published to the host.
- Reads and writes Postgres. Does not keep a second vector store.

### Database — PostgreSQL 16 + pgvector

One database. Image `pgvector/pgvector:pg16`. Express and the AI service both connect with `DATABASE_URL`. The port stays on the Docker network.

Tables:

- `api_keys` — `key_hash` (SHA-256), `team` (`general`, `hr`, `finance`). Seeded from demo keys. Lookup only, never the raw key.
- `documents` — `doc_id`, `title`, `allowed_teams` (text array), `version`, `updated_at`.
- `sections` — `doc_id`, `section_id`, `section_title`, `body`, `embedding vector(384)`. Unique on `(doc_id, section_id)`.
- `audit_events` — `created_at`, `email`, `team`, `source` (`http` or `mcp`), `name` (route or tool), `query`, `outcome`. No JWT, no API key, no section body. `email` is empty for MCP calls.

Access rule in SQL: `:team = ANY(documents.allowed_teams)`. Public documents list every team. HR-only documents list `hr`. Finance-only documents list `finance`. An empty team matches nothing.

Search takes the nearest sections for that team, then the Python reranker reorders them. Re-ingest upserts on `(doc_id, section_id)` so a new version replaces the old row.

Schema files: `db/migrations/001_init.sql` and `db/seed.sql`.

### Git

Use one repository. `frontend/`, `backend/`, `ai/`, and `db/` are folders in that repo, each with its own Dockerfile. Default branch `main`.

One repo fits this product because the Next.js pages, the Express routes, and the MCP tools share one contract: the citation shape, the team names, and the not-found response. A change to that contract lands in a single commit, and `docker-compose.yml` builds all four services from the same revision. The corpus and the golden eval set sit next to the code that reads them.

Split repositories when the AI service is released and versioned on its own for several products. That split is not needed while this assistant is the only caller.

Tracked: source, `db/`, `ai/documents/README.md`, Dockerfiles, `docker-compose.yml`, `.env.example`, `README.md`. `ai/eval/golden.json` is added after the developer’s files are in place, because its expected sections come from those files.

Ignored:

- `.env` and any file with raw API keys
- `node_modules/`, `frontend/.next/`, `backend/dist/`
- `__pycache__/`, `.venv/`, Hugging Face model cache
- Postgres volume data and local audit dumps
- `ai/documents/*.md` — the developer adds these locally; they are not generated and are not committed
- `ai/eval/report.md` until a run produces it (the report is generated, not hand-written)

`.env.example` lists `DATABASE_URL`, `ANTHROPIC_API_KEY`, `JWT_SECRET`, demo MCP key names, and service URLs with empty secrets. No commit of real keys.

### Docker

Compose services:

- `postgres` — `pgvector/pgvector:pg16`. Volume `postgres_data`. Not published to the host.
- `ai` — Python image. Depends on Postgres. Publishes MCP `8080`. Internal app port `8081` is not published. Volume `hf_cache` for the embedding and reranker weights.
- `backend` — Express. Publishes `4000`. Depends on `ai` and `postgres`.
- `frontend` — Next.js. Publishes `3000`. Depends on `backend`. `NEXT_PUBLIC_API_URL` points at the Express origin.

Commands:

- `docker compose up --build` — start Postgres, AI, Express, and the Next.js app.
- `docker compose run --rm ai python -m src.ingest` — chunk and embed the markdown files the developer placed in `ai/documents/`.
- `docker compose run --rm ai python -m eval.run_eval` — write `ai/eval/report.md`.

Ingest runs after Postgres is healthy and before the first question. The AI container refuses retrieval if the team filter cannot be applied.

## How a question is answered

```mermaid
flowchart TD
  pages[Next_pages] --> express[Express_API]
  claude[Claude_MCP_client] --> mcp[MCP_server]
  express --> auth[API_key_to_team]
  mcp --> auth
  auth --> agent[LangGraph_agent]
  agent --> search[search_knowledge]
  search --> filter[Metadata_filter_by_team]
  filter --> rerank[Rerank_top_hits]
  rerank --> grade{Relevant?}
  grade -->|no_and_not_rewritten| rewrite[Rewrite_query_once]
  rewrite --> search
  grade -->|yes| answer[Answer_with_citations]
  grade -->|still_no| refuse[I_dont_know]
  search --> db[(Postgres_pgvector)]
  auth --> db
  answer --> log[audit_events]
  refuse --> log
  log --> db
```

A finance user asking about an HR-only section gets the same empty result and the same "I don't know" as a question the corpus does not cover. Forbidden ids and missing ids return the same not-found payload.

## Frontend pages

Two routes. `/` only redirects.

- `/login` — email input, dropdown with `general`, `hr`, and `finance`, and a submit button. Submit calls `POST /login`. On success the app routes to `/chat`.
- `/chat` — `ChatPanel`, the only place an employee asks a question. Logout calls `POST /logout` and routes to `/login`.

`/chat` features:

- **Ask.** A question box for policies, the handbook, runbooks, and finance guidelines. Submit calls `POST /ask` with the JWT cookie and `{ "question" }` only. The page does not send a team and does not search documents itself.
- **Cited answer.** When `refused` is false, the thread shows the answer and, under it, every citation the API returned: document title, section title, version, and date. An answer with no citations is treated as a failure and is not shown as a successful answer.
- **Team scope.** The header shows the email and team from `GET /me`, which reads the JWT. A side list calls `GET /sources` and shows only the documents that team may see (title, version, date). HR-only titles are absent for a finance login, and finance-only titles are absent for an HR login.
- **I don't know.** When `refused` is true, the thread shows the server text `I don't know` and an empty citation list. The page uses that same text when the corpus has no answer and when the only matching documents belong to another team. It does not add a sentence about restricted files.
- **Logout.** Clears the cookie and returns to `/login`. A 401 on `/ask` or `/sources` does the same.

Retrieval, reranking, the LangGraph rewrite, the MCP tools, and the evaluation report stay on the server. The chat page only renders what `POST /ask` and `GET /sources` return.

## How the stack communicates

Every browser question follows one path: user, Next.js, Express, the Python AI service, Postgres, then back the same way. The browser never calls the AI service. Express never calls Claude. The AI service is the only process that embeds, reranks, and calls the model.

```mermaid
sequenceDiagram
  participant User
  participant Frontend
  participant Backend
  participant AI
  participant Postgres
  User->>Frontend: email and team on the login page
  Frontend->>Backend: POST /login
  Backend-->>Frontend: Set-Cookie with JWT
  User->>Frontend: question on the chat page
  Frontend->>Backend: POST /ask with cookie
  Backend->>Backend: verify JWT and read team
  Backend->>AI: POST /internal/ask question and team
  AI->>Postgres: nearest sections where team is allowed
  Postgres-->>AI: allowed section text
  AI->>AI: rerank then grade then answer or refuse
  AI-->>Backend: answer citations refused
  Backend->>Postgres: insert audit_events
  Backend-->>Frontend: same JSON
  Frontend-->>User: answer and citations
```

The login page sends `POST /login` with `{ "email", "team" }`. Express signs a JWT (`email`, `team`, about 8 hours expiry) with `JWT_SECRET` and sets cookie `kb_token`: HttpOnly, `SameSite=Lax`. The chat page then sends `POST /ask` with `credentials: "include"` and `{ "question": "..." }`. Express verifies the signature and expiry, reads `team` from the token, and calls `POST /internal/ask` with that team. A `team` field on the question is ignored. Logout clears `kb_token`.

The AI query is `WHERE :team = ANY(documents.allowed_teams)`. Express writes `audit_events` with email, team, route, question, and outcome, and returns the AI JSON unchanged. The row stores neither the JWT nor the section text. Claude still reaches the AI service through MCP with an API key, and that path does not use this login page.

Who matches which documents:

- `general` matches documents whose array includes `general` (handbook and company-wide policies).
- `hr` matches those public documents plus documents whose array is `['hr']`.
- `finance` matches the public documents plus documents whose array is `['finance']`.

The chat page does not contain a team control. The team is whatever was chosen on `/login` and stored in the JWT. One example per choice:

**General.** The employee enters an email, chooses `general`, and submits. Express sets the JWT cookie with `team: "general"`. On the chat page they ask "How many days a week can I work from home?" Express reads `general` from the token and calls the AI service with that team. Postgres returns the handbook section, which lists `general`, `hr`, and `finance`. The chat shows the answer and cites the handbook. Logout clears the cookie and returns to `/login`.

**HR.** The employee chooses `hr` on the login page. They ask "What is the parental leave policy?" Express reads `hr` from the JWT. Postgres returns the leave section because that document lists only `hr`. The chat shows the answer and the citation inside the thread.

**Finance.** The employee chooses `finance` on the login page. They ask "What is the expense approval limit?" Express reads `finance` from the JWT. Postgres returns the expense guideline, which lists only `finance`. The chat shows the answer and the citation.

The same finance login asking the parental-leave question gets no HR rows. The AI service replies `{ "refused": true, "answer": "I don't know", "citations": [] }`. A general login asking the expense-limit question ends the same way. A missing, expired, or badly signed token is `401` before Express calls the AI service, and the chat page sends the employee back to `/login`.

## Backend APIs

The chat page sends the `kb_token` cookie. Health and login are open. Claude's MCP server still authenticates with an API key.

- `GET /health` — process up. No auth.
- `POST /login` — body `{ "email", "team" }`. `team` must be `general`, `hr`, or `finance`, and `email` must be non-empty. Sets the `kb_token` JWT cookie. Anything else is 400 and no cookie is set.
- `POST /logout` — clears `kb_token`.
- `GET /me` — requires a valid JWT. Returns `{ "email", "team" }` for the chat header. Does not return the token.
- `POST /ask` — requires a valid JWT. Body `{ "question": "..." }`. Response `{ "answer", "citations", "refused" }`. Citations are `{ "doc_id", "title", "section_id", "section_title", "version", "updated_at" }`. The team passed to the AI service is the `team` claim.
- `GET /sources` — documents the caller’s team may see. `{ "sources": [{ "doc_id", "title", "version", "updated_at" }] }`.
- `GET /sources/:docId/sections/:sectionId` — one section, or 404 with the same body for unknown and forbidden ids: `{ "error": "not_found" }`. No title of a hidden document.

Express calls the AI service with the team it resolved. It does not embed, rerank, or call Claude itself.

## MCP server

Lives in the AI service. Claude sends the API key on the MCP HTTP request. The server hashes it and loads the team before any tool or resource runs.

Tools (commands):

- `search_knowledge` — args: `query`. Filtered retrieve, then rerank. Returns allowed sections only.
- `get_document_section` — args: `doc_id`, `section_id`. One section, or a generic not-found.
- `list_sources` — args: none. Documents this team may see.

Resources:

- `knowledge://sources` — same listing as `list_sources`.
- `knowledge://sources/{doc_id}/{section_id}` — same read as `get_document_section`, including generic not-found.

No MCP prompt templates. No tool argument for team, role, or document visibility.

## AI internal API

Bound to the Docker network for Express only.

- `POST /internal/ask` — `{ "question", "team" }` → answer, citations, refused.
- `POST /internal/search` — `{ "query", "team" }` → ranked sections.
- `GET /internal/sources?team=` — allowed documents.
- `GET /internal/sections?doc_id=&section_id=&team=` — one section or generic not-found.

The team value is whatever Express (or, for MCP, the MCP server) already resolved. Retrieval still applies the metadata filter and treats an empty or unknown team as no access.

## Folder structure

```text
frontend/
  app/
    layout.tsx
    page.tsx
    login/page.tsx
    chat/page.tsx
  components/
    LoginForm.tsx
    ChatPanel.tsx
    CitationList.tsx
    SourceList.tsx
  lib/api.ts
  Dockerfile

backend/
  src/
    index.ts
    routes/health.ts
    routes/login.ts
    routes/ask.ts
    routes/sources.ts
    middleware/auth.ts
    middleware/audit.ts
    clients/ai.ts
  Dockerfile

ai/
  documents/                 # empty except README until the developer adds markdown files
  src/
    ingest.py
    retrieve.py
    agent.py
    mcp_server.py
    internal_api.py
    audit.py
    db.py
  eval/
    golden.json
    run_eval.py
  Dockerfile

db/
  migrations/001_init.sql
  seed.sql

docker-compose.yml
.env.example
.gitignore
README.md
```

- `frontend/lib/api.ts` — `login`, `logout`, `me`, `ask`, `listSources`. Every call uses `credentials: "include"`.
- `frontend/components/LoginForm.tsx` — email field and the team dropdown.
- `frontend/components/ChatPanel.tsx` — question box, cited answers, the "I don't know" state, the allowed-sources list, the signed-in team, and the logout button.
- `backend/src/middleware/auth.ts` — verify `kb_token` with `JWT_SECRET` and attach `email` and `team`. 401 when the token is missing, expired, or signed with the wrong secret.
- `db/migrations/001_init.sql` — tables above, plus an HNSW index on `sections.embedding`.
- `backend/src/clients/ai.ts` — HTTP client for `/internal/*`.
- `ai/documents/README.md` — the only tracked file in that folder. It states the required front matter: `doc_id`, `title`, `allowed_teams`, `updated_at`, `version`, and `##` section headings. Setup creates this folder empty of policy files.
- `ai/src/ingest.py` — reads whatever `.md` files are in `ai/documents/`, splits each on `##` headings, embeds the sections, and upserts `documents` and `sections`. It does not create the source files. If the folder has no markdown files, it exits without writing rows.
- `ai/src/retrieve.py` — nearest-neighbor query filtered by `allowed_teams`, then rerank. Fail closed if the team predicate is missing.
- `ai/src/agent.py` — LangGraph. One rewrite max. Cite title and section, or refuse.
- `ai/src/mcp_server.py` — tools and resources above.
- `ai/src/audit.py` — insert into `audit_events` for each MCP tool or resource call. Express inserts the same columns for `/ask` and the source routes. No key and no section text.
- `ai/src/db.py` — connection helper used by ingest, retrieval, MCP auth, and audit.

## Build order

1. Git files: `.gitignore`, `.env.example`, `README.md`, and an empty `ai/documents/` with `README.md` describing the markdown format.
2. Postgres migration and seed. Public documents store all three teams. HR-only documents store `hr`. Finance-only documents store `finance`.
3. Developer copies the company markdown files into `ai/documents/`. Then ingest chunks those files into `sections`. Chunking does not run before the files are there.
4. Retrieval filter. A finance team never receives HR text. Unknown and forbidden sections return the same payload.
5. MCP tools and resources. Team comes only from the API key lookup in `api_keys`.
6. LangGraph agent: one rewrite, citations, refuse on weak retrieval.
7. Express `POST /login`, `POST /logout`, and `POST /ask`. The JWT team is what the AI service receives. Audit rows include email and team.
8. Next.js `/login` and `/chat`. The chat page shows citations, the allowed-sources list, and "I don't know". A 401 returns the employee to `/login`.
9. Compose with `postgres`, `ai`, `backend`, and `frontend`. After the developer has filled `ai/documents/`, run ingest, then serve. Postgres and the AI internal port stay off the host. MCP `8080` is published.
10. Golden questions written from the files the developer stored, then `ai/eval/report.md`.

## Assumptions

- The project does not generate the company documents. After the folders exist, the developer stores the markdown files in `ai/documents/`. Ingest then chunks them by section.
- Generation uses Anthropic. Embeddings and reranking run on CPU in the AI image.
- Demo keys (general, hr, finance) are hashed into `db/seed.sql`. `.env.example` names the variables and leaves the secret values blank. The running app compares hashes only.
- Postgres is the only database. Embeddings live in `sections.embedding`.
