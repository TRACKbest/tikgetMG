@echo off
echo ========================================
echo TikTok Downloader - Python Version Setup
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Error: Python is not installed or not in PATH
    echo Please install Python 3.8 or higher from https://www.python.org/
    pause
    exit /b 1
)

echo Python is installed
echo.

REM Run the setup script
python setup.py

pause