const pad = (n: number) => String(n).padStart(2, "0");

/** 近 7 天柱状图的星期标签（周一到周日） */
export const WEEK_LABELS = ["一", "二", "三", "四", "五", "六", "日"];

/** 当前本地时间，格式与 mock 数据一致：2026-11-27T09:20:00 */
export function nowLocalIso() {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours(),
  )}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

/** 在本地 ISO 时间上加分钟，用于给同一条错题的多条摘要错开录入时间 */
export function addMinutesIso(iso: string, minutes: number) {
  const [date, time = "00:00:00"] = iso.split("T");
  const [y, m, d] = date.split("-").map(Number);
  const [h, min, sec = "0"] = time.split(":");
  const next = new Date(
    y,
    m - 1,
    d,
    Number(h),
    Number(min) + minutes,
    Number(sec),
  );
  return `${next.getFullYear()}-${pad(next.getMonth() + 1)}-${pad(
    next.getDate(),
  )}T${pad(next.getHours())}:${pad(next.getMinutes())}:${pad(
    next.getSeconds(),
  )}`;
}

/** 2026-11-26T20:14:00 -> 11-26 */
export function formatMistakeDate(iso: string) {
  return iso.slice(5, 10);
}

/** 2026-11-26T20:14:00 -> 2026-11-26 20:14 */
export function formatMistakeDateTime(iso: string) {
  return `${iso.slice(0, 10)} ${iso.slice(11, 16)}`;
}
