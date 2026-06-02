# Run MFunds AI Foundry Client
# Budget-Friendly Stack with Microsoft Foundry

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "MFunds AI - Foundry Client" -ForegroundColor Cyan
Write-Host "Budget Stack: Azure AI Search + GPT-4o-mini" -ForegroundColor Cyan
Write-Host "============================================`n" -ForegroundColor Cyan

# Check if virtual environment exists
if (-not (Test-Path "venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
}

# Activate virtual environment
& "venv\Scripts\Activate.ps1"

# Install/update dependencies
Write-Host "Installing dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt --quiet

# Check if .env.azure exists
if (-not (Test-Path ".env.azure")) {
    Write-Host "`nWARNING: .env.azure not found!" -ForegroundColor Red
    Write-Host "Please create .env.azure with your Azure credentials" -ForegroundColor Yellow
    Write-Host "Your credentials are already in the file, just run azure-search-setup.ps1 first`n" -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

# Run Streamlit app
Write-Host "`nStarting MFunds AI...`n" -ForegroundColor Green
streamlit run app.py
