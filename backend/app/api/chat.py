from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.response import ListData, ok
from app.schemas import (
    ApiResponse,
    ChatResumeIn,
    ChatSendIn,
    ChatSendOut,
    ChatSessionCreate,
    ChatSessionDetail,
    ChatSessionOut,
    ChatSessionUpdate,
    DeleteData,
)
from app.services import chat as chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/sessions", response_model=ApiResponse[ListData[ChatSessionOut]])
def list_sessions(db: Session = Depends(get_db)):
    return ok(ListData(items=chat_service.list_sessions(db)))


@router.post(
    "/sessions",
    response_model=ApiResponse[ChatSessionOut],
    status_code=201,
)
def create_session(payload: ChatSessionCreate, db: Session = Depends(get_db)):
    return ok(chat_service.create_session(db, payload), "创建成功")


@router.get(
    "/sessions/{session_id}",
    response_model=ApiResponse[ChatSessionDetail],
)
def get_session(session_id: int, db: Session = Depends(get_db)):
    return ok(chat_service.get_session(db, session_id))


@router.patch(
    "/sessions/{session_id}",
    response_model=ApiResponse[ChatSessionOut],
)
def update_session(
    session_id: int,
    payload: ChatSessionUpdate,
    db: Session = Depends(get_db),
):
    return ok(chat_service.update_session(db, session_id, payload))


@router.delete(
    "/sessions/{session_id}",
    response_model=ApiResponse[DeleteData],
)
def delete_session(session_id: int, db: Session = Depends(get_db)):
    deleted_id = chat_service.delete_session(db, session_id)
    return ok(DeleteData(id=deleted_id), "删除成功")


@router.post(
    "/sessions/{session_id}/messages",
    response_model=ApiResponse[ChatSendOut],
    status_code=201,
)
def send_message(
    session_id: int,
    payload: ChatSendIn,
    db: Session = Depends(get_db),
):
    return ok(chat_service.send_message(db, session_id, payload), "已回复")


@router.post(
    "/sessions/{session_id}/resume",
    response_model=ApiResponse[ChatSendOut],
    status_code=201,
)
def resume_message(
    session_id: int,
    payload: ChatResumeIn,
    db: Session = Depends(get_db),
):
    return ok(chat_service.resume_message(db, session_id, payload), "已处理")
