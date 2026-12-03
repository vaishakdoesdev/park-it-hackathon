"""
auth.py - Pydantic Schemas for Authentication and Google GIS Credential Verification.
"""

from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class GoogleAuthRequest(BaseModel):
    """Payload sent by frontend Google Identity Services (GIS) button."""
    credential: str = Field(..., min_length=10, description="Signed Google JWT ID Token string")


class UserProfileResponse(BaseModel):
    """Authenticated user profile metadata."""
    id: str = Field(..., description="Unique subject ID from Google")
    email: Optional[str] = Field(None, description="User email address")
    name: Optional[str] = Field(None, description="User full name")
    picture: Optional[str] = Field(None, description="Profile avatar picture URL")


class GoogleAuthResponse(BaseModel):
    """Response returned upon successful cryptographic verification of Google ID token."""
    token: str = Field(..., description="Session authentication bearer token")
    user: UserProfileResponse = Field(..., description="Verified user profile")
    is_new_user: bool = Field(default=False, description="Flag indicating newly registered account")
