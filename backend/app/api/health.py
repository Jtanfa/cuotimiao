from fastapi import APIRouter

from app.core.config import get_settings
from app.core.response import ok
from app.core.time import format_local, now_utc
from app.schemas import ApiResponse, HealthData

router = APIRouter(tags=["health"])


@router.get("/health", response_model=ApiResponse[HealthData])
def health():
    settings = get_settings()
    return ok(
        HealthData(
            status="ok",
            version=settings.app_version,
            time=format_local(now_utc()) or "",
        )
    )
