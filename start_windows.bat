@echo off
title MixFix — Local AI Mix Restorer
cd /d "%~dp0"

echo ============================================
echo   MixFix — Local AI Mix Restorer
echo ============================================
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.10+ is not installed!
    echo Please install Python from https://www.python.org/downloads/
    echo Make sure to check "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating local Python environment (first run only)...
    python -m venv .venv
)

if not exist ".venv\.mixfix_installed" (
    echo [2/3] Installing MixFix dependencies (first run only, ~1-2 min)...
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m pip install pywebview

    where nvidia-smi >nul 2>nul
    if %errorlevel% equ 0 (
        echo [GPU Detected] Installing GPU AI Stem Separator (BS-RoFormer + HTDemucs)...
        .venv\Scripts\python.exe -m pip install "audio-separator[gpu]"
    ) else (
        echo [CPU/DirectML] Installing AI Stem Separator...
        .venv\Scripts\python.exe -m pip install "audio-separator[cpu]"
    )

    echo done > .venv\.mixfix_installed
)

echo [3/3] Launching MixFix Studio...
.venv\Scripts\python.exe -m mixfix serve --window
pause
