# Build dist\Jarvis\Jarvis.exe (one-folder PyInstaller build — fast launch, low RAM)
$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $RepoRoot

Write-Host "[1/3] Checking Python build dependencies..." -ForegroundColor Cyan
python -m pip install --disable-pip-version-check -r "core_windows\requirements.txt"

Write-Host "[2/3] Packaging Jarvis.exe with PyInstaller..." -ForegroundColor Cyan
python -m PyInstaller `
  --noconfirm `
  --onedir `
  --noconsole `
  --name "Jarvis" `
  --paths "$RepoRoot" `
  --add-data "$RepoRoot\shared_hud;shared_hud" `
  --add-data "$RepoRoot\VERSION;." `
  --hidden-import "edge_tts" `
  --hidden-import "psutil" `
  --hidden-import "pystray" `
  --hidden-import "segno" `
  --hidden-import "pypdf" `
  --hidden-import "docx" `
  --hidden-import "openpyxl" `
  --hidden-import "pptx" `
  --hidden-import "PIL.Image" `
  --hidden-import "PIL.ImageDraw" `
  --hidden-import "PIL.ImageGrab" `
  "core_windows\main.py"

if ($LASTEXITCODE -ne 0) {
  throw "PyInstaller build failed with exit code $LASTEXITCODE"
}

Write-Host "[3/3] Computing SHA-256 hash of Jarvis.exe..." -ForegroundColor Cyan
$ExePath = Join-Path $RepoRoot "dist\Jarvis\Jarvis.exe"
Get-FileHash -Algorithm SHA256 -Path $ExePath | Format-List
Write-Host "BUILD COMPLETE: $ExePath" -ForegroundColor Green
