@echo off
cd /d "d:\CITY-FluxADMIN\cityflux-admin\python-server"

echo Creating training directory structure...

mkdir training 2>nul
mkdir training\dataset 2>nul
mkdir training\models 2>nul
mkdir training\configs 2>nul
mkdir training\scripts 2>nul
mkdir training\logs 2>nul
mkdir training\dataset\images 2>nul
mkdir training\dataset\labels 2>nul
mkdir training\dataset\images\train 2>nul
mkdir training\dataset\images\val 2>nul
mkdir training\dataset\images\test 2>nul
mkdir training\dataset\labels\train 2>nul
mkdir training\dataset\labels\val 2>nul
mkdir training\dataset\labels\test 2>nul

echo Directory structure created successfully!
echo.
echo Structure:
echo training/
echo   ├── dataset/
echo   │   ├── images/
echo   │   │   ├── train/
echo   │   │   ├── val/
echo   │   │   └── test/
echo   │   └── labels/
echo   │       ├── train/
echo   │       ├── val/
echo   │       └── test/
echo   ├── models/
echo   ├── configs/
echo   ├── scripts/
echo   └── logs/
echo.
dir training /s