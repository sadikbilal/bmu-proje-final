<#
.SYNOPSIS
v2 final koşusu (Windows): Ollama, ön denetim, koşu veya sürdürme, dışa aktarma.

.DESCRIPTION
Doğrudan değil, start_final_run.ps1 ile başlatılır; böylece SSH oturumu kapansa da sürer.
Önceki koşunun deney kimliği günlükte varsa kaldığı yerden sürdürür; tekrar başlatmak güvenlidir.
Durum: experiments\results\v2-final-status.log, model çıktısı: v2-final-run-*.log
#>
param(
    [Parameter(Mandatory = $true)] [string] $Uv,
    [Parameter(Mandatory = $true)] [string] $Ollama,
    [Parameter(Mandatory = $true)] [string] $ModelsDir
)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $Root
$Results = Join-Path $Root "experiments\results"
New-Item -ItemType Directory -Force $Results | Out-Null
$Status = Join-Path $Results "v2-final-status.log"
$Models = "qwen2.5:7b", "llama3.1:8b", "qwen3:8b", "gemma3:4b", "mistral:7b"
$Outputs = "--output", "experiments/results/v2-final.json", "--csv", "experiments/results/v2-final.csv"

# Python Türkçe çıktıyı UTF-8 yazar ve satırları bekletmez (günlük canlı izlenir).
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUNBUFFERED = "1"
$env:OLLAMA_CONTEXT_LENGTH = "4096"
$env:OLLAMA_MODELS = $ModelsDir

function Write-Status([string] $Message) {
    $line = "[{0}] {1}`r`n" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    [IO.File]::AppendAllText($Status, $line, (New-Object Text.UTF8Encoding $false))
}

function Invoke-Step([string] $Name, [string[]] $Arguments) {
    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $out = Join-Path $Results "v2-final-$Name-$stamp.log"
    $err = Join-Path $Results "v2-final-$Name-$stamp.err.log"
    Write-Status "$Name başladı → $out"
    $process = Start-Process -FilePath $Uv -ArgumentList (@("run", "--locked", "--env-file", ".env") + $Arguments) `
        -NoNewWindow -Wait -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
    Write-Status "$Name bitti, çıkış kodu $($process.ExitCode)"
    return $process.ExitCode
}

function Test-Ollama {
    try {
        Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/version" -TimeoutSec 3 | Out-Null
        return $true
    } catch {
        return $false
    }
}

# Koşu kimliği ilk çalıştırmanın günlüğündeki "Deney <id>: N deneme planlandı." satırından okunur.
function Find-ExperimentId {
    $logs = Get-ChildItem -Path $Results -Filter "v2-final-run-*.log" -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -notlike "*.err.log" } | Sort-Object Name
    foreach ($log in $logs) {
        $match = Select-String -Path $log.FullName -Pattern "Deney ([0-9a-f-]{36}): \d+ deneme planland" -Encoding UTF8 |
            Select-Object -First 1
        if ($match) { return $match.Matches[0].Groups[1].Value }
    }
    return $null
}

try {
    if (-not (Test-Ollama)) {
        Write-Status "Ollama çalışmıyor; OLLAMA_CONTEXT_LENGTH=4096 ile başlatılıyor."
        Start-Process -FilePath $Ollama -ArgumentList "serve" -NoNewWindow `
            -RedirectStandardOutput (Join-Path $Results "ollama.log") `
            -RedirectStandardError (Join-Path $Results "ollama.err.log") | Out-Null
        for ($i = 0; $i -lt 30 -and -not (Test-Ollama); $i++) { Start-Sleep -Seconds 2 }
        if (-not (Test-Ollama)) { throw "Ollama 60 sn içinde yanıt vermedi (ollama.err.log)." }
    }

    $code = Invoke-Step "preflight" @("python", "-m", "scripts.preflight_final", "--load",
        "--output", "experiments/results/v2-final-environment.json")
    if ($code -ne 0) { throw "Ön denetim başarısız; preflight günlüğüne bakın. Koşu başlatılmadı." }

    $experimentId = Find-ExperimentId
    if ($experimentId) {
        Write-Status "Deney $experimentId sürdürülüyor."
        $runArgs = @("python", "-m", "scripts.run_experiment", "--resume", $experimentId) + $Outputs
    } else {
        Write-Status "Yeni deney başlıyor."
        $runArgs = @("python", "-m", "scripts.run_experiment", "--dataset", "meb-yks",
            "--temperature", "0.7", "--repeats", "3", "--models") + $Models + $Outputs
    }
    $code = Invoke-Step "run" $runArgs
    $experimentId = Find-ExperimentId
    if ($code -ne 0) { throw "Koşu $code koduyla durdu; start_final_run.ps1 ile sürdürün." }

    $code = Invoke-Step "export" @("python", "-m", "scripts.transfer_experiment", "export",
        $experimentId, "--output", "experiments/raw/v2-final.jsonl.gz")
    if ($code -ne 0) { throw "Dışa aktarma başarısız." }
    Write-Status "TAMAMLANDI: deney $experimentId, experiments\raw\v2-final.jsonl.gz"
} catch {
    Write-Status "HATA: $($_.Exception.Message)"
    exit 1
}
