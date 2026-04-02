@echo off
echo ================================================================
echo  CityFlux USB Webcam Detection Server
echo  Zebion Webcam / CCTV Support for Traffic ^& Parking Detection
echo ================================================================
echo.

cd /d "%~dp0"

echo Checking Python installation...
python --version 2>nul || (
    echo ERROR: Python is not installed or not in PATH
    pause
    exit /b 1
)

echo.
echo Installing/Updating dependencies...
pip install ultralytics opencv-python fastapi uvicorn httpx numpy --quiet

echo.
echo ================================================================
echo Starting Webcam Detection Server on port 8001...
echo.
echo  Control Panel: http://localhost:8001/webcam
echo  API Docs: http://localhost:8001/docs
echo ================================================================
echo.

python webcam_server.py

pause
