@echo off
REM Simple HTTP server to serve the frontend files for development

REM Change to frontend directory
cd /d %~dp0

REM Start Python HTTP server
echo Serving frontend at http://localhost:8080
echo Press Ctrl+C to stop the server
python -m http.server 8080