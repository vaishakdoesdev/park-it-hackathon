"""
admin_auth.py - Simple, single-account HMAC-signed session authentication for PARKIT Admin.

Uses environment-configured ADMIN_USERNAME and ADMIN_PASSWORD, HTTP-only cookies
with configurable Secure / SameSite attributes (for local dev and Tailscale Serve HTTPS),
and zero user-management or OAuth overhead.
"""

import base64
import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional

from fastapi import Cookie, Header, HTTPException, WebSocket, status

from backend.app.core.config import settings


def verify_admin_credentials(username: str, password: str) -> bool:
    """Constant-time check against configured single-admin environment credentials."""
    expected_user = settings.ADMIN_USERNAME or ""
    expected_pass = settings.ADMIN_PASSWORD or ""
    if not expected_user or not expected_pass:
        return False
    user_ok = hmac.compare_digest(username.encode("utf-8"), expected_user.encode("utf-8"))
    pass_ok = hmac.compare_digest(password.encode("utf-8"), expected_pass.encode("utf-8"))
    return user_ok and pass_ok


def create_session_token(username: str, ttl_seconds: Optional[int] = None) -> str:
    """Create an HMAC-SHA256 signed session token containing username and expiration."""
    now = int(time.time())
    ttl = ttl_seconds if ttl_seconds is not None else settings.SESSION_EXPIRE_SECONDS
    payload = {"sub": username, "iat": now, "exp": now + ttl}
    payload_bytes = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_bytes).decode("ascii").rstrip("=")

    sig = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")
    return f"{payload_b64}.{sig_b64}"


def verify_session_token(token: Optional[str]) -> Optional[Dict[str, Any]]:
    """Verify signature and expiration of an admin session token. Returns payload or None."""
    if not token or "." not in token:
        return None
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            settings.SECRET_KEY.encode("utf-8"),
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        expected_sig_b64 = base64.urlsafe_b64encode(expected_sig).decode("ascii").rstrip("=")
        if not hmac.compare_digest(sig_b64, expected_sig_b64):
            return None

        padding = "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64 + padding).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        if payload.get("sub") != settings.ADMIN_USERNAME:
            return None
        return payload
    except Exception:
        return None


def _extract_bearer(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def require_admin_session(
    session_cookie: Optional[str] = Cookie(None, alias=settings.SESSION_COOKIE_NAME),
    authorization: Optional[str] = Header(None, alias="Authorization"),
) -> Dict[str, Any]:
    """FastAPI dependency enforcing an authenticated admin session via HTTP-only cookie or Bearer token."""
    token = session_cookie or _extract_bearer(authorization)
    payload = verify_session_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required or session expired.",
        )
    return payload


def verify_admin_websocket(websocket: WebSocket) -> Optional[Dict[str, Any]]:
    """Validate admin session from WebSocket cookie or Authorization header."""
    token = websocket.cookies.get(settings.SESSION_COOKIE_NAME)
    if not token:
        token = _extract_bearer(websocket.headers.get("authorization"))
    return verify_session_token(token)
