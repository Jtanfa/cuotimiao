from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.response import ListData, ok
from app.schemas import ApiResponse, ChapterCreate, ChapterOut, SubjectCreate, SubjectOut
from app.services import subjects as subject_service

router = APIRouter(prefix="/subjects", tags=["subjects"])


@router.get("", response_model=ApiResponse[ListData[SubjectOut]])
def list_subjects(db: Session = Depends(get_db)):
    return ok(ListData(items=subject_service.list_subjects(db)))


@router.post("", response_model=ApiResponse[SubjectOut], status_code=201)
def create_subject(payload: SubjectCreate, db: Session = Depends(get_db)):
    return ok(subject_service.create_subject(db, payload.name, payload.icon), "创建成功")


@router.get("/{subject_id}/chapters", response_model=ApiResponse[ListData[ChapterOut]])
def list_chapters(subject_id: int, db: Session = Depends(get_db)):
    return ok(ListData(items=subject_service.list_chapters(db, subject_id)))


@router.post(
    "/{subject_id}/chapters",
    response_model=ApiResponse[ChapterOut],
    status_code=201,
)
def create_chapter(subject_id: int, payload: ChapterCreate, db: Session = Depends(get_db)):
    return ok(subject_service.create_chapter(db, subject_id, payload.name), "创建成功")
