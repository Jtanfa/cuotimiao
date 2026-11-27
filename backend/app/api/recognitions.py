from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.response import ok
from app.schemas import ApiResponse, RecognitionData
from app.services import recognition as recognition_service

router = APIRouter(prefix="/recognitions", tags=["recognitions"])


@router.post("", response_model=ApiResponse[RecognitionData])
def recognize(
    subjectId: int = Form(...),
    chapterId: int = Form(...),
    image: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    image_bytes = image.file.read() if image else None
    mime = image.content_type if image else None
    filename = image.filename if image else None
    data = recognition_service.recognize(
        db,
        subject_id=subjectId,
        chapter_id=chapterId,
        image_bytes=image_bytes,
        mime=mime,
        filename=filename,
    )
    return ok(data)
