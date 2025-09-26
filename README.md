# BMD Express DuckDB Pin Service

A FastAPI service that provides HTTP/Arrow access to DuckDB files stored as pins in Posit Connect.

## Features

- **Pins Integration**: Automatically discover and connect to DuckDB files uploaded as pins
- **Arrow Streaming**: High-performance columnar data transfer using Apache Arrow IPC
- **Read-Only Safety**: Only SELECT queries allowed, read-only database connections
- **Multi-Format Output**: Both Arrow streams and JSON responses supported
- **Database Exploration**: Schema inspection, table sampling, and validation tools

## API Endpoints

### Connection Management
- `GET /pins` - List available DuckDB pins
- `POST /connect/pin/{pin_name}` - Connect to a DuckDB file from a pin
- `GET /disconnect` - Disconnect from current database
- `GET /pin/{pin_name}/info` - Get detailed info about a pin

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

### 1. List Available Pins
```bash
curl "https://connect.example.com/content/your-app/pins"
```

### 2. Connect to a Pin
```bash
curl -X POST "https://connect.example.com/content/your-app/connect/pin/my-bmd-data"
```

### 3. Query with Arrow Response
```bash
curl -X POST "https://connect.example.com/content/your-app/query" \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT * FROM category_analysis_results LIMIT 100"}'
```

### 4. Query with JSON Response
```bash
curl "https://connect.example.com/content/your-app/query/json?sql=SELECT COUNT(*) FROM datasets"
```

## User Workflow

1. **Upload DuckDB File**: Upload your `.duckdb` file as a pin in Posit Connect
2. **Connect**: Use the service to connect to your pinned database
3. **Explore**: Use schema and sampling endpoints to understand your data
4. **Query**: Execute SQL queries and get results via Arrow streams or JSON

## Pin Requirements

- Pin must contain a `.duckdb` file (can be in root or subdirectory)
- DuckDB file must be valid and readable
- Use the `/validate/pin/{pin_name}` endpoint to check before connecting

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

1. Install dependencies: `pip install -r requirements.txt`
2. Deploy to Posit Connect (the service will auto-discover pins)
3. Set any environment variables in Connect UI if needed

## Security

- Only SELECT queries are allowed (basic SQL injection protection)
- All database connections are read-only
- Inherits Posit Connect's authentication and authorization
- Pins access respects Connect's sharing permissions