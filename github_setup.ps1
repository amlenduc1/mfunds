# GitHub Setup Script
# Initializes git repository and prepares for first commit

Write-Host "🚀 MFunds AI - GitHub Setup Script" -ForegroundColor Cyan
Write-Host "====================================" -ForegroundColor Cyan
Write-Host ""

# Check if git is installed
$gitInstalled = Get-Command git -ErrorAction SilentlyContinue
if (-not $gitInstalled) {
    Write-Host "❌ Git is not installed. Please install Git first." -ForegroundColor Red
    Write-Host "   Download from: https://git-scm.com/download/win" -ForegroundColor Yellow
    exit 1
}

# Check if already a git repository
if (Test-Path ".git") {
    Write-Host "ℹ️  This is already a Git repository." -ForegroundColor Yellow
    $response = Read-Host "Do you want to reinitialize? (y/N)"
    if ($response -ne 'y' -and $response -ne 'Y') {
        Write-Host "❌ Setup cancelled." -ForegroundColor Red
        exit 0
    }
}

Write-Host "📋 Pre-flight checks:" -ForegroundColor Yellow
Write-Host ""

# Check for .env files
$envFiles = @(".env.foundry", ".env.azure", ".env.backend")
$foundEnvFiles = @()
foreach ($file in $envFiles) {
    if (Test-Path $file) {
        $foundEnvFiles += $file
        Write-Host "  ⚠️  Found: $file (will be gitignored)" -ForegroundColor Yellow
    }
}

# Check for database
if (Test-Path "data\mfunds.db") {
    Write-Host "  ℹ️  Database exists (will be gitignored)" -ForegroundColor Cyan
}

# Check for venv
if (Test-Path "venv") {
    Write-Host "  ℹ️  Virtual environment exists (will be gitignored)" -ForegroundColor Cyan
}

# SECURITY CHECK: Verify credentials won't be committed
Write-Host ""
Write-Host "  🔒 Running security check..." -ForegroundColor Gray
$dryRun = git add --dry-run . 2>&1 | Select-String "\.env"
$unsafeFound = $false
foreach ($file in @(".env.foundry", ".env.azure", ".env.backend")) {
    if ($dryRun -match [regex]::Escape($file)) {
        Write-Host "    ⚠️ DANGER: $file will be committed!" -ForegroundColor Red
        $unsafeFound = $true
    }
}
if (-not $unsafeFound -and $foundEnvFiles.Count -gt 0) {
    Write-Host "    ✓ Credential files protected" -ForegroundColor Green
}

Write-Host ""if ($unsafeFound) {
    Write-Host "SECURITY WARNING: Credential files detected in staging!" -ForegroundColor Red
    Write-Host "Your .gitignore may not be working correctly." -ForegroundColor Red
    Write-Host "DO NOT PROCEED. Fix .gitignore first." -ForegroundColor Red
    exit 1
}
Write-Host "📝 This script will:" -ForegroundColor Cyan
Write-Host "  1. Initialize git repository (if needed)" -ForegroundColor White
Write-Host "  2. Add all files respecting .gitignore" -ForegroundColor White
Write-Host "  3. Create initial commit" -ForegroundColor White
Write-Host "  4. Show you how to add remote and push" -ForegroundColor White
Write-Host ""

$response = Read-Host "Do you want to proceed? (y/N)"
if ($response -ne 'y' -and $response -ne 'Y') {
    Write-Host "❌ Setup cancelled." -ForegroundColor Red
    exit 0
}

Write-Host ""
Write-Host "🔧 Setting up Git repository..." -ForegroundColor Yellow

# Initialize git if needed
if (-not (Test-Path ".git")) {
    git init
    Write-Host "  ✓ Initialized empty Git repository" -ForegroundColor Green
} else {
    Write-Host "  ✓ Using existing Git repository" -ForegroundColor Green
}

# Check .gitignore exists
if (-not (Test-Path ".gitignore")) {
    Write-Host "  ❌ .gitignore not found!" -ForegroundColor Red
    exit 1
}
Write-Host "  ✓ .gitignore found" -ForegroundColor Green

# Add files
Write-Host ""
Write-Host "📦 Adding files to Git..." -ForegroundColor Yellow
git add .

# Show what will be committed
Write-Host ""
Write-Host "📋 Files to be committed:" -ForegroundColor Yellow
git status --short

Write-Host ""
$response = Read-Host "Create initial commit? (y/N)"
if ($response -eq 'y' -or $response -eq 'Y') {
    git commit -m "Initial commit: MFunds AI with Azure AI Foundry integration

Features:
- AI-powered fund recommendations with GPT-4o
- Azure AI Search integration (2,800+ funds)
- Portfolio overlap analyzer
- Smart SIP planner with ReAct reasoning
- Sector exposure heatmap
- Hidden stock exposure tracker
- Real-time fund data and analytics

Tech stack:
- Azure AI Foundry
- Azure AI Search
- Streamlit
- Python 3.12
- SQLite"
    
    Write-Host ""
    Write-Host "✅ Initial commit created!" -ForegroundColor Green
} else {
    Write-Host "❌ Commit skipped." -ForegroundColor Red
    exit 0
}

Write-Host ""
Write-Host "🎉 Git repository setup complete!" -ForegroundColor Green
Write-Host ""
Write-Host "📝 Next steps to push to GitHub:" -ForegroundColor Cyan
Write-Host ""
Write-Host "  1. Create a new repository on GitHub:" -ForegroundColor White
Write-Host "     https://github.com/new" -ForegroundColor Cyan
Write-Host ""
Write-Host "  2. Add GitHub as remote:" -ForegroundColor White
Write-Host "     git remote add origin https://github.com/YOUR_USERNAME/mfunds-ai.git" -ForegroundColor Cyan
Write-Host ""
Write-Host "  3. Push to GitHub:" -ForegroundColor White
Write-Host "     git branch -M main" -ForegroundColor Cyan
Write-Host "     git push -u origin main" -ForegroundColor Cyan
Write-Host ""
Write-Host "  4. Don't forget to:" -ForegroundColor White
Write-Host "     - Add repository description on GitHub" -ForegroundColor Yellow
Write-Host "     - Add topics: azure-ai, streamlit, python, mutual-funds, fintech" -ForegroundColor Yellow
Write-Host "     - Add a nice README banner/logo" -ForegroundColor Yellow
Write-Host ""
