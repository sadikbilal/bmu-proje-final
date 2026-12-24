# LLM ile Soru Çözümü ve Cevap Doğrulama Sistemi

Bilgisayar Mühendisliği Uygulamaları dersi projesi. Matematik sorularına açıklamalı LLM çözümleri üretir; son cevapları doğrulanmış cevap anahtarları ve sembolik hesaplama araçlarıyla (SymPy) değerlendirir. Aynı soru kümesinde farklı açık kaynaklı dil modellerinin doğruluğunu, hata türlerini ve konsensüs (oylama) başarımlarını karşılaştırır.

---

## 🚀 Hızlı Başlangıç & Adım Adım Çalıştırma

Projeyi yerel ortamınızda sırasıyla ayağa kaldırmak için aşağıdaki adımları izleyin.

### 0. Ön Gereksinimler ve Bağımlılıklar
- **Python 3.12+** ve **[uv](https://docs.astral.sh/uv/getting-started/installation/)** paket yöneticisi
- **Docker** ve **Docker Compose v2** (PostgreSQL için)
- **Ollama** (Gerçek yerel LLM modelleri için)

Bağımlılıkları senkronize edin ve ortam dosyanızı hazırlayın:
```bash
# Bağımlılıkları kilide uygun şekilde yükleyin
uv sync --locked

# .env dosyası yoksa şablondan kopyalayın (mevcutsa dokunmayın)
cp .env.example .env
```

> **Önemli (Port Yapılandırması):**  
> Sisteminizde 8000 portu başka bir servis tarafından kullanılıyorsa, `.env` dosyanızda API adresi `BMU_API_URL=http://127.0.0.1:8001` olarak ayarlanmalıdır.

---

### 1. Adım: Veritabanını Başlatın (Docker PostgreSQL)
Soru kümeleri ve model çözüm kayıtları PostgreSQL'de saklanır. Konteyneri başlatın:

```bash
docker compose up -d --wait db
```

**Veritabanı Tablolarını ve Soruları Yükleyin:**  
*(İlk kurulumda veya veritabanı sıfırlandığında bir defa çalıştırılması gerekir)*
```bash
# Veritabanı şemasını ve migration'ları uygulayın
uv run --locked --env-file .env alembic upgrade head

# Soru kümelerini (geliştirme, değerlendirme, GSM8K) veritabanına aktarın
uv run --locked --env-file .env python -m scripts.seed_questions
```

---

### 2. Adım: Yerel LLM Sunucusunu Başlatın (Ollama)
Gerçek dil modelleri (`qwen2.5:7b`, `llama3.1:8b`, `qwen3:8b`, `gemma3:4b`, `mistral:7b`) ile çalışmak için ayrı bir terminalde Ollama'yı başlatın:

```bash
ollama serve
```

> **Not:** Modeller kullanıcı ev dizininde (`~/.ollama`) tutulduğu için `systemd` yerine terminal üzerinden kendi kullanıcınızla `ollama serve` çalıştırmanız önerilir. Sadece sahte (*fake deterministic*) model senaryolarını test edecekseniz bu adımı atlayabilirsiniz.

---

### 3. Adım: Backend API'yi Başlatın (FastAPI)
Ayrı bir terminalde FastAPI sunucusunu çalıştırın:

```bash
uv run --locked --env-file .env uvicorn backend.main:app --reload --host 127.0.0.1 --port 8001
```

- **Sağlık Kontrolü:** [http://127.0.0.1:8001/health](http://127.0.0.1:8001/health) → `{"status":"ok"}`
- **Etkileşimli Swagger Dokümantasyonu:** [http://127.0.0.1:8001/docs](http://127.0.0.1:8001/docs)

---

### 4. Adım: Kullanıcı Arayüzünü Açın

Proje iki farklı arayüz sunar:

#### A) Streamlit Analiz ve Çözüm Paneli (Ana Arayüz)
Soru çözümü, adım adım SymPy doğrulama, hata analizleri ve deney sonuçları ısı haritaları için:

```bash
uv run --locked --env-file .env streamlit run frontend/app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
```
👉 **Tarayıcıda Açın:** [http://127.0.0.1:8501](http://127.0.0.1:8501)

#### B) Web SPA Laboratuvarı (Hızlı Konsensüs & Test)
FastAPI üzerinden doğrudan sunulan web arayüzü (ek komut gerektirmez, backend açıkken çalışır):  
👉 **Tarayıcıda Açın:** [http://127.0.0.1:8001/app/](http://127.0.0.1:8001/app/) (veya doğrudan [http://127.0.0.1:8001/](http://127.0.0.1:8001/))

### İsteğe Bağlı: Fotoğraflı Sorular
Web arayüzüne soru fotoğrafı yüklemek için görsel model gerekir. İki dosyanın indirme adresi ve kurulum komutu [scripts/ollama/qwen3.6-gorsel.Modelfile](scripts/ollama/qwen3.6-gorsel.Modelfile) içindedir. Fotoğraf yalnız yerel Ollama'ya gider ve kaydedilmez. Ölçüm kuralları: [docs/PROTOCOL_PHOTO.md](docs/PROTOCOL_PHOTO.md).

Soru havuzundaki fotoğraflı sorular (çıkmış YKS ve MEBİ) telif nedeniyle depoda yoktur; `data/local/ogm/soru` klasörü varsa sitede görünür, yoksa bölüm gizlenir.

### İsteğe Bağlı: Laptoptan Sunum
Modeller ve site ana bilgisayarda çalışır, laptop yalnız tarayıcıdan bağlanır. İki cihazda da aynı hesapla Tailscale açık olmalıdır. Ana bilgisayarda (Windows) `pwsh -File scripts\windows\laptop_sunum.ps1 -Ac` komutu laptopta açılacak adresi yazar; iş bitince `-Kapat` ile kapatılır.

---

## 📌 Servisler ve Port Özeti

| Servis | Adres / Port | Açıklama |
|---|---|---|
| **Streamlit Paneli** | `http://127.0.0.1:8501` | Soru seçimi, çözüm üretme, doğrulama ve deney ısı haritası |
| **Web SPA Laboratuvarı** | `http://127.0.0.1:8001/app/` | Tek sayfalık konsensüs ve hızlı test arayüzü |
| **FastAPI Backend** | `http://127.0.0.1:8001` | Çözümleme, veritabanı ve doğrulama uç noktaları |
| **Swagger API Docs** | `http://127.0.0.1:8001/docs` | REST API uç nokta testleri ve şemalar |
| **Ollama LLM** | `http://127.0.0.1:11434` | Yerel LLM servis sağlayıcısı |
| **PostgreSQL** | `127.0.0.1:5432` | Soru havuzu ve deney sonuçları kalıcı veritabanı |

---

## 🏗 Mimari ve Çalışma Akışı

```mermaid
flowchart LR
    UI1[Streamlit UI :8501] --> API[FastAPI :8001]
    UI2[Web SPA /app] --> API
    API --> Solver[Çözüm Servisi]
    Solver --> Provider[Ollama / Sahte Sağlayıcı]
    Solver --> Verify[SymPy + Cevap Anahtarı Doğrulayıcı]
    Solver --> DB[(PostgreSQL :5432)]
    Eval[scripts.run_experiment] --> Solver
```

1. **Soru Seçimi:** Veritabanından geliştirme (30), değerlendirme (90), MEB-YKS (996) veya GSM8K (100) kümesinden soru çekilir.
2. **Çözüm Üretimi:** Seçilen modele (veya sahte sağlayıcıya) sistem istemi (`system prompt`) ile soru iletilir. Modelden yapılandırılmış JSON çıktısı alınır (adım adım açıklama ve `final_answer`).
3. **Doğrulama (Verification):** Son cevap ayrıştırılır, cevap anahtarı ve sembolik matematik kütüphanesi (SymPy) ile eşdeğerlik kontrolünden geçer (`correct`, `incorrect`, `unverifiable`).
4. **Kayıt ve Konsensüs:** Tüm denemeler veritabanına kaydedilir; birden fazla modelin aynı soruya verdiği cevaplar kümelenip çoğunluk oylaması (*majority voting*) yapılabilir.

---

## 🧪 Toplu Deneyler ve Komut Satırı Araçları

### 1. Toplu Model Deneyi Çalıştırma
Tüm soruları birden fazla modelle test etmek ve sonuçları veritabanına kaydetmek için:
```bash
# Geliştirme kümesinde iki modelle deney (model adları boşlukla ayrılır)
uv run --locked --env-file .env python -m scripts.run_experiment --dataset bmu-development \
  --models qwen2.5:7b llama3.1:8b --csv experiments/results/ornek.csv

# Kesilen deneyi sürdürme
uv run --locked --env-file .env python -m scripts.run_experiment --resume <deney-id>

# Eşleştirilmiş bootstrap analizi (deney kimliği koşu çıktısında yazar)
uv run --locked --env-file .env python -m scripts.analyze_experiment <deney-id>

# Konu ısı haritası ve hız-doğruluk grafiği
uv run --locked python -m scripts.generate_charts --input experiments/results/ornek.csv
```

v2 final koşusu ve başka makineye taşıma: [docs/FINAL_RUN.md](docs/FINAL_RUN.md).

v2 final sonuçları: [reports/v2_final.md](reports/v2_final.md).

### 2. Konsensüs (Model Oylaması) Analizi
Farklı modellerin cevaplarını soru başına oylayıp çoğunluk cevabını doğrulamak için:
```bash
uv run --locked --env-file .env python -m scripts.consensus <deney-id> [<deney-id> ...]
```

### 3. Son-Cevap Doğrulayıcısını Bağımsız Deneme
SymPy tabanlı matematiksel denklik kontrolünü doğrudan test etmek için:
```bash
# Kesir denkliği:
uv run --locked python -m scripts.verify_answer '2/4' '1/2'

# Cebirsel ifade ve tanım kümesi farkı:
uv run --locked python -m scripts.verify_answer 'x/x' '1' --expression
```

### 4. Veri Kümesi Doğrulama
Soruları ve yazılı çözümlerini terminalde denetlemek için:
```bash
uv run --locked python -m scripts.validate_dataset --show-solutions
```

---

## 🛠 Geliştirici Kontrolleri ve Testler

Kod değişikliklerinden önce kalite ve test kontrollerini çalıştırın:

```bash
# Statik kod analizi ve biçimlendirme denetimi (satır sınırı 100)
uv run --locked ruff check .
uv run --locked ruff format --check .

# Otomatik biçimlendirme için:
uv run --locked ruff format .

# Birim testleri (hızlı, veritabanı gerektirmez)
uv run --locked pytest -q

# PostgreSQL entegrasyon testleri (veritabanı açıkken)
BMU_RUN_DB_TESTS=1 uv run --locked --env-file .env pytest -q
```

---

## 📁 Dizin Yapısı

```
├── backend/               # FastAPI uygulaması, rotalar, veritabanı modelleri
│   ├── providers/         # Ollama ve sahte (fake) model sağlayıcıları
│   └── verification/      # SymPy matematik doğrulama ve cevap kümeleme
├── frontend/              # Streamlit paneli ve deney sonuçları sayfaları
├── web/                   # Hızlı test ve konsensüs için tek sayfalık Web SPA (/app)
├── data/                  # Soru kümeleri (geliştirme, değerlendirme, MEB-YKS, GSM8K)
├── docs/                  # Proje planı, deney protokolleri, haftalık ilerleme raporları
├── migrations/            # Alembic veritabanı şema göçleri
├── scripts/               # Deney çalıştırma, tohumlama, analiz ve doğrulama betikleri
├── tests/                 # Pytest birim ve entegrasyon testleri
├── compose.yaml           # PostgreSQL Docker Compose yapılandırması
├── pyproject.toml         # Python paket ve bağımlılık tanımları
└── uv.lock                # Sabitlenmiş bağımlılık kilidi
```

---

## 📚 Proje Belgeleri ve Ayrıntılar

- [Final Deney Protokolü](docs/PROTOCOL.md)
- [Sahte Model Senaryoları ve Sağlayıcı Sözleşmesi](docs/PROVIDERS.md)
- [API, Veritabanı ve Kayıt Akışı](docs/API.md)
- [Veri Kümeleri ve Şema Bilgisi](data/README.md)
- [Matematiksel Doğrulama Motoru](docs/VERIFICATION.md)
- [Model Konsensüsü ve Oylama Yöntemi](docs/CONSENSUS.md)
- [Proje Planı ve Yol Haritası](docs/PROJECT_PLAN.md)
- [Katkı Süreci (Contributing)](CONTRIBUTING.md)

---

## 🛑 Durdurma

- Terminaldeki sunucuları (`Uvicorn`, `Streamlit`, `Ollama`) `Ctrl + C` ile durdurabilirsiniz.
- PostgreSQL veritabanını verileri koruyarak durdurmak için:
  ```bash
  docker compose down
  ```
