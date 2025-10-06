# Filesystem Mode Quick Start

## TL;DR

The service now reads parquet files **directly from disk** instead of requiring Posit Connect PINs.

## Quick Setup (Dokku)

```bash
# 1. Create storage mount (container sees it as /data)
dokku storage:mount bmd-express /var/lib/dokku/data/storage/bmd-data:/data

# 2. Set environment (DATA_PATH must match container path)
dokku config:set bmd-express DATA_MODE=filesystem DATA_PATH=/data

# 3. Deploy
git push dokku main

# 4. Upload data via API (recommended)
curl -X POST "https://your-app.dokku.me/upload/my-project/file" \
  -F "file=@bmdexpress_probes_1.parquet"

# OR upload data on server (alternative)
sudo mkdir -p /var/lib/dokku/data/storage/bmd-data/my-project
sudo cp *.parquet /var/lib/dokku/data/storage/bmd-data/my-project/
```

## Directory Structure

**Inside container (what the app sees):**
```
/data/
└── my-project/
    ├── bmdexpress_probes_1.parquet
    ├── bmdexpress_doseResponseExperiments_1.parquet
    └── bmdexpress_bmdResults_1.parquet
```

**On Dokku host (actual filesystem):**
```
/var/lib/dokku/data/storage/bmd-data/
└── my-project/
    ├── bmdexpress_probes_1.parquet
    ├── bmdexpress_doseResponseExperiments_1.parquet
    └── bmdexpress_bmdResults_1.parquet
```

## API Usage

```bash
# List projects
curl https://your-app.dokku.me/projects/

# Connect to project
curl -X POST https://your-app.dokku.me/projects/my-project/connect

# Query (same as before)
curl -X POST https://your-app.dokku.me/query/json \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT * FROM probes LIMIT 10"}'
```

## Key Changes

| Aspect | PIN Mode | Filesystem Mode |
|--------|----------|-----------------|
| **Data Source** | Posit Connect Pins | Mounted storage |
| **Connection** | `/connect/pin/{name}` | `/projects/{name}/connect` |
| **Discovery** | `/pins` | `/projects` |
| **File Format** | `.duckdb` only | `.duckdb` or `.parquet` |
| **Queries** | Same | Same |

## File Naming Conventions

Parquet files should follow this pattern:
- `bmdexpress_TABLENAME_*.parquet` → table `TABLENAME` (snake_case)
- `TABLENAME.parquet` → table `TABLENAME`

Examples:
- `bmdexpress_probes_1.parquet` → `probes`
- `bmdexpress_categoryAnalysisResults_1.parquet` → `category_analysis_results`
- `bmdexpress_doseResponseExperiments_1.parquet` → `dose_response_experiments`

## Environment Variables

```bash
# Required
DATA_MODE=filesystem
DATA_PATH=/data  # Must match the container path from storage mount

# Optional
MAX_QUERY_TIME=300
MAX_ROWS=1000000
ARROW_BATCH_SIZE=50000
DEBUG=false
```

**Important:** `DATA_PATH` must match the **container path** (second part of storage mount), not the host path.

## Testing Your Setup

```bash
# 1. Check health
curl https://your-app.dokku.me/health

# 2. List projects
curl https://your-app.dokku.me/projects/

# 3. Get project info
curl https://your-app.dokku.me/projects/my-project/info

# 4. Validate project
curl https://your-app.dokku.me/projects/my-project/validate

# 5. Connect
curl -X POST https://your-app.dokku.me/projects/my-project/connect

# 6. List tables
curl https://your-app.dokku.me/connect/tables

# 7. Query
curl -X POST https://your-app.dokku.me/query/json \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT COUNT(*) FROM probes"}'
```

## Troubleshooting

**"Project not found"**
→ Check storage mount: `dokku storage:list bmd-express`

**"No .duckdb or .parquet files found"**
→ Files must be in project root directory, not subdirectories

**Permission errors**
→ `sudo chown -R dokku:dokku /var/lib/dokku/data/storage/bmd-data`

## Migration from PIN Mode

No code changes needed! Just switch endpoints:

**Before:**
```javascript
// Connect
POST /connect/pin/my-bmd-data

// Query
POST /query
```

**After:**
```javascript
// Connect
POST /projects/my-bmd-data/connect

// Query (unchanged)
POST /query
```

## Performance Tips

- **Use DuckDB files** for large datasets (>10GB) - faster initial connection
- **Use parquet files** for easier table updates - just replace the file
- Set `ARROW_BATCH_SIZE` based on your network (default: 50000 rows)
- Monitor memory usage with in-memory DuckDB (filesystem_parquet mode)

## Next Steps

See [DOKKU_MIGRATION.md](DOKKU_MIGRATION.md) for comprehensive documentation.
