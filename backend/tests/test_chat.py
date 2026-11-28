import pytest


@pytest.fixture
def api(client):
    return client


def data_of(response):
    payload = response.json()
    assert payload["code"] == 0, payload
    return payload["data"]


def _math_subject(api):
    subjects = data_of(api.get("/api/v1/subjects"))["items"]
    return next(item for item in subjects if item["name"] == "数学")


def test_chat_session_flow(api):
    math = _math_subject(api)

    created = data_of(api.post("/api/v1/chat/sessions", json={"subjectId": math["id"]}))
    assert created["title"] == "新的对话"
    assert created["subjectId"] == math["id"]
    assert created["messageCount"] == 0
    assert created["preview"] == "还没有消息"

    sent = data_of(
        api.post(
            f"/api/v1/chat/sessions/{created['id']}/messages",
            json={"text": "今天复习什么？", "subjectId": math["id"]},
        )
    )
    assert sent["userMessage"]["role"] == "user"
    assert sent["userMessage"]["text"] == "今天复习什么？"
    assert sent["assistantMessage"]["role"] == "assistant"
    assert "数学" in sent["assistantMessage"]["text"]
    assert sent["assistantMessage"]["tools"][0]["label"] == "读取统计"
    assert sent["session"]["title"] == "今天复习什么？"
    assert sent["session"]["messageCount"] == 2

    detail = data_of(api.get(f"/api/v1/chat/sessions/{created['id']}"))
    assert [item["role"] for item in detail["messages"]] == ["user", "assistant"]
    assert detail["messages"][1]["tools"][0]["name"] == "get_stats"

    sessions = data_of(api.get("/api/v1/chat/sessions"))["items"]
    assert sessions[0]["id"] == created["id"]
    assert sessions[0]["preview"].startswith("（本地模拟）")

    renamed = data_of(
        api.patch(
            f"/api/v1/chat/sessions/{created['id']}",
            json={"title": "复习计划"},
        )
    )
    assert renamed["title"] == "复习计划"

    deleted = data_of(api.delete(f"/api/v1/chat/sessions/{created['id']}"))
    assert deleted["id"] == created["id"]

    missing = api.get(f"/api/v1/chat/sessions/{created['id']}")
    assert missing.status_code == 404
    assert missing.json()["code"] == 15001

    remaining = data_of(api.get("/api/v1/chat/sessions"))["items"]
    assert all(item["id"] != created["id"] for item in remaining)


def test_chat_rejects_empty_message(api):
    math = _math_subject(api)
    created = data_of(api.post("/api/v1/chat/sessions", json={"subjectId": math["id"]}))

    response = api.post(
        f"/api/v1/chat/sessions/{created['id']}/messages",
        json={"text": "   "},
    )
    assert response.status_code == 422
    assert response.json()["code"] == 42200


def test_chat_missing_session(api):
    response = api.post(
        "/api/v1/chat/sessions/999999/messages",
        json={"text": "你好"},
    )
    assert response.status_code == 404
    assert response.json()["code"] == 15001
