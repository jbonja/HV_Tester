param(
    [string]$InstallRoot = "$env:ProgramFiles\HV Tester"
)

$ErrorActionPreference = "Stop"

$results = [ordered]@{}
$results["WindowsArchitecture"] = if ([Environment]::Is64BitOperatingSystem) { "x64" } else { "Not x64" }
$exePath = Join-Path $InstallRoot "HVTester.exe"
$results["ApplicationExecutable"] = if (Test-Path $exePath) { $exePath } else { "Missing" }

$packageRoot = Split-Path -Parent $PSScriptRoot
$msiPath = Join-Path $packageRoot "Software\ICalUL\ICalUL.msi"
$results["BundledMCCMsi"] = if (Test-Path $msiPath) { $msiPath } else { "Missing" }

$mccDllPaths = @(
    "$env:WINDIR\System32\cbw32.dll",
    "$env:WINDIR\System32\cbw64.dll",
    "C:\Windows\System32\cbw64.dll",
    "C:\Windows\SysWOW64\cbw32.dll"
) | Select-Object -Unique

$foundDll = $mccDllPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
$results["MCCUniversalLibraryDll"] = if ($foundDll) { $foundDll } else { "Not found" }

$instacalPaths = @(
    "C:\Program Files\Measurement Computing\InstaCal\InstaCal.exe",
    "C:\Program Files (x86)\Measurement Computing\InstaCal\InstaCal.exe"
)
$foundInstacal = $instacalPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
$results["InstaCalExecutable"] = if ($foundInstacal) { $foundInstacal } else { "Not found" }

Write-Host "HV Tester Deployment Verification"
foreach ($key in $results.Keys) {
    Write-Host ("{0,-28} {1}" -f $key, $results[$key])
}

if ($results["WindowsArchitecture"] -eq "Not x64") {
    Write-Warning "This application deployment is intended for Windows 11 x64."
}
if ($results["ApplicationExecutable"] -eq "Missing") {
    Write-Warning "HVTester.exe was not found at the installed location."
}
if ($results["MCCUniversalLibraryDll"] -eq "Not found") {
    Write-Warning "The MCC Universal Library runtime DLL was not found. Install/reinstall ICalUL and reboot."
}
if ($results["InstaCalExecutable"] -eq "Not found") {
    Write-Warning "InstaCal was not found. Confirm vendor installation completed."
}
