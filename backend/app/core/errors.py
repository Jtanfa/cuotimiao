from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas import ApiResponse

logger = logging.getLogger(__name__)


class BusinessError(Exception):
    def __init__(
        self,
        code: int,
        msg: str,
        http_status: int = 400,
        data=None,
    ) -> None:
        self.code = code
        self.msg = msg
        self.http_status = http_status
        self.data = data
        super().__init__(msg)


HTTP_CODE_MAP = {
    400: 40000,
    401: 40100,
    403: 40300,
    404: 40400,
    405: 40500,
    409: 40900,
    422: 42200,
    429: 42900,
    500: 50000,
    504: 50400,
}


def _response(code: int, msg: str, data=None, status_code: int = 200) -> JSONResponse:
    payload = ApiResponse(code=code, msg=msg, data=data)
    return JSONResponse(status_code=status_code, content=jsonable_encoder(payload))


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(BusinessError)
    async def business_error_handler(_: Request, exc: BusinessError):
        return _response(exc.code, exc.msg, exc.data, exc.http_status)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_: Request, exc: RequestValidationError):
        errors = []
        for item in exc.errors():
            location = [str(part) for part in item.get("loc", []) if part not in ("body", "query", "path")]
            errors.append(
                {
                    "field": ".".join(location) or "body",
                    "message": item.get("msg", "参数不合法"),
                }
            )
        return _response(42200, "参数校验失败", {"errors": errors}, 422)

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_: Request, exc: StarletteHTTPException):
        code = HTTP_CODE_MAP.get(exc.status_code, 40000 if exc.status_code < 500 else 50000)
        msg = exc.detail if isinstance(exc.detail, str) else "请求失败"
        return _response(code, msg, None, exc.status_code)

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_: Request, exc: Exception):
        logger.exception("未处理异常", exc_info=exc)
        return _response(50000, "服务器内部错误", None, 500)
