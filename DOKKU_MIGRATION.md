# Dokku Migration Guide: PIN to Filesystem Access

This guide explains how to use the BMD Express Data Service on Dokku with filesystem-based storage instead of Posit Connect PINs.

## Overview

The service now supports **two modes** of data access:

1. **PIN Mode** (Posit Connect): Original implementation using Posit Connect's pin system
2. **Filesystem Mode** (Dokku): New implementation reading parquet files directly from mounted storage

## Architecture Changes

### What Changed

**Before (PIN Mode):**
- Used `services/pin_service.py` to download DuckDB files from Posit Connect
- Required Posit Connect environment and authentication
- Endpoints: `/pins/*`, `/connect/pin/{pin_name}`

**After (Filesystem Mode):**
- Added `services/filesystem_service.py` for direct file access
- Reads from Dokku persistent storage mount
- New endpoints: `/projects/*`, `/projects/{project_name}/connect`
- DuckDB operations work identically after connection

### Key Components

1. **FilesystemService** (`services/filesystem_service.py`)
   - Lists projects (directories) in mounted storage
   - Validates project structure
   - Extracts table names from parquet filenames
   - Maps parquet files to table names

2. **Updated DatabaseService** (`services/db_service.py`)
   - New method: `connect_to_project(project_name)`
   - Supports three connection modes:
     - `filesystem_duckdb`: Connect to .duckdb file from filesystem
     - `filesystem_parquet`: Create in-memory DuckDB with views over parquet files
     - `pin`: Original Posit Connect mode (still supported)

3. **Projects Router** (`routers/projects.py`)
   - `/projects/` - List available projects
   - `/projects/{name}/info` - Get project details
   - `/projects/{name}/validate` - Validate project
   - `/projects/{name}/table-names` - List tables
   - `/projects/{name}/connect` - Connect to project

## Dokku Setup

### 1. Create Storage Mount

```bash
# On Dokku server
# The mount name is 'data' - this will be accessible inside container at /data
dokku storage:ensure-directory bmd-express-data
dokku storage:mount bmd-express-service /var/lib/dokku/data/storage/bmd-express-data:/data
```

**Important:** The second path in the mount command (`/data`) is what the app sees inside the container.

### 2. Set Environment Variables

```bash
dokku config:set bmd-express-service \
  DATA_MODE=filesystem \
  DATA_PATH=/data \
  MAX_QUERY_TIME=300 \
  MAX_ROWS=1000000 \
  ARROW_BATCH_SIZE=50000
```

**Note:** `DATA_PATH=/data` must match the container path from your storage mount.

### 3. Deploy Service

```bash
git push dokku main
```

## Data Organization

### Directory Structure

Your Dokku storage should be organized as:

**On the Dokku host:**
```
/var/lib/dokku/data/storage/bmd-express-data/
├── project-name-1/
│   ├── data.duckdb                           # Option 1: Single DuckDB file
│   └── ...
├── project-name-2/
│   ├── bmdexpress_categoryAnalysisResults_*.parquet  # Option 2: Parquet files
│   ├── bmdexpress_doseResponseExperiments_*.parquet
│   ├── bmdexpress_probes_*.parquet
│   └── ...
└── project-name-3/
    └── ...
```

**Inside the container (what the app sees):**
```
/data/
├── project-name-1/
│   └── data.duckdb
├── project-name-2/
│   └── *.parquet files
└── project-name-3/
    └── ...
```

### Supported Formats

**Option 1: DuckDB File**
- Single `.duckdb` file per project
- Service connects directly (read-only)
- Best for pre-processed data

**Option 2: Individual Parquet Files**
- Multiple `.parquet` files per project
- Service creates in-memory DuckDB with views
- Naming convention: `bmdexpress_TABLENAME_*.parquet` or `TABLENAME.parquet`

### Table Name Mapping

Parquet filenames are automatically mapped to snake_case table names:

| Filename Pattern | Table Name |
|-----------------|------------|
| `bmdexpress_categoryAnalysisResults_*.parquet` | `category_analysis_results` |
| `bmdexpress_doseResponseExperiments_*.parquet` | `dose_response_experiments` |
| `bmdexpress_probes_*.parquet` | `probes` |
| `bmdexpress_bmdResults_*.parquet` | `bmd_results` |

## API Changes

### Migration Path for Existing Clients

**Old PIN-based workflow:**
```bash
# 1. List pins
GET /pins

# 2. Connect to pin
POST /connect/pin/my-bmd-data

# 3. Query
POST /query
```

**New Filesystem workflow:**
```bash
# 1. List projects
GET /projects

# 2. Connect to project
POST /projects/my-bmd-data/connect

# 3. Query (same as before)
POST /query
```

### New Endpoints

#### List Projects
```bash
GET /projects/
```
**Response:**
```json
{
  "projects": [
    {
      "name": "my-bmd-data",
      "path": "/storage/data/my-bmd-data",
      "has_duckdb": true,
      "has_parquet": false,
      "file_count": 1,
      "modified": 1234567890.0
    }
  ],
  "total_count": 1,
  "data_path": "/storage/data"
}
```

