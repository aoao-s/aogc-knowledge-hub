"""集中管理运行配置，所有配置均以敖广川个人标识命名。"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _integer(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是整数") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} 必须位于 {minimum} 到 {maximum} 之间")
    return value


@dataclass(frozen=True, slots=True)
class Settings:
    """知识工作台的不可变配置。"""

    data_dir: Path
    chunk_size: int = 520
    chunk_overlap: int = 80
    retrieval_candidates: int = 12
    default_top_k: int = 4
    session_turns: int = 6

    @property
    def database(self) -> Path:
        return self.data_dir / "knowledge.db"

    @property
    def static_dir(self) -> Path:
        return Path(__file__).resolve().parent / "static"

    @classmethod
    def from_env(cls) -> "Settings":
        default_dir = Path.cwd() / ".aogc_data"
        data_dir = Path(os.getenv("AOGC_DATA_DIR", str(default_dir))).expanduser().resolve()
        chunk_size = _integer("AOGC_CHUNK_SIZE", 520, 160, 2000)
        chunk_overlap = _integer("AOGC_CHUNK_OVERLAP", 80, 0, 800)
        if chunk_overlap >= chunk_size:
            raise ValueError("AOGC_CHUNK_OVERLAP 必须小于 AOGC_CHUNK_SIZE")
        return cls(
            data_dir=data_dir,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            retrieval_candidates=_integer("AOGC_RETRIEVAL_CANDIDATES", 12, 4, 100),
            default_top_k=_integer("AOGC_DEFAULT_TOP_K", 4, 1, 12),
            session_turns=_integer("AOGC_SESSION_TURNS", 6, 2, 30),
        )

    def prepare(self) -> "Settings":
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return self
