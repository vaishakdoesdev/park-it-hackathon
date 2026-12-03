"""
parking_slots.py - Parking slot data structures and file utilities for PARKLINK.

Provides functions to load, validate, format, and save parking slot definitions
for the computer vision pipeline.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from calibration import (
        DEFAULT_SLOTS_PATH,
        get_next_slot_id,
        load_parking_slots,
        save_parking_slots,
        validate_all_slots,
        validate_slot,
    )
except ImportError:
    from vision.calibration import (
        DEFAULT_SLOTS_PATH,
        get_next_slot_id,
        load_parking_slots,
        save_parking_slots,
        validate_all_slots,
        validate_slot,
    )

__all__ = [
    "DEFAULT_SLOTS_PATH",
    "load_parking_slots",
    "save_parking_slots",
    "validate_slot",
    "validate_all_slots",
    "get_next_slot_id",
]