#### Get Project Info
```bash
GET /projects/{project_name}/info
```
**Response:**
```json
{
  "name": "my-bmd-data",
  "path": "/storage/data/my-bmd-data",
  "has_duckdb": false,
  "has_parquet": true,
  "parquet_files": [
    {
      "filename": "bmdexpress_probes_1.parquet",
      "table_name": "probes",
      "path": "/storage/data/my-bmd-data/bmdexpress_probes_1.parquet",
      "size_mb": 45.2
    }
  ],
  "total_size_mb": 250.5
}
```

#### Connect to Project
```bash
POST /projects/{project_name}/connect
```
**Response:**
```json
{
  "connected": true,
  "mode": "filesystem_parquet",
  "project_name": "my-bmd-data",
  "table_count": 15,
  "tables": ["probes", "dose_response_experiments", ...]
}
```

### Unchanged Endpoints

After connecting (via PIN or filesystem), these work identically:

- `GET /connect/tables` - List tables
- `GET /connect/schema/{table_name}` - Get schema
- `POST /query` - Execute SQL (Arrow response)
- `POST /query/json` - Execute SQL (JSON response)
- `GET /connect/summary` - Database summary

## Uploading Data to Dokku

### Method 1: Upload API (Recommended)

```bash
# Upload parquet files directly via HTTP
curl -X POST "https://your-app.dokku.me/upload/my-project/file" \
  -F "file=@bmdexpress_probes_1.parquet"

# Or upload multiple files at once
curl -X POST "https://your-app.dokku.me/upload/my-project/files" \
  -F "files=@bmdexpress_probes_1.parquet" \
  -F "files=@bmdexpress_bmdResults_1.parquet"
```

See [UPLOAD_API.md](UPLOAD_API.md) for complete upload API documentation.

### Method 2: SCP/rsync

```bash
# From your local machine to Dokku host
scp -r ./my-bmd-data/ dokku@your-server:/var/lib/dokku/data/storage/bmd-express-data/

# Or with rsync
rsync -avz ./my-bmd-data/ dokku@your-server:/var/lib/dokku/data/storage/bmd-express-data/my-bmd-data/
```

### Method 3: Direct Copy on Server

```bash
# SSH to Dokku server
ssh dokku@your-server

# Copy files into the mounted directory
sudo cp -r /tmp/my-bmd-data /var/lib/dokku/data/storage/bmd-express-data/

# Fix permissions if needed
sudo chown -R dokku:dokku /var/lib/dokku/data/storage/bmd-express-data/
```

## Testing the Migration

### 1. Verify Storage Mount
```bash
dokku storage:list bmd-express-service
```

### 2. Check Environment
```bash
dokku config bmd-express-service
```

### 3. Test Endpoints

```bash
# List projects
curl https://your-app.dokku.me/projects/

# Get project info
curl https://your-app.dokku.me/projects/my-bmd-data/info

# Connect to project
curl -X POST https://your-app.dokku.me/projects/my-bmd-data/connect

# Query data
curl -X POST https://your-app.dokku.me/query/json \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT COUNT(*) FROM probes"}'
```

### 4. Check Health
```bash
curl https://your-app.dokku.me/health
```

## Backward Compatibility

**PIN endpoints remain available** when `DATA_MODE=pin`:

- All `/pins/*` endpoints still work
- `/connect/pin/{pin_name}` still works
- No breaking changes for Posit Connect deployments

## Troubleshooting

### "Project not found"
- Check that directory exists in `/storage/data/`
- Verify Dokku storage mount: `dokku storage:list`
- Check file permissions

### "No .duckdb or .parquet files found"
- Verify files are in project directory
- Check file extensions (must be `.duckdb` or `.parquet`)
- Ensure files aren't in subdirectories

### "Failed to create view"
- Check parquet file integrity
- Verify DuckDB can read the parquet format
- Check file permissions

### Connection Times Out
- Increase `MAX_QUERY_TIME` environment variable
- Check DuckDB file size (very large files may take time to connect)

## Performance Considerations

### DuckDB File vs. Parquet Files

**DuckDB File:**
- ✅ Faster initial connection
- ✅ Optimized indexes and statistics
- ❌ Requires more storage (data + metadata)

**Parquet Files:**
- ✅ Smaller storage footprint
- ✅ Easier to update individual tables
- ❌ Slower first query (building indexes in-memory)
- ✅ Good for read-heavy workloads

### Recommendations

- **Small datasets (<1GB)**: Either format works well
- **Large datasets (>10GB)**: Use DuckDB file for better performance
- **Frequently updated data**: Use parquet files for easier updates
- **Read-only archives**: Use DuckDB file with optimizations

## Migration Checklist

- [ ] Set up Dokku storage mount
- [ ] Configure `DATA_MODE=filesystem` environment variable
- [ ] Configure `DATA_PATH` to point to storage mount
- [ ] Upload data to mounted storage
- [ ] Verify directory structure
- [ ] Test `/projects/` endpoint
- [ ] Test connection to a project
- [ ] Test queries against connected project
- [ ] Update client applications to use `/projects/*` endpoints
- [ ] Monitor performance and adjust settings as needed
