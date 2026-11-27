import pytest


@pytest.fixture
def api(client):
    return client


def data_of(response):
    payload = response.json()
    assert payload["code"] == 0, payload
    return payload["data"]


def test_health(api):
    response = api.get("/health")
    assert response.status_code == 200
    assert response.json()["code"] == 0
    assert response.json()["data"]["status"] == "ok"


def test_subjects(api):
    subjects = data_of(api.get("/api/v1/subjects"))["items"]
    math = next(item for item in subjects if item["name"] == "数学")
    assert math["icon"] == "📐"
    assert [chapter["name"] for chapter in math["chapters"]][:2] == ["三角函数", "导数"]


def test_create_subject_and_chapter(api):
    subject = data_of(api.post("/api/v1/subjects", json={"name": "地理", "icon": "🌏"}))
    chapter = data_of(api.post(f"/api/v1/subjects/{subject['id']}/chapters", json={"name": "气候"}))
    assert chapter["subjectId"] == subject["id"]

    duplicate = api.post("/api/v1/subjects", json={"name": "地理"})
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == 11001

    duplicate_chapter = api.post(
        f"/api/v1/subjects/{subject['id']}/chapters", json={"name": "气候"}
    )
    assert duplicate_chapter.status_code == 409
    assert duplicate_chapter.json()["code"] == 11003


def _math_subject(api):
    subjects = data_of(api.get("/api/v1/subjects"))["items"]
    return next(item for item in subjects if item["name"] == "数学")


def test_mistake_lists(api):
    math = _math_subject(api)
    active = data_of(
        api.get("/api/v1/mistakes", params={"subjectId": math["id"], "status": "active"})
    )
    assert active["total"] == 4
    assert all(not item["understood"] for item in active["items"])

    archive = data_of(
        api.get("/api/v1/mistakes", params={"subjectId": math["id"], "status": "mastered"})
    )
    assert archive["total"] == 1
    assert archive["items"][0]["understood"] is True

    everything = data_of(
        api.get("/api/v1/mistakes", params={"subjectId": math["id"], "status": "all"})
    )
    assert everything["total"] == 5


def test_create_choice_mistake(api):
    math = _math_subject(api)
    derivative = next(item for item in math["chapters"] if item["name"] == "导数")
    response = api.post(
        "/api/v1/mistakes",
        json={
            "subjectId": math["id"],
            "chapterId": derivative["id"],
            "topic": "含参讨论",
            "stem": "下列说法正确的是？",
            "type": "choice",
            "options": ["A 选项", "B 选项", "C 选项", "D 选项"],
            "myAnswer": "A、C",
            "correctAnswer": "ABD",
        },
    )
    assert response.status_code == 201, response.text
    created = data_of(response)
    assert created["myAnswer"] == "AC"
    assert created["correctAnswer"] == "ABD"
    assert created["options"] == ["A 选项", "B 选项", "C 选项", "D 选项"]
    assert created["subjectId"] == math["id"]
    assert created["chapterId"] == derivative["id"]

    detail = data_of(api.get(f"/api/v1/mistakes/{created['id']}"))
    assert detail["id"] == created["id"]


def test_create_composite_mistake(api):
    math = _math_subject(api)
    chapter = math["chapters"][0]
    response = api.post(
        "/api/v1/mistakes",
        json={
            "subjectId": math["id"],
            "chapterId": chapter["id"],
            "topic": "综合题测试",
            "stem": "甲公司 2024 年发生如下业务……",
            "type": "composite",
            "options": [],
            "subQuestions": [
                {
                    "stem": "（1）判断该合同属于哪类履约义务。",
                    "myAnswer": "时段内",
                    "correctAnswer": "某一时段内履行的履约义务",
                    "analysis": "客户在企业履约的同时即取得并消耗利益。",
                },
                {
                    "stem": "（2）编制相关会计分录。",
                    "myAnswer": "借：合同结算",
                    "correctAnswer": "借：合同结算；贷：主营业务收入",
                    "analysis": "按履约进度确认收入。",
                },
            ],
            "myAnswer": "",
            "correctAnswer": "",
            "analysis": "按收入准则判断履约义务。",
        },
    )
    assert response.status_code == 201, response.text
    created = data_of(response)
    assert created["type"] == "composite"
    assert created["myAnswer"] == ""
    assert created["correctAnswer"] == ""
    assert len(created["subQuestions"]) == 2
    assert created["subQuestions"][1]["myAnswer"] == "借：合同结算"
    assert created["subQuestions"][0]["analysis"].startswith("客户在企业履约")
    assert created["analysis"] == ""

    detail = data_of(api.get(f"/api/v1/mistakes/{created['id']}"))
    assert detail["subQuestions"][0]["correctAnswer"] == "某一时段内履行的履约义务"


