from fastapi.testclient import TestClient

from aogc_hub.api import create_app
from aogc_hub.config import Settings


def test_web_api_complete_flow(settings: Settings):
    with TestClient(create_app(settings)) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["owner"] == "敖广川"
        assert health.headers["x-frame-options"] == "DENY"

        created = client.post("/api/documents", json={
            "title": "工作台说明",
            "source": "敖广川接口测试",
            "content": "工作台通过混合检索寻找证据，审核员负责检查回答的引用覆盖。",
        })
        assert created.status_code == 201
        document_id = created.json()["id"]

        answer = client.post("/api/ask", json={"question": "审核员负责什么？"})
        assert answer.status_code == 200
        assert answer.json()["review"]["status"] == "passed"
        assert answer.json()["citations"]

        memory = client.post("/api/memories", json={"content": "偏好直接结论", "kind": "preference"})
        assert memory.status_code == 201
        assert client.get("/api/memories").json()[0]["content"] == "偏好直接结论"

        page = client.get("/")
        assert page.status_code == 200
        assert "敖广川" in page.text
        assert client.delete(f"/api/documents/{document_id}").status_code == 204
