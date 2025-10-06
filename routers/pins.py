from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
from services.pin_service import PinService
from services.db_service import db_service
from models.responses import PinListResponse, ValidationResponse

router = APIRouter(prefix="/pins", tags=["pins"])

@router.get("/")
def list_pins():
    """List available DuckDB pins"""
    pins = PinService.list_pins()
    return {
        "pins": pins,
        "total_count": len(pins),
        "pins_available": PinService.is_pins_available()
    }

@router.get("/all")
def list_all_pins():
    """List all pins regardless of file type"""
    pins = PinService.list_all_pins()
    return {
        "pins": pins,
        "total_count": len(pins),
        "pins_available": PinService.is_pins_available()
    }

@router.get("/detailed")
def get_detailed_pins():
    """Get detailed information for all pins"""
    pins = PinService.get_detailed_pins()
    return {
        "pins": pins,
        "total_count": len(pins),
        "pins_available": PinService.is_pins_available()
    }

@router.get("/{pin_name:path}/info")
def get_pin_info(pin_name: str):
    """Get detailed information about a specific pin"""
    return PinService.get_pin_info(pin_name)

@router.get("/{pin_name:path}/validate")
def validate_pin(pin_name: str):
    """Validate that a pin exists and contains a .duckdb file"""
    validation_result = PinService.validate_pin(pin_name)
    return ValidationResponse(**validation_result)

@router.get("/{pin_name:path}/table-names")
def get_pin_table_names(pin_name: str):
    """Get table names for a specific pin without maintaining connection"""
    try:
        table_names = db_service.get_table_names_for_pin(pin_name)
        return {
            "pin_name": pin_name,
            "table_names": table_names,
            "table_count": len(table_names)
        }
    except Exception as e:
        raise HTTPException(500, f"Failed to get table names for pin {pin_name}: {str(e)}")