<#
Bu bilgisayarı sunum için model sunucusu yapar: laptoptaki uygulama, Ollama'ya Tailscale
üzerinden bağlanır. Ollama yalnız Tailscale adreslerinden (100.64.0.0/10) gelen bağlantıları
kabul eder; Wi-Fi/yerel ağdan erişilemez.

Kullanım (proje klasöründe, PowerShell):
  pwsh -File scripts\windows\sunum_sunucusu.ps1 -KuralKur   # bir kez; yönetici onayı ister
  pwsh -File scripts\windows\sunum_sunucusu.ps1 -Ac         # sunum öncesi
  pwsh -File scripts\windows\sunum_sunucusu.ps1 -Durum      # kontrol
  pwsh -File scripts\windows\sunum_sunucusu.ps1 -Kapat      # sunum sonrası

Laptoptaki .env:  BMU_OLLAMA_URL=http://<bu bilgisayarın Tailscale IP'si>:11434
#>
param(
    [switch]$KuralKur,
    [switch]$KuralSil,
    [switch]$Ac,
    [switch]$Kapat,
    [switch]$Durum,
    [string]$IsinacakModel = "gpt-oss:latest"
)

$ErrorActionPreference = "Stop"
$Ollama = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
$KuralAdi = "BMU Ollama (yalnız Tailscale)"
$EngelAdi = "BMU Ollama (Tailscale dışı engel)"
$Tailnet = "100.64.0.0/10"
$TailnetDisi = @("0.0.0.0-100.63.255.255", "100.128.0.0-255.255.255.255")
$UykuDakika = 15

function Get-TailscaleIp {
    $ts = Get-Command tailscale -ErrorAction SilentlyContinue
    if (-not $ts) { return $null }
    $ip = (& tailscale ip -4 2>$null | Select-Object -First 1)
    if ($ip) { return $ip.Trim() }
    return $null
}

function Test-Yonetici {
    $kimlik = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$kimlik).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Stop-Ollama {
    Get-Process "ollama app", "ollama" -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep -Seconds 2
}

function Start-OllamaSunucu([string]$Adres) {
    $env:OLLAMA_HOST = $Adres
    $env:OLLAMA_FLASH_ATTENTION = "1"
    $env:OLLAMA_KV_CACHE_TYPE = "q8_0"
    $env:OLLAMA_NUM_PARALLEL = "4"
    $env:OLLAMA_KEEP_ALIVE = "60m"
    $log = Join-Path $env:TEMP "bmu-ollama-sunum.log"
    Start-Process -FilePath $Ollama -ArgumentList "serve" -WindowStyle Hidden `
        -RedirectStandardError $log -RedirectStandardOutput "$log.out"
    for ($i = 0; $i -lt 30; $i++) {
        try {
            Invoke-RestMethod "http://127.0.0.1:11434/api/version" -TimeoutSec 2 | Out-Null
            return
        } catch { Start-Sleep -Seconds 1 }
    }
    throw "Ollama 30 sn içinde yanıt vermedi (log: $log)."
}

if ($KuralKur -or $KuralSil) {
    if (-not (Test-Yonetici)) {
        $arg = if ($KuralKur) { "-KuralKur" } else { "-KuralSil" }
        Start-Process pwsh -Verb RunAs -Wait -ArgumentList @(
            "-NoProfile", "-File", "`"$PSCommandPath`"", $arg)
        exit
    }
    Get-NetFirewallRule -DisplayName $KuralAdi, $EngelAdi -ErrorAction SilentlyContinue |
        Remove-NetFirewallRule
    if ($KuralKur) {
        # İzin: yalnız Tailscale adresleri. Engel: diğer her adres (engel kuralı, ollama.exe
        # için ileride oluşabilecek genel izinlerden önce gelir). Yerel 127.0.0.1 etkilenmez.
        New-NetFirewallRule -DisplayName $KuralAdi -Direction Inbound -Action Allow `
            -Program $Ollama -Protocol TCP -LocalPort 11434 -RemoteAddress $Tailnet `
            -Profile Any | Out-Null
        New-NetFirewallRule -DisplayName $EngelAdi -Direction Inbound -Action Block `
            -Program $Ollama -Protocol TCP -LocalPort 11434 -RemoteAddress $TailnetDisi `
            -Profile Any | Out-Null
        Write-Host "Güvenlik duvarı kuralları kuruldu."
    } else {
        Write-Host "Güvenlik duvarı kuralları silindi."
    }
    Start-Sleep -Seconds 2
    exit
}

if ($Ac) {
    if (-not (Get-NetFirewallRule -DisplayName $KuralAdi -ErrorAction SilentlyContinue)) {
        Write-Warning "Güvenlik duvarı kuralı yok; önce -KuralKur çalıştırın."
    }
    # Fişe takılıyken uyku ve hazırda bekletme kapalı; ekran kapanabilir.
    powercfg /change standby-timeout-ac 0
    powercfg /change hibernate-timeout-ac 0
    Stop-Ollama
    Start-OllamaSunucu "0.0.0.0:11434"
    Write-Host "Ollama tüm arayüzlerde dinliyor; güvenlik duvarı yalnız Tailscale'e izin verir."
    Write-Host "$IsinacakModel belleğe yükleniyor..."
    $govde = @{ model = $IsinacakModel; prompt = "1+1=?"; stream = $false
                options = @{ num_predict = 8 } } | ConvertTo-Json
    $t = Measure-Command {
        Invoke-RestMethod "http://127.0.0.1:11434/api/generate" -Method Post `
            -Body $govde -ContentType "application/json" -TimeoutSec 300 | Out-Null
    }
    Write-Host ("Model hazır ({0:N0} sn)." -f $t.TotalSeconds)
    $ip = Get-TailscaleIp
    if ($ip) {
        Write-Host ""
        Write-Host "Laptoptaki .env satırı:"
        Write-Host "  BMU_OLLAMA_URL=http://${ip}:11434"
        Write-Host "Laptoptan deneme:  curl http://${ip}:11434/api/version"
    } else {
        Write-Warning "Tailscale bağlı değil; 'tailscale up' ile giriş yapın."
    }
    exit
}

if ($Kapat) {
    Stop-Ollama
    powercfg /change standby-timeout-ac $UykuDakika
    Write-Host "Ollama durduruldu; uyku $UykuDakika dk'ya döndü."
    Write-Host "Yerel kullanım için Ollama uygulamasını yeniden açabilirsiniz."
    exit
}

# -Durum (varsayılan)
$ip = Get-TailscaleIp
Write-Host "Tailscale IP : $(if ($ip) { $ip } else { 'bağlı değil' })"
$dinleyen = Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue |
    Select-Object -ExpandProperty LocalAddress -Unique
Write-Host "Ollama       : $(if ($dinleyen) { $dinleyen -join ', ' } else { 'çalışmıyor' })"
$kural = Get-NetFirewallRule -DisplayName $KuralAdi, $EngelAdi -ErrorAction SilentlyContinue
Write-Host "Kurallar     : $(if ($kural) { ($kural | ForEach-Object DisplayName) -join '; ' } else { 'yok' })"
try {
    $ps = Invoke-RestMethod "http://127.0.0.1:11434/api/ps" -TimeoutSec 3
    $yuklu = ($ps.models | ForEach-Object { $_.name }) -join ", "
    Write-Host "Yüklü model  : $(if ($yuklu) { $yuklu } else { '-' })"
} catch { }
$uyku = (powercfg /query SCHEME_CURRENT SUB_SLEEP STANDBYIDLE |
    Select-String "Current AC").ToString().Split(":")[-1].Trim()
Write-Host "Uyku (AC)    : $([Convert]::ToInt32($uyku, 16) / 60) dk (0 = kapalı)"
