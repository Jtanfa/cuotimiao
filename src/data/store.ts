import { reactive } from "vue";
import { api, type NewMistakePayload } from "../api";
import { ApiError } from "../api/client";
import type {
  ChapterInfo,
  Mistake,
  SubjectInfo,
  SubjectStat,
  SummaryItem,
  SubjectId,
} from "./types";

export type Progress = 1 | 2 | 3;

export const PROGRESS_LABELS: Record<Progress, string> = {
  1: "待巩固",
  2: "在进步",
  3: "已掌握",
};

/** 会话内共享的科目 / 错题 / 统计数据，全部来自后端接口 */
export const subjectStore = reactive({
  list: [] as SubjectInfo[],
  /** 每个科目的全部错题（未掌握 + 已掌握），按 subjectId 缓存 */
  mistakes: {} as Record<number, Mistake[]>,
  /** 每个科目的整体统计（不区分章节） */
  stats: {} as Record<number, SubjectStat>,
  subjectsLoaded: false,
  pending: 0,
  error: "",
});

const mistakeLoads = new Map<number, Promise<Mistake[]>>();

function errorText(error: unknown) {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "请求失败，请稍后再试";
}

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
    active: 0,
    mastered: 0,
    pending: 0,
    progressing: 0,
    weekReviewed: 0,
    weekly: [0, 0, 0, 0, 0, 0, 0],
    note: name
      ? `还没有「${name}」的复习数据，录入第一道错题后这里就会有统计啦。`
      : "还没有复习数据，录入第一道错题后这里就会有统计啦。",
  };
}

export function subjectOf(id: SubjectId): SubjectInfo | undefined {
  return subjectStore.list.find((item) => item.id === id);
}

export function subjectNameOf(id: SubjectId): string {
  return subjectOf(id)?.name ?? "";
}

export function chaptersOf(subjectId: SubjectId): ChapterInfo[] {
  return subjectOf(subjectId)?.chapters ?? [];
}

export function chapterOf(
  subjectId: SubjectId,
  chapterId: number,
): ChapterInfo | undefined {
  return chaptersOf(subjectId).find((item) => item.id === chapterId);
}

export function mistakesOf(subjectId: SubjectId): Mistake[] {
  return subjectStore.mistakes[subjectId] ?? [];
}

function replaceMistake(updated: Mistake) {
  for (const list of Object.values(subjectStore.mistakes)) {
    const index = list.findIndex((item) => item.id === updated.id);
    if (index >= 0) list.splice(index, 1, updated);
  }
}

/** 加载科目和章节（页面启动时调用一次） */
export async function loadSubjects(force = false): Promise<SubjectInfo[]> {
  if (subjectStore.subjectsLoaded && !force) return subjectStore.list;
  try {
    const subjects = await api.listSubjects();
    subjectStore.list.splice(0, subjectStore.list.length, ...subjects);
    subjectStore.subjectsLoaded = true;
    subjectStore.error = "";
    return subjects;
  } catch (error) {
    subjectStore.error = errorText(error);
    throw error;
  }
}

/** 拉取某个科目的全部错题，force=false 时优先复用缓存 */
export async function loadMistakes(
  subjectId: SubjectId,
  force = false,
): Promise<Mistake[]> {
  const cached = subjectStore.mistakes[subjectId];
  if (cached && !force) return cached;

  const pending = mistakeLoads.get(subjectId);
  if (pending) return pending;

  const task = api
    .listMistakes({ subjectId, status: "all" })
    .then((page) => {
      subjectStore.mistakes[subjectId] = page.items;
      subjectStore.error = "";
      return page.items;
    })
    .catch((error) => {
      subjectStore.error = errorText(error);
      return subjectStore.mistakes[subjectId] ?? [];
    })
    .finally(() => mistakeLoads.delete(subjectId));

  mistakeLoads.set(subjectId, task);
  return task;
}

/** 拉取统计；不传 chapterId 时写回整体统计缓存 */
export async function fetchStats(
  subjectId: SubjectId,
  chapterId?: number,
): Promise<SubjectStat> {
  try {
    const stats = await api.getStats(subjectId, chapterId);
    if (!chapterId) subjectStore.stats[subjectId] = stats;
    return stats;
  } catch (error) {
    subjectStore.error = errorText(error);
    return subjectStore.stats[subjectId] ?? createEmptyStats(subjectNameOf(subjectId));
  }
}

