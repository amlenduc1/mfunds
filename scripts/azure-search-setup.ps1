# ============================================
# Azure AI Search + Foundry Setup Script
# ============================================
# This script provisions Azure AI Search and prepares for Foundry agent deployment

param(
    [string]$ResourceGroup = "rg-mfunds-ai",
    [string]$Location = "eastus",
    [string]$SearchServiceName = "search-mfunds-$(Get-Random -Maximum 9999)",
    [string]$ProjectName = "proj-mfunds-ai",
    [string]$AIServicesName = "ais-mfunds-ai"
)

Write-Host "[SETUP] Starting Azure AI Search + Foundry Setup" -ForegroundColor Cyan
Write-Host "============================================`n" -ForegroundColor Cyan

# 1. Create Resource Group
Write-Host "[STEP 1] Creating resource group: $ResourceGroup" -ForegroundColor Yellow
az group create `
    --name $ResourceGroup `
    --location $Location `
    --output table

# 2. Create Azure AI Search (Basic tier for cost optimization)
Write-Host "`n[STEP 2] Creating Azure AI Search: $SearchServiceName" -ForegroundColor Yellow
Write-Host "   Using Basic tier (~`$75/month) - perfect for small-medium datasets" -ForegroundColor Gray
az search service create `
    --name $SearchServiceName `
    --resource-group $ResourceGroup `
    --location $Location `
    --sku basic `
    --partition-count 1 `
    --replica-count 1 `
    --output table

# Get Search Admin Key
$SearchAdminKey = az search admin-key show `
    --resource-group $ResourceGroup `
    --service-name $SearchServiceName `
    --query primaryKey `
    --output tsv

Write-Host "[OK] Search Service Created!" -ForegroundColor Green
Write-Host "   Name: $SearchServiceName" -ForegroundColor Gray
Write-Host "   Endpoint: https://$SearchServiceName.search.windows.net" -ForegroundColor Gray

# 3. Create Azure AI Services (for models and embeddings)
Write-Host "`n[STEP 3] Creating Azure AI Services: $AIServicesName" -ForegroundColor Yellow
az cognitiveservices account create `
    --name $AIServicesName `
    --resource-group $ResourceGroup `
    --location $Location `
    --kind AIServices `
    --sku S0 `
    --yes `
    --output table

# Get AI Services Key
$AIServicesKey = az cognitiveservices account keys list `
    --name $AIServicesName `
    --resource-group $ResourceGroup `
    --query key1 `
    --output tsv

$AIServicesEndpoint = az cognitiveservices account show `
    --name $AIServicesName `
    --resource-group $ResourceGroup `
    --query properties.endpoint `
    --output tsv

Write-Host "[OK] AI Services Created!" -ForegroundColor Green
Write-Host "   Name: $AIServicesName" -ForegroundColor Gray
Write-Host "   Endpoint: $AIServicesEndpoint" -ForegroundColor Gray

Write-Host "`n[STEP 4] Deploying text-embedding-3-small model..." -ForegroundColor Yellow
Write-Host "   Cost-effective embeddings - 1536 dimensions, ~10x cheaper than large" -ForegroundColor Gray
az cognitiveservices account deployment create `
    --name $AIServicesName `
    --resource-group $ResourceGroup `
    --deployment-name "text-embedding-3-small" `
    --model-name "text-embedding-3-small" `
    --model-version "1" `
    --model-format OpenAI `
    --sku-name "Standard" `
    --sku-capacity 10 `
    --output table

# 5. Deploy GPT-4o-mini Model (cost-optimized agent reasoning)
Write-Host "`n[STEP 5] Deploying gpt-4o-mini model..." -ForegroundColor Yellow
Write-Host "   Budget-friendly: 60% cheaper than GPT-4o, excellent for financial queries" -ForegroundColor Gray
az cognitiveservices account deployment create `
    --name $AIServicesName `
    --resource-group $ResourceGroup `
    --deployment-name "gpt-4o-mini" `
    --model-name "gpt-4o-mini" `
    --model-version "2024-07-18" `
    --model-format OpenAI `
    --sku-name "GlobalStandard" `
    --sku-capacity 10 `
    --output table

# 6. Save Configuration
Write-Host "`n[STEP 6] Saving configuration to .env file..." -ForegroundColor Yellow
$EnvContent = @"
# Azure AI Search Configuration
AZURE_SEARCH_ENDPOINT=https://$SearchServiceName.search.windows.net
AZURE_SEARCH_KEY=$SearchAdminKey
AZURE_SEARCH_INDEX_NAME=mfunds-holdings

# Azure AI Services Configurationsmall
AZURE_OPENAI_CHAT_DEPLOYMENT=gpt-4o-minidpoint
AZURE_OPENAI_KEY=$AIServicesKey
AZURE_OPENAI_EMBEDDING_DEPLOYMENT=text-embedding-3-large
AZURE_OPENAI_CHAT_DEPLOYMENT=gpt-4o
AZURE_OPENAI_API_VERSION=2024-05-01-preview

# Resource Information
AZURE_RESOURCE_GROUP=$ResourceGroup
AZURE_LOCATION=$Location
AZURE_SEARCH_SERVICE_NAME=$SearchServiceName
AZURE_AI_SERVICES_NAME=$AIServicesName
"@

$EnvContent | Out-File -FilePath "c:\source\mfunds\.env.azure" -Encoding UTF8

Write-Host "`n[COST] Estimate: ~`$81-88/month" -ForegroundColor Cyan
Write-Host "   - Azure AI Search Basic: ~`$75/month" -ForegroundColor Gray
Write-Host "   - GPT-4o-mini: ~`$5-10/month" -ForegroundColor Gray
Write-Host "   - Embeddings: ~`$0.50/month" -ForegroundColor Gray
Write-Host "   - Storage: ~`$1-2/month" -ForegroundColor Gray

Write-Host "`n[SUCCESS] Setup Complete!" -ForegroundColor Green
Write-Host "`n[NEXT STEPS]" -ForegroundColor Cyan
Write-Host "   1. Run the data ingestion script to populate Azure AI Search" -ForegroundColor Gray
Write-Host "      python scripts/ingest_to_azure_search.py" -ForegroundColor White
Write-Host "`n   2. Create your Foundry agent" -ForegroundColor Gray
Write-Host "      See azure-search-ingestion.py for integration" -ForegroundColor White
Write-Host "`n   3. Test vector search" -ForegroundColor Gray
Write-Host "      python scripts/test_search.py --query 'best mid cap funds'" -ForegroundColor White

Write-Host "`n[KEY] Configuration saved to: .env.azure" -ForegroundColor Yellow
Write-Host "   Import these values into your application" -ForegroundColor Gray
