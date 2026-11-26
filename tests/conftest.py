from pathlib import Path

import pytest

from aogc_hub.config import Settings
from aogc_hub.service import Workbench


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        chunk_size=160,
        chunk_overlap=24,
        retrieval_candidates=12,
        default_top_k=3,
        session_turns=6,
    )


@pytest.fixture
def workbench(settings: Settings) -> Workbench:
    return Workbench(settings)


@pytest.fixture
def populated(workbench: Workbench) -> Workbench:
    workbench.knowledge.ingest(
        "知屿检索说明",
        "知屿使用 BM25 计算词项相关度，同时计算本地特征向量。随后通过倒数排名融合统一排序，回答附带原文引用。",
        "敖广川测试资料",
    )
    workbench.knowledge.ingest(
        "知屿记忆说明",
        "长期记忆只保存用户明确要求记住的内容。短期记忆用于衔接最近会话，所有长期记忆都可以删除。",
        "敖广川测试资料",
    )
    return workbench
