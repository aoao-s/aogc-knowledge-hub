"""知识库应用服务：导入、索引、检索与文档治理。"""

from __future__ import annotations

from .config import Settings
from .models import Citation, DocumentRecord
from .retrieval import HybridRetriever
from .storage import Store
from .text import chunk_text, hashed_vector, normalize_text


class KnowledgeService:
    def __init__(self, store: Store, settings: Settings) -> None:
        self.store = store
        self.settings = settings
        self.retriever = HybridRetriever(store, settings.retrieval_candidates)

    def ingest(self, title: str, content: str, source: str = "手动录入") -> DocumentRecord:
        title = title.strip()
        source = source.strip() or "手动录入"
        content = normalize_text(content)
        if not title:
            raise ValueError("文档标题不能为空")
        if not content:
            raise ValueError("文档内容不能为空")
        pieces = chunk_text(content, self.settings.chunk_size, self.settings.chunk_overlap)
        payload = [
            (ordinal, piece, hashed_vector(piece))
            for ordinal, piece in enumerate(pieces, start=1)
        ]
        document_id = self.store.add_document(title, source, content, payload)
        document = self.store.get_document(document_id)
        if document is None:
            raise RuntimeError("文档写入后无法读取")
        document.chunks = len(payload)
        return document

    def search(self, query: str, top_k: int | None = None) -> list[Citation]:
        return self.retriever.search(query, top_k or self.settings.default_top_k)

    def list(self) -> list[DocumentRecord]:
        return self.store.list_documents()

    def remove(self, document_id: int) -> bool:
        return self.store.delete_document(document_id)
