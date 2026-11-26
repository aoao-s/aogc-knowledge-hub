"""离线可重复的检索、引用与回答覆盖评测。"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .service import Workbench


def load_cases(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    if path.suffix.lower() == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    payload = json.loads(text)
    if not isinstance(payload, list):
        raise ValueError("评测文件必须是 JSON 数组或 JSONL")
    return payload


class EvaluationService:
    def __init__(self, workbench: "Workbench") -> None:
        self.workbench = workbench

    def run(self, cases: list[dict[str, Any]]) -> dict[str, Any]:
        if not cases:
            raise ValueError("至少需要一个评测用例")
        details: list[dict[str, Any]] = []
        for case in cases:
            question = str(case.get("question", "")).strip()
            if not question:
                raise ValueError("每个评测用例都需要 question")
            expected_document = str(case.get("expected_document", "")).strip()
            keywords = [str(item) for item in case.get("expected_keywords", [])]
            started = time.perf_counter()
            result = self.workbench.ask(question)
            latency = (time.perf_counter() - started) * 1000

            rank = 0
            if expected_document:
                for index, citation in enumerate(result.citations, start=1):
                    if expected_document in citation.title or expected_document in citation.source:
                        rank = index
                        break
            hits = sum(1 for keyword in keywords if keyword.lower() in result.answer.lower())
            keyword_coverage = hits / len(keywords) if keywords else 1.0
            details.append({
                "question": question,
                "retrieval_hit": bool(rank) if expected_document else None,
                "reciprocal_rank": round(1 / rank, 4) if rank else 0.0,
                "citation_coverage": result.review.citation_coverage,
                "keyword_coverage": round(keyword_coverage, 4),
                "latency_ms": round(latency, 2),
                "answer": result.answer,
            })

        ranked = [item for item in details if item["retrieval_hit"] is not None]
        count = len(details)
        return {
            "owner": "敖广川",
            "cases": count,
            "metrics": {
                "retrieval_hit_rate": round(
                    sum(bool(item["retrieval_hit"]) for item in ranked) / len(ranked), 4
                ) if ranked else None,
                "mrr": round(
                    sum(item["reciprocal_rank"] for item in ranked) / len(ranked), 4
                ) if ranked else None,
                "citation_coverage": round(
                    sum(item["citation_coverage"] for item in details) / count, 4
                ),
                "keyword_coverage": round(
                    sum(item["keyword_coverage"] for item in details) / count, 4
                ),
                "average_latency_ms": round(
                    sum(item["latency_ms"] for item in details) / count, 2
                ),
            },
            "details": details,
        }
