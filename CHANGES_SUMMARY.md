# Changes Summary: PIN to Filesystem Migration

## Overview

Added filesystem-based data access as an alternative to Posit Connect PIN system, enabling deployment on Dokku and other platforms with mounted storage.

## New Files Created

### Services
- **`services/filesystem_service.py`** - New service for direct filesystem access
  - Lists projects from mounted storage
  - Validates project structure
  - Extracts table names from parquet filenames
  - Provides file metadata and statistics

### Routers
- **`routers/projects.py`** - New REST API endpoints for filesystem access
  - `GET /projects/` - List projects
  - `GET /projects/{name}/info` - Get project details
  - `GET /projects/{name}/validate` - Validate project
  - `GET /projects/{name}/table-names` - List tables
  - `POST /projects/{name}/connect` - Connect to project

### Documentation
- **`DOKKU_MIGRATION.md`** - Comprehensive migration guide
- **`FILESYSTEM_MODE_QUICKSTART.md`** - Quick reference guide
- **`CHANGES_SUMMARY.md`** - This file

## Modified Files

### Core Services
- **`services/db_service.py`**
  - Added `connect_to_project()` method for filesystem connections
  - Added support for three connection modes:
    - `pin` - Original Posit Connect PIN mode
    - `filesystem_duckdb` - Direct DuckDB file from filesystem
    - `filesystem_parquet` - In-memory DuckDB with parquet file views
  - Updated `disconnect()` to handle all modes
  - Updated `get_connection_info()` to include mode and project info
  - Added parquet file tracking: `self.parquet_files` dictionary

### Configuration
- **`settings.py`**
  - Added `DATA_MODE` setting (default: 'filesystem')
  - Added `DATA_PATH` setting (default: '/storage/data')

- **`.env.example`**
  - Added filesystem mode configuration examples
  - Added Dokku storage path examples

### Main Application
- **`main.py`**
  - Imported `projects` router
  - Included projects router in app
  - Updated app title and description to reflect dual modes
  - Version bumped to 2.0.0

### Documentation
- **`README.md`**
  - Added filesystem mode documentation
  - Added project-based workflow
  - Added Dokku deployment instructions
  - Reorganized sections for PIN vs Filesystem modes

## Key Features Added

### 1. Direct Parquet File Support
- Read individual parquet files without pre-processing into DuckDB
- Automatic table name extraction from filenames
- In-memory DuckDB creation with views over parquet files
- Supports BMDExpress naming conventions

### 2. Project-Based Organization
- Projects organized as directories in mounted storage
- Each project can contain DuckDB or parquet files
- Automatic discovery and validation
- File metadata tracking (size, modified date, etc.)

### 3. Flexible Connection Modes
```python
# Mode 1: PIN-based (original)
connect_to_pin("my-pin-name")

# Mode 2: Filesystem with DuckDB file
connect_to_project("my-project")  # Uses .duckdb file if available

# Mode 3: Filesystem with parquet files
connect_to_project("my-project")  # Falls back to parquet files
```

### 4. Table Name Mapping
Automatic conversion from camelCase filenames to snake_case table names:
- `bmdexpress_categoryAnalysisResults_*.parquet` → `category_analysis_results`
- `bmdexpress_doseResponseExperiments_*.parquet` → `dose_response_experiments`
- `bmdexpress_probes_*.parquet` → `probes`

## Backward Compatibility

✅ **100% backward compatible** with PIN mode:
- All existing `/pins/*` endpoints work unchanged
- All existing `/connect/pin/{name}` endpoints work unchanged
- Queries work identically regardless of connection mode
- No breaking changes to existing API contracts

## Configuration Changes

### Environment Variables (New)
```bash
DATA_MODE=filesystem         # or 'pin'
DATA_PATH=/storage/data      # filesystem mode only
```

### Environment Variables (Existing - Unchanged)
```bash
MAX_QUERY_TIME=300
MAX_ROWS=1000000
ARROW_BATCH_SIZE=50000
DEBUG=false
```

## API Changes

