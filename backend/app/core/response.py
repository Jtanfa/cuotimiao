from app.schemas import ApiResponse, ListData, PageData


def ok(data=None, msg: str = "ok") -> ApiResponse:
    return ApiResponse(code=0, msg=msg, data=data)


__all__ = ["ApiResponse", "ListData", "PageData", "ok"]
