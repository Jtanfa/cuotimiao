import json
import os

import pytest

from app.core.config import Settings
from app.services import chat as chat_service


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


CREATE_DRAFT = {
    "subjectName": "数学",
    "chapterName": "导数",
    "topic": "导数定义",
    "stem": "求函数 f(x)=x² 在 x=1 处的导数。",
    "type": "short",
    "myAnswer": "1",
    "correctAnswer": "2",
    "analysis": "f'(x)=2x，所以 f'(1)=2。",
}


def _fake_completion(_settings, messages, tools):
    has_tool_result = any(item.get("role") == "tool" for item in messages)
    if tools and not has_tool_result:
        return {
            "content": "我整理好了，先请你确认一下。",
            "tool_calls": [
                {
                    "id": "call_create_1",
                    "type": "function",
                    "function": {
                        "name": "create_mistake",
                        "arguments": json.dumps(CREATE_DRAFT, ensure_ascii=False),
                    },
                }
            ],
        }
    return {"content": "已经录入错题本啦，可以去错题本查看。", "tool_calls": []}


@pytest.fixture
def fake_agent(monkeypatch):
    settings = Settings(
        chat_provider="deepseek",
        deepseek_api_key="test-key",
        chat_checkpoint_path=os.environ["CHAT_CHECKPOINT_PATH"],
    )
    monkeypatch.setattr(chat_service, "get_settings", lambda: settings)
    monkeypatch.setattr(chat_service, "_chat_completion", _fake_completion)
    return settings


def _math_total(api, subject_id):
    return data_of(
        api.get("/api/v1/mistakes", params={"subjectId": subject_id, "status": "all"})
    )["total"]


def test_create_mistake_needs_human_confirmation(api, fake_agent):
    math = _math_subject(api)
    before = _math_total(api, math["id"])
    session = data_of(api.post("/api/v1/chat/sessions", json={"subjectId": math["id"]}))

    sent = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/messages",
            json={"text": "帮我录入一道导数题", "subjectId": math["id"]},
        )
    )
    pending = sent["assistantMessage"]["pendingAction"]
    assert pending["status"] == "pending"
    assert pending["draft"]["stem"] == CREATE_DRAFT["stem"]
    assert pending["draft"]["chapter"] == "导数"
    assert _math_total(api, math["id"]) == before

    resumed = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/resume",
            json={"approved": True},
        )
    )
    assert "已经录入" in resumed["assistantMessage"]["text"]
    assert resumed["assistantMessage"]["cards"]
    created_id = resumed["assistantMessage"]["cards"][0]["id"]
    assert resumed["assistantMessage"]["cards"][0]["topic"] == "导数定义"
    assert _math_total(api, math["id"]) == before + 1

    detail = data_of(api.get(f"/api/v1/chat/sessions/{session['id']}"))
    pending_messages = [item for item in detail["messages"] if item["pendingAction"]]
    assert pending_messages[0]["pendingAction"]["status"] == "approved"

    mistakes = data_of(
        api.get("/api/v1/mistakes", params={"subjectId": math["id"], "status": "active"})
    )["items"]
    assert any(item["id"] == created_id and item["topic"] == "导数定义" for item in mistakes)


def test_cancel_pending_mistake(api, fake_agent):
    math = _math_subject(api)
    before = _math_total(api, math["id"])
    session = data_of(api.post("/api/v1/chat/sessions", json={"subjectId": math["id"]}))

    data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/messages",
            json={"text": "帮我录入一道导数题", "subjectId": math["id"]},
        )
    )
    resumed = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/resume",
            json={"approved": False},
        )
    )
    assert "已经录入" in resumed["assistantMessage"]["text"]
    assert _math_total(api, math["id"]) == before

    detail = data_of(api.get(f"/api/v1/chat/sessions/{session['id']}"))
    pending_messages = [item for item in detail["messages"] if item["pendingAction"]]
    assert pending_messages[0]["pendingAction"]["status"] == "canceled"


