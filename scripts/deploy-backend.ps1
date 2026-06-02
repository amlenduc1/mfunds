# ============================================================================
# MFunds AI - Backend API Deployment Script
# Deploys FastAPI backend to Azure Functions
# ============================================================================

param(
    [string]$ResourceGroup = "rg-mfunds-ai",
    [string]$Location = "eastus",
    [string]$FunctionAppName = "mfunds-backend-api",
    [string]$StorageAccountName = "mfundsstorage$(Get-Random -Maximum 9999)",
    [switch]$SkipProvisioning
)

Write-Host "[STEP] MFunds Backend API Deployment" -ForegroundColor Cyan
Write-Host "=" * 70

# Check Azure CLI
Write-Host "[CHECK] Checking Azure CLI..." -ForegroundColor Yellow
if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] Azure CLI not found. Install from: https://aka.ms/installazurecli" -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Azure CLI found" -ForegroundColor Green

# Login check
Write-Host "[CHECK] Checking Azure login..." -ForegroundColor Yellow
$account = az account show 2>$null | ConvertFrom-Json
if (-not $account) {
    Write-Host "[INFO] Not logged in. Logging in..." -ForegroundColor Yellow
    az login
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Login failed" -ForegroundColor Red
        exit 1
    }
}
Write-Host "[OK] Logged in as: $($account.user.name)" -ForegroundColor Green

# ============================================================================
# PROVISION AZURE RESOURCES
# ============================================================================

if (-not $SkipProvisioning) {
    Write-Host "`n[STEP 1] Provisioning Azure Resources" -ForegroundColor Cyan
    Write-Host "-" * 70
    
    # Create resource group
    Write-Host "[INFO] Creating resource group: $ResourceGroup" -ForegroundColor Yellow
    az group create `
        --name $ResourceGroup `
        --location $Location `
        --output none
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] Resource group created" -ForegroundColor Green
    }
    
    # Create storage account
    Write-Host "[INFO] Creating storage account: $StorageAccountName" -ForegroundColor Yellow
    az storage account create `
        --name $StorageAccountName `
        --resource-group $ResourceGroup `
        --location $Location `
        --sku Standard_LRS `
        --output none
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] Storage account created" -ForegroundColor Green
    }
    
    # Create Function App (Linux, Python 3.11)
    Write-Host "[INFO] Creating Function App: $FunctionAppName" -ForegroundColor Yellow
    az functionapp create `
        --name $FunctionAppName `
        --resource-group $ResourceGroup `
        --storage-account $StorageAccountName `
        --consumption-plan-location $Location `
        --runtime python `
        --runtime-version 3.11 `
        --functions-version 4 `
        --os-type Linux `
        --output none
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] Function App created" -ForegroundColor Green
    } else {
        Write-Host "[ERROR] Function App creation failed" -ForegroundColor Red
        exit 1
    }
    
    # Configure app settings
    Write-Host "[INFO] Configuring app settings..." -ForegroundColor Yellow
    
    # Load environment variables from .env.azure
    $envVars = Get-Content .env.azure | Where-Object { $_ -match '=' -and $_ -notmatch '^#' }
    
    $settings = @()
    foreach ($line in $envVars) {
        $parts = $line -split '=', 2
        $key = $parts[0].Trim()
        $value = $parts[1].Trim()
        $settings += "$key=$value"
    }
    
    # Add Python-specific settings
    $settings += "PYTHON_ISOLATE_WORKER_DEPENDENCIES=1"
    $settings += "ENABLE_ORYX_BUILD=1"
    
    az functionapp config appsettings set `
        --name $FunctionAppName `
        --resource-group $ResourceGroup `
        --settings @settings `
        --output none
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] App settings configured" -ForegroundColor Green
    }
    
    Write-Host "[OK] Provisioning complete" -ForegroundColor Green
}

# ============================================================================
# BUILD AND DEPLOY
# ============================================================================

Write-Host "`n[STEP 2] Building and Deploying Backend API" -ForegroundColor Cyan
Write-Host "-" * 70

