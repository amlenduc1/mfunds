# Cleanup Script for GitHub Check-in
# Removes unused files and cleans up the repository

Write-Host "MFunds AI - GitHub Cleanup Script" -ForegroundColor Cyan
Write-Host "=====================================" -ForegroundColor Cyan
Write-Host ""

# Files to remove
$filesToRemove = @(
    "check_db.py",
    "check_tables.py",
    "test_overlap.py",
    "MIGRATION_EXAMPLE.py",
    "backend-deploy.zip",
    "src\foundry_client.py"
)

# Directories to remove
$dirsToRemove = @(
    "__pycache__",
    "src\__pycache__",
    "src\analytics\__pycache__",
    "src\database\__pycache__",
    "src\data_ingestion\__pycache__",
    "src\llm\__pycache__"
)

Write-Host "Files to be removed:" -ForegroundColor Yellow
foreach ($file in $filesToRemove) {
    if (Test-Path $file) {
        Write-Host "  $file" -ForegroundColor Green
    }
    else {
        Write-Host "  $file (not found)" -ForegroundColor Gray
    }
}

Write-Host ""
Write-Host "Directories to be removed:" -ForegroundColor Yellow
foreach ($dir in $dirsToRemove) {
    if (Test-Path $dir) {
        Write-Host "  $dir" -ForegroundColor Green
    }
    else {
        Write-Host "  $dir (not found)" -ForegroundColor Gray
    }
}

Write-Host ""
$response = Read-Host "Do you want to proceed with cleanup? (y/N)"

if ($response -eq 'y' -or $response -eq 'Y') {
    Write-Host ""
    Write-Host "Removing files..." -ForegroundColor Yellow
    
    foreach ($file in $filesToRemove) {
        if (Test-Path $file) {
            Remove-Item $file -Force
            Write-Host "  Removed: $file" -ForegroundColor Green
        }
    }
    
    foreach ($dir in $dirsToRemove) {
        if (Test-Path $dir) {
            Remove-Item $dir -Recurse -Force
            Write-Host "  Removed: $dir" -ForegroundColor Green
        }
    }
    
    Write-Host ""
    Write-Host "Cleanup completed successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Cyan
    Write-Host "  1. Review the changes: git status" -ForegroundColor White
    Write-Host "  2. Run github setup: .\github_setup.ps1" -ForegroundColor White
    Write-Host ""
}
else {
    Write-Host ""
    Write-Host "Cleanup cancelled." -ForegroundColor Red
    Write-Host ""
}
