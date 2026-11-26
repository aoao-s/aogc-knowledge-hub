from aogc_hub.service import Workbench


def test_ingest_and_hybrid_search(populated: Workbench):
    documents = populated.knowledge.list()
    assert len(documents) == 2
    citations = populated.knowledge.search("倒数排名如何融合")
    assert citations
    assert citations[0].title == "知屿检索说明"
    assert citations[0].text


def test_agent_answer_has_trace_and_valid_citations(populated: Workbench):
    result = populated.ask("知屿如何融合检索？")
    assert result.review.status == "passed"
    assert result.review.citation_coverage == 1.0
    assert [step.role for step in result.steps] == ["规划员", "检索员", "撰写员", "审核员"]
    assert result.citations
    assert "[1]" in result.answer
    assert populated.store.stats()["runs"] == 1


def test_composite_question_is_planned(populated: Workbench):
    result = populated.ask("如何融合检索；长期记忆如何写入")
    assert "2 个子任务" in result.steps[0].detail
    titles = {citation.title for citation in result.citations}
    assert "知屿检索说明" in titles
    assert "知屿记忆说明" in titles


def test_memory_requires_explicit_request(populated: Workbench):
    populated.ask("我偏好简洁回答")
    assert populated.memory.list() == []
    result = populated.ask("记住：我偏好简洁且带引用的回答")
    assert len(populated.memory.list()) == 1
    assert "已记住" in result.answer
    assert populated.memory.relevant("回答偏好")


def test_no_evidence_is_explicit(populated: Workbench):
    result = populated.ask("完全无关的天文问题")
    assert result.review.status == "insufficient_evidence"
    assert "没有足够证据" in result.answer


def test_document_deletion_removes_chunks(populated: Workbench):
    document_id = populated.knowledge.list()[0].id
    assert populated.knowledge.remove(document_id)
    assert len(populated.knowledge.list()) == 1
