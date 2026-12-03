"""
Pydantic Schemas Package.
"""

from backend.app.schemas.availability import (
    LotAvailabilityResponse,
    LotAvailabilitySummaryResponse,
    SlotAvailabilityDetail,
)
from backend.app.schemas.history import (
    DatabaseHealthResponse,
    HistoricalRecordResponse,
    HistoricalSummaryResponse,
    PaginatedHistoryResponse,
    SlotDatabaseResponse,
)
from backend.app.schemas.parking import (
    ParkingLotBase,
    ParkingLotDetailResponse,
    ParkingSlotResponse,
    Point,
    NormalizedPoint,
)
from backend.app.schemas.vision import (
    CameraStatusResponse,
    SlotDetectionResult,
    VisionControlResponse,
    VisionDetectionsResponse,
)

__all__ = [
    "ParkingLotBase",
    "ParkingLotDetailResponse",
    "ParkingSlotResponse",
    "Point",
    "NormalizedPoint",
    "CameraStatusResponse",
    "SlotDetectionResult",
    "VisionControlResponse",
    "VisionDetectionsResponse",
    "LotAvailabilityResponse",
    "LotAvailabilitySummaryResponse",
    "SlotAvailabilityDetail",
    "DatabaseHealthResponse",
    "HistoricalRecordResponse",
    "HistoricalSummaryResponse",
    "PaginatedHistoryResponse",
    "SlotDatabaseResponse",
]
