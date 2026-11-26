"""跨模块共享的数据模型，避免各功能私自定义重复结构。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class DocumentRecord:
    id: int
    title: str
    source: str
    content: str
    created_at: str
    chunks: int = 0


@dataclass(slots=True)
class ChunkRecord:
    id: int
    document_id: int
    document_title: str
    source: str
    ordinal: int
    text: str


@dataclass(slots=True)
class Citation:
    chunk_id: int
    document_id: int
    title: str
    source: str
    ordinal: int
    text: str
    score: float


@dataclass(slots=True)
class StepTrace:
    role: str
    action: str
    detail: str
    status: str = "completed"
    duration_ms: float = 0.0


@dataclass(slots=True)
class ReviewReport:
    status: str
    citation_coverage: float
    notes: list[str] = field(default_factory=list)


@dataclass(slots=True)
class Answer:
    session_id: str
    question: str
    answer: str
    citations: list[Citation]
    steps: list[StepTrace]
    review: ReviewReport


@dataclass(slots=True)
class MemoryRecord:
    id: int
    content: str
    kind: str
    created_at: str


@dataclass(slots=True)
class MessageRecord:
    session_id: str
    role: str
    content: str
    created_at: str