# Navigate to backend directory
Push-Location backend_api

try {
    # Install dependencies locally (for validation)
    Write-Host "[INFO] Installing dependencies..." -ForegroundColor Yellow
    python -m pip install -r requirements.txt --quiet
    Write-Host "[OK] Dependencies installed" -ForegroundColor Green
    
    # Deploy to Azure Functions
    Write-Host "[INFO] Deploying to Azure Functions..." -ForegroundColor Yellow
    Write-Host "       This may take several minutes..." -ForegroundColor Gray
    
    func azure functionapp publish $FunctionAppName --python
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] Deployment successful" -ForegroundColor Green
    } else {
        Write-Host "[ERROR] Deployment failed" -ForegroundColor Red
        Pop-Location
        exit 1
    }
    
} finally {
    Pop-Location
}

# ============================================================================
# GET FUNCTION APP URL
# ============================================================================

Write-Host "`n[STEP 3] Getting Function App URL" -ForegroundColor Cyan
Write-Host "-" * 70

$appUrl = az functionapp show `
    --name $FunctionAppName `
    --resource-group $ResourceGroup `
    --query "defaultHostName" `
    --output tsv

$fullUrl = "https://$appUrl"

Write-Host "[OK] Backend API URL: $fullUrl" -ForegroundColor Green

# ============================================================================
# UPDATE STREAMLIT CONFIGURATION
# ============================================================================

Write-Host "`n[STEP 4] Updating Streamlit Configuration" -ForegroundColor Cyan
Write-Host "-" * 70

# Update .env.backend with deployed URL
$envBackendPath = ".env.backend"
$envContent = Get-Content $envBackendPath

# Replace the URL
$updatedContent = $envContent -replace 'BACKEND_API_URL=.*', "BACKEND_API_URL=$fullUrl"
$updatedContent | Set-Content $envBackendPath

Write-Host "[OK] Updated .env.backend with deployed URL" -ForegroundColor Green

# ============================================================================
# TEST DEPLOYMENT
# ============================================================================

Write-Host "`n[STEP 5] Testing Deployment" -ForegroundColor Cyan
Write-Host "-" * 70

Write-Host "[INFO] Waiting for function app to be ready..." -ForegroundColor Yellow
Start-Sleep -Seconds 30

Write-Host "[INFO] Testing health endpoint..." -ForegroundColor Yellow
try {
    $response = Invoke-RestMethod -Uri "$fullUrl/api/health" -Method Get -TimeoutSec 10
    Write-Host "[OK] Health check passed" -ForegroundColor Green
    Write-Host "       Status: $($response.status)" -ForegroundColor Gray
} catch {
    Write-Host "[WARNING] Health check failed (may need more time)" -ForegroundColor Yellow
    Write-Host "          Try testing manually: $fullUrl/api/health" -ForegroundColor Gray
}

# ============================================================================
# SUMMARY
# ============================================================================

Write-Host "`n" + "=" * 70
Write-Host "[SUCCESS] Backend API Deployment Complete!" -ForegroundColor Green
Write-Host "=" * 70
Write-Host ""
Write-Host "Backend API URL:  $fullUrl" -ForegroundColor Cyan
Write-Host "Resource Group:   $ResourceGroup" -ForegroundColor Gray
Write-Host "Function App:     $FunctionAppName" -ForegroundColor Gray
Write-Host ""
Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "1. Test API: $fullUrl/api/health"
Write-Host "2. Update Streamlit pages to use BackendAPIClient"
Write-Host "3. Run: streamlit run app.py"
Write-Host ""
Write-Host "Monitoring:" -ForegroundColor Yellow
Write-Host "  Azure Portal: https://portal.azure.com"
Write-Host "  Logs: az functionapp log tail --name $FunctionAppName --resource-group $ResourceGroup"
Write-Host ""
Write-Host "=" * 70
