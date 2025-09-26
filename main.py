from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, List, Dict, Any
import duckdb
import pyarrow.ipc as ipc
from io import BytesIO
import tempfile
import os
from settings import settings

# Posit Connect pins integration
try:
    import pins
    PINS_AVAILABLE = True
except ImportError:
    PINS_AVAILABLE = False
    pins = None

app = FastAPI(
    title="BMD Express DuckDB Pin Service",
    description="Access DuckDB files from Posit Connect pins with Arrow streaming",
    version="1.0.0"
)

# Add CORS middleware for web clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state for database connection
conn: Optional[duckdb.DuckDBPyConnection] = None
current_pin_name: Optional[str] = None
current_db_path: Optional[str] = None

def get_pins_board():
    """Get Posit Connect pins board with proper error handling"""
    if not PINS_AVAILABLE:
        raise HTTPException(500, "Pins package not available. Install with: pip install pins")

    try:
        # pins.board_connect() automatically detects Posit Connect environment
        board = pins.board_connect()
        return board
    except Exception as e:
        raise HTTPException(500, f"Failed to connect to pins board: {str(e)}")

@app.get("/")
def root():
    """Service info and status"""
    return {
        "service": "BMD Express DuckDB Pin Service",
        "version": "1.0.0",
        "status": "running",
        "pins_available": PINS_AVAILABLE,
        "current_connection": {
            "connected": conn is not None,
            "pin_name": current_pin_name,
            "database_path": current_db_path
        }
    }

@app.get("/health")
def health():
    """Health check endpoint"""
    return {
        "status": "ok",
        "pins_available": PINS_AVAILABLE,
        "db_connected": conn is not None,
        "current_pin": current_pin_name
    }

@app.get("/pins")
def list_pins():
    """List available DuckDB pins"""
    board = get_pins_board()

    try:
        # Get all pins and filter for .duckdb files
        all_pins = board.pin_list()
        duckdb_pins = []

        for pin_name in all_pins:
            try:
                meta = board.pin_meta(pin_name)

                # Handle different metadata formats
                if hasattr(meta, 'get'):
                    # Dictionary-like metadata
                    file_names = meta.get('file_names', [])
                    title = meta.get('title', pin_name)
                    description = meta.get('description', '')
                    created = meta.get('created')
                    file_size = meta.get('file_size')
                    owner = meta.get('user', {}).get('username', 'unknown') if isinstance(meta.get('user'), dict) else 'unknown'
                    type_ = meta.get('type', 'unknown')
                elif hasattr(meta, '__dict__'):
                    # Object-like metadata
                    file_names = getattr(meta, 'file_names', [])
                    title = getattr(meta, 'title', pin_name)
                    description = getattr(meta, 'description', '')
                    created = getattr(meta, 'created', None)
                    file_size = getattr(meta, 'file_size', None)
                    user_obj = getattr(meta, 'user', None)
                    owner = getattr(user_obj, 'username', 'unknown') if user_obj else 'unknown'
                    type_ = getattr(meta, 'type', 'unknown')
                else:
                    # Fallback - assume it might be a DuckDB pin
                    file_names = []
                    title = pin_name
                    description = ''
                    created = None
                    file_size = None
                    owner = 'unknown'
                    type_ = 'unknown'

                # Check if pin contains .duckdb file by looking at file names or trying to download
                has_duckdb = False
                if file_names:
                    has_duckdb = any(str(f).endswith('.duckdb') for f in file_names)
                else:
                    # If no file_names in meta, we'll be conservative and include all pins for now
                    has_duckdb = True

                if has_duckdb:
                    duckdb_pins.append({
                        "name": pin_name,
                        "title": title,
                        "description": description,
                        "created": created,
                        "file_size": file_size,
                        "owner": owner,
                        "type": type_
                    })
            except Exception as e:
                # Skip pins we can't read metadata for
                print(f"Skipping pin {pin_name} due to metadata error: {e}")
                continue

        return {"pins": duckdb_pins, "count": len(duckdb_pins)}
    except Exception as e:
        raise HTTPException(500, f"Failed to list pins: {str(e)}")

