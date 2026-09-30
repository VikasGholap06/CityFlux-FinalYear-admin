@echo off
echo ========================================
echo CityFlux ANPR System - Dependency Setup
echo Chhatrapati Sambhajinagar Municipal Corporation
echo ========================================
echo.

echo [1/6] Upgrading pip...
python -m pip install --upgrade pip

echo.
echo [2/6] Installing Web Framework...
python -m pip install fastapi>=0.109.0
python -m pip install "uvicorn[standard]>=0.27.0"
python -m pip install websockets>=12.0
python -m pip install python-multipart>=0.0.6

echo.
echo [3/6] Installing Image Processing...
python -m pip install opencv-python>=4.9.0
python -m pip install numpy>=1.21.0
python -m pip install Pillow>=10.0.0

echo.
echo [4/6] Installing AI/ML (YOLOv8)...
python -m pip install ultralytics>=8.0.0

echo.
echo [5/6] Installing OCR Engines...
python -m pip install easyocr>=1.7.0
echo.
echo Installing PaddleOCR (BEST accuracy for number plates)...
python -m pip install paddlepaddle paddleocr
if errorlevel 1 (
    echo.
    echo [WARN] PaddleOCR installation failed on this Python build.
    echo [WARN] PaddleOCR wheels are commonly available on Python 3.10/3.11.
    echo [WARN] EasyOCR will still run, and webcam_server.py will auto fallback to CPU OCR.
)

echo.
echo [6/6] Installing Firebase and Utilities...
python -m pip install httpx>=0.25.0
python -m pip install firebase-admin>=6.5.0
python -m pip install cryptography>=41.0.0

echo.
echo ========================================
echo Installation Complete!
echo ========================================
echo.
echo ANPR System ready!
echo.
echo To test ANPR engine: python anpr_engine.py
echo To run webcam server: python webcam_server.py
echo.
pause
