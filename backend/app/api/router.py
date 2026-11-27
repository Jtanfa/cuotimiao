from fastapi import APIRouter

from app.api import mistakes, recognitions, stats, subjects

api_router = APIRouter()
api_router.include_router(subjects.router)
api_router.include_router(mistakes.router)
api_router.include_router(stats.router)
api_router.include_router(recognitions.router)