@app.get("/pins/all")
def list_all_pins():
    """List ALL available pins (not filtered for DuckDB)"""
    board = get_pins_board()

    try:
        # Get all pins without filtering
        all_pins = board.pin_list()
        pin_details = []

        for pin_name in all_pins:
            try:
                meta = board.pin_meta(pin_name)
                file_names = meta.get('file_names', [])

                pin_details.append({
                    "name": pin_name,
                    "title": meta.get('title', pin_name),
                    "description": meta.get('description', ''),
                    "created": meta.get('created'),
                    "file_size": meta.get('file_size'),
                    "owner": meta.get('user', {}).get('username', 'unknown'),
                    "type": meta.get('type', 'unknown'),
                    "file_names": file_names,
                    "has_duckdb": any(f.endswith('.duckdb') for f in file_names) if file_names else False
                })
            except Exception as e:
                # Include pins we can't read metadata for with error info
                pin_details.append({
                    "name": pin_name,
                    "error": str(e),
                    "owner": "unknown"
                })

        return {"pins": pin_details, "count": len(pin_details)}
    except Exception as e:
        raise HTTPException(500, f"Failed to list all pins: {str(e)}")

@app.get("/pins/detailed")
def get_detailed_pin_info():
    """Get detailed information about all pins including file sizes"""
    board = get_pins_board()

    try:
        all_pins = board.pin_list()
        detailed_info = []

        for pin_name in all_pins:
            try:
                print(f"Processing pin: {pin_name}")

                # Get metadata with error handling
                try:
                    meta = board.pin_meta(pin_name)
                except Exception as meta_error:
                    print(f"Metadata error for {pin_name}: {meta_error}")
                    meta = {}

                # Download pin to get actual file information
                try:
                    pin_path = board.pin_download(pin_name)
                    print(f"Downloaded pin to: {pin_path}")
                except Exception as download_error:
                    print(f"Download error for {pin_name}: {download_error}")
                    raise Exception(f"Failed to download pin: {download_error}")

                pin_info = {
                    "name": pin_name,
                    "title": meta.get('title', pin_name),
                    "description": meta.get('description', ''),
                    "created": meta.get('created'),
                    "owner": meta.get('user', {}).get('username', 'unknown'),
                    "type": meta.get('type', 'unknown'),
                    "meta_file_size": meta.get('file_size'),
                    "meta_file_names": meta.get('file_names', []),
                    "files": [],
                    "total_size": 0,
                    "has_duckdb": False,
                    "download_path": pin_path
                }

                # Analyze actual files
                if os.path.isfile(pin_path):
                    # Single file pin
                    file_size = os.path.getsize(pin_path)
                    file_name = os.path.basename(pin_path)
                    is_duckdb = file_name.endswith('.duckdb')

                    pin_info["files"].append({
                        "name": file_name,
                        "size": file_size,
                        "size_mb": round(file_size / (1024 * 1024), 2),
                        "is_duckdb": is_duckdb,
                        "path": pin_path
                    })
                    pin_info["total_size"] = file_size
                    pin_info["has_duckdb"] = is_duckdb

                else:
                    # Directory pin - walk through files
                    total_size = 0
                    has_duckdb = False

                    for root, dirs, files in os.walk(pin_path):
                        for file in files:
                            file_path = os.path.join(root, file)
                            file_size = os.path.getsize(file_path)
                            is_duckdb = file.endswith('.duckdb')
                            relative_path = os.path.relpath(file_path, pin_path)

                            pin_info["files"].append({
                                "name": file,
                                "relative_path": relative_path,
                                "size": file_size,
                                "size_mb": round(file_size / (1024 * 1024), 2),
                                "is_duckdb": is_duckdb,
                                "full_path": file_path
                            })

                            total_size += file_size
                            if is_duckdb:
                                has_duckdb = True

                    pin_info["total_size"] = total_size
                    pin_info["has_duckdb"] = has_duckdb

                pin_info["total_size_mb"] = round(pin_info["total_size"] / (1024 * 1024), 2)
                detailed_info.append(pin_info)

            except Exception as e:
                # Include error information
                detailed_info.append({
                    "name": pin_name,
                    "error": str(e),
                    "error_type": type(e).__name__
                })

        return {
            "pins": detailed_info,
            "count": len(detailed_info),
            "total_pins_with_duckdb": sum(1 for p in detailed_info if p.get('has_duckdb', False))
        }

    except Exception as e:
        raise HTTPException(500, f"Failed to get detailed pin info: {str(e)}")

