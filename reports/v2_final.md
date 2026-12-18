# v2 Final Deneyi Raporu (#33)

- **Protokol:** [docs/PROTOCOL_V2.md](../docs/PROTOCOL_V2.md) (19 Kasım 2026'da donduruldu; sürüm notu 1 ve 2)
- **Deney kimliği:** `3ff0253d-0c71-4878-b631-285a179246a6`
- **Küme:** `meb-yks` 1.0.0, 996 soru (501 TYT = orta, 495 AYT = zor)
- **Modeller:** `qwen2.5:7b`, `llama3.1:8b`, `qwen3:8b` (`think: false`), `gemma3:4b`, `mistral:7b`
- **Üretim:** `math-solution-v3`, sıcaklık 0.7, 3 tekrar (seed 0, 1, 2), 1024 çıktı token'ı, 120 sn zaman aşımı, bağlam 4096, doğrulayıcı sürümü 3
- **Donanım:** RTX 5090 (32 GB, sürücü 621.01), Windows 11, Ollama 0.40.17; tüm modeller tamamen GPU'da (`v2-final-environment.json`)
- **Koşu:** 1 Aralık 2026, 13:46–23:27 (TSİ); 14 940 / 14 940 deneme kaydedildi

Sayıların tamamı aşağıdaki dosyalardan gelir; rapordaki her tablo bu dosyalardan yeniden üretilebilir:

| Dosya | İçerik |
|---|---|
| `experiments/raw/v2-final.jsonl.gz` | Ham kayıt: her denemenin model yanıtı, kullanım, süre ve doğrulama sonucu (`scripts.transfer_experiment` biçimi) |
| `experiments/results/v2-final.json`, `v2-final.csv` | Model başına özet, konu/zorluk kırılımı; deneme başına sonuç |
| `experiments/results/v2-final-analysis.json` | Soru düzeyinde bootstrap (10 000 örnek, seed 2026), eşleştirilmiş farklar |
| `experiments/results/v2-final-consensus.json` | 5 modelin 15 oyuyla soru başına oylama |
| `experiments/results/v2-final-environment.json` | Ön denetim: GPU, Ollama sürümü, model digest'leri, GPU yerleşimi |
| `experiments/results/v2-final-*.log` | 5090'daki başlatıcının durum, ön denetim, koşu ve dışa aktarma kayıtları |
| `reports/charts/v2/` | Konu ısı haritası, sonuç dağılımı, zorluk, hız–doğruluk grafikleri |

## 1. Model doğruluğu

Doğruluk = doğru deneme / tüm denemeler (geçersiz yanıtlar da paydadadır). Güven aralıkları soru düzeyinde bootstrap ile hesaplandı; tekrarlar bağımsız soru sayılmaz.

| Model | Doğruluk [%95 GA] | Geçerli yanıtlar içinde | Medyan / p95 süre | 3/3 doğru | 0/3 doğru | 3 tekrarda aynı sonuç |
|---|---|---:|---|---:|---:|---:|
| `qwen3:8b` | **%31.8** [29.4, 34.2] | %34.8 | 2.06 / 3.96 sn | 170 | 521 | 570 |
| `qwen2.5:7b` | %13.6 [12.0, 15.2] | %14.6 | 1.55 / 3.20 sn | 33 | 729 | 639 |
| `gemma3:4b` | %12.3 [10.8, 13.9] | %16.4 | 2.18 / 4.09 sn | 34 | 755 | 415 |
| `llama3.1:8b` | %3.9 [3.1, 4.8] | %5.1 | 1.63 / 4.44 sn | 3 | 903 | 487 |
| `mistral:7b` | %0.7 [0.4, 1.0] | %2.8 | 1.84 / 3.59 sn | 0 | 977 | 462 |

"3/3 doğru", "0/3 doğru" ve "aynı sonuç" sütunları 996 soru üzerinden sayılır.

![Hız ve doğruluk](charts/v2/pareto_speed_vs_accuracy.png)

### Eşleştirilmiş farklar

Fark = A − B (yüzde puanı), soru düzeyinde eşleştirilmiş bootstrap. "A iyi" / "B iyi": üç tekrardaki doğru sayısına göre modelin önde olduğu soru sayısı.

| A | B | Fark [%95 GA] | A iyi | B iyi |
|---|---|---|---:|---:|
| `qwen3:8b` | `qwen2.5:7b` | +18.2 [16.1, 20.4] | 398 | 70 |
| `qwen3:8b` | `gemma3:4b` | +19.4 [17.3, 21.7] | 394 | 61 |
| `qwen3:8b` | `llama3.1:8b` | +27.8 [25.5, 30.2] | 457 | 29 |
| `qwen3:8b` | `mistral:7b` | +31.1 [28.7, 33.5] | 474 | 3 |
| `qwen2.5:7b` | `gemma3:4b` | +1.2 [−0.3, 2.8] | 159 | 138 |
| `qwen2.5:7b` | `llama3.1:8b` | +9.6 [8.0, 11.2] | 237 | 45 |
| `qwen2.5:7b` | `mistral:7b` | +12.9 [11.3, 14.5] | 265 | 11 |
| `gemma3:4b` | `llama3.1:8b` | +8.4 [6.9, 9.9] | 211 | 46 |
| `gemma3:4b` | `mistral:7b` | +11.6 [10.2, 13.2] | 236 | 8 |
| `llama3.1:8b` | `mistral:7b` | +3.3 [2.4, 4.1] | 87 | 11 |

Sıralama `qwen3:8b` > {`qwen2.5:7b`, `gemma3:4b`} > `llama3.1:8b` > `mistral:7b` biçimindedir. `qwen2.5:7b` ile `gemma3:4b` arasındaki farkın aralığı sıfırı içerir; bu iki model ayırt edilemez. Diğer dokuz farkın aralığı sıfırı içermez.

## 2. Sonuç dağılımı ve hata türleri

| Model | Doğru | Yanlış | Doğrulanamadı | Geçersiz yanıt | Sağlayıcı hatası |
|---|---:|---:|---:|---:|---:|
| `qwen2.5:7b` | 405 | 2375 | 160 | 47 | 1 |
| `llama3.1:8b` | 118 | 2217 | 319 | 334 | 0 |
| `qwen3:8b` | 949 | 1779 | 208 | 52 | 0 |
| `gemma3:4b` | 368 | 1877 | 189 | 554 | 0 |
| `mistral:7b` | 20 | 696 | 2120 | 152 | 0 |

Her model 2 988 deneme yaptı. Zaman aşımı görülmedi.

![Sonuç dağılımı](charts/v2/outcome_distribution.png)

**Geçersiz yanıtların nedeni** (ham kayıttaki `error_code`):

| Model | Çıktı 1024 token'da kesildi | Bozuk JSON | HTTP 500 |
|---|---:|---:|---:|
| `qwen2.5:7b` | 46 | 1 | 1 |
| `llama3.1:8b` | 327 | 7 | — |
| `qwen3:8b` | 52 | — | — |
| `gemma3:4b` | 545 | 9 | — |
| `mistral:7b` | 102 | 50 | — |

Geçersiz yanıtların büyük çoğunluğu, çıktının 1024 token sınırında kesilmesinden geliyor. `gemma3:4b` denemelerinin %18.2'si, `llama3.1:8b` denemelerinin %10.9'u bu nedenle cevapsız kaldı. Ön denemedeki (`bmu-yks-development`) geçerli yanıt oranı ≥ %90 koşulunu `gemma3:4b` final kümesinde sağlamıyor (%81.5). Bu koşul seçim kuralıdır, final sonucunu geçersiz kılmaz. Uzun AYT sorularında token sınırı belirleyici bir kısıttır.

**Doğrulanamayan cevapların nedeni** (doğrulayıcının `reason` alanı):

| Model | Ayrıştırılamadı (`invalid_syntax`) | Desteklenmeyen sözdizimi | Diğer |
|---|---:|---:|---:|
| `qwen2.5:7b` | 81 | 37 | 42 |
| `llama3.1:8b` | 198 | 93 | 28 |
| `qwen3:8b` | 160 | 40 | 8 |
| `gemma3:4b` | 141 | 36 | 12 |
| `mistral:7b` | 1694 | 359 | 67 |

"Diğer": `complexity_limit`, `unexpected_variable`, `unsupported_exponent`, `undefined_answer`, `unsupported_symbolic_root`.

`mistral:7b` denemelerinin %71'i doğrulanamadı. Örnekleme bakıldığında bunlar sayı yerine Türkçe açıklama ("Kök bulunamadı", "… hesaplanamaz"), çözülmemiş ifade (`5 * (10 + sqrt((10^2) - (|BC|^2)) …)`) veya bilinmeyen içeren formüllerdir. Ön denemede de aynı eğilim vardı (48 denemenin 23'ü `unverifiable`; PROTOCOL_V2 "Seçilen modeller"). Model, kural gereği seçildi ve sonuç kural sonradan değiştirilmeden raporlanıyor. `mistral:7b`'nin sıfıra yakın doğruluğu biçim uyumsuzluğuyla birlikte gerçek çözüm başarısızlığını da yansıtır: geçerli yanıtlar içinde bile doğruluk %2.8'dir.

### Doğrulayıcı duyarlılık kontrolü (keşifsel)

Düşük doğruluğun doğrulayıcıdan kaynaklanıp kaynaklanmadığı ham kayıtlarla denetlendi. Bu kontrol protokolde yoktur; ana sonuçları değiştirmez.

- `qwen3:8b`'nin `incorrect` sayılan 1 779 denemesinden rastgele 25'i anahtarla elle karşılaştırıldı. 25'i de gerçekten yanlış (ör. anahtar `60`, cevap `300`; anahtar `10/7`, cevap `0.5`).
- **Örtük çarpım:** Doğrulayıcı `2√2` biçimini ayrıştıramıyor (`2*√2` doğru eşleşiyor). Doğrulanamayan ve rakamla kök/parantez arasında işlem işareti olmayan 218 denemeye `*` eklenip yeniden doğrulandı. Yalnız 2 deneme doğruya döndü (`qwen3:8b` ve `gemma3:4b`'de birer tane).
- **Ondalık yaklaşım:** Doğrulayıcı tam eşleşme modunda. Kesirli anahtarlı sorularda `incorrect` sayılan ve anahtara %0.5 içinde yakın ondalık cevap veren 8 deneme var (`qwen2.5:7b` 4, `qwen3:8b` 3, `llama3.1:8b` 1; ör. `0.6667` ↔ `2/3`).

En fazla 10 / 14 940 denemeyi (< %0.1) etkileyen bu iki durum model doğruluklarını en çok 0.1 puan değiştirir. Doğrulayıcı sürümü 3 dondurulmuş protokolün parçası olduğu için değiştirilmedi. Örtük çarpım desteği bir sonraki doğrulayıcı sürümüne bırakıldı.

## 3. Konu ve zorluk kırılımı

![Konulara göre doğruluk](charts/v2/model_accuracy_by_topic.png)

Konu başına doğruluk (%, deneme düzeyinde; parantezde soru sayısı):

| Konu | `qwen3:8b` | `qwen2.5:7b` | `gemma3:4b` | `llama3.1:8b` | `mistral:7b` |
|---|---:|---:|---:|---:|---:|
| Fonksiyonlar (35) | 61 | 40 | 41 | 10 | 1 |
| Logaritma (27) | 53 | 26 | 12 | 7 | 2 |
| Polinom-2. derece (79) | 52 | 15 | 19 | 3 | 0 |
| Analiz (114) | 49 | 22 | 15 | 4 | 1 |
| Diziler (41) | 43 | 11 | 26 | 6 | 1 |
| Üslü-köklü (37) | 35 | 15 | 14 | 4 | 0 |
| Trigonometri (37) | 35 | 14 | 9 | 2 | 0 |
| Mutlak değer-eşitsizlik (24) | 28 | 7 | 14 | 3 | 0 |
| Bölünebilme (79) | 25 | 14 | 8 | 5 | 0 |
| Sayı problemleri (199) | 25 | 12 | 10 | 4 | 1 |
| Sayma-olasılık (87) | 22 | 7 | 8 | 3 | 1 |
| Yüzde-kâr (38) | 22 | 15 | 16 | 3 | 2 |
| Geometri (199) | 18 | 7 | 5 | 3 | 0 |

Tüm modellerde en zayıf konular geometri, sayma-olasılık ve sözel problemlerdir (sayı, yüzde-kâr). Geometri sorularının şekilleri metne çevrildi (`source.adaptation`); bu soruların düşük başarısında görsel bilginin metne aktarılmasının payı bu deneyle ayrılamaz. Fonksiyonlar, logaritma, polinom ve analiz gibi sembolik işlem ağırlıklı konularda doğruluk belirgin biçimde yüksektir.

![Zorluk düzeyine göre doğruluk](charts/v2/accuracy_by_difficulty.png)

| Model | Orta (TYT, 501 soru) | Zor (AYT, 495 soru) |
|---|---:|---:|
| `qwen3:8b` | %24.6 | %39.1 |
| `qwen2.5:7b` | %10.8 | %16.4 |
| `gemma3:4b` | %10.4 | %14.2 |
| `llama3.1:8b` | %3.7 | %4.2 |
| `mistral:7b` | %0.5 | %0.8 |

Tüm modeller "zor" olarak etiketlenen AYT sorularında TYT'den daha başarılıdır. Zorluk etiketi kaynağa göre verildi (TYT = orta, AYT = zor; 26 Ekim kararı) ve model açısından gerçek zorluğu yansıtmıyor. İki kümenin konu bileşimi farklıdır: TYT'nin %35'i sayı problemi ve %19'u geometri, AYT'nin %23'ü analiz ve %13'ü polinom. Aynı konu içinde de AYT önde (`qwen3:8b`: geometri TYT %13.9 / AYT %22.0, sayı problemleri %24.1 / %34.6). Sözel ve uzun TYT soruları küçük modeller için sembolik AYT sorularından daha zor görünüyor. Bu bir gözlemdir; nedeni bu deneyle test edilmedi.

## 4. Oylama (konsensüs)

Her soru için 5 modelin 15 cevabı eşdeğerliğe göre kümelendi ve en çok oy alan küme seçildi. Ağırlıklı oylamada her oy, modelin çözüm sürecine göre ağırlıklandırılır ([docs/CONSENSUS.md](../docs/CONSENSUS.md)).

| Yöntem | Doğru | Yanlış | Eşitlik | Cevapsız | Doğruluk |
|---|---:|---:|---:|---:|---:|
| Çoğunluk oylaması | 291 | 390 | 313 | 2 | %29.2 |
| Süreç ağırlıklı oylama | 321 | 503 | 170 | 2 | %32.2 |
| En iyi tek model (`qwen3:8b`, deneme ortalaması) | | | | | %31.8 |
| Herhangi bir deneme doğru (üst sınır) | | | | | %58.9 |

| Uzlaşma düzeyi | Soru | Doğru | Doğruluk |
|---|---:|---:|---:|
| Çoğunluk (> %50 oy) | 33 | 28 | %84.8 |
| En çok oy (çoğunluk yok) | 648 | 263 | %40.6 |
| Eşitlik | 313 | 0 | — |
| Cevapsız | 2 | 0 | — |

- Basit oylama en iyi tek modelin altında kalıyor (%29.2 < %31.8). Beş modelden üçü %14'ün altında olduğundan yanlış cevaplar çoğu soruda oyları dağıtıyor; 313 soru eşitlikte kalıyor.
- Süreç ağırlıklı oylama eşitlikleri 313'ten 170'e indiriyor ve doğruluğu 3.0 puan artırıyor (%32.2). Sonuç en iyi tek modelle aynı düzeyde, onu geçmiyor.
- Uzlaşma düzeyi güvenilirlik göstergesi olarak işe yarıyor. Oyların yarısından fazlasını alan cevaplar %84.8 doğru, ancak bu yalnız 33 soruda oluyor.
- Soruların %58.9'unda en az bir deneme doğru cevabı buluyor. Doğru cevabı adaylar arasından seçebilen bir doğrulayıcı için üst sınır budur.
- Anahtarı şüpheli görünen soru (`key_disputed`) çıkmadı.

## 5. Ön denemeyle ilişki

Ön deneme doğrulukları (%87.5, %79.2, %68.8, %39.6, %8.3) final doğruluklarının çok üstündedir. Ön deneme, değerlendirme kümesine dokunmamak için 24 soruluk `bmu-yks-development` kümesinde yapıldı (PROTOCOL_V2 "Ön deneme"). Bu soruları bir dil modeli taslakladı ve kullanıcı onayladı; MEB deneme sorularından belirgin biçimde kısadırlar: soru metni ortalama 90 karakter (`meb-yks`: 300), örnek çözüm ortalama 2.7 adım (`meb-yks`: 3.3). Model sıralaması (`qwen3:8b` > `qwen2.5:7b` > `gemma3:4b` > `llama3.1:8b` > `mistral:7b`) iki kümede aynıdır. Fark, kümelerin güçlüğünden gelir. Ön deneme ile final arasında tekrar düzeyinde karşılaştırma yapılmaz (sürüm notu 1).

Faz 1 sonuçları (`bmu-evaluation`, `math-solution-v2`) farklı küme ve prompt sürümüyle elde edildi; v2 sonuçlarıyla aynı tabloda karşılaştırılmaz.

## 6. Protokolden sapmalar ve koşu olayları

Ayrıntılar: [PROTOCOL_V2 sürüm notu 2](../docs/PROTOCOL_V2.md#sürüm-notu-2-final-koşusunda-gerçekleşenler-15-aralık-2026).

1. **Model kurulumu:** Sürüm notu 1'de modellerin dosya olarak taşınması öngörülmüştü. Bunun yerine 5090'da `ollama pull` kullanıldı. Ön denetim beş modelin digest'inin ön denemeyle aynı olduğunu doğruladı; çalışan model dosyaları aynıdır.
2. **Ollama sürümü:** 0.40.17 (ön deneme 0.40.16). Ön denetim bunu engelleyici olmayan uyarı olarak kaydetti.
3. **Kesinti ve sürdürme:** Koşu 18:56'da PostgreSQL bağlantı zaman aşımıyla (`psycopg.errors.ConnectionTimeout`) durdu. O ana kadar 8 367 deneme kaydedilmişti. Başlatıcı 19:02'de aynı deneyi `--resume` ile sürdürdü ve kalan 6 573 deneme tamamlandı. Yarıda kalan deneme kaydedilmediği için tekrar edilen veya eksik deneme yok: her (soru, model, seed) üçlüsü ham kayıtta tam bir kez geçer (14 940 / 14 940; seed başına 4 980). Deney yapılandırması sürdürme zamanını `resumed_at` alanında saklar.
4. **Sağlayıcı hatası:** 1 deneme (`qwen2.5:7b`, `MEB-26A10-36`) Ollama'dan HTTP 500 aldı. Protokol gereği yeniden denenmedi, geçersiz sayıldı.
5. **Süre:** Net koşu süresi yaklaşık 9 saat 35 dakika (4060 tahmini 18.9 saat). Süre ölçümleri donanıma bağlıdır ve ön denemeyle karşılaştırılmaz.

## 7. Panel ve kayıtlı çıktıların karşılaştırması

Ham kayıt dizüstündeki PostgreSQL'e `scripts.transfer_experiment import` ile aktarıldı (14 940 deneme). Panelin kullandığı API uç noktaları kayıtlı dosyalarla alan alan karşılaştırıldı (15 Aralık 2026):

- `/experiments/{id}/summary` ↔ `v2-final.json`: tamamlanan deneme sayısı, beş modelin deneme sayısı, sonuçları, doğruluğu, konu ve zorluk kırılımı aynı.
- `/experiments/{id}/analysis` ↔ `v2-final-analysis.json`: model doğrulukları, GA'lar, tutarlılık sayıları ve 10 eşleştirilmiş fark aynı.
- `/consensus?experiment={id}` ↔ `v2-final-consensus.json`: sonuçlar, doğruluk, ağırlıklı sonuçlar, uzlaşma düzeyleri ve model doğrulukları aynı.

## 8. Sınırlılıklar

- Bütün modeller 4–8 milyar parametreli yerel modeller ve `qwen3:8b` düşünme modu kapalı (`think: false`) çalıştı. Sonuçlar bu ayarlar için geçerlidir.
- 1024 token sınırı uzun çözümleri kesiyor. `gemma3:4b` ve `llama3.1:8b` doğrulukları bu sınırdan etkileniyor.
- Doğruluk yalnız son cevabı ölçer. v2 denemelerinde ara adım doğrulayıcısı (#31) ve insan hata etiketlemesi çalıştırılmadı. Yanlış cevapların kavram mı hesap mı hatası olduğu bu raporda ayrılmıyor.
- Soru metinleri MEB denemelerinden şıksız hâle getirildi; şıklı sınavdaki başarıyla doğrudan karşılaştırılamaz.
- Geometri şekilleri metne çevrildi. Bu çevirinin geometri doğruluğuna etkisi ölçülmedi.
