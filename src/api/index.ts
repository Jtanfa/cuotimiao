import { request } from "./client";
import type {
  ChapterInfo,
  Mistake,
  RecognitionResult,
  SubjectInfo,
  SubjectStat,
  SubQuestion,
  SummaryItem,
} from "../data/types";

export interface ListData<T> {
  items: T[];
}

export interface PageData<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

interface SubjectDto {
  id: number;
  name: string;
  icon: string;
  chapters: ChapterInfo[];
}

interface MistakeDto {
  id: number;
  subjectId: number;
  subject: string;
  chapterId: number;
  chapter: string;
  topic: string;
  stem: string;
  type: "short" | "choice" | "composite";
  options: string[];
  subQuestions: SubQuestion[];
  myAnswer: string;
  correctAnswer: string;
  analysis: string;
  summary: SummaryDto[];
  understood: boolean;
  understoodAt: string | null;
  createdAt: string;
  updatedAt: string;
  summaryUpdatedAt: string | null;
}

interface SummaryDto {
  id: number;
  text: string;
  createdAt: string;
  updatedAt: string;
}

interface StatsDto {
  todayNew: number;
  total: number;
  active: number;
  mastered: number;
  pending: number;
  progressing: number;
  weekReviewed: number;
  weekly: number[];
  note: string;
}

export interface RecognitionDto {
  jobId: number;
  status: string;
  durationMs: number;
  result: {
    topic: string;
    stem: string;
    type: "short" | "choice" | "composite";
    options: string[];
    subQuestions: SubQuestion[];
    myAnswer: string;
    correctAnswer: string;
    analysis: string;
    warnings: string[];
    detectedAnswer: string;
    answerSource: "student" | "correct" | "both" | "unknown";
    confidence: number;
    rawText: string;
  } | null;
}

export interface ChatToolTraceDto {
  name: string;
  label: string;
  detail: string;
  status: "done";
}

export interface ChatMistakeCardDto {
  id: number;
  subjectId: number;
  subject: string;
  chapter: string;
  topic: string;
  stem: string;
  type: "short" | "choice" | "composite";
  understood: boolean;
}

export interface ChatMistakeDraftDto {
  subjectId: number | null;
  subject: string;
  chapterId: number | null;
  chapter: string;
  createChapter: boolean;
  topic: string;
  stem: string;
  type: "short" | "choice" | "composite";
  options: string[];
  subQuestions: SubQuestion[];
  myAnswer: string;
  correctAnswer: string;
  analysis: string;
}

export interface ChatPendingActionDto {
  kind: "create_mistake";
  status: "pending" | "approved" | "canceled";
  draft: ChatMistakeDraftDto;
}

export interface ChatMessageDto {
  id: number;
  role: "user" | "assistant";
  text: string;
  tools: ChatToolTraceDto[];
  cards?: ChatMistakeCardDto[];
  pendingAction?: ChatPendingActionDto | null;
  createdAt: string;
}

