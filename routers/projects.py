"""
Projects Router - Filesystem-based data access endpoints.

Provides access to projects stored in Dokku persistent storage mounts.
Alternative to PIN-based access for non-Posit Connect deployments.
"""

from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
from services.filesystem_service import filesystem_service
from services.db_service import db_service
from models.responses import ValidationResponse

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("/")
def list_projects():
    """List available projects in the filesystem"""
    projects = filesystem_service.list_projects()
    return {
        "projects": projects,
        "total_count": len(projects),
        "data_path": filesystem_service.base_path
    }


@router.get("/{project_name}/info")
def get_project_info(project_name: str):
    """Get detailed information about a specific project"""
    return filesystem_service.get_project_info(project_name)


@router.get("/{project_name}/validate")
def validate_project(project_name: str):
    """Validate that a project exists and contains usable data files"""
    validation_result = filesystem_service.validate_project(project_name)
    return ValidationResponse(**validation_result)


@router.get("/{project_name}/table-names")
def get_project_table_names(project_name: str):
    """Get table names for a specific project"""
    try:
        # First try to get from parquet filenames
        table_names = filesystem_service.get_table_names_from_parquet_files(project_name)

        if not table_names:
            # Fallback: connect to DuckDB if exists
            try:
                duckdb_path = filesystem_service.get_duckdb_path(project_name)
                import duckdb
                temp_conn = duckdb.connect(duckdb_path, read_only=True)
                try:
                    tables_result = temp_conn.execute("SHOW TABLES").fetchall()
                    table_names = [row[0] for row in tables_result]
                finally:
                    temp_conn.close()
            except HTTPException:
                pass

        return {
            "project_name": project_name,
            "table_names": table_names,
            "table_count": len(table_names)
        }
    except Exception as e:
        raise HTTPException(500, f"Failed to get table names for project {project_name}: {str(e)}")


@router.post("/{project_name}/connect")
def connect_to_project(project_name: str):
    """Connect to a project from the filesystem"""
    return db_service.connect_to_project(project_name)
