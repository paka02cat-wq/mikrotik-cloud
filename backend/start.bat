@echo off
REM Startup script for the backend service on Windows

REM Check if we're in the right directory
if not exist "app\main.py" (
    echo Error: This script must be run from the backend directory
    exit /b 1
)

REM Check if .env file exists
if not exist ".env" (
    echo Warning: .env file not found. Please create one based on .env.example
)

REM Start the application
echo Starting MikroTik MPESA Hotspot SaaS backend...
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload