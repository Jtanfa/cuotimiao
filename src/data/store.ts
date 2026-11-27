import { reactive } from "vue";
import {
  MISTAKES,
  STATS,
  SUBJECTS,
  type Mistake,
  type Subject,
  type SubjectInfo,
  type SubjectStat,
  type SummaryItem,
} from "./mock";
import { nowLocalIso } from "./time";
import { detectQuestion, type QuestionType } from "./question";

export type Progress = 1 | 2 | 3;

export const PROGRESS_LABELS: Record<Progress, string> = {
  1: "待巩固",
  2: "在进步",
  3: "已掌握",
};

/** 把种子数据里的内联选项拆出来，也兼容后端返回的旧数据 */
function withQuestionMeta(item: Mistake): Mistake {
  if (item.type) return item;
  const detected = detectQuestion(item.stem);
  return {
    ...item,
    type: detected.type,
    options: detected.options,
    stem: detected.stem,
  };
}

/** 会话内共享的科目 / 错题 / 统计数据；接后端后由接口数据替换 */
export const subjectStore = reactive({
  list: SUBJECTS.map((s) => ({ ...s })) as SubjectInfo[],
  mistakes: Object.fromEntries(
    Object.entries(MISTAKES).map(([subject, list]) => [
      subject,
      list.map(withQuestionMeta),
    ]),
  ) as Record<string, Mistake[]>,
  stats: { ...STATS } as Record<string, SubjectStat>,
});

/**
 * 进度规则：
 * - 待巩固：新录入的错题（还没有摘要）
 * - 在进步：已经录入摘要
 * - 已掌握：点过「我明白啦」
 */
export function progressOf(
  item: Pick<Mistake, "summary" | "understood">,
): Progress {
  if (item.understood) return 3;
  return item.summary.length > 0 ? 2 : 1;
}

export function createEmptyStats(name = ""): SubjectStat {
  return {
    todayNew: 0,
    total: 0,
    weekReviewed: 0,
    weekly: [0, 0, 0, 0, 0, 0, 0],
    note: name
      ? `还没有「${name}」的复习数据，录入第一道错题后这里就会有统计啦。`
      : "还没有复习数据，录入第一道错题后这里就会有统计啦。",
  };
}

/** 新增科目；同名或空名会被拒绝 */
export function addSubject(name: string, icon: string) {
  const id = name.trim();
  if (!id) return { ok: false as const, error: "请输入科目名称" };
  if (id.length > 10) return { ok: false as const, error: "科目名称最多 10 个字" };
  if (subjectStore.list.some((s) => s.id === id)) {
    return { ok: false as const, error: "这个科目已经存在" };
  }

  subjectStore.list.push({ id, icon, chapters: [] });
  subjectStore.mistakes[id] = [];
  subjectStore.stats[id] = createEmptyStats(id);
  return { ok: true as const };
}

/** 给某个科目新增章节；同名/空名会被拒绝 */
export function addChapter(subjectId: string, name: string) {
  const id = name.trim();
  const subject = subjectStore.list.find((s) => s.id === subjectId);
  if (!subject) return { ok: false as const, error: "科目不存在" };
  if (!id) return { ok: false as const, error: "请输入章节名称" };
  if (id.length > 12) {
    return { ok: false as const, error: "章节名称最多 12 个字" };
  }
  if (subject.chapters.includes(id)) {
    return { ok: false as const, error: "这个章节已经存在" };
  }

  subject.chapters.push(id);
  return { ok: true as const };
}

export function chaptersOf(subjectId: string): string[] {
  return subjectStore.list.find((s) => s.id === subjectId)?.chapters ?? [];
}

function findMistake(id: string) {
  for (const list of Object.values(subjectStore.mistakes)) {
    const item = list.find((m) => m.id === id);
    if (item) return item;
  }
  return undefined;
}

/** 用户手动更新摘要（每条摘要各自的录入时间在编辑器里维护） */
export function updateMistakeSummary(id: string, summary: SummaryItem[]) {
  const item = findMistake(id);
  if (!item) return;
  item.summary = summary;
  item.summaryUpdatedAt = nowLocalIso();
}

/** 用户点击「我明白啦」 */
export function markUnderstood(id: string) {
  const item = findMistake(id);
  if (!item) return;
  item.understood = true;
  if (!item.understoodAt) item.understoodAt = nowLocalIso();
}

export interface NewMistakeInput {
  subject: Subject;
  chapter: string;
  topic: string;
  stem: string;
  type: QuestionType;
  options: string[];
  myAnswer: string;
  correctAnswer: string;
}

let mistakeSeq = 0;

/** 确认识别结果后，把题目真正写入错题本 */
export function addMistake(input: NewMistakeInput): Mistake {
  const createdAt = nowLocalIso();
  const item: Mistake = {
    id: `m-${Date.now().toString(36)}-${(++mistakeSeq).toString(36)}`,
    subject: input.subject,
    chapter: input.chapter,
    topic: input.topic.trim() || input.chapter,
    stem: input.stem.trim(),
    type: input.type,
    options:
      input.type === "choice"
        ? input.options.map((option) => option.trim()).filter(Boolean)
        : [],
    myAnswer: input.myAnswer.trim(),
    correctAnswer: input.correctAnswer.trim(),
    summary: [],
    understood: false,
    createdAt,
  };

  const list = subjectStore.mistakes[input.subject];
  if (list) list.unshift(item);
  else subjectStore.mistakes[input.subject] = [item];

  const stats = subjectStore.stats[input.subject];
  if (stats) {
    stats.total += 1;
    stats.todayNew += 1;
  }

  return item;
}

export type { Subject };
