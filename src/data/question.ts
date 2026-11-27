/** 题型：简答题保持原有样式，选择题额外展示全部选项 */
export type QuestionType = "choice" | "short";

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
 * 把「我的答案 / 正确答案」归一成选项字母。
 * 支持 `B`、`B.`、`B（...）`、`选 B` 以及直接填写选项原文。
 */
export function optionKey(answer: string, options: string[]): string | null {
  const text = (answer ?? "").trim();
  if (!text || options.length === 0) return null;

  const exact = options.findIndex((option) => option.trim() === text);
  if (exact >= 0) return optionLetter(exact);

  const match = text.match(/^(?:选\s*)?([A-H])(?:\s*[.．、)）(（:：]|\s|$)/i);
  if (!match) return null;

  const index = OPTION_LETTERS.indexOf(match[1].toUpperCase());
  return index >= 0 && index < options.length ? optionLetter(index) : null;
}
