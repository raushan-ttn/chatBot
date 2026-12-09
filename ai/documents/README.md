# Company documents

Place markdown files in this folder, then run ingest. This README is the only tracked file here. Policy files stay on your machine and are ignored by git.

Each file starts with front matter. A `##` heading with no `###` children is one chunk. When a chapter has `###` subsections, each subsection is its own chunk and the citation keeps the chapter title. Documents that share a `doc_id` keep only the latest `updated_at`. Lines that try to instruct the assistant are removed before indexing.

```markdown
---
doc_id: handbook
title: Employee Handbook
allowed_teams: [general, hr, finance]
updated_at: 2026-01-15
version: "1.2"
---

## Remote work

Employees may work from home up to three days each week.
```

`allowed_teams` is a list of `general`, `hr`, and `finance`.

- A company-wide document lists all three teams.
- An HR-only document lists `hr`.
- A finance-only document lists `finance`.

`doc_id` is stable across versions. Re-running ingest replaces sections for that `doc_id` when the file is the same version or newer. An older file with the same `doc_id` is ignored.

```bash
docker compose run --rm ai python -m src.ingest
```

If this folder has no markdown files besides this README, ingest exits without writing rows.