/** 错题或摘要变化后，同步刷新列表和统计 */
async function refreshAfterChange(subjectId: SubjectId) {
  await Promise.allSettled([
    loadMistakes(subjectId, true),
    fetchStats(subjectId),
  ]);
}

/** 新增科目；同名或空名会被拒绝 */
export async function addSubject(
  name: string,
  icon: string,
): Promise<
  | { ok: true; subject: SubjectInfo }
  | { ok: false; error: string }
> {
  const value = name.trim();
  if (!value) return { ok: false, error: "请输入科目名称" };
  if (value.length > 10) return { ok: false, error: "科目名称最多 10 个字" };
  if (subjectStore.list.some((item) => item.name === value)) {
    return { ok: false, error: "这个科目已经存在" };
  }

  try {
    const subject = await api.createSubject(value, icon);
    subjectStore.list.push(subject);
    subjectStore.mistakes[subject.id] = [];
    subjectStore.stats[subject.id] = createEmptyStats(subject.name);
    return { ok: true, subject };
  } catch (error) {
    return { ok: false, error: errorText(error) };
  }
}

/** 给某个科目新增章节；同名/空名会被拒绝 */
export async function addChapter(
  subjectId: SubjectId,
  name: string,
): Promise<
  | { ok: true; chapter: ChapterInfo }
  | { ok: false; error: string }
> {
  const subject = subjectOf(subjectId);
  if (!subject) return { ok: false, error: "科目不存在" };

  const value = name.trim();
  if (!value) return { ok: false, error: "请输入章节名称" };
  if (value.length > 12) return { ok: false, error: "章节名称最多 12 个字" };
  if (subject.chapters.some((item) => item.name === value)) {
    return { ok: false, error: "这个章节已经存在" };
  }

  try {
    const chapter = await api.createChapter(subjectId, value);
    subject.chapters.push(chapter);
    return { ok: true, chapter };
  } catch (error) {
    return { ok: false, error: errorText(error) };
  }
}

/** 用户手动更新摘要（每条摘要各自的录入时间在编辑器里维护） */
export async function updateMistakeSummary(
  id: number,
  summary: SummaryItem[],
): Promise<boolean> {
  try {
    const updated = await api.replaceSummaries(id, summary);
    replaceMistake(updated);
    void refreshAfterChange(updated.subjectId);
    return true;
  } catch (error) {
    subjectStore.error = errorText(error);
    return false;
  }
}

/** 用户点击「我明白啦」：立刻归档并刷新列表、章节数和统计 */
export async function markUnderstood(id: number): Promise<boolean> {
  try {
    const updated = await api.markUnderstood(id);
    replaceMistake(updated);
    void refreshAfterChange(updated.subjectId);
    return true;
  } catch (error) {
    subjectStore.error = errorText(error);
    return false;
  }
}

/** 删除一道错题：后端软删除，前端同步移除缓存并刷新统计 */
export async function removeMistake(id: number): Promise<boolean> {
  const owner = Object.values(subjectStore.mistakes)
    .flat()
    .find((item) => item.id === id);
  try {
    await api.deleteMistake(id);
    for (const list of Object.values(subjectStore.mistakes)) {
      const index = list.findIndex((item) => item.id === id);
      if (index >= 0) list.splice(index, 1);
    }
    if (owner) void fetchStats(owner.subjectId);
    return true;
  } catch (error) {
    subjectStore.error = errorText(error);
    return false;
  }
}

/** 确认识别结果后，把题目真正写入错题本 */
export async function addMistake(
  input: NewMistakePayload,
): Promise<Mistake> {
  const created = await api.createMistake({
    ...input,
    topic: input.topic.trim(),
  });
  const list = subjectStore.mistakes[created.subjectId];
  if (list) list.unshift(created);
  else subjectStore.mistakes[created.subjectId] = [created];
  void refreshAfterChange(created.subjectId);
  return created;
}

/** 随机复习停留后上报一条复习记录 */
export async function addReview(
  id: number,
  source: "analysis" | "book" | "archive" = "analysis",
): Promise<void> {
  const mistake =
    Object.values(subjectStore.mistakes)
      .flat()
      .find((item) => item.id === id) ?? null;
  try {
    await api.addReview(id, { source });
    if (mistake) void fetchStats(mistake.subjectId);
  } catch {
    // 复习日志失败不影响复习体验
  }
}

export type { SubjectId };