export interface ChatSessionDto {
  id: number;
  title: string;
  subjectId: number | null;
  preview: string;
  messageCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface ChatSessionDetailDto extends ChatSessionDto {
  messages: ChatMessageDto[];
}

export interface ChatSendDto {
  session: ChatSessionDto;
  userMessage: ChatMessageDto;
  assistantMessage: ChatMessageDto;
}

export interface MistakeListQuery {
  subjectId: number;
  chapterId?: number;
  status?: "active" | "mastered" | "all";
  createdFrom?: string;
  createdTo?: string;
  understoodFrom?: string;
  understoodTo?: string;
  sort?: "createdAt_desc" | "understoodAt_desc";
  limit?: number;
  offset?: number;
}

export interface NewMistakePayload {
  subjectId: number;
  chapterId: number;
  topic: string;
  stem: string;
  type: "short" | "choice" | "composite";
  options: string[];
  subQuestions?: SubQuestion[];
  myAnswer: string;
  correctAnswer: string;
  analysis?: string;
}

function toMistake(dto: MistakeDto): Mistake {
  return {
    id: dto.id,
    subjectId: dto.subjectId,
    subject: dto.subject,
    chapterId: dto.chapterId,
    chapter: dto.chapter,
    topic: dto.topic,
    stem: dto.stem,
    type: dto.type,
    options: dto.options ?? [],
    subQuestions: dto.subQuestions ?? [],
    myAnswer: dto.myAnswer,
    correctAnswer: dto.correctAnswer,
    analysis: dto.analysis ?? "",
    summary: (dto.summary ?? []).map((item) => ({
      id: item.id,
      text: item.text,
      createdAt: item.createdAt,
      updatedAt: item.updatedAt,
    })),
    understood: dto.understood,
    understoodAt: dto.understoodAt,
    createdAt: dto.createdAt,
    updatedAt: dto.updatedAt,
    summaryUpdatedAt: dto.summaryUpdatedAt,
  };
}

function toStats(dto: StatsDto): SubjectStat {
  return {
    todayNew: dto.todayNew,
    total: dto.total,
    active: dto.active,
    mastered: dto.mastered,
    pending: dto.pending,
    progressing: dto.progressing,
    weekReviewed: dto.weekReviewed,
    weekly: dto.weekly,
    note: dto.note,
  };
}

export const api = {
  async listSubjects(): Promise<SubjectInfo[]> {
    const data = await request<ListData<SubjectDto>>("/subjects");
    return data.items.map((item) => ({
      id: item.id,
      name: item.name,
      icon: item.icon,
      chapters: item.chapters ?? [],
    }));
  },

  async createSubject(name: string, icon = "📚"): Promise<SubjectInfo> {
    const data = await request<SubjectDto>("/subjects", {
      method: "POST",
      body: { name, icon },
    });
    return { ...data, chapters: data.chapters ?? [] };
  },

  async createChapter(subjectId: number, name: string): Promise<ChapterInfo> {
    return request<ChapterInfo>(`/subjects/${subjectId}/chapters`, {
      method: "POST",
      body: { name },
    });
  },

  async listMistakes(query: MistakeListQuery): Promise<PageData<Mistake>> {
    const data = await request<PageData<MistakeDto>>("/mistakes", {
      query: { limit: 500, offset: 0, ...query },
    });
    return { ...data, items: data.items.map(toMistake) };
  },

  async getMistake(id: number): Promise<Mistake> {
    return toMistake(await request<MistakeDto>(`/mistakes/${id}`));
  },

  async deleteMistake(id: number): Promise<{ id: number }> {
    return request<{ id: number }>(`/mistakes/${id}`, { method: "DELETE" });
  },

  async createMistake(payload: NewMistakePayload): Promise<Mistake> {
    return toMistake(
      await request<MistakeDto>("/mistakes", { method: "POST", body: payload }),
    );
  },

  async replaceSummaries(id: number, items: SummaryItem[]): Promise<Mistake> {
    return toMistake(
      await request<MistakeDto>(`/mistakes/${id}/summaries`, {
        method: "PUT",
        body: {
          items: items.map((item) => ({
            id: item.id ?? null,
            text: item.text,
          })),
        },
      }),
    );
  },

  async markUnderstood(id: number): Promise<Mistake> {
    return toMistake(
      await request<MistakeDto>(`/mistakes/${id}/master`, { method: "POST" }),
    );
  },

  async addReview(
    id: number,
    payload: { source?: "analysis" | "book" | "archive"; durationMs?: number } = {},
  ): Promise<{ id: number; reviewedAt: string }> {
    return request<{ id: number; reviewedAt: string }>(
      `/mistakes/${id}/reviews`,
      { method: "POST", body: payload },
    );
  },

  async getStats(subjectId: number, chapterId?: number): Promise<SubjectStat> {
    return toStats(
      await request<StatsDto>("/stats", {
        query: { subjectId, chapterId },
      }),
    );
  },

  async recognize(form: FormData): Promise<RecognitionResult> {
    const data = await request<RecognitionDto>("/recognitions", {
      method: "POST",
      form,
    });
    const result = data.result;
    if (!result) {
      throw new Error("识别没有返回题目内容，请重试");
    }
    return {
      topic: result.topic,
      stem: result.stem,
      type: result.type,
      options: result.options ?? [],
      subQuestions: result.subQuestions ?? [],
      myAnswer: result.myAnswer,
      correctAnswer: result.correctAnswer,
      analysis: result.analysis ?? "",
      warnings: result.warnings ?? [],
      detectedAnswer: result.detectedAnswer,
      answerSource: result.answerSource,
      confidence: result.confidence,
      rawText: result.rawText,
    };
  },

  async listChatSessions(): Promise<ChatSessionDto[]> {
    const data = await request<ListData<ChatSessionDto>>("/chat/sessions");
    return data.items;
  },

  async createChatSession(
    payload: { subjectId?: number | null; title?: string } = {},
  ): Promise<ChatSessionDto> {
    return request<ChatSessionDto>("/chat/sessions", {
      method: "POST",
      body: payload,
    });
  },

  async getChatSession(id: number): Promise<ChatSessionDetailDto> {
    return request<ChatSessionDetailDto>(`/chat/sessions/${id}`);
  },

  async updateChatSession(id: number, title: string): Promise<ChatSessionDto> {
    return request<ChatSessionDto>(`/chat/sessions/${id}`, {
      method: "PATCH",
      body: { title },
    });
  },

  async deleteChatSession(id: number): Promise<{ id: number }> {
    return request<{ id: number }>(`/chat/sessions/${id}`, {
      method: "DELETE",
    });
  },

  async sendChatMessage(
    id: number,
    payload: { text: string; subjectId?: number | null },
  ): Promise<ChatSendDto> {
    return request<ChatSendDto>(`/chat/sessions/${id}/messages`, {
      method: "POST",
      body: payload,
    });
  },

  async resumeChatMessage(
    id: number,
    payload: { approved: boolean; draft?: Record<string, unknown> },
  ): Promise<ChatSendDto> {
    return request<ChatSendDto>(`/chat/sessions/${id}/resume`, {
      method: "POST",
      body: payload,
    });
  },
};
