"""可审计的四角色协作流水线：规划、检索、撰写与审核。"""

from __future__ import annotations

import re
import time
from dataclasses import asdict

from .knowledge import KnowledgeService
from .memory import MemoryService
from .models import Answer, Citation, ReviewReport, StepTrace
from .storage import Store
from .text import best_excerpt

_SPLIT = re.compile(r"(?:\n+|[；;]|，?然后[，,]?|并且|同时)")
_PRONOUN = re.compile(r"(?:它|这个|那个|上述|前面|继续)")


class AgentTeam:
    """角色是明确职责边界，而不是互不共享状态的多个应用。"""

    def __init__(
        self,
        knowledge: KnowledgeService,
        memory: MemoryService,
        store: Store,
        session_turns: int = 6,
    ) -> None:
        self.knowledge = knowledge
        self.memory = memory
        self.store = store
        self.session_turns = session_turns

    def run(
        self,
        question: str,
        session_id: str,
        remembered: str | None = None,
    ) -> Answer:
        steps: list[StepTrace] = []
        history = self.store.recent_messages(session_id, self.session_turns * 2)

        started = time.perf_counter()
        contextual_question = self._with_history(question, history)
        subqueries = [part.strip() for part in _SPLIT.split(contextual_question) if part.strip()]
        subqueries = subqueries[:3] or [contextual_question]
        steps.append(self._trace(
            "规划员", "拆解研究任务",
            f"形成 {len(subqueries)} 个子任务：{' / '.join(subqueries)}", started
        ))

        started = time.perf_counter()
        evidence = self._research(subqueries)
        memories = self.memory.relevant(contextual_question)
        steps.append(self._trace(
            "检索员", "融合召回证据与记忆",
            f"获得 {len(evidence)} 条去重证据、{len(memories)} 条相关长期记忆", started
        ))

        started = time.perf_counter()
        answer = self._compose(question, evidence, memories, remembered)
        steps.append(self._trace(
            "撰写员", "生成有据回答",
            f"回答包含 {len(evidence)} 条可展开引用，原文摘录不做无据扩写", started
        ))

        started = time.perf_counter()
        review = self._review(answer, evidence)
        steps.append(self._trace(
            "审核员", "检查引用完整性",
            f"引用覆盖率 {review.citation_coverage:.0%}，状态 {review.status}", started,
            "completed" if review.status == "passed" else "warning"
        ))
        return Answer(session_id, question, answer, evidence, steps, review)

    def _with_history(self, question: str, history: list) -> str:
        if not history or not _PRONOUN.search(question):
            return question
        previous_users = [message.content for message in history if message.role == "user"]
        if not previous_users:
            return question
        return f"{previous_users[-1]}；追问：{question}"

    def _research(self, subqueries: list[str]) -> list[Citation]:
        by_chunk: dict[int, Citation] = {}
        for subquery in subqueries:
            for citation in self.knowledge.search(subquery, top_k=3):
                current = by_chunk.get(citation.chunk_id)
                if current is None or citation.score > current.score:
                    by_chunk[citation.chunk_id] = citation
        ranked = sorted(by_chunk.values(), key=lambda item: item.score, reverse=True)
        informative = [item for item in ranked if self._informative(item.text)]
        return informative[:4]

    @staticmethod
    def _informative(text: str) -> bool:
        """标题可以提供导航，但不能单独充当事实证据。"""
        body = "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith("#")
        ).strip()
        return len(body) >= 20

    @staticmethod
    def _compose(
        question: str,
        evidence: list[Citation],
        memories: list,
        remembered: str | None,
    ) -> str:
        sections: list[str] = []
        if evidence:
            lines = ["依据当前知识库，整理如下："]
            for index, citation in enumerate(evidence, start=1):
                excerpt = best_excerpt(citation.text, question)
                lines.append(f"{index}. {excerpt} [{index}]")
            sections.append("\n".join(lines))
        else:
            sections.append("当前知识库没有足够证据回答这个问题。请先导入相关资料，或换一个更具体的问题。")

        if memories:
            preference_text = "；".join(memory.content for memory in memories)
            sections.append(f"已结合你的长期偏好：{preference_text}。")
        if remembered:
            sections.append(f"已记住：{remembered}。")
        return "\n\n".join(sections)

    @staticmethod
    def _review(answer: str, evidence: list[Citation]) -> ReviewReport:
        factual_lines = [line for line in answer.splitlines() if re.match(r"^\d+\.\s", line)]
        if not factual_lines:
            return ReviewReport(
                status="insufficient_evidence", citation_coverage=0.0,
                notes=["没有生成无证据的事实性条目"]
            )
        cited = 0
        for line in factual_lines:
            match = re.search(r"\[(\d+)]$", line)
            if match and 1 <= int(match.group(1)) <= len(evidence):
                cited += 1
        coverage = cited / len(factual_lines)
        passed = coverage == 1.0
        return ReviewReport(
            status="passed" if passed else "needs_review",
            citation_coverage=round(coverage, 4),
            notes=["所有事实性条目均带有效证据编号"] if passed else ["存在缺少有效引用的条目"],
        )

    @staticmethod
    def _trace(role: str, action: str, detail: str, started: float, status: str = "completed") -> StepTrace:
        return StepTrace(
            role=role, action=action, detail=detail, status=status,
            duration_ms=round((time.perf_counter() - started) * 1000, 2)
        )

    @staticmethod
    def serialize(answer: Answer) -> dict:
        return asdict(answer)
