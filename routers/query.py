from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any, Optional
from services.db_service import db_service
from models.responses import QueryRequest

router = APIRouter(prefix="/query", tags=["query"])

@router.post("/")
def execute_query(query_request: QueryRequest):
    """Execute a SQL query and return results as Arrow stream"""
    return db_service.execute_query(query_request.sql, query_request.limit)

@router.get("/json")
def execute_simple_query_json(sql: str, limit: Optional[int] = None):
    """Execute a simple SQL query via GET and return results as JSON"""
    return {
        "sql": sql,
        "limit": limit,
        "results": db_service.execute_query_json(sql, limit)
    }

@router.post("/json")
def execute_query_json(query_request: QueryRequest):
    """Execute a SQL query and return results as JSON"""
    return {
        "sql": query_request.sql,
        "limit": query_request.limit,
        "results": db_service.execute_query_json(query_request.sql, query_request.limit)
    }