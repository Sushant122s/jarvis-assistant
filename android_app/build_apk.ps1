# Build signed Jarvis-Android-v2.1.0.apk (low-RAM safe: --no-daemon, no Kotlin/Compose bloat)
param(
    [switch]$GenerateNewKeystore
)
$ErrorActionPreference = "Stop"
$AndroidRoot = $PSScriptRoot
Set-Location $AndroidRoot

# NEVER silently regenerate an existing release keystore — fail hard unless explicitly requested!
$KsFile = Join-Path $AndroidRoot "release.jks"
$KsProps = Join-Path $AndroidRoot "keystore.properties"
if (-not (Test-Path $KsFile) -or -not (Test-Path $KsProps)) {
    if (-not $GenerateNewKeystore) {
        throw "Release keystore missing ($KsFile / $KsProps). Aborting to protect OTA signing identity! Restore your backup or pass -GenerateNewKeystore explicitly for a brand-new identity."
    }
    Write-Host "[1/4] Generating NEW local release keystore (explicitly requested, git-ignored)..." -ForegroundColor Yellow
    $bytes = New-Object byte[] 18
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $pass = [Convert]::ToBase64String($bytes) -replace '[^a-zA-Z0-9]', 'A'
    if (Test-Path $KsFile) { Remove-Item $KsFile -Force }
    & keytool -genkeypair -v -keystore $KsFile -storepass $pass -keypass $pass `
        -alias "jarvis_release" -keyalg RSA -keysize 2048 -validity 10000 `
        -dname "CN=Jarvis Local, O=Personal, C=IN" | Out-Null
    @(
        "storeFile=release.jks",
        "storePassword=$pass",
        "keyAlias=jarvis_release",
        "keyPassword=$pass"
    ) | Set-Content -Path $KsProps -Encoding ASCII
} else {
    Write-Host "[1/4] Reusing existing local release keystore." -ForegroundColor Cyan
}

Write-Host "[2/4] Running JVM unit tests (no daemon)..." -ForegroundColor Cyan
gradle :app:testDebugUnitTest --no-daemon --console=plain
if ($LASTEXITCODE -ne 0) { throw "Android unit tests failed ($LASTEXITCODE)" }

Write-Host "[3/4] Running Android Lint..." -ForegroundColor Cyan
gradle :app:lintDebug --no-daemon --console=plain

Write-Host "[4/4] Assembling signed release APK..." -ForegroundColor Cyan
gradle :app:assembleRelease --no-daemon --console=plain
if ($LASTEXITCODE -ne 0) { throw "Release APK build failed ($LASTEXITCODE)" }

$OutApk = Join-Path $AndroidRoot "app\build\outputs\apk\release\app-release.apk"
if (-not (Test-Path $OutApk)) { throw "APK output not found at $OutApk" }

$RepoDist = Resolve-Path (Join-Path $AndroidRoot "..")
$VersionFile = Join-Path $RepoDist "VERSION"
if (-not (Test-Path $VersionFile)) { throw "Authoritative VERSION file not found at $VersionFile" }
$AppVer = (Get-Content $VersionFile -Raw).Trim()
$FinalDir = Join-Path $RepoDist "dist\android"
New-Item -ItemType Directory -Force -Path $FinalDir | Out-Null
$FinalApk = Join-Path $FinalDir "Jarvis-Android-v$AppVer.apk"
Copy-Item -Path $OutApk -Destination $FinalApk -Force

$Bytes = (Get-Item $FinalApk).Length
$Hash = (Get-FileHash -Algorithm SHA256 -Path $FinalApk).Hash
Write-Host "APK_SIZE_BYTES=$Bytes" -ForegroundColor Green
Write-Host "APK_SHA256=$Hash" -ForegroundColor Green
Write-Host "BUILD COMPLETE: $FinalApk" -ForegroundColor Green
