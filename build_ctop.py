#!/usr/bin/env python3
"""
Build script for creating Windows executable with PyInstaller.
Usage: python build_ctop.py [clean|build]

This script handles the complete build process including:
- Cleaning previous builds
- Copying data files (templates, config)
- Building with PyInstaller
"""

import os
import sys
import shutil
import subprocess
from pathlib import Path

# Project directories
PROJECT_ROOT = Path(__file__).parent.resolve()
BUILD_DIR = PROJECT_ROOT / "build"
DIST_DIR = PROJECT_DIR = PROJECT_ROOT / "dist"


def clean_build_dirs():
    """Clean previous build artifacts"""
    for dir_path in [BUILD_DIR, DIST_DIR]:
        if dir_path.exists() and any(dir_path.iterdir()):
            print(f"Cleaning {dir_path}...")
            shutil.rmtree(dir_path)
            dir_path.mkdir(parents=True)


def copy_data_files():
    """Copy templates and config to dist directory"""
    # Copy templates
    templates_src = PROJECT_ROOT / "templates"
    if not templates_src.exists():
        print(f"Warning: Templates folder not found at {templates_src}")
    
    # Copy config.ini
    config_src = PROJECT_ROOT / "config.ini"
    if not config_src.exists():
        print(f"Warning: config.ini not found at {config_src}")
    
    return templates_src, config_src


def build_with_pyinstaller(templates_src=None, config_src=None):
    """Build executable using PyInstaller"""
    print("\n=== Building with PyInstaller ===\n")

    # Check if PyInstaller is installed
    try:
        import PyInstaller
        print(f"PyInstaller found: {PyInstaller.__file__}")
    except ImportError as e:
        print(f"ERROR: PyInstaller not installed: {e}")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)
    
    # Use python executable directly for better compatibility
    py_executable = sys.executable
    
    # Build command - Windows uses semicolon as path separator in --add-data
    cmd = [
        py_executable, "-m", "PyInstaller",
        "--onefile",                    # Single executable file
        "--windowed",                   # No console window
        "--name=ctop",                  # Executable name
        f"--add-data=\"{templates_src};templates\"",      # Copy templates folder
        f"--add-data=\"{config_src};.\"",                  # Copy config file
        "--clean",                      # Clean build cache
        "--distpath", str(DIST_DIR),   # Output directory
        "--workpath", str(BUILD_DIR),  # Build directory
        "app.py"
    ]
    
    print(f"Running: {' '.join(cmd)}\n")
    result = subprocess.run(cmd, check=True)
    return result.returncode


def main():
    """Main build process"""
    action = sys.argv[1] if len(sys.argv) > 1 else "build"
    
    if action == "clean":
        clean_build_dirs()
        print("Cleaned previous builds.")
        return
    
    # Ensure we're in the project directory
    os.chdir(PROJECT_ROOT)
    
    # Clean previous builds
    clean_build_dirs()
    
    # Get data file paths
    templates_src, config_src = copy_data_files()
    
    if not templates_src.exists():
        print("Error: Templates folder required for build")
        sys.exit(1)
    
    if not config_src.exists():
        print("Error: config.ini required for build")
        sys.exit(1)
    
    # Build executable
    try:
        build_with_pyinstaller(templates_src, config_src)
        
        print("\n=== Build Complete ===")
        print(f"Executable location: {DIST_DIR}/ctop.exe")
        
        # Show file size
        exe_path = DIST_DIR / "ctop.exe"
        if exe_path.exists():
            size_mb = exe_path.stat().st_size / (1024 * 1024)
            print(f"File size: {size_mb:.2f} MB")
            
    except subprocess.CalledProcessError as e:
        print(f"\nBuild failed with error code {e.returncode}")
        sys.exit(1)
    except Exception as e:
        print(f"\nBuild failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
