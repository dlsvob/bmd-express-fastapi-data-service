"""
Filesystem Service - Direct access to parquet files from mounted storage.

This service provides an alternative to PIN-based access, reading parquet files
directly from a filesystem path (e.g., Dokku storage mount).
"""

from fastapi import HTTPException
from typing import List, Dict, Any, Optional
import os
import glob
from pathlib import Path
import duckdb


class FilesystemService:
    """Service for managing direct filesystem access to parquet files"""

    def __init__(self, base_path: str = None):
        """
        Initialize filesystem service.

        Args:
            base_path: Root directory containing data files (projects/sessions)
                      If None, uses DATA_PATH from environment or './data'
        """
        self.base_path = base_path or os.getenv('DATA_PATH', './data')
        self._ensure_base_path_exists()

    def _ensure_base_path_exists(self):
        """Ensure the base data path exists"""
        if not os.path.exists(self.base_path):
            print(f"⚠️  Warning: Data path does not exist: {self.base_path}")
            print(f"    Creating directory...")
            os.makedirs(self.base_path, exist_ok=True)

    @staticmethod
    def is_filesystem_available() -> bool:
        """Check if filesystem mode is available (always True)"""
        return True

    def list_projects(self) -> List[Dict[str, Any]]:
        """
        List available projects (directories) in the base path.

        Returns list of projects with their metadata.
        """
        try:
            if not os.path.exists(self.base_path):
                return []

            projects = []
            for item in os.listdir(self.base_path):
                item_path = os.path.join(self.base_path, item)

                if os.path.isdir(item_path):
                    # Count files in this project
                    duckdb_files = glob.glob(os.path.join(item_path, "*.duckdb"))
                    parquet_files = glob.glob(os.path.join(item_path, "*.parquet"))

                    # Get directory stats
                    stat_info = os.stat(item_path)

                    project_info = {
                        "name": item,
                        "path": item_path,
                        "has_duckdb": len(duckdb_files) > 0,
                        "has_parquet": len(parquet_files) > 0,
                        "duckdb_files": [os.path.basename(f) for f in duckdb_files],
                        "parquet_files": [os.path.basename(f) for f in parquet_files],
                        "file_count": len(duckdb_files) + len(parquet_files),
                        "modified": stat_info.st_mtime
                    }
                    projects.append(project_info)

            # Sort by modified time, most recent first
            projects.sort(key=lambda x: x['modified'], reverse=True)
            return projects

        except Exception as e:
            raise HTTPException(500, f"Failed to list projects: {str(e)}")

    def get_project_info(self, project_name: str) -> Dict[str, Any]:
        """
        Get detailed information about a specific project.

        Args:
            project_name: Name of the project directory

        Returns:
            Project metadata including file details
        """
        project_path = os.path.join(self.base_path, project_name)

        if not os.path.exists(project_path):
            raise HTTPException(404, f"Project '{project_name}' not found")

        if not os.path.isdir(project_path):
            raise HTTPException(400, f"'{project_name}' is not a directory")

        try:
            # Find all data files
            duckdb_files = glob.glob(os.path.join(project_path, "*.duckdb"))
            parquet_files = glob.glob(os.path.join(project_path, "*.parquet"))

            # Get file details
            duckdb_details = []
            for filepath in duckdb_files:
                stat_info = os.stat(filepath)
                duckdb_details.append({
                    "filename": os.path.basename(filepath),
                    "path": filepath,
                    "size_bytes": stat_info.st_size,
                    "size_mb": round(stat_info.st_size / (1024 * 1024), 2),
                    "modified": stat_info.st_mtime
                })

            parquet_details = []
            for filepath in parquet_files:
                stat_info = os.stat(filepath)
                # Extract table name from filename
                filename = os.path.basename(filepath)
                table_name = self._extract_table_name_from_filename(filename)

                parquet_details.append({
                    "filename": filename,
                    "table_name": table_name,
                    "path": filepath,
                    "size_bytes": stat_info.st_size,
                    "size_mb": round(stat_info.st_size / (1024 * 1024), 2),
                    "modified": stat_info.st_mtime
                })

            total_size = sum(f['size_bytes'] for f in duckdb_details + parquet_details)

            return {
                "name": project_name,
                "path": project_path,
                "has_duckdb": len(duckdb_files) > 0,
                "has_parquet": len(parquet_files) > 0,
                "duckdb_files": duckdb_details,
                "parquet_files": parquet_details,
                "file_count": len(duckdb_files) + len(parquet_files),
                "total_size_bytes": total_size,
                "total_size_mb": round(total_size / (1024 * 1024), 2)
            }

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(500, f"Failed to get project info: {str(e)}")

    def validate_project(self, project_name: str) -> Dict[str, Any]:
        """
        Validate that a project exists and contains usable data files.

        Args:
            project_name: Name of the project directory

        Returns:
            Validation result with details
        """
        project_path = os.path.join(self.base_path, project_name)

        if not os.path.exists(project_path):
            return {
                "valid": False,
                "message": f"Project '{project_name}' not found",
                "details": {"path": project_path}
            }

        if not os.path.isdir(project_path):
            return {
                "valid": False,
                "message": f"'{project_name}' is not a directory",
                "details": {"path": project_path}
            }

        try:
            duckdb_files = glob.glob(os.path.join(project_path, "*.duckdb"))
            parquet_files = glob.glob(os.path.join(project_path, "*.parquet"))

            if not duckdb_files and not parquet_files:
                return {
                    "valid": False,
                    "message": f"Project '{project_name}' contains no .duckdb or .parquet files",
                    "details": {"path": project_path}
                }

            return {
                "valid": True,
                "message": f"Project '{project_name}' is valid with {len(duckdb_files)} DuckDB file(s) and {len(parquet_files)} parquet file(s)",
                "details": {
                    "path": project_path,
                    "duckdb_count": len(duckdb_files),
                    "parquet_count": len(parquet_files)
                }
            }

        except Exception as e:
            return {
                "valid": False,
                "message": f"Error validating project '{project_name}': {str(e)}",
                "details": None
            }

    def get_duckdb_path(self, project_name: str) -> str:
        """
        Get the path to a DuckDB file for a project.

        Args:
            project_name: Name of the project directory

        Returns:
            Full path to the .duckdb file

        Raises:
            HTTPException if no DuckDB file found
        """
        project_path = os.path.join(self.base_path, project_name)

        if not os.path.exists(project_path):
            raise HTTPException(404, f"Project '{project_name}' not found")

        duckdb_files = glob.glob(os.path.join(project_path, "*.duckdb"))

        if not duckdb_files:
            raise HTTPException(404, f"No .duckdb file found in project '{project_name}'")

        # Return the first one (or we could return the largest/most recent)
        return duckdb_files[0]

    def get_parquet_files(self, project_name: str) -> List[str]:
        """
        Get list of parquet file paths for a project.

        Args:
            project_name: Name of the project directory

        Returns:
            List of full paths to .parquet files
        """
        project_path = os.path.join(self.base_path, project_name)

        if not os.path.exists(project_path):
            raise HTTPException(404, f"Project '{project_name}' not found")

        parquet_files = glob.glob(os.path.join(project_path, "*.parquet"))
        return parquet_files

    def get_table_names_from_parquet_files(self, project_name: str) -> List[str]:
        """
        Extract table names from parquet filenames.

        Parquet files are expected to follow naming convention:
        bmdexpress_TABLENAME_*.parquet or TABLENAME.parquet

        Args:
            project_name: Name of the project directory

        Returns:
            List of unique table names
        """
        parquet_files = self.get_parquet_files(project_name)
        table_names = set()

        for filepath in parquet_files:
            filename = os.path.basename(filepath)
            table_name = self._extract_table_name_from_filename(filename)
            if table_name:
                table_names.add(table_name)

        return sorted(list(table_names))

    def _extract_table_name_from_filename(self, filename: str) -> str:
        """
        Extract table name from parquet filename.

        Supports patterns:
        - bmdexpress_TABLENAME_*.parquet
        - TABLENAME.parquet
        """
        # Remove .parquet extension
        base = filename.replace('.parquet', '')

        # Handle bmdexpress_ prefix
        if base.startswith('bmdexpress_'):
            parts = base.replace('bmdexpress_', '').split('_')
            if parts:
                table_name = parts[0]
                # Convert camelCase to snake_case
                return self._camel_to_snake(table_name)

        # Simple case: just the filename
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
        }

        return mappings.get(name, name)


# Global instance
filesystem_service = FilesystemService()
