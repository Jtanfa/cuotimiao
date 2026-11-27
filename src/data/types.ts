import type { QuestionType } from "./question";

/** 科目 / 章节 / 错题都使用后端自增整数 ID */
export type SubjectId = number;
export type ChapterId = number;
export type MistakeId = number;

export interface ChapterInfo {
  id: ChapterId;
  subjectId: SubjectId;
  name: string;
}

export interface SubjectInfo {
  id: SubjectId;
  name: string;
  icon: string;
  chapters: ChapterInfo[];
}

export interface SummaryItem {
  /** 后端摘要 ID；新建的摘要还没有 ID */
  id?: number;
  text: string;
  /** 这条摘要的录入时间 */
  createdAt: string;
  updatedAt?: string;
}

/** 综合题里的小问 */
export interface SubQuestion {
  stem: string;
  myAnswer: string;
  correctAnswer: string;
  /** 这道小问自己的题目解析 */
  analysis: string;
}

export interface Mistake {
  id: MistakeId;
  subjectId: SubjectId;
  /** 科目名称，仅用于展示 */
  subject: string;
  chapterId: ChapterId;
  /** 章节名称，仅用于展示 */
  chapter: string;
  topic: string;
  stem: string;
  /** 缺省视为简答题 */
  type?: QuestionType;
  /** 选择题的选项，按 A/B/C/D 顺序存放 */
  options?: string[];
  /** 综合题的子问题 */
  subQuestions?: SubQuestion[];
  myAnswer: string;
  correctAnswer: string;
  /** 题目解析（可选） */
  analysis?: string;
  summary: SummaryItem[];
  /** 是否点击过「我明白啦」 */
  understood: boolean;
  /** 点击「我明白啦」的时间（后端本地 ISO 字符串） */
  understoodAt?: string | null;
  /** 录入时间（后端本地 ISO 字符串） */
  createdAt: string;
  updatedAt?: string;
  /** 摘要最后一次手动更新时间 */
  summaryUpdatedAt?: string | null;
}

export interface SubjectStat {
  todayNew: number;
  total: number;
  active?: number;
  mastered?: number;
  pending?: number;
  progressing?: number;
  weekReviewed: number;
  weekly: number[];
  note: string;
}

/** 识别 / 手动录入确认页使用的统一结果 */
export interface RecognitionResult {
  topic: string;
  stem: string;
  type: QuestionType;
  options: string[];
  /** 综合题的子问题 */
  subQuestions: SubQuestion[];
  myAnswer: string;
  correctAnswer: string;
  /** 题目解析 */
  analysis: string;
  /** 后端给出的提示，例如没识别到答案、需要手动填写 */
  warnings?: string[];
  /** 只检测到一处、但无法判断来源时的答案 */
  detectedAnswer?: string;
  answerSource?: "student" | "correct" | "both" | "unknown";
  confidence?: number;
  rawText?: string;
}

/** 「科目 · 章节」二级框选中的目标 */
export interface TargetSelection {
  subjectId: SubjectId;
  chapterId: ChapterId;
  subjectName: string;
  chapterName: string;
}

export type { QuestionType };