### New Endpoints
```
GET    /projects/
GET    /projects/{name}/info
GET    /projects/{name}/validate
GET    /projects/{name}/table-names
POST   /projects/{name}/connect
```

### Existing Endpoints (Unchanged)
```
GET    /pins/
POST   /connect/pin/{name}
GET    /disconnect
GET    /connect/tables
GET    /connect/schema/{table}
POST   /query
POST   /query/json
GET    /health
```

## Connection Flow Comparison

### PIN Mode (Existing)
```
1. GET /pins → List available pins
2. POST /connect/pin/{name} → Connect to pin
3. POST /query → Execute queries
```

### Filesystem Mode (New)
```
1. GET /projects → List available projects
2. POST /projects/{name}/connect → Connect to project
3. POST /query → Execute queries (same as PIN mode)
```

## Data Structure Requirements

### PIN Mode
```
Pin on Posit Connect
└── data.duckdb
```

### Filesystem Mode - Option 1 (DuckDB)
```
/storage/data/
└── my-project/
    └── data.duckdb
```

### Filesystem Mode - Option 2 (Parquet)
```
/storage/data/
└── my-project/
    ├── bmdexpress_probes_1.parquet
    ├── bmdexpress_doseResponseExperiments_1.parquet
    └── bmdexpress_bmdResults_1.parquet
```

## Deployment Scenarios

### Scenario 1: Posit Connect (PIN Mode)
```bash
# No changes needed - works as before
DATA_MODE=pin
```

### Scenario 2: Dokku with Storage Mount
```bash
# New deployment option
dokku storage:mount app /var/lib/dokku/data/storage:/storage/data
dokku config:set app DATA_MODE=filesystem DATA_PATH=/storage/data
```

### Scenario 3: Docker with Volume Mount
```bash
# New deployment option
docker run -v /host/data:/storage/data \
  -e DATA_MODE=filesystem \
  -e DATA_PATH=/storage/data \
  bmd-express-service
```

## Testing Additions Needed

Recommended tests to add (not implemented yet):

1. **Filesystem Service Tests**
   - List projects from directory
   - Extract table names from parquet filenames
   - Validate project structure
   - Handle missing directories gracefully

2. **Database Service Tests**
   - Connect to DuckDB file from filesystem
   - Connect to parquet files from filesystem
   - Switch between connection modes
   - Parquet file view creation

3. **Integration Tests**
   - End-to-end filesystem workflow
   - Query execution in filesystem mode
   - Error handling for invalid projects

## Performance Considerations

### Memory Usage
- **filesystem_duckdb mode**: Same as PIN mode (file-based)
- **filesystem_parquet mode**: Higher (in-memory DuckDB)

### Connection Speed
- **filesystem_duckdb mode**: Same as PIN mode
- **filesystem_parquet mode**: Slower first connection (creating views)

### Query Speed
- **All modes**: Similar once connected
- **filesystem_parquet mode**: May be slower for complex joins (no persistent indexes)

## Security Considerations

- Read-only connections maintained in all modes
- SELECT-only query restriction applies to all modes
- File system access limited to configured DATA_PATH
- No changes to existing security model

## Migration Checklist for Users

- [ ] Set up storage mount (Dokku/Docker)
- [ ] Configure DATA_MODE and DATA_PATH environment variables
- [ ] Upload data to mounted storage
- [ ] Verify directory structure
- [ ] Test /projects/ endpoint
- [ ] Test connection to a project
- [ ] Update client code to use /projects/* instead of /pins/*
- [ ] Verify queries work as expected

## Future Enhancements (Not Implemented)

Possible future additions:
1. **File Upload API** - Upload parquet files via HTTP
2. **Multi-file Parquet Tables** - Combine multiple parquet files into single table
3. **Caching** - Cache project metadata to reduce filesystem scans
4. **Compression** - Automatic parquet compression settings
5. **Schema Validation** - Validate parquet schema matches expected BMDExpress format
6. **Auto-indexing** - Create indexes on frequently queried columns in parquet mode
7. **Project Metadata** - Store project-level metadata in SQLite
