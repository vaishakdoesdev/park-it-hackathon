"""
history.py - Pydantic Schemas for Database Health and Historical Availability (Step 5).
"""

from datetime import datetime
from typing import Any, List, Optional
from pydantic import BaseModel, Field


class DatabaseHealthResponse(BaseModel):
    """Database connectivity and migration status."""
    status: str = Field(..., description="Overall health state ('healthy' or 'unhealthy')")
    database_type: str = Field(..., description="Underlying database engine (e.g. 'sqlite', 'postgresql')")
    connection: bool = Field(..., description="Whether a live database query successfully executed")
    tables_initialized: bool = Field(..., description="Whether required tables are provisioned")
    migration_status: str = Field(..., description="Schema migration alignment state")
    database_target: str = Field(..., description="Sanitized connection target location")


class HistoricalRecordResponse(BaseModel):
    """Single historical occupancy observation record."""
    id: int = Field(..., description="Unique record identifier")
    parking_lot_id: str = Field(..., description="Associated parking lot ID")
    slot_id: str = Field(..., description="Associated slot bay ID")
    status: str = Field(..., description="Recorded occupancy state (EMPTY, OCCUPIED, UNCERTAIN)")
    confidence: Optional[float] = Field(None, ge=0.0, le=1.0, description="Detection confidence score")
    change_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Visual difference score")
    recorded_at: datetime = Field(..., description="UTC timestamp of the observation")

    model_config = {"from_attributes": True}


class PaginatedHistoryResponse(BaseModel):
    """Paginated list of historical occupancy records."""
    lot_id: str = Field(..., description="Associated parking lot identifier")
    total: int = Field(..., ge=0, description="Total matching records count")
    skip: int = Field(0, ge=0, description="Offset index")
    limit: int = Field(50, ge=1, description="Page limit count")
    items: List[HistoricalRecordResponse] = Field(default_factory=list, description="Historical observation items")


class HistoricalSummaryResponse(BaseModel):
    """Aggregated historical statistics across a given time window."""
    lot_id: str = Field(..., description="Target parking lot identifier")
    slot_id: Optional[str] = Field(None, description="Optional slot identifier filter")
    total_snapshots: int = Field(..., ge=0, description="Total recorded observation snapshots in window")
    empty_observations: int = Field(..., ge=0, description="Count of observations where status was EMPTY")
    occupied_observations: int = Field(..., ge=0, description="Count of observations where status was OCCUPIED")
    uncertain_observations: int = Field(..., ge=0, description="Count of observations where status was UNCERTAIN")
    historical_availability_percentage: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Historical availability rate percentage over observations",
    )
    start_date: Optional[datetime] = Field(None, description="Filter start date (if applied)")
    end_date: Optional[datetime] = Field(None, description="Filter end date (if applied)")


class SlotDatabaseResponse(BaseModel):
    """Slot metadata record as stored in the persistent database."""
    id: int = Field(..., description="Database record ID")
    parking_lot_id: str = Field(..., description="Parent lot identifier")
    slot_id: str = Field(..., description="Slot bay identifier (e.g. P1)")
    status: str = Field(..., description="Latest known occupancy status")
    created_at: datetime = Field(..., description="Record creation UTC timestamp")
    updated_at: datetime = Field(..., description="Record update UTC timestamp")

    model_config = {"from_attributes": True}
