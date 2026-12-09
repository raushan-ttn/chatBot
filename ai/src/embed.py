import hashlib
import math
import os
import struct

DIM = 384
_model = None
_reranker = None


def _hash_embed(text: str) -> list[float]:
    seed = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    block = seed
    while len(values) < DIM:
        block = hashlib.sha256(block).digest()
        for index in range(0, len(block) - 3, 4):
            number = struct.unpack(">I", block[index : index + 4])[0] / 2**32
            values.append(number * 2 - 1)
    norm = math.sqrt(sum(value * value for value in values[:DIM])) or 1.0
    return [value / norm for value in values[:DIM]]


def use_hash_backend() -> bool:
    return os.environ.get("EMBED_BACKEND", "").strip().lower() == "hash"


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    if use_hash_backend():
        return [_hash_embed(text) for text in texts]
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer("BAAI/bge-small-en-v1.5")
    vectors = _model.encode(texts, normalize_embeddings=True)
    return [vector.tolist() for vector in vectors]


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]


def _sigmoid(value: float) -> float:
    if value >= 0:
        z = math.exp(-value)
        return 1 / (1 + z)
    z = math.exp(value)
    return z / (1 + z)


def rerank(query: str, passages: list[dict]) -> list[dict]:
    if not passages:
        return []
    ranked = [dict(item) for item in passages]
    if use_hash_backend():
        for index, item in enumerate(ranked):
            item["rerank_score"] = max(0.0, 1.0 - index * 0.05)
        return ranked
    global _reranker
    if _reranker is None:
        from sentence_transformers import CrossEncoder

        _reranker = CrossEncoder("BAAI/bge-reranker-base")
    pairs = [(query, item.get("rerank_text") or item.get("body") or "") for item in ranked]
    scores = _reranker.predict(pairs)
    for item, score in zip(ranked, scores):
        item["rerank_score"] = _sigmoid(float(score))
    ranked.sort(key=lambda item: item["rerank_score"], reverse=True)
    return ranked
