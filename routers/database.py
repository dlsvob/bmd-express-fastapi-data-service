from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from services.db_service import db_service
from models.responses import ConnectionInfo, TablesResponse, SchemaResponse

router = APIRouter(prefix="/connect", tags=["database"])

@router.post("/pin/{pin_name:path}")
def connect_to_pin(pin_name: str):
    """Connect to a DuckDB file from a pin"""
    return db_service.connect_to_pin(pin_name)

@router.get("/disconnect")
def disconnect():
    """Disconnect from current database"""
    return db_service.disconnect()

@router.get("/info")
def get_connection_info():
    """Get current connection information"""
    return ConnectionInfo(**db_service.get_connection_info())

@router.get("/tables")
def get_tables():
    """List all tables in the current database"""
    tables = db_service.get_tables()
    connection_info = db_service.get_connection_info()
    return TablesResponse(
        tables=tables,
        database_path=connection_info.get("database_path"),
        pin_name=connection_info.get("pin_name")
    )

@router.get("/schema/{table_name}")
def get_table_schema(table_name: str):
    """Get schema information for a specific table"""
    schema_info = db_service.get_table_schema(table_name)
    return SchemaResponse(**schema_info)

@router.get("/count/{table_name}")
def get_table_count(table_name: str):
    """Get row count for a specific table"""
    return db_service.get_table_count(table_name)

@router.get("/sample/{table_name}")
def get_table_sample(table_name: str, limit: int = 100):
    """Get a sample of rows from a specific table"""
    return {
        "table_name": table_name,
        "sample_data": db_service.get_table_sample(table_name, limit),
        "limit": limit
    }

@router.get("/summary")
def get_database_summary():
    """Get summary information about the current database"""
    return db_service.get_database_summary()

@router.get("/projects")
def get_projects():
    """Get all projects from the database"""
    return {
        "projects": db_service.get_projects()
    }

@router.get("/category-analysis-results")
def get_category_analysis_results():
    """Get all category analysis results sets from the database"""
    return {
        "category_analysis_results": db_service.get_category_analysis_results_sets()
    }