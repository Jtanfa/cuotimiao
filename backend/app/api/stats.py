from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.response import ok
from app.schemas import ApiResponse, StatsOut
from app.services import stats as stats_service

router = APIRouter(tags=["stats"])


@router.get("/stats", response_model=ApiResponse[StatsOut])
def get_stats(
    subjectId: int = Query(...),
    chapterId: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    return ok(stats_service.get_stats(db, subjectId, chapterId))
