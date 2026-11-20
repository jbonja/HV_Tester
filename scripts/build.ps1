Param(
    [string]$EntryPoint = "src/hv_tester_gui/main.py"
)

$ErrorActionPreference = "Stop"

Write-Host "Building HV Tester executable..." -ForegroundColor Cyan

python -m PyInstaller `
    --name "HVTester" `
    --noconfirm `
    --windowed `
    --clean `
    --paths "src" `
    $EntryPoint

Write-Host "Build complete. See dist/HVTester" -ForegroundColor Green
