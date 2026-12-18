# Kurulum ve çalıştırma yönergesi

Bu dosya, **BMU Proje: LLM ile matematik sorusu çözme ve cevap doğrulama sistemi**ni yeni bir
bilgisayarda sıfırdan kurmak, çalıştırmak ve doğrulamak için yazılmıştır. İki şekilde
kullanılabilir:

- **Kodlama asistanına verilecek görev olarak:** Bu dosyanın tamamını asistana verin ve
  "Bu yönergeyi uygula" deyin. Asistan adımları sırayla uygular, her adımın sonunda
  belirtilen kontrolü yapar ve sonunda bir kurulum raporu yazar.
- **Elle:** Adımları sırayla bir terminalde uygulayın.

---

## Görev (asistan için)

Sen bu bilgisayarda projeyi kuracak bir yardımcısın. Aşağıdaki kurallara uy:

1. Adımları sırayla uygula. Her adımın **Kontrol** satırındaki koşul sağlanmadan sonraki
   adıma geçme; sağlanmıyorsa "Sorun giderme" bölümüne bak, çözemezsen durup kullanıcıya
   ne gördüğünü olduğu gibi bildir.
2. Kullanıcının sisteminde var olan dosyaları silme veya üzerine yazma. Var olan bir `.env`
   dosyasına dokunma.
3. Bir şeyi kurmadan önce kurulu olup olmadığına bak (ör. `uv --version`). Yönetici yetkisi
   gerektiren kurulumlar için kullanıcıdan onay iste.
4. Model indirmeleri büyüktür (1–21 GB). Donanım adımında seçilen düzeyin dışındaki modelleri
   indirme ve indirmeden önce boyutunu kullanıcıya söyle.
5. Sonunda "Kurulum raporu" bölümündeki biçimde kısa bir rapor yaz: hangi adımlar tamam, hangi
   düzey kuruldu, test sonucu, açılan adresler, karşılaşılan sorunlar.

---

## 0. Projeyi edinme

Proje kaynak kodu iki yoldan biriyle gelir:

- **Depo erişimi verildiyse:**
  ```bash
  git clone https://github.com/sadikbilal/bmu-proje-final.git
  cd bmu-proje-final
  ```
- **Zip dosyası teslim edildiyse:** Zip'i bir klasöre açın ve terminalde o klasöre girin
  (içinde `pyproject.toml` ve `README.md` bulunan klasör).

**Kontrol:** Bulunduğunuz klasörde `pyproject.toml`, `backend/`, `web/` ve `data/` var.

## 1. Gerekli araçlar

| Araç | Neden | Kurulum |
|---|---|---|
| **uv** (Python paket yöneticisi) | Python 3.12'yi ve bağımlılıkları kendisi kurar | Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` · macOS/Linux: `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| **Docker Desktop** (veya Docker Engine + Compose v2) | Soru kümeleri ve sonuçlar PostgreSQL'de durur | https://docs.docker.com/get-docker/ |
| **Ollama** (isteğe bağlı) | Modelleri yerelde çalıştırır; yalnız canlı çözüm için gerekir | https://ollama.com/download |

Python'u ayrıca kurmanız gerekmez; `uv` doğru sürümü (3.12) indirir.

**Kontrol:** `uv --version` ve `docker compose version` sürüm yazdırıyor. Docker Desktop
açık (Windows/macOS'ta uygulama çalışıyor olmalı).

## 2. Bağımlılıklar ve ortam dosyası

```bash
uv sync --locked
```

`.env` dosyası yoksa şablondan oluşturun (varsa dokunmayın):

- macOS/Linux: `cp -n .env.example .env`
- Windows (PowerShell): `if (-not (Test-Path .env)) { Copy-Item .env.example .env }`

`.env` içinde şu satırları kontrol edin:

```
BMU_API_URL=http://127.0.0.1:8001
POSTGRES_PORT=5432
```

5432 portu bilgisayarda başka bir PostgreSQL tarafından kullanılıyorsa `POSTGRES_PORT=5433`
yapın.

**Kontrol:** `uv run --locked python -c "import backend.main"` hata vermeden bitiyor.

## 3. Testler

```bash
uv run --locked python -m pytest -q
```

**Kontrol:** Sonuç satırında `failed` yok. (`skipped` olağandır: veritabanı testleri ayrı
çalıştırılır. Windows'ta `test_parser_rejects_invalid_responses` için 2 `error` görülebilir;
bu, çok uzun test adlarının Windows yol sınırına takılmasıdır, uygulamayı etkilemez.)

## 4. Veritabanı

```bash
docker compose up -d --wait db
uv run --locked --env-file .env python -m alembic upgrade head
uv run --locked --env-file .env python -m scripts.seed_questions
```

**Kontrol:** Son komut soru kümelerinin yüklendiğini yazıyor; `docker compose ps` çıktısında
`db` hizmeti `healthy`.

## 5. Donanıma göre model düzeyi

Önce donanımı belirleyin: NVIDIA ekran kartı varsa `nvidia-smi` komutu ekran belleğini (VRAM)
gösterir. Mac'te birleşik bellek miktarına bakın.

| Düzey | Donanım | Ne çalışır | İndirme |
|---|---|---|---|
| **A** | GPU yok / zayıf | Sahte (deterministik) sağlayıcı, kayıtlı deney sonuçları ve panel | yok |
| **B** | ≥ 8 GB VRAM | `qwen3:8b` ile canlı çözüm | ~5 GB |
| **C** | ≥ 16 GB VRAM | v3 Akıllı Çözücü'nün 1. aşaması: `gpt-oss:20b` | ~13 GB |
| **D** | ≥ 16 GB VRAM ve ≥ 48 GB RAM | v3 Akıllı Çözücü'nün tamamı: C + `qwen3.6:35b-a3b` | +21 GB |

Düzey A'da Ollama kurmanız ve model indirmeniz gerekmez; 6. adıma geçin.

Düzey B, C veya D için Ollama'yı başlatın ve modelleri indirin:

```bash
ollama serve            # ayrı bir terminalde açık kalsın (Ollama uygulaması zaten açıksa gerekmez)
ollama pull qwen3:8b    # düzey B
ollama pull gpt-oss:20b # düzey C ve D
```

Düzey D'de güçlü model Hugging Face'teki GGUF dosyasından alınır ve projenin beklediği adla
kopyalanır:

```bash
ollama pull hf.co/unsloth/Qwen3.6-35B-A3B-GGUF:UD-Q4_K_M
ollama cp hf.co/unsloth/Qwen3.6-35B-A3B-GGUF:UD-Q4_K_M qwen3.6:35b-a3b
```

Proje `gpt-oss:latest` adını kullanır; `gpt-oss:20b` indirildiyse aynı modeli bu adla da
kaydedin:

```bash
ollama cp gpt-oss:20b gpt-oss:latest
```

`.env` içindeki model listesini kurulan modellere göre güncelleyin, örneğin düzey C için:

```
BMU_OLLAMA_MODELS=gpt-oss:latest,qwen3:8b
```

Hız için (isteğe bağlı), Ollama'yı şu ortam değişkenleriyle başlatmak paralel isteklere izin
verir: `OLLAMA_NUM_PARALLEL=4`, `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`.

**Kontrol:** `ollama list` seçilen düzeyin modellerini gösteriyor.

## 6. Uygulamayı başlatma

API ve web arayüzü (ayrı bir terminalde açık kalsın):

```bash
uv run --locked --env-file .env uvicorn backend.main:app --host 127.0.0.1 --port 8001
```

**Kontrol:** http://127.0.0.1:8001/health adresi `{"status":"ok"}` döndürüyor.

Açılacak adresler:

| Adres | Ne var |
|---|---|
| http://127.0.0.1:8001/app/ | Web arayüzü: soru seçme, çözme, doğrulama, oylama, deney sonuçları |
| http://127.0.0.1:8001/docs | API belgeleri ve uç nokta denemeleri |

İsteğe bağlı analiz paneli (Streamlit):

```bash
uv run --locked --env-file .env streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```

## 7. Çalıştığını görme

1. Web arayüzünde (http://127.0.0.1:8001/app/) veri kümesi olarak **meb-yks**'i seçin ve bir
   soru açın.
2. **Düzey A:** Model listesinden "Sahte model"i seçip **Çöz ve Doğrula**'ya basın; çözüm,
   SymPy doğrulaması ve adım denetimi görünür. Deney sonuçları bölümünde kayıtlı v2 final
   koşusunun sonuçlarını inceleyin.
3. **Düzey B:** `qwen3:8b` seçip **Çöz ve Doğrula**'ya basın.
4. **Düzey C/D:** **⚡ Akıllı Çözücü (v3)** düğmesine basın. Hızlı model soruyu 3 kez çözer;
   cevaplar aynıysa "güven: yüksek" ile kabul edilir, ayrışırsa (düzey D'de) güçlü modele
   aktarılır. Sonuçta cevap, güven düzeyi, çözüm adımları ve her denemenin süresi görünür.
5. Kendi sorunuzu denemek için "Özel Soru" penceresine soru metnini yazın; cevap anahtarı
   isteğe bağlıdır.

Komut satırından tek soru denemesi (Ollama gerekmez):

```bash
uv run --locked python -m scripts.demo_provider --scenario correct
```

## 8. Sonuçları yeniden üretme (isteğe bağlı)

- v2 final sonuçları ve raporu: `reports/v2_final.md`, `experiments/results/v2-final*`.
- v3 protokolü ve test sonuçları: `docs/PROTOCOL_V3.md`, `experiments/results/v3-test.json`,
  ham kayıtlar `experiments/v3/`.
- v3 puanlamasını kayıtlı ham çıktılardan yeniden hesaplama (model gerekmez):
  ```bash
  uv run --locked python -m scripts.evaluate_v3 report
  ```

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| `docker compose` bağlanamıyor | Docker Desktop'ı açın, simgesi "running" olana kadar bekleyin. |
| `port is already allocated` (5432) | `.env` içinde `POSTGRES_PORT=5433` yapıp 4. adımı tekrarlayın. |
| 8001 portu dolu | Komutta `--port 8002` kullanın ve `.env` içinde `BMU_API_URL`'yi buna göre değiştirin. |
| Windows'ta `alembic.exe` engellendi (Uygulama Denetimi) | Komutu `python -m alembic ...` biçiminde çalıştırın (yönergede zaten böyle). |
| Arayüzde model listesi boş | Ollama çalışıyor mu (`ollama list`), `.env` içindeki `BMU_OLLAMA_MODELS` kurulu adlarla aynı mı? API'yi yeniden başlatın. |
| Akıllı Çözücü "model not found" | `ollama cp gpt-oss:20b gpt-oss:latest` ve düzey D için `qwen3.6:35b-a3b` adının var olduğunu kontrol edin. |
| Çözüm çok yavaş | Model GPU'ya sığmıyor olabilir: `ollama ps` çıktısında `CPU/GPU` oranına bakın; bir alt düzeye geçin. |

## Kurulum raporu (asistanın yazacağı biçim)

```
Proje klasörü: ...
Araçlar: uv <sürüm>, Docker <sürüm>, Ollama <sürüm veya yok>
Testler: <geçen> geçti, <atlanan> atlandı, <hata> hata
Veritabanı: hazır / sorun: ...
Model düzeyi: A/B/C/D (kurulan modeller: ...)
Adresler: http://127.0.0.1:8001/app/ (açıldı / açılmadı)
Deneme: <hangi soru, hangi yöntem, sonuç>
Sorunlar ve yapılanlar: ...
```
