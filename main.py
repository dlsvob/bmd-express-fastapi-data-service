from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from settings import settings

# Import routers
from routers import health, pins, database, query, metadata, projects, upload, project_hierarchy

app = FastAPI(
    title="BMD Express DuckDB Data Service",
    description="Access DuckDB files from Posit Connect pins or filesystem with Arrow streaming. Upload parquet files directly.",
    version="2.1.0"
)

# Add CORS middleware for web clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router)
app.include_router(pins.router)
app.include_router(projects.router)  # Filesystem-based access
app.include_router(upload.router)    # File upload
app.include_router(database.router)
app.include_router(query.router)     # Encrypted query endpoints
app.include_router(metadata.router)
app.include_router(project_hierarchy.router)  # Project hierarchy tree

# Legacy endpoints for backwards compatibility - redirect to new endpoints
@app.get("/tables")
def legacy_get_tables():
    """Legacy endpoint - redirects to /connect/tables"""
    from routers.database import get_tables
    return get_tables()

@app.get("/disconnect")
def legacy_disconnect():
    """Legacy endpoint - redirects to /connect/disconnect"""
    from routers.database import disconnect
    return disconnect()

@app.get("/schema/{table_name}")
def legacy_get_schema(table_name: str):
    """Legacy endpoint - redirects to /connect/schema/{table_name}"""
    from routers.database import get_table_schema
    return get_table_schema(table_name)

@app.post("/query")
def legacy_execute_query(query_request: dict):
    """Legacy endpoint - redirects to /query/"""
    from routers.query import execute_query
    from models.responses import QueryRequest
    return execute_query(QueryRequest(**query_request))

@app.get("/query/json")
def legacy_execute_simple_query_json(sql: str, limit: int = None):
    """Legacy endpoint - redirects to /query/json"""
    from routers.query import execute_simple_query_json
    return execute_simple_query_json(sql, limit)

@app.post("/query/json")
def legacy_execute_query_json(query_request: dict):
    """Legacy endpoint - redirects to /query/json"""
    from routers.query import execute_query_json
    from models.responses import QueryRequest
    return execute_query_json(QueryRequest(**query_request))

@app.get("/query/count/{table_name}")
def legacy_get_table_count(table_name: str):
    """Legacy endpoint - redirects to /connect/count/{table_name}"""
    from routers.database import get_table_count
    return get_table_count(table_name)

@app.get("/validate/pin/{pin_name:path}")
def legacy_validate_pin(pin_name: str):
    """Legacy endpoint - redirects to /pins/{pin_name}/validate"""
    from routers.pins import validate_pin
    return validate_pin(pin_name)

@app.get("/sample/{table_name}")
def legacy_get_table_sample(table_name: str, limit: int = 100):
    """Legacy endpoint - redirects to /connect/sample/{table_name}"""
    from routers.database import get_table_sample
    return get_table_sample(table_name, limit)

@app.get("/summary")
def legacy_get_summary():
    """Legacy endpoint - redirects to /connect/summary"""
    from routers.database import get_database_summary
    return get_database_summary()

@app.get("/projects")
def legacy_get_projects():
    """Legacy endpoint - redirects to /connect/projects"""
    from routers.database import get_projects
    return get_projects()

@app.get("/categoryAnalysisResultsSets")
def legacy_get_category_analysis_results():
    """Legacy endpoint - redirects to /connect/category-analysis-results"""
    from routers.database import get_category_analysis_results
    return get_category_analysis_results()

@app.get("/pin/{pin_name:path}/info")
def legacy_get_pin_info(pin_name: str):
    """Legacy endpoint - redirects to /pins/{pin_name}/info"""
    from routers.pins import get_pin_info
    return get_pin_info(pin_name)

@app.post("/connect/pin/{pin_name:path}")
def legacy_connect_to_pin(pin_name: str):
    """Legacy endpoint - redirects to /connect/pin/{pin_name}"""
    from routers.database import connect_to_pin
    return connect_to_pin(pin_name)

@app.get("/pin/{pin_name:path}/table-names")
def legacy_get_pin_table_names(pin_name: str):
    """Legacy endpoint - redirects to /pins/{pin_name}/table-names"""
    from routers.pins import get_pin_table_names
    return get_pin_table_names(pin_name)