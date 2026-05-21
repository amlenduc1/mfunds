# Cleanup unnecessary files for Foundry client-only setup
# This removes Docker, backend, frontend, and Ollama-related files

Write-Host "Cleaning up unnecessary files..." -ForegroundColor Cyan
Write-Host "============================================`n" -ForegroundColor Cyan

$filesToRemove = @(
    # Docker files
    "Dockerfile",
    "Dockerfile.backend",
    "Dockerfile.frontend",
    "docker-compose.yml",
    "docker-compose.fullstack.yml",
    ".dockerignore",
    "deploy.bat",
    "deploy.ps1",
    "deploy-fullstack.bat",
    "deploy-fullstack.ps1",
    
    # Old app files
    "app.py",
    "check_ollama.py",
    "test_api_client.py",
    "test_discovery.py",
    "test_sip.py",
    
    # Old run scripts
    "run.bat",
    "run.ps1",
    
    # PDF generation
    "generate_pdf.bat",
    "generate_pdf.ps1",
    
    # Setup scripts
    "setup.ps1",
    "status.ps1"
)

$foldersToRemove = @(
    "backend",
    "frontend",
    "ui",
    "logs",
    ".github"
)

$docsToArchive = @(
    "DOCKER_DEPLOYMENT.md",
    "DEPLOYMENT.md",
    "DEPLOYMENT_CHECKLIST.md",
    "DEPLOYMENT_COMPARISON.md",
    "FRONTEND_GUIDE.md",
    "PDF_GENERATION_GUIDE.md",
    "MFunds_AI_Features.html"
)

# Remove files
Write-Host "Removing unnecessary files..." -ForegroundColor Yellow
foreach ($file in $filesToRemove) {
    if (Test-Path $file) {
        Remove-Item $file -Force
        Write-Host "  [OK] Removed: $file" -ForegroundColor Gray
    }
}

# Remove folders
Write-Host "`nRemoving unnecessary folders..." -ForegroundColor Yellow
foreach ($folder in $foldersToRemove) {
    if (Test-Path $folder) {
        Remove-Item $folder -Recurse -Force
        Write-Host "  [OK] Removed: $folder/" -ForegroundColor Gray
    }
}

# Archive old documentation
if (-not (Test-Path "docs_archive")) {
    New-Item -ItemType Directory -Path "docs_archive" | Out-Null
}

Write-Host "`nArchiving old documentation..." -ForegroundColor Yellow
foreach ($doc in $docsToArchive) {
    if (Test-Path $doc) {
        Move-Item $doc "docs_archive\" -Force
        Write-Host "  [OK] Archived: $doc" -ForegroundColor Gray
    }
}

# Clean up Python cache
Write-Host "`nCleaning Python cache..." -ForegroundColor Yellow
Get-ChildItem -Path . -Include __pycache__,*.pyc -Recurse -Force | Remove-Item -Recurse -Force
Write-Host "  [OK] Cleaned Python cache" -ForegroundColor Gray

Write-Host "`n[SUCCESS] Cleanup complete!" -ForegroundColor Green
Write-Host "Files removed, old docs archived to docs_archive/" -ForegroundColor Gray
Write-Host "`nNext steps:" -ForegroundColor Cyan
Write-Host "  1. Run: .\azure-search-setup.ps1" -ForegroundColor White
Write-Host "  2. Setup database and ingest data" -ForegroundColor White
Write-Host "  3. Create agent in Azure Portal" -ForegroundColor White
Write-Host "  4. Run: .\run_foundry.ps1" -ForegroundColor White
