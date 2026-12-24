# LLM ile Matematik Sorusu Çözme ve Cevap Doğrulama Sistemi — Kurulum ve çalıştırma

## Görev

Aşağıdaki teslim sürümünü yeni bir klasöre indir veya teslim edilen arşivden çıkar. Gerekli
yazılımların sürümlerini kontrol et. Bağımlılıkları projeye özel bir ortamda kur, uygulamayı
başlat ve PDF kullanım kılavuzundaki örneği doğrula.

Eksik bir bilgi varsa sor. Mevcut dosyaların üzerine yazmadan, sistem ayarlarını değiştirmeden
veya yönetici izni gerektiren bir işlem yapmadan önce onay iste. Bir adım başarısız olursa
hatayı gizli bilgileri çıkartarak bildir.

Ek kurallar:

- Adımları sırayla uygula. Her adımın **Kontrol** satırı sağlanmadan sonraki adıma geçme;
  sağlanmıyorsa en alttaki "Sorun giderme" tablosuna bak.
- Var olan bir `.env` dosyasına dokunma.
- Dil modelleri büyüktür (5–22 GB). Model indirmeden önce 1. bölümdeki donanım düzeyini belirle,
  yalnız o düzeyin modellerini indir ve indirmeden önce toplam boyutu kullanıcıya söyle.
- Sonunda en alttaki "Kurulum raporu" biçiminde kısa bir rapor yaz.

## 1. Proje ve çalışma ortamı

- **Projenin amacı** — Türkçe YKS tarzı matematik sorularını yerel (açık kaynak) dil
  modelleriyle adım adım çözdürmek ve son cevabı modelden bağımsız bir SymPy doğrulayıcısıyla
  denetlemek. En iyi yöntem olan **Akıllı Çözücü (v3)**, 294 soruluk test kümesinde %97.6
  doğruluğa ulaştı.
- **Teslim sürümü** — Herkese açık depo: <https://github.com/sadikbilal/bmu-proje-final>
  (`main` dalı). E-postayla gönderilen arşiv: `bmu-proje-final.zip`. Arşivin içeriği depoyla
  aynıdır.
- **İşletim sistemi ve terminal** — Windows 11 Pro, PowerShell 7 üzerinde denendi. Komutlar
  macOS/Linux'ta da çalışır; farklı olanlar ayrıca yazıldı.
