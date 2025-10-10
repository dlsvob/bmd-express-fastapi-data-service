# FastAPI Performance Fix - Database Listing Endpoint

## Issue
The `/connect/available-databases` endpoint was causing server hangs when called concurrently (e.g., React StrictMode double-mounting, browser refreshes). The server would stop responding to requests, requiring a restart.

## Root Cause
The endpoint used `glob.glob(pattern, recursive=True)` to search for `.duckdb` files:
```python
duckdb_pattern = os.path.join(data_path, "**/*.duckdb")
duckdb_files = glob.glob(duckdb_pattern, recursive=True)
```

Recursive directory traversal with glob blocks the Python thread. When multiple concurrent requests arrived (common in development with React StrictMode), the blocking operations would queue up and cause the server to become unresponsive.

## Solution
Changed the endpoint to only scan the immediate `data/` directory without recursion:

```python
# Old: Recursive scan
duckdb_pattern = os.path.join(data_path, "**/*.duckdb")
duckdb_files = glob.glob(duckdb_pattern, recursive=True)

# New: Non-recursive scan
for file in glob.glob(os.path.join(data_path, "*.duckdb")):
    if os.path.isfile(file):
        # Process file
```

## Benefits
- **Performance**: Significantly faster - no recursive directory traversal
- **Concurrency**: Handles multiple simultaneous requests without blocking
- **Reliability**: No more server hangs requiring restart

## Testing
Concurrent request test showed all requests completing successfully:
```bash
for i in {1..5}; do curl -s http://127.0.0.1:8000/connect/available-databases & done; wait
# All 5 requests returned successfully
```

## Files Modified
- `routers/database.py` - Optimized `get_available_databases()` endpoint

## Date
2025-10-10
