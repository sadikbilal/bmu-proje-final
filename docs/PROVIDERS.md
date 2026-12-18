# Model sağlayıcı sözleşmesi

`backend.providers.Provider`, `generate(ProviderRequest) -> ProviderResponse` sözleşmesini tanımlar. İki uygulama vardır: ağsız `MockProvider` ve yerel Ollama sunucusundaki gerçek modelleri çağıran `OllamaProvider`. Ücretli API adaptörleri gerekirse aynı sözleşmeyi uygular.

## Veri akışı

1. `question_input(question)`, yalnız `id`, `text`, `domain` ve `assumptions` alanlarını seçer.
2. `ProviderRequest`, bu girdiyi model kimliği, prompt sürümü ve üretim ayarlarıyla birleştirir.
3. `build_messages`, sürümlü sistem talimatı ve soru mesajı oluşturur. Anahtar, yazılı çözüm, hesaplama problemi ve inceleme bilgileri aktarılmaz.
4. Sağlayıcı yanıtı `steps` ve `final_answer` alanlarına ayrıştırılır. Bozuk JSON'dan cevap tahmin edilmez; eksik/ekstra/tekrarlanan alanlar reddedilir.
5. Yalnız başarılı sağlayıcı yanıtının `final_answer` alanı doğrulayıcıya iletilir. Cevap anahtarı bu aşamada kullanılır.

```python
from backend.providers import question_input
from backend.providers.mock import MockProvider
from backend.providers.models import ProviderRequest
from backend.questions import load_dataset
from backend.verification import verify_question

question = load_dataset().questions[4]
request = ProviderRequest(question=question_input(question))
response = MockProvider("correct").generate(request)
if response.status == "success":
    verification = verify_question(question, response.solution.final_answer)
    print(verification.status)
```

## Senaryoları gösterme

```bash
uv run --locked python -m scripts.demo_provider --scenario correct
uv run --locked python -m scripts.demo_provider --scenario incorrect
uv run --locked python -m scripts.demo_provider --scenario unverifiable
uv run --locked python -m scripts.demo_provider --scenario malformed
uv run --locked python -m scripts.demo_provider --scenario timeout
uv run --locked python -m scripts.demo_provider --question DEV-POL-010 --scenario correct
```

Varsayılan soru `DEV-ARI-005` (3/4 + 5/6)'tir. CLI çıktısı sağlayıcı sonucunu ve varsa doğrulama sonucunu ayrı nesnelerde gösterir; veritabanına yazmaz. API anahtarı veya ağ gerekmez. Kalıcı kayıt için [çözüm API'si](API.md) kullanılır.

| Senaryo | Sağlayıcı durumu | Doğrulama |
| --- | --- | --- |
| `correct` | `success` | `correct` |
| `incorrect` | `success` | `incorrect` |
| `unverifiable` | `success` | `unverifiable` |
| `malformed` | `invalid_response` | Çalıştırılmaz |
| `timeout` | `timeout` | Çalıştırılmaz |

## Tekrar üretilebilirlik ve ölçüm

Yanıtlar ayrı [fixture dosyasında](../backend/providers/fixtures/README.md) tutulur. Aynı soru/senaryo/ayarlarla içerik ve durum aynı kalır. `elapsed_ms` gerçek yerel çalıştırma süresidir ve çağrılar arasında değişir. `timeout`, bekleme yapmadan sağlayıcı hatasını simüle eder; gecikme, iptal veya ağ zaman aşımı mekanizmasının testi değildir. Doğrulayıcının gerçek işlem zaman aşımı testleri ayrı tutulur.

`provider_id="mock"`, `model_id="mock-v1"`, `is_mock=true` ve senaryo her yanıtta açıkça bulunur. Token kullanımı olmadığı için `usage=null`; uydurma token/maliyet bilgisi üretilmez. Prompt sürümü `math-solution-v1` ve ayarlar yanıtta korunur. Sahte sağlayıcı sıcaklık, seed, token limiti ve süre ayarlarıyla üretim/sampling yapmaz; bunları sonraki gerçek adaptörlerle ortak kayıt sözleşmesi için taşır.

Başarısız sonuçlar `error_code` içerir; çözüm içermez. Bilinmeyen model/soru, değiştirilmiş prompt ve fixture okuma sorunu kontrollü `provider_error` döner. Sahte sağlayıcı sınırları gerçek model başarımı olarak yorumlanmamalıdır. `invalid_response`, matematiksel yanlış cevap veya `unverifiable` değildir; deney raporlarında ayrı sayılmalıdır.

## Yerel modeller (Ollama)

Seçim gerekçesi: ücretsiz, API anahtarı ve dış ağ gerektirmez; RTX 4060 (8 GB) üzerinde 7–8B modeller sırayla çalışabilir. Varsayılan modeller `qwen2.5:7b` ve `llama3.1:8b`'dir; liste `BMU_OLLAMA_MODELS` ile değiştirilir, sunucu adresi `BMU_OLLAMA_URL` (varsayılan `http://127.0.0.1:11434`). İki model farklı ailelerden ve benzer boyuttadır (7–8B); karşılaştırma büyüklüğü değil model ailesini ayırır. Sınırlılık: Türkçe, Llama 3.1'in resmî olarak desteklediği diller arasında değildir; küçük yerel modellerin sonuçları büyük ticari modellere genellenmez.

Kurulum (CachyOS/Arch):

```bash
sudo pacman -S ollama-cuda
sudo systemctl enable --now ollama
ollama pull qwen2.5:7b
ollama pull llama3.1:8b
```

`OllamaProvider`, sürümlü prompt'u `/api/chat`'e gönderir ve yanıtı o sürümün JSON şemasıyla kısıtlar (Ollama yapılandırılmış çıktı). `temperature`, `seed` ve `max_output_tokens` (`num_predict`) ayarları modele iletilir; `timeout_seconds` HTTP süre sınırıdır. Ollama'nın bildirdiği token sayıları `usage` alanına yazılır, yoksa boş kalır.

| Durum | `error_code` | Anlam |
| --- | --- | --- |
| `timeout` | `provider_timeout` | Model süre sınırında yanıt vermedi |
| `provider_error` | `ollama_unreachable` | Ollama sunucusu kapalı/erişilemiyor |
| `provider_error` | `model_not_found` | Model indirilmemiş (`ollama pull`) |
| `provider_error` | `http_<kod>`, `invalid_ollama_payload` | Beklenmeyen sunucu yanıtı |
| `invalid_response` | `output_truncated` | Yanıt token sınırında kesildi |
| `invalid_response` | `invalid_response_format` | JSON/şema dışı yanıt; cevap tahmin edilmez |

Yeniden deneme yapılmaz; her başarısızlık kayda geçer ve deney paydasında kalır. Sonuçlar `is_mock=false` olarak kaydedilir. CI gerçek model çağırmaz; testler HTTP yanıtlarını taklit eder.

## Prompt sürümleri

Yayımlanmış prompt metinleri değiştirilmez (testle sabitlenir); değişiklik yeni sürüm olarak eklenir ve kayıtlarda `prompt_version` alanında görünür.

| Sürüm | Kullanan | Alanlar | Değişiklik |
| --- | --- | --- | --- |
| `math-solution-v1` | Sahte sağlayıcı (fixture'ları bu metne bağlı); 19 Ekim'deki ilk gerçek örneklem | `steps`, `final_answer` | Türkçe çözüm, kısa biçim kuralı |
| `math-solution-v2` | Gerçek modeller (güncel) | `restatement`, `steps`, `final_answer` | Aşağıda |

v2'nin nedenleri ilk gerçek örneklemden geliyor: 12 denemenin 5'i, değeri çoğunlukla doğru olsa da biçim yüzünden doğrulanamadı; GSM8K'nin İngilizce soruları Türkçe çözdürülüyordu.

- **`restatement`:** Model önce soruda verilenleri ve neyin istendiğini tek cümleyle kendi sözleriyle yazar. Soruyu yanlış anlayan bir yanıt, hesaba bakmadan buradan görülebilir; Streamlit çözüm ekranında "Modelin soruyu anlayışı" olarak gösterilir. Şemadaki alan sırası üretim sırasıdır: önce yeniden ifade, sonra adımlar, en son cevap.
- **Sorunun dilinde çözüm:** İngilizce soru İngilizce, Türkçe soru Türkçe çözülür; küçük modellerde çeviri yükü hata kaynağıdır.
- **Adım başına tek hesap**, hesap açıkça yazılır (`8 * 3 = 24`); insan incelemesinde adımlar kontrol edilebilir.
- **Son cevap biçimi örnekle sabitlenir:** birim, para/yüzde işareti, binlik ayırıcı (`1,250`), açıklama ve `x =` yazılmaz. Doğrulayıcı 2. sürümden beri `x = <değer>` biçimini kabul eder, ama `$64` ve `1,250` doğrulanamaz.

Geliştirme kümesi prompt ayarı için kullanılabilir; v2 değerlendirme kümesine (#10) bakılarak ayarlanmadı.

## Toplu deney

```bash
# Varsayılan: Ollama, BMU_OLLAMA_MODELS içindeki tüm modeller, 30 soru, 1 tekrar, temperature 0
uv run --locked --env-file .env python -m scripts.run_experiment

# Küçük örneklem, 3 tekrar ve JSON özet
uv run --locked --env-file .env python -m scripts.run_experiment \
  --models qwen2.5:7b --questions DEV-ARI-005 DEV-LIN-009 --repeats 3 --output experiments/results/ornek.json

# Denemeleri CSV olarak da yaz
uv run --locked --env-file .env python -m scripts.run_experiment --dataset bmu-evaluation --csv experiments/results/denemeler.csv

# Kesilen deneyi sürdür (ayarlar deney kaydından okunur)
uv run --locked --env-file .env python -m scripts.run_experiment --resume <deney-id>

# Ağsız prova
uv run --locked --env-file .env python -m scripts.run_experiment --provider mock --scenario incorrect
```

Her deney `experiments` tablosuna `kind=batch` olarak veri sürümü/hash'i, soru listesi, modeller, Ollama model digest'leri (`model_digests`), prompt sürümü, ayarlar, tekrar sayısı, seed ve yeniden deneme politikasıyla yazılır. Tekrar `r` için seed `seed + r` olur. Aynı etiket (`qwen2.5:7b`) ileride farklı bir model sürümünü gösterebilir; digest değişirse sonuçlar karşılaştırılmaz. Kurulu olmayan model için digest `null` olur ve çalıştırıcı uyarı yazar. Her deneme ayrı commit edilir; `Ctrl+C` ile kesilen deneyin tamamlanan denemeleri korunur. Deneme kimliği deney, model, soru ve tekrar sırasından türetilir (`uuid5`); `--resume` yalnız kaydı olmayan denemeleri çalıştırır, mükerrer kayıt oluşmaz. Veri hash'i, prompt sürümü, doğrulayıcı sürümü veya model digest'i deney başladıktan sonra değiştiyse sürdürme reddedilir; yeni deney başlatılır. Her sürdürme zamanı `resumed_at` listesine eklenir. Bu düzenden önceki deneyler sürdürülemez.

Çıktıdaki **doğruluk = doğru / tüm denemeler**'dir; bozuk yanıt, zaman aşımı, sağlayıcı hatası ve doğrulanamayanlar paydada kalır. Yalnız geçerli cevaplar üzerindeki doğruluk (`accuracy_valid_only`), konu/zorluk kırılımları, medyan ve p95 süre JSON özetinde ve `GET /experiments/{id}/summary` ucunda bulunur.

Bu geliştirme kümesi prompt ayarı için de kullanıldığından buradaki sonuçlar ön denemedir; final karşılaştırması ayrı değerlendirme kümesiyle (#10) yapılır.
