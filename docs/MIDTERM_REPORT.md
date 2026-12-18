# Ara rapor — LLM ile Soru Çözümü ve Cevap Doğrulama Sistemi

**Ders:** Bilgisayar Mühendisliği Uygulamaları · **Öğrenci:** Sadık Bilal Şan · **Tarih:** Ekim 2026 (vize: 2–8 Kasım)

> Bu rapordaki bütün çözüm sonuçları **sahte (mock) sağlayıcıdan** gelir. Sabit örnek yanıtlardır; hiçbir sayı gerçek model başarımı olarak yorumlanmamalıdır.

## 1. Amaç ve araştırma soruları

LLM'lere Türkçe matematik soruları açıklamalı olarak çözdürülecek, son cevaplar modelden bağımsız bir doğrulayıcıyla kontrol edilecek ve aynı soru kümesinde en az iki modelin doğruluğu ile hata türleri karşılaştırılacak.

1. Seçilen modeller aynı sorularda hangi son-cevap doğruluğuna ulaşıyor?
2. Hatalar konuya ve zorluk düzeyine göre nasıl dağılıyor?
3. Cevap anahtarı karşılaştırması ve sembolik/sayısal doğrulama hangi durumları güvenilir biçimde kapsıyor?

## 2. Kapsam

| Var | Yok (ilk sürüm) |
| --- | --- |
| Aritmetik, rasyonel sayılar, tek bilinmeyenli doğrusal denklem, polinom değerlendirme | Geometri, görsel/PDF/OCR, ispat |
| Türkçe, açık uçlu sorular; adım adım açıklama + ayrı son cevap | Çok değişkenli, karmaşık sayılı problemler |
| Sonuç türleri: `correct`, `incorrect`, `unverifiable`; sağlayıcı hataları ayrı | Kullanıcı hesabı, model eğitimi |

## 3. Literatürle ilişki

19 kaynaklık tarama [LITERATURE.md](LITERATURE.md) dosyasındadır. Tasarımı doğrudan etkileyen bulgular:

- MATH veri kümesi cevapları metin eşleşmesiyle puanlar ve eşdeğer yazımları (`0.5`, `1/2`) kaçırabilir; Minerva bu nedenle SymPy kullanır → **SymPy doğrulayıcısı**.
- *Let's Verify Step by Step*: doğru son cevap doğru adımları garanti etmez → **adımlar finalde 15 soruluk insan incelemesiyle değerlendirilecek**.
- GSM1k ve GSM-Symbolic: veri kirlenmesi ve küçük değişikliklere karşı kırılganlık → **özgün sorular, ayrı ve dondurulmuş değerlendirme kümesi**.
- Turpin vd.: açıklamalar gerçek nedeni yansıtmayabilir → **"açıklama–sonuç tutarsızlığı" hata etiketi**.
- Türkçe çalışmalar çoktan seçmeli (TurkishMMLU) ya da çeviri veriye dayalı (Gedik & Güngör) → **Türkçe, açık uçlu, otomatik doğrulanan değerlendirme** boşluğu.

## 4. Mimari

```mermaid
flowchart LR
    UI[Streamlit] -->|HTTP| API[FastAPI]
    API --> Provider[Sağlayıcı<br/>şimdilik sahte]
    API --> Verify[SymPy doğrulayıcı<br/>ayrı süreç]
    API --> DB[(PostgreSQL)]
```

| Bileşen | Görev |
| --- | --- |
| `frontend/` | Soru seçimi, çözüm başlatma, sonuç gösterimi. Veritabanına erişmez, yalnız API'yi kullanır. |
| `backend/routes.py` | `GET /questions`, `POST /solve`, `GET /attempts/{id}` |
| `backend/providers/` | Ortak sağlayıcı sözleşmesi, sürümlü prompt, sahte sağlayıcı. Cevap anahtarı modele gönderilmez. |
| `backend/verification/` | Kısıtlı AST ayrıştırıcı + SymPy; her istek ayrı süreçte ve süre sınırıyla çalışır. |
| `migrations/` | Alembic ile `questions`, `experiments`, `attempts`, `verifications` tabloları |

