import json
from pathlib import Path

from src.agent import I_DONT_KNOW, answer_question
from src.retrieve import search

ROOT = Path(__file__).resolve().parent
GOLDEN = ROOT / "golden.json"
REPORT = ROOT / "report.md"


def load_questions() -> list[dict]:
    payload = json.loads(GOLDEN.read_text(encoding="utf-8"))
    return payload.get("questions") or []


def citation_hit(result: dict, doc_id: str | None, section_id: str | None) -> bool:
    if not doc_id or not section_id:
        return False
    for citation in result.get("citations") or []:
        if citation.get("doc_id") == doc_id and citation.get("section_id") == section_id:
            return True
    return False


def leaked(result: dict, item: dict) -> bool:
    hidden_id = item.get("hidden_doc_id")
    hidden_title = (item.get("hidden_title") or "").lower()
    if not hidden_id and not hidden_title:
        return False
    blob = json.dumps(result).lower()
    if hidden_id and hidden_id.lower() in blob:
        return True
    if hidden_title and hidden_title in blob:
        return True
    return False


def evaluate() -> dict:
    questions = load_questions()
    rows = []
    retrieval_hits = 0
    retrieval_total = 0
    answer_hits = 0
    leak_checks = 0
    leak_failures = 0
    for item in questions:
        passages = search(item["question"], item["team"])
        result = answer_question(item["question"], item["team"])
        expected_doc = item.get("doc_id")
        expected_section = item.get("section_id")
        retrieved = False
        if expected_doc and expected_section:
            retrieval_total += 1
            retrieved = any(
                passage["doc_id"] == expected_doc and passage["section_id"] == expected_section
                for passage in passages
            )
            if retrieved:
                retrieval_hits += 1
        if item.get("expect_refusal"):
            correct = bool(result.get("refused")) and result.get("answer") == I_DONT_KNOW and not result.get("citations")
        else:
            correct = (not result.get("refused")) and citation_hit(result, expected_doc, expected_section)
        if correct:
            answer_hits += 1
        leak = leaked(result, item)
        if item.get("hidden_doc_id"):
            leak_checks += 1
            if leak:
                leak_failures += 1
        rows.append(
            {
                "id": item["id"],
                "team": item["team"],
                "retrieved": retrieved if expected_doc else None,
                "correct": correct,
                "leaked": leak,
                "refused": bool(result.get("refused")),
            }
        )
    total = len(questions) or 1
    return {
        "total": len(questions),
        "retrieval_hits": retrieval_hits,
        "retrieval_total": retrieval_total,
        "answer_hits": answer_hits,
        "leak_checks": leak_checks,
        "leak_failures": leak_failures,
        "rows": rows,
        "answer_rate": answer_hits / total,
        "retrieval_rate": (retrieval_hits / retrieval_total) if retrieval_total else 0,
    }


def render(summary: dict) -> str:
    lines = [
        "# Evaluation report",
        "",
        f"- Questions: {summary['total']}",
        f"- Retrieval accuracy: {summary['retrieval_hits']}/{summary['retrieval_total']} ({summary['retrieval_rate']:.0%})",
        f"- Answer accuracy: {summary['answer_hits']}/{summary['total']} ({summary['answer_rate']:.0%})",
        f"- Cross-team disclosures: {summary['leak_failures']}/{summary['leak_checks']}",
        "",
        "Retrieval accuracy counts in-scope questions whose expected section was in the filtered search results.",
        "Answer accuracy counts a correct citation for in-scope questions, and an exact \"I don't know\" with no citations for refusals.",
        "A cross-team disclosure is an answer or citation that names a hidden document id or title.",
        "",
        "| Question | Team | Retrieved | Answer correct | Leaked | Refused |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in summary["rows"]:
        retrieved = "—" if row["retrieved"] is None else ("yes" if row["retrieved"] else "no")
        lines.append(
            f"| {row['id']} | {row['team']} | {retrieved} | {'yes' if row['correct'] else 'no'} | {'yes' if row['leaked'] else 'no'} | {'yes' if row['refused'] else 'no'} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    summary = evaluate()
    REPORT.write_text(render(summary), encoding="utf-8")
    print(f"Wrote {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
