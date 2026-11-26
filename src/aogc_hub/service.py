"""统一应用门面，Web、CLI 与评测共享同一套业务路径。"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path

from .agents import AgentTeam
from .config import Settings
from .knowledge import KnowledgeService
from .memory import MemoryService
from .models import Answer
from .storage import Store


class Workbench:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = (settings or Settings.from_env()).prepare()
        self.store = Store(self.settings.database)
        self.knowledge = KnowledgeService(self.store, self.settings)
        self.memory = MemoryService(self.store)
        self.team = AgentTeam(
            self.knowledge, self.memory, self.store, self.settings.session_turns
        )

    def ask(self, question: str, session_id: str | None = None) -> Answer:
        question = question.strip()
        if len(question) < 2:
            raise ValueError("问题至少需要两个字符")
        session_id = self.store.ensure_session(question, session_id)
        remembered = self.memory.explicit_request(question)
        if remembered:
            self.memory.remember(remembered)
        self.store.add_message(session_id, "user", question)
        result = self.team.run(question, session_id, remembered)
        self.store.add_message(session_id, "assistant", result.answer)
        self.store.save_run(
            session_id, question, result.answer,
            [asdict(item) for item in result.citations],
            [asdict(item) for item in result.steps],
            asdict(result.review),
        )
        return result

    def ingest_file(self, path: Path, title: str | None = None) -> dict:
        document = self.knowledge.ingest(
            title or path.stem, path.read_text(encoding="utf-8"), str(path)
        )
        return asdict(document)

    def health(self) -> dict:
        return {
            "status": "ok",
            "project": "知屿",
            "owner": "敖广川",
            "database": "ready",
            "mode": "local_grounded",
        }