Teknolojiler: Python 3.12, FastAPI, Pydantic, SymPy, Streamlit, PostgreSQL 17, SQLAlchemy/Alembic, uv, Ruff, pytest, GitHub Actions.

## 5. Veri kümesi

`data/development/v1.0.0.json`: **30 özgün Türkçe soru**. Her konuda 10 soru (4 kolay, 4 orta, 2 zor). Dosya SHA-256 özeti: `00130cb1…303b9`.

| Kimlik | Zorluk | Soru | Cevap |
| --- | --- | --- | --- |
| DEV-ARI-005 | Orta | 3/4 + 5/6 işleminin sonucunu bulunuz. | 19/12 |
| DEV-ARI-008 | Orta | 120 · (15/100) + 7 işleminin sonucunu bulunuz. | 25 |
| DEV-LIN-006 | Orta | 2(x − 3) = x + 8 denklemini çözünüz. | 14 |
| DEV-LIN-009 | Zor | (2/3)x − 5/6 = (1/4)x + 7/12 denklemini çözünüz. | 17/5 |
| DEV-POL-006 | Orta | P(x) = x³ − 2x² + 3x − 1 için P(2) | 5 |
| DEV-POL-010 | Zor | P(x) = (3/2)x³ − (5/4)x² + (1/2)x − 1 için P(2/3) | −7/9 |

Her soruda konu, zorluk, cevap türü, tanım kümesi, varsayımlar, yazılı çözüm, kaynak ve kontrol bilgisi vardır. Cevap anahtarları Python `Fraction` ile kesin hesaplanarak 30/30 doğrulandı.

**Sınırlılık:** Sorular otomatik olarak hazırlandı. İnsan incelemesi henüz yapılmadı (0/30). Bu küme yalnız geliştirme içindir; final deneyleri ayrı, en az 90 soruluk bir kümeyle yapılacak.

## 6. Doğrulama yaklaşımı

1. Sağlayıcı yanıtı `steps` ve `final_answer` alanlarına ayrıştırılır. Bozuk yanıt matematik hatası sayılmaz.
2. Tam sayı ve kesirler kesin rasyonel karşılaştırılır; ondalık tolerans yalnız açıkça istenirse kullanılır.
3. İfadeler SymPy ile, tanım kümesi korunarak karşılaştırılır (`x/x` ile `1` gerçek sayılarda eşit değildir).
4. Karar verilemeyen durumlar `unverifiable` olarak işaretlenir, yanlış sayılmaz.
5. Model metni `eval` ya da `sympify` ile çalıştırılmaz. İzin verilen AST düğümleri, boyut/karmaşıklık sınırları ve 3 saniyelik süreç sınırı uygulanır.

| Model cevabı | Anahtar | Sonuç | Neden |
| --- | --- | --- | --- |
| `2/4` | `1/2` | correct | exact_match |
| `-1/2` | `1/2` | incorrect | value_mismatch |
| `x/x` | `1` | incorrect | domain_mismatch |
| `sqrt(x)` | `x` | unverifiable | unsupported_symbolic_root |

## 7. Sahte sağlayıcı ve kayıt

Gerçek model bağlanmadan bütün akışı geliştirebilmek için deterministik bir sahte sağlayıcı yazıldı. 30 sorunun her biri için beş senaryo vardır: doğru, yanlış, doğrulanamayan, bozuk biçim ve zaman aşımı. Her çözüm denemesi; veri sürümü ve hash'i, model/prompt kimliği, ayarlar, ham yanıt, süre, durum ve doğrulama sonucuyla tek bir transaction içinde PostgreSQL'e yazılır. Sahte sonuçlar `is_mock=true` olarak işaretlenir.

