@echo off
REM Run MFunds AI Foundry Client
REM Budget-Friendly Stack with Microsoft Foundry

echo ============================================
echo MFunds AI - Foundry Client
echo Budget Stack: Azure AI Search + GPT-4o-mini
echo ============================================
echo.

REM Check if virtual environment exists
if not exist "venv\" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
call venv\Scripts\activate.bat

REM Install/update dependencies
echo Installing dependencies...
pip install -r requirements.txt --quiet

REM Check if .env.foundry exists
if not exist ".env.foundry" (
    echo.
    echo WARNING: .env.foundry not found!
    echo Please create .env.foundry with your Azure credentials
    echo See .env.foundry.example for template
    echo.
    pause
    exit /b 1
)

REM Run Streamlit app
echo.
echo Starting MFunds AI...
echo.
streamlit run app_foundry.py

pause
