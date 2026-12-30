<#
.SYNOPSIS
  Packages Windows + Android release artifacts, SHA256SUMS.txt, and OTA latest.json locally.
  Does NOT push or publish anything to GitHub.
#>
param(
  [string]$Repo = "OWNER/REPO",
  [string]$Changelog = "Initial Phase 1 (Windows Jarvis.exe) + Phase 2 (Android Jarvis.apk) release."
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
$ReleaseDir = Join-Path $Root "dist\release"
New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null

# Read authoritative version from root VERSION file and verify zero drift across Windows + Android
$VerFile = Join-Path $Root "VERSION"
if (-not (Test-Path $VerFile)) { throw "Authoritative VERSION file missing at $VerFile" }
$AuthVer = (Get-Content $VerFile -Raw).Trim()
$ConfigJava = Get-Content (Join-Path $Root "android_app\app\src\main\java\com\jarvis\assistant\Config.java") -Raw
if ($ConfigJava -match 'APP_VERSION\s*=\s*"([^"]+)"') { $JavaVer = $Matches[1] } else { throw "Could not read APP_VERSION from Config.java" }
if ($JavaVer -ne $AuthVer) { throw "Version mismatch: VERSION=$AuthVer vs Config.java=$JavaVer" }
$WinVer = $AuthVer
$AndVer = $AuthVer
$SourceCommit = (git -C $Root rev-parse HEAD).Trim()
$BuiltAtUtc = (Get-Date).ToUniversalTime().ToString("o")

$WinSrc = Join-Path $Root "dist\Jarvis"
if (-not (Test-Path (Join-Path $WinSrc "Jarvis.exe"))) {
  throw "Windows bundle not found at $WinSrc\Jarvis.exe. Run core_windows\build_exe.ps1 first."
}

$AndSrc = Join-Path $Root "dist\android\Jarvis-Android-v$AndVer.apk"
if (-not (Test-Path $AndSrc)) {
  throw "Android APK not found at $AndSrc. Run android_app\build_apk.ps1 first."
}

$WinZipName = "Jarvis-Windows-v$WinVer.zip"
$WinZip = Join-Path $ReleaseDir $WinZipName
if (Test-Path $WinZip) { Remove-Item $WinZip -Force }

Write-Host "[1/3] Creating $WinZipName..." -ForegroundColor Cyan
Compress-Archive -Path "$WinSrc\*" -DestinationPath $WinZip -CompressionLevel Optimal

$AndApkName = "Jarvis-Android-v$AndVer.apk"
$AndApk = Join-Path $ReleaseDir $AndApkName
Copy-Item -Path $AndSrc -Destination $AndApk -Force

Write-Host "[2/3] Computing SHA-256 checksums..." -ForegroundColor Cyan
$WinHash = (Get-FileHash -Algorithm SHA256 -Path $WinZip).Hash.ToLower()
$AndHash = (Get-FileHash -Algorithm SHA256 -Path $AndApk).Hash.ToLower()
$WinBytes = (Get-Item $WinZip).Length
$AndBytes = (Get-Item $AndApk).Length

@(
  "$WinHash  $WinZipName",
  "$AndHash  $AndApkName"
) | Set-Content -Path (Join-Path $ReleaseDir "SHA256SUMS.txt") -Encoding ASCII

Write-Host "[3/3] Generating OTA latest.json manifest..." -ForegroundColor Cyan
$Manifest = [ordered]@{
  changelog = $Changelog
  source_commit = $SourceCommit
  built_at_utc = $BuiltAtUtc
  windows = [ordered]@{
    version = $WinVer
    url = "https://github.com/$Repo/releases/latest/download/$WinZipName"
    sha256 = $WinHash
    size_bytes = $WinBytes
  }
  android = [ordered]@{
    version = $AndVer
    url = "https://github.com/$Repo/releases/latest/download/$AndApkName"
    sha256 = $AndHash
    size_bytes = $AndBytes
  }
}
$ManifestPath = Join-Path $ReleaseDir "latest.json"
[System.IO.File]::WriteAllText($ManifestPath, ($Manifest | ConvertTo-Json -Depth 4), [System.Text.UTF8Encoding]::new($false))

Write-Host "`nRELEASE BUNDLE READY (local only — nothing pushed):" -ForegroundColor Green
Write-Host "  $WinZipName  ($WinBytes bytes)  SHA256=$WinHash"
Write-Host "  $AndApkName  ($AndBytes bytes)  SHA256=$AndHash"
Write-Host "  SHA256SUMS.txt"
Write-Host "  latest.json"
