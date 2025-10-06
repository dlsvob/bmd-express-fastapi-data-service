"""
Upload Service - Handle parquet file uploads to filesystem storage.

This service manages uploading parquet files to the data directory,
organizing them into projects, and validating file integrity.
"""

from fastapi import HTTPException, UploadFile
from typing import List, Dict, Any, Optional
import os
import shutil
from pathlib import Path
import pyarrow.parquet as pq
from datetime import datetime
from settings import settings


class UploadService:
    """Service for managing parquet file uploads"""

    def __init__(self):
        self.base_path = settings.DATA_PATH
        self._ensure_base_path_exists()

    def _ensure_base_path_exists(self):
        """Ensure the base data path exists"""
        if not os.path.exists(self.base_path):
            print(f"📁 Creating data directory: {self.base_path}")
            os.makedirs(self.base_path, exist_ok=True)

    def _ensure_project_exists(self, project_name: str) -> str:
        """Ensure project directory exists and return path"""
        project_path = os.path.join(self.base_path, project_name)
        if not os.path.exists(project_path):
            os.makedirs(project_path, exist_ok=True)
            print(f"📁 Created project directory: {project_name}")
        return project_path

    def _validate_project_name(self, project_name: str):
        """Validate project name is safe for filesystem"""
        # Prevent directory traversal attacks
        if '..' in project_name or '/' in project_name or '\\' in project_name:
            raise HTTPException(400, "Invalid project name: cannot contain '..' or path separators")

        if not project_name or len(project_name) > 255:
            raise HTTPException(400, "Invalid project name: must be 1-255 characters")

        # Only allow alphanumeric, dash, underscore
        if not all(c.isalnum() or c in '-_' for c in project_name):
            raise HTTPException(400, "Invalid project name: only alphanumeric, dash, and underscore allowed")

    def _validate_filename(self, filename: str):
        """Validate filename is safe and is a parquet file"""
        if not filename.endswith('.parquet'):
            raise HTTPException(400, "Invalid file: must be a .parquet file")

        # Prevent directory traversal
        if '..' in filename or '/' in filename or '\\' in filename:
            raise HTTPException(400, "Invalid filename: cannot contain '..' or path separators")

        if len(filename) > 255:
            raise HTTPException(400, "Invalid filename: must be less than 255 characters")

    def _validate_parquet_file(self, filepath: str) -> Dict[str, Any]:
        """
        Validate that file is a valid parquet file and extract metadata.

        Returns:
            Dictionary with file metadata (row_count, columns, size, etc.)
        """
        try:
            # Read parquet metadata
            parquet_file = pq.ParquetFile(filepath)
            metadata = parquet_file.metadata
            schema = parquet_file.schema_arrow

            # Extract info
            file_info = {
                "valid": True,
                "row_count": metadata.num_rows,
                "num_row_groups": metadata.num_row_groups,
                "num_columns": metadata.num_columns,
                "columns": [field.name for field in schema],
                "file_size_bytes": os.path.getsize(filepath),
                "created_by": metadata.created_by if hasattr(metadata, 'created_by') else None,
                "format_version": metadata.format_version,
            }

            return file_info

        except Exception as e:
            raise HTTPException(400, f"Invalid parquet file: {str(e)}")

    async def upload_file(
        self,
        project_name: str,
        file: UploadFile,
        table_name: Optional[str] = None,
        overwrite: bool = False
    ) -> Dict[str, Any]:
        """
        Upload a parquet file to a project.

        Args:
            project_name: Name of the project (directory)
            file: Uploaded file
            table_name: Optional table name (extracted from filename if not provided)
            overwrite: Whether to overwrite existing file

        Returns:
            Upload result with file metadata
        """
        # Validate inputs
        self._validate_project_name(project_name)
        self._validate_filename(file.filename)

        # Ensure project directory exists
        project_path = self._ensure_project_exists(project_name)

        # Determine final filename
        filename = file.filename
        filepath = os.path.join(project_path, filename)

        # Check if file exists
        if os.path.exists(filepath) and not overwrite:
            raise HTTPException(409, f"File '{filename}' already exists in project '{project_name}'. Use overwrite=true to replace.")

        # Save file to temporary location first
        temp_path = filepath + '.tmp'
        try:
            # Write uploaded file
            with open(temp_path, 'wb') as f:
                content = await file.read()
                f.write(content)

            # Validate parquet file
            file_info = self._validate_parquet_file(temp_path)

            # Move to final location
            if os.path.exists(filepath):
                os.remove(filepath)  # Remove old file if overwriting
            shutil.move(temp_path, filepath)

            print(f"✅ Uploaded: {project_name}/{filename} ({file_info['row_count']} rows)")

            return {
                "success": True,
                "project_name": project_name,
                "filename": filename,
                "filepath": filepath,
                "table_name": table_name or self._extract_table_name(filename),
                "file_size_bytes": file_info['file_size_bytes'],
                "row_count": file_info['row_count'],
                "num_columns": file_info['num_columns'],
                "columns": file_info['columns'],
                "uploaded_at": datetime.now().isoformat()
            }

        except HTTPException:
            # Clean up temp file
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise
        except Exception as e:
            # Clean up temp file
            if os.path.exists(temp_path):
                os.remove(temp_path)
            raise HTTPException(500, f"Failed to upload file: {str(e)}")

    async def upload_multiple_files(
        self,
        project_name: str,
        files: List[UploadFile],
        overwrite: bool = False
    ) -> Dict[str, Any]:
        """
        Upload multiple parquet files to a project.

        Args:
            project_name: Name of the project
            files: List of uploaded files
            overwrite: Whether to overwrite existing files

        Returns:
            Summary of upload results
        """
        self._validate_project_name(project_name)

        results = []
        errors = []

        for file in files:
            try:
                result = await self.upload_file(project_name, file, overwrite=overwrite)
                results.append(result)
            except HTTPException as e:
                errors.append({
                    "filename": file.filename,
                    "error": e.detail,
                    "status_code": e.status_code
                })
            except Exception as e:
                errors.append({
                    "filename": file.filename,
                    "error": str(e),
                    "status_code": 500
                })

        return {
            "success": len(errors) == 0,
            "project_name": project_name,
            "uploaded": len(results),
            "failed": len(errors),
            "total": len(files),
            "files": results,
            "errors": errors if errors else None
        }

    def delete_file(self, project_name: str, filename: str) -> Dict[str, str]:
        """
        Delete a parquet file from a project.

        Args:
            project_name: Name of the project
            filename: Name of the file to delete

        Returns:
            Deletion result
        """
        self._validate_project_name(project_name)
        self._validate_filename(filename)

        filepath = os.path.join(self.base_path, project_name, filename)

        if not os.path.exists(filepath):
            raise HTTPException(404, f"File '{filename}' not found in project '{project_name}'")

        try:
            os.remove(filepath)
            print(f"🗑️  Deleted: {project_name}/{filename}")

            return {
                "success": True,
                "message": f"File '{filename}' deleted from project '{project_name}'",
                "project_name": project_name,
                "filename": filename
            }
        except Exception as e:
            raise HTTPException(500, f"Failed to delete file: {str(e)}")

    def delete_project(self, project_name: str, force: bool = False) -> Dict[str, str]:
        """
        Delete an entire project directory.

        Args:
            project_name: Name of the project
            force: If False, only delete if empty. If True, delete all contents.

        Returns:
            Deletion result
        """
        self._validate_project_name(project_name)

        project_path = os.path.join(self.base_path, project_name)

        if not os.path.exists(project_path):
            raise HTTPException(404, f"Project '{project_name}' not found")

        # Check if directory is empty
        if not force and os.listdir(project_path):
            raise HTTPException(400, f"Project '{project_name}' is not empty. Use force=true to delete all files.")

        try:
            shutil.rmtree(project_path)
            print(f"🗑️  Deleted project: {project_name}")

            return {
                "success": True,
                "message": f"Project '{project_name}' deleted",
                "project_name": project_name
            }
        except Exception as e:
            raise HTTPException(500, f"Failed to delete project: {str(e)}")

    def _extract_table_name(self, filename: str) -> str:
        """Extract table name from filename"""
        # Remove .parquet extension
        base = filename.replace('.parquet', '')

        # Handle bmdexpress_ prefix
        if base.startswith('bmdexpress_'):
            parts = base.replace('bmdexpress_', '').split('_')
            if parts:
                return self._camel_to_snake(parts[0])

        return self._camel_to_snake(base)

    def _camel_to_snake(self, name: str) -> str:
        """Convert camelCase to snake_case"""
        # Common BMDExpress table name mappings
        mappings = {
            'categoryAnalysisResults': 'category_analysis_results',
            'categoryAnalysisResultsSets': 'category_analysis_result_sets',
            'categoryIdentifiers': 'category_identifiers',
            'chiSquaredResults': 'chi_squared_results',
            'doseGroups': 'dose_groups',
            'doseResponseExperiments': 'dose_response_experiments',
            'prefilterResultSets': 'prefilter_result_sets',
            'prefilterResults': 'prefilter_results',
            'probeResponses': 'probe_responses',
            'probeStatResults': 'probe_stat_results',
            'referenceGeneAnnotations': 'reference_gene_annotations',
            'referenceGeneProbeStatResults': 'reference_gene_probe_stat_results',
            'referenceGenes': 'reference_genes',
            'statResults': 'stat_results',
            'umapReferences': 'umap_references',
            'bmdResults': 'bmd_results',
            'probes': 'probes',
            'projects': 'projects',
        }

        return mappings.get(name, name)


# Global instance
upload_service = UploadService()
