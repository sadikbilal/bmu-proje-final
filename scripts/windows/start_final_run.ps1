<#
.SYNOPSIS
final_run.ps1'i SSH oturumundan bağımsız başlatır (Windows).

.DESCRIPTION
Windows OpenSSH, oturum kapanınca oturumdaki tüm süreçleri sonlandırır. Win32_Process.Create
ile başlatılan süreç oturumun dışında kalır; bağlantı kopsa da koşu sürer. Aynı anda ikinci
koşu başlatılmaz. Önceki koşu yarıda kaldıysa aynı komut kaldığı yerden sürdürür.

  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\start_final_run.ps1
#>
param(
    [string] $ModelsDir = (Join-Path $env:USERPROFILE ".ollama\models")
)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path

$running = Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe' OR Name = 'python.exe'" |
    Where-Object { $_.CommandLine -match "\\final_run\.ps1|scripts\.run_experiment" }
if ($running) {
    $ids = ($running | ForEach-Object { $_.ProcessId }) -join ", "
    throw "Koşu zaten çalışıyor (PID $ids). Durdurmak için: Stop-Process -Id <PID>"
}

$uv = (Get-Command uv -ErrorAction Stop).Source
$ollama = (Get-Command ollama -ErrorAction Stop).Source
$script = Join-Path $PSScriptRoot "final_run.ps1"
$command = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{0}" -Uv "{1}" -Ollama "{2}" -ModelsDir "{3}"' -f `
    $script, $uv, $ollama, $ModelsDir
$result = Invoke-CimMethod -ClassName Win32_Process -MethodName Create `
    -Arguments @{ CommandLine = $command; CurrentDirectory = $Root }
if ($result.ReturnValue -ne 0) { throw "Başlatılamadı (Win32_Process.Create = $($result.ReturnValue))." }

Write-Output "Başladı (PID $($result.ProcessId)). SSH bağlantısını kapatabilirsiniz."
Write-Output "Durum : Get-Content experiments\results\v2-final-status.log -Encoding UTF8"
Write-Output "Canlı : Get-ChildItem experiments\results\v2-final-run-*.log | Sort-Object Name | Select-Object -Last 1 | Get-Content -Encoding UTF8 -Tail 5 -Wait"
