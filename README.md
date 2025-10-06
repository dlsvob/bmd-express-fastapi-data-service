# BMD Express DuckDB Data Service

A FastAPI service that provides HTTP/Arrow access to DuckDB files stored as pins in Posit Connect **or** directly from filesystem (Dokku storage mounts).

## Features

- **Dual Access Modes**:
  - **PIN Mode**: Automatically discover and connect to DuckDB files uploaded as pins in Posit Connect
  - **Filesystem Mode**: Direct access to DuckDB/parquet files from mounted storage (Dokku, Docker volumes, etc.)
- **File Upload API**: Upload parquet files directly via HTTP multipart forms
- **Arrow Streaming**: High-performance columnar data transfer using Apache Arrow IPC
- **Read-Only Safety**: Only SELECT queries allowed, read-only database connections
- **Multi-Format Output**: Both Arrow streams and JSON responses supported
- **Database Exploration**: Schema inspection, table sampling, and validation tools
- **Parquet Support**: Create in-memory DuckDB from individual parquet files with automatic table mapping
- **File Management**: Upload, validate, and delete parquet files via REST API

## API Endpoints

### Connection Management (PIN Mode)
- `GET /pins` - List available DuckDB pins
- `POST /connect/pin/{pin_name}` - Connect to a DuckDB file from a pin
- `GET /pin/{pin_name}/info` - Get detailed info about a pin
- `GET /pin/{pin_name}/validate` - Validate pin contains usable DuckDB

### Connection Management (Filesystem Mode)
- `GET /projects` - List available projects (directories)
- `POST /projects/{project_name}/connect` - Connect to a project from filesystem
- `GET /projects/{project_name}/info` - Get detailed info about a project
- `GET /projects/{project_name}/validate` - Validate project structure
- `GET /projects/{project_name}/table-names` - Get table names without connecting

### Common Endpoints (Both Modes)
- `GET /disconnect` - Disconnect from current database
- `GET /connect/info` - Get current connection information

### File Upload (Filesystem Mode)
- `POST /upload/{project_name}/file` - Upload single parquet file
- `POST /upload/{project_name}/files` - Upload multiple parquet files
- `POST /upload/{project_name}/validate-file` - Validate file without saving
- `DELETE /upload/{project_name}/file/{filename}` - Delete a file
- `DELETE /upload/{project_name}` - Delete entire project

### Database Exploration
- `GET /tables` - List tables in connected database
- `GET /schema/{table_name}` - Get table schema
- `GET /summary` - Database summary with row counts
- `GET /sample/{table_name}` - Sample rows from table
- `GET /query/count/{table_name}` - Get row count for table

### Querying
- `POST /query` - Execute SQL and return Arrow IPC stream
- `GET /query/json?sql=...` - Execute SQL and return JSON
- `POST /query/json` - Execute SQL via POST body and return JSON

### Utilities
- `GET /validate/pin/{pin_name}` - Validate pin contains usable DuckDB
- `GET /health` - Service health check
- `GET /version` - Version information

## Usage Examples

### Upload and Query Workflow (Filesystem Mode)

```bash
# 1. Upload parquet files
curl -X POST "http://localhost:8000/upload/my-study/file" \
  -F "file=@bmdexpress_probes_1.parquet"

# 2. Connect to project
curl -X POST "http://localhost:8000/projects/my-study/connect"

# 3. Query data
curl -X POST "http://localhost:8000/query/json" \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT * FROM probes LIMIT 10"}'
```

### PIN Mode Workflow (Posit Connect)

```bash
# 1. List available pins
curl "https://connect.example.com/content/your-app/pins"

# 2. Connect to a pin
curl -X POST "https://connect.example.com/content/your-app/connect/pin/my-bmd-data"

# 3. Query with Arrow response
curl -X POST "https://connect.example.com/content/your-app/query" \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT * FROM category_analysis_results LIMIT 100"}'

# 4. Query with JSON response
curl "https://connect.example.com/content/your-app/query/json?sql=SELECT COUNT(*) FROM datasets"
```

## User Workflow

### PIN Mode (Posit Connect)
1. **Upload DuckDB File**: Upload your `.duckdb` file as a pin in Posit Connect
2. **Connect**: Use the service to connect to your pinned database
3. **Explore**: Use schema and sampling endpoints to understand your data
4. **Query**: Execute SQL queries and get results via Arrow streams or JSON

### Filesystem Mode (Dokku/Docker)

**Option A: Upload via API**
1. **Upload Files**: POST parquet files to `/upload/{project_name}/file`
2. **Connect**: POST to `/projects/{project_name}/connect`
3. **Query**: Execute SQL queries

**Option B: Manual File Copy**
1. **Copy Files**: Copy DuckDB or parquet files to mounted storage
2. **Organize**: Structure as `/data/project-name/*.{duckdb,parquet}`
3. **Connect**: POST to `/projects/{project_name}/connect`
4. **Query**: Execute SQL queries

## Data Requirements

### PIN Mode
- Pin must contain a `.duckdb` file (can be in root or subdirectory)
- DuckDB file must be valid and readable
- Use the `/pin/{pin_name}/validate` endpoint to check before connecting

### Filesystem Mode
- Project directory must contain `.duckdb` OR `.parquet` files
- Parquet naming: `bmdexpress_TABLENAME_*.parquet` or `TABLENAME.parquet`
- Use the `/projects/{project_name}/validate` endpoint to check before connecting

## Arrow Integration

The service streams query results as Apache Arrow IPC format for maximum performance:

```python
# Python client example
import requests
import pyarrow as pa

response = requests.post("https://your-app/query",
    json={"sql": "SELECT * FROM my_table"})

# Read Arrow stream
reader = pa.ipc.open_stream(response.content)
table = reader.read_all()
```

## Deployment

### Posit Connect (PIN Mode)
1. Install dependencies: `pip install -r requirements.txt`
2. Set `DATA_MODE=pin` in environment
3. Deploy to Posit Connect (the service will auto-discover pins)
4. Set any environment variables in Connect UI if needed

### Dokku (Filesystem Mode)
1. Create storage mount: `dokku storage:mount app /var/lib/dokku/data/storage/app-data:/storage/data`
2. Set environment variables:
   ```bash
   dokku config:set app DATA_MODE=filesystem DATA_PATH=/storage/data
   ```
3. Deploy: `git push dokku main`
4. Upload data via API or copy to `/var/lib/dokku/data/storage/app-data/`

**Additional Documentation:**
- [DOKKU_MIGRATION.md](DOKKU_MIGRATION.md) - Detailed Dokku setup instructions
- [UPLOAD_API.md](UPLOAD_API.md) - Upload API documentation
- [FILESYSTEM_MODE_QUICKSTART.md](FILESYSTEM_MODE_QUICKSTART.md) - Quick reference
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) - Common issues and solutions

## Security

- Only SELECT queries are allowed (basic SQL injection protection)
- All database connections are read-only
- Inherits Posit Connect's authentication and authorization
- Pins access respects Connect's sharing permissions