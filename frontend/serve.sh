#!/usr/bin/env bash
# Simple HTTP server to serve the frontend files for development

# Change to frontend directory
cd "$(dirname "$0")"

# Start Python HTTP server
echo "Serving frontend at http://localhost:8080"
echo "Press Ctrl+C to stop the server"
python3 -m http.server 8080