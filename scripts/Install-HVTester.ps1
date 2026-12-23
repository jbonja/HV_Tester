param(
    [string]$InstallRoot = "$env:ProgramFiles\HV Tester"
)

$ErrorActionPreference = "Stop"

function Assert-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw "Run this installer in an elevated PowerShell session."
    }
}

Assert-IsAdministrator

$PackageRoot = Split-Path -Parent $PSScriptRoot
$AppSource = Join-Path $PackageRoot "HVTester"
$MccSource = Join-Path $PackageRoot "Software\ICalUL"

if (-not (Test-Path $AppSource)) {
    throw "Application package folder not found: $AppSource"
}

New-Item -ItemType Directory -Force -Path $InstallRoot | Out-Null
Copy-Item -Path (Join-Path $AppSource "*") -Destination $InstallRoot -Recurse -Force

$MsiPath = Join-Path $MccSource "ICalUL.msi"
if (Test-Path $MsiPath) {
    Write-Host "Installing MCC InstaCal / Universal Library..."
    $process = Start-Process -FilePath "$env:SystemRoot\System32\msiexec.exe" `
        -ArgumentList @("/i", "`"$MsiPath`"", "/qn", "/norestart") `
        -Wait -PassThru

    if ($process.ExitCode -notin @(0, 3010)) {
        throw "MCC MSI installation failed with exit code $($process.ExitCode)."
    }

    if ($process.ExitCode -eq 3010) {
        Write-Warning "MCC installer requires a reboot."
    }
}
else {
    Write-Warning "Bundled MCC MSI was not found. Board support may not be installed."
}

Write-Host ""
Write-Host "HV Tester installed to: $InstallRoot"
Write-Host "Launch: $InstallRoot\HVTester.exe"
Write-Host "Before testing, reboot if requested and connect/configure the MCC board in InstaCal."