def test_summary_replace(api):
    math = _math_subject(api)
    chapter = math["chapters"][0]
    created = data_of(
        api.post(
            "/api/v1/mistakes",
            json={
                "subjectId": math["id"],
                "chapterId": chapter["id"],
                "topic": "摘要测试",
                "stem": "求 1+1。",
                "type": "short",
                "options": [],
                "myAnswer": "3",
                "correctAnswer": "2",
            },
        )
    )

    first = data_of(
        api.put(
            f"/api/v1/mistakes/{created['id']}/summaries",
            json={"items": [{"text": "第一条"}, {"text": "第二条"}]},
        )
    )
    assert len(first["summary"]) == 2
    first_id = first["summary"][0]["id"]
    first_created_at = first["summary"][0]["createdAt"]

    second = data_of(
        api.put(
            f"/api/v1/mistakes/{created['id']}/summaries",
            json={
                "items": [
                    {"id": first_id, "text": "第一条改"},
                    {"text": "第三条"},
                ]
            },
        )
    )
    assert len(second["summary"]) == 2
    assert second["summary"][0]["id"] == first_id
    assert second["summary"][0]["createdAt"] == first_created_at
    assert second["summary"][0]["text"] == "第一条改"

    cleared = data_of(api.put(f"/api/v1/mistakes/{created['id']}/summaries", json={"items": []}))
    assert cleared["summary"] == []


def test_master(api):
    math = _math_subject(api)
    active = data_of(
        api.get("/api/v1/mistakes", params={"subjectId": math["id"], "status": "active"})
    )
    target = active["items"][0]

    mastered = data_of(api.post(f"/api/v1/mistakes/{target['id']}/master"))
    assert mastered["understood"] is True
    assert mastered["understoodAt"]

    again = data_of(api.post(f"/api/v1/mistakes/{target['id']}/master"))
    assert again["understoodAt"] == mastered["understoodAt"]

    active_after = data_of(
        api.get("/api/v1/mistakes", params={"subjectId": math["id"], "status": "active"})
    )
    assert active_after["total"] == 3
    archive_after = data_of(
        api.get("/api/v1/mistakes", params={"subjectId": math["id"], "status": "mastered"})
    )
    assert archive_after["total"] == 2


def test_stats_and_review(api):
    math = _math_subject(api)
    stats = data_of(api.get("/api/v1/stats", params={"subjectId": math["id"]}))
    assert stats["total"] == 5
    assert stats["active"] == 4
    assert stats["mastered"] == 1
    assert stats["todayNew"] == 1
    assert stats["weekReviewed"] == 0

    active = data_of(
        api.get("/api/v1/mistakes", params={"subjectId": math["id"], "status": "active"})
    )
    review = data_of(
        api.post(
            f"/api/v1/mistakes/{active['items'][0]['id']}/reviews",
            json={"source": "analysis", "durationMs": 2100},
        )
    )
    assert review["id"]

    stats_after = data_of(api.get("/api/v1/stats", params={"subjectId": math["id"]}))
    assert stats_after["weekReviewed"] == 1
    assert sum(stats_after["weekly"]) == 1


def test_soft_delete(api):
    math = _math_subject(api)
    chapter = math["chapters"][0]
    created = data_of(
        api.post(
            "/api/v1/mistakes",
            json={
                "subjectId": math["id"],
                "chapterId": chapter["id"],
                "topic": "待删除",
                "stem": "这道题会被删除。",
                "type": "short",
                "options": [],
                "myAnswer": "A",
                "correctAnswer": "B",
            },
        )
    )
    deleted = data_of(api.delete(f"/api/v1/mistakes/{created['id']}"))
    assert deleted["id"] == created["id"]

    missing = api.get(f"/api/v1/mistakes/{created['id']}")
    assert missing.status_code == 404
    assert missing.json()["code"] == 12001

    everything = data_of(
        api.get("/api/v1/mistakes", params={"subjectId": math["id"], "status": "all"})
    )
    assert everything["total"] == 5


def test_validation_and_scope(api):
    math = _math_subject(api)
    chapter = math["chapters"][0]
    response = api.post(
        "/api/v1/mistakes",
        json={
            "subjectId": math["id"],
            "chapterId": chapter["id"],
            "stem": "",
            "type": "short",
            "options": [],
            "myAnswer": "A",
            "correctAnswer": "B",
        },
    )
    assert response.status_code == 422
    assert response.json()["code"] == 42200
    assert response.json()["data"]["errors"]

    english = data_of(api.get("/api/v1/subjects"))["items"]
    english = next(item for item in english if item["name"] == "英语")
    mismatch = api.post(
        "/api/v1/mistakes",
        json={
            "subjectId": english["id"],
            "chapterId": chapter["id"],
            "stem": "题干",
            "type": "short",
            "options": [],
            "myAnswer": "A",
            "correctAnswer": "B",
        },
    )
    assert mismatch.status_code == 400
    assert mismatch.json()["code"] == 12002
