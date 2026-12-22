
# ZaraStudio Virtual USB Relay Board
# com0com configuration script
# Run PowerShell as Administrator.

param(
    [string]$ZaraPort = "COM3",
    [string]$EmulatorPort = "COM4"
)

$ErrorActionPreference = "Stop"

$ZaraPort = $ZaraPort.ToUpper()
$EmulatorPort = $EmulatorPort.ToUpper()

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()

$principal = New-Object `
    Security.Principal.WindowsPrincipal($identity)

if (-not $principal.IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)) {
    throw "Run this script as Administrator."
}

if ($ZaraPort -notmatch '^COM[1-9][0-9]*$' -or
    $EmulatorPort -notmatch '^COM[1-9][0-9]*$') {
    throw "Invalid COM port name."
}

if ($ZaraPort -eq $EmulatorPort) {
    throw "The two COM ports must be different."
}

$paths = @(
    "$env:ProgramFiles\com0com\setupc.exe",
    "${env:ProgramFiles(x86)}\com0com\setupc.exe"
)

$setup = $paths |
    Where-Object { Test-Path $_ } |
    Select-Object -First 1

if (-not $setup) {
    throw "com0com was not found. Install it first."
}

Write-Host ""
Write-Host "ZaraStudio USB Relay Board Setup" -ForegroundColor Cyan
Write-Host "================================"
Write-Host ""

Write-Host "Existing com0com configuration:"

$listing = (& $setup list 2>&1 | Out-String)

Write-Host $listing

if (
    $listing -match "(?i)\b$ZaraPort\b" -or
    $listing -match "(?i)\b$EmulatorPort\b"
) {
    Write-Warning "One or both ports already exist in com0com."
    Write-Warning "Verify the existing pair. No changes made."
    return
}

$usedPorts = [System.IO.Ports.SerialPort]::GetPortNames()

if (
    $usedPorts -contains $ZaraPort -or
    $usedPorts -contains $EmulatorPort
) {
    throw "Requested COM port already in use."
}

Write-Host "Creating virtual serial port pair..."

& $setup install `
    "PortName=$ZaraPort,PlugInMode=no,EmuBR=no" `
    "PortName=$EmulatorPort,PlugInMode=no,EmuBR=no"

if ($LASTEXITCODE -ne 0) {
    throw "com0com configuration failed."
}

Write-Host ""
Write-Host "Updated configuration:"

& $setup list

Write-Host ""
Write-Host "Configuration completed." -ForegroundColor Green
Write-Host "ZaraStudio port: $ZaraPort"
Write-Host "Python emulator port: $EmulatorPort"
Write-Host "Serial settings: 9600 8N1"
Write-Host ""
