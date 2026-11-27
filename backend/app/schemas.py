from __future__ import annotations

from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, Field, model_validator

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    msg: str = "ok"
    data: T | None = None


class PageData(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class ListData(BaseModel, Generic[T]):
    items: list[T]


class DeleteData(BaseModel):
    id: int


class HealthData(BaseModel):
    status: str
    version: str
    time: str


# ---------- 科目 / 章节 ----------


class ChapterOut(BaseModel):
    id: int
    subjectId: int
    name: str


class SubjectOut(BaseModel):
    id: int
    name: str
    icon: str
    chapters: list[ChapterOut]


class SubjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=10)
    icon: str = "📘"

    @model_validator(mode="after")
    def trim(self):
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("请输入科目名称")
        return self


class ChapterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def trim(self):
        self.name = self.name.strip()
        if not self.name:
            raise ValueError("请输入章节名称")
        return self


# ---------- 错题 / 摘要 ----------


class SummaryOut(BaseModel):
    id: int
    text: str
    createdAt: str
    updatedAt: str


class MistakeOut(BaseModel):
    id: int
    subjectId: int
    subject: str
    chapterId: int
    chapter: str
    topic: str
    stem: str
    type: Literal["short", "choice"]
    options: list[str]
    myAnswer: str
    correctAnswer: str
    summary: list[SummaryOut]
    understood: bool
    understoodAt: str | None
    createdAt: str
    updatedAt: str
    summaryUpdatedAt: str | None


class MistakeCreate(BaseModel):
    subjectId: int
    chapterId: int
    topic: str = ""
    stem: str = Field(min_length=1)
    type: Literal["short", "choice"] = "short"
    options: list[str] = Field(default_factory=list)
    myAnswer: str = Field(min_length=1)
    correctAnswer: str = Field(min_length=1)

    @model_validator(mode="after")
    def normalize(self):
        self.stem = self.stem.strip()
        self.topic = self.topic.strip()
        self.myAnswer = self.myAnswer.strip()
        self.correctAnswer = self.correctAnswer.strip()
        self.options = [item.strip() for item in self.options if item and item.strip()]
        if not self.stem:
            raise ValueError("题干不能为空")
        if not self.myAnswer:
            raise ValueError("我的答案不能为空")
        if not self.correctAnswer:
            raise ValueError("正确答案不能为空")
        if self.type == "short":
            self.options = []
        elif len(self.options) < 2:
            raise ValueError("选择题至少需要 2 个选项")
        return self


class MistakeUpdate(BaseModel):
    subjectId: int | None = None
    chapterId: int | None = None
    topic: str | None = None
    stem: str | None = None
    type: Literal["short", "choice"] | None = None
    options: list[str] | None = None
    myAnswer: str | None = None
    correctAnswer: str | None = None


class SummaryIn(BaseModel):
    id: int | None = None
    text: str = ""


class SummaryUpdate(BaseModel):
    items: list[SummaryIn] = Field(default_factory=list)


class ReviewCreate(BaseModel):
    source: Literal["analysis", "book", "archive"] = "analysis"
    durationMs: int | None = Field(default=None, ge=0)


class ReviewOut(BaseModel):
    id: int
    reviewedAt: str


# ---------- 统计 ----------


class StatsOut(BaseModel):
    todayNew: int
    total: int
    active: int
    mastered: int
    pending: int
    progressing: int
    weekReviewed: int
    weekly: list[int]
    note: str


# ---------- 识别 ----------


class RecognitionResultOut(BaseModel):
    topic: str
    stem: str
    type: Literal["short", "choice"]
    options: list[str]
    myAnswer: str
    correctAnswer: str
    myAnswerKeys: list[str]
    correctAnswerKeys: list[str]
    detectedAnswer: str
    detectedAnswerKeys: list[str]
    answerMode: Literal["single", "multiple", "unknown"]
    answerSource: Literal["student", "correct", "both", "unknown"]
    confidence: float
    fieldConfidence: dict[str, float]
    warnings: list[str]
    rawText: str


class RecognitionData(BaseModel):
    jobId: int
    status: str
    result: RecognitionResultOut | None
    durationMs: int
