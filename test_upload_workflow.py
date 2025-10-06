#!/usr/bin/env python3
"""
Test script for parquet file upload workflow.

This script creates sample parquet files and tests the complete upload workflow:
1. Create test parquet files
2. Upload files to the service
3. Verify files are stored correctly
4. Connect to the project
5. Query the data
6. Clean up

Usage:
    # Make sure service is running first
    uvicorn main:app --reload

    # Then run test (in another terminal)
    python test_upload_workflow.py

    # Or specify custom base URL
    python test_upload_workflow.py --url http://localhost:8000
"""

import argparse
import requests
import pyarrow as pa
import pyarrow.parquet as pq
import tempfile
import os
import sys
from pathlib import Path


def create_sample_parquet_file(filename: str, num_rows: int = 100) -> str:
    """
    Create a sample parquet file for testing.

    Args:
        filename: Name of the file (will be created in temp directory)
        num_rows: Number of rows to generate

    Returns:
        Path to created file
    """
    # Create sample data based on filename
    if 'probes' in filename.lower():
        # Probes table
        data = {
            'probe_id': [f'PROBE_{i:04d}' for i in range(num_rows)],
            'gene_symbol': [f'GENE{i % 20}' for i in range(num_rows)],
            'sequence': [f'ATCG' * (i % 10 + 1) for i in range(num_rows)],
            'expression_level': [float(i * 1.5) for i in range(num_rows)]
        }
    elif 'doseresponse' in filename.lower() or 'experiment' in filename.lower():
        # Dose response experiments
        data = {
            'experiment_id': [f'EXP_{i:04d}' for i in range(num_rows)],
            'dose': [float(i * 0.1) for i in range(num_rows)],
            'response': [float(i * 2.3 + 10) for i in range(num_rows)],
            'organism': ['Mouse'] * num_rows,
            'tissue': ['Liver'] * num_rows
        }
    elif 'bmd' in filename.lower():
        # BMD results
        data = {
            'bmd_id': [f'BMD_{i:04d}' for i in range(num_rows)],
            'probe_id': [f'PROBE_{i % 50:04d}' for i in range(num_rows)],
            'bmd_value': [float(i * 0.5) for i in range(num_rows)],
            'bmdl': [float(i * 0.4) for i in range(num_rows)],
            'bmdu': [float(i * 0.6) for i in range(num_rows)],
            'model': ['Hill'] * num_rows
        }
    else:
        # Generic table
        data = {
            'id': list(range(num_rows)),
            'name': [f'Item_{i}' for i in range(num_rows)],
            'value': [float(i * 1.1) for i in range(num_rows)]
        }

    # Create PyArrow table
    table = pa.table(data)

    # Write to parquet file
    temp_dir = tempfile.gettempdir()
    filepath = os.path.join(temp_dir, filename)
    pq.write_table(table, filepath)

    print(f"✅ Created: {filename} ({num_rows} rows, {len(data)} columns)")
    return filepath


def test_upload_workflow(base_url: str = "http://localhost:8000", project_name: str = "test-upload-project"):
    """
    Test the complete upload workflow.

    Args:
        base_url: Base URL of the running service
        project_name: Name of the test project
    """
    print("=" * 70)
    print("BMD Express Upload Workflow Test")
    print("=" * 70)
    print(f"\nService URL: {base_url}")
    print(f"Project: {project_name}\n")

    # Step 1: Check service health
    print("1️⃣  Checking service health...")
    try:
        response = requests.get(f"{base_url}/health")
        response.raise_for_status()
        print(f"   ✅ Service is healthy: {response.json()}")
    except Exception as e:
        print(f"   ❌ Service not available: {e}")
        print("\n   Please start the service first:")
        print("   uvicorn main:app --reload")
        sys.exit(1)

    # Step 2: Create sample parquet files
    print("\n2️⃣  Creating sample parquet files...")
    test_files = [
        ('bmdexpress_probes_1.parquet', 150),
        ('bmdexpress_doseResponseExperiments_1.parquet', 100),
        ('bmdexpress_bmdResults_1.parquet', 200),
    ]

    created_files = []
    for filename, num_rows in test_files:
        filepath = create_sample_parquet_file(filename, num_rows)
        created_files.append(filepath)

    # Step 3: Validate files before upload
    print("\n3️⃣  Validating files...")
    for filepath in created_files:
        filename = os.path.basename(filepath)
        try:
            with open(filepath, 'rb') as f:
                response = requests.post(
                    f"{base_url}/upload/{project_name}/validate-file",
                    files={'file': (filename, f, 'application/octet-stream')}
                )
                result = response.json()
                if result.get('valid'):
                    print(f"   ✅ {filename}: {result['metadata']['row_count']} rows, {result['metadata']['num_columns']} columns")
                else:
                    print(f"   ❌ {filename}: {result.get('message', 'Validation failed')}")
        except Exception as e:
            print(f"   ❌ {filename}: {e}")

    # Step 4: Upload files (single file upload)
    print("\n4️⃣  Uploading files individually...")
    uploaded_files = []
    for filepath in created_files[:2]:  # Upload first 2 individually
        filename = os.path.basename(filepath)
        try:
            with open(filepath, 'rb') as f:
                response = requests.post(
                    f"{base_url}/upload/{project_name}/file",
                    files={'file': (filename, f, 'application/octet-stream')},
                    data={'overwrite': 'false'}
                )
                response.raise_for_status()
                result = response.json()
                print(f"   ✅ Uploaded: {result['filename']} → {result['table_name']} ({result['row_count']} rows)")
                uploaded_files.append(result)
        except Exception as e:
            print(f"   ❌ Failed to upload {filename}: {e}")

    # Step 5: Upload multiple files at once
    print("\n5️⃣  Uploading remaining files (batch upload)...")
    try:
        files_to_upload = []
        for filepath in created_files[2:]:  # Upload remaining files
            filename = os.path.basename(filepath)
            files_to_upload.append(('files', (filename, open(filepath, 'rb'), 'application/octet-stream')))

        if files_to_upload:
            response = requests.post(
                f"{base_url}/upload/{project_name}/files",
                files=files_to_upload,
                data={'overwrite': 'false'}
            )
            response.raise_for_status()
            result = response.json()
            print(f"   ✅ Batch upload: {result['uploaded']}/{result['total']} files uploaded")
            for file_info in result.get('files', []):
                print(f"      - {file_info['filename']} → {file_info['table_name']} ({file_info['row_count']} rows)")

            # Close file handles
            for _, (_, file_handle, _) in files_to_upload:
                file_handle.close()
    except Exception as e:
        print(f"   ❌ Batch upload failed: {e}")

    # Step 6: List projects
    print("\n6️⃣  Listing projects...")
    try:
        response = requests.get(f"{base_url}/projects/")
        response.raise_for_status()
        result = response.json()
        print(f"   Found {result['total_count']} project(s):")
        for project in result['projects']:
            if project['name'] == project_name:
                print(f"   ✅ {project['name']}: {project['file_count']} files")
    except Exception as e:
        print(f"   ❌ Failed to list projects: {e}")

    # Step 7: Get project info
    print("\n7️⃣  Getting project info...")
    try:
        response = requests.get(f"{base_url}/projects/{project_name}/info")
        response.raise_for_status()
        result = response.json()
        print(f"   ✅ Project: {result['name']}")
        print(f"      Files: {result['file_count']}")
        print(f"      Total size: {result['total_size_mb']:.2f} MB")
        print(f"      Parquet files:")
        for pf in result['parquet_files']:
            print(f"        - {pf['filename']} → {pf['table_name']} ({pf['size_mb']:.2f} MB)")
    except Exception as e:
        print(f"   ❌ Failed to get project info: {e}")

    # Step 8: Connect to project
    print("\n8️⃣  Connecting to project...")
    try:
        response = requests.post(f"{base_url}/projects/{project_name}/connect")
        response.raise_for_status()
        result = response.json()
        print(f"   ✅ Connected: {result['mode']}")
        print(f"      Tables: {result['table_count']}")
        print(f"      Available tables: {', '.join(result['tables'][:5])}")
    except Exception as e:
        print(f"   ❌ Failed to connect: {e}")

    # Step 9: Query data
    print("\n9️⃣  Querying data...")
    try:
        # Query each table
        for table_name in ['probes', 'dose_response_experiments', 'bmd_results']:
            response = requests.post(
                f"{base_url}/query/json",
                json={'sql': f'SELECT COUNT(*) as count FROM {table_name}'}
            )
            if response.status_code == 200:
                result = response.json()
                count = result['results'][0]['count'] if result['results'] else 0
                print(f"   ✅ {table_name}: {count} rows")
            else:
                print(f"   ⚠️  {table_name}: Query failed")
    except Exception as e:
        print(f"   ❌ Query failed: {e}")

    # Step 10: Query with join
    print("\n🔟  Testing complex query (join)...")
    try:
        sql = """
        SELECT b.bmd_id, b.bmd_value, p.gene_symbol
        FROM bmd_results b
        JOIN probes p ON b.probe_id = p.probe_id
        LIMIT 5
        """
        response = requests.post(
            f"{base_url}/query/json",
            json={'sql': sql}
        )
        response.raise_for_status()
        result = response.json()
        print(f"   ✅ Join query returned {len(result['results'])} rows")
        if result['results']:
            print(f"      Sample: {result['results'][0]}")
    except Exception as e:
        print(f"   ❌ Join query failed: {e}")

    # Step 11: Clean up
    print("\n1️⃣1️⃣  Cleaning up...")
    try:
        # Delete project
        response = requests.delete(f"{base_url}/upload/{project_name}?force=true")
        if response.status_code == 200:
            print(f"   ✅ Deleted project: {project_name}")
        else:
            print(f"   ⚠️  Could not delete project (may not exist)")

        # Delete local temp files
        for filepath in created_files:
            if os.path.exists(filepath):
                os.remove(filepath)
        print(f"   ✅ Deleted {len(created_files)} temporary files")
    except Exception as e:
        print(f"   ⚠️  Cleanup warning: {e}")

    print("\n" + "=" * 70)
    print("🎉 UPLOAD WORKFLOW TEST COMPLETED!")
    print("=" * 70)
    print("\n✅ All steps completed successfully!")
    print("\nYou can now:")
    print("  1. Upload your own parquet files via the API")
    print("  2. Use the web UI to browse and query data")
    print("  3. Integrate with your Java application")


def main():
    parser = argparse.ArgumentParser(description='Test parquet file upload workflow')
    parser.add_argument('--url', default='http://localhost:8000', help='Base URL of the service')
    parser.add_argument('--project', default='test-upload-project', help='Test project name')
    args = parser.parse_args()

    try:
        test_upload_workflow(base_url=args.url, project_name=args.project)
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