- **Gereksinimler**

  | Araç | Denenen sürüm | Neden | Kurulum |
  |---|---|---|---|
  | Git | 2.56 | Depoyu indirmek (arşiv kullanılıyorsa gerekmez) | <https://git-scm.com/downloads> |
  | uv | 0.13.13 | Python 3.12'yi ve bağımlılıkları (`uv.lock`) kurar; ayrıca Python kurmak gerekmez | Windows: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` · macOS/Linux: `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
  | Docker Desktop (Compose v2) | Docker 29.10, Compose 5.8 | PostgreSQL 17 veritabanı | <https://docs.docker.com/get-docker/> |
  | Ollama | 0.40.21 | Dil modellerini yerelde çalıştırır (düzey A'da gerekmez) | <https://ollama.com/download> |

  Python bağımlılıkları `pyproject.toml` ve `uv.lock` dosyalarındadır (FastAPI, SymPy,
  SQLAlchemy, Alembic, Streamlit vb.); `uv sync` bunları projeye özel `.venv` klasörüne kurar.

- **Donanım düzeyleri** — Hangi özelliklerin çalışacağı ekran kartına bağlıdır. NVIDIA kartta
  bellek miktarını `nvidia-smi` gösterir.

  | Düzey | Donanım | Çalışan özellikler | Model indirme |
  |---|---|---|---|
  | **A** | GPU yok veya < 8 GB | Soru gezgini, kayıtlı deney sonuçları (14 940 deneme), kalite raporu, API, komut satırı demosu | yok |
  | **B** | ≥ 8 GB VRAM | A + `qwen3:8b` ile tek model çözüm | ~5 GB |
  | **C** | ≥ 16 GB VRAM | A + B + Akıllı Çözücü 1. aşama (`gpt-oss:20b`) | ~13 GB |
  | **D** | ≥ 16 GB VRAM ve ≥ 48 GB RAM | Akıllı Çözücü'nün tamamı (C + `qwen3.6:35b-a3b`) | C + ~22 GB |
  | **D+** | D ile aynı | D + fotoğraflı sorular (`qwen3.6-gorsel:35b`, isteğe bağlı) | D + ~23 GB |

  Proje RTX 5070 Ti 16 GB, 64 GB RAM ile düzey D'de geliştirildi ve denendi.

- **Ek dosyalar** — Soru kümeleri (`data/`), deney kayıtları (`experiments/`) ve raporlar
  (`reports/`) depoda bulunur; ayrıca indirilecek veri yoktur. Dil modelleri 3. bölümde
  Ollama ile indirilir.

## 2. İndirme ve kurulum

Komutları PowerShell'de, proje klasöründe çalıştırın.

```powershell
# 2.1 Projeyi indir (arşiv gönderildiyse bunun yerine bmu-proje-final.zip'i açıp klasörüne girin)
git clone https://github.com/sadikbilal/bmu-proje-final.git
cd bmu-proje-final

# 2.2 Araç sürümlerini kontrol et
uv --version
docker compose version
ollama --version          # düzey A'da gerekmez

# 2.3 Python 3.12 ortamını ve bağımlılıkları kur (.venv klasörü oluşur)
uv sync --locked

# 2.4 Ortam dosyasını oluştur (varsa dokunma)
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# macOS/Linux: cp -n .env.example .env
```

**Kontrol:** `uv run --locked python -c "import backend.main"` hata vermeden bitiyor.

`.env` dosyası yalnız yerel ayarları içerir. Varsayılan değerler yeterlidir. Yalnız 5432 portu
başka bir PostgreSQL tarafından kullanılıyorsa `POSTGRES_PORT=5433` yapın. Dosyada gerçek bir
parola veya API anahtarı yoktur; veritabanı parolası yalnız yerel Docker konteyneri içindir.

```powershell
# 2.5 Birim testleri (Docker ve model gerekmez)
uv run --locked python -m pytest -q

# 2.6 Veritabanını başlat, tabloları oluştur, soru kümelerini yükle
#     (Docker Desktop açık olmalı; ilk çalıştırmada PostgreSQL imajı indirilir, ~150 MB)
docker compose up -d --wait db
uv run --locked --env-file .env python -m alembic upgrade head
uv run --locked --env-file .env python -m scripts.seed_questions

# 2.7 Kayıtlı v2 final deneyini (5 model × 996 soru × 3 tekrar) panele aktar (~1 dk)
uv run --locked --env-file .env python -m scripts.transfer_experiment import experiments/raw/v2-final.jsonl.gz
```

**Kontrol:**

- Testlerin sonuç satırında `failed` yok; denenen makinede `399 passed, 33 skipped` çıktı
  (`skipped` olağandır: veritabanı testleri ayrıca etkinleştirilir).
- `seed_questions` çıktısında `meb-yks: 996 soru PostgreSQL'de hazır.` satırı var.
- Son komut `14940 deneme okundu, 14940 eklendi` yazıyor (ikinci çalıştırmada
  `0 eklendi, 14940 zaten kayıtlıydı`).
- `docker compose ps` çıktısında `db` hizmeti `healthy`.

## 3. Çalıştırma

İki servis vardır. Veritabanı 2.6'da başlatıldı ve arka planda çalışıyor. Ollama yalnız
düzey B, C ve D için gerekir.

**Terminal 1 — Ollama ve modeller (düzey B/C/D).** Ollama uygulaması zaten açıksa
`ollama serve` gerekmez.

```powershell
ollama serve                      # açık kalsın; uygulama açıksa atlayın

# Yeni bir terminalde, yalnız seçilen düzeyin modelleri:
ollama pull qwen3:8b              # düzey B (~5 GB)
ollama pull gpt-oss:20b           # düzey C ve D (~13 GB)
ollama cp gpt-oss:20b gpt-oss:latest
ollama pull hf.co/unsloth/Qwen3.6-35B-A3B-GGUF:UD-Q4_K_M    # yalnız düzey D (~22 GB)
ollama cp hf.co/unsloth/Qwen3.6-35B-A3B-GGUF:UD-Q4_K_M qwen3.6:35b-a3b
```

Akıllı Çözücü modelleri `gpt-oss:latest` ve `qwen3.6:35b-a3b` adlarıyla çağırır; `ollama cp`
satırları bu yüzden gereklidir. Düzey C'de ikinci aşama modeli yoksa sistem birinci aşamanın
çoğunluk cevabını "güven: düşük" olarak döndürür.

**Fotoğraflı sorular (düzey D+, isteğe bağlı).** Görsel model, güçlü modelin dosyası ile aynı
modelin görme parçasından (`mmproj-F16.gguf`, ~0,9 GB) oluşturulur. İki dosyayı
<https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF> adresinden `scripts/ollama/` klasörüne
indirin (`Qwen3.6-35B-A3B-UD-Q4_K_M.gguf` ve `mmproj-F16.gguf`), sonra:

```powershell
cd scripts/ollama
ollama create qwen3.6-gorsel:35b -f qwen3.6-gorsel.Modelfile
cd ../..
```

`.env` içindeki model listesi, **Küçük modellerle kıyasla** seçildiğinde gösterilen modelleri
belirler. Kurulu modellerle aynı olmalıdır, örneğin düzey C için:

```
BMU_OLLAMA_MODELS=gpt-oss:latest,qwen3:8b
```

**Terminal 2 — API ve web arayüzü (tüm düzeyler).** Bu terminal açık kalmalıdır.

```powershell
uv run --locked --env-file .env python -m uvicorn backend.main:app --host 127.0.0.1 --port 8001
```

**Kontrol:** <http://127.0.0.1:8001/health> adresi `{"status":"ok"}` döndürüyor.

Açılacak adresler:

| Adres | İlk ekranda görülen |
|---|---|
| <http://127.0.0.1:8001/app/> | "Bir soru, üç bağımsız çözüm, tek cevap." başlığı, soru kutusu, **Fotoğraf yükle**, **Soru havuzu**, **Rastgele** ve **Çöz** düğmeleri; üstte Soru çöz, Sonuçlar, Deneyler ve Doğrulama sekmeleri |
| <http://127.0.0.1:8001/docs> | API belgeleri (Swagger); uç noktalar tarayıcıdan denenebilir |

İsteğe bağlı analiz paneli (Streamlit), üçüncü bir terminalde:

```powershell
uv run --locked --env-file .env python -m streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

## 4. Yazılı kullanım kılavuzundaki örneği doğrulama

- **Kılavuz** — `teslim/BMU_Kullanim_Kilavuzu.pdf`; "Senaryo 1: Havuzdan bir soruyu Akıllı
  Çözücü ile çözme" ve "Senaryo 5: Kayıtlı deneyleri inceleme".
- **Örnek girdi** — `meb-yks` kümesindeki `MEB-26T13-14` sorusu (`data/meb-yks/v1.0.0.json`):
  *Hüsnü Bey 2025'ten A yıl önceki doğum gününde "19AB yılında doğdum, BA yaşındayım."
  demiştir. Buna göre 2025 yılında Hüsnü Bey kaç yaşındadır?* Cevap anahtarı: `78`.
- **İşlem (düzey C/D)**
  1. <http://127.0.0.1:8001/app/> adresini açın.
  2. **Soru havuzu** düğmesine basın.
  3. Arama kutusuna `MEB-26T13-14` yazın ve listede çıkan soruya tıklayın.
  4. **Çöz** düğmesine basın ve 15–60 saniye bekleyin (modelin ilk
     yüklenmesi ek 10–30 sn sürebilir).
- **Beklenen çıktı (düzey C/D)** — Üç çözümün her birinde ve sağdaki büyük cevapta
  **78**; altında **✓ Doğru cevap**, "Üç bağımsız çözüm aynı cevabı verdi" açıklaması, toplam
  süre ve **Çözüm adımları**. Model çıktısı rastgele örneklendiği için ifadeler ve süreler değişebilir; son cevap
  `78` olmalıdır.
- **İşlem ve beklenen çıktı (tüm düzeyler, düzey A dahil)**
  1. Üstteki **Deneyler** sekmesine geçin ve listeden "MEB denemeleri, 5 model, 996 soru × 3"
     deneyini seçin (14.940 deneme).
  2. Model tablosunda `qwen3:8b` doğruluğu **%31.8**, `qwen2.5:7b` **%13.6**, `gemma3:4b`
     **%12.3**, `llama3.1:8b` **%3.9**, `mistral:7b` **%0.7** görünür
     (`reports/v2_final.md` ile aynı).
  3. Komut satırında, model gerektirmeyen doğrulama demosu:

     ```powershell
     uv run --locked python -m scripts.demo_provider --scenario correct
     ```

     Çıktıdaki `"verification"` bölümünde `"status": "correct"` ve `"reason": "exact_match"`
     bulunur (`3/4 + 5/6` sorusu, model cevabı `19/12`).
  4. Kayıtlı Akıllı Çözücü sonuçlarını model çalıştırmadan yeniden hesaplama:

     ```powershell
     uv run --locked python -m scripts.evaluate_v3 report
     ```

     Bootstrap hesabı birkaç dakika sürebilir. Çıktının ilk satırı
     `v3 kademe  %97.6 [95.9, 99.3]` olur (287/294 soru doğru).

Gerçek çıktıyı beklenen sonuçla karşılaştır. Uygulamanın nerede çalıştığını ve hangi adımları
doğruladığını kısaca bildir. Elle yapılması gereken bir işlem varsa (ör. Docker Desktop'ı
açmak, tarayıcıda düğmeye basmak) bunu kullanıcıya açıkla.

## 5. Durdurma

Veri kaybı olmadan durdurmak için:

1. API'nin çalıştığı terminalde `Ctrl+C` (Streamlit açıldıysa onun terminalinde de).
2. Veritabanını durdurun; kayıtlar Docker biriminde (volume) kalır ve bir sonraki
   `docker compose up -d --wait db` ile geri gelir:

   ```powershell
   docker compose stop db
   ```

3. Ollama'yı `ollama serve` ile başlattıysanız o terminalde `Ctrl+C`; Ollama uygulaması
   kullanılıyorsa sistem tepsisindeki simgeden **Quit Ollama**.

Her şeyi tamamen kaldırmak isterseniz (kayıtlar da silinir): `docker compose down -v`, ardından
proje klasörünü silin. İndirilen modeller `ollama rm <model>` ile kaldırılır.

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| `docker compose` bağlanamıyor (`dockerDesktopLinuxEngine` bulunamadı) | Docker Desktop'ı açın, durum "running" olana kadar bekleyin ve komutu tekrarlayın. |
| `port is already allocated` (5432) | `.env` içinde `POSTGRES_PORT=5433` yapıp 2.6'yı tekrarlayın. |
| 8001 portu dolu | Komutta `--port 8002` kullanın ve adresleri buna göre açın. |
| `uv trampoline failed to canonicalize script path` veya `alembic.exe` / `uvicorn.exe` engellendi | Komutu yönergedeki gibi `python -m alembic`, `python -m uvicorn` biçiminde çalıştırın. |
| `transfer_experiment`: "bu veritabanında yok ya da farklı" | Önce `scripts.seed_questions` çalıştırın. |
| Kıyaslamada model listesi boş ya da çözüm "model not found" | `ollama list` kurulu adları gösteriyor mu, `.env` içindeki `BMU_OLLAMA_MODELS` bu adlarla aynı mı? `ollama cp` adımlarını kontrol edin ve API'yi yeniden başlatın. |
| Akıllı Çözücü çok yavaş | Model GPU'ya sığmıyor olabilir: `ollama ps` çıktısındaki CPU/GPU oranına bakın, bir alt düzeye geçin. Düzey D'de ikinci aşama 16 GB kartta kısmen CPU'da çalışır ve 2–5 dk sürebilir. |

## Kurulum raporu (biçim)

```
Proje klasörü: ...
Araçlar: uv <sürüm>, Docker <sürüm>, Ollama <sürüm veya yok>
Testler: <geçen> geçti, <atlanan> atlandı, <hata> hata
Veritabanı: hazır (996 meb-yks sorusu, 14940 deneme içe aktarıldı) / sorun: ...
Donanım düzeyi: A/B/C/D/D+ (kurulan modeller: ...)
Adresler: http://127.0.0.1:8001/app/ (açıldı / açılmadı)
Kılavuz örneği: MEB-26T13-14 → cevap ..., açıklama ... / Deneyler qwen3:8b %...
Sorunlar ve yapılanlar: ...
```
