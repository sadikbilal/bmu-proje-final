# Veri kümeleri

| Küme (`dataset_id`) | Dosya | İçerik | Kullanım |
| --- | --- | --- | --- |
| `bmu-development` | [development/v1.0.0.json](development/v1.0.0.json) | 30 özgün Türkçe soru (10'ar aritmetik, doğrusal denklem, polinom) | Uygulama ve prompt geliştirme |
| `bmu-evaluation` | [evaluation/v1.0.0.json](evaluation/v1.0.0.json) | 90 özgün Türkçe soru, aynı üç konu, konu başına 12 kolay/12 orta/6 zor | Final karşılaştırması (#10); prompt ayarı için kullanılmaz |
| `gsm8k-sample` | [gsm8k/v1.0.0.json](gsm8k/v1.0.0.json) | GSM8K test kümesinden 100 İngilizce sözel problem | Bilinen bir benchmark ile dış karşılaştırma |

Hepsini yüklemek: `uv run --locked --env-file .env python -m scripts.seed_questions`. Hepsini denetlemek: `uv run --locked python -m scripts.validate_dataset --all`. Deney: `python -m scripts.run_experiment --dataset bmu-evaluation`.

## YKS tarzı kümeler ([#29](https://github.com/sadikbilal/bmu-proje/issues/29))

Şablondan üretilmiş üç konuluk kümelerin yerine, TYT/AYT müfredatına dayanan açık uçlu Türkçe sorular. Şema sürümü `1.1.0`.

| Konu (`topic`) | Kod | Sınav |
|---|---|---|
| Sayı problemleri (yaş, işçi, hareket, karışım) | PRB | TYT |
| Yüzde, kâr-zarar, faiz | YUZ | TYT |
| Bölünebilme, EBOB-EKOK, basamak | SAY | TYT |
| Üslü ve köklü sayılar | USK | TYT |
| Mutlak değer, eşitsizlik | ESI | TYT |
| Sayma ve olasılık | OLS | TYT |
| Fonksiyonlar | FON | AYT |
| Polinom, 2. derece denklem | PKD | AYT |
| Üstel fonksiyon, logaritma | LOG | AYT |
| Diziler | DIZ | AYT |
| Trigonometri | TRG | AYT |
| Limit, türev, integral | ANA | AYT |

| Küme | Dosya | İçerik |
|---|---|---|
| `bmu-yks-development` | [yks-development/v1.0.0.json](yks-development/v1.0.0.json) | 24 soru, konu başına 2. Prompt ve ayrıştırma ayarı için. |
| `meb-yks` | [meb-yks/v1.0.0.json](meb-yks/v1.0.0.json) | 996 soru: MEBİ YKS Denemeleri 2026 (15 TYT + 15 AYT) ve OGM Materyal 2021–2024 denemeleri. Metinler görsel okumayla aktarıldı (dil modeliyle görsel okuma ve çapraz denetim); şıklara bağlı ve şekil gerektiren sorular çıkarıldı. Anahtar resmî cevap anahtarındaki şıkkın değeridir (`problem.kind = "answer_key"`) ve aktarımda ayrıca çözülerek denetlendi. Zorluk: TYT orta, AYT zor. Üretim: `python -m scripts.build_meb_dataset` (kaynak `data/local/meb/`, repoda değil). |
| `bmu-yks-evaluation` | henüz yok | Hedef 120 soru: konu başına 10 (3 kolay, 4 orta, 3 zor). 30'arlık partilerle yazılır. Prompt ayarı için kullanılmaz. |

**Yazım kuralları:**
- Sorular şıksızdır ve tek bir kesin değer ister: tam sayı, sadeleştirilmiş kesir ya da kök içeren ifade (`4*sqrt(3)`). Birden çok çözüm olduğunda toplamları veya çarpımları sorulur.
- Matematik düz metinle yazılır: `x^2`, `·`, `√`, `log_2(48)`, `f⁻¹(5)`, `∫_0^2`. Açılar derece cinsindendir.
- ÖSYM ya da başka bir soru bankasından soru kopyalanmaz. Konu ve zorluk YKS'ye benzer, metin ve sayılar özgündür.

**Denetim:**
- `problem.kind = "computed"` alanındaki `expression`, cevabı sorudaki verilerden ayrı bir yoldan hesaplar. Doğrulayıcının kısıtlı ayrıştırıcısı (`+ - * / ^ sqrt`) ile değerlendirilir ve anahtarla sembolik olarak karşılaştırılır.
- Logaritma, trigonometri ve analiz sorularında ifade yalnız sonucun kapalı biçimidir; bu sorularda otomatik denetim zayıftır.
- Taslak hazırlanırken her soru ayrıca SymPy ile (`solve`, `diff`, `integrate`, sayma) çözüldü.
- Asıl güvence insan incelemesidir:
  1. Kullanıcı soruları `uv run --locked python -m scripts.validate_dataset data/yks-development/v1.0.0.json --show-solutions` ile okur.
  2. Onaylanan sorulara `human_reviewed_by` ve `human_reviewed_on` yazılır.
  3. Onaylanmayan sorular düzeltilir ya da çıkarılır.

## Değerlendirme kümesi

`scripts.build_evaluation_set` şablonlardan sabit seed'le (2026) üretir; aynı komut aynı dosyayı verir ve CI `--check` ile bunu denetler. Cevaplar ve yazılı çözüm adımları `Fraction` ile kesin hesaplanır. Geliştirme kümesiyle aynı problem yapısı veya metin taşıyan sorular üretimde elenir; sıfır, çok büyük (>5000) veya sınır dışı cevaplar yeniden üretilir. Zorluk tanımları aşağıdaki tabloyla aynıdır. Yazar ve kontrol eden `otomatik üretim`; insan incelemesi yapılmadı.

## GSM8K örneklemi

Kaynak: [openai/grade-school-math](https://github.com/openai/grade-school-math) `test.jsonl` (1319 soru, SHA-256 `3730d312…c39d14`), MIT lisansı ([gsm8k/LICENSE](gsm8k/LICENSE)). `scripts.build_gsm8k_sample <test.jsonl>` dosya özetini doğrular ve seed 2026 ile 100 soru seçer; yalnız tam sayı cevaplı ve en az iki çözüm adımı olanlar adaydır. Kimlik `GSM-<satır-1>` biçimindedir. Cevap anahtarı kaynağın `#### N` satırıdır; çözüm adımlarındaki `<<...>>` hesap işaretleri kaldırılır. GSM8K zorluk vermediği için zorluk çözüm adım sayısından türetilir: 1–2 kolay, 3–4 orta, 5+ zor.

Sınırlılıklar: sorular İngilizcedir, prompt Türkçe çözüm ister; modeller bu kümeyi eğitimde görmüş olabilir (bkz. literatürdeki GSM1k bulgusu), bu yüzden sonuçlar özgün kümeyle aynı ağırlıkta yorumlanmaz.

# Geliştirme veri kümesi

[development/v1.0.0.json](development/v1.0.0.json), **30 Türkçe soru** içerir: 10 aritmetik, 10 tek bilinmeyenli doğrusal denklem, 10 polinom değerlendirme.

## Kaynak ve kontrol durumu

Sorular proje için otomatik olarak hazırlandı; üçüncü taraf bir soru bankasından kopyalanmadı. `source` alanı yazarı, özgün içerik durumunu ve kaynak açıklamasını taşır. Üçüncü taraf içerik lisansı veya insan doğrulaması iddiası yoktur.

Her sorunun yazılı çözümü (`worked_solution`) hazırlanıp incelendi. Cevap anahtarları ayrıca Python `Fraction` ile kesin hesaplandı: aritmetikte işlem ağacı, denklemlerde katsayı farkları, polinomlarda Horner yöntemi kullanılır. Testlerde denklemlere yerine koyma ve polinomlarda doğrudan kuvvet toplamı da denetlenir. Tolerans veya kayan nokta hesabı kullanılmaz.

**İnsan incelemesi henüz yapılmadı.** `review.checked_by` alanında `otomatik denetim` yazılıdır; `human_reviewed_by` ve `human_reviewed_on` alanları boştur. Sen veya hocan soruyu, yazılı çözümü ve cevap anahtarını incelediğinde bu alanlara gerçek ad/tarih girilebilir. Otomatik kontrol, doğal dildeki soru ile yapılandırılmış hesaplama alanlarının eşleşmesini veya tüm açıklama adımlarını kanıtlamaz.

## Gösterme ve denetleme

Repo kökünde:

```bash
uv run --locked python -m scripts.validate_dataset
uv run --locked python -m scripts.validate_dataset --show-solutions
uv run --locked python -m scripts.validate_dataset data/development/v1.0.0.json
```

Şema, mükerrer kimlik/metin veya hesaplama hatası varsa komut sıfırdan farklı çıkış kodu verir ve hatalı soru kimliğini gösterir. Başarılı sonuçta sürüm, konu sayıları, dosyanın SHA-256 özeti ve insan incelemesi sayısı yazılır. CI bu komutu çalıştırır.

## Şema sözleşmesi

Şema [backend/questions.py](../backend/questions.py) içindedir. Bilinmeyen alanlar reddedilir.

| Alan | Açıklama |
| --- | --- |
| `schema_version` | Veri biçimi sürümü; `1.0.0` |
| `dataset_id`, `version`, `split` | Küme kimliği, içerik sürümü ve `development` ayrımı |
| `id` | Kararlı soru kimliği: `DEV-ARI-001`, `DEV-LIN-001`, `DEV-POL-001` |
| `text`, `topic`, `difficulty` | Türkçe soru, konu ve küme içi zorluk |
| `answer` | `integer` veya `rational` türü ve sadeleştirilmiş metin değer |
| `domain`, `assumptions` | Gerçek sayılar ve soruya ilişkin varsayımlar |
| `problem` | Bağımsız hesaplama için yapılandırılmış problem |
| `worked_solution` | En az iki yazılı çözüm adımı |
| `source`, `review` | Kaynak, kontrol eden/tarih/yöntem ve ayrı insan incelemesi |

Sayılar JSON sayısı yerine metin olarak saklanır: `"12"`, `"-18"`, `"19/12"`. Kesirler sade, payda pozitif ve sıfırdan farklı olmalıdır. `2/4`, `1/1`, ondalık metin, sonsuzluk, NaN ve sembolik cevaplar bu sürümde kabul edilmez. Sayı bileşenleri en çok altı basamaklıdır. Soruya ait veri kümesi sürümü kapsayıcı kayıttan alınır; her soruda tekrar edilmez.

`problem` konuya göre üç biçimden biridir:

- **Aritmetik:** `expression`; en fazla 200 karakter ve 64 AST düğümü, küçük tam sayı sabitleri, `+`, `-`, `*`, `/`, parantez ve işaretler. `eval` veya kod çalıştırma yoktur; fonksiyonlar, adlar ve üs alma desteklenmez.
- **Doğrusal denklem:** `a`, `b`, `c`, `d`; `a*x + b = c*x + d`. `a != c` şartıyla tek çözüm vardır. Metindeki parantez/kesirler bu alanlarda açılmıştır.
- **Polinom:** `coefficients`, `x`; katsayılar yüksek dereceden sabit terime sıralıdır. Eksik dereceler sıfırla belirtilir; en fazla dördüncü derece desteklenir.

Bu kontrol modülü **veri kümesinin cevap anahtarını denetler**. LLM son cevapları için ayrı [SymPy doğrulama servisi](../docs/VERIFICATION.md) kullanılır. Sağlayıcılara bütün soru kaydını göndermeyin: `answer`, `worked_solution` ve kontrol bilgileri model girdisine dahil edilmemelidir.

## Zorluk tanımı

Her konuda 4 kolay, 4 orta ve 2 zor soru vardır. Bunlar bu küçük küme içindeki göreli sınıflardır; eğitim düzeyine göre ölçülmüş zorluk değildir.

| Konu | Kolay | Orta | Zor |
| --- | --- | --- | --- |
| Aritmetik | Tam sayılar ve temel işlem önceliği | Kesir/ortak payda veya oran işlemleri | İç içe kesir işlemleri ve işaretler |
| Doğrusal denklem | Bilinmeyen tek tarafta, tam sayı katsayılar | İki tarafta bilinmeyen, parantez veya payda giderme | Birden fazla dönüşüm ve kesir/işaret takibi |
| Polinom | Düşük derece ve kolay yerine koyma | Kübik ifade veya kesirli katsayı/değer | Dördüncü derece ya da çoklu kesirli kübik hesap |

## Sürümleme

Soru kimliğini aynı matematik problemi için koruyun. Soru/cevap, açıklama, sınıflandırma veya inceleme bilgisi değiştiğinde yeni bir içerik sürümü dosyası oluşturun; deneyde kullanılan eski dosyayı değiştirmeyin. Şema değişikliği `schema_version` ile ayrıca izlenir. Deneyler veri kümesi sürümünü ve dosya hash'ini birlikte kaydedecek.

## Üst veri düzeltmesi (18 Aralık 2026)

`review.checked_by` ve `source.author` alanlarındaki araç adları nötr yöntem adlarıyla değiştirildi (`otomatik denetim`, `otomatik üretim`). Soru metinleri, cevaplar, kimlikler ve diğer alanlar aynıdır; deney sonuçları etkilenmez. Bu nedenle dosyaların SHA-256 değerleri değişti. Deney kayıtları (`experiments/`) koşu anındaki değeri taşır:

| Küme | Koşu anındaki SHA-256 | Güncel SHA-256 |
|---|---|---|
| `meb-yks` | `292a13b3a02849570cdbdfb21bbe8cfc5a004aff0e83bb823c7aa66006251736` | `d0bf4e3752d23a1e881e4189581a187bb6017c2fd61f78d0fa5044c8495c0c5e` |
| `bmu-evaluation` | `6587574a59e4f364534909d57b7393d25fa24f6decbfcb63c64551e2f2a15e3e` | `1a888fe03a4cb2051c110cd72297ee52b92a1bb554184e93c154aa806f5e74ab` |
| `bmu-yks-development` | `269ccec936253276a7a39ceb394da1f8b1905aa9636f62aea25e63541686998c` | `33c3acae656553924ac5ea875227046a6b41756d3c67ddccb56b0eccb8df5868` |
| `bmu-development` | `00130cb1e2bda8d9d0770df3147aecbd616f67963b87dac4cae3a5231f0303b9` | `bf6fbc13be64976ae4ebed8893a044eadbb0b470ba8787ec85bfeae7c0b1dd52` |
