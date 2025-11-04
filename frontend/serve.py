#!/usr/bin/env python3
"""
Simple HTTP server to serve the frontend files for development.
"""

import http.server
import socketserver
import os
from pathlib import Path

# Change to frontend directory
frontend_path = Path(__file__).parent
os.chdir(frontend_path)

PORT = 8080

Handler = http.server.SimpleHTTPRequestHandler

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    print(f"Serving frontend at http://localhost:{PORT}")
    print("Press Ctrl+C to stop the server")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")