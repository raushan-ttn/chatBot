import json
import os
import re
from typing import Literal, TypedDict

from langgraph.graph import END, StateGraph

from src.access import filter_citations, team_is_known
from src.relevance import answer_snippet, best_passage, has_relevant_match, snippet_answers_question
from src.retrieve import search

I_DONT_KNOW = "I don't know"


class AgentState(TypedDict):
    question: str
    team: str
    query: str
    rewritten: bool
    passages: list
    answer: str
    citations: list
    refused: bool


def next_step(
    passages: list,
    rewritten: bool,
    question: str = "",
) -> Literal["answer", "rewrite", "refuse"]:
    if has_relevant_match(passages, question):
        return "answer"
    if not rewritten:
        return "rewrite"
    return "refuse"


def _citations(passages: list) -> list[dict]:
    cited = []
    for passage in passages:
        cited.append(
            {
                "doc_id": passage["doc_id"],
                "title": passage["title"],
                "section_id": passage["section_id"],
                "section_title": passage["section_title"],
                "version": passage["version"],
                "updated_at": passage["updated_at"],
            }
        )
    return cited


def _model_name() -> str:
    return os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-5")


def _llm():
    from langchain_anthropic import ChatAnthropic

    return ChatAnthropic(model=_model_name(), temperature=0)


def rewrite_query(question: str, query: str) -> str:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return question.strip()
    message = _llm().invoke(
        "Rewrite this employee question into one short search query for company policy documents. "
        "Return only the query.\n\n"
        f"Question: {question}\nCurrent query: {query}"
    )
    text = str(message.content).strip()
    return text or question.strip()


def _extractive(passages: list, question: str) -> dict:
    if not has_relevant_match(passages, question):
        return {"answer": I_DONT_KNOW, "citations": [], "refused": True}
    passage = best_passage(question, passages)
    if passage is None:
        return {"answer": I_DONT_KNOW, "citations": [], "refused": True}
    snippet = answer_snippet(question, passage.get("body") or "")
    if not snippet or not snippet_answers_question(question, snippet):
        return {"answer": I_DONT_KNOW, "citations": [], "refused": True}
    return {
        "answer": snippet,
        "citations": _citations([passage]),
        "refused": False,
    }


def compose_answer(question: str, passages: list) -> dict:
    if not has_relevant_match(passages, question):
        return {"answer": I_DONT_KNOW, "citations": [], "refused": True}
    citations = _citations(passages)
    if not citations:
        return {"answer": I_DONT_KNOW, "citations": [], "refused": True}
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return _extractive(passages, question)
    packed = []
    for index, passage in enumerate(passages):
        packed.append(
            f"[{index}] {passage['title']} / {passage['section_title']} "
            f"(id {passage['doc_id']}#{passage['section_id']})\n{passage['body']}"
        )
    prompt = (
        "Answer the employee question using only the passages below. "
        "If they do not contain the answer, refuse. "
        "Reply with JSON only: "
        '{"answer": string, "citation_indexes": number[], "refused": boolean}. '
        "When refused is true, answer must be exactly \"I don't know\" and citation_indexes must be []. "
        "When refused is false, citation_indexes must list the passages you used.\n\n"
        f"Question: {question}\n\nPassages:\n" + "\n\n".join(packed)
    )
    message = _llm().invoke(prompt)
    raw = str(message.content).strip()
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        return {"answer": I_DONT_KNOW, "citations": [], "refused": True}
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {"answer": I_DONT_KNOW, "citations": [], "refused": True}
    if payload.get("refused"):
        return {"answer": I_DONT_KNOW, "citations": [], "refused": True}
    indexes = payload.get("citation_indexes") or []
    chosen = []
    allowed = {item["section_id"]: item for item in citations}
    by_position = [item for item in passages if item["section_id"] in allowed]
    for index in indexes:
        if isinstance(index, int) and 0 <= index < len(by_position):
            item = by_position[index]
            citation = allowed.get(item["section_id"])
            if citation and citation not in chosen:
                chosen.append(citation)
    if not chosen:
        return {"answer": I_DONT_KNOW, "citations": [], "refused": True}
    answer = str(payload.get("answer") or "").strip()
    if not answer or answer == I_DONT_KNOW:
        return {"answer": I_DONT_KNOW, "citations": [], "refused": True}
    return {"answer": answer, "citations": chosen, "refused": False}


def retrieve(state: AgentState) -> dict:
    return {
        "passages": search(
            state["query"],
            state["team"],
            grounding_question=state["question"],
        )
    }


def rewrite(state: AgentState) -> dict:
    return {"query": rewrite_query(state["question"], state["query"]), "rewritten": True}


def answer(state: AgentState) -> dict:
    return compose_answer(state["question"], state["passages"])


def refuse(_state: AgentState) -> dict:
    return {"answer": I_DONT_KNOW, "citations": [], "refused": True}


def route(state: AgentState) -> Literal["answer", "rewrite", "refuse"]:
    return next_step(state["passages"], state["rewritten"], state["question"])


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("retrieve_passages", retrieve)
    graph.add_node("rewrite_query", rewrite)
    graph.add_node("compose_answer", answer)
    graph.add_node("refuse_answer", refuse)
    graph.set_entry_point("retrieve_passages")
    graph.add_conditional_edges(
        "retrieve_passages",
        route,
        {"answer": "compose_answer", "rewrite": "rewrite_query", "refuse": "refuse_answer"},
    )
    graph.add_edge("rewrite_query", "retrieve_passages")
    graph.add_edge("compose_answer", END)
    graph.add_edge("refuse_answer", END)
    return graph.compile()


_graph = None


def _refused_response() -> dict:
    return {"answer": I_DONT_KNOW, "citations": [], "refused": True}


def answer_question(question: str, team: str) -> dict:
    if not team_is_known(team):
        return _refused_response()
    global _graph
    if _graph is None:
        _graph = build_graph()
    result = _graph.invoke(
        {
            "question": question,
            "team": team,
            "query": question,
            "rewritten": False,
            "passages": [],
            "answer": "",
            "citations": [],
            "refused": True,
        }
    )
    if result.get("refused"):
        return _refused_response()
    citations = filter_citations(team, result.get("citations") or [])
    if not citations:
        return _refused_response()
    answer = str(result.get("answer") or "").strip()
    if not answer or answer == I_DONT_KNOW:
        return _refused_response()
    if not snippet_answers_question(question, answer):
        return _refused_response()
    return {"answer": answer, "citations": citations, "refused": False}
