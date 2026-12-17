<#
.SYNOPSIS
  Arrête la démo lancée par .\scripts\demo.ps1 (tunnel, API, worker, site, app mobile).

.PARAMETER Docker
  Arrête aussi les conteneurs Docker (les données sont gardées).
#>
param(
    [switch]$Docker,
    [switch]$Quiet
)

$Root = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $Root ".demo\pids.txt"

if (Test-Path $PidFile) {
    foreach ($line in Get-Content $PidFile) {
        $name, $id = $line -split " ", 2
        # /T: also the children (npm starts node, uv starts python).
        taskkill /T /F /PID $id *> $null
        if (-not $Quiet) { Write-Host "Arrêté : $name" }
    }
    Remove-Item $PidFile -Force
} elseif (-not $Quiet) {
    Write-Host "Aucune démo en cours."
}

if ($Docker) {
    Push-Location $Root
    docker compose stop postgres redis mailpit
    Pop-Location
}
