$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$rawIp = ((wsl.exe -d kali-linux -- hostname -I | Out-String) -replace "`0", "").Trim()
$wslIp = ($rawIp -split "\s+" | Where-Object { $_ -match '^\d+\.\d+\.\d+\.\d+$' } | Select-Object -First 1)
if (-not $wslIp) { throw "Could not read the WSL IP. Start the Kali WSL distro and retry." }
$env:VITE_API_URL = "http://${wslIp}:8000"
Set-Location (Join-Path $repoRoot "P1\frontend")
npm run dev
