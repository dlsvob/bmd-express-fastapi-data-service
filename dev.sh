#!/bin/bash
# Development server with hot-reload
# Usage: ./dev.sh

echo "🚀 Starting BMD Express FastAPI Dev Server..."
echo "📝 API Docs: http://127.0.0.1:8000/docs"
echo "🔄 Hot-reload enabled - changes will auto-restart server"
echo ""

# Activate dokku-deploy conda environment
source /opt/homebrew/Caskroom/miniconda/base/bin/activate dokku-deploy

uvicorn main:app --reload --host 127.0.0.1 --port 8000
