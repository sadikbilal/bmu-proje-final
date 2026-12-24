<#
Siteyi laptoptan göstermek için: modeller ve site bu bilgisayarda çalışır, laptop yalnız
tarayıcıdan bağlanır. Adres sadece aynı Tailscale hesabındaki cihazlardan açılır; yönetici
izni ve güvenlik duvarı kuralı gerekmez.

Kullanım (proje klasöründe, PowerShell):
  pwsh -File scripts\windows\laptop_sunum.ps1 -Ac      # sunumdan önce, bu bilgisayarda
  pwsh -File scripts\windows\laptop_sunum.ps1          # durum
  pwsh -File scripts\windows\laptop_sunum.ps1 -Kapat   # sunumdan sonra
#>
param([switch]$Ac, [switch]$Kapat)

$ErrorActionPreference = "Stop"
$Kok = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$Yerel = "http://127.0.0.1:8001"
$Kapi = 8080
$UykuDakika = 15
$Tailscale = "C:\Program Files\Tailscale\tailscale.exe"
$PidDosyasi = Join-Path $env:TEMP "bmu-site.pid"

function Test-Adres([string]$Adres) {
    try { Invoke-RestMethod $Adres -TimeoutSec 5 | Out-Null; return $true } catch { return $false }
}

function Wait-Adres([string]$Adres, [int]$Saniye, [string]$Ad) {
    for ($i = 0; $i -lt $Saniye; $i++) {
        if (Test-Adres $Adres) { return }
        Start-Sleep -Seconds 1
    }
    throw "$Ad $Saniye saniyede açılmadı ($Adres)."
}

function Get-LaptopAdresi {
    $ip = @(& $Tailscale ip -4 2>$null) -match "^100\."
    if (-not $ip) { return $null }
    return "http://$($ip[0].Trim()):$Kapi/app/"
}

if ($Kapat) {
    & $Tailscale serve --tcp=$Kapi off
    if (Test-Path $PidDosyasi) {
        # Yalnız -Ac ile başlatılan site kapatılır.
        $surec = Get-CimInstance Win32_Process -Filter "ProcessId=$(Get-Content $PidDosyasi)"
        if ($surec -and $surec.CommandLine -like "*backend.main:app*") {
            taskkill /PID $surec.ProcessId /T /F | Out-Null
        }
        Remove-Item $PidDosyasi
    }
    powercfg /change standby-timeout-ac $UykuDakika
    Write-Host "Laptop bağlantısı kapatıldı; uyku $UykuDakika dakikaya döndü."
    exit
}

if ($Ac) {
    if (-not (Get-LaptopAdresi)) { throw "Tailscale bağlı değil. Tailscale uygulamasını açın." }
    if (-not (Test-Adres "http://127.0.0.1:11434/api/version")) { throw "Ollama açık değil." }
    Push-Location $Kok
    try {
        docker compose up -d --wait db
        if ($LASTEXITCODE -ne 0) { throw "Veritabanı açılmadı. Docker Desktop açık mı?" }
        if (-not (Test-Adres "$Yerel/health")) {
            $log = Join-Path $env:TEMP "bmu-site.log"
            $site = Start-Process uv -PassThru -WindowStyle Hidden -WorkingDirectory $Kok `
                -RedirectStandardError $log -RedirectStandardOutput "$log.out" `
                -ArgumentList "run --locked --env-file .env python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001"
            Set-Content $PidDosyasi $site.Id
            Wait-Adres "$Yerel/health" 40 "Site"
        }
    } finally { Pop-Location }
    # Fişe takılıyken uyku kapanır; ekran kapanabilir.
    powercfg /change standby-timeout-ac 0
    & $Tailscale serve --bg --tcp=$Kapi tcp://127.0.0.1:8001 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Tailscale adresi açılamadı." }
}

$adres = Get-LaptopAdresi
$sunulan = (& $Tailscale serve status 2>$null | Out-String) -match ":$Kapi"
Write-Host "Site (bu bilgisayar) : $(if (Test-Adres "$Yerel/health") { 'çalışıyor' } else { 'kapalı' })"
Write-Host "Veritabanı           : $(if (Test-Adres "$Yerel/experiments") { 'çalışıyor' } else { 'kapalı' })"
Write-Host "Ollama               : $(if (Test-Adres 'http://127.0.0.1:11434/api/version') { 'çalışıyor' } else { 'kapalı' })"
Write-Host "Laptop bağlantısı    : $(if ($sunulan) { 'açık' } else { 'kapalı' })"
if ($adres -and $sunulan) { Write-Host "Laptopta açılacak adres: $adres" }
