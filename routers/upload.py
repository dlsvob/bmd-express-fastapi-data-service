"""
Upload Router - REST API endpoints for uploading parquet files.

Provides endpoints for uploading, validating, and managing parquet files
in the filesystem storage.
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from typing import List, Optional
from services.upload_service import upload_service

router = APIRouter(prefix="/upload", tags=["upload"])


@router.post("/{project_name}/file")
async def upload_file(
    project_name: str,
    file: UploadFile = File(..., description="Parquet file to upload"),
    table_name: Optional[str] = Form(None, description="Optional table name override"),
    overwrite: bool = Form(False, description="Overwrite existing file")
):
    """
    Upload a single parquet file to a project.

    The file will be validated as a proper parquet file before being saved.
    If the project doesn't exist, it will be created automatically.

    **Example:**
    ```bash
    curl -X POST "http://localhost:8000/upload/my-project/file" \\
      -F "file=@probes.parquet" \\
      -F "overwrite=false"
    ```
    """
    return await upload_service.upload_file(
        project_name=project_name,
        file=file,
        table_name=table_name,
        overwrite=overwrite
    )


@router.post("/{project_name}/files")
async def upload_multiple_files(
    project_name: str,
    files: List[UploadFile] = File(..., description="Multiple parquet files to upload"),
    overwrite: bool = Form(False, description="Overwrite existing files")
):
    """
    Upload multiple parquet files to a project at once.

    All files will be validated before any are saved. If any file is invalid,
    the entire upload will be rejected.

    **Example:**
    ```bash
    curl -X POST "http://localhost:8000/upload/my-project/files" \\
      -F "files=@probes.parquet" \\
      -F "files=@dose_response_experiments.parquet" \\
      -F "files=@bmd_results.parquet" \\
      -F "overwrite=false"
    ```
    """
    return await upload_service.upload_multiple_files(
        project_name=project_name,
        files=files,
        overwrite=overwrite
    )


@router.delete("/{project_name}/file/{filename}")
def delete_file(
    project_name: str,
    filename: str
):
    """
    Delete a specific parquet file from a project.

    **Example:**
    ```bash
    curl -X DELETE "http://localhost:8000/upload/my-project/file/probes.parquet"
    ```
    """
    return upload_service.delete_file(project_name, filename)


@router.delete("/{project_name}")
def delete_project(
    project_name: str,
    force: bool = False
):
    """
    Delete an entire project directory.

    By default, only empty projects can be deleted. Use force=true to delete
    all files in the project.

    **Example:**
    ```bash
    # Delete empty project
    curl -X DELETE "http://localhost:8000/upload/my-project"

    # Force delete with all files
    curl -X DELETE "http://localhost:8000/upload/my-project?force=true"
    ```
    """
    return upload_service.delete_project(project_name, force)


@router.post("/{project_name}/validate-file")
async def validate_file(
    project_name: str,
    file: UploadFile = File(..., description="Parquet file to validate (not saved)")
):
    """
    Validate a parquet file without saving it.

    Useful for checking if a file is valid before uploading.

    **Example:**
    ```bash
    curl -X POST "http://localhost:8000/upload/my-project/validate-file" \\
      -F "file=@probes.parquet"
    ```
    """
    import tempfile
    import os

    # Save to temp file for validation
    temp_fd, temp_path = tempfile.mkstemp(suffix='.parquet')
    try:
        # Write file
        content = await file.read()
        os.write(temp_fd, content)
        os.close(temp_fd)

        # Validate
        file_info = upload_service._validate_parquet_file(temp_path)

        return {
            "valid": True,
            "filename": file.filename,
            "message": "File is a valid parquet file",
            "metadata": file_info
        }
    except HTTPException as e:
        return {
            "valid": False,
            "filename": file.filename,
            "message": e.detail,
            "error": str(e)
        }
    except Exception as e:
        return {
            "valid": False,
            "filename": file.filename,
            "message": "Failed to validate file",
            "error": str(e)
        }
    finally:
        # Clean up temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)
