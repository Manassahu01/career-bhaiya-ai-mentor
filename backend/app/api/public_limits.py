"""Bound anonymous request bytes and hold generation slots through the final SSE frame."""

import asyncio
from threading import BoundedSemaphore

from starlette.responses import JSONResponse

GENERATION_PATHS = {"/api/chat", "/api/chat/stream", "/api/career-plan"}


class PublicRequestLimits:
    def __init__(self, app, concurrent: int, body_limit: int):
        if concurrent < 1 or body_limit < 1:
            raise ValueError("Public request limits must be positive")
        self.app = app
        self.slots = BoundedSemaphore(concurrent)
        self.body_limit = body_limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT", "PATCH", "DELETE"}:
            return await self.app(scope, receive, send)

        async def reject(status, code, message):
            response = JSONResponse({"error": {"code": code, "message": message}}, status_code=status)
            await response(scope, receive, send)

        generation = scope["path"].rstrip("/") in GENERATION_PATHS
        if generation and not self.slots.acquire(blocking=False):
            return await reject(429, "rate_limit_exceeded", "The assistant is busy. Please try again shortly.")
        try:
            body = bytearray()
            try:
                async with asyncio.timeout(15):
                    while True:
                        event = await receive()
                        if event["type"] == "http.disconnect":
                            return
                        chunk = event.get("body", b"")
                        if len(body) + len(chunk) > self.body_limit:
                            return await reject(413, "body_too_large", "This request is too large. Shorten the message or history.")
                        body.extend(chunk)
                        if not event.get("more_body"):
                            break
            except TimeoutError:
                return await reject(408, "request_timeout", "The request took too long. Please try again.")

            pending = True

            async def replay():
                nonlocal pending
                if pending:
                    pending = False
                    return {"type": "http.request", "body": bytes(body), "more_body": False}
                return await receive()

            await self.app(scope, replay, send)
        finally:
            if generation:
                self.slots.release()
