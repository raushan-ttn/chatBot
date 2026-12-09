# Company knowledge assistant

Employees sign in on a Next.js page, ask a question, and get an answer cited to a document section. Express checks a JWT and calls a Python service. That service embeds sections in PostgreSQL, reranks them, and answers with LangGraph. Claude can call the same retrieval through MCP. A finance user and an HR user do not see each other's files. A hidden document gets the same "I don't know" as a missing one.

## What you need

- Docker, with Compose
- Node.js 22 and npm, if you run the frontend or Express on your machine
- Python 3.12, if you run the AI service on your machine

## Docker Compose

`docker-compose.yml` sets `name: Chatbot_ai`. Compose normalizes that to **`chatbot_ai`**. In Docker Desktop, **postgres**, **ai**, **backend**, and **frontend** nest under one **chatbot_ai** stack—the same grouping Docker uses for other Compose projects (for example a folder named `docker-lab`).

Run every `docker compose` command from this repository root. Named volumes use the project prefix, for example `chatbot_ai_postgres_data` and `chatbot_ai_hf_cache`.

If you previously started this app before the project name was set, Compose may have used the folder name (`c2_chat_app`). Stop those containers (`docker compose down` in the old setup, or remove them in Docker Desktop), then `docker compose up` again so everything runs under **chatbot_ai**. Existing data stays in the old volume names until you copy it or re-ingest documents.

List only this stack’s containers:

```bash
docker ps --filter "label=com.docker.compose.project=chatbot_ai"
```

## Steps to start the app

Do these from the repository root unless a step says otherwise.

### 1. Environment (everyone)

```bash
cp .env.example .env
```

Open `.env` and set **`JWT_SECRET`** to a long random string (for example `openssl rand -hex 32`). Compose and local `npm start` both need this; an empty value makes Docker refuse to start the backend.

Set **`NEXT_PUBLIC_API_URL=http://localhost:5000`** so the frontend talks to Express on port **5000**.

`ANTHROPIC_API_KEY` is optional. With a key, Claude writes the answer. Without a key, the agent quotes the matching section.

### 2. Documents (everyone)

Copy markdown into `ai/documents/`. Format: `ai/documents/README.md`. Skip only if you want an empty index (every question returns "I don't know").

### 3. Choose how to run Express (backend)

Express listens on **port 5000**. You must pick **one** backend mode. Running both causes **`EADDRINUSE: address already in use :::5000`**.

| Mode | When to use | Do **not** also run |
| --- | --- | --- |
| **A — Backend in Docker** | Normal setup; simplest networking | `npm start` / `npm run dev` in `backend/` |
| **B — Backend on the host** | Edit backend code and restart Node yourself | the **`backend`** Docker container |

Same rule for the **frontend**: either Docker **or** local `npm run dev` / `npm start` on port **3000**, not both.

---

### Path A — Backend in Docker (recommended)

**Step A1.** Start Postgres, AI, and Express in containers:

```bash
docker compose up --build postgres ai backend
```

Leave this terminal open. The first AI build downloads embedding and reranker models and can take a long time.

**Step A2.** Ingest documents (another terminal):

```bash
docker compose run --rm ai python -m src.ingest
```

Re-run after you add or edit files in `ai/documents/`.

