"""Authentication (/api/auth/*) and user-scoped workspace sync (/api/workspace/*) routes."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse

from app.api.dependencies import get_current_user, get_optional_user, get_workspace_service
from app.core.exceptions import CareerAssistantError
from app.schemas.workspace import (
    AuthLoginRequest,
    AuthRegisterRequest,
    AuthResponse,
    AuthUserSummary,
    ConversationsSyncRequest,
    RoadmapSyncRequest,
    SavedResourcesSyncRequest,
    WorkspaceProfilePayload,
    WorkspaceStateResponse,
)
from app.services.workspace_service import AUTH_COOKIE_NAME, SESSION_TTL_DAYS, WorkspaceService

router = APIRouter(tags=["workspace"])


def _set_auth_cookie(response: Response, raw_token: str, request: Request) -> None:
    response.set_cookie(
        key=AUTH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        max_age=SESSION_TTL_DAYS * 86400,
        path="/",
    )


def _extract_raw_token(request: Request) -> str | None:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    cookie_token = request.cookies.get(AUTH_COOKIE_NAME, "").strip()
    return cookie_token or None


@router.post("/api/auth/register", response_model=AuthResponse)
def register_account(
    payload: AuthRegisterRequest,
    request: Request,
    response: Response,
    workspace_service: Annotated[WorkspaceService, Depends(get_workspace_service)],
):
    try:
        user, token = workspace_service.register_user(
            email=payload.email,
            password=payload.password,
            display_name=payload.display_name,
        )
    except CareerAssistantError as exc:
        return JSONResponse(status_code=exc.status_code, content={"success": False, "error": exc.as_dict(), "detail": exc.message})

    _set_auth_cookie(response, token, request)
    return AuthResponse(authenticated=True, user=user, access_token=token)


@router.post("/api/auth/login", response_model=AuthResponse)
def login_account(
    payload: AuthLoginRequest,
    request: Request,
    response: Response,
    workspace_service: Annotated[WorkspaceService, Depends(get_workspace_service)],
):
    try:
        user, token = workspace_service.login_user(email=payload.email, password=payload.password)
    except CareerAssistantError as exc:
        return JSONResponse(status_code=exc.status_code, content={"success": False, "error": exc.as_dict(), "detail": exc.message})

    _set_auth_cookie(response, token, request)
    return AuthResponse(authenticated=True, user=user, access_token=token)


@router.post("/api/auth/logout")
def logout_account(
    request: Request,
    response: Response,
    workspace_service: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    workspace_service.revoke_token(_extract_raw_token(request))
    response.delete_cookie(key=AUTH_COOKIE_NAME, path="/")
    return {"success": True, "authenticated": False}


@router.get("/api/auth/me", response_model=AuthResponse)
def get_auth_status(
    user: Annotated[AuthUserSummary | None, Depends(get_optional_user)],
) -> AuthResponse:
    return AuthResponse(authenticated=(user is not None), user=user)


@router.get("/api/workspace/state", response_model=WorkspaceStateResponse)
def read_workspace_state(
    user: Annotated[AuthUserSummary, Depends(get_current_user)],
    workspace_service: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    return workspace_service.get_workspace_state(user.id)


@router.put("/api/workspace/profile")
def update_workspace_profile(
    payload: WorkspaceProfilePayload,
    user: Annotated[AuthUserSummary, Depends(get_current_user)],
    workspace_service: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    updated = workspace_service.save_profile(user.id, payload)
    return {"success": True, "profile": updated}


@router.put("/api/workspace/roadmap")
def sync_workspace_roadmap(
    payload: RoadmapSyncRequest,
    user: Annotated[AuthUserSummary, Depends(get_current_user)],
    workspace_service: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    saved = workspace_service.replace_roadmap(user.id, payload.tasks)
    return {"success": True, "tasks": saved}


@router.put("/api/workspace/saved")
def sync_workspace_saved(
    payload: SavedResourcesSyncRequest,
    user: Annotated[AuthUserSummary, Depends(get_current_user)],
    workspace_service: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    saved = workspace_service.replace_saved(
        user.id,
        resource_ids=payload.resource_ids,
        insights=payload.insights,
    )
    return {"success": True, **saved}


@router.put("/api/workspace/conversations")
def sync_workspace_conversations(
    payload: ConversationsSyncRequest,
    user: Annotated[AuthUserSummary, Depends(get_current_user)],
    workspace_service: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    saved = workspace_service.replace_conversations(user.id, payload.conversations)
    return {"success": True, "conversations": saved}


@router.delete("/api/workspace/data")
def clear_workspace_data(
    user: Annotated[AuthUserSummary, Depends(get_current_user)],
    workspace_service: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    workspace_service.clear_user_workspace_data(user.id)
    return {"success": True}


@router.delete("/api/workspace/account")
def delete_workspace_account(
    response: Response,
    user: Annotated[AuthUserSummary, Depends(get_current_user)],
    workspace_service: Annotated[WorkspaceService, Depends(get_workspace_service)],
) -> dict[str, Any]:
    workspace_service.delete_user_account(user.id)
    response.delete_cookie(key=AUTH_COOKIE_NAME, path="/")
    return {"success": True, "deleted": True}
