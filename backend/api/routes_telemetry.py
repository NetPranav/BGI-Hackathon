"""
Telemetry API routes — Phase 1.
Jetson pushes telemetry via POST, frontend polls or subscribes via WS.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import crud
from backend.database.session import get_db
from backend.communication.connection_manager import JetsonConnectionManager
from backend.telemetry.service import TelemetryService
from backend.websocket.manager import WSChannel, ws_manager

router = APIRouter(prefix="/api/telemetry", tags=["telemetry"])

_telemetry_service: TelemetryService | None = None
_connection_manager: JetsonConnectionManager | None = None


def set_telemetry_deps(service: TelemetryService, conn_mgr: JetsonConnectionManager):
    global _telemetry_service, _connection_manager
    _telemetry_service = service
    _connection_manager = conn_mgr


class TelemetryPayload(BaseModel):
    battery: float | None = None
    altitude: float | None = None
    velocity: list[float] | None = None
    yaw: float | None = None
    gps: dict | list | None = None
    flight_mode: str | None = None
    optical_flow_active: bool | None = None
    # Legacy fields
    speed: float | None = None
    heading: float | None = None
    mode: str | None = None


@router.post("")
async def receive_telemetry(
    payload: TelemetryPayload,
    db: AsyncSession = Depends(get_db),
):
    """Receive telemetry data from Jetson."""
    assert _telemetry_service is not None

    normalised = _telemetry_service.update(payload.model_dump())

    if _connection_manager:
        _connection_manager.heartbeat()

    # Telemetry is now buffered in TelemetryService and batched in a background task
    # to avoid DB locking and slow event loops.

    latest = _telemetry_service.get_latest()
    if latest:
        await ws_manager.broadcast_json(WSChannel.TELEMETRY, latest)

    return {"status": "ok"}


@router.get("/latest")
async def latest_telemetry():
    """Get the most recent telemetry snapshot."""
    assert _telemetry_service is not None
    data = _telemetry_service.get_latest()
    if data is None:
        return {"status": "no_data"}
    return data


@router.get("/history")
async def telemetry_history(
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    """Get telemetry history."""
    logs = await crud.get_telemetry_history(db, limit=limit)
    return [log.to_dict() for log in logs]
