from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from typing import List, Dict, Any, Optional
import duckdb
import pyarrow.ipc as ipc
from io import BytesIO
import os
from services.pin_service import PinService


class DatabaseService:
    """Service for managing DuckDB database operations"""

    def __init__(self):
        # Global state for database connection
        self.conn: Optional[duckdb.DuckDBPyConnection] = None
        self.current_pin_name: Optional[str] = None
        self.current_db_path: Optional[str] = None

    def connect_to_pin(self, pin_name: str) -> Dict[str, Any]:
        """Connect to a DuckDB file from a pin"""
        try:
            # Download the pin and get the .duckdb file path
            duckdb_file = PinService.download_pin(pin_name)

            # Close existing connection
            if self.conn:
                self.conn.close()

            # Connect to DuckDB file (read-only for safety)
            self.conn = duckdb.connect(duckdb_file, read_only=True)
            self.current_pin_name = pin_name
            self.current_db_path = duckdb_file

            # Get basic info about the database
            tables_result = self.conn.execute("SHOW TABLES").fetchall()
            table_count = len(tables_result)

            return {
                "connected": True,
                "pin_name": pin_name,
                "database_path": duckdb_file,
                "table_count": table_count,
                "tables": [row[0] for row in tables_result[:10]]  # First 10 tables
            }

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB error connecting to pin {pin_name}: {str(e)}")
        except Exception as e:
            raise HTTPException(500, f"Failed to connect to pin {pin_name}: {str(e)}")

    def disconnect(self) -> Dict[str, str]:
        """Disconnect from current database"""
        if self.conn:
            self.conn.close()
            self.conn = None

        pin_name = self.current_pin_name
        self.current_pin_name = None
        self.current_db_path = None

        return {
            "status": "disconnected",
            "message": f"Disconnected from pin: {pin_name}" if pin_name else "No connection to disconnect"
        }

    def get_connection_info(self) -> Dict[str, Any]:
        """Get current connection information"""
        return {
            "connected": self.conn is not None,
            "pin_name": self.current_pin_name,
            "database_path": self.current_db_path,
            "tables_count": len(self.get_tables()) if self.conn else 0
        }

    def get_tables(self) -> List[Dict[str, str]]:
        """List all tables in the current database"""
        if not self.conn:
            raise HTTPException(400, "No database connection. Connect to a pin first.")

        try:
            tables_result = self.conn.execute("SHOW TABLES").fetchall()
            tables = []
            for row in tables_result:
                tables.append({
                    "table_name": row[0],
                    "table_type": "TABLE"  # DuckDB SHOW TABLES returns just names
                })
            return tables

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB error listing tables: {str(e)}")

    def get_table_schema(self, table_name: str) -> Dict[str, Any]:
        """Get schema information for a specific table"""
        if not self.conn:
            raise HTTPException(400, "No database connection. Connect to a pin first.")

        try:
            # Get column information
            schema_result = self.conn.execute(f"DESCRIBE {table_name}").fetchall()
            columns = []
            for row in schema_result:
                columns.append({
                    "column_name": row[0],
                    "column_type": row[1],
                    "null": row[2],
                    "key": row[3] if len(row) > 3 else "",
                    "default": row[4] if len(row) > 4 else None,
                    "extra": row[5] if len(row) > 5 else None
                })

            return {
                "table_name": table_name,
                "columns": columns
            }

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB error getting schema for {table_name}: {str(e)}")

    def execute_query(self, sql: str, limit: Optional[int] = None) -> StreamingResponse:
        """Execute a SQL query and return results as Arrow stream"""
        if not self.conn:
            raise HTTPException(400, "No database connection. Connect to a pin first.")

        try:
            # Apply limit if specified
            if limit:
                sql = f"SELECT * FROM ({sql}) LIMIT {limit}"

            # Execute query and get Arrow table
            result = self.conn.execute(sql).arrow()

            # Convert to Arrow IPC format
            buffer = BytesIO()
            with ipc.new_stream(buffer, result.schema) as writer:
                writer.write_table(result)

            buffer.seek(0)

            return StreamingResponse(
                BytesIO(buffer.read()),
                media_type="application/vnd.apache.arrow.stream",
                headers={
                    "Content-Disposition": "attachment; filename=query_result.arrow",
                    "Access-Control-Expose-Headers": "Content-Disposition"
                }
            )

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB query error: {str(e)}")

    def execute_query_json(self, sql: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Execute a SQL query and return results as JSON"""
        if not self.conn:
            raise HTTPException(400, "No database connection. Connect to a pin first.")

        try:
            # Apply limit if specified
            if limit:
                sql = f"SELECT * FROM ({sql}) LIMIT {limit}"

            # Execute query and get results
            result = self.conn.execute(sql).fetchall()
            columns = [desc[0] for desc in self.conn.description]

            # Convert to list of dictionaries
            json_result = []
            for row in result:
                row_dict = {}
                for i, value in enumerate(row):
                    row_dict[columns[i]] = value
                json_result.append(row_dict)

            return json_result

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB query error: {str(e)}")

    def get_table_count(self, table_name: str) -> Dict[str, Any]:
        """Get row count for a specific table"""
        if not self.conn:
            raise HTTPException(400, "No database connection. Connect to a pin first.")

        try:
            count_result = self.conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()
            return {
                "table_name": table_name,
                "row_count": count_result[0] if count_result else 0
            }

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB error counting rows in {table_name}: {str(e)}")

    def get_table_sample(self, table_name: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get a sample of rows from a specific table"""
        if not self.conn:
            raise HTTPException(400, "No database connection. Connect to a pin first.")

        try:
            # Get sample data
            result = self.conn.execute(f"SELECT * FROM {table_name} LIMIT {limit}").fetchall()
            columns = [desc[0] for desc in self.conn.description]

            # Convert to list of dictionaries
            sample_data = []
            for row in result:
                row_dict = {}
                for i, value in enumerate(row):
                    row_dict[columns[i]] = value
                sample_data.append(row_dict)

            return sample_data

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB error sampling {table_name}: {str(e)}")

    def get_database_summary(self) -> Dict[str, Any]:
        """Get summary information about the current database"""
        if not self.conn:
            raise HTTPException(400, "No database connection. Connect to a pin first.")

        try:
            summary = {
                "connection_info": self.get_connection_info(),
                "experiments_count": 0,
                "probes_count": 0,
                "bmd_results_count": 0,
                "category_results_count": 0,
                "database_info": {}
            }

            # Get table counts for known BMDExpress tables
            tables = self.get_tables()
            table_names = [t["table_name"] for t in tables]

            if "dose_response_experiments" in table_names:
                result = self.conn.execute("SELECT COUNT(*) FROM dose_response_experiments").fetchone()
                summary["experiments_count"] = result[0] if result else 0

            if "probes" in table_names:
                result = self.conn.execute("SELECT COUNT(*) FROM probes").fetchone()
                summary["probes_count"] = result[0] if result else 0

            if "bmd_results" in table_names:
                result = self.conn.execute("SELECT COUNT(*) FROM bmd_results").fetchone()
                summary["bmd_results_count"] = result[0] if result else 0

            if "category_results" in table_names:
                result = self.conn.execute("SELECT COUNT(*) FROM category_results").fetchone()
                summary["category_results_count"] = result[0] if result else 0

            # Add database info
            summary["database_info"] = {
                "total_tables": len(tables),
                "table_names": table_names,
                "database_path": self.current_db_path,
                "pin_name": self.current_pin_name
            }

            return summary

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB error getting summary: {str(e)}")

    def get_projects(self) -> List[Dict[str, Any]]:
        """Get all projects from the database"""
        if not self.conn:
            raise HTTPException(400, "No database connection. Connect to a pin first.")

        try:
            # Check if projects table exists
            tables = [t["table_name"] for t in self.get_tables()]
            if "projects" not in tables:
                return []

            result = self.conn.execute("SELECT * FROM projects").fetchall()
            columns = [desc[0] for desc in self.conn.description]

            projects = []
            for row in result:
                project = {}
                for i, value in enumerate(row):
                    project[columns[i]] = value
                projects.append(project)

            return projects

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB error getting projects: {str(e)}")

    def get_category_analysis_results_sets(self) -> List[Dict[str, Any]]:
        """Get all category analysis results sets from the database"""
        if not self.conn:
            raise HTTPException(400, "No database connection. Connect to a pin first.")

        try:
            # Check if category_analysis_results table exists
            tables = [t["table_name"] for t in self.get_tables()]
            if "category_analysis_results" not in tables:
                return []

            result = self.conn.execute("SELECT * FROM category_analysis_results").fetchall()
            columns = [desc[0] for desc in self.conn.description]

            results_sets = []
            for row in result:
                result_set = {}
                for i, value in enumerate(row):
                    result_set[columns[i]] = value
                results_sets.append(result_set)

            return results_sets

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB error getting category analysis results: {str(e)}")

    def get_table_names_for_pin(self, pin_name: str) -> List[str]:
        """Get table names for a specific pin without maintaining connection"""
        try:
            # Get pin info to check if it's a DuckDB file or individual parquet files
            pin_info = PinService.get_pin_info(pin_name)

            # Check if this is a DuckDB file
            if 'files' in pin_info and any(f.endswith('.duckdb') for f in pin_info['files']):
                # Handle DuckDB file - use original method
                duckdb_file = PinService.download_pin(pin_name)
                temp_conn = duckdb.connect(duckdb_file, read_only=True)
                try:
                    tables_result = temp_conn.execute("SHOW TABLES").fetchall()
                    table_names = [row[0] for row in tables_result]
                    return table_names
                finally:
                    temp_conn.close()

            elif 'files' in pin_info and any(f.endswith('.parquet') for f in pin_info['files']):
                # Handle individual parquet files - extract table names from filenames
                table_names = []
                parquet_files = [f for f in pin_info['files'] if f.endswith('.parquet')]

                for filename in parquet_files:
                    # Extract table name from filename pattern: bmdexpress_TABLENAME_*.parquet
                    if filename.startswith('bmdexpress_'):
                        # Remove prefix and suffix
                        parts = filename.replace('bmdexpress_', '').replace('.parquet', '').split('_')
                        if len(parts) >= 1:
                            # Convert camelCase to snake_case and clean up
                            table_name = parts[0]
                            # Convert common patterns
                            table_name = table_name.replace('categoryAnalysisResults', 'category_analysis_results')
                            table_name = table_name.replace('categoryAnalysisResultsSets', 'category_analysis_result_sets')
                            table_name = table_name.replace('categoryIdentifiers', 'category_identifiers')
                            table_name = table_name.replace('chiSquaredResults', 'chi_squared_results')
                            table_name = table_name.replace('doseGroups', 'dose_groups')
                            table_name = table_name.replace('doseResponseExperiments', 'dose_response_experiments')
                            table_name = table_name.replace('prefilterResultSets', 'prefilter_result_sets')
                            table_name = table_name.replace('prefilterResults', 'prefilter_results')
                            table_name = table_name.replace('probeResponses', 'probe_responses')
                            table_name = table_name.replace('probeStatResults', 'probe_stat_results')
                            table_name = table_name.replace('referenceGeneAnnotations', 'reference_gene_annotations')
                            table_name = table_name.replace('referenceGeneProbeStatResults', 'reference_gene_probe_stat_results')
                            table_name = table_name.replace('referenceGenes', 'reference_genes')
                            table_name = table_name.replace('statResults', 'stat_results')
                            table_name = table_name.replace('umapReferences', 'umap_references')
                            table_name = table_name.replace('bmdResults', 'bmd_results')

                            if table_name not in table_names:
                                table_names.append(table_name)

                return sorted(table_names)

            else:
                return []

        except Exception as e:
            raise HTTPException(500, f"Failed to get table names for pin {pin_name}: {str(e)}")


# Global database service instance
db_service = DatabaseService()