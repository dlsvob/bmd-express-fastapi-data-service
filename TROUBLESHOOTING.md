# Troubleshooting Guide

Common issues and solutions for the BMD Express Data Service.

## Permission Errors

### `PermissionError: [Errno 13] Permission denied: '/storage'`

**Cause:** The `DATA_PATH` environment variable doesn't match your storage mount.

**Solution:**

1. **Check your storage mount:**
   ```bash
   dokku storage:list your-app-name
   ```

2. **The second path is what matters:**
   ```
   /var/lib/dokku/data/storage/bmd-data:/data
                                         ^^^^^ This is what the app sees
   ```

3. **Set DATA_PATH to match:**
   ```bash
   dokku config:set your-app DATA_PATH=/data
   ```

4. **Common mount patterns:**
   ```bash
   # Mount                                           → DATA_PATH
   /var/lib/dokku/data/storage/bmd-data:/data       → /data
   /var/lib/dokku/data/storage/bmd-data:/storage    → /storage
   /var/lib/dokku/data/storage/bmd-data:/app/data   → /app/data
   ```

### `PermissionError` when creating directories

**Cause:** App doesn't have write permissions to the mounted directory.

**Solution:**

1. **On Dokku host, fix permissions:**
   ```bash
   sudo chown -R dokku:dokku /var/lib/dokku/data/storage/bmd-data
   sudo chmod -R 755 /var/lib/dokku/data/storage/bmd-data
   ```

2. **Rebuild the app:**
   ```bash
   dokku ps:rebuild your-app
   ```

## File Upload Issues

### Upload fails with "Invalid parquet file"

**Possible causes:**
1. File is corrupted
2. File is not actually a parquet file
3. PyArrow version mismatch

**Solution:**

1. **Validate file locally:**
   ```python
   import pyarrow.parquet as pq
   table = pq.read_table('your_file.parquet')
   print(f"Rows: {len(table)}")
   print(f"Columns: {table.column_names}")
   ```

2. **Check file format:**
   ```bash
   file your_file.parquet
   # Should show: "Apache Parquet"
   ```

3. **Try validation endpoint first:**
   ```bash
   curl -X POST "http://your-app/upload/test/validate-file" \
     -F "file=@your_file.parquet"
   ```

### Upload succeeds but table not found

**Cause:** Table name extraction may not match expected name.

**Solution:**

1. **Check what table names were created:**
   ```bash
   curl "http://your-app/projects/your-project/table-names"
   ```

2. **Use explicit table name:**
   ```bash
   curl -X POST "http://your-app/upload/your-project/file" \
     -F "file=@data.parquet" \
     -F "table_name=my_custom_table"
   ```

3. **Follow naming convention:**
   - Use: `bmdexpress_probes_1.parquet` → creates `probes` table
   - Or: `probes.parquet` → creates `probes` table

## Connection Issues

### "No database connection. Connect to a pin first."

**Cause:** Trying to query before connecting to a project.

**Solution:**

```bash
# 1. First connect to project
curl -X POST "http://your-app/projects/my-project/connect"

# 2. Then query
curl -X POST "http://your-app/query/json" \
  -d '{"sql": "SELECT * FROM probes LIMIT 10"}'
```

### "Project not found"

**Cause:** Project directory doesn't exist or DATA_PATH is wrong.

**Solution:**

1. **Check DATA_PATH:**
   ```bash
   dokku config:get your-app DATA_PATH
   ```

2. **List projects:**
   ```bash
   curl "http://your-app/projects/"
   ```

3. **Create project by uploading a file:**
   ```bash
   curl -X POST "http://your-app/upload/my-project/file" \
     -F "file=@test.parquet"
   ```

## Query Issues

### Query returns empty results

**Possible causes:**
1. Table is actually empty
2. Wrong table name
3. Data not loaded correctly

**Solution:**

1. **Check row count:**
   ```bash
   curl -X POST "http://your-app/query/json" \
     -d '{"sql": "SELECT COUNT(*) as count FROM your_table"}'
   ```

2. **List all tables:**
   ```bash
   curl "http://your-app/connect/tables"
   ```

3. **Check table schema:**
   ```bash
   curl "http://your-app/connect/schema/your_table"
   ```

### "Table does not exist" error

**Cause:** Table name doesn't match what was created.

**Solution:**

1. **List available tables:**
   ```bash
   curl "http://your-app/connect/tables"
   ```

2. **Check table name mapping:**
   - Filename: `bmdexpress_categoryAnalysisResults_1.parquet`
   - Table: `category_analysis_results` (snake_case)

