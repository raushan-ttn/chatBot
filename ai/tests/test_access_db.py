import os
from pathlib import Path

import pytest

from src.ingest import parse_document, upsert_documents
from src.retrieve import get_section, list_sources, not_found, search

pytestmark = pytest.mark.skipif(not os.environ.get("DATABASE_URL"), reason="DATABASE_URL is not set")

HR = """---
doc_id: hr-leave
title: Parental Leave
allowed_teams: [hr]
updated_at: 2026-03-01
version: "3"
---

## Eligibility

Staff with one year of service may take 16 weeks of parental leave.
"""

FINANCE = """---
doc_id: expense-guideline
title: Expense Guideline
allowed_teams: [finance]
updated_at: 2026-02-01
version: "2"
---

## Approval limit

Managers may approve expenses up to 500 dollars. Amounts above that need finance.
"""

PUBLIC = """---
doc_id: handbook
title: Employee Handbook
allowed_teams: [general, hr, finance]
updated_at: 2026-01-15
version: "1.2"
---

## Remote work

Employees may work from home up to three days each week.
"""


@pytest.fixture(scope="module", autouse=True)
def loaded_docs(tmp_path_factory):
    os.environ["EMBED_BACKEND"] = "hash"
    folder = tmp_path_factory.mktemp("docs")
    for name, text in (("hr.md", HR), ("finance.md", FINANCE), ("handbook.md", PUBLIC)):
        Path(folder, name).write_text(text, encoding="utf-8")
    parsed = [parse_document(path.read_text(encoding="utf-8"), path.name) for path in sorted(folder.glob("*.md"))]
    upsert_documents(parsed)


def test_finance_search_excludes_hr_text():
    rows = search("What is the parental leave policy?", "finance")
    assert rows
    assert all(row["doc_id"] != "hr-leave" for row in rows)
    blob = " ".join(row["body"] for row in rows)
    assert "parental leave" not in blob.lower()


def test_hr_can_read_leave_section():
    found = get_section("hr-leave", "eligibility", "hr")
    assert found["title"] == "Parental Leave"
    assert "16 weeks" in found["body"]


def test_finance_and_missing_section_match():
    forbidden = get_section("hr-leave", "eligibility", "finance")
    missing = get_section("hr-leave", "does-not-exist", "hr")
    unknown_team = get_section("hr-leave", "eligibility", "intern")
    assert forbidden == missing == unknown_team == not_found()


def test_general_sources_omit_restricted_titles():
    titles = {item["title"] for item in list_sources("general")}
    assert "Employee Handbook" in titles
    assert "Parental Leave" not in titles
    assert "Expense Guideline" not in titles


def test_cross_team_search_never_returns_other_team_docs():
    hr_rows = search("daily meal allowance 40 USD domestic travel", "hr")
    general_rows = search("Band A annual base salary 40000 to 60000", "general")
    finance_rows = search("16 weeks of parental leave eligibility", "finance")
    assert all(row["doc_id"] != "expense-guideline" for row in hr_rows)
    assert all(not str(row["doc_id"]).startswith("hr-") for row in general_rows)
    assert all(not str(row["doc_id"]).startswith("finance-") for row in general_rows)
    assert all(row["doc_id"] != "hr-leave" for row in finance_rows)
