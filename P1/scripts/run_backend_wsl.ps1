$ErrorActionPreference = "Stop"

# Reuse the currently active real-Pathway backend. Do not mask an unrelated
# service on port 8000 as a successful start.
$existingHealth = $null
try {
    $existingHealth = Invoke-RestMethod -Uri "http://localhost:8000/health" -TimeoutSec 8
} catch {
    $portInUse = Test-NetConnection -ComputerName localhost -Port 8000 -InformationLevel Quiet -WarningAction SilentlyContinue
    if ($portInUse) { throw "Port 8000 is occupied, but its health endpoint did not identify a usable Pathway backend. Stop that service or configure another port." }
}
if ($existingHealth) {
    if ($existingHealth.status -eq "ok" -and $existingHealth.pathway.running -and $existingHealth.pathway.schema_available -and $existingHealth.pathway.version) {
        Write-Host "Real Pathway backend is already running on http://localhost:8000 (Pathway $($existingHealth.pathway.version); $($existingHealth.python_executable)). Reusing it."
        exit 0
    }
    throw "Port 8000 is already serving a backend without a healthy real Pathway graph. Stop that service before retrying."
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$linuxRoot = "/mnt/$($repoRoot.Substring(0,1).ToLower())/$($repoRoot.Substring(3).Replace('\','/'))"
$backend = "$linuxRoot/P1/backend"
wsl.exe -d kali-linux -- bash -lc "cd '$backend' && exec bash scripts/run_wsl.sh"
if ($LASTEXITCODE -ne 0) { throw "WSL backend exited with code $LASTEXITCODE" }