## Dokku Deployment Issues

### App crashes on startup

**Check logs:**
```bash
dokku logs your-app --tail 100
```

**Common causes:**
1. Missing environment variables
2. Storage mount not configured
3. Port already in use

**Solution:**

```bash
# Verify all required config
dokku config your-app

# Should see:
# DATA_MODE=filesystem
# DATA_PATH=/data

# Check storage mount
dokku storage:list your-app

# Rebuild
dokku ps:rebuild your-app
```

### Changes not taking effect

**Solution:**

```bash
# 1. Commit changes
git add .
git commit -m "Fix configuration"

# 2. Push to Dokku
git push dokku main

# 3. Or rebuild
dokku ps:rebuild your-app
```

## Development Issues

### Module not found errors

**Cause:** Dependencies not installed.

**Solution:**

```bash
# Install dependencies
pip install -r requirements.txt

# Or use virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Cannot run test scripts

**Cause:** Service not running or dependencies missing.

**Solution:**

```bash
# 1. Start service
uvicorn main:app --reload

# 2. In another terminal, run tests
python test_upload_workflow.py

# Or specify custom URL
python test_upload_workflow.py --url http://your-app.dokku.me
```

## Data Issues

### Parquet file version compatibility

**Cause:** File created with newer parquet version than PyArrow supports.

**Solution:**

```bash
# Check PyArrow version
python -c "import pyarrow; print(pyarrow.__version__)"

# Upgrade if needed
pip install --upgrade pyarrow
```

### Large files fail to upload

**Cause:** Server body size limit.

**Solution:**

1. **For nginx (Dokku):**
   ```bash
   dokku nginx:set your-app client-max-body-size 100m
   dokku ps:rebuild your-app
   ```

2. **For local development:**
   - Files are only limited by disk space

3. **Or split into smaller files:**
   ```python
   import pyarrow.parquet as pq
   table = pq.read_table('large_file.parquet')

   # Split into chunks
   chunk_size = 100000
   for i in range(0, len(table), chunk_size):
       chunk = table.slice(i, min(chunk_size, len(table) - i))
       pq.write_table(chunk, f'file_part_{i//chunk_size}.parquet')
   ```

## Health Check

### Verify service is working

```bash
# 1. Health check
curl http://your-app/health

# 2. List projects (should return empty list if none uploaded)
curl http://your-app/projects/

# 3. Try uploading test file
curl -X POST "http://your-app/upload/test-project/validate-file" \
  -F "file=@test.parquet"
```

## Getting Help

If you're still having issues:

1. **Check logs:**
   ```bash
   # Dokku
   dokku logs your-app --tail 100

   # Local
   # Logs appear in terminal where uvicorn is running
   ```

2. **Enable debug mode:**
   ```bash
   dokku config:set your-app DEBUG=true
   dokku ps:restart your-app
   ```

3. **Test with minimal example:**
   ```bash
   python test_upload_workflow.py
   ```

4. **Check documentation:**
   - [UPLOAD_API.md](UPLOAD_API.md) - Upload API reference
   - [DOKKU_MIGRATION.md](DOKKU_MIGRATION.md) - Dokku setup
   - [FILESYSTEM_MODE_QUICKSTART.md](FILESYSTEM_MODE_QUICKSTART.md) - Quick start

## Common Configuration Mistakes

### ❌ Wrong: DATA_PATH set to host path
```bash
dokku config:set app DATA_PATH=/var/lib/dokku/data/storage/bmd-data
```

### ✅ Correct: DATA_PATH set to container path
```bash
dokku config:set app DATA_PATH=/data
```

---

### ❌ Wrong: Mismatched paths
```bash
# Storage mount
dokku storage:mount app /var/lib/dokku/data/storage/bmd-data:/data

# But DATA_PATH is different
dokku config:set app DATA_PATH=/storage/data  # Wrong!
```

### ✅ Correct: Matching paths
```bash
# Storage mount
dokku storage:mount app /var/lib/dokku/data/storage/bmd-data:/data

# DATA_PATH matches container path
dokku config:set app DATA_PATH=/data  # Correct!
```

---

### ❌ Wrong: Using /storage without mounting it
```bash
# No storage mount, but using /storage
dokku config:set app DATA_PATH=/storage
```

### ✅ Correct: Use local ./data for development
```bash
# For local development
DATA_PATH=./data

# For Dokku with mount
dokku storage:mount app /path/on/host:/data
dokku config:set app DATA_PATH=/data
```
