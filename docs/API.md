# Çözüm API'si ve kalıcı kayıtlar

## Başlatma

`.env.example` dosyasını ilk kurulumda `.env` olarak kopyalayın. API ve migration, `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` ve `POSTGRES_PASSWORD` alanlarını kullanır. İsteğe bağlı `DATABASE_URL` bunları geçersiz kılar; yalnız PostgreSQL/psycopg bağlantısı kabul edilir. Python komutlarını repo kökünde `--env-file .env` ile çalıştırın.

```bash
docker compose up -d --wait db
uv run --locked --env-file .env alembic upgrade head
uv run --locked --env-file .env python -m scripts.seed_questions
uv run --locked --env-file .env uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Soruları tekrar yüklemek mükerrer kayıt oluşturmaz. Aynı veri kümesi sürümünü farklı içerikle yüklemek reddedilir; yeni içerik için yeni sürüm kullanılmalıdır. Sorular dosyadan her istekte yeniden okunmaz; API PostgreSQL'deki sürümlü kaydı kullanır. Veritabanı tabloları uygulama açılışında otomatik değiştirilmez; migration açıkça çalıştırılır.

## Uçlar

| Uç | Davranış |
| --- | --- |
| `GET /health` | Yalnız API canlılığı; DB bağlantısı kurmaz |
| `GET /questions?dataset_version=1.0.0` | Metin, konu, zorluk, varsayımlar ve veri sürümü/hash'i; cevap anahtarı veya yazılı çözüm içermez |
| `POST /solve` | Modeli çalıştırır, son cevabı ve ara adımları (`step_verification`) doğrular; `enable_reflection=true` ise hatalı adımlarda özyinelemeli düzeltme (`reflection`) uygular ve sonucu kaydeder |
| `POST /solve_custom` | Veritabanında kayıtlı olmayan serbest soru metnini çözdürür, ara adımları doğrular, isteğe bağlı `expected_answer` ve `enable_reflection` destekler |
| `POST /group` | Verilen aday cevap listesini SymPy eşdeğerliğine göre anahtarsız kümeler (canlı konsensüs arayüzü için) |
| `POST /questions/{question_id}/perturb-solve` | Sorunun sayısal/cebirsel katsayılarını SymPy ile pertürbe ederek modeli hem özgün hem pertürbe soru üzerinde sınar ve ezber (memorization) kontrolü yapar |
| `GET /providers` | Sağlayıcılar ve izin verilen modeller (`mock-v1`, `BMU_OLLAMA_MODELS`) |
| `GET /experiments?kind=batch` | Deneyler, en yeni önce: modeller, sahte mi, soru/tekrar sayısı, planlanan/tamamlanan deneme. `kind=interactive` arayüzden tekil çözümleri listeler |
| `GET /experiments/{id}/attempts` | Deneyin her denemesi: soru, model, konu, zorluk, sonuç, son cevap, süre |
| `GET /experiments/{id}/summary` | Deneyin model/konu/zorluk bazında özeti; bkz. [toplu deney](PROVIDERS.md#toplu-deney) |
| `GET /experiments/{id}/analysis` | Soru düzeyinde eşleştirilmiş bootstrap: model başına %95 güven aralığı, tekrar tutarlılığı, model farkı; bkz. [protokol](PROTOCOL.md#ölçümler) |
| `GET /consensus?experiment=<id>&experiment=<id>[&model=<model>]` | Seçilen deneylerin cevaplarıyla soru başına oylama; modelleri yeniden çağırmaz. `model` verilirse yalnız o modellerin oyları sayılır. Bkz. [oylama](CONSENSUS.md). Bulunamayan deney 404, farklı veri kümeleri 422 |
| `GET /attempts/{id}` | Önceden kaydedilmiş sağlayıcı ve doğrulama sonucunu getirir; modeli yeniden çağırmaz |

Örnek istek:

```bash
curl -sS http://127.0.0.1:8000/solve \
  -H 'Content-Type: application/json' \
  -d '{"question_id":"DEV-ARI-005","scenario":"correct"}'
```

8000 doluysa sunucuyu 8001'de açıp örnek adresi değiştirin. İnteraktif deneme için `/docs` kullanılabilir.

İsteğin varsayılanları: `dataset_id=bmu-development`, `dataset_version=1.0.0`, `provider=mock`, `model_id=mock-v1`, `scenario=correct`. Üretim ayarları `settings` altında gönderilebilir. Anahtarın veya açıklamanın dışarıdan verildiği ek alanlar kabul edilmez. Her `POST /solve` **yeni bir deneme** oluşturur; aynı isteği tekrar göndermek yeni kimlik üretir.

Başarılı kayıt **201** döner. Yanıtta `id`, `experiment_id`, UTC zaman, soru/sürüm/hash bilgileri, sağlayıcı sonucu ve varsa doğrulama sonucu vardır. Sahte sonuçların `is_mock` işareti korunur. Sağlayıcı zaman aşımı veya bozuk yanıt da kaydedilmiş bir denemedir; bu nedenle HTTP 201 döner, gerçek durum `provider.status` içindedir. Böyle durumlarda `verification=null` olur; matematik hatası sayılmaz.

| HTTP | Anlam |
| --- | --- |
| 404 | Soru/sürüm veya çözüm kaydı bulunamadı |
| 422 | Eksik/geçersiz alan, desteklenmeyen sağlayıcı/senaryo veya geçersiz UUID |
| 503 | DB okuma/yazma işlemi tamamlanamadı; SQL/bağlantı parolası yanıta aktarılmaz |

Boş/yüklenmemiş veri sürümünü listelemek boş liste döndürür. `/health` başarılıyken diğer uçlar 503 veriyorsa PostgreSQL, `.env` ve migration durumunu kontrol edin.

## Saklanan veriler

- `questions`: veri kümesi kimliği + sürüm + soru kimliği bileşik anahtardır. Tam soru kaydı ve dosya hash'i saklanır; cevap anahtarı yalnız sunucu tarafındadır.
- `experiments`: her interaktif çözümün yapılandırma kaydı; veri/prompt/model sürümleri, hash, ayarlar ve sahte senaryo. Toplu deney yönetimi #9'da eklenecek.
- `attempts`: UUID, deney/soru bağlantısı, zaman ve sağlayıcı yanıtı (ham metin, ayrıştırılmış adımlar/cevap, süre, durum/hata, kullanım bilgisi).
- `verifications`: denemeye bire bir bağlı durum, neden, normalize değerler, tanım kümeleri ve toleranslar. Sağlayıcı başarısızsa bu kayıt oluşturulmaz.

Sağlayıcı çağrılırken DB transaction'ı açık tutulmaz. Deney, deneme ve doğrulama tek bir yazma transaction'ında kaydedilir; herhangi bir yazma hatasında tamamı geri alınır. API yeniden başlatılması veriyi silmez. `docker compose down` volume'ü korur.

Son-cevap karşılaştırması için normalize cevap anahtarı çözüm sonucunda gösterilebilir; `GET /questions` ve sağlayıcı girdisi anahtar içermez. İnsan incelemesi durumu kaynak veri kümesinde korunur. Gerçek model için `{"question_id":"DEV-ARI-005","provider":"ollama","model_id":"qwen2.5:7b","settings":{"timeout_seconds":120}}` gönderilir; `scenario` yok sayılır ve `null` kaydedilir. Sahte kayıtlar (`is_mock=true`) model başarımı olarak yorumlanmamalıdır.

## Migration ve entegrasyon testleri

```bash
uv run --locked --env-file .env alembic current
uv run --locked --env-file .env alembic check
BMU_RUN_DB_TESTS=1 uv run --locked --env-file .env pytest tests/integration -q
```

Testler seçili PostgreSQL veritabanında rastgele, ayrı şemalar kullanır; yalnız oluşturdukları şemaları temizler. Migration ileri/geri geçişi, model/şema uyumu, tekrar yükleme, sürüm koruması, bütün sağlayıcı senaryolarının kaydı, uygulama yeniden açıldıktan sonra okuma ve yazma hatasında rollback denetlenir. SQLite alternatifi kullanılmaz.