@app.post("/connect/pin/{pin_name:path}")
def connect_to_pin(pin_name: str):
    """Connect to a DuckDB file from a pin"""
    global conn, current_pin_name, current_db_path

    board = get_pins_board()

    try:
        # Download pin to temporary location
        pin_path_raw = board.pin_download(pin_name)

        # Handle case where pin_download returns a list
        if isinstance(pin_path_raw, list):
            if len(pin_path_raw) == 1:
                pin_path = pin_path_raw[0]
            else:
                pin_path = pin_path_raw[0]  # Take first path if multiple
                print(f"Warning: pin_download returned multiple paths: {pin_path_raw}")
        else:
            pin_path = pin_path_raw

        print(f"Downloaded pin to: {pin_path} (type: {type(pin_path)})")

        # Find .duckdb file in the pin
        duckdb_file = None

        if os.path.isfile(pin_path) and pin_path.endswith('.duckdb'):
            duckdb_file = pin_path
        else:
            # Pin is a directory, look for .duckdb files
            for root, dirs, files in os.walk(pin_path):
                for file in files:
                    if file.endswith('.duckdb'):
                        duckdb_file = os.path.join(root, file)
                        break
                if duckdb_file:
                    break

        if not duckdb_file:
            # List available files for debugging
            available_files = []
            if os.path.isfile(pin_path):
                available_files = [os.path.basename(pin_path)]
            else:
                for root, dirs, files in os.walk(pin_path):
                    available_files.extend(files)

            raise HTTPException(404, {
                "error": f"No .duckdb file found in pin: {pin_name}",
                "available_files": available_files
            })

        # Close existing connection
        if conn:
            conn.close()

        # Connect to DuckDB file (read-only for safety)
        conn = duckdb.connect(duckdb_file, read_only=True)
        current_pin_name = pin_name
        current_db_path = duckdb_file

        # Get basic info about the database
        tables_result = conn.execute("SHOW TABLES").fetchall()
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

@app.get("/disconnect")
def disconnect():
    """Disconnect from current database"""
    global conn, current_pin_name, current_db_path

    if conn:
        conn.close()
        conn = None

    pin_name = current_pin_name
    current_pin_name = None
    current_db_path = None

    return {
        "disconnected": True,
        "previous_pin": pin_name
    }

