from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.response import PageData, ok
from app.schemas import (
    ApiResponse,
    DeleteData,
    MistakeCreate,
    MistakeOut,
    MistakeUpdate,
    ReviewCreate,
    ReviewOut,
    SummaryUpdate,
)
from app.services import mistakes as mistake_service

router = APIRouter(prefix="/mistakes", tags=["mistakes"])


@router.get("", response_model=ApiResponse[PageData[MistakeOut]])
def list_mistakes(
    subjectId: int | None = Query(default=None),
    chapterId: int | None = Query(default=None),
    status: Literal["active", "mastered", "all"] = Query(default="active"),
    createdFrom: date | None = Query(default=None),
    createdTo: date | None = Query(default=None),
    understoodFrom: date | None = Query(default=None),
    understoodTo: date | None = Query(default=None),
    sort: Literal["createdAt_desc", "understoodAt_desc"] = Query(default="createdAt_desc"),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    items, total = mistake_service.list_mistakes(
        db,
        subject_id=subjectId,
        chapter_id=chapterId,
        status=status,
        created_from=createdFrom,
        created_to=createdTo,
        understood_from=understoodFrom,
        understood_to=understoodTo,
        sort=sort,
        limit=limit,
        offset=offset,
    )
    return ok(PageData(items=items, total=total, limit=limit, offset=offset))


@router.get("/{mistake_id}", response_model=ApiResponse[MistakeOut])
def get_mistake(mistake_id: int, db: Session = Depends(get_db)):
    return ok(mistake_service.get_mistake(db, mistake_id))


@router.post("", response_model=ApiResponse[MistakeOut], status_code=201)
def create_mistake(payload: MistakeCreate, db: Session = Depends(get_db)):
    return ok(mistake_service.create_mistake(db, payload), "创建成功")


@router.patch("/{mistake_id}", response_model=ApiResponse[MistakeOut])
def update_mistake(
    mistake_id: int,
    payload: MistakeUpdate,
    db: Session = Depends(get_db),
):
    return ok(mistake_service.update_mistake(db, mistake_id, payload))


@router.delete("/{mistake_id}", response_model=ApiResponse[DeleteData])
def delete_mistake(mistake_id: int, db: Session = Depends(get_db)):
    deleted_id = mistake_service.soft_delete_mistake(db, mistake_id)
    return ok(DeleteData(id=deleted_id), "删除成功")


@router.put("/{mistake_id}/summaries", response_model=ApiResponse[MistakeOut])
def replace_summaries(
    mistake_id: int,
    payload: SummaryUpdate,
    db: Session = Depends(get_db),
):
    return ok(mistake_service.replace_summaries(db, mistake_id, payload), "保存成功")


@router.post("/{mistake_id}/master", response_model=ApiResponse[MistakeOut])
def mark_understood(mistake_id: int, db: Session = Depends(get_db)):
    return ok(mistake_service.mark_understood(db, mistake_id), "已掌握")


@router.post("/{mistake_id}/reviews", response_model=ApiResponse[ReviewOut], status_code=201)
def add_review(
    mistake_id: int,
    payload: ReviewCreate,
    db: Session = Depends(get_db),
):
    return ok(mistake_service.add_review(db, mistake_id, payload), "已记录")
