<#
.SYNOPSIS
  Lance AI Study Assistant sur ce PC et donne un lien https à partager avec des amis.

.DESCRIPTION
  1. Services Docker (PostgreSQL, Redis, Mailpit).
  2. Tunnel Cloudflare gratuit (sans compte) : https://xxxx.trycloudflare.com
  3. API, worker Celery et site web (build de production), avec l'adresse du tunnel
     autorisée par l'API (protection CSRF).
  Tout s'arrête avec : .\scripts\demo-stop.ps1

.PARAMETER Mobile
  Lance aussi l'application mobile dans le navigateur : http://localhost:8081
  (sur ce PC seulement). L'API accepte toujours cette adresse, donc on peut aussi
  lancer l'app à part avec "npx expo start --web" dans apps\mobile.

.PARAMETER Phone
  Pour essayer l'application sur un vrai téléphone, avec Expo Go et le même Wi-Fi.
  Affiche un QR code à scanner. Sans tunnel ; Ctrl+C arrête tout.
  Le PC devient joignable par les autres appareils du réseau : à utiliser chez toi,
  pas sur un Wi-Fi public.

.PARAMETER Local
  Sans tunnel : seulement http://localhost:3000 (pour essayer seul).

.PARAMETER SkipBuild
  Réutilise le dernier build du site (plus rapide si le code n'a pas changé).

.EXAMPLE
  .\scripts\demo.ps1
  .\scripts\demo.ps1 -Local -SkipBuild
  .\scripts\demo.ps1 -Local -Mobile
  .\scripts\demo.ps1 -Phone
#>
param(
    [switch]$Local,
    [switch]$SkipBuild,
    [switch]$Mobile,
    [switch]$Phone
)
if ($Phone) { $Local = $true; $Mobile = $true }

# Native tools (docker, npm, uv) write progress to stderr; Windows PowerShell 5.1 would
# treat that as a fatal error under "Stop". Exit codes are checked one by one instead.
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$MobileApp = Join-Path $Root "apps\mobile"
$MobileUrl = "http://localhost:8081"
$State = Join-Path $Root ".demo"
$PidFile = Join-Path $State "pids.txt"

function Write-Step($text) { Write-Host "`n==> $text" -ForegroundColor Cyan }
function Stop-Demo($message) {
    Write-Host "`n$message" -ForegroundColor Red
    if (Test-Path $PidFile) { & (Join-Path $PSScriptRoot "demo-stop.ps1") -Quiet }
    exit 1
}
function Test-PortFree($port) {
    $used = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    return ($null -eq $used)
}
function Start-Logged($name, $file, $arguments, $workdir) {
    $out = Join-Path $State "$name.log"
    $err = Join-Path $State "$name.err.log"
    $p = Start-Process -FilePath $file -ArgumentList $arguments -WorkingDirectory $workdir `
        -RedirectStandardOutput $out -RedirectStandardError $err -WindowStyle Hidden -PassThru -ErrorAction Stop
    Add-Content -Path $PidFile -Value "$name $($p.Id)"
    return $p
}
function Wait-Url($url, $seconds) {
    $deadline = (Get-Date).AddSeconds($seconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 5 -MaximumRedirection 0
            if ($r.StatusCode -lt 500) { return $true }
        } catch {
            $code = $null
            if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
            if ($code -and $code -lt 500) { return $true }
        }
        Start-Sleep -Seconds 2
    }
    return $false
}

# --- 0. Vérifications ---------------------------------------------------------
if (Test-Path $PidFile) {
    # Left behind when the PC was shut down during a demo: nothing in it runs any more.
    $alive = Get-Content $PidFile | Where-Object { Get-Process -Id ($_ -split " ", 2)[1] -ErrorAction SilentlyContinue }
    if (-not $alive) { Remove-Item $PidFile -Force }
}
if (Test-Path $PidFile) {
    Write-Host "Une démo semble déjà lancée. Arrête-la d'abord : .\scripts\demo-stop.ps1" -ForegroundColor Red
    exit 1
}
New-Item -ItemType Directory -Force -Path $State | Out-Null
Get-ChildItem $State -Filter *.log -ErrorAction SilentlyContinue | Remove-Item -Force

$ports = @(3000, 8000)
if ($Mobile) { $ports += 8081 }
foreach ($port in $ports) {
    if (-not (Test-PortFree $port)) {
        Write-Host "Le port $port est déjà utilisé (un 'npm run dev:web' ou un uvicorn déjà lancé ?). Ferme-le puis relance." -ForegroundColor Red
        exit 1
    }
}
if ($Mobile -and -not (Test-Path (Join-Path $MobileApp "node_modules"))) {
    Write-Host "L'app mobile n'est pas installée. Lance une fois : cd apps\mobile ; npm install" -ForegroundColor Red
    exit 1
}
if (-not (Test-Path (Join-Path $Backend ".env"))) {
    Write-Host "backend\.env manquant : copie .env.example vers backend\.env (voir README)." -ForegroundColor Red
    exit 1
}
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker ne répond pas : lance Docker Desktop puis relance ce script." -ForegroundColor Red
    exit 1
}
if (-not $Local -and -not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
    Write-Host "cloudflared n'est pas installé. Installe-le une fois avec :" -ForegroundColor Yellow
    Write-Host "    winget install --id Cloudflare.cloudflared" -ForegroundColor Yellow
    Write-Host "puis ouvre un nouveau terminal. Ou lance sans tunnel : .\scripts\demo.ps1 -Local"
    exit 1
}

$ApiHost = "127.0.0.1"
$PhoneIp = $null
if ($Phone) {
    # The network card that leads to the router: not Docker, WSL or a VPN.
    $card = Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq "Up" } |
        Select-Object -First 1
    if ($card) { $PhoneIp = @($card.IPv4Address)[0].IPAddress }
    if (-not $PhoneIp) {
        Write-Host "Pas de réseau : connecte ce PC au même Wi-Fi que le téléphone." -ForegroundColor Red
        exit 1
    }
    $ApiHost = "0.0.0.0"
}

# --- 1. Services Docker ------------------------------------------------------------
Write-Step "Services Docker (PostgreSQL, Redis, Mailpit)"
Push-Location $Root
docker compose up -d --wait postgres redis mailpit
$composeOk = $LASTEXITCODE
Pop-Location
if ($composeOk -ne 0) { Stop-Demo "docker compose a échoué." }

# --- 2. Tunnel -------------------------------------------------------------------
$PublicUrl = "http://localhost:3000"
if ($Phone) { $PublicUrl = "http://${PhoneIp}:3000" }
if (-not $Local) {
    Write-Step "Tunnel Cloudflare (gratuit, sans compte)"
    Start-Logged "tunnel" "cloudflared" "tunnel --no-autoupdate --url http://localhost:3000" $Root | Out-Null
    $deadline = (Get-Date).AddSeconds(60)
    while ((Get-Date) -lt $deadline -and $PublicUrl -eq "http://localhost:3000") {
        Start-Sleep -Seconds 1
        $log = Get-Content (Join-Path $State "tunnel.err.log") -Raw -ErrorAction SilentlyContinue
        # Quick tunnel names are hyphenated words (e.g. https://calm-river-blue-sky.trycloudflare.com).
        if ($log -match "https://[a-z0-9]+(?:-[a-z0-9]+)+\.trycloudflare\.com") { $PublicUrl = $Matches[0] }
    }
    if ($PublicUrl -eq "http://localhost:3000") {
        Stop-Demo "Le tunnel n'a pas donné d'adresse (voir .demo\tunnel.err.log)."
    }
    Write-Host "Adresse publique : $PublicUrl"
}

# --- 3. Backend --------------------------------------------------------------------
Write-Step "Base de données (migrations)"
$env:PYTHONIOENCODING = "utf-8"
# The API refuses browser requests from unknown sites: allow the tunnel address and
# the mobile app's browser preview (a phone app sends no Origin, so it needs nothing).
$env:CORS_ORIGINS = "[`"http://localhost:3000`",`"$MobileUrl`",`"$PublicUrl`"]"
# Links in emails (password reset) must point to the address friends use.
$env:WEB_URL = $PublicUrl
Push-Location $Backend
uv run alembic upgrade head
$migrateOk = $LASTEXITCODE
Pop-Location
if ($migrateOk -ne 0) { Stop-Demo "Les migrations ont échoué." }

Write-Step "Chromium (export PDF et schémas ; ~300 Mo la première fois)"
Push-Location $Backend
uv run playwright install chromium
$chromiumOk = $LASTEXITCODE
Pop-Location
if ($chromiumOk -ne 0) { Stop-Demo "Chromium n'a pas pu être installé (connexion internet ?)." }

Write-Step "API et worker"
Start-Logged "api" "uv" "run uvicorn app.main:app --host $ApiHost --port 8000" $Backend | Out-Null
Start-Logged "worker" "uv" "run celery -A app.workers.celery_app worker -Q default,pdf,ai,render --pool=solo --loglevel=INFO -n demo@%h" $Backend | Out-Null

# --- 4. Site web --------------------------------------------------------------------
$buildId = Join-Path $Root "apps\web\.next\BUILD_ID"
if (-not $SkipBuild -or -not (Test-Path $buildId)) {
    Write-Step "Build du site (1 à 3 minutes)"
    Push-Location $Root
    npm run build:web
    $buildOk = $LASTEXITCODE
    Pop-Location
    if ($buildOk -ne 0) { Stop-Demo "Le build du site a échoué." }
}
Write-Step "Site web"
Start-Logged "web" "npm.cmd" "run start --workspace apps/web -- -p 3000" $Root | Out-Null

if ($Mobile -and -not $Phone) {
    Write-Step "Application mobile (version navigateur)"
    # Its links (forgot password, open on the web) go to the same site as friends use.
    $env:EXPO_PUBLIC_WEB_URL = $PublicUrl
    # CI=1: Expo must not stop to ask questions in a hidden window.
    $previousCi = $env:CI
    $env:CI = "1"
    Start-Logged "mobile" "npx.cmd" "expo start --web --port 8081" $MobileApp | Out-Null
    $env:CI = $previousCi
}

# --- 5. Attente --------------------------------------------------------------------
Write-Step "Démarrage (l'API charge le modèle de recherche : jusqu'à 1 minute)"
if (-not (Wait-Url "http://localhost:8000/api/v1/health" 180)) { Stop-Demo "L'API ne répond pas (voir .demo\api.err.log)." }
if (-not (Wait-Url "http://localhost:3000/fr/login" 120)) { Stop-Demo "Le site ne répond pas (voir .demo\web.log)." }
if ($Mobile -and -not $Phone -and -not (Wait-Url $MobileUrl 180)) { Stop-Demo "L'app mobile ne répond pas (voir .demo\mobile.log)." }
if (-not $Local) {
    if (-not (Wait-Url "$PublicUrl/fr/login" 60)) { Stop-Demo "Le tunnel ne répond pas (voir .demo\tunnel.err.log)." }
}

if ($Phone) {
    if (-not (Wait-Url "http://${PhoneIp}:8000/api/v1/health" 20)) {
        Stop-Demo "L'API ne répond pas sur $PhoneIp (pare-feu Windows ?)."
    }
    Write-Host ""
    Write-Host "==========================================================" -ForegroundColor Green
    Write-Host " Application sur ton téléphone" -ForegroundColor Green
    Write-Host "   1. Téléphone et PC sur le même Wi-Fi ; Expo Go installé."
    Write-Host "   2. Vérifie d'abord dans le navigateur du téléphone :"
    Write-Host "      http://${PhoneIp}:8000/api/v1/health"
    Write-Host "   3. Scanne le QR code ci-dessous (Android : dans Expo Go ; iPhone : appareil photo),"
    Write-Host "      ou tape dans Expo Go : exp://${PhoneIp}:8081"
    Write-Host "   Le site : $PublicUrl"
    Write-Host "   Ctrl+C pour tout arrêter."
    Write-Host "==========================================================" -ForegroundColor Green
    $env:EXPO_PUBLIC_API_URL = "http://${PhoneIp}:8000/api/v1"
    $env:EXPO_PUBLIC_WEB_URL = $PublicUrl
    # Otherwise Expo may put the address of a VPN or of WSL in the QR code.
    $env:REACT_NATIVE_PACKAGER_HOSTNAME = $PhoneIp
    Push-Location $MobileApp
    try {
        npx.cmd expo start --go --lan --port 8081
    } finally {
        Pop-Location
        Remove-Item Env:EXPO_PUBLIC_API_URL, Env:EXPO_PUBLIC_WEB_URL, Env:REACT_NATIVE_PACKAGER_HOSTNAME
        & (Join-Path $PSScriptRoot "demo-stop.ps1")
    }
    exit 0
}

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Green
Write-Host " AI Study Assistant est en ligne" -ForegroundColor Green
Write-Host "   Lien à partager : $PublicUrl" -ForegroundColor Green
if ($Mobile) {
    Write-Host "   App mobile (sur ce PC) : $MobileUrl  (premier chargement : ~30 s)"
}
Write-Host "   Emails (mot de passe oublié) : http://localhost:8025"
Write-Host "   Journaux : .demo\*.log"
Write-Host ""
Write-Host " Le lien marche tant que ce PC reste allumé ; il change à chaque lancement."
Write-Host " Quota Gemini gratuit partagé entre tous : un même cours n'est généré qu'une fois."
Write-Host " Arrêter : .\scripts\demo-stop.ps1"
Write-Host "==========================================================" -ForegroundColor Green