def test_resume_without_pending_action(api):
    math = _math_subject(api)
    session = data_of(api.post("/api/v1/chat/sessions", json={"subjectId": math["id"]}))
    response = api.post(
        f"/api/v1/chat/sessions/{session['id']}/resume",
        json={"approved": True},
    )
    assert response.status_code == 409
    assert response.json()["code"] == 15006


@pytest.mark.parametrize("missing", ["subjectName", "chapterName"])
def test_create_mistake_requires_subject_and_chapter(api, monkeypatch, missing):
    settings = Settings(
        chat_provider="deepseek",
        deepseek_api_key="test-key",
        chat_checkpoint_path=os.environ["CHAT_CHECKPOINT_PATH"],
    )
    monkeypatch.setattr(chat_service, "get_settings", lambda: settings)

    draft = {key: value for key, value in CREATE_DRAFT.items() if key != missing}
    label = "科目" if missing == "subjectName" else "章节"

    def completion(_settings, messages, tools):
        has_tool_result = any(item.get("role") == "tool" for item in messages)
        if tools and not has_tool_result:
            return {
                "content": "",
                "tool_calls": [
                    {
                        "id": f"call_missing_{missing}",
                        "type": "function",
                        "function": {
                            "name": "create_mistake",
                            "arguments": json.dumps(draft, ensure_ascii=False),
                        },
                    }
                ],
            }
        return {"content": f"请先告诉我这道题要录到哪个{label}。", "tool_calls": []}

    monkeypatch.setattr(chat_service, "_chat_completion", completion)

    math = _math_subject(api)
    before = _math_total(api, math["id"])
    session = data_of(api.post("/api/v1/chat/sessions", json={"subjectId": math["id"]}))
    sent = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/messages",
            json={"text": "帮我录一道题", "subjectId": math["id"]},
        )
    )
    assert sent["assistantMessage"]["pendingAction"] is None
    assert label in sent["assistantMessage"]["text"]
    assert sent["assistantMessage"]["tools"][0]["name"] == "create_mistake"
    assert _math_total(api, math["id"]) == before


def test_resume_can_change_subject_and_chapter(api, fake_agent):
    math = _math_subject(api)
    before = _math_total(api, math["id"])
    session = data_of(api.post("/api/v1/chat/sessions", json={"subjectId": math["id"]}))

    sent = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/messages",
            json={"text": "帮我录入一道导数题", "subjectId": math["id"]},
        )
    )
    assert sent["assistantMessage"]["pendingAction"]["status"] == "pending"

    resumed = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/resume",
            json={
                "approved": True,
                "draft": {"subjectName": "数学", "chapterName": "极限"},
            },
        )
    )
    card = resumed["assistantMessage"]["cards"][0]
    assert card["subjectId"] == math["id"]
    assert card["chapter"] == "极限"
    assert _math_total(api, math["id"]) == before + 1

    detail = data_of(api.get(f"/api/v1/mistakes/{card['id']}"))
    assert detail["chapter"] == "极限"


def test_resume_writes_exactly_the_confirmed_chapter(api, fake_agent):
    """确认卡片里填的新章节不能被模糊匹配成已有章节。"""
    math = _math_subject(api)
    session = data_of(api.post("/api/v1/chat/sessions", json={"subjectId": math["id"]}))
    data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/messages",
            json={"text": "帮我录入一道导数题", "subjectId": math["id"]},
        )
    )
    resumed = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/resume",
            json={
                "approved": True,
                "draft": {"subjectName": "数学", "chapterName": "极限练习"},
            },
        )
    )
    card = resumed["assistantMessage"]["cards"][0]
    assert card["chapter"] == "极限练习"

    detail = data_of(api.get(f"/api/v1/mistakes/{card['id']}"))
    assert detail["chapter"] == "极限练习"