**Step A3.** Start the frontend (see [Frontend](#frontend) — Docker or local dev, not both).

**Step A4.** Open http://localhost:3000 → `/login` → pick team → `/chat`.

**Check:** `curl http://localhost:5000/health` → `{"status":"ok"}`.

If you later run `npm start` in `backend/` and see **port already in use**, stop the container first:

```bash
docker compose stop backend
```

To use Docker backend again:

```bash
docker compose up -d backend
```

---

### Path B — Backend on the host (`npm start`)

Use this when the **`backend`** container is **not** running. Postgres and AI usually stay in Docker.

**Step B1.** Start only Postgres and AI (no `backend` service):

```bash
docker compose up --build postgres ai
```

**Step B2.** Expose Postgres and the AI internal API on the host so Node on your machine can reach them. Add under `postgres` and `ai` in `docker-compose.yml` if not already present:

```yaml
# postgres service
ports:
  - "5432:5432"

# ai service (in addition to 8080:8080 for MCP)
ports:
  - "8080:8080"
  - "8081:8081"
```

Recreate those services after editing: `docker compose up -d postgres ai`.

**Step B3.** In `.env`, use host URLs (not Docker service names):

```env
DATABASE_URL=postgresql://knowledge:knowledge@localhost:5432/knowledge
AI_INTERNAL_URL=http://127.0.0.1:8081
```

**Step B4.** Build and start Express locally:

```bash
cd backend
npm install
npm run build
npm start
```

`npm start` loads repo-root `.env` (including `JWT_SECRET`). Shell variables override the file. Default port is **5000** (`PORT` in `.env` or the shell changes it).

**Step B5.** Ingest (if not done yet), from the repo root:

```bash
docker compose run --rm ai python -m src.ingest
```

**Step B6.** Start the frontend with `NEXT_PUBLIC_API_URL=http://localhost:5000` (see [Frontend](#frontend)).

**Step B7.** Open http://localhost:3000 and sign in as in Path A.

`npm run dev` in `backend/` is the same as `npm start` here (compile once, no file watcher). Restart after code changes.

---

### Login (both paths)

There is no password. Pick any valid email and team (`general`, `hr`, or `finance`). The team is stored in an HttpOnly cookie. **`FRONTEND_ORIGIN` in `.env` must match the page you open** (default `http://localhost:3000`) or cookie login fails.

## Frontend

The page calls Express at `NEXT_PUBLIC_API_URL` (default `http://localhost:5000`). Install dependencies once:

```bash
cd frontend
npm install
```

### Dev mode

Hot reload. Use this while you change the UI. Postgres, AI, and Express must already be up (Path A or Path B above). Do not run this if the Docker **frontend** container is already using port 3000.

```bash
cd frontend
npm run dev
```

App: http://localhost:3000

### Production mode on your machine

Builds the optimized app, then serves it.

```bash
cd frontend
npm run build
npm start
```

App: http://localhost:3000

`NEXT_PUBLIC_API_URL` is read at build time. If the API is not on `http://localhost:5000`, set that variable before `npm run build` (or rebuild the frontend image after you change `.env`).

### Production mode in Docker

Stop any local frontend on port 3000 first. From the repository root, with Postgres, the AI service, and Express already up:

```bash
docker compose up --build frontend
```

Or start every service, including the production frontend, in one command:

```bash
docker compose up --build
```

## Other services

| Service | Address | How it is reached |
| --- | --- | --- |
| Frontend | http://localhost:3000 | Browser |
| Express | http://localhost:5000 | Browser and company apps |
| MCP | http://localhost:8080/mcp | Claude |
| Postgres | not published on the host | Docker network only |
| AI internal API | port 8081, not published | Express only |

Check Express with `curl http://localhost:5000/health`. A healthy response is `{"status":"ok"}`.

After you change `PORT` or published ports in `docker-compose.yml`, recreate the affected containers (`docker compose up --build -d backend`). Editing the file alone does not update containers that are already running.

### Troubleshooting

| Error | Likely cause | Fix |
| --- | --- | --- |
| `EADDRINUSE` on **5000** | Docker **backend** and `npm start` both running | `docker compose stop backend` **or** stop local Node; use [Path A or B](#3-choose-how-to-run-express-backend) only |
| `EADDRINUSE` on **3000** | Docker **frontend** and `npm run dev` both running | Stop one frontend |
| `JWT_SECRET is not set` | Missing or empty in `.env` | Set `JWT_SECRET` in repo-root `.env`; for local run, `npm run build` after pulling env loader changes |
| Login fails / no cookie | `FRONTEND_ORIGIN` mismatch | Match `.env` to `http://localhost:3000` (or your actual UI URL) |
| `npm start` cannot reach DB | `DATABASE_URL` uses host `postgres` | Use Path B: publish `5432` and `DATABASE_URL=...@localhost:5432/...` |
| Chat errors, AI unreachable | Host backend, `8081` not published | Publish `8081:8081` on `ai` and `AI_INTERNAL_URL=http://127.0.0.1:8081` |

### AI service on your machine

Same database constraint as Express. From `ai/`, with `DATABASE_URL` set:

```bash
cd ai
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src.main
```

That process serves MCP on port 8080 and the internal API on port 8081. Ingest from the same environment:

```bash
python -m src.ingest
```

### Tests

From `ai/` with the virtualenv active:

```bash
python -m pytest -q
```

The access-control tests also run when `DATABASE_URL` points at a database that already has the schema in `db/migrations/001_init.sql`.

## Documents

Each file needs front matter (`doc_id`, `title`, `allowed_teams`, `updated_at`, `version`) and `##` section headings. See `ai/documents/README.md`.

- A company-wide document lists `general`, `hr`, and `finance`.
- An HR-only document lists `hr`.
- A finance-only document lists `finance`.

## MCP

Claude sends `Authorization: Bearer <api-key>` to `http://localhost:8080/mcp`. The AI service hashes the bearer value with SHA-256 and looks up `api_keys.key_hash`. The team (`general`, `hr`, or `finance`) comes from that row. Tools do not take a team argument.

Tools: `search_knowledge`, `get_document_section`, `list_sources`.

Resources: `knowledge://sources` and `knowledge://sources/{doc_id}/{section_id}`.

### Demo keys (local)

Fresh Postgres loads `db/seed.sql` with three fixed keys for testing:

| Team | Bearer token (raw key) |
| --- | --- |
| `general` | `demo-general-key` |
| `hr` | `demo-hr-key` |
| `finance` | `demo-finance-key` |

Use one of these in Claude MCP config. Do not use them outside local dev.

### Generate your own MCP keys (general, hr, finance)

You run **one** MCP server (`http://localhost:8080/mcp`). Access control is per **API key**: each key maps to exactly one team in `api_keys`. For three audiences you create **three keys** and wire **three Claude MCP connections** (same URL, different bearer tokens).

Only the **SHA-256 hash** of each key is stored in Postgres (`ai/src/keys.py`). Claude (and you) keep the **raw** secret.

**Prerequisites**

- From the repo root: `docker compose up -d postgres ai` (or full stack).
- AI MCP reachable at http://localhost:8080/mcp .

---

**Step 1 — Generate three raw secrets**

Run once per team, or use the loop (prints keys to the terminal; copy them somewhere safe):

```bash
for team in general hr finance; do
  echo "$team: $(openssl rand -hex 32)"
done
```

You should have three different hex strings. Label them mentally (or on paper) as **general**, **hr**, and **finance**.

---

**Step 2 — Save raw keys in `.env` (recommended)**

Edit repo-root `.env`:

```env
MCP_KEY_GENERAL=paste_general_raw_key_here
MCP_KEY_HR=paste_hr_raw_key_here
MCP_KEY_FINANCE=paste_finance_raw_key_here
```

These variables are for your records only; the running app reads **`api_keys` in Postgres**, not `.env`. Do not commit `.env`.

---

**Step 3 — Register hashes in Postgres**

Replace the three placeholders with the **same raw strings** you put in `.env`, then run from the repo root:

```bash
python3 <<'PY'
import hashlib, subprocess, os

keys = {
    "general": "PASTE_GENERAL_RAW_KEY",
    "hr": "PASTE_HR_RAW_KEY",
    "finance": "PASTE_FINANCE_RAW_KEY",
}

values = []
for team, raw in keys.items():
    if raw.startswith("PASTE_"):
        raise SystemExit("Replace PASTE_* placeholders with your real raw keys first.")
    h = hashlib.sha256(raw.encode()).hexdigest()
    values.append(f"('{h}', '{team}')")

sql = "INSERT INTO api_keys (key_hash, team) VALUES " + ", ".join(values) + " ON CONFLICT (key_hash) DO NOTHING;"
subprocess.run(
    ["docker", "compose", "exec", "-T", "postgres", "psql", "-U", "knowledge", "-d", "knowledge", "-c", sql],
    check=True,
)
print("Inserted (or skipped duplicates) for: general, hr, finance")
PY
```

Or insert one team at a time:

```bash
# Repeat with each raw key and team name general | hr | finance
RAW='paste-one-raw-key'
TEAM='hr'
HASH=$(python3 -c "import hashlib; print(hashlib.sha256('$RAW'.encode()).hexdigest())")
docker compose exec -T postgres psql -U knowledge -d knowledge -c \
  "INSERT INTO api_keys (key_hash, team) VALUES ('$HASH', '$TEAM') ON CONFLICT (key_hash) DO NOTHING;"
```

Demo keys from `db/seed.sql` remain unless you delete those rows; your new keys are **additional** rows.

---

**Step 4 — Verify**

```bash
docker compose exec -T postgres psql -U knowledge -d knowledge -c \
  "SELECT team, left(key_hash, 12) || '…' AS hash_prefix FROM api_keys ORDER BY team;"
```

You should see rows for `finance`, `general`, and `hr` (demo and/or custom hashes).

Test one raw key (replace the placeholder):

```bash
RAW='paste_general_raw_key'
curl -s -o /dev/null -w "%{http_code}\n" \
  -H "Authorization: Bearer $RAW" \
  http://localhost:8080/mcp
```

A successful MCP session may return `200`, `406`, or other MCP handshake codes depending on the request; `401` usually means the hash is not in `api_keys` or the bearer value is wrong.

---

**Step 5 — Configure Claude (three MCP entries)**

Use the **same server URL** for each connector; change only the bearer token.

| MCP connection name (example) | Team (access) | Authorization header |
| --- | --- | --- |
| Knowledge — general | `general` | `Bearer <MCP_KEY_GENERAL raw value>` |
| Knowledge — hr | `hr` | `Bearer <MCP_KEY_HR raw value>` |
| Knowledge — finance | `finance` | `Bearer <MCP_KEY_FINANCE raw value>` |

- **URL:** `http://localhost:8080/mcp`
- **Header:** `Authorization: Bearer <raw key>` (not the SHA-256 hash)

Each connection only retrieves documents allowed for that team.

---

**After a database reset**

`docker compose down -v` wipes data and reloads **demo** keys from `db/seed.sql` on next start. Re-run **Step 3** (and update `.env` in Step 2 if you generated new raw keys).

## Evaluation

`ai/eval/golden.json` is a starter set aimed at a handbook, an HR leave policy, and a finance expense guideline. After your files are ingested, edit the expected `doc_id` and `section_id` values so they match your headings.

```bash
docker compose run --rm ai python -m eval.run_eval
```

The script writes `ai/eval/report.md` with retrieval accuracy, answer accuracy, and cross-team disclosures. That report is generated and is not committed.

## Audit

Each web call and each MCP call inserts a row in `audit_events` with the time, team, tool or route, query, and outcome. Web rows also store the email. Rows do not store the JWT, the API key, or section text.

## Stop

From the repository root:

```bash
docker compose down
```

Add `-v` only when you also want to delete the Postgres data (`chatbot_ai_postgres_data`) and the downloaded model cache (`chatbot_ai_hf_cache`).
