#!/usr/bin/env bash
# Startup script for the backend service

set -e

# Check if we're in the right directory
if [ ! -f "app/main.py" ]; then
    echo "Error: This script must be run from the backend directory"
    exit 1
fi

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "Warning: .env file not found. Please create one based on .env.example"
fi

# Start the application
echo "Starting MikroTik MPESA Hotspot SaaS backend..."
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload