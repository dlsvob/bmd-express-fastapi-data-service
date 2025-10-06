"""
Metadata Router - REST API endpoints for project metadata management.

Provides both read and write access to metadata about uploaded parquet files.
"""

from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from services.project_metadata_service import metadata_service

router = APIRouter(prefix="/metadata", tags=["metadata"])


# ==================== REQUEST MODELS ====================

class SessionCreate(BaseModel):
    """Request model for creating a new session"""
    session_guid: str
    project_name: str
    description: Optional[str] = None
    created_by: Optional[str] = None

    # User-entered metadata fields
    study_type: Optional[str] = None
    organism: Optional[str] = None
    tissue: Optional[str] = None
    treatment: Optional[str] = None
    dose_units: Optional[str] = None
    notes: Optional[str] = None


class ParquetFileCreate(BaseModel):
    """Request model for adding a parquet file"""
    session_id: int
    content_guid: str
    content_url: str
    table_name: str
    display_name: Optional[str] = None
    description: Optional[str] = None
    row_count: Optional[int] = None
    file_size_bytes: Optional[int] = None
    tags: Optional[List[str]] = []


class SessionUpdate(BaseModel):
    """Request model for updating session metadata"""
    description: Optional[str] = None
    study_type: Optional[str] = None
    organism: Optional[str] = None
    tissue: Optional[str] = None
    treatment: Optional[str] = None
    dose_units: Optional[str] = None
    notes: Optional[str] = None


# ==================== WRITE ENDPOINTS ====================

@router.post("/sessions", response_model=Dict[str, Any])
def create_session(session: SessionCreate):
    """
    Create a new upload session with metadata.

    This is typically called at the start of an upload workflow from Java.
    """
    try:
        session_id = metadata_service.create_session(session.dict())
        return {
            "session_id": session_id,
            "session_guid": session.session_guid,
            "message": "Session created successfully"
        }
    except Exception as e:
        raise HTTPException(500, f"Failed to create session: {str(e)}")


@router.post("/files", response_model=Dict[str, Any])
def add_parquet_file(file: ParquetFileCreate):
    """
    Add metadata for an uploaded parquet file.

    Called after each parquet file is uploaded to Posit Connect.
    """
    try:
        file_data = file.dict(exclude={'tags'})
        file_id = metadata_service.add_parquet_file(file_data)

        # Add tags if provided
        if file.tags:
            for tag in file.tags:
                metadata_service.tag_file(file_id, tag)

        return {
            "file_id": file_id,
            "table_name": file.table_name,
            "message": "File metadata added successfully"
        }
    except Exception as e:
        raise HTTPException(500, f"Failed to add file metadata: {str(e)}")


@router.put("/sessions/{session_guid}", response_model=Dict[str, str])
def update_session(session_guid: str, updates: SessionUpdate):
    """
    Update session metadata.

    Allows users to edit metadata after upload.
    """
    try:
        # Filter out None values
        update_dict = {k: v for k, v in updates.dict().items() if v is not None}

        if not update_dict:
            return {"message": "No updates provided"}

        metadata_service.update_session(session_guid, update_dict)
        return {"message": "Session updated successfully"}
    except Exception as e:
        raise HTTPException(500, f"Failed to update session: {str(e)}")


@router.post("/files/{file_id}/tags", response_model=Dict[str, str])
def tag_file(file_id: int, tag_name: str):
    """
    Add a tag to a parquet file.

    Tags can be used for categorization and filtering.
    """
    try:
        metadata_service.tag_file(file_id, tag_name)
        return {"message": f"Tagged file {file_id} with '{tag_name}'"}
    except Exception as e:
        raise HTTPException(500, f"Failed to tag file: {str(e)}")


# ==================== READ ENDPOINTS ====================

@router.get("/sessions", response_model=List[Dict[str, Any]])
def list_sessions(limit: int = 100, offset: int = 0):
    """
    List all upload sessions, most recent first.

    Returns session metadata including file counts.
    """
    try:
        return metadata_service.list_sessions(limit, offset)
    except Exception as e:
        raise HTTPException(500, f"Failed to list sessions: {str(e)}")


@router.get("/sessions/{session_guid}", response_model=Dict[str, Any])
def get_session(session_guid: str):
    """
    Get detailed information about a specific session.
    """
    try:
        session = metadata_service.get_session(session_guid)
        if not session:
            raise HTTPException(404, f"Session '{session_guid}' not found")
        return session
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to get session: {str(e)}")


@router.get("/sessions/{session_guid}/files", response_model=List[Dict[str, Any]])
def get_session_files(session_guid: str):
    """
    Get all parquet files in a session.

    Includes file metadata and tags.
    """
    try:
        return metadata_service.get_session_files(session_guid)
    except Exception as e:
        raise HTTPException(500, f"Failed to get session files: {str(e)}")


@router.get("/files/search", response_model=List[Dict[str, Any]])
def search_files(
    table_name: Optional[str] = None,
    tags: Optional[str] = None,
    project_name: Optional[str] = None
):
    """
    Search for parquet files by various criteria.

    Args:
        table_name: Partial match on table name
        tags: Comma-separated list of tags
        project_name: Partial match on project name

    Returns:
        List of matching files with metadata
    """
    try:
        tag_list = tags.split(',') if tags else None
        return metadata_service.search_files(
            table_name=table_name,
            tags=tag_list,
            project_name=project_name
        )
    except Exception as e:
        raise HTTPException(500, f"Failed to search files: {str(e)}")


@router.get("/tags", response_model=List[Dict[str, Any]])
def get_all_tags():
    """
    Get all available tags with usage counts.

    Useful for building UI filters and tag selectors.
    """
    try:
        return metadata_service.get_all_tags()
    except Exception as e:
        raise HTTPException(500, f"Failed to get tags: {str(e)}")


@router.get("/stats", response_model=Dict[str, Any])
def get_stats():
    """
    Get database statistics.

    Returns counts and totals for sessions, files, tags, and storage.
    """
    try:
        return metadata_service.get_stats()
    except Exception as e:
        raise HTTPException(500, f"Failed to get stats: {str(e)}")


@router.get("/health", response_model=Dict[str, str])
def health_check():
    """
    Check if metadata service is operational.
    """
    try:
        stats = metadata_service.get_stats()
        return {
            "status": "healthy",
            "message": f"Metadata service operational with {stats['total_sessions']} sessions"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "message": str(e)
        }