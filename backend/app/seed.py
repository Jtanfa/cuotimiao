from __future__ import annotations

import argparse
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.time import now_utc
from app.models import (
    Chapter,
    Mistake,
    MistakeSummary,
    RecognitionJob,
    RecognitionSample,
    ReviewLog,
    Subject,
)
from app.question import detect_question, option_keys
from app.seed_data import MISTAKES, RECOGNITION_SAMPLES, SUBJECTS


def clear_all(db: Session) -> None:
    db.execute(delete(RecognitionJob))
    db.execute(delete(ReviewLog))
    db.execute(delete(MistakeSummary))
    db.execute(delete(Mistake))
    db.execute(delete(RecognitionSample))
    db.execute(delete(Chapter))
    db.execute(delete(Subject))
    db.commit()


def seed(db: Session, force: bool = False) -> None:
    if force:
        clear_all(db)

    count = db.scalar(select(func.count(Subject.id))) or 0
    if count > 0:
        print("已有数据，跳过种子数据。需要重置请使用 --force")
        return

    now = now_utc()
    subject_map: dict[str, Subject] = {}
    chapter_map: dict[tuple[int, str], Chapter] = {}

    for subject_index, item in enumerate(SUBJECTS):
        subject = Subject(name=item["name"], icon=item["icon"], sort_order=subject_index)
        db.add(subject)
        db.flush()
        subject_map[subject.name] = subject
        for chapter_index, chapter_name in enumerate(item["chapters"]):
            chapter = Chapter(
                subject_id=subject.id,
                name=chapter_name,
                sort_order=chapter_index,
            )
            db.add(chapter)
            db.flush()
            chapter_map[(subject.id, chapter.name)] = chapter

    for subject_name, items in MISTAKES.items():
        subject = subject_map[subject_name]
        for item in items:
            chapter = chapter_map[(subject.id, item["chapter"])]
            detected = detect_question(item["stem"])
            qtype = detected["type"]
            options = detected["options"]
            my_answer = item["myAnswer"]
            correct_answer = item["correctAnswer"]
            if qtype == "choice":
                my_keys = option_keys(my_answer, options)
                correct_keys = option_keys(correct_answer, options)
                if not my_keys or not correct_keys:
                    qtype = "short"
                    options = []
                else:
                    my_answer = "".join(my_keys)
                    correct_answer = "".join(correct_keys)

            created_at = now - timedelta(
                days=item.get("daysAgo", 0),
                hours=item.get("hoursAgo", 0),
            )
            understood = bool(item.get("understood", False))
            understood_at = None
            if understood:
                understood_at = min(created_at + timedelta(days=1), now - timedelta(hours=1))

            summaries = item.get("summaries", [])
            summary_updated_at = (
                created_at + timedelta(minutes=4 * max(0, len(summaries) - 1))
                if summaries
                else None
            )

            mistake = Mistake(
                subject_id=subject.id,
                chapter_id=chapter.id,
                topic=item["topic"],
                stem=detected["stem"] if qtype == "choice" else item["stem"],
                type=qtype,
                options=options,
                my_answer=my_answer,
                correct_answer=correct_answer,
                understood=understood,
                understood_at=understood_at,
                summary_updated_at=summary_updated_at,
                created_at=created_at,
                updated_at=created_at,
                meta={},
            )
            db.add(mistake)
            db.flush()

            for summary_index, text in enumerate(summaries):
                db.add(
                    MistakeSummary(
                        mistake_id=mistake.id,
                        text=text,
                        sort_order=summary_index,
                        created_at=created_at + timedelta(minutes=4 * summary_index),
                        updated_at=created_at + timedelta(minutes=4 * summary_index),
                    )
                )

    for sample in RECOGNITION_SAMPLES:
        subject = subject_map.get(sample["subject"]) if sample["subject"] else None
        chapter = None
        if subject and sample.get("chapter"):
            chapter = chapter_map[(subject.id, sample["chapter"])]

        detected = detect_question(sample["stem"])
        qtype = detected["type"]
        options = detected["options"]
        my_answer = sample["myAnswer"]
        correct_answer = sample["correctAnswer"]
        if qtype == "choice":
            my_keys = option_keys(my_answer, options)
            correct_keys = option_keys(correct_answer, options)
            if not my_keys or not correct_keys:
                qtype = "short"
                options = []
            else:
                my_answer = "".join(my_keys)
                correct_answer = "".join(correct_keys)

        db.add(
            RecognitionSample(
                subject_id=subject.id if subject else None,
                chapter_id=chapter.id if chapter else None,
                topic=sample["topic"],
                stem=detected["stem"] if qtype == "choice" else sample["stem"],
                type=qtype,
                options=options,
                my_answer=my_answer,
                correct_answer=correct_answer,
                created_at=now,
                updated_at=now,
            )
        )

    db.commit()
    print(
        f"种子数据完成：{len(SUBJECTS)} 个科目，"
        f"{sum(len(items) for items in MISTAKES.values())} 道错题，"
        f"{len(RECOGNITION_SAMPLES)} 条识别样例"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="写入错题喵种子数据")
    parser.add_argument("--force", action="store_true", help="清空现有数据后重新写入")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        seed(db, force=args.force)
    finally:
        db.close()


if __name__ == "__main__":
    main()
