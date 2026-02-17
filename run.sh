#!/bin/bash
set -e

echo "=== Analitika - Marketing Campaign Dashboard ==="
echo ""

# Install dependencies
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

source venv/bin/activate
pip install -q -r requirements.txt

# Optionally seed sample data
if [ "$1" = "--seed" ]; then
    echo "Seeding sample data..."
    python seed_data.py
fi

echo ""
echo "Starting server at http://localhost:8000"
echo "Press Ctrl+C to stop"
echo ""
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
