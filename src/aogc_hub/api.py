"""知屿 Web API；页面与命令行共享同一应用服务。"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .config import Settings
from .evaluation import EvaluationService
from .service import Workbench


class DocumentInput(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=500_000)
    source: str = Field(default="工作台录入", max_length=240)


class QuestionInput(BaseModel):
    question: str = Field(min_length=2, max_length=4_000)
    session_id: str | None = Field(default=None, max_length=80)


class MemoryInput(BaseModel):
    content: str = Field(min_length=2, max_length=1_000)
    kind: str = Field(default="preference", pattern="^(preference|fact|goal)$")


class EvaluationInput(BaseModel):
    cases: list[dict[str, Any]] = Field(min_length=1, max_length=100)


def create_app(settings: Settings | None = None) -> FastAPI:
    workbench = Workbench(settings)
    application = FastAPI(
        title="知屿 · 敖广川个人知识工作台",
        version=__version__,
        description="统一文档、混合检索、长期记忆、角色协作与离线评测。",
    )
    application.state.workbench = workbench

    @application.middleware("http")
    async def secure_headers(request, call_next):
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; "
            "script-src 'self'; connect-src 'self'; font-src 'self'; frame-ancestors 'none'"
        )
        return response

    @application.exception_handler(ValueError)
    async def invalid_value(_, error: ValueError):
        return JSONResponse(status_code=400, content={"detail": str(error)})

    @application.get("/api/health")
    def health() -> dict:
        return {**workbench.health(), "version": __version__}

    @application.get("/api/stats")
    def stats() -> dict:
        return workbench.store.stats()

    @application.get("/api/documents")
    def documents() -> list[dict]:
        return [
            {key: value for key, value in asdict(document).items() if key != "content"}
            for document in workbench.knowledge.list()
        ]

    @application.post("/api/documents", status_code=201)
    def create_document(payload: DocumentInput) -> dict:
        return asdict(workbench.knowledge.ingest(payload.title, payload.content, payload.source))

    @application.get("/api/documents/{document_id}")
    def document_detail(document_id: int) -> dict:
        document = workbench.store.get_document(document_id)
        if document is None:
            raise HTTPException(status_code=404, detail="文档不存在")
        return asdict(document)

    @application.delete("/api/documents/{document_id}", status_code=204)
    def delete_document(document_id: int) -> Response:
        if not workbench.knowledge.remove(document_id):
            raise HTTPException(status_code=404, detail="文档不存在")
        return Response(status_code=204)

    @application.post("/api/ask")
    def ask(payload: QuestionInput) -> dict:
        return asdict(workbench.ask(payload.question, payload.session_id))

    @application.get("/api/memories")
    def memories() -> list[dict]:
        return [asdict(memory) for memory in workbench.memory.list()]

    @application.post("/api/memories", status_code=201)
    def create_memory(payload: MemoryInput) -> dict:
        memory_id = workbench.memory.remember(payload.content, payload.kind)
        memory = next(item for item in workbench.memory.list() if item.id == memory_id)
        return asdict(memory)

    @application.delete("/api/memories/{memory_id}", status_code=204)
    def delete_memory(memory_id: int) -> Response:
        if not workbench.memory.remove(memory_id):
            raise HTTPException(status_code=404, detail="记忆不存在")
        return Response(status_code=204)

    @application.get("/api/sessions/{session_id}/messages")
    def session_messages(session_id: str) -> list[dict]:
        return [asdict(message) for message in workbench.store.recent_messages(session_id, 100)]

    @application.get("/api/runs")
    def runs(limit: int = 12) -> list[dict]:
        return workbench.store.list_runs(max(1, min(limit, 50)))

    @application.post("/api/evaluate")
    def evaluate(payload: EvaluationInput) -> dict:
        return EvaluationService(workbench).run(payload.cases)

    application.mount("/static", StaticFiles(directory=workbench.settings.static_dir), name="static")

    @application.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(workbench.settings.static_dir / "index.html")

    return application


app = create_app()
