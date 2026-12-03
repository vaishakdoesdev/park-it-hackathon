"""
config.py - Centralized Application Settings.

Loads configuration from environment variables and .env file using Pydantic Settings.
"""

from typing import Any, List, Optional, Union
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Determine backend directory root
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Application settings schema with default values and type validation."""
    
    # Project Info
    PROJECT_NAME: str = "PARKIT Smart Parking Backend"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"

    # Server Configuration
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # API Documentation URLs
    DOCS_URL: str = "/docs"
    REDOC_URL: str = "/redoc"
    OPENAPI_URL: str = "/openapi.json"

    # CORS Configuration
    BACKEND_CORS_ORIGINS: List[str] = ["*"]
    FRONTEND_ORIGIN: Optional[str] = None

    # Admin Single-Account Authentication & Session Settings
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "parkit-admin-change-me"
    SECRET_KEY: str = "change-this-secret-key-in-production"
    SESSION_COOKIE_NAME: str = "parkit_admin_session"
    SESSION_COOKIE_SECURE: bool = False
    SESSION_COOKIE_SAMESITE: str = "lax"
    SESSION_EXPIRE_SECONDS: int = 86400

    # Camera & Upload Settings
    CAMERA_SOURCE: Optional[str] = None
    UPLOAD_DIRECTORY: Path = BACKEND_DIR / "uploads"
    MAX_UPLOAD_SIZE_BYTES: int = 5 * 1024 * 1024

    # Database Foundation (SQLite & SQLAlchemy ready for Step 5)
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'parkit.db').as_posix()}"

    # Parking Slot Data Source & Default Lot Settings
    PARKING_SLOTS_FILE: Path = BACKEND_DIR.parent / "vision" / "parking_slots.json"
    DEFAULT_LOT_ID: str = "LOT_001"
    DEFAULT_LOT_NAME: str = "Main Miniature Parking Facility"
    DEFAULT_CAMERA_ID: str = "CAM_01"

    # Availability Engine Settings (Step 4)
    DETECTION_FRESHNESS_SECONDS: float = 10.0

    # Historical Availability Recording Settings (Step 5)
    HISTORY_RECORD_ON_CHANGE: bool = True
    HISTORY_SNAPSHOT_INTERVAL_SECONDS: float = 60.0

    # Default Lot Geolocation Metadata
    DEFAULT_LOT_LATITUDE: Optional[float] = 12.3015
    DEFAULT_LOT_LONGITUDE: Optional[float] = 76.6410
    DEFAULT_LOT_ADDRESS: Optional[str] = "PARKIT Hardware Node 1, JLB Road, Chamarajapuram, Mysuru, Karnataka 570005"

    # Google OAuth Settings
    GOOGLE_CLIENT_ID: Optional[str] = None

    # Stripe Test Payment Settings (Step 8)
    STRIPE_SECRET_KEY: Optional[str] = None
    STRIPE_PUBLISHABLE_KEY: Optional[str] = None
    STRIPE_WEBHOOK_SECRET: Optional[str] = None
    STRIPE_CURRENCY: str = "usd"
    STRIPE_SUCCESS_URL: str = "http://127.0.0.1:8000/dashboard?payment_status=success&session_id={CHECKOUT_SESSION_ID}"
    STRIPE_CANCEL_URL: str = "http://127.0.0.1:8000/dashboard?payment_status=cancelled"

    @property
    def is_stripe_configured(self) -> bool:
        """Return True if a valid non-placeholder Stripe secret key is configured."""
        k = self.STRIPE_SECRET_KEY
        return bool(
            k
            and k.strip()
            and not k.startswith("your_")
            and not k.startswith("sk_test_placeholder")
        )

    @field_validator("PARKING_SLOTS_FILE", mode="before")
    @classmethod
    def resolve_slots_file(cls, v: Any) -> Path:
        if isinstance(v, (str, Path)):
            p = Path(v)
            if not p.is_absolute():
                p = (BACKEND_DIR / p).resolve()
            return p
        return BACKEND_DIR.parent / "vision" / "parking_slots.json"

    @field_validator("UPLOAD_DIRECTORY", mode="before")
    @classmethod
    def resolve_upload_dir(cls, v: Any) -> Path:
        if isinstance(v, (str, Path)):
            p = Path(v)
            if not p.is_absolute():
                p = (BACKEND_DIR / p).resolve()
            return p
        return BACKEND_DIR / "uploads"

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return v
        return ["*"]

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
