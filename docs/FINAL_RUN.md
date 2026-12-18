# v2 final koşusu (RTX 5090, Windows)

Dondurulmuş protokol: [PROTOCOL_V2.md](PROTOCOL_V2.md) ([#33](https://github.com/sadikbilal/bmu-proje/issues/33)). Koşu süre nedeniyle dizüstü (RTX 4060 Laptop 8 GB) yerine Windows'taki RTX 5090 makinesinde yapılır. Bu makineye Tailscale üzerinden SSH ile bağlanılır. Donanım değişikliğinin protokol açısından anlamı için PROTOCOL_V2.md'deki "Sürüm notu 1" bölümüne bakın. Analiz ve rapor dizüstünde yapılır, kayıtlar dosyayla taşınır.

winget ile kurulan araçların PATH'e girmesi için kurulumdan sonra SSH oturumunu yeniden açın. Aşağıda `<5090>` makinenin Tailscale adıdır, `<kullanıcı>` Windows kullanıcısıdır. Windows tarafındaki komutlar PowerShell içindir: SSH oturumu `cmd` ile açılırsa önce `powershell` yazın.

## 1. Dizüstünde: modelleri paketle ve gönder

`ollama pull` etiketin güncel sürümünü indirebilir. Önce 5090'da `ollama pull` denenir; ön denetim digest'leri ön denemeyle karşılaştırır. 1 Aralık 2026'da beş modelin digest'i de aynı çıktı ve paket gerekmedi. Farklı çıkan model varsa yalnız o model dosya olarak taşınır:

```bash
uv run --locked python -m scripts.pack_ollama_models --output ~/bmu-modeller.tar
scp ~/bmu-modeller.tar <kullanıcı>@<5090>:bmu-modeller.tar
```

## 2. 5090'da: tek seferlik kurulum

Gerekenler:
- Git, [uv](https://docs.astral.sh/uv/), GitHub CLI (depo özel; `gh auth login` cihaz koduyla SSH üzerinden çalışır)
- Docker Desktop
- Ollama. Ön denemede **0.40.16** kullanıldı, mümkünse aynı sürüm kurulur. Farklı sürüm koşuyu engellemez, ön denetim bunu uyarı olarak ortam kaydına yazar.

```powershell
winget install --id Git.Git -e; winget install --id astral-sh.uv -e; winget install --id GitHub.cli -e
winget install --id Ollama.Ollama -e --version 0.40.16
winget install --id Docker.DockerDesktop -e
```

Docker Desktop masaüstü uygulamasıdır. Bir kullanıcı oturumu açıkken çalışır, ayarlardan "Start Docker Desktop when you sign in" açılmalıdır.

Modelleri açın. Ollama'nın simge tepsisi uygulamasını kapatın: koşu betiği Ollama'yı `OLLAMA_CONTEXT_LENGTH=4096` ile kendisi başlatır. Ön denemedeki bağlam buydu, yeni sürümler büyük VRAM'de varsayılanı büyütür.

```powershell
New-Item -ItemType Directory -Force $HOME\.ollama\models | Out-Null
tar -xf $HOME\bmu-modeller.tar -C $HOME\.ollama\models
Stop-Process -Name "ollama app", "ollama" -ErrorAction SilentlyContinue
```

Depoyu kurun:

```powershell
gh auth login                      # GitHub.com → HTTPS → "Login with a web browser": kodu dizüstünde girin
gh repo clone sadikbilal/bmu-proje; cd bmu-proje
Copy-Item .env.example .env        # BMU_OLLAMA_MODELS beş final modelini içerir
uv sync --locked
docker compose up -d --wait db
uv run --locked --env-file .env python -m alembic upgrade head   # alembic.exe'yi Uygulama Denetimi engelleyebilir
uv run --locked --env-file .env python -m scripts.seed_questions
```

Uyku ve güncelleme koşuyu öldürür. Prizdeyken uykuyu kapatın ve Windows Update'i koşu boyunca duraklatın (Ayarlar → Windows Update → Güncellemeleri duraklat):

```powershell
powercfg /change standby-timeout-ac 0; powercfg /change hibernate-timeout-ac 0
```

SSH oturumunda Docker'ın kimlik yardımcısı çalışmaz (`error getting credentials ... Belirtilen oturum yok`). Bu durumda imajı oturum açık kullanıcının etkileşimli oturumunda bir kez çekin; örneğin `docker pull postgres:17.6-bookworm` komutunu `schtasks /create ... /it` ile oluşturulan bir görevle çalıştırın. İmaj yerelde olunca `docker compose up` SSH'tan çalışır.

Port 5432 başka bir PostgreSQL tarafından kullanılıyorsa `.env` içinde `POSTGRES_PORT=5433` yapın.

## 3. Koşuyu başlat

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\windows\start_final_run.ps1
```

`start_final_run.ps1`, `final_run.ps1`'i SSH oturumunun dışında başlatır. Windows OpenSSH oturum kapanınca oturumun süreçlerini sonlandırır, bu yöntemle bağlantı kopsa da koşu sürer. Betik sırasıyla şunları yapar:

1. Ollama yanıt vermiyorsa `OLLAMA_CONTEXT_LENGTH=4096` ile `ollama serve` başlatır.
2. Ön denetimi çalıştırır: `scripts.preflight_final --load`. Engelleyen denetimler:
   - beş modelin digest'i `experiments/results/v2-pilot.json` ile aynı;
   - `meb-yks` dosyasının SHA-256'sı depodakiyle aynı (satır sonu dönüşümüne karşı `.gitattributes`);
   - `meb-yks` veritabanında 996 soru ve aynı SHA ile yüklü;
   - her model GPU'ya tamamen yükleniyor ve bağlam 4096.

   Ortam kaydı `experiments/results/v2-final-environment.json` dosyasına yazılır. Denetim başarısızsa koşu başlamaz.
3. Koşuyu başlatır: `meb-yks`, T=0.7, 3 tekrar, 5 model, 14 940 deneme. Denemeler model sırasıyla çalışır ve her deneme ayrı commit edilir.
4. Koşu bitince deneyi `experiments/raw/v2-final.jsonl.gz` dosyasına aktarır.

İzleme (SSH ile tekrar bağlanıp):

```powershell
Get-Content experiments\results\v2-final-status.log -Encoding UTF8
Get-ChildItem experiments\results\v2-final-run-*.log | Sort-Object Name | Select-Object -Last 1 |
  Get-Content -Encoding UTF8 -Tail 5 -Wait
nvidia-smi
```

Durum günlüğü her adımı ve çıkış kodunu yazar. Ayrıntılı hata `v2-final-<adım>-*.err.log` dosyasındadır. Son satır `TAMAMLANDI: deney <id>, ...` ise koşu bitmiştir.

**Kesilirse** (elektrik, yeniden başlatma, hata) aynı başlatma komutunu tekrar çalıştırın. Betik ilk koşunun günlüğündeki deney kimliğini bulur ve `--resume` ile eksik denemeleri tamamlar. Model digest'i, küme, doğrulayıcı veya prompt sürümü değiştiyse sürdürme reddedilir. Aynı anda ikinci koşu başlatılmaz.

**Durdurmak için:**

```powershell
Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
  Where-Object CommandLine -match "scripts\.run_experiment" | ForEach-Object { Stop-Process -Id $_.ProcessId }
```

Tamamlanan denemeler kayıtlı kalır.

**Süre:** 4060'ta 18.9 saat olarak tahmin edilmişti. 5090 için ölçüm yok, ilk birkaç yüz denemenin satır başı sürelerinden kalan süre kestirilir. Ara yedek için koşu sürerken de dışa aktarma çalıştırılabilir:

```powershell
uv run --locked --env-file .env python -m scripts.transfer_experiment export <id> --output experiments/raw/v2-final-ara.jsonl.gz
```

İçe aktarma tekrar çalıştırılabilir. Sonraki tam dosya eksikleri tamamlar.

## 4. Dizüstüne getir, içe aktar, analiz et

```bash
mkdir -p experiments/raw
scp '<kullanıcı>@<5090>:bmu-proje/experiments/raw/v2-final.jsonl.gz' experiments/raw/
scp '<kullanıcı>@<5090>:bmu-proje/experiments/results/v2-final*' experiments/results/

uv run --locked --env-file .env python -m scripts.transfer_experiment import \
  experiments/raw/v2-final.jsonl.gz
uv run --locked --env-file .env python -m scripts.analyze_experiment <id> \
  --output experiments/results/v2-final-analysis.json
uv run --locked --env-file .env python -m scripts.consensus <id> \
  --output experiments/results/v2-final-consensus.json
uv run --locked python -m scripts.generate_charts --input experiments/results/v2-final.csv \
  --output-dir reports/charts/v2
```

İçe aktarmadan sonra panel (`/analysis`, sonuç sayfası) aynı deneyi gösterir. #33 kabul ölçütü gereği ekrandaki sayılar `v2-final.json` ile karşılaştırılır.
