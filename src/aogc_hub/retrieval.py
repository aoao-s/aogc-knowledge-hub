"""BM25 与特征哈希向量的倒数排名融合检索。"""

from __future__ import annotations

import math
from collections import Counter

from .models import Citation, ChunkRecord
from .storage import Store
from .text import hashed_vector, tokenize


def cosine(left: dict[str, float], right: dict[str, float]) -> float:
    if not left or not right:
        return 0.0
    if len(left) > len(right):
        left, right = right, left
    return sum(value * right.get(index, 0.0) for index, value in left.items())


class HybridRetriever:
    """小数据规模下优先透明、可测试与零外部服务。"""

    def __init__(self, store: Store, candidate_limit: int = 12) -> None:
        self.store = store
        self.candidate_limit = candidate_limit

    def search(self, query: str, top_k: int = 4) -> list[Citation]:
        records = self.store.list_chunks()
        if not records or not query.strip():
            return []
        chunks = [
            ChunkRecord(
                id=row["id"], document_id=row["document_id"],
                document_title=row["document_title"], source=row["source"],
                ordinal=row["ordinal"], text=row["text"]
            )
            for row, _ in records
        ]
        lexical = self._bm25(query, [row["text"] for row, _ in records])
        query_vector = hashed_vector(query)
        semantic = [cosine(query_vector, vector) for _, vector in records]

        lexical_rank = sorted(range(len(chunks)), key=lambda i: lexical[i], reverse=True)
        semantic_rank = sorted(range(len(chunks)), key=lambda i: semantic[i], reverse=True)
        fused = [0.0] * len(chunks)
        for weight, ranking in ((1.0, lexical_rank), (0.85, semantic_rank)):
            for rank, index in enumerate(ranking[: self.candidate_limit], start=1):
                if ranking is lexical_rank and lexical[index] <= 0:
                    continue
                if ranking is semantic_rank and semantic[index] <= 0:
                    continue
                fused[index] += weight / (60 + rank)

        winners = sorted(range(len(chunks)), key=lambda i: fused[i], reverse=True)
        citations: list[Citation] = []
        for index in winners:
            if fused[index] <= 0:
                continue
            chunk = chunks[index]
            citations.append(
                Citation(
                    chunk_id=chunk.id, document_id=chunk.document_id,
                    title=chunk.document_title, source=chunk.source,
                    ordinal=chunk.ordinal, text=chunk.text, score=round(fused[index], 8)
                )
            )
            if len(citations) >= top_k:
                break
        return citations

    @staticmethod
    def _bm25(query: str, documents: list[str]) -> list[float]:
        tokenized = [tokenize(document) for document in documents]
        query_terms = tokenize(query)
        if not query_terms:
            return [0.0] * len(documents)
        count = len(documents)
        average_length = sum(len(document) for document in tokenized) / max(count, 1)
        average_length = average_length or 1.0
        document_frequency: Counter[str] = Counter()
        for document in tokenized:
            document_frequency.update(set(document))
        scores: list[float] = []
        for document in tokenized:
            frequencies = Counter(document)
            length = len(document)
            score = 0.0
            for term in query_terms:
                frequency = frequencies[term]
                if frequency == 0:
                    continue
                df = document_frequency[term]
                inverse_frequency = math.log(1 + (count - df + 0.5) / (df + 0.5))
                denominator = frequency + 1.5 * (1 - 0.75 + 0.75 * length / average_length)
                score += inverse_frequency * frequency * 2.5 / denominator
            scores.append(score)
        return scores