@app.get("/pin/{pin_name:path}/info")
def get_pin_info(pin_name: str):
    """Get detailed information about a pin"""
    board = get_pins_board()

    try:
        meta = board.pin_meta(pin_name)

        # Try to get file information
        pin_path = board.pin_download(pin_name)
        file_info = []

        if os.path.isfile(pin_path):
            file_info.append({
                "name": os.path.basename(pin_path),
                "size": os.path.getsize(pin_path),
                "is_duckdb": pin_path.endswith('.duckdb')
            })
        else:
            for root, dirs, files in os.walk(pin_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    file_info.append({
                        "name": file,
                        "size": os.path.getsize(file_path),
                        "relative_path": os.path.relpath(file_path, pin_path),
                        "is_duckdb": file.endswith('.duckdb')
                    })

        return {
            "pin_name": pin_name,
            "metadata": meta,
            "files": file_info,
            "has_duckdb": any(f["is_duckdb"] for f in file_info)
        }

    except Exception as e:
        raise HTTPException(500, f"Failed to get pin info: {str(e)}")

@app.get("/tables")
def list_tables():
    """List all tables in connected database"""
    if not conn:
        raise HTTPException(400, "No database connected. Use /connect/pin/{pin_name} first.")

    try:
        result = conn.execute("SHOW TABLES").fetchall()
        tables_info = []

        for table_row in result:
            table_name = table_row[0]
            # Get row count for each table
            try:
                count_result = conn.execute(f"SELECT COUNT(*) FROM \"{table_name}\"").fetchone()
                row_count = count_result[0] if count_result else 0
            except Exception:
                row_count = -1  # Unknown/error

            tables_info.append({
                "name": table_name,
                "row_count": row_count
            })

        return {
            "pin_name": current_pin_name,
            "database_path": current_db_path,
            "tables": tables_info,
            "table_count": len(tables_info)
        }
    except Exception as e:
        raise HTTPException(500, f"Failed to list tables: {str(e)}")

@app.get("/schema/{table_name}")
def get_table_schema(table_name: str):
    """Get schema for specific table"""
    if not conn:
        raise HTTPException(400, "No database connected")

    try:
        result = conn.execute(f"DESCRIBE \"{table_name}\"").fetchall()
        schema = [{
            "column": row[0],
            "type": row[1],
            "nullable": row[2] == "YES" if len(row) > 2 else True
        } for row in result]

        return {
            "pin_name": current_pin_name,
            "table": table_name,
            "columns": schema,
            "column_count": len(schema)
        }
    except Exception as e:
        raise HTTPException(500, f"Schema lookup failed for table '{table_name}': {str(e)}")

@app.post("/query")
def query_arrow_stream(request: dict):
    """Execute query and return Arrow IPC stream"""
    if not conn:
        raise HTTPException(400, "No database connected")

    sql = request.get("sql")
    params = request.get("params", [])

    if not sql:
        raise HTTPException(400, "SQL query required")

    # Basic SQL safety check (very minimal)
    sql_upper = sql.upper().strip()
    if any(dangerous in sql_upper for dangerous in ["DROP", "DELETE", "INSERT", "UPDATE", "ALTER", "CREATE"]):
        raise HTTPException(400, "Only SELECT queries are allowed")

    def generate_arrow_stream():
        try:
            # Execute query and get Arrow table
            result = conn.execute(sql, params)
            arrow_table = result.arrow()

            # Stream as IPC format in batches
            sink = BytesIO()
            with ipc.new_stream(sink, arrow_table.schema) as writer:
                for batch in arrow_table.to_batches(max_chunksize=settings.ARROW_BATCH_SIZE):
                    writer.write_batch(batch)
                    data = sink.getvalue()
                    if data:
                        yield data
                        sink.seek(0)
                        sink.truncate(0)

                # Final chunk
                data = sink.getvalue()
                if data:
                    yield data

        except duckdb.Error as e:
            raise HTTPException(500, f"DuckDB query error: {str(e)}")
        except Exception as e:
            raise HTTPException(500, f"Query failed: {str(e)}")

    return StreamingResponse(
        generate_arrow_stream(),
        media_type="application/vnd.apache.arrow.stream",
        headers={
            "Content-Encoding": "identity",
            "Cache-Control": "no-cache",
            "X-Pin-Name": current_pin_name or "unknown"
        }
    )

@app.get("/query/json")
def query_json(sql: str, limit: int = 1000):
    """Execute query and return JSON (for testing/simple use cases)"""
    if not conn:
        raise HTTPException(400, "No database connected")

    if not sql:
        raise HTTPException(400, "SQL query required")

    # Basic SQL safety check
    sql_upper = sql.upper().strip()
    if any(dangerous in sql_upper for dangerous in ["DROP", "DELETE", "INSERT", "UPDATE", "ALTER", "CREATE"]):
        raise HTTPException(400, "Only SELECT queries are allowed")

    try:
        # Add LIMIT if not present
        if "LIMIT" not in sql_upper:
            sql = f"{sql} LIMIT {limit}"

        result = conn.execute(sql).fetchall()
        columns = [desc[0] for desc in conn.description] if conn.description else []

        return {
            "pin_name": current_pin_name,
            "columns": columns,
            "data": [dict(zip(columns, row)) for row in result],
            "row_count": len(result),
            "sql": sql,
            "limited": limit < settings.MAX_ROWS
        }
    except duckdb.Error as e:
        raise HTTPException(500, f"DuckDB query error: {str(e)}")
    except Exception as e:
        raise HTTPException(500, f"Query failed: {str(e)}")

@app.post("/query/json")
def query_json_post(request: dict):
    """Execute query via POST and return JSON"""
    if not conn:
        raise HTTPException(400, "No database connected")

    sql = request.get("sql")
    params = request.get("params", [])
    limit = request.get("limit", 1000)

    if not sql:
        raise HTTPException(400, "SQL query required")

    # Basic SQL safety check
    sql_upper = sql.upper().strip()
    if any(dangerous in sql_upper for dangerous in ["DROP", "DELETE", "INSERT", "UPDATE", "ALTER", "CREATE"]):
        raise HTTPException(400, "Only SELECT queries are allowed")

    try:
        # Add LIMIT if not present
        if "LIMIT" not in sql_upper:
            sql = f"{sql} LIMIT {limit}"

        result = conn.execute(sql, params).fetchall()
        columns = [desc[0] for desc in conn.description] if conn.description else []

        return {
            "pin_name": current_pin_name,
            "columns": columns,
            "data": [dict(zip(columns, row)) for row in result],
            "row_count": len(result),
            "sql": sql,
            "params": params,
            "limited": limit < settings.MAX_ROWS
        }
    except duckdb.Error as e:
        raise HTTPException(500, f"DuckDB query error: {str(e)}")
    except Exception as e:
        raise HTTPException(500, f"Query failed: {str(e)}")

@app.get("/query/count/{table_name}")
def get_table_count(table_name: str):
    """Get row count for a specific table"""
    if not conn:
        raise HTTPException(400, "No database connected")

    try:
        result = conn.execute(f"SELECT COUNT(*) FROM \"{table_name}\"").fetchone()
        count = result[0] if result else 0

        return {
            "pin_name": current_pin_name,
            "table": table_name,
            "count": count
        }
    except duckdb.Error as e:
        raise HTTPException(500, f"DuckDB error counting table '{table_name}': {str(e)}")
    except Exception as e:
        raise HTTPException(500, f"Failed to count table '{table_name}': {str(e)}")

@app.get("/validate/pin/{pin_name:path}")
def validate_pin(pin_name: str):
    """Validate that a pin contains a usable DuckDB file"""
    board = get_pins_board()

    try:
        pin_path = board.pin_download(pin_name)

        # Find DuckDB files
        duckdb_files = []
        if os.path.isfile(pin_path) and pin_path.endswith('.duckdb'):
            duckdb_files.append(pin_path)
        else:
            for root, dirs, files in os.walk(pin_path):
                for file in files:
                    if file.endswith('.duckdb'):
                        duckdb_files.append(os.path.join(root, file))

        if not duckdb_files:
            # List available files for debugging
            available_files = []
            if os.path.isfile(pin_path):
                available_files = [os.path.basename(pin_path)]
            else:
                for root, dirs, files in os.walk(pin_path):
                    available_files.extend(files)

            return {
                "valid": False,
                "pin_name": pin_name,
                "error": "No .duckdb files found in pin",
                "files_found": available_files
            }

        # Try to open each DuckDB file
        validation_results = []
        for db_file in duckdb_files:
            try:
                test_conn = duckdb.connect(db_file, read_only=True)
                tables = test_conn.execute("SHOW TABLES").fetchall()

                # Get some basic stats
                table_info = []
                for table_row in tables[:5]:  # First 5 tables
                    table_name = table_row[0]
                    try:
                        count = test_conn.execute(f"SELECT COUNT(*) FROM \"{table_name}\"").fetchone()[0]
                        table_info.append({"name": table_name, "rows": count})
                    except:
                        table_info.append({"name": table_name, "rows": -1})

                test_conn.close()

                validation_results.append({
                    "file": os.path.basename(db_file),
                    "valid": True,
                    "table_count": len(tables),
                    "sample_tables": table_info,
                    "size_bytes": os.path.getsize(db_file)
                })
            except Exception as e:
                validation_results.append({
                    "file": os.path.basename(db_file),
                    "valid": False,
                    "error": str(e),
                    "size_bytes": os.path.getsize(db_file) if os.path.exists(db_file) else 0
                })

        return {
            "pin_name": pin_name,
            "valid": any(r["valid"] for r in validation_results),
            "databases": validation_results,
            "total_files": len(duckdb_files)
        }

    except Exception as e:
        return {
            "valid": False,
            "pin_name": pin_name,
            "error": f"Failed to validate pin: {str(e)}"
        }

@app.get("/sample/{table_name}")
def sample_table(table_name: str, limit: int = 10):
    """Get a small sample of rows from a table"""
    if not conn:
        raise HTTPException(400, "No database connected")

    try:
        result = conn.execute(f"SELECT * FROM \"{table_name}\" LIMIT {min(limit, 100)}").fetchall()
        columns = [desc[0] for desc in conn.description] if conn.description else []

        return {
            "pin_name": current_pin_name,
            "table": table_name,
            "columns": columns,
            "sample_data": [dict(zip(columns, row)) for row in result],
            "sample_size": len(result)
        }
    except duckdb.Error as e:
        raise HTTPException(500, f"DuckDB error sampling table '{table_name}': {str(e)}")
    except Exception as e:
        raise HTTPException(500, f"Failed to sample table '{table_name}': {str(e)}")

@app.get("/summary")
def database_summary():
    """Get a summary of the currently connected database"""
    if not conn:
        raise HTTPException(400, "No database connected")

    try:
        # Get all tables with row counts
        tables_result = conn.execute("SHOW TABLES").fetchall()

        summary = {
            "pin_name": current_pin_name,
            "database_path": current_db_path,
            "table_count": len(tables_result),
            "tables": []
        }

        total_rows = 0
        for table_row in tables_result:
            table_name = table_row[0]
            try:
                count_result = conn.execute(f"SELECT COUNT(*) FROM \"{table_name}\"").fetchone()
                row_count = count_result[0] if count_result else 0
                total_rows += row_count

                # Get column count
                schema_result = conn.execute(f"DESCRIBE \"{table_name}\"").fetchall()
                column_count = len(schema_result)

                summary["tables"].append({
                    "name": table_name,
                    "rows": row_count,
                    "columns": column_count
                })
            except Exception:
                summary["tables"].append({
                    "name": table_name,
                    "rows": -1,
                    "columns": -1
                })

        summary["total_rows"] = total_rows
        return summary

    except Exception as e:
        raise HTTPException(500, f"Failed to generate database summary: {str(e)}")

# =============================================================================
# BMD Express Domain-Specific Endpoints
# =============================================================================

@app.get("/projects")
def get_available_projects():
    """Get list of available BMD Express projects"""
    board = get_pins_board()

    try:
        # Get all pins and filter for .duckdb files
        all_pins = board.pin_list()
        duckdb_databases = []

        for pin_name in all_pins:
            try:
                meta = board.pin_meta(pin_name)

                # Handle different metadata formats
                if hasattr(meta, 'get'):
                    # Dictionary-like metadata
                    file_names = meta.get('file_names', [])
                    title = meta.get('title', pin_name)
                    description = meta.get('description', '')
                    created = meta.get('created')
                    file_size = meta.get('file_size')
                    type_ = meta.get('type', 'unknown')
                else:
                    # Object-like metadata
                    file_names = getattr(meta, 'file_names', [])
                    title = getattr(meta, 'title', pin_name)
                    description = getattr(meta, 'description', '')
                    created = getattr(meta, 'created', None)
                    file_size = getattr(meta, 'file_size', None)
                    type_ = getattr(meta, 'type', 'unknown')

                # Check if this pin contains a .duckdb file (or if file_names is empty, include all)
                has_duckdb = any(fname.endswith('.duckdb') for fname in file_names) or len(file_names) == 0

                if has_duckdb:
                    duckdb_databases.append({
                        "id": pin_name,
                        "name": title,
                        "description": description,
                        "created": created,
                        "file_size": file_size,
                        "type": type_
                    })

            except Exception as e:
                # Skip pins that can't be accessed
                print(f"Warning: Could not access pin {pin_name}: {e}")
                continue

        return {
            "projects": duckdb_databases,
            "count": len(duckdb_databases)
        }

    except Exception as e:
        raise HTTPException(500, f"Failed to list projects: {str(e)}")

@app.get("/categoryAnalysisResultsSets")
def get_category_analysis_results_sets(modelType: str = "go"):
    """Get list of available analysis sets for experiment selection"""
    if not conn:
        raise HTTPException(400, "No database connected. Use /connect/pin/{pin_name} first.")

    try:
        # Validate modelType parameter
        if modelType not in ["go", "generic"]:
            raise HTTPException(400, f"Invalid modelType '{modelType}'. Must be 'go' or 'generic'.")

        # BMD Express domain-specific query for analysis results sets with proper joins and modelType filtering
        sql = """
        SELECT DISTINCT
            cars.id,
            cars.name,
            cars.bmdResultId,
            cars.datasetId,
            cars.species,
            cars.organ,
            cars.sex,
            cars.platform,
            cars.dataType,
            COUNT(car.id) as resultCount
        FROM categoryAnalysisResultsSets cars
        JOIN categoryAnalysisResults car ON car.categoryAnalysisResultsId = cars.id
        JOIN categoryIdentifiers ci ON car.categoryIdentifierId = ci.id
        WHERE ci.modelType = ?
        GROUP BY cars.id, cars.name, cars.bmdResultId, cars.datasetId, cars.species, cars.organ, cars.sex, cars.platform, cars.dataType
        ORDER BY cars.name
        """

        results = conn.execute(sql, [modelType]).fetchall()
        columns = [desc[0] for desc in conn.description] if conn.description else []

        analysis_sets = []
        for row in results:
            row_dict = dict(zip(columns, row))
            analysis_sets.append({
                "id": row_dict.get("id"),
                "name": row_dict.get("name"),
                "bmdResultRef": row_dict.get("bmdResultId"),  # Map to expected field name
                "datasetId": row_dict.get("datasetId"),
                "species": row_dict.get("species"),
                "organ": row_dict.get("organ"),
                "sex": row_dict.get("sex"),
                "platform": row_dict.get("platform"),
                "dataType": row_dict.get("dataType"),
                "resultCount": row_dict.get("resultCount")  # Number of results in this set
            })

        return {
            "analysisResultsSets": analysis_sets,
            "count": len(analysis_sets),
            "pin_name": current_pin_name
        }

    except duckdb.Error as e:
        raise HTTPException(500, f"DuckDB query error: {str(e)}")
    except Exception as e:
        raise HTTPException(500, f"Failed to get category analysis results sets: {str(e)}")

@app.get("/version")
def version_info():
    """Get version information for the service and DuckDB"""
    try:
        duckdb_version = duckdb.version if hasattr(duckdb, 'version') else "unknown"
    except:
        duckdb_version = "unknown"

    return {
        "service": "BMD Express DuckDB Pin Service",
        "version": "1.0.0",
        "duckdb_version": duckdb_version,
        "pins_available": PINS_AVAILABLE,
        "arrow_batch_size": settings.ARROW_BATCH_SIZE,
        "max_rows": settings.MAX_ROWS
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)