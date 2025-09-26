#!/usr/bin/env python3
"""
Test client for BMD Express DuckDB Pin Service
Run this to test the service locally or against a deployed instance
"""

import requests
import json
import pyarrow as pa
import pyarrow.ipc as ipc
from io import BytesIO

class BMDDuckDBClient:
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()

    def health_check(self):
        """Check service health"""
        response = self.session.get(f"{self.base_url}/health")
        response.raise_for_status()
        return response.json()

    def list_pins(self):
        """List available DuckDB pins"""
        response = self.session.get(f"{self.base_url}/pins")
        response.raise_for_status()
        return response.json()

    def validate_pin(self, pin_name: str):
        """Validate a pin contains usable DuckDB files"""
        response = self.session.get(f"{self.base_url}/validate/pin/{pin_name}")
        response.raise_for_status()
        return response.json()

    def connect_pin(self, pin_name: str):
        """Connect to a DuckDB pin"""
        response = self.session.post(f"{self.base_url}/connect/pin/{pin_name}")
        response.raise_for_status()
        return response.json()

    def list_tables(self):
        """List tables in connected database"""
        response = self.session.get(f"{self.base_url}/tables")
        response.raise_for_status()
        return response.json()

    def get_schema(self, table_name: str):
        """Get schema for a table"""
        response = self.session.get(f"{self.base_url}/schema/{table_name}")
        response.raise_for_status()
        return response.json()

    def sample_table(self, table_name: str, limit: int = 10):
        """Get sample data from table"""
        response = self.session.get(f"{self.base_url}/sample/{table_name}?limit={limit}")
        response.raise_for_status()
        return response.json()

    def query_json(self, sql: str, params: list = None, limit: int = 1000):
        """Execute query and return JSON"""
        payload = {"sql": sql, "limit": limit}
        if params:
            payload["params"] = params

        response = self.session.post(f"{self.base_url}/query/json", json=payload)
        response.raise_for_status()
        return response.json()

    def query_arrow(self, sql: str, params: list = None):
        """Execute query and return Arrow table"""
        payload = {"sql": sql}
        if params:
            payload["params"] = params

        response = self.session.post(f"{self.base_url}/query", json=payload)
        response.raise_for_status()

        # Parse Arrow IPC stream
        reader = ipc.open_stream(BytesIO(response.content))
        table = reader.read_all()
        return table

    def database_summary(self):
        """Get database summary"""
        response = self.session.get(f"{self.base_url}/summary")
        response.raise_for_status()
        return response.json()

def main():
    """Interactive test of the service"""
    import sys

    # Use command line arg for URL or default to localhost
    base_url = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"

    client = BMDDuckDBClient(base_url)

    print(f"Testing BMD DuckDB Service at: {base_url}")
    print("-" * 50)

    try:
        # Health check
        print("1. Health Check:")
        health = client.health_check()
        print(json.dumps(health, indent=2))

        if not health.get("pins_available"):
            print("⚠️  Pins not available - service may not work in this environment")
            return

        # List pins
        print("\n2. Available Pins:")
        pins = client.list_pins()
        print(f"Found {pins['count']} DuckDB pins")
        for pin in pins["pins"][:3]:  # Show first 3
            print(f"  - {pin['name']} ({pin.get('owner', 'unknown')})")

        if not pins["pins"]:
            print("No DuckDB pins found. Upload a .duckdb file as a pin first.")
            return

        # Connect to first pin
        first_pin = pins["pins"][0]["name"]
        print(f"\n3. Connecting to pin: {first_pin}")

        try:
            conn_result = client.connect_pin(first_pin)
            print(f"✅ Connected! Found {conn_result['table_count']} tables")

            # List tables
            print("\n4. Tables:")
            tables = client.list_tables()
            for table in tables["tables"][:5]:  # First 5 tables
                print(f"  - {table['name']}: {table['row_count']:,} rows")

            if tables["tables"]:
                # Sample first table
                first_table = tables["tables"][0]["name"]
                print(f"\n5. Sample from {first_table}:")
                sample = client.sample_table(first_table, 3)
                print(f"Columns: {sample['columns']}")
                for i, row in enumerate(sample["sample_data"]):
                    print(f"Row {i+1}: {row}")

                # Test JSON query
                print(f"\n6. JSON Query Test:")
                result = client.query_json(f"SELECT COUNT(*) as total_rows FROM \"{first_table}\"")
                print(f"Result: {result['data'][0]}")

                # Test Arrow query
                print(f"\n7. Arrow Query Test:")
                arrow_table = client.query_arrow(f"SELECT * FROM \"{first_table}\" LIMIT 5")
                print(f"Arrow table: {arrow_table.num_rows} rows, {arrow_table.num_columns} columns")
                print(f"Schema: {arrow_table.schema}")

            else:
                print("No tables found in database")

        except Exception as e:
            print(f"❌ Failed to connect to pin: {e}")

            # Try validation
            print(f"Validating pin {first_pin}:")
            validation = client.validate_pin(first_pin)
            print(json.dumps(validation, indent=2))

    except Exception as e:
        print(f"❌ Test failed: {e}")

if __name__ == "__main__":
    main()