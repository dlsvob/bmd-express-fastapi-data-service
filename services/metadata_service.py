"""
Service for accessing parquet file metadata catalog.

The metadata catalog is a DuckDB database uploaded to Posit Connect
that contains information about all uploaded parquet files, including:
- Content GUIDs and URLs
- Table names and descriptions
- Row counts and file sizes
- User tags for organization
- Upload session information
"""

from fastapi import HTTPException
from typing import List, Dict, Any, Optional
import duckdb
import requests
import tempfile
import os


class MetadataService:
    """Service for managing parquet file metadata"""

    def __init__(self):
        self.catalog_conn: Optional[duckdb.DuckDBPyConnection] = None
        self.catalog_path: Optional[str] = None
        self.server_url: Optional[str] = None
        self.api_key: Optional[str] = None

    def connect_to_catalog(self, catalog_content_guid: str, server_url: str, api_key: str):
        """Download and connect to metadata catalog"""
        self.server_url = server_url
        self.api_key = api_key

        try:
            # Download catalog.duckdb from Posit Connect
            catalog_url = f"{server_url}/content/{catalog_content_guid}/catalog.duckdb"
            headers = {"Authorization": f"Key {api_key}"}

            response = requests.get(catalog_url, headers=headers, stream=True)
            if response.status_code != 200:
                raise HTTPException(500, f"Failed to download catalog: {response.status_code}")

            # Save to temp file
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".duckdb")
            for chunk in response.iter_content(chunk_size=8192):
                temp_file.write(chunk)
            temp_file.close()

            self.catalog_path = temp_file.name

            # Connect to catalog
            self.catalog_conn = duckdb.connect(self.catalog_path, read_only=True)

            print(f"✅ Connected to metadata catalog: {catalog_content_guid}")

        except Exception as e:
            raise HTTPException(500, f"Failed to connect to catalog: {str(e)}")

    def list_tables(self, tags: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """List all available parquet tables, optionally filtered by tags"""
        if not self.catalog_conn:
            raise HTTPException(400, "Not connected to metadata catalog")

        try:
            query = """
                SELECT
                    pf.id,
                    pf.content_guid,
                    pf.content_url,
                    pf.table_name,
                    pf.display_name,
                    pf.description,
                    pf.row_count,
                    pf.file_size_bytes,
                    pf.created_timestamp,
                    pf.project_name,
                    GROUP_CONCAT(t.tag_name, ',') as tags
                FROM parquet_files pf
                LEFT JOIN parquet_file_tags pft ON pf.id = pft.parquet_file_id
                LEFT JOIN tags t ON pft.tag_id = t.id
            """

            # Add tag filtering if requested
            if tags:
                placeholders = ",".join(["?" for _ in tags])
                query += f"""
                    WHERE pf.id IN (
                        SELECT pft2.parquet_file_id
                        FROM parquet_file_tags pft2
                        JOIN tags t2 ON pft2.tag_id = t2.id
                        WHERE t2.tag_name IN ({placeholders})
                    )
                """

            query += " GROUP BY pf.id ORDER BY pf.created_timestamp DESC"

            # Execute query
            if tags:
                result = self.catalog_conn.execute(query, tags).fetchall()
            else:
                result = self.catalog_conn.execute(query).fetchall()

            # Convert to list of dicts
            columns = [desc[0] for desc in self.catalog_conn.description]
            tables = []
            for row in result:
                table_dict = dict(zip(columns, row))
                # Split tags string into list
                if table_dict['tags']:
                    table_dict['tags'] = table_dict['tags'].split(',')
                else:
                    table_dict['tags'] = []
                tables.append(table_dict)

            return tables

        except Exception as e:
            raise HTTPException(500, f"Failed to list tables: {str(e)}")

    def get_table_info(self, table_name: str) -> Dict[str, Any]:
        """Get detailed information about a specific table"""
        if not self.catalog_conn:
            raise HTTPException(400, "Not connected to metadata catalog")

        try:
            query = """
                SELECT
                    pf.*,
                    GROUP_CONCAT(t.tag_name, ',') as tags
                FROM parquet_files pf
                LEFT JOIN parquet_file_tags pft ON pf.id = pft.parquet_file_id
                LEFT JOIN tags t ON pft.tag_id = t.id
                WHERE pf.table_name = ?
                GROUP BY pf.id
            """

            result = self.catalog_conn.execute(query, [table_name]).fetchone()

            if not result:
                raise HTTPException(404, f"Table '{table_name}' not found in catalog")

            columns = [desc[0] for desc in self.catalog_conn.description]
            table_info = dict(zip(columns, result))

            # Split tags
            if table_info['tags']:
                table_info['tags'] = table_info['tags'].split(',')
            else:
                table_info['tags'] = []

            return table_info

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(500, f"Failed to get table info: {str(e)}")

    def download_parquet_file(self, table_name: str) -> str:
        """Download parquet file for a table and return local path"""
        if not self.server_url or not self.api_key:
            raise HTTPException(400, "Server URL and API key not set")

        try:
            # Get table info from catalog
            table_info = self.get_table_info(table_name)

            # Download parquet file
            headers = {"Authorization": f"Key {self.api_key}"}
            response = requests.get(table_info['content_url'], headers=headers, stream=True)

            if response.status_code != 200:
                raise HTTPException(500, f"Failed to download parquet: {response.status_code}")

            # Save to temp file
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".parquet")
            for chunk in response.iter_content(chunk_size=8192):
                temp_file.write(chunk)
            temp_file.close()

            return temp_file.name

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(500, f"Failed to download parquet file: {str(e)}")

    def get_all_tags(self) -> List[str]:
        """Get list of all available tags"""
        if not self.catalog_conn:
            raise HTTPException(400, "Not connected to metadata catalog")

        try:
            result = self.catalog_conn.execute("SELECT tag_name FROM tags ORDER BY tag_name").fetchall()
            return [row[0] for row in result]

        except Exception as e:
            raise HTTPException(500, f"Failed to get tags: {str(e)}")

    def get_sessions(self) -> List[Dict[str, Any]]:
        """Get list of upload sessions"""
        if not self.catalog_conn:
            raise HTTPException(400, "Not connected to metadata catalog")

        try:
            query = """
                SELECT
                    us.*,
                    COUNT(sf.parquet_file_id) as file_count
                FROM upload_sessions us
                LEFT JOIN session_files sf ON us.id = sf.session_id
                GROUP BY us.id
                ORDER BY us.upload_timestamp DESC
            """

            result = self.catalog_conn.execute(query).fetchall()
            columns = [desc[0] for desc in self.catalog_conn.description]

            sessions = []
            for row in result:
                session_dict = dict(zip(columns, row))
                # Split user_tags string
                if session_dict.get('user_tags'):
                    session_dict['user_tags'] = session_dict['user_tags'].split(',')
                else:
                    session_dict['user_tags'] = []
                sessions.append(session_dict)

            return sessions

        except Exception as e:
            raise HTTPException(500, f"Failed to get sessions: {str(e)}")

    def get_session_files(self, session_guid: str) -> List[Dict[str, Any]]:
        """Get all files in an upload session"""
        if not self.catalog_conn:
            raise HTTPException(400, "Not connected to metadata catalog")

        try:
            query = """
                SELECT pf.*
                FROM parquet_files pf
                JOIN session_files sf ON pf.id = sf.parquet_file_id
                JOIN upload_sessions us ON sf.session_id = us.id
                WHERE us.session_guid = ?
                ORDER BY pf.table_name
            """

            result = self.catalog_conn.execute(query, [session_guid]).fetchall()
            columns = [desc[0] for desc in self.catalog_conn.description]

            files = [dict(zip(columns, row)) for row in result]
            return files

        except Exception as e:
            raise HTTPException(500, f"Failed to get session files: {str(e)}")

    def search_tables(self, search_term: str) -> List[Dict[str, Any]]:
        """Search tables by name, display name, or description"""
        if not self.catalog_conn:
            raise HTTPException(400, "Not connected to metadata catalog")

        try:
            query = """
                SELECT
                    pf.id,
                    pf.table_name,
                    pf.display_name,
                    pf.description,
                    pf.row_count,
                    pf.project_name,
                    GROUP_CONCAT(t.tag_name, ',') as tags
                FROM parquet_files pf
                LEFT JOIN parquet_file_tags pft ON pf.id = pft.parquet_file_id
                LEFT JOIN tags t ON pft.tag_id = t.id
                WHERE
                    pf.table_name LIKE ? OR
                    pf.display_name LIKE ? OR
                    pf.description LIKE ? OR
                    pf.project_name LIKE ?
                GROUP BY pf.id
                ORDER BY pf.table_name
            """

            search_pattern = f"%{search_term}%"
            result = self.catalog_conn.execute(
                query, [search_pattern] * 4
            ).fetchall()

            columns = [desc[0] for desc in self.catalog_conn.description]
            tables = []
            for row in result:
                table_dict = dict(zip(columns, row))
                if table_dict['tags']:
                    table_dict['tags'] = table_dict['tags'].split(',')
                else:
                    table_dict['tags'] = []
                tables.append(table_dict)

            return tables

        except Exception as e:
            raise HTTPException(500, f"Failed to search tables: {str(e)}")

    def disconnect(self):
        """Disconnect from catalog and cleanup"""
        if self.catalog_conn:
            self.catalog_conn.close()
            self.catalog_conn = None

        if self.catalog_path and os.path.exists(self.catalog_path):
            os.unlink(self.catalog_path)
            self.catalog_path = None


# Global metadata service instance
metadata_service = MetadataService()