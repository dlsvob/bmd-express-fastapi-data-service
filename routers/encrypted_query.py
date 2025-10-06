"""
Encrypted Query Router

Provides endpoints for creating and executing encrypted queries.
Query parameters are encrypted to obfuscate the actual query being executed.
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from services.db_service import DatabaseService, db_service
from utils.query_encryption import get_encryption, QueryEncryption

router = APIRouter(prefix="/encrypted-query", tags=["Encrypted Query"])


# Request/Response models
class QueryParams(BaseModel):
    """Query parameters to be encrypted"""
    table: str = Field(..., description="Table name to query")
    columns: str = Field("*", description="Comma-separated column names (default: *)")
    where: Optional[str] = Field(None, description="WHERE clause (without 'WHERE' keyword)")
    order_by: Optional[str] = Field(None, description="ORDER BY clause")
    limit: int = Field(1000, description="Maximum rows to return", ge=1, le=100000)
    offset: int = Field(0, description="Number of rows to skip", ge=0)


class EncryptedQueryResponse(BaseModel):
    """Response containing encrypted query token"""
    token: str = Field(..., description="Encrypted query token")
    query_url: str = Field(..., description="Full URL to execute the query")


class QueryResultResponse(BaseModel):
    """Response containing query results"""
    table: str
    columns: List[str]
    rows: int
    results: List[Dict[str, Any]]


@router.post("/create", response_model=EncryptedQueryResponse)
def create_encrypted_query(
    params: QueryParams,
    encryption: QueryEncryption = Depends(get_encryption)
):
    """
    Create an encrypted query token from query parameters.

    This endpoint takes query parameters, encrypts them, and returns a token
    that can be used to execute the query without exposing the parameters.

    Example:
        POST /encrypted-query/create
        {
            "table": "categoryAnalysisResultsSets",
            "columns": "id,name,bmdResultId",
            "where": "sex='Male'",
            "limit": 50
        }

    Returns:
        {
            "token": "gAAAABl...<encrypted>...",
            "query_url": "http://server/encrypted-query/execute?token=gAAAABl..."
        }
    """
    try:
        # Encrypt query parameters
        token = encryption.encrypt_query_params(params.dict())

        # Build query URL (this would use actual server URL in production)
        query_url = f"/encrypted-query/execute?token={token}"

        return EncryptedQueryResponse(
            token=token,
            query_url=query_url
        )

    except Exception as e:
        raise HTTPException(500, f"Failed to create encrypted query: {str(e)}")


@router.get("/execute", response_model=QueryResultResponse)
def execute_encrypted_query(
    token: str,
    db: DatabaseService = Depends(lambda: db_service),
    encryption: QueryEncryption = Depends(get_encryption)
):
    """
    Execute a query using an encrypted token.

    This endpoint decrypts the query token and executes the query.

    Example:
        GET /encrypted-query/execute?token=gAAAABl...<encrypted>...

    Returns:
        {
            "table": "categoryAnalysisResultsSets",
            "columns": ["id", "name", "bmdResultId"],
            "rows": 42,
            "results": [...]
        }
    """
    # Check database connection
    if not db.conn:
        raise HTTPException(400, "No database connection. Connect to a project or PIN first.")

    try:
        # Decrypt query parameters
        params = encryption.decrypt_query_params(token)

        # Extract parameters
        table = params.get("table")
        columns = params.get("columns", "*")
        where = params.get("where")
        order_by = params.get("order_by")
        limit = params.get("limit", 1000)
        offset = params.get("offset", 0)

        if not table:
            raise HTTPException(400, "Missing required parameter: table")

        # Build SQL query
        sql = f"SELECT {columns} FROM {table}"

        if where:
            sql += f" WHERE {where}"

        if order_by:
            sql += f" ORDER BY {order_by}"

        sql += f" LIMIT {limit} OFFSET {offset}"

        # Execute query
        result = db.conn.execute(sql).fetchall()
        column_names = [desc[0] for desc in db.conn.description]

        # Convert to list of dicts
        results = []
        for row in result:
            row_dict = {}
            for i, value in enumerate(row):
                row_dict[column_names[i]] = value
            results.append(row_dict)

        return QueryResultResponse(
            table=table,
            columns=column_names,
            rows=len(results),
            results=results
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to execute query: {str(e)}")


@router.get("/generate-key")
def generate_encryption_key():
    """
    Generate a new encryption key for development/testing.

    **WARNING:** Only use this in development. In production, generate
    a key securely and set it as QUERY_ENCRYPTION_KEY environment variable.

    Returns:
        {
            "key": "base64-encoded-key",
            "instructions": "Set as QUERY_ENCRYPTION_KEY environment variable"
        }
    """
    from cryptography.fernet import Fernet

    key = Fernet.generate_key().decode()

    return {
        "key": key,
        "instructions": f"Set as environment variable: export QUERY_ENCRYPTION_KEY='{key}'"
    }
