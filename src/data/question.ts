/** 题型：简答题、选择题，综合题是一个题干带多个子问题 */
export type QuestionType = "choice" | "short" | "composite";

export const OPTION_LETTERS = ["A", "B", "C", "D", "E", "F", "G", "H"];

export function optionLetter(index: number): string {
  return OPTION_LETTERS[index] ?? String(index + 1);
}

export interface QuestionShape {
  type: QuestionType;
  /** 去掉内联选项后的题干 */
  stem: string;
  options: string[];
}

/**
 * 从题干里识别选择题：形如 `A. ... B. ... C. ...`、`A、...` 或 `A．...`。
 * 至少要有从 A 开始的连续两个选项，才按选择题处理，避免普通题干误判。
 */
const OPTION_MARKER = /(?:^|[\s\n（(])([A-H])\s*[.．、)）]\s*/g;

export function detectQuestion(stem: string): QuestionShape {
  const text = stem ?? "";
  const markers = [...text.matchAll(OPTION_MARKER)];
  if (markers.length < 2) {
    return { type: "short", stem: text, options: [] };
  }

  const firstLetter = markers[0][1];
  if (firstLetter !== "A") {
    return { type: "short", stem: text, options: [] };
  }

  const options: string[] = [];
  for (let i = 0; i < markers.length; i++) {
    const marker = markers[i];
    const expected = optionLetter(i);
    if (marker[1] !== expected) break;

    const start = (marker.index ?? 0) + marker[0].length;
    const end = markers[i + 1]?.index ?? text.length;
    const option = text.slice(start, end).trim();
    if (!option) break;
    options.push(option);
  }

  if (options.length < 2) {
    return { type: "short", stem: text, options: [] };
  }

  const stemEnd = markers[0].index ?? 0;
  const cleanStem = text.slice(0, stemEnd).trim() || text;

  return { type: "choice", stem: cleanStem, options };
}

/**
 * 把「我的答案 / 正确答案」归一成选项字母数组，支持多选题。
 * `AC`、`A、C`、`A, C`、`选 A 和 C` 都会解析成 `["A", "C"]`；
 * 直接填写选项原文时，返回该选项对应的字母。
 */
export function optionKeys(answer: string, options: string[]): string[] {
  const text = (answer ?? "").trim();
  if (!text || options.length === 0) return [];

  const exact = options.findIndex((option) => option.trim() === text);
  if (exact >= 0) return [optionLetter(exact)];

  // 只取开头连续的大写选项字母，避免把答案说明里的普通单词误判成选项
  const match = text.match(
    /^(?:(?:我的答案|正确答案|答案|我选|选)\s*[:：]?\s*)?([A-H](?:[\s,，、/和及]*[A-H])*)/,
  );
  if (!match) return [];

  const keys: string[] = [];
  for (const letter of match[1]) {
    const index = OPTION_LETTERS.indexOf(letter);
    if (index < 0 || index >= options.length) continue;
    if (!keys.includes(letter)) keys.push(letter);
  }
  return keys.sort(
    (a, b) => OPTION_LETTERS.indexOf(a) - OPTION_LETTERS.indexOf(b),
  );
}

/** 点选 / 取消一个选项字母，返回排好序的答案串（如 `AC`） */
export function toggleOptionKey(
  answer: string,
  key: string,
  options: string[],
): string {
  const keys = optionKeys(answer, options);
  const next = keys.includes(key)
    ? keys.filter((k) => k !== key)
    : [...keys, key];
  return next
    .sort((a, b) => OPTION_LETTERS.indexOf(a) - OPTION_LETTERS.indexOf(b))
    .join("");
}
