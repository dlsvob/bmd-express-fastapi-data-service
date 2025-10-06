# Parquet File Upload API

The BMD Express Data Service now supports **direct upload of parquet files** via HTTP multipart form uploads.

## Quick Start

```bash
# 1. Start the service
uvicorn main:app --reload

# 2. Upload a parquet file
curl -X POST "http://localhost:8000/upload/my-project/file" \
  -F "file=@bmdexpress_probes_1.parquet"

# 3. Connect to the project
curl -X POST "http://localhost:8000/projects/my-project/connect"

# 4. Query the data
curl -X POST "http://localhost:8000/query/json" \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT * FROM probes LIMIT 10"}'
```

## API Endpoints

### Upload Single File

**POST** `/upload/{project_name}/file`

Upload a single parquet file to a project.

**Parameters:**
- `project_name` (path): Name of the project
- `file` (form-data): Parquet file to upload
- `table_name` (form-data, optional): Override table name
- `overwrite` (form-data, optional): Overwrite existing file (default: false)

**Example:**
```bash
curl -X POST "http://localhost:8000/upload/my-project/file" \
  -F "file=@bmdexpress_probes_1.parquet" \
  -F "overwrite=false"
```

**Response:**
```json
{
  "success": true,
  "project_name": "my-project",
  "filename": "bmdexpress_probes_1.parquet",
  "table_name": "probes",
  "file_size_bytes": 1234567,
  "row_count": 15000,
  "num_columns": 5,
  "columns": ["probe_id", "gene_symbol", "sequence", "expression_level", "platform"],
  "uploaded_at": "2024-01-15T10:30:00"
}
```

### Upload Multiple Files

**POST** `/upload/{project_name}/files`

Upload multiple parquet files to a project at once.

**Parameters:**
- `project_name` (path): Name of the project
- `files` (form-data, multiple): Multiple parquet files
- `overwrite` (form-data, optional): Overwrite existing files (default: false)

**Example:**
```bash
curl -X POST "http://localhost:8000/upload/my-project/files" \
  -F "files=@bmdexpress_probes_1.parquet" \
  -F "files=@bmdexpress_doseResponseExperiments_1.parquet" \
  -F "files=@bmdexpress_bmdResults_1.parquet" \
  -F "overwrite=false"
```

**Response:**
```json
{
  "success": true,
  "project_name": "my-project",
  "uploaded": 3,
  "failed": 0,
  "total": 3,
  "files": [
    {
      "filename": "bmdexpress_probes_1.parquet",
      "table_name": "probes",
      "row_count": 15000,
      "file_size_bytes": 1234567
    },
    ...
  ],
  "errors": null
}
```

### Validate File (Without Saving)

**POST** `/upload/{project_name}/validate-file`

Validate a parquet file without saving it.

**Parameters:**
- `project_name` (path): Name of the project
- `file` (form-data): Parquet file to validate

**Example:**
```bash
curl -X POST "http://localhost:8000/upload/my-project/validate-file" \
  -F "file=@bmdexpress_probes_1.parquet"
```

**Response:**
```json
{
  "valid": true,
  "filename": "bmdexpress_probes_1.parquet",
  "message": "File is a valid parquet file",
  "metadata": {
    "row_count": 15000,
    "num_columns": 5,
    "columns": ["probe_id", "gene_symbol", "sequence", "expression_level", "platform"],
    "file_size_bytes": 1234567
  }
}
```

### Delete File

**DELETE** `/upload/{project_name}/file/{filename}`

Delete a specific parquet file from a project.

**Example:**
```bash
curl -X DELETE "http://localhost:8000/upload/my-project/file/bmdexpress_probes_1.parquet"
```

**Response:**
```json
{
  "success": true,
  "message": "File 'bmdexpress_probes_1.parquet' deleted from project 'my-project'",
  "project_name": "my-project",
  "filename": "bmdexpress_probes_1.parquet"
}
```

### Delete Project

**DELETE** `/upload/{project_name}`

Delete an entire project directory.

**Parameters:**
- `project_name` (path): Name of the project
- `force` (query, optional): Force delete even if not empty (default: false)

**Example:**
```bash
# Delete empty project
curl -X DELETE "http://localhost:8000/upload/my-project"

# Force delete with all files
curl -X DELETE "http://localhost:8000/upload/my-project?force=true"
```

**Response:**
```json
{
  "success": true,
  "message": "Project 'my-project' deleted",
  "project_name": "my-project"
}
```

## File Naming Conventions

The service automatically extracts table names from filenames:

| Filename | Detected Table Name |
|----------|---------------------|
| `bmdexpress_probes_1.parquet` | `probes` |
| `bmdexpress_categoryAnalysisResults_1.parquet` | `category_analysis_results` |
| `bmdexpress_doseResponseExperiments_1.parquet` | `dose_response_experiments` |
| `bmdexpress_bmdResults_1.parquet` | `bmd_results` |
| `simple_table.parquet` | `simple_table` |

### Custom Table Names

You can override the automatic table name detection:

```bash
curl -X POST "http://localhost:8000/upload/my-project/file" \
  -F "file=@data.parquet" \
  -F "table_name=custom_table_name"
```

## Validation

Files are validated before being saved:

1. **File Extension**: Must be `.parquet`
2. **Parquet Format**: Must be valid Apache Parquet format
3. **Readability**: Must be readable by PyArrow
4. **Metadata**: Must have valid schema and row count

If validation fails, the file is **not saved** and an error is returned.

## Security

### Path Safety
- Project names can only contain: `a-z`, `A-Z`, `0-9`, `-`, `_`
- No directory traversal (`..`, `/`, `\`) allowed
- Maximum filename length: 255 characters

### File Size Limits
- Default: No hard limit (controlled by server configuration)
- Set `client_max_body_size` in nginx/proxy for production

### Overwrite Protection
- By default, existing files cannot be overwritten
- Use `overwrite=true` to explicitly replace files

## Complete Workflow Example

### 1. Create Parquet Files (Python)

```python
import pyarrow as pa
import pyarrow.parquet as pq

# Create sample data
data = {
    'probe_id': ['P001', 'P002', 'P003'],
    'gene_symbol': ['GENE1', 'GENE2', 'GENE3'],
    'expression': [10.5, 20.3, 15.7]
}

# Write to parquet
table = pa.table(data)
pq.write_table(table, 'bmdexpress_probes_1.parquet')
```

### 2. Upload Files

```bash
# Single file
curl -X POST "http://localhost:8000/upload/my-study/file" \
  -F "file=@bmdexpress_probes_1.parquet"

# Multiple files
curl -X POST "http://localhost:8000/upload/my-study/files" \
  -F "files=@bmdexpress_probes_1.parquet" \
  -F "files=@bmdexpress_doseResponseExperiments_1.parquet"
```

### 3. Verify Upload

```bash
# List projects
curl "http://localhost:8000/projects/"

# Get project info
curl "http://localhost:8000/projects/my-study/info"
```

### 4. Connect and Query

```bash
# Connect to project
curl -X POST "http://localhost:8000/projects/my-study/connect"

# Query data
curl -X POST "http://localhost:8000/query/json" \
  -H "Content-Type: application/json" \
  -d '{"sql": "SELECT * FROM probes LIMIT 10"}'
```

## Programming Language Examples

### Python

```python
import requests

# Upload file
with open('bmdexpress_probes_1.parquet', 'rb') as f:
    response = requests.post(
        'http://localhost:8000/upload/my-project/file',
        files={'file': f},
        data={'overwrite': 'false'}
    )
    print(response.json())

# Upload multiple files
files = [
    ('files', open('bmdexpress_probes_1.parquet', 'rb')),
    ('files', open('bmdexpress_bmdResults_1.parquet', 'rb'))
]
response = requests.post(
    'http://localhost:8000/upload/my-project/files',
    files=files,
    data={'overwrite': 'false'}
)
print(response.json())
```

### JavaScript (Node.js)

```javascript
const FormData = require('form-data');
const fs = require('fs');
const axios = require('axios');

// Upload file
const form = new FormData();
form.append('file', fs.createReadStream('bmdexpress_probes_1.parquet'));
form.append('overwrite', 'false');

axios.post('http://localhost:8000/upload/my-project/file', form, {
    headers: form.getHeaders()
}).then(response => {
    console.log(response.data);
});
```

### Java

```java
import java.io.File;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;

// Upload file
HttpClient client = HttpClient.newHttpClient();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("http://localhost:8000/upload/my-project/file"))
    .POST(HttpRequest.BodyPublishers.ofFile(Path.of("bmdexpress_probes_1.parquet")))
    .header("Content-Type", "multipart/form-data")
    .build();