## 8. Test ve temiz kurulum sonuçları

- **Birim testleri:** 191 test geçti, 11 PostgreSQL testi atlandı. Kapsam: veri kümesi şeması, doğrulayıcı (eşdeğer kesir, işaret, tolerans sınırı, tanım kümesi, desteklenmeyen ve kaynak tüketen ifade, süre aşımı), sağlayıcı sözleşmesi, API hataları, arayüz durumları.
- **PostgreSQL ile:** 202 test geçti. Migration ileri/geri, yeniden açılan uygulamadan okuma ve yazma hatasında tam geri alma test edildi.
- **CI:** her PR'da lint, biçim, testler, veri kümesi doğrulaması ve PostgreSQL entegrasyon testleri çalışıyor.
- **Temiz kurulum (12 Ekim 2026):** repo boş bir klasöre klonlandı ve README adımları sırayla uygulandı (`uv sync`, `docker compose up`, `alembic upgrade`, `seed_questions`). API ve Streamlit açıldı, 30 soru listelendi. `DEV-ARI-005` beş senaryoyla arayüzden çözüldü ve kayıtlar `GET /attempts/{id}` ile tekrar okundu.

## 9. Demo senaryosu (5 dakika)

1. Streamlit'i aç; üstteki "sahte model" uyarısını göster.
2. **Aritmetik → DEV-ARI-005**, senaryo **Doğru cevap** → yeşil *Doğru*, adımlar, `19/12 = 19/12`.
3. Senaryo **Yanlış cevap** → kırmızı *Yanlış* (`31/12`).
4. Senaryo **Doğrulanamayan cevap** → sarı *Doğrulanamadı*; doğru ya da yanlış sayılmadığını vurgula.
5. Senaryo **Sağlayıcı zaman aşımı** → sağlayıcı hatası; doğrulama çalışmaz.
6. **Kayıt ayrıntıları**'ndaki deneme kimliğini `/docs` → `GET /attempts/{id}` ile aç; kaydın veritabanında kalıcı olduğunu göster.
7. Terminalde `uv run --locked python -m scripts.verify_answer 'x/x' '1' --expression` → `domain_mismatch`.

## 10. Bilinen eksikler

- Gerçek LLM bağlantısı yok; şu ana kadar hiçbir model başarımı ölçülmedi.
- Geliştirme kümesinin insan incelemesi yapılmadı (0/30).
- Ayrı değerlendirme kümesi ve toplu deney çalıştırıcısı henüz yok.
- Doğrulayıcı yalnız son cevabı kontrol eder; sembolik kök, trigonometrik/logaritmik ifadeler ve çok değişkenli cevaplar kapsam dışıdır.
- Tek geliştirici ve tek değerlendirici; açıklama kalitesi incelemesi bu nedenle sınırlı olacak.

## 11. Finale kadar plan

| Hafta | İş |
| --- | --- |
| 9–15 Kasım | Gerçek sağlayıcı/model seçimi ve bağlantısı (#8) |
| 16–22 Kasım | Tekrar üretilebilir toplu deney çalıştırıcısı (#9) |
| 23–29 Kasım | En az 90 soruluk ayrı değerlendirme kümesi; deney ayarlarının dondurulması (#10) |
| 30 Kasım–13 Aralık | Karşılaştırma deneyleri, hata analizi, 15 soruluk insan incelemesi (#11) |
| 14–20 Aralık | Sonuç paneli ve rapor (#12) |
| 21 Aralık–3 Ocak | Temiz kurulum, demo provası, final sunumu (#13) |

**Karar bekleyen:** gerçek modeller için ücretli API mı yerel açık kaynak model mi kullanılacağı ve bütçe.

## 12. Hocanın geri bildirimi

Vize görüşmesinden sonra eklenecek; gerekirse yeni issue'lara dönüştürülecek.
