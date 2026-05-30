#!/usr/bin/env python3
"""
Setup script for TikTok Downloader Python Version
"""

import subprocess
import sys
import os


def run_command(command, description):
    """Run a command and display the result"""
    print(f"\n{description}...")
    try:
        result = subprocess.run(
            command,
            shell=True,
            check=True,
            capture_output=True,
            text=True
        )
        print(f"✓ {description} completed successfully")
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ {description} failed")
        if e.stderr:
            print(f"Error: {e.stderr}")
        return False


def main():
    """Main setup function"""
    print("=" * 50)
    print("TikTok Downloader - Python Version Setup")
    print("=" * 50)
    
    # Check Python version
    print(f"\nPython version: {sys.version}")
    if sys.version_info < (3, 8):
        print("✗ Python 3.8 or higher is required")
        sys.exit(1)
    
    print("✓ Python version is compatible")
    
    # Install requirements
    print("\n" + "=" * 50)
    print("Installing Python packages...")
    print("=" * 50)
    
    success = True
    
    # Install pip requirements
    if not run_command(
        f"{sys.executable} -m pip install -r requirements.txt",
        "Installing requirements.txt"
    ):
        success = False
    
    # Install Playwright browsers
    print("\n" + "=" * 50)
    print("Installing Playwright browsers...")
    print("=" * 50)
    print("Note: This is optional if you only need basic download features")
    
    install_playwright = input("\nDo you want to install Playwright browsers for mass download features? (y/n): ").lower()
    
    if install_playwright == 'y':
        if not run_command(
            f"{sys.executable} -m playwright install",
            "Installing Playwright browsers"
        ):
            print("⚠ Playwright browser installation failed, but basic features will still work")
            print("  You can install it later with: python -m playwright install")
    
    # Create necessary directories
    print("\n" + "=" * 50)
    print("Creating directories...")
    print("=" * 50)
    
    try:
        from pathlib import Path
        download_folder = Path.home() / "Desktop" / "TikTokDownloads"
        download_folder.mkdir(parents=True, exist_ok=True)
        print(f"✓ Created download folder: {download_folder}")
        
        settings_dir = Path.home() / "Documents" / "Jettcodey" / "TikTok Downloader"
        settings_dir.mkdir(parents=True, exist_ok=True)
        print(f"✓ Created settings directory: {settings_dir}")
    except Exception as e:
        print(f"✗ Failed to create directories: {e}")
    
    # Final message
    print("\n" + "=" * 50)
    if success:
        print("✓ Setup completed successfully!")
        print("=" * 50)
        print("\nYou can now run the application with:")
        print("  python tiktok_downloader.py")
        print("\nFor more information, see README_PYTHON.md")
    else:
        print("✗ Setup completed with some errors")
        print("=" * 50)
        print("\nPlease check the error messages above and try manually:")
        print("  pip install -r requirements.txt")
        print("  python -m playwright install  # Optional")


if __name__ == "__main__":
    main()