const pad = (n: number) => String(n).padStart(2, "0");

export type TimePreset = "yesterday" | "today" | "week" | "month";

export const TIME_PRESETS: { id: TimePreset; label: string }[] = [
  { id: "yesterday", label: "昨天" },
  { id: "today", label: "今天" },
  { id: "week", label: "本周" },
  { id: "month", label: "本月" },
];

export interface DateRange {
  /** 起始日期，YYYY-MM-DD */
  start: string;
  /** 结束日期，YYYY-MM-DD */
  end: string;
}

/** 从数据分析 / 菜单打开列表时下发的筛选请求；chapterId 为 0 表示全部章节 */
export interface PanelFilterRequest {
  chapterId: number;
  range: DateRange | null;
  /** 从聊天卡片等入口直接打开某道题的详情 */
  detailId?: number | null;
  /** 每次请求递增，保证重复打开同一条件也会重新应用 */
  nonce: number;
}

function dateKey(d: Date) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function addDays(d: Date, days: number) {
  const next = new Date(d);
  next.setDate(next.getDate() + days);
  return next;
}

/**
 * 快捷时间范围：
 * - 昨天 / 今天：当天
 * - 本周：本周一 ~ 今天
 * - 本月：本月 1 号 ~ 今天
 */
export function presetRange(preset: TimePreset, base = new Date()): DateRange {
  const today = new Date(base.getFullYear(), base.getMonth(), base.getDate());

  switch (preset) {
    case "yesterday": {
      const day = addDays(today, -1);
      return { start: dateKey(day), end: dateKey(day) };
    }
    case "week": {
      const mondayOffset = (today.getDay() + 6) % 7;
      return {
        start: dateKey(addDays(today, -mondayOffset)),
        end: dateKey(today),
      };
    }
    case "month":
      return {
        start: dateKey(new Date(today.getFullYear(), today.getMonth(), 1)),
        end: dateKey(today),
      };
    case "today":
    default:
      return { start: dateKey(today), end: dateKey(today) };
  }
}

/** 判断某条记录（本地 ISO 时间）是否落在筛选范围内，空值表示不限制 */
export function inDateRange(iso: string, start: string, end: string) {
  const day = iso.slice(0, 10);
  if (start && day < start) return false;
  if (end && day > end) return false;
  return true;
}

/** 2026-11-01 ~ 2026-11-27，单日只显示一个日期 */
export function formatDateRange(range: DateRange) {
  return range.start === range.end
    ? range.start
    : `${range.start} ~ ${range.end}`;
}

/** 只有单边日期时的简短说明 */
export function formatRangeBounds(start: string, end: string) {
  if (start && end) return formatDateRange({ start, end });
  if (start) return `${start} 起`;
  if (end) return `截至 ${end}`;
  return "";
}
