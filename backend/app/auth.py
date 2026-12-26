"""Firebase ID token verification with explicit local demo fallback."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from fastapi import Depends, HTTPException, Request, status

from .config import Settings


@dataclass(frozen=True)
class AuthenticatedUser:
    uid: str
    email: str
    role: str
    mode: Literal["firebase", "demo_local"]


def init_firebase(settings: Settings) -> bool:
    """Initialize firebase-admin when credentials or project ID are configured."""
    if not (settings.firebase_credentials_path or settings.firebase_project_id):
        return False
    import firebase_admin
    from firebase_admin import credentials

    if firebase_admin._apps:
        return True

    options = {"projectId": settings.firebase_project_id} if settings.firebase_project_id else None
    if settings.firebase_credentials_path:
        cred = credentials.Certificate(settings.firebase_credentials_path)
        firebase_admin.initialize_app(cred, options=options)
    else:
        firebase_admin.initialize_app(options=options)
    return True


async def get_current_user(request: Request) -> AuthenticatedUser:
    settings: Settings = request.app.state.settings
    firebase_ready: bool = request.app.state.firebase_ready
    auth_header = request.headers.get("Authorization", "")

    if firebase_ready:
        if not auth_header.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing Bearer token. Please sign in.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = auth_header.removeprefix("Bearer ").strip()
        try:
            from firebase_admin import auth as fb_auth

            decoded = fb_auth.verify_id_token(token)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid or expired authentication token: {exc}",
                headers={"WWW-Authenticate": "Bearer"},
            ) from None
        return AuthenticatedUser(
            uid=decoded["uid"],
            email=decoded.get("email") or f"{decoded['uid']}@firebase.user",
            role=decoded.get("role", "researcher"),
            mode="firebase",
        )

    if settings.allow_demo_mode:
        # Demo identity when Firebase credentials are not configured locally.
        return AuthenticatedUser(
            uid="local-demo-user",
            email="demo.researcher@local.invalid",
            role="researcher",
            mode="demo_local",
        )

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Authentication service is not configured.",
    )
