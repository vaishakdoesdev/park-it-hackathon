"""
Core application utilities: configuration, logging, and error handling.
"""

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.core.errors import register_exception_handlers

__all__ = ["settings", "logger", "register_exception_handlers"]
