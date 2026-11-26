"""会话短期记忆与用户显式授权的长期记忆。"""

from __future__ import annotations

import re

from .models import MemoryRecord
from .storage import Store
from .text import tokenize

_PREFIX = re.compile(r"^(?:请)?记住\s*[：:，,]?\s*")


class MemoryService:
    def __init__(self, store: Store) -> None:
        self.store = store

    @staticmethod
    def explicit_request(text: str) -> str | None:
        """只有明确说“记住”时才自动写入，避免把闲聊误存为偏好。"""
        content = _PREFIX.sub("", text.strip(), count=1).strip()
        return content if content != text.strip() and len(content) >= 2 else None

    def remember(self, content: str, kind: str = "preference") -> int:
        content = content.strip()
        if len(content) < 2:
            raise ValueError("记忆内容至少需要两个字符")
        return self.store.add_memory(content, kind)

    def list(self) -> list[MemoryRecord]:
        return self.store.list_memories()

    def remove(self, memory_id: int) -> bool:
        return self.store.delete_memory(memory_id)

    def relevant(self, query: str, limit: int = 3) -> list[MemoryRecord]:
        query_terms = set(tokenize(query))
        if not query_terms:
            return []
        ranked: list[tuple[float, MemoryRecord]] = []
        for memory in self.store.list_memories():
            memory_terms = set(tokenize(memory.content))
            overlap = len(query_terms & memory_terms)
            if overlap == 0:
                continue
            union = len(query_terms | memory_terms) or 1
            score = overlap / union
            ranked.append((score, memory))
        ranked.sort(key=lambda item: item[0], reverse=True)
        return [memory for _, memory in ranked[:limit]]
