@echo off
echo Starting TikTok Downloader...
echo.

python tiktok_downloader.py

if %errorlevel% neq 0 (
    echo.
    echo Error occurred while running the application
    echo Make sure you have installed the requirements:
    echo   pip install -r requirements.txt
    echo.
    pause
)