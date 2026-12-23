Param(
    [string]$EntryPoint = "src/hv_tester_gui/main.py",
    [string]$PackageName = "HVTester-Deployment",
    [string]$ZipName = "HVTester-Deployment.zip"
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

Write-Host "Building HV Tester executable..." -ForegroundColor Cyan

python -m PyInstaller `
    --name "HVTester" `
    --noconfirm `
    --windowed `
    --clean `
    --paths "src" `
    $EntryPoint

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed with exit code $LASTEXITCODE"
}

$PackageRoot = Join-Path $RepoRoot ("dist\" + $PackageName)
if (Test-Path $PackageRoot) {
    Remove-Item -LiteralPath $PackageRoot -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $PackageRoot | Out-Null

Copy-Item -Path "dist\HVTester" -Destination $PackageRoot -Recurse -Force

New-Item -ItemType Directory -Force -Path (Join-Path $PackageRoot "Software\ICalUL") | Out-Null
Copy-Item -Path "icalul\*" -Destination (Join-Path $PackageRoot "Software\ICalUL") -Recurse -Force

New-Item -ItemType Directory -Force -Path (Join-Path $PackageRoot "Docs") | Out-Null
Copy-Item -Path "docs\*" -Destination (Join-Path $PackageRoot "Docs") -Recurse -Force
Copy-Item -Path "README.md" -Destination $PackageRoot -Force
Copy-Item -Path "DEPLOYMENT_TEST_PLAN.md" -Destination $PackageRoot -Force

New-Item -ItemType Directory -Force -Path (Join-Path $PackageRoot "Scripts") | Out-Null
Copy-Item -Path "scripts\Install-HVTester.ps1" -Destination (Join-Path $PackageRoot "Scripts") -Force
Copy-Item -Path "scripts\Verify-HVTester.ps1" -Destination (Join-Path $PackageRoot "Scripts") -Force

if (Test-Path "incom.pwd") {
    Copy-Item -Path "incom.pwd" -Destination $PackageRoot -Force
}

$manifest = @"
HV Tester Deployment Package
Built: $(Get-Date -Format "yyyy-MM-dd HH:mm:ss")
Application: HVTester.exe
Vendor Runtime: MCC InstaCal / Universal Library (ICalUL.msi)
Test Plan: DEPLOYMENT_TEST_PLAN.md
Installation: Scripts\Install-HVTester.ps1
Verification: Scripts\Verify-HVTester.ps1

No benchmark or hardware test reports are included.
"@
Set-Content -LiteralPath (Join-Path $PackageRoot "PACKAGE_MANIFEST.txt") -Value $manifest -Encoding ASCII

$ZipPath = Join-Path $RepoRoot ("dist\" + $ZipName)
if (Test-Path $ZipPath) {
    Remove-Item -LiteralPath $ZipPath -Force
}
Compress-Archive -Path (Join-Path $PackageRoot "*") -DestinationPath $ZipPath -Force

Write-Host "Deployment folder: $PackageRoot" -ForegroundColor Green
Write-Host "Deployment ZIP: $ZipPath" -ForegroundColor Green
