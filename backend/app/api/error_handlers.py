"""Centralized FastAPI exception handlers preserving privacy and API error envelopes."""

from __future__ import annotations

import re

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger, new_request_id

log = get_logger("placement")


def register_exception_handlers(app: FastAPI) -> None:
    """Attach structured 422, HTTP, and 500 error handlers that never echo submitted student values."""

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        detail = [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        fields = sorted({".".join(str(p) for p in e["loc"] if p != "body") or "body" for e in exc.errors()})
        if request.url.path == "/api/chat":
            req_id = new_request_id()
            first_msg = detail[0]["msg"] if detail and isinstance(detail[0].get("msg"), str) else "Invalid chat request payload."
            clean_msg = re.sub(r"^Value error,\s*", "", first_msg)
            chat_msg = f"Invalid chat request ({', '.join(fields)}): {clean_msg}."
            log.warning(
                "chat_request_failed request_id=%s stage=validation model=none retry_attempt=0 attempt=0/0 "
                "http_status=422 error_category=invalid_input exception_type=RequestValidationError "
                "fields=%s duration_ms=0.0",
                req_id,
                ",".join(fields),
            )
            return JSONResponse(
                status_code=422,
                headers={"X-Request-ID": req_id},
                content={
                    "success": False,
                    "detail": detail,
                    "error": {"code": "invalid_input", "message": chat_msg, "fields": fields},
                },
            )
        return JSONResponse(
            status_code=422,
            content={
                "detail": detail,
                "error": {
                    "code": "invalid_input",
                    "message": "One or more inputs are missing or outside the accepted range.",
                    "fields": fields,
                },
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        code = {404: "not_found", 405: "method_not_allowed", 422: "invalid_input"}.get(exc.status_code, "http_error")
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "error": {"code": code, "message": str(exc.detail)}},
        )

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        log.error("Unhandled %s while serving %s", type(exc).__name__, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "error": {"code": "internal_error", "message": "The request could not be processed."},
                "detail": "The request could not be processed.",
            },
        )
