"""Bound incoming uploads before multipart parsing and while processing."""
import asyncio

from starlette.formparsers import MultiPartException
from starlette.responses import JSONResponse

from .config import settings


class BodyTooLarge(MultiPartException):
    pass


class RequestLimits:
    def __init__(self, app):
        self.app = app
        self.uploads = asyncio.Semaphore(settings.UPLOAD_MAX_IN_FLIGHT)

    @staticmethod
    def rejection(status, code, message):
        return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        raw = headers.get(b"content-length")
        if raw is not None:
            try:
                length = int(raw)
                if length < 0:
                    raise ValueError
            except ValueError:
                await self.rejection(400, "invalid_content_length", "Content-Length 不合法")(scope, receive, send)
                return
            if length > settings.MAX_REQUEST_BYTES:
                await self.rejection(413, "request_too_large", "请求体超过上限")(scope, receive, send)
                return

        upload = scope["path"] == settings.API_PREFIX + "/voice/upload" and scope["method"] == "POST"
        if upload and self.uploads.locked():
            await self.rejection(503, "upload_busy", "音频上传繁忙，请稍后重试")(scope, receive, send)
            return
        if upload:
            await self.uploads.acquire()
        received = 0
        exceeded = False
        started = False

        async def bounded_receive():
            nonlocal received, exceeded
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > settings.MAX_REQUEST_BYTES:
                    exceeded = True
                    raise BodyTooLarge("请求体超过上限")
            return message

        async def bounded_send(message):
            nonlocal started
            if exceeded and not started:
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            try:
                await self.app(scope, bounded_receive, bounded_send)
            except BodyTooLarge:
                if not exceeded or started:
                    raise
            if exceeded and not started:
                await self.rejection(413, "request_too_large", "请求体超过上限")(scope, receive, send)
        finally:
            if upload:
                self.uploads.release()

