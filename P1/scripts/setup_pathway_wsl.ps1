$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$linuxRoot = "/mnt/$($repoRoot.Substring(0,1).ToLower())/$($repoRoot.Substring(3).Replace('\','/'))"
$backend = "$linuxRoot/P1/backend"
wsl.exe -d kali-linux -- bash -lc "cd '$backend' && bash scripts/setup_wsl.sh"
if ($LASTEXITCODE -ne 0) { throw "WSL Pathway setup failed with exit code $LASTEXITCODE" }
