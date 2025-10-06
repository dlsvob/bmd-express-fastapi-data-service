"""
Project Metadata Service - SQLite-based storage for BMDExpress project metadata.

This service provides read and write access to metadata about uploaded parquet files.
The metadata is stored separately from the actual data files.

Schema is flexible - we'll add fields as needed.
"""

import sqlite3
import os
from typing import List, Dict, Any, Optional
from datetime import datetime
from contextlib import contextmanager
from fastapi import HTTPException


class ProjectMetadataService:
    """Service for managing project metadata in SQLite"""

    def __init__(self, db_path: str = "project_metadata.db"):
        self.db_path = db_path
        self._initialize_database()

    @contextmanager
    def get_connection(self):
        """Context manager for database connections"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Return rows as dictionaries
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()

    def _initialize_database(self):
        """Create database schema if it doesn't exist"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Table: Upload sessions
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS upload_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_guid TEXT UNIQUE NOT NULL,
                    project_name TEXT NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    created_by TEXT,

                    -- User-entered metadata (flexible fields)
                    study_type TEXT,
                    organism TEXT,
                    tissue TEXT,
                    treatment TEXT,
                    dose_units TEXT,
                    notes TEXT
                )
            """)

            # Table: Parquet files
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS parquet_files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id INTEGER NOT NULL,

                    -- Posit Connect identifiers
                    content_guid TEXT NOT NULL,
                    content_url TEXT NOT NULL,

                    -- Credentials for accessing this file
                    username TEXT NOT NULL,
                    api_key TEXT NOT NULL,

                    -- Table information
                    table_name TEXT NOT NULL,
                    display_name TEXT,
                    description TEXT,
                    row_count INTEGER,
                    file_size_bytes INTEGER,

                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (session_id) REFERENCES upload_sessions(id),
                    UNIQUE(session_id, table_name)
                )
            """)

            # Table: Tags (for categorization)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tags (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tag_name TEXT UNIQUE NOT NULL,
                    category TEXT,
                    description TEXT
                )
            """)

            # Table: File-Tag relationships
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS file_tags (
                    file_id INTEGER NOT NULL,
                    tag_id INTEGER NOT NULL,
                    PRIMARY KEY (file_id, tag_id),
                    FOREIGN KEY (file_id) REFERENCES parquet_files(id),
                    FOREIGN KEY (tag_id) REFERENCES tags(id)
                )
            """)

            # Table: File properties (flexible key-value pairs for user-entered metadata)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS file_properties (
                    file_id INTEGER NOT NULL,
                    property_key TEXT NOT NULL,
                    property_value TEXT,
                    PRIMARY KEY (file_id, property_key),
                    FOREIGN KEY (file_id) REFERENCES parquet_files(id)
                )
            """)

            # Create indexes
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_sessions_guid
                ON upload_sessions(session_guid)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_files_session
                ON parquet_files(session_id)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_files_table_name
                ON parquet_files(table_name)
            """)

            print(f"✅ Initialized metadata database: {self.db_path}")

    # ==================== WRITE METHODS ====================

    def create_session(self, session_data: Dict[str, Any]) -> int:
        """
        Create a new upload session.

        Args:
            session_data: Dictionary with session metadata
                Required: session_guid, project_name
                Optional: description, created_by, study_type, organism,
                         tissue, treatment, dose_units, notes

        Returns:
            session_id
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO upload_sessions (
                    session_guid, project_name, description, created_by,
                    study_type, organism, tissue, treatment, dose_units, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                session_data['session_guid'],
                session_data['project_name'],
                session_data.get('description'),
                session_data.get('created_by'),
                session_data.get('study_type'),
                session_data.get('organism'),
                session_data.get('tissue'),
                session_data.get('treatment'),
                session_data.get('dose_units'),
                session_data.get('notes')
            ))

            session_id = cursor.lastrowid
            print(f"✅ Created session {session_id}: {session_data['project_name']}")
            return session_id

    def add_parquet_file(self, file_data: Dict[str, Any]) -> int:
        """
        Add metadata for an uploaded parquet file.

        Args:
            file_data: Dictionary with file metadata
                Required: session_id, content_guid, content_url, table_name, username, api_key
                Optional: display_name, description, row_count, file_size_bytes

        Returns:
            file_id
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO parquet_files (
                    session_id, content_guid, content_url, username, api_key, table_name,
                    display_name, description, row_count, file_size_bytes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                file_data['session_id'],
                file_data['content_guid'],
                file_data['content_url'],
                file_data['username'],
                file_data['api_key'],
                file_data['table_name'],
                file_data.get('display_name'),
                file_data.get('description'),
                file_data.get('row_count'),
                file_data.get('file_size_bytes')
            ))

            file_id = cursor.lastrowid
            print(f"✅ Added file {file_id}: {file_data['table_name']}")
            return file_id

    def add_tag(self, tag_name: str, category: str = None, description: str = None) -> int:
        """
        Add or get a tag.

        Returns:
            tag_id
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Try to get existing tag
            cursor.execute("SELECT id FROM tags WHERE tag_name = ?", (tag_name,))
            result = cursor.fetchone()

            if result:
                return result['id']

            # Create new tag
            cursor.execute("""
                INSERT INTO tags (tag_name, category, description)
                VALUES (?, ?, ?)
            """, (tag_name, category, description))

            return cursor.lastrowid

    def tag_file(self, file_id: int, tag_name: str):
        """Tag a parquet file"""
        tag_id = self.add_tag(tag_name)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR IGNORE INTO file_tags (file_id, tag_id)
                VALUES (?, ?)
            """, (file_id, tag_id))

    def update_session(self, session_guid: str, updates: Dict[str, Any]):
        """Update session metadata"""
        if not updates:
            return

        # Build dynamic UPDATE query
        set_clauses = []
        values = []

        for key, value in updates.items():
            set_clauses.append(f"{key} = ?")
            values.append(value)

        values.append(session_guid)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"""
                UPDATE upload_sessions
                SET {', '.join(set_clauses)}
                WHERE session_guid = ?
            """, values)

    def add_file_property(self, file_id: int, property_key: str, property_value: str):
        """Add or update a property on a parquet file"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO file_properties (file_id, property_key, property_value)
                VALUES (?, ?, ?)
            """, (file_id, property_key, property_value))

    def add_file_properties(self, file_id: int, properties: Dict[str, str]):
        """Add multiple properties to a file"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            for key, value in properties.items():
                cursor.execute("""
                    INSERT OR REPLACE INTO file_properties (file_id, property_key, property_value)
                    VALUES (?, ?, ?)
                """, (file_id, key, value))

    # ==================== READ METHODS ====================

    def get_session(self, session_guid: str) -> Optional[Dict[str, Any]]:
        """Get session by GUID"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM upload_sessions
                WHERE session_guid = ?
            """, (session_guid,))

            row = cursor.fetchone()
            return dict(row) if row else None

    def list_sessions(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """List all sessions, most recent first"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT
                    s.*,
                    COUNT(f.id) as file_count
                FROM upload_sessions s
                LEFT JOIN parquet_files f ON s.id = f.session_id
                GROUP BY s.id
                ORDER BY s.created_at DESC
                LIMIT ? OFFSET ?
            """, (limit, offset))

            return [dict(row) for row in cursor.fetchall()]

    def get_session_files(self, session_guid: str) -> List[Dict[str, Any]]:
        """Get all files in a session with their properties"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT f.*, GROUP_CONCAT(t.tag_name, ',') as tags
                FROM parquet_files f
                JOIN upload_sessions s ON f.session_id = s.id
                LEFT JOIN file_tags ft ON f.id = ft.file_id
                LEFT JOIN tags t ON ft.tag_id = t.id
                WHERE s.session_guid = ?
                GROUP BY f.id
                ORDER BY f.table_name
            """, (session_guid,))

            files = []
            for row in cursor.fetchall():
                file_dict = dict(row)
                file_id = file_dict['id']

                # Convert tags string to list
                if file_dict['tags']:
                    file_dict['tags'] = file_dict['tags'].split(',')
                else:
                    file_dict['tags'] = []

                # Get user properties for this file
                cursor.execute("""
                    SELECT property_key, property_value
                    FROM file_properties
                    WHERE file_id = ?
                """, (file_id,))

                properties = {}
                for prop_row in cursor.fetchall():
                    properties[prop_row[0]] = prop_row[1]

                file_dict['properties'] = properties
                files.append(file_dict)

            return files

    def search_files(self,
                     table_name: str = None,
                     tags: List[str] = None,
                     project_name: str = None) -> List[Dict[str, Any]]:
        """Search for parquet files"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            query = """
                SELECT DISTINCT f.*, s.project_name, GROUP_CONCAT(t.tag_name, ',') as tags
                FROM parquet_files f
                JOIN upload_sessions s ON f.session_id = s.id
                LEFT JOIN file_tags ft ON f.id = ft.file_id
                LEFT JOIN tags t ON ft.tag_id = t.id
                WHERE 1=1
            """
            params = []

            if table_name:
                query += " AND f.table_name LIKE ?"
                params.append(f"%{table_name}%")

            if project_name:
                query += " AND s.project_name LIKE ?"
                params.append(f"%{project_name}%")

            if tags:
                query += f" AND f.id IN (SELECT ft2.file_id FROM file_tags ft2 JOIN tags t2 ON ft2.tag_id = t2.id WHERE t2.tag_name IN ({','.join(['?']*len(tags))}))"
                params.extend(tags)

            query += " GROUP BY f.id ORDER BY f.created_at DESC"

            cursor.execute(query, params)

            files = []
            for row in cursor.fetchall():
                file_dict = dict(row)
                if file_dict['tags']:
                    file_dict['tags'] = file_dict['tags'].split(',')
                else:
                    file_dict['tags'] = []
                files.append(file_dict)

            return files

    def get_all_tags(self) -> List[Dict[str, Any]]:
        """Get all available tags"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT t.*, COUNT(ft.file_id) as usage_count
                FROM tags t
                LEFT JOIN file_tags ft ON t.id = ft.file_id
                GROUP BY t.id
                ORDER BY t.tag_name
            """)

            return [dict(row) for row in cursor.fetchall()]

    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) as count FROM upload_sessions")
            session_count = cursor.fetchone()['count']

            cursor.execute("SELECT COUNT(*) as count FROM parquet_files")
            file_count = cursor.fetchone()['count']

            cursor.execute("SELECT COUNT(*) as count FROM tags")
            tag_count = cursor.fetchone()['count']

            cursor.execute("SELECT SUM(file_size_bytes) as total FROM parquet_files")
            total_size = cursor.fetchone()['total'] or 0

            return {
                'total_sessions': session_count,
                'total_files': file_count,
                'total_tags': tag_count,
                'total_size_bytes': total_size,
                'total_size_mb': round(total_size / (1024 * 1024), 2)
            }


# Global instance
metadata_service = ProjectMetadataService()