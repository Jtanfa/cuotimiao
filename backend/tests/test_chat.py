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


def _tool_call(call_id: str, name: str, args: dict) -> dict:
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)},
    }


def _agent_settings(monkeypatch, completion) -> Settings:
    settings = Settings(
        chat_provider="deepseek",
        deepseek_api_key="test-key",
        chat_checkpoint_path=os.environ["CHAT_CHECKPOINT_PATH"],
    )
    monkeypatch.setattr(chat_service, "get_settings", lambda: settings)
    monkeypatch.setattr(chat_service, "_chat_completion", completion)
    return settings


def test_agent_creates_missing_subject_after_consent(api, monkeypatch):
    draft = {
        "subjectName": "经济法",
        "chapterName": "总论",
        "topic": "总论",
        "stem": "经济法的调整对象是什么？",
        "type": "short",
        "myAnswer": "调整经济关系",
        "correctAnswer": "调整国家经济管理关系",
        "analysis": "经济法调整国家在管理与协调经济运行过程中发生的经济关系。",
    }

    def completion(_settings, messages, tools):
        used = [item.get("name") for item in messages if item.get("role") == "tool"]
        if "create_subject" not in used:
            return {
                "content": "还没有「经济法」这个科目，需要我新建吗？",
                "tool_calls": [
                    _tool_call("call_new_subject", "create_subject", {"name": "经济法"})
                ],
            }
        if "create_mistake" not in used:
            return {
                "content": "",
                "tool_calls": [_tool_call("call_new_subject_mistake", "create_mistake", draft)],
            }
        return {"content": "已经录入到经济法·总论啦。", "tool_calls": []}

    _agent_settings(monkeypatch, completion)

    math = _math_subject(api)
    session = data_of(api.post("/api/v1/chat/sessions", json={"subjectId": math["id"]}))
    sent = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/messages",
            json={"text": "帮我录入一道经济法的题", "subjectId": math["id"]},
        )
    )
    assert [tool["name"] for tool in sent["assistantMessage"]["tools"]] == [
        "create_subject",
        "create_mistake",
    ]
    pending = sent["assistantMessage"]["pendingAction"]
    assert pending["status"] == "pending"
    assert pending["draft"]["subject"] == "经济法"
    assert pending["draft"]["chapter"] == "总论"

    subjects = data_of(api.get("/api/v1/subjects"))["items"]
    created_subject = next(item for item in subjects if item["name"] == "经济法")
    assert pending["draft"]["subjectId"] == created_subject["id"]

    resumed = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/resume",
            json={
                "approved": True,
                "draft": {"subjectName": "经济法", "chapterName": "总论"},
            },
        )
    )
    card = resumed["assistantMessage"]["cards"][0]
    assert card["subjectId"] == created_subject["id"]
    assert card["subject"] == "经济法"
    assert card["chapter"] == "总论"

    detail = data_of(api.get(f"/api/v1/mistakes/{card['id']}"))
    assert detail["subject"] == "经济法"
    assert detail["chapter"] == "总论"


def test_agent_creates_missing_chapter_after_consent(api, monkeypatch):
    draft = {
        "subjectName": "数学",
        "chapterName": "概率",
        "topic": "概率",
        "stem": "掷一枚均匀骰子，出现偶数的概率是多少？",
        "type": "short",
        "myAnswer": "1/3",
        "correctAnswer": "1/2",
        "analysis": "偶数有 2、4、6 三种，概率为 3/6 = 1/2。",
    }

    def completion(_settings, messages, tools):
        used = [item.get("name") for item in messages if item.get("role") == "tool"]
        if "create_chapter" not in used:
            return {
                "content": "「数学」下还没有「概率」章节，需要我新建吗？",
                "tool_calls": [
                    _tool_call(
                        "call_new_chapter",
                        "create_chapter",
                        {"subjectName": "数学", "name": "概率"},
                    )
                ],
            }
        if "create_mistake" not in used:
            return {
                "content": "",
                "tool_calls": [_tool_call("call_new_chapter_mistake", "create_mistake", draft)],
            }
        return {"content": "已经录入到数学·概率啦。", "tool_calls": []}

    _agent_settings(monkeypatch, completion)

    math = _math_subject(api)
    session = data_of(api.post("/api/v1/chat/sessions", json={"subjectId": math["id"]}))
    sent = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/messages",
            json={"text": "帮我录入一道概率题", "subjectId": math["id"]},
        )
    )
    pending = sent["assistantMessage"]["pendingAction"]
    assert pending["draft"]["chapter"] == "概率"
    assert pending["draft"]["createChapter"] is False
    assert pending["draft"]["chapterId"] is not None

    subjects = data_of(api.get("/api/v1/subjects"))["items"]
    chapter = next(
        item
        for item in next(s for s in subjects if s["name"] == "数学")["chapters"]
        if item["name"] == "概率"
    )
    assert pending["draft"]["chapterId"] == chapter["id"]

    resumed = data_of(
        api.post(
            f"/api/v1/chat/sessions/{session['id']}/resume",
            json={"approved": True},
        )
    )
    card = resumed["assistantMessage"]["cards"][0]
    assert card["chapter"] == "概率"

    detail = data_of(api.get(f"/api/v1/mistakes/{card['id']}"))
    assert detail["chapter"] == "概率"
