"""Rejects oversized request bodies before they are parsed."""

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import error_response

UPLOAD_PATH = "/documents/upload"
DEFAULT_BODY_LIMIT = 64 * 1024
MULTIPART_OVERHEAD = 64 * 1024  # boundaries and part headers around the file


class BodySizeLimitMiddleware:
    """Checks Content-Length, which the server enforces against the real body.

    Bodies sent without a Content-Length (chunked) have no known size up front,
    so they are refused instead of being buffered.
    """

    def __init__(self, app: ASGIApp, max_upload_bytes: int) -> None:
        self.app = app
        self.upload_limit = max_upload_bytes + MULTIPART_OVERHEAD

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        limit = self.upload_limit if scope["path"] == UPLOAD_PATH else DEFAULT_BODY_LIMIT
        content_length = headers.get("content-length", "0")

        if "transfer-encoding" in headers:
            response = error_response(411, "length_required", "Content-Length is required")
        elif not content_length.isdecimal():
            response = error_response(400, "bad_request", "Invalid Content-Length")
        elif int(content_length) > limit:
            response = error_response(413, "request_too_large", "Request body is too large")
        else:
            await self.app(scope, receive, send)
            return
        await response(scope, receive, send)
