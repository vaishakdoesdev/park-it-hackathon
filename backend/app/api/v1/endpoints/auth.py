"""
auth.py - Google Identity Services (GIS) ID Token Verification Endpoint.
"""

import logging
import uuid
from typing import Any, Dict
from fastapi import APIRouter, HTTPException, status
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from google.auth.exceptions import GoogleAuthError

from backend.app.core.config import settings
from backend.app.schemas.auth import (
    GoogleAuthRequest,
    GoogleAuthResponse,
    UserProfileResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/google",
    response_model=GoogleAuthResponse,
    status_code=status.HTTP_200_OK,
    summary="Verify Google Identity Services Credential",
    description="Cryptographically verifies Google ID Token JWT using google-auth. Never uses insecure bypasses.",
)
def verify_google_credential(payload: GoogleAuthRequest) -> GoogleAuthResponse:
    """
    Cryptographically verify the Google ID token.
    Validates token signature, expiration, issuer, and audience (if configured).
    """
    token_str = payload.credential.strip()
    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Credential token string is required.",
        )

    try:
        # Cryptographic verification via Google's public certs
        id_info = id_token.verify_oauth2_token(
            token_str,
            google_requests.Request(),
            audience=settings.GOOGLE_CLIENT_ID if settings.GOOGLE_CLIENT_ID else None,
        )

        user_sub = id_info.get("sub")
        if not user_sub:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token does not contain a valid Google user ID ('sub').",
            )

        user_profile = UserProfileResponse(
            id=str(user_sub),
            email=id_info.get("email"),
            name=id_info.get("name") or id_info.get("email", "Google User"),
            picture=id_info.get("picture"),
        )

        session_token = f"parklink_gis_{uuid.uuid4().hex}"
        logger.info("Successfully verified Google ID token for user: %s (%s)", user_profile.id, user_profile.email)

        return GoogleAuthResponse(
            token=session_token,
            user=user_profile,
            is_new_user=False,
        )

    except (ValueError, GoogleAuthError) as exc:
        logger.warning("Google ID token verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Google authentication failed: {str(exc)}",
        )
    except Exception as exc:
        logger.error("Unexpected error verifying Google ID token: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unable to verify Google authentication token.",
        )
