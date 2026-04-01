@echo off
echo ========================================
echo Installing CityFlux Camera Server Dependencies
echo ========================================
echo.

echo Installing Python packages...
python -m pip install --upgrade pip
python -m pip install fastapi>=0.109.0
python -m pip install "uvicorn[standard]>=0.27.0"
python -m pip install opencv-python>=4.9.0
python -m pip install numpy>=1.21.0
python -m pip install Pillow>=10.0.0
python -m pip install ultralytics>=8.0.0
python -m pip install easyocr>=1.7.0
python -m pip install websockets>=12.0
python -m pip install python-multipart>=0.0.6
python -m pip install httpx>=0.25.0
python -m pip install cryptography>=41.0.0

echo.
echo ========================================
echo Installation Complete!
echo ========================================
echo.
echo Now you can run: python server.py
echo.
pause
