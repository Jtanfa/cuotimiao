from __future__ import annotations

import re
import unicodedata

OPTION_LETTERS = list("ABCDEFGH")

OPTION_MARKER = re.compile(r"(?:^|[\s\n（(])([A-H])\s*[.．、)）]\s*")
ANSWER_PREFIX = re.compile(
    r"^(?:(?:我的答案|正确答案|答案|我选|选)\s*[:：]?\s*)?"
    r"([A-H](?:[\s,，、/和及]*[A-H])*)"
)


def option_letter(index: int) -> str:
    return OPTION_LETTERS[index] if index < len(OPTION_LETTERS) else str(index + 1)


def detect_question(stem: str) -> dict:
    """从题干中拆出选择题选项；至少两个从 A 开始的连续选项才算选择题。"""
    text = stem or ""
    markers = list(OPTION_MARKER.finditer(text))
    if len(markers) < 2 or markers[0].group(1) != "A":
        return {"type": "short", "stem": text, "options": []}

    options: list[str] = []
    for index, marker in enumerate(markers):
        if marker.group(1) != option_letter(index):
            break
        start = marker.end()
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        option = text[start:end].strip()
        if not option:
            break
        options.append(option)

    if len(options) < 2:
        return {"type": "short", "stem": text, "options": []}

    clean_stem = text[: markers[0].start()].strip() or text
    return {"type": "choice", "stem": clean_stem, "options": options}


def clean_option_text(value: str) -> str:
    text = (value or "").strip()
    text = re.sub(r"^[A-H]\s*[.．、)）]\s*", "", text, flags=re.IGNORECASE)
    return text.strip()


def normalize_keys(keys: list[str], options: list[str]) -> list[str]:
    result: list[str] = []
    for raw in keys or []:
        key = str(raw).strip().upper()
        if len(key) != 1 or key not in OPTION_LETTERS:
            continue
        index = OPTION_LETTERS.index(key)
        if index >= len(options):
            continue
        if key not in result:
            result.append(key)
    return sorted(result, key=OPTION_LETTERS.index)


def option_keys(answer: str, options: list[str]) -> list[str]:
    """把「AC」「A、C」「选 A 和 C」「B. scanned」归一成选项字母。"""
    text = unicodedata.normalize("NFKC", answer or "").strip()
    if not text or not options:
        return []

    normalized_options = [unicodedata.normalize("NFKC", item).strip() for item in options]
    for index, option in enumerate(normalized_options):
        if option and option == text:
            return [option_letter(index)]

    match = ANSWER_PREFIX.match(text)
    keys: list[str] = []
    if match:
        for letter in match.group(1):
            if letter in OPTION_LETTERS:
                index = OPTION_LETTERS.index(letter)
                if index < len(options) and letter not in keys:
                    keys.append(letter)

    if keys:
        return sorted(keys, key=OPTION_LETTERS.index)

    # 答案直接写了选项原文时，反查字母
    matched: list[str] = []
    for index, option in enumerate(normalized_options):
        if option and option in text:
            matched.append(option_letter(index))
    return sorted(set(matched), key=OPTION_LETTERS.index)
