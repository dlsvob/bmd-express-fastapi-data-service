#!/usr/bin/env python3
"""
Test script for deployed BMD Express Data Service on Posit Connect
"""

import requests
import json
import sys

# Service URL from deployment
SERVICE_URL = "https://rstudio.niehs.nih.gov/content/885761f9-8115-41a8-ab3e-f05da3069524"

def test_service(api_key=None):
    """Test the deployed service endpoints"""

    # Set up session with optional authentication
    session = requests.Session()
    if api_key:
        session.headers.update({"Authorization": f"Key {api_key}"})

    print(f"Testing BMD Express Data Service at: {SERVICE_URL}")
    print("-" * 60)

    # Test endpoints
    endpoints = [
        "/",
        "/health",
        "/version",
        "/pins"
    ]

    for endpoint in endpoints:
        url = f"{SERVICE_URL}{endpoint}"
        try:
            print(f"Testing {endpoint}...")
            response = session.get(url, timeout=10)

            if response.status_code == 200:
                try:
                    data = response.json()
                    print(f"✅ {endpoint}: Success")
                    if endpoint == "/":
                        print(f"   Service: {data.get('service', 'Unknown')}")
                        print(f"   Status: {data.get('status', 'Unknown')}")
                    elif endpoint == "/health":
                        print(f"   Status: {data.get('status', 'Unknown')}")
                        print(f"   Pins Available: {data.get('pins_available', False)}")
                    elif endpoint == "/version":
                        print(f"   Version: {data.get('version', 'Unknown')}")
                        print(f"   DuckDB: {data.get('duckdb_version', 'Unknown')}")
                    elif endpoint == "/pins":
                        print(f"   Found {data.get('count', 0)} pins")
                        for pin in data.get('pins', [])[:3]:
                            print(f"     - {pin.get('name', 'Unknown')} ({pin.get('owner', 'Unknown')})")
                except json.JSONDecodeError:
                    print(f"✅ {endpoint}: Success (non-JSON response)")
            else:
                print(f"❌ {endpoint}: {response.status_code} - {response.reason}")
                if response.status_code == 404:
                    print("   This might be normal if the service is still starting up")
                elif response.status_code == 401:
                    print("   Authentication required - try providing an API key")

        except requests.RequestException as e:
            print(f"❌ {endpoint}: Request failed - {e}")

        print()

def main():
    """Main test function"""
    api_key = None

    # Check for API key argument
    if len(sys.argv) > 1:
        api_key = sys.argv[1]
        print("Using provided API key for authentication")
    else:
        print("No API key provided - testing without authentication")
        print("If you get 401 errors, run: python test_deployed_service.py YOUR_API_KEY")

    print()
    test_service(api_key)

    print("\nDeployment Summary:")
    print(f"  Dashboard URL: https://rstudio.niehs.nih.gov/connect/#/apps/885761f9-8115-41a8-ab3e-f05da3069524/access")
    print(f"  Direct URL: {SERVICE_URL}/")
    print(f"  FastAPI Docs: {SERVICE_URL}/docs")
    print(f"  OpenAPI Spec: {SERVICE_URL}/openapi.json")

if __name__ == "__main__":
    main()