import { reactive } from "vue";
import { MISTAKES, type Mistake } from "./mock";

/** 会话内共享的错题数据；接后端后由接口数据替换 */
export const mistakeStore = reactive(MISTAKES);

export type Progress = 1 | 2 | 3;

export const PROGRESS_LABELS: Record<Progress, string> = {
  1: "待巩固",
  2: "在进步",
  3: "已掌握",
};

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

function nowLocalIso() {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours(),
  )}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

function findMistake(id: string) {
  for (const list of Object.values(mistakeStore)) {
    const item = list.find((m) => m.id === id);
    if (item) return item;
  }
  return undefined;
}

/** 用户手动更新摘要 */
export function updateMistakeSummary(id: string, summary: string[]) {
  const item = findMistake(id);
  if (!item) return;
  item.summary = summary;
  item.summaryUpdatedAt = nowLocalIso();
}

/** 用户点击「我明白啦」 */
export function markUnderstood(id: string) {
  const item = findMistake(id);
  if (item) item.understood = true;
}
