# Qué sabe tu APK: prepara y arranca el proyecto en cualquier PC con Windows.
#
#   Doble clic en Iniciar.bat   (o:  powershell -ExecutionPolicy Bypass -File iniciar.ps1)
#
# La primera vez: busca Python 3.11+ (si no hay, ofrece instalarlo solo para tu usuario), crea el
# entorno .venv, instala las dependencias y, si no encuentra adb, ofrece descargar las platform-tools
# oficiales de Google en tools\platform-tools (ignorado por git). Las siguientes veces solo arranca.
#
#   -SoloPreparar   prepara todo y termina, sin arrancar el servidor
#   -Puerto 8000    puerto inicial (si está ocupado, usa el siguiente libre)
#   -Red            acepta conexiones de otros equipos de la misma red (para abrirlo desde un celular)
#   -SinNavegador   no abre el navegador automáticamente
param([switch]$SoloPreparar, [int]$Puerto = 8000, [switch]$Red, [switch]$SinNavegador)

$ErrorActionPreference = 'Stop'
Set-Location -Path $PSScriptRoot
$Host.UI.RawUI.WindowTitle = 'Qué sabe tu APK'

function Paso($t) { Write-Host ''; Write-Host "==> $t" -ForegroundColor Cyan }
function Ok($t) { Write-Host "    $t" -ForegroundColor Green }
function Aviso($t) { Write-Host "    $t" -ForegroundColor Yellow }
function Pregunta($t) { $r = Read-Host "    $t (s/n)"; return $r -match '^(s|si|sí|y|yes)$' }

function Test-PythonOk($cmd, $extra) {
    try {
        $out = & $cmd @extra -c "import sys; print('%d.%d' % sys.version_info[:2]); raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" 2>$null
        if ($LASTEXITCODE -eq 0) { return $out }
    } catch { }
    return $null
}

function Find-Python {
    # 1) lanzador "py" de python.org   2) "python" del PATH   3) instalaciones por usuario
    foreach ($v in @('-3.13', '-3.12', '-3.11', '-3')) {
        if (Get-Command py -ErrorAction SilentlyContinue) {
            $ver = Test-PythonOk 'py' @($v)
            if ($ver) { return @{ Cmd = 'py'; Args = @($v); Ver = $ver } }
        }
    }
    $cands = @()
    $p = Get-Command python -ErrorAction SilentlyContinue
    if ($p -and $p.Source -notlike '*WindowsApps*') { $cands += $p.Source }   # el de WindowsApps es solo un acceso a la Tienda
    $cands += Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue | ForEach-Object FullName
    $cands += Get-ChildItem "C:\Program Files\Python3*\python.exe" -ErrorAction SilentlyContinue | ForEach-Object FullName
    foreach ($c in $cands) {
        $ver = Test-PythonOk $c @()
        if ($ver) { return @{ Cmd = $c; Args = @(); Ver = $ver } }
    }
    return $null
}

Write-Host ''
Write-Host '  Qué sabe tu APK' -ForegroundColor White
Write-Host '  -----------------------------------------------'

# ---------------------------------------------------------------- 1. Python
Paso 'Buscando Python 3.11 o superior'
$py = Find-Python
if (-not $py) {
    Aviso 'No se encontró Python 3.11 o superior.'
    if ((Get-Command winget -ErrorAction SilentlyContinue) -and (Pregunta '¿Instalar Python 3.12 solo para tu usuario (no pide administrador)?')) {
        winget install --exact --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
        $py = Find-Python
    }
    if (-not $py) {
        Aviso 'Instala Python desde https://www.python.org/downloads/ (marca "Add python.exe to PATH") y vuelve a abrir Iniciar.bat.'
        exit 1
    }
}
Ok "Python $($py.Ver)"

# ---------------------------------------------------------------- 2. Entorno y dependencias
$vpy = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $vpy)) {
    Paso 'Creando el entorno .venv (solo la primera vez)'
    & $py.Cmd @($py.Args) -m venv .venv
    if ($LASTEXITCODE -ne 0) { Aviso 'No se pudo crear el entorno .venv.'; exit 1 }
}
$hash = (Get-FileHash requirements.txt -Algorithm SHA256).Hash
$marca = Join-Path $PSScriptRoot '.venv\requirements.sha256'
if (-not (Test-Path $marca) -or (Get-Content $marca -Raw).Trim() -ne $hash) {
    Paso 'Instalando dependencias (unos minutos, necesita internet)'
    & $vpy -m pip install --disable-pip-version-check -q --upgrade pip
    & $vpy -m pip install --disable-pip-version-check -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        Aviso 'Falló la instalación. Revisa la conexión a internet (o el proxy de la red) y vuelve a intentarlo.'
        exit 1
    }
    Set-Content -Path $marca -Value $hash -Encoding ascii
}
Ok 'Dependencias listas'

# ---------------------------------------------------------------- 3. adb (para analizar apps del celular)
Paso 'Buscando adb (para las apps del celular)'
$adb = (& $vpy -c "from backend.device import find_adb; print(find_adb() or '')").Trim()
if (-not $adb) {
    Aviso 'No se encontró adb. Sin él puedes subir archivos .apk, pero no leer apps del celular.'
    Aviso 'Las platform-tools son de Google (~8 MB). Al descargarlas aceptas sus términos:'
    Aviso 'https://developer.android.com/tools/releases/platform-tools'
    if (Pregunta '¿Descargarlas en tools\platform-tools?') {
        $zip = Join-Path $env:TEMP 'platform-tools-latest-windows.zip'
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri 'https://dl.google.com/android/repository/platform-tools-latest-windows.zip' -OutFile $zip -UseBasicParsing
        New-Item -ItemType Directory -Force -Path tools | Out-Null
        Expand-Archive -Path $zip -DestinationPath tools -Force
        Remove-Item $zip -Force
        $adb = (& $vpy -c "from backend.device import find_adb; print(find_adb() or '')").Trim()
    }
}
if ($adb) { Ok "adb: $adb" } else { Aviso 'Sigue sin adb: la sección "Apps de mi celular" lo indicará.' }

# ---------------------------------------------------------------- 4. Arrancar
while (Get-NetTCPConnection -LocalPort $Puerto -State Listen -ErrorAction SilentlyContinue) { $Puerto++ }
if ($SoloPreparar) { Ok "Todo listo. Puerto libre: $Puerto"; exit 0 }

$hostIp = if ($Red) { '0.0.0.0' } else { '127.0.0.1' }
$url = "http://localhost:$Puerto"
Paso "Arrancando en $url"
Write-Host '    Para detenerlo: cierra esta ventana o pulsa Ctrl + C.' -ForegroundColor Gray
if ($Red) {
    $ips = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | ForEach-Object IPAddress
    foreach ($ip in $ips) { Write-Host "    Desde otro equipo de la misma red: http://${ip}:$Puerto" -ForegroundColor Gray }
}
# abre el navegador cuando el servidor ya responde
if (-not $SinNavegador) { Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile', '-Command', `
    "for (`$i = 0; `$i -lt 60; `$i++) { try { Invoke-WebRequest '$url/api/categories' -UseBasicParsing -TimeoutSec 1 | Out-Null; break } catch { Start-Sleep -Milliseconds 500 } }; Start-Process '$url'" }
& $vpy -m uvicorn backend.main:app --host $hostIp --port $Puerto
