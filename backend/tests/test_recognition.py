from datetime import timedelta

from app.core.time import now_utc
from app.models import RecognitionJob
from app.services.recognition import RawRecognition, normalize_recognition


def _math_subject(client):
    subjects = client.get("/api/v1/subjects").json()["data"]["items"]
    return next(item for item in subjects if item["name"] == "数学")


def test_mock_recognition(client):
    math = _math_subject(client)
    chapter = next(item for item in math["chapters"] if item["name"] == "三角函数")
    response = client.post(
        "/api/v1/recognitions",
        data={"subjectId": math["id"], "chapterId": chapter["id"]},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["code"] == 0
    result = payload["data"]["result"]
    assert result["type"] in {"short", "choice"}
    assert result["stem"]
    assert result["myAnswer"]
    assert result["correctAnswer"]
    assert result["answerSource"] == "both"


def test_recognition_busy(client, db):
    math = _math_subject(client)
    chapter = math["chapters"][0]
    db.add(
        RecognitionJob(
            subject_id=math["id"],
            chapter_id=chapter["id"],
            provider="mock",
            model="mock",
            prompt_version="v1",
            status="processing",
            started_at=now_utc(),
            expires_at=now_utc() + timedelta(seconds=30),
        )
    )
    db.commit()

    response = client.post(
        "/api/v1/recognitions",
        data={"subjectId": math["id"], "chapterId": chapter["id"]},
    )
    assert response.status_code == 409
    assert response.json()["code"] == 13001


def test_unknown_answer_source_keeps_answers_empty():
    raw = RawRecognition.model_validate(
        {
            "questionType": "choice",
            "answerMode": "single",
            "topic": "非谓语动词",
            "stem": "She ______ the letter carefully. A. glanced B. scanned C. studied",
            "options": ["glanced", "scanned", "studied"],
            "myAnswer": {"keys": ["B"]},
            "correctAnswer": {"keys": []},
            "detectedAnswer": {"keys": ["B"]},
            "answerSource": "unknown",
            "confidence": 0.7,
            "warnings": [],
            "rawText": "",
        }
    )
    result = normalize_recognition(raw, "语法")
    assert result.type == "choice"
    assert result.options == ["glanced", "scanned", "studied"]
    assert result.myAnswer == ""
    assert result.correctAnswer == ""
    assert result.detectedAnswer == "B"
    assert result.detectedAnswerKeys == ["B"]
    assert result.warnings


def test_both_answers_are_filled():
    raw = RawRecognition.model_validate(
        {
            "questionType": "choice",
            "answerMode": "multiple",
            "topic": "多选",
            "stem": "下列说法正确的是？",
            "options": ["A 项", "B 项", "C 项", "D 项"],
            "myAnswer": {"keys": ["A", "C"]},
            "correctAnswer": {"keys": ["A", "B", "D"]},
            "answerSource": "both",
            "confidence": 0.9,
        }
    )
    result = normalize_recognition(raw, "章节")
    assert result.myAnswer == "AC"
    assert result.correctAnswer == "ABD"
    assert result.myAnswerKeys == ["A", "C"]
    assert result.correctAnswerKeys == ["A", "B", "D"]
    assert result.answerSource == "both"


def test_choice_text_answer_is_parsed():
    raw = RawRecognition.model_validate(
        {
            "questionType": "choice",
            "stem": "She ______ the letter carefully. A. glanced B. scanned C. studied",
            "options": ["glanced", "scanned", "studied"],
            "myAnswer": {"text": "B. scanned"},
            "correctAnswer": {"text": "C. studied"},
            "answerSource": "both",
        }
    )
    result = normalize_recognition(raw, "完形")
    assert result.type == "choice"
    assert result.myAnswer == "B"
    assert result.correctAnswer == "C"


def test_composite_recognition_splits_sub_questions():
    raw = RawRecognition.model_validate(
        {
            "questionType": "composite",
            "topic": "合并报表",
            "stem": "甲公司为多元化经营集团公司，2024 年各子公司发生如下业务……",
            "subQuestions": [
                {
                    "stem": "（1）分析 A 公司与乙公司签订的合同属于某一时段内履行的履约义务还是某一时点履行的履约义务。",
                    "myAnswer": {"text": "属于某一时段内履行的履约义务。"},
                    "correctAnswer": {"text": "属于在某一时段内履行的履约义务。"},
                    "analysis": "客户在企业履约的同时即取得并消耗企业履约所带来的经济利益。",
                },
                {
                    "stem": "（2）编制 A 公司 2024 年相关的会计分录。",
                    "myAnswer": {"text": "借：合同结算……"},
                    "correctAnswer": {"text": "借：合同结算 370；贷：主营业务收入 370。"},
                    "analysis": "按履约进度确认收入并结转成本。",
                },
            ],
            "analysis": "本题考查收入准则中履约义务的判断和合同结算的会计处理。",
            "answerSource": "both",
            "confidence": 0.92,
        }
    )
    result = normalize_recognition(raw, "合并报表")
    assert result.type == "composite"
    assert result.myAnswer == ""
    assert result.correctAnswer == ""
    assert len(result.subQuestions) == 2
    assert result.subQuestions[0].stem.startswith("（1）")
    assert result.subQuestions[1].correctAnswer.startswith("借：合同结算")
    assert result.subQuestions[0].analysis.startswith("客户在企业履约")
    assert result.subQuestions[1].analysis.startswith("按履约进度")
    assert result.analysis == ""
    assert result.answerMode == "unknown"
