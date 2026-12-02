"""统一错误响应：code / message / trace_id / retryable / details。"""
import uuid
from fastapi import Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str,
                 retryable: bool = False, details: dict | None = None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retryable = retryable
        self.details = details
        super().__init__(message)


def error_response(status_code: int, code: str, message: str,
                   retryable: bool = False, details: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "trace_id": uuid.uuid4().hex,
                "retryable": retryable,
                "details": details or {},
            }
        },
    )


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message, exc.retryable, exc.details)
