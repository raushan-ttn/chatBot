CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE api_keys (
  key_hash TEXT PRIMARY KEY,
  team TEXT NOT NULL CHECK (team IN ('general', 'hr', 'finance'))
);

CREATE TABLE documents (
  doc_id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  allowed_teams TEXT[] NOT NULL,
  version TEXT NOT NULL,
  updated_at DATE NOT NULL
);

CREATE TABLE sections (
  doc_id TEXT NOT NULL REFERENCES documents (doc_id) ON DELETE CASCADE,
  section_id TEXT NOT NULL,
  section_title TEXT NOT NULL,
  body TEXT NOT NULL,
  embedding vector(384) NOT NULL,
  PRIMARY KEY (doc_id, section_id)
);

CREATE INDEX sections_embedding_hnsw
  ON sections USING hnsw (embedding vector_cosine_ops);

CREATE TABLE audit_events (
  id BIGSERIAL PRIMARY KEY,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  email TEXT NOT NULL DEFAULT '',
  team TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL CHECK (source IN ('http', 'mcp')),
  name TEXT NOT NULL,
  query TEXT NOT NULL DEFAULT '',
  outcome TEXT NOT NULL
);
