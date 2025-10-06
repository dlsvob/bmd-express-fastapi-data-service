from fastapi import APIRouter
import duckdb
from services.pin_service import PinService
from services.db_service import db_service
from models.responses import HealthResponse, VersionResponse

router = APIRouter(tags=["health"])

@router.get("/")
def root():
    """Service info and status"""
    connection_info = db_service.get_connection_info()
    return {
        "service": "BMD Express DuckDB Pin Service",
        "version": "1.0.0",
        "status": "running",
        "pins_available": PinService.is_pins_available(),
        "current_connection": connection_info
    }

@router.get("/health")
def health():
    """Health check endpoint"""
    connection_info = db_service.get_connection_info()
    return HealthResponse(
        status="ok" if PinService.is_pins_available() else "degraded",
        message=f"Pins available: {PinService.is_pins_available()}, DB connected: {connection_info['connected']}"
    )

@router.get("/version")
def get_version():
    """Get service and dependency versions"""
    return VersionResponse(
        version="1.0.0",
        duckdb_version=duckdb.__version__,
        pins_available=PinService.is_pins_available()
    )