
# Run as Administrator. Requires com0com installed.
# Change the COM port names according to what you have
param([string]$ZaraPort='COM3',[string]$EmulatorPort='COM4')
$ErrorActionPreference='Stop'
$paths=@("$env:ProgramFiles\com0com\setupc.exe", "${env:ProgramFiles(x86)}\com0com\setupc.exe")
$setup=$paths | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $setup) { throw 'Install com0com first or adjust the setupc.exe path.' }
if ($ZaraPort -eq $EmulatorPort) { throw 'Ports must be different.' }
$listing=(& $setup list 2>&1 | Out-String)
Write-Host $listing
if ($listing -match "(?i)\b$ZaraPort\b" -or $listing -match "(?i)\b$EmulatorPort\b") { Write-Host 'A requested port already appears in com0com. Verify the existing pair above; no changes made.'; exit }
$used=[System.IO.Ports.SerialPort]::GetPortNames()
if ($used -contains $ZaraPort -or $used -contains $EmulatorPort) { throw 'Requested COM port already exists. Choose unused ports.' }
& $setup install "PortName=$ZaraPort,PlugInMode=no,EmuBR=no" "PortName=$EmulatorPort,PlugInMode=no,EmuBR=no"
if ($LASTEXITCODE -ne 0) { throw 'com0com setup failed.' }
& $setup list
Write-Host "Zara: $ZaraPort | Emulator: $EmulatorPort | 9600 8N1"

