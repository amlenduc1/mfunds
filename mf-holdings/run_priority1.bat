@echo off
REM Quick Start - Holdings Ingestion System
REM Processes priority 1 AMCs (HDFC, ICICI, SBI, Axis, Nippon)

echo.
echo ========================================
echo  Holdings Ingestion - Quick Start
echo ========================================
echo.

REM Activate virtual environment
if exist "..\venv\Scripts\activate.bat" (
    call ..\venv\Scripts\activate.bat
) else (
    echo Virtual environment not found
    echo Run from: c:\source\mfunds\venv
    pause
    exit /b 1
)

REM Check dependencies
python -c "import yaml, pdfplumber, pandas" 2>nul
if errorlevel 1 (
    echo.
    echo Installing dependencies...
    pip install -r requirements.txt
)

REM Run pipeline for priority 1 AMCs
echo.
echo Processing Priority 1 AMCs...
echo.
python main.py --priority 1

echo.
echo ========================================
echo  Pipeline Complete!
echo ========================================
echo.
pause
