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


class SubQuestionOut(BaseModel):
    stem: str
    myAnswer: str
    correctAnswer: str
    analysis: str


class SubQuestionIn(BaseModel):
    stem: str = ""
    myAnswer: str = ""
    correctAnswer: str = ""
    analysis: str = ""

    @model_validator(mode="after")
    def trim(self):
        self.stem = (self.stem or "").strip()
        self.myAnswer = (self.myAnswer or "").strip()
        self.correctAnswer = (self.correctAnswer or "").strip()
        self.analysis = (self.analysis or "").strip()
        return self


class MistakeOut(BaseModel):
    id: int
    subjectId: int
    subject: str
    chapterId: int
    chapter: str
    topic: str
    stem: str
    type: Literal["short", "choice", "composite"]
    options: list[str]
    subQuestions: list[SubQuestionOut]
    myAnswer: str
    correctAnswer: str
    analysis: str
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
    type: Literal["short", "choice", "composite"] = "short"
    options: list[str] = Field(default_factory=list)
    subQuestions: list[SubQuestionIn] = Field(default_factory=list)
    myAnswer: str = ""
    correctAnswer: str = ""
    analysis: str = ""

    @model_validator(mode="after")
    def normalize(self):
        self.stem = self.stem.strip()
        self.topic = self.topic.strip()
        self.myAnswer = (self.myAnswer or "").strip()
        self.correctAnswer = (self.correctAnswer or "").strip()
        self.analysis = (self.analysis or "").strip()
        self.options = [item.strip() for item in self.options if item and item.strip()]
        self.subQuestions = [
            item
            for item in self.subQuestions
            if item.stem or item.myAnswer or item.correctAnswer or item.analysis
        ]
        if not self.stem:
            raise ValueError("题干不能为空")
        if self.type == "composite":
            self.options = []
            if not self.subQuestions:
                raise ValueError("综合题至少需要 1 个子问题")
            for index, item in enumerate(self.subQuestions, start=1):
                if not item.stem:
                    raise ValueError(f"题目 {index} 不能没有子问题题干")
                if not item.myAnswer:
                    raise ValueError(f"题目 {index} 不能没有我的答案")
                if not item.correctAnswer:
                    raise ValueError(f"题目 {index} 不能没有正确答案")
                if not item.analysis:
                    raise ValueError(f"题目 {index} 不能没有题目解析")
            self.myAnswer = ""
            self.correctAnswer = ""
            self.analysis = ""
            return self

        self.subQuestions = []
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
    type: Literal["short", "choice", "composite"] | None = None
    options: list[str] | None = None
    subQuestions: list[SubQuestionIn] | None = None
    myAnswer: str | None = None
    correctAnswer: str | None = None
    analysis: str | None = None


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
    type: Literal["short", "choice", "composite"]
    options: list[str]
    subQuestions: list[SubQuestionOut]
    myAnswer: str
    correctAnswer: str
    analysis: str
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


# ---------- 聊天 ----------


class ChatToolTraceOut(BaseModel):
    name: str
    label: str
    detail: str = ""
    status: Literal["done"] = "done"


class ChatMistakeCardOut(BaseModel):
    id: int
    subjectId: int
    subject: str
    chapter: str
    topic: str
    stem: str
    type: Literal["short", "choice", "composite"]
    understood: bool


class ChatMistakeDraftOut(BaseModel):
    subjectId: int | None = None
    subject: str = ""
    chapterId: int | None = None
    chapter: str = ""
    createChapter: bool = False
    topic: str = ""
    stem: str = ""
    type: Literal["short", "choice", "composite"] = "short"
    options: list[str] = Field(default_factory=list)
    subQuestions: list[SubQuestionOut] = Field(default_factory=list)
    myAnswer: str = ""
    correctAnswer: str = ""
    analysis: str = ""


class ChatMistakeDraftIn(BaseModel):
    """人工确认时允许覆盖的内容字段；科目和章节仍按名称重新解析。"""

    subjectName: str | None = None
    chapterName: str | None = None
    topic: str | None = None
    stem: str | None = None
    type: Literal["short", "choice", "composite"] | None = None
    options: list[str] | None = None
    subQuestions: list[SubQuestionIn] | None = None
    myAnswer: str | None = None
    correctAnswer: str | None = None
    analysis: str | None = None


class ChatPendingActionOut(BaseModel):
    kind: Literal["create_mistake"] = "create_mistake"
    status: Literal["pending", "approved", "canceled"] = "pending"
    draft: ChatMistakeDraftOut


class ChatMessageOut(BaseModel):
    id: int
    role: Literal["user", "assistant"]
    text: str
    tools: list[ChatToolTraceOut] = Field(default_factory=list)
    cards: list[ChatMistakeCardOut] = Field(default_factory=list)
    pendingAction: ChatPendingActionOut | None = None
    createdAt: str


class ChatSessionOut(BaseModel):
    id: int
    title: str
    subjectId: int | None
    preview: str
    messageCount: int
    createdAt: str
    updatedAt: str


class ChatSessionDetail(ChatSessionOut):
    messages: list[ChatMessageOut]


class ChatSessionCreate(BaseModel):
    title: str = ""
    subjectId: int | None = None

    @model_validator(mode="after")
    def trim(self):
        self.title = (self.title or "").strip()
        return self


class ChatSessionUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=30)

    @model_validator(mode="after")
    def trim(self):
        self.title = self.title.strip()
        if not self.title:
            raise ValueError("会话标题不能为空")
        return self


class ChatSendIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    subjectId: int | None = None

    @model_validator(mode="after")
    def trim(self):
        self.text = self.text.strip()
        if not self.text:
            raise ValueError("消息不能为空")
        return self


class ChatResumeIn(BaseModel):
    approved: bool
    draft: ChatMistakeDraftIn | None = None


class ChatSendOut(BaseModel):
    session: ChatSessionOut
    userMessage: ChatMessageOut
    assistantMessage: ChatMessageOut