HttpResponse<String> response = client.send(request,
    HttpResponse.BodyHandlers.ofString());

System.out.println(response.body());
```

### cURL with Authentication (if added)

```bash
curl -X POST "http://localhost:8000/upload/my-project/file" \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -F "file=@bmdexpress_probes_1.parquet"
```

## Error Handling

### Common Errors

**400 Bad Request**
- Invalid project name
- Invalid filename
- File is not a valid parquet file
- Project is not empty (for delete without force)

**404 Not Found**
- File not found (for delete)
- Project not found (for delete)

**409 Conflict**
- File already exists (use `overwrite=true`)

**500 Internal Server Error**
- File system error
- Parquet read error

### Error Response Format

```json
{
  "detail": "File 'test.parquet' already exists in project 'my-project'. Use overwrite=true to replace."
}
```

## Best Practices

### 1. Validate Before Upload
Always validate files before uploading to avoid wasting bandwidth:

```bash
curl -X POST "http://localhost:8000/upload/my-project/validate-file" \
  -F "file=@myfile.parquet"
```

### 2. Use Batch Upload
Upload multiple files at once for better performance:

```bash
curl -X POST "http://localhost:8000/upload/my-project/files" \
  -F "files=@file1.parquet" \
  -F "files=@file2.parquet" \
  -F "files=@file3.parquet"
```

### 3. Organize by Project
Keep related datasets in the same project:

```
my-study/
├── bmdexpress_probes_1.parquet
├── bmdexpress_doseResponseExperiments_1.parquet
└── bmdexpress_bmdResults_1.parquet
```

### 4. Use Descriptive Project Names
Use meaningful, descriptive project names:

```bash
# Good
upload/liver-toxicity-2024/file
upload/mouse-dose-response-study-1/file

# Bad
upload/project1/file
upload/test/file
```

### 5. Check File Size
For large files, consider:
- Compressing parquet files (built-in parquet compression)
- Splitting into multiple smaller files
- Using server-side compression (gzip transfer encoding)

## Troubleshooting

### Upload Fails with "Invalid parquet file"

Check file validity:
```python
import pyarrow.parquet as pq
pq.read_table('myfile.parquet')  # Should not raise error
```

### Upload Succeeds but Table Not Found

Check table name mapping:
```bash
curl "http://localhost:8000/projects/my-project/table-names"
```

### Connection to Project Fails

Verify project exists and has files:
```bash
curl "http://localhost:8000/projects/my-project/info"
```

### Query Returns Empty Results

Check data was uploaded correctly:
```bash
curl -X POST "http://localhost:8000/query/json" \
  -d '{"sql": "SELECT COUNT(*) FROM your_table"}'
```

## Testing

Run the comprehensive test script:

```bash
# Make sure service is running
uvicorn main:app --reload

# Run test (in another terminal)
python test_upload_workflow.py

# Or with custom URL
python test_upload_workflow.py --url http://your-server:8000
```

The test script will:
1. Create sample parquet files
2. Validate files
3. Upload files (single and batch)
4. Connect to project
5. Query data
6. Clean up

## Next Steps

After uploading files:

1. **Connect to Project**: Use `/projects/{name}/connect`
2. **Explore Schema**: Use `/connect/tables` and `/connect/schema/{table}`
3. **Query Data**: Use `/query` or `/query/json`
4. **Export Results**: Use Arrow streaming for large result sets

See [FILESYSTEM_MODE_QUICKSTART.md](FILESYSTEM_MODE_QUICKSTART.md) for more details on querying and connecting.
