from pydantic import BaseModel
from typing import List, Dict, Any, Optional

class HealthResponse(BaseModel):
    status: str
    message: str

class PinInfo(BaseModel):
    name: str
    title: str
    description: str
    pin_hash: str
    account_id: int
    file_size: int

class PinListResponse(BaseModel):
    pins: List[PinInfo]
    total_count: int

class TableInfo(BaseModel):
    table_name: str
    table_type: str

class TablesResponse(BaseModel):
    tables: List[TableInfo]
    database_path: Optional[str] = None
    pin_name: Optional[str] = None

class ColumnInfo(BaseModel):
    column_name: str
    column_type: str
    null: str
    key: str
    default: Optional[str] = None
    extra: Optional[str] = None

class SchemaResponse(BaseModel):
    table_name: str
    columns: List[ColumnInfo]

class QueryRequest(BaseModel):
    sql: str
    limit: Optional[int] = None

class ConnectionInfo(BaseModel):
    connected: bool
    pin_name: Optional[str] = None
    database_path: Optional[str] = None
    tables_count: Optional[int] = None

class ValidationResponse(BaseModel):
    valid: bool
    message: str
    details: Optional[Dict[str, Any]] = None

class SummaryInfo(BaseModel):
    experiments_count: int
    probes_count: int
    bmd_results_count: int
    category_results_count: int
    database_info: Dict[str, Any]

class VersionResponse(BaseModel):
    version: str
    duckdb_version: str
    pins_available: bool