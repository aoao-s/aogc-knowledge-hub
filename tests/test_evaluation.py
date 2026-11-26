from aogc_hub.evaluation import EvaluationService
from aogc_hub.service import Workbench


def test_evaluation_reports_reproducible_metrics(populated: Workbench):
    report = EvaluationService(populated).run([
        {
            "question": "知屿如何融合检索？",
            "expected_document": "知屿检索说明",
            "expected_keywords": ["BM25", "排名"],
        },
        {
            "question": "长期记忆怎样写入？",
            "expected_document": "知屿记忆说明",
            "expected_keywords": ["记住"],
        },
    ])
    assert report["owner"] == "敖广川"
    assert report["cases"] == 2
    assert report["metrics"]["retrieval_hit_rate"] == 1.0
    assert report["metrics"]["mrr"] == 1.0
    assert report["metrics"]["citation_coverage"] == 1.0
    assert len(report["details"]) == 2
