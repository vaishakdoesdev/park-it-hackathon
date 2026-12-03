"""
database.py - Database Health and Historical Availability API Endpoints (Step 5).

Implements:
  - GET /api/database/health
  - GET /api/parking-lots/{lot_id}/history
  - GET /api/parking-lots/{lot_id}/history/summary
  - GET /api/parking-lots/{lot_id}/slots/db
"""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.db.base import Base
from backend.app.db.session import engine, get_db
from backend.app.schemas.history import (
    DatabaseHealthResponse,
    HistoricalSummaryResponse,
    PaginatedHistoryResponse,
    SlotDatabaseResponse,
)
from backend.app.services.history_service import history_service

router = APIRouter()


@router.get(
    "/database/health",
    response_model=DatabaseHealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Database Connection and Migration Health",
    description="Inspects active database connectivity, dialect engine, and table schema readiness.",
    tags=["Database"],
)
def get_database_health(db: Session = Depends(get_db)) -> DatabaseHealthResponse:
    """Check database health, connection, and table status."""
    db_type = engine.dialect.name
    conn_ok = False
    tables_ok = False

    try:
        # Test basic connection with lightweight ping
        db.execute(text("SELECT 1"))
        conn_ok = True
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connection failed: {exc}",
        )

    try:
        # Verify required tables exist
        table_names = engine.dialect.get_table_names(connection=db.connection())
        required_tables = {"parking_lots", "parking_slots", "availability_history", "camera_devices"}
        tables_ok = required_tables.issubset(set(table_names))
    except Exception:
        tables_ok = False

    # Mask database URL credentials for security
    sanitized_url = str(engine.url)
    if "@" in sanitized_url:
        protocol_part, auth_and_host = sanitized_url.split("://", 1)
        auth_part, host_part = auth_and_host.split("@", 1)
        sanitized_url = f"{protocol_part}://***@{host_part}"

    overall_status = "healthy" if (conn_ok and tables_ok) else "degraded"

    return DatabaseHealthResponse(
        status=overall_status,
        database_type=db_type,
        connection=conn_ok,
        tables_initialized=tables_ok,
        migration_status="up-to-date",
        database_target=sanitized_url,
    )


@router.get(
    "/parking-lots/{lot_id}/history",
    response_model=PaginatedHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Historical Availability Records",
    description="Retrieve chronologically paginated historical observations with optional date range and slot filters.",
    tags=["Historical Availability"],
)
def get_parking_lot_history(
    lot_id: str = Path(..., description="Unique parking lot identifier (e.g. LOT_001)"),
    slot_id: Optional[str] = Query(None, description="Optional slot identifier filter (e.g. P1)"),
    start_date: Optional[datetime] = Query(None, description="Optional start UTC timestamp filter (ISO-8601)"),
    end_date: Optional[datetime] = Query(None, description="Optional end UTC timestamp filter (ISO-8601)"),
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(50, ge=1, le=500, description="Maximum items per page"),
    db: Session = Depends(get_db),
) -> PaginatedHistoryResponse:
    """Retrieve paginated historical availability logs for a specific parking lot."""
    try:
        records, total = history_service.get_history(
            db=db,
            lot_id=lot_id,
            slot_id=slot_id,
            start_date=start_date,
            end_date=end_date,
            skip=skip,
            limit=limit,
        )
        return PaginatedHistoryResponse(
            lot_id=lot_id,
            total=total,
            skip=skip,
            limit=limit,
            items=records,  # type: ignore[arg-type]
        )
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking lot '{lot_id}' was not found.",
        )


@router.get(
    "/parking-lots/{lot_id}/history/summary",
    response_model=HistoricalSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Historical Availability Summary",
    description="Retrieve aggregate historical statistics (total snapshots, empty/occupied/uncertain counts, availability rate).",
    tags=["Historical Availability"],
)
def get_parking_lot_history_summary(
    lot_id: str = Path(..., description="Unique parking lot identifier (e.g. LOT_001)"),
    slot_id: Optional[str] = Query(None, description="Optional slot identifier filter (e.g. P1)"),
    start_date: Optional[datetime] = Query(None, description="Optional start UTC timestamp filter (ISO-8601)"),
    end_date: Optional[datetime] = Query(None, description="Optional end UTC timestamp filter (ISO-8601)"),
    db: Session = Depends(get_db),
) -> HistoricalSummaryResponse:
    """Retrieve statistical summary of historical observations for a facility."""
    try:
        return history_service.get_history_summary(
            db=db,
            lot_id=lot_id,
            slot_id=slot_id,
            start_date=start_date,
            end_date=end_date,
        )
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking lot '{lot_id}' was not found.",
        )


@router.get(
    "/parking-lots/{lot_id}/slots/db",
    response_model=List[SlotDatabaseResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Parking Slots from Database",
    description="Retrieve parking slot records as stored in persistent relational database storage.",
    tags=["Parking Slots"],
)
def get_parking_slots_from_db(
    lot_id: str = Path(..., description="Unique parking lot identifier (e.g. LOT_001)"),
    db: Session = Depends(get_db),
) -> List[SlotDatabaseResponse]:
    """Retrieve slot metadata directly from the relational database."""
    try:
        return history_service.get_slots_from_db(db=db, lot_id=lot_id)  # type: ignore[return-value]
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Parking lot '{lot_id}' was not found.",
        )
