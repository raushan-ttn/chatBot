import os
import re

from src.embed import use_hash_backend

DEFAULT_MIN_VECTOR = 0.62
DEFAULT_MIN_RERANK = 0.45

GENERIC_QUESTION_TERMS = frozenset(
    {
        "what",
        "when",
        "where",
        "who",
        "why",
        "how",
        "which",
        "the",
        "and",
        "for",
        "are",
        "our",
        "your",
        "company",
        "companies",
        "employee",
        "employees",
        "policy",
        "policies",
        "office",
        "about",
        "does",
        "can",
        "could",
        "should",
        "would",
        "from",
        "with",
        "this",
        "that",
        "have",
        "has",
        "tell",
        "explain",
        "quickly",
        "must",
        "need",
        "within",
        "many",
        "much",
        "working",
        "work",
        "days",
        "day",
        "week",
        "weeks",
        "completed",
        "complete",
        "many",
        "long",
        "employees",
        "employee",
        "get",
        "gets",
    }
)

ANNUAL_LEAVE_ENTITLEMENT = re.compile(
    r"\d+\s+days\s+of\s+(?:paid\s+)?annual\s+leave|"
    r"(?:paid\s+)?annual\s+leave[^\d\n]{0,60}\d+\s+days|"
    r"\d+\s+days[^\d\n]{0,60}(?:paid\s+)?annual\s+leave",
    re.IGNORECASE,
)

MIN_TERM_COVERAGE = 0.5


def _float_env(name: str, default: float) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def min_vector_score() -> float:
    return _float_env("MIN_VECTOR_SCORE", DEFAULT_MIN_VECTOR)


def min_rerank_score() -> float:
    return _float_env("MIN_RERANK_SCORE", DEFAULT_MIN_RERANK)


def question_terms(question: str) -> list[str]:
    words = re.findall(r"[a-z][a-z0-9'-]{2,}", (question or "").lower())
    return [word.strip("'") for word in words if word not in GENERIC_QUESTION_TERMS]


def _term_in_text(term: str, text: str) -> bool:
    if term in text:
        return True
    if term.endswith("s") and len(term) > 3 and term[:-1] in text:
        return True
    if f"{term}s" in text:
        return True
    if term.endswith("ed") and len(term) > 4:
        if term[:-1] in text or term[:-2] in text:
            return True
    if term.endswith("ing") and len(term) > 5 and term[:-3] in text:
        return True
    return False


def passage_text(passage: dict) -> str:
    title = str(passage.get("section_title") or "")
    body = str(passage.get("body") or "")
    return f"{title}\n{body}".lower()


def term_coverage(question: str, passage: dict) -> float:
    terms = question_terms(question)
    if not terms:
        return 1.0
    blob = passage_text(passage)
    hits = sum(1 for term in terms if _term_in_text(term, blob))
    return hits / len(terms)


def question_grounded(question: str, passage: dict) -> bool:
    terms = question_terms(question)
    if not terms:
        return True
    coverage = term_coverage(question, passage)
    if coverage < MIN_TERM_COVERAGE:
        return False
    return True


def best_passage(question: str, passages: list[dict]) -> dict | None:
    ranked: list[tuple[float, dict]] = []
    for passage in passages:
        if not passage_is_relevant(passage, question):
            continue
        coverage = term_coverage(question, passage)
        vector = float(passage.get("vector_score") or 0)
        rerank = float(passage.get("rerank_score") or 0)
        score = coverage * 3 + rerank + vector * 0.25
        ranked.append((score, passage))
    if not ranked:
        return None
    ranked.sort(key=lambda item: item[0], reverse=True)
    return ranked[0][1]


def answer_snippet(question: str, body: str) -> str:
    text = (body or "").strip()
    if not text:
        return ""
    terms = question_terms(question)
    if not terms:
        return text

    chunks = re.split(r"\n(?=###\s)", text)
    if len(chunks) <= 1:
        chunks = re.split(r"\n\n+", text)

    required_hits = 1 if len(terms) == 1 else max(2, int(len(terms) * MIN_TERM_COVERAGE + 0.5))

    def chunk_hits(lower: str) -> int:
        return sum(1 for term in terms if _term_in_text(term, lower))

    matched = []
    for chunk in chunks:
        piece = chunk.strip()
        if not piece:
            continue
        if chunk_hits(piece.lower()) >= required_hits:
            matched.append(piece)

    if matched:
        return "\n\n".join(matched).strip()

    sentences = re.split(r"(?<=[.!?])\s+", text)
    sent_matched = [
        sentence.strip()
        for sentence in sentences
        if sentence.strip() and chunk_hits(sentence.lower()) >= required_hits
    ]
    return " ".join(sent_matched).strip()


def asks_leave_entitlement(question: str) -> bool:
    lower = (question or "").lower()
    terms = set(question_terms(question))
    if "leave" not in terms and "leave" not in lower:
        return False
    if "annual" in terms or "annual" in lower:
        return True
    if any(word in lower for word in ("parental leave", "sick leave", "paid leave")):
        return True
    return bool(re.search(r"\bhow many\b", lower) and "leave" in lower)


def snippet_answers_question(question: str, text: str) -> bool:
    content = (text or "").strip()
    if not content:
        return False
    lower_question = (question or "").lower()
    if asks_leave_entitlement(question):
        return ANNUAL_LEAVE_ENTITLEMENT.search(content) is not None or (
            "parental" in lower_question
            and re.search(r"\d+\s+weeks", content, re.IGNORECASE)
            and "parental" in content.lower()
        ) or (
            "sick" in lower_question
            and re.search(r"\d+\s+days", content, re.IGNORECASE)
            and "sick" in content.lower()
        )
    if re.search(r"\bhow many\b|\bhow much\b", lower_question):
        return re.search(r"\d", content) is not None
    return True


def passage_is_relevant(passage: dict | None, question: str | None = None) -> bool:
    if not passage:
        return False
    vector = float(passage.get("vector_score") or 0)
    if vector < min_vector_score():
        return False
    if use_hash_backend():
        if question and not question_grounded(question, passage):
            return False
        return True
    rerank = float(passage.get("rerank_score") or 0)
    if rerank < min_rerank_score():
        return False
    if question and not question_grounded(question, passage):
        return False
    return True


def filter_relevant(passages: list[dict], question: str | None = None) -> list[dict]:
    return [item for item in passages if passage_is_relevant(item, question)]


def has_relevant_match(passages: list[dict], question: str | None = None) -> bool:
    return bool(filter_relevant(passages, question))