from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List
from services.db_service import db_service
from services.filesystem_service import filesystem_service
from models.responses import ConnectionInfo, TablesResponse, SchemaResponse
import os
import glob

router = APIRouter(prefix="/connect", tags=["database"])

@router.get("/available-databases")
def get_available_databases():
    """List all available .duckdb files in the data directory (non-recursive for performance)"""
    data_path = filesystem_service.base_path

    databases = []

    # Only search immediate subdirectories and root for better performance
    try:
        # Search root directory
        for file in glob.glob(os.path.join(data_path, "*.duckdb")):
            if os.path.isfile(file):
                file_stat = os.stat(file)
                databases.append({
                    "name": os.path.basename(file),
                    "path": os.path.basename(file),
                    "full_path": file,
                    "size_bytes": file_stat.st_size,
                    "modified": file_stat.st_mtime
                })
    except Exception as e:
        print(f"Error scanning root directory: {e}")

    return {
        "databases": databases,
        "count": len(databases),
        "data_path": data_path
    }

@router.post("/database/{database_name}")
def connect_to_database(database_name: str):
    """Connect to a .duckdb file by name"""
    data_path = filesystem_service.base_path
    db_path = os.path.join(data_path, database_name)

    if not os.path.exists(db_path):
        raise HTTPException(404, f"Database file not found: {database_name}")

    if not db_path.endswith('.duckdb'):
        raise HTTPException(400, "File must be a .duckdb file")

    # Use db_service to connect
    import duckdb

    # Close existing connection
    if db_service.conn:
        db_service.conn.close()

    try:
        db_service.conn = duckdb.connect(db_path, read_only=True)
        db_service.current_project_name = database_name
        db_service.current_pin_name = None
        db_service.current_db_path = db_path
        db_service.current_mode = 'filesystem_duckdb'
        db_service.parquet_files = {}

        # Get table info
        tables_result = db_service.conn.execute("SHOW TABLES").fetchall()
        table_count = len(tables_result)

        return {
            "connected": True,
            "mode": "filesystem_duckdb",
            "database_name": database_name,
            "database_path": db_path,
            "table_count": table_count,
            "tables": [row[0] for row in tables_result[:10]]
        }
    except Exception as e:
        raise HTTPException(500, f"Failed to connect to database: {str(e)}")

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