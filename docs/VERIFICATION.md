# Son-cevap doğrulama servisi

Servis yalnız **son cevabı** kontrol eder. Doğru sonuç, modelin açıklamasındaki bütün adımların doğru olduğunun kanıtı değildir. Veri kümesinin cevap anahtarı kontrolü (`scripts.validate_dataset`) ayrı bir araçtır.

## Kullanım

```bash
# Kesin eşdeğerlik: correct / exact_match
uv run --locked python -m scripts.verify_answer '2/4' '1/2'

# İşaret hatası: incorrect / value_mismatch
uv run --locked python -m scripts.verify_answer -- '-1/2' '1/2'

# Ondalık yaklaşım: correct / within_tolerance
uv run --locked python -m scripts.verify_answer '0.333333' '1/3' --approximate

# Gerçek sayılarda x=0 eksik: incorrect / domain_mismatch
uv run --locked python -m scripts.verify_answer 'x/x' '1' --expression

# x>0 varsayımında: correct / symbolic_match
uv run --locked python -m scripts.verify_answer 'x/x' '1' --expression --domain positive

# Sembolik kök henüz kapsam dışında: unverifiable / unsupported_symbolic_root
uv run --locked python -m scripts.verify_answer 'sqrt(x)' 'x' --expression
```

Python kullanımı:

```python
from backend.questions import load_dataset
from backend.verification import VerificationRequest, verify_answer, verify_question

question = load_dataset().questions[4]  # DEV-ARI-005; cevap 19/12
result = verify_question(question, "38/24")
print(result.status, result.reason)

request = VerificationRequest(
    candidate="(x+1)^2",
    expected="x^2+2*x+1",
    answer_type="expression",
    domain="real",
)
print(verify_answer(request, timeout_seconds=3).model_dump())
```

Üretim çağrıları `verify_answer` veya `verify_question` üzerinden yapılır. `engine.evaluate` süreç sınırı içermez; yalnız worker ve doğrudan motor testleri için kullanılır. Servis [FastAPI çözüm akışına](API.md) ve onun üzerinden Streamlit çözüm ekranına bağlıdır.

## Karşılaştırma kuralları

- Varsayılan `numeric_mode="exact"`: tam sayı, kesir ve ondalıklar kesin rasyonel değerlere dönüştürülür. `0.1+0.2` ile `0.3` eşittir; `0.333333` ile `1/3` eşit değildir. Mevcut veri kümesi adaptörü her zaman bu modu kullanır.
- İsteğe bağlı `numeric_mode="tolerant"`: `|cevap − anahtar| <= max(mutlak_tolerans, bağıl_tolerans * |anahtar|)`. Varsayılan iki tolerans da `0.000001`; negatif veya sonlu olmayan değer kabul edilmez. Sınır eşitliği kabul edilir. Anahtar sıfırken mutlak tolerans geçerlidir.
- İfade karşılaştırması tam sembolik eşdeğerlik kullanır; tolerans uygulamaz ve rastgele nokta denemelerinden kanıt üretmez.
- Desteklenen sembolik sınıf, rasyonel katsayılı tek değişkenli rasyonel fonksiyonlardır. Değişken yalnız `x`; tanım varsayımı `real`, `positive` (x>0) veya `nonnegative` (x>=0) olabilir.
- Her payda ve negatif/sıfır kuvvetin tabanı, alt ifadeler dahil kaydedilir. Sadeleşen veya sıfırla çarpılan ifadelerdeki tanımsız noktalar korunur. `x/x` ve `1`, gerçek sayılarda farklı tanım kümelerine sahiptir. `0^0` bu sözleşmede tanımsız kabul edilir; `x^0` x=0 noktasını dışlar.
- İki ifadenin doğal tanım kümeleri, seçilen varsayım kümesiyle kesiştirildikten sonra eşit olmalıdır. Kümeler farklıysa `domain_mismatch` döner; yalnız ortak noktalarda eşleşme yeterli sayılmaz.
- Sabit gerçek karekökler sayısal cevaplarda desteklenir: `sqrt(8)/2` ve `sqrt(2)` eşittir. Sembolik kök, trigonometrik/logaritmik ifade, karmaşık sayı, çok değişken ve sembolik irrasyonel katsayılar bu sürümde desteklenmez.

## Girdi dili ve çalışma sınırları

İzinli dil: tam sayı/ondalık/bilimsel sayı sabitleri, `x`, `+ - * /`, parantez, küçük tam sayı üsleri ve sabitler için `sqrt(...)`. `^` işareti üs olarak, Unicode `−` işareti eksi olarak normalize edilir. Çarpma açık yazılır: `2*x`. Tek bir `x = <değer>` öneki kabul edilir ve sağ taraf karşılaştırılır; sonuçta `accepted_assignment: true` görünür. Sağ tarafta `x` olamaz (`unexpected_variable`). `x == 3`, `y = 3`, `x = 3 = 3`, `x=2 için P(x) = 5` gibi açıklamalı metin, Markdown/LaTeX, `2x`, liste veya fonksiyon tanımı kabul edilmez. LLM sağlayıcısı son cevabı açıklamadan ayrı alanda döndürmelidir.

Metin Python AST ile denetlenir; yalnız izin verilen düğümler SymPy nesnelerine çevrilir. Kullanıcı metni `eval`, `sympify`, `parse_expr` veya `lambdify` ile çalıştırılmaz. SymPy'nin metin ayrıştırıcısının güvenilmeyen girdiler için uygun olmadığı kendi [ayrıştırma belgesinde](https://docs.sympy.org/latest/modules/parsing.html) de belirtilir.

- Cevap ve anahtar başına en fazla 256 karakter.
- En fazla 64 AST düğümü, 12 derinlik ve 128 ağırlıklı karmaşıklık. Üsler tabanın ağırlığını büyütür; iç içe kuvvetler sınırı aşabilir.
- Sabitlerde en fazla 12 anlamlı basamak; ondalık üssün mutlak değeri en fazla 12. `e` sabiti desteklenmez; `1e-3` sayı gösterimi desteklenir.
- Üsler -6 ile 6 arasında doğrudan tam sayı olmalıdır. Sembolik pay/payda polinom derecesi en fazla 12.
- Varsayılan süre sınırı 3 saniye, yapılandırılabilir üst sınır 30 saniye. Süreye alt süreç başlatma ve SymPy yükleme de dahildir.
- Her istek JSON üzerinden ayrı Python alt sürecine gönderilir; shell kullanılmaz. Süre aşımında süreç öldürülüp toplanır. Bu çözüm işletim sistemi sandbox'ı değildir; kısıtlı dil ve kaynak sınırları bu küçük projenin korumasını sağlar.

## Sürümler

Her sonuç `verifier_version` taşır; alanı olmayan eski kayıtlar sürüm 1'dir.

| Sürüm | Değişiklik |
| --- | --- |
| 1 | İlk sürüm; `x = 7` biçimi `invalid_syntax` |
| 2 | `x = <değer>` sağ tarafı üzerinden doğrulanır (19 Ekim 2026 kararı) |
| 3 | Rasyonel üs (`2^(3/2)`), küpkök (`cbrt(...)`) ve Türkçe virgüllü ondalık (`3,5` → `3.5`) desteği (#35) |

## Ara adım doğrulayıcısı ve özyinelemeli düzeltme (#31, #36, #42)

Son-cevap doğrulayıcısına ek olarak `backend/verification/steps.py` modülü, modelin açıklamasındaki ara adımları (`steps`) satır satır ve ardışık adımlar arasında inceler:

- **Çoklu eşitlik ve eşitsizlik zincirleri:** Bir satırdaki `a = b = c` veya `2*x + 4 < 10 -> 2*x < 6` zincirlerinde her iki yanın sayısal/sembolik eşdeğerliği ve yön değişimleri (negatif sayıyla bölme/çarpma) SymPy ile denetlenir.
- **Koşullu denklem ve çözüm kümesi geçişleri:** Tek başına yazılan `x = -6` gibi denklemler özdeşlik hatası sayılmaz; ardışık satırlardaki denklemlerin çözüm kümeleri (`solveset`) karşılaştırılır.
- **Satırlar arası devrik eşitlik (`=` ile biten satır):** Bir adım `38 + 23 =` şeklinde bitip sonraki adım `61` ile başlıyorsa iki satır birleştirilerek kontrol edilir.
- **Tekrarlı özet satırları:** Farklı adımlarda tekrarlanan `Toplam: <değer>` veya `P(2) = <değer>` ifadeleri kendi aralarında tutarlılık açısından denetlenir.
- **Kendi kendini düzeltme (`backend/verification/reflection.py`):** `POST /solve` ve `POST /solve_custom` uçlarında `enable_reflection=true` verildiğinde, ara adımda `invalid_equality` saptanırsa hatalı adım ve SymPy tanısı modele geri beslenerek çözüm bir kez revize ettirilir.

### Ara adım doğrulayıcısı başarımı (`scripts.evaluate_step_verifier`)

`experiments/review/hata_etiketleri.csv` (116 yanlış deneme) ve final değerlendirme deneyi (`1b32b6e6-a9c4-42c6-9836-e1983e9c0f35`, 540 deneme) üzerindeki ölçüm sonuçları ([ayrıntılı rapor](../reports/step_verifier_evaluation.md)):

- **Etiketli `hesap` hatalarında duyarlılık (recall):** **%65.5** (`38 / 58`). Kalan 20 denemede ara işlem tek satırda açık eşitlik (`A = B`) olarak yazılmadığı için yalnızca metin içi örtük hata bulunmaktadır.
- **Doğru çözümlerde yanlış pozitif (false-positive) oranı:** **%1.4** (`6 / 424`), bunların 4'ü ara adımda gerçek işlem hatası yapıp son cevabı şans eseri doğru bulan (*lucky guess*) çözümlerdir; gerçek yanlış alarm oranı **%0.47** (`2 / 424`) düzeyindedir.

Doğrulayıcı değiştiğinde eski deneyler yerinde değiştirilmez. Kayıtlı model yanıtları yeni bir deney olarak yeniden doğrulanır; modeller tekrar çağrılmaz, yapılandırmada `reverified_from` ve `verifier_version` tutulur:

```bash
uv run --locked --env-file .env python -m scripts.reverify_experiment <deney-id>
```

## Sonuçlar ve neden kodları

Her sonuç `status`, `reason`, normalize değerler, varsa iki doğal tanım kümesi ve kullanılan karşılaştırma ayarlarını içerir. Normalize değerler aynı görünse bile tanım kümeleri farklı olabilir. Desteklenmeyen girdiler yanlış matematik cevabı sayılmaz.

| Durum | Neden | Anlam |
| --- | --- | --- |
| `correct` | `exact_match` | Kesin sayısal eşitlik |
| `correct` | `within_tolerance` | İzin verilen sayısal tolerans içinde |
| `correct` | `symbolic_match` | Aynı tanım kümesinde sembolik eşitlik |
| `incorrect` | `value_mismatch` | Sayısal değer/tolerans uyuşmuyor |
| `incorrect` | `expression_mismatch` | İfadeler eşdeğer değil |
| `incorrect` | `domain_mismatch` | Doğal tanım kümeleri farklı |
| `unverifiable` | `empty_answer`, `invalid_syntax` | Eksik veya bozuk biçim |
| `unverifiable` | `unsupported_syntax`, `unsupported_number`, `unsupported_exponent` | Dil dışındaki öğe |
| `unverifiable` | `unexpected_variable`, `unsupported_expression`, `unsupported_symbolic_root` | Desteklenen matematik sınıfı dışında |
| `unverifiable` | `undefined_answer` | Sıfıra bölme, gerçek olmayan kök veya tanımsız sonuç |
| `unverifiable` | `input_too_long`, `complexity_limit` | Statik girdi/işlem sınırı aşıldı |
| `unverifiable` | `invalid_reference` | Cevap anahtarı bu sözleşmeyle işlenemiyor |
| `unverifiable` | `undecidable` | Motor kesin karar veremedi |
| `unverifiable` | `timeout`, `worker_error`, `calculation_error` | Çalıştırma/hesaplama sorunu |

LLM API zaman aşımı ve bozuk sağlayıcı yanıtı, bu doğrulama sonuçlarından ayrı tutulacak. `timeout` burada yalnız doğrulayıcının hesaplama süresini ifade eder. Açıklama kalitesi ve akıl yürütme hatalarının incelenmesi final deneylerindeki insan değerlendirmesine aittir.
