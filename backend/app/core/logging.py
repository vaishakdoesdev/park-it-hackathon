"""
logging.py - Centralized Logging Configuration.

Sets up structured, clean console logging for the PARKLINK backend service.
"""

import logging
import sys
from typing import Optional


def setup_logging(level: Optional[str] = "INFO") -> logging.Logger:
    """Configure root and application loggers."""
    log_format = "[%(levelname)s] %(asctime)s - %(name)s - %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"

    numeric_level = getattr(logging, (level or "INFO").upper(), logging.INFO)

    logging.basicConfig(
        level=numeric_level,
        format=log_format,
        datefmt=date_format,
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )

    logger = logging.getLogger("parklink.backend")
    logger.setLevel(numeric_level)
    return logger


logger = setup_logging()
