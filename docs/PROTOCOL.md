# Final deney protokolü

Sabitlenme tarihi: 25 Ekim 2026. Final karşılaştırmasının ayarları bu belgede, deney çalıştırılmadan önce sabitlenir ([#10](https://github.com/sadikbilal/bmu-proje/issues/10)). Deney sonuçları görüldükten sonra bu ayarlar değiştirilmez. Değişiklik zorunlu olursa gerekçesiyle aşağıdaki **Sapmalar** bölümüne yazılır ve etkilenen deneyler yeniden çalıştırılır.

## Veri

| Küme | Sürüm | SHA-256 | Rol |
|---|---|---|---|
| `bmu-evaluation` | 1.0.0 | `1a888fe03a4cb2051c110cd72297ee52b92a1bb554184e93c154aa806f5e74ab` | Birincil karşılaştırma (90 soru) |
| `gsm8k-sample` | 1.0.0 | `f3e10d78ecb7a7d6d068e4f03c1c43b8ea9e14dd7dc9855dff93061e5f669b20` | İkincil, dış karşılaştırma (100 soru) |

Değerlendirme kümesi prompt ayarı için kullanılmadı ve kullanılmaz. `math-solution-v2`, yalnız geliştirme kümesi (`bmu-development`, SHA-256 `00130cb1…0303b9`) üzerinde geliştirildi. GSM8K sonuçları veri sızıntısı şüphesi nedeniyle ([haftalık rapor, 19 Ekim](weekly/2026-10-19.md)) özgün kümeyle aynı ağırlıkta yorumlanmaz.

## Modeller ve üretim ayarları

| Ayar | Değer |
|---|---|
| Sağlayıcı | Ollama (yerel, `http://127.0.0.1:11434`), RTX 4060 Laptop 8 GB |
| Modeller ve digest | `qwen2.5:7b` `845dbda0ea48…`, `llama3.1:8b` `46e0c10c039e…` |
| Prompt | `math-solution-v2` |
| Doğrulayıcı | sürüm 2 (`x = <değer>` biçimindeki atamalar kabul edilir ve işaretlenir) |
| Toleranslar | Soru tanımındaki değerler; varsayılan kesin karşılaştırma, `tolerant` modda mutlak ve göreli `1e-6` |
| Sıcaklık | 0.7 |
| Tekrar | 3. Tekrar `r` için seed `r` (0, 1, 2) |
| Çıktı sınırı | 1024 token |
| Zaman aşımı | 120 sn / deneme |
| Yeniden deneme | Yok. Her başarısız deneme paydada kalır. |
| Kesinti | Deney `--resume` ile aynı kimliklerle sürdürülür. Prompt, doğrulayıcı, veri hash'i veya model digest'i değişirse sürdürme reddedilir. |

Sıcaklık 0.7 seçildi çünkü sıcaklık 0'da tekrarlar aynı çıktıyı verir ve varyans ölçülemez. Aynı ayarlarla [oylama](CONSENSUS.md) da bu deneylerin kayıtlarından hesaplanır. Modeller 8 GB VRAM'e birlikte sığmadığı için sırayla çalışır. Çalıştırıcı bunu zaten model sırasıyla yapar.

Model digest'leri deney kaydına yazılır. Digest bu tablodakinden farklıysa deney bu protokol kapsamında sayılmaz.

## Komutlar

```bash
uv run --locked --env-file .env python -m scripts.run_experiment \
  --dataset bmu-evaluation --temperature 0.7 --repeats 3 \
  --output experiments/results/final-evaluation.json --csv experiments/results/final-evaluation.csv

uv run --locked --env-file .env python -m scripts.run_experiment \
  --dataset gsm8k-sample --temperature 0.7 --repeats 3 \
  --output experiments/results/final-gsm8k.json --csv experiments/results/final-gsm8k.csv
```

Planlanan deneme sayıları: değerlendirme 90 × 2 × 3 = 540, GSM8K 100 × 2 × 3 = 600.

Analiz (modeller yeniden çağrılmaz):

```bash
uv run --locked --env-file .env python -m scripts.analyze_experiment <deney-id> --output experiments/results/final-evaluation-analysis.json
uv run --locked --env-file .env python -m scripts.consensus <deney-id>
uv run --locked --env-file .env python -m scripts.export_review <deney-id> --out-dir experiments/review
```

## Ölçümler

**Birincil ölçüm:** model başına doğru deneme / planlanan deneme (`bmu-evaluation`). Her soru eşit sayıda (3) denendiği için bu, soru başına doğruluk oranlarının ortalamasına eşittir. Bozuk yanıt, zaman aşımı, sağlayıcı hatası ve doğrulanamayan sonuçlar paydada kalır.

Belirsizlik hesabında tekrarlar bağımsız soru sayılmaz. %95 güven aralığı ve iki model arasındaki fark, sorular üzerinden eşleştirilmiş bootstrap ile (10 000 örnek, seed 2026) hesaplanır. Örnekleme birimi sorudur ve her sorunun üç tekrarı birlikte seçilir.

**İkincil ölçümler:**

- Konu ve zorluk kırılımında doğruluk
- Sonuç dağılımı: doğru, yanlış, doğrulanamadı, bozuk, zaman aşımı, sağlayıcı hatası
- Geçerli cevaplarda doğruluk (doğru / (doğru + yanlış))
- Atama yoluyla kabul edilen cevap sayısı
- Medyan ve p95 süre, mevcutsa token kullanımı
- Tekrar tutarlılığı: üç tekrarın da aynı sonucu verdiği soru oranı
- Oylama doğruluğu: model başına üç tekrarın çoğunluğu ve iki modelin altı cevabının çoğunluğu

## İnsan incelemesi

Örneklem, deneyden önce değerlendirme kümesinden seçildi. Konu başına 5 soru alındı (2 kolay, 2 orta, 1 zor). Seçimde her konu × zorluk grubunda sıralı kimliklerden `random.Random(2026).sample` kullanıldı. Gruplar sırasıyla aritmetik, doğrusal denklem, polinom ve her birinde kolay, orta, zor sırasıyla işlendi.

```
EVAL-ARI-002 EVAL-ARI-006 EVAL-ARI-021 EVAL-ARI-024 EVAL-ARI-030
EVAL-LIN-002 EVAL-LIN-004 EVAL-LIN-022 EVAL-LIN-024 EVAL-LIN-029
EVAL-POL-007 EVAL-POL-010 EVAL-POL-020 EVAL-POL-021 EVAL-POL-029
```

Her soru için iki modelin 0. tekrar (seed 0) açıklaması incelenir, toplam 30 açıklama. Değerlendirici, doğrulayıcının sonucunu görmeden önce puan verir.

| Ölçüt | Puan | Tanım |
|---|---|---|
| Adım doğruluğu | 0–2 | 2: tüm adımlar doğru. 1: sonucu etkilemeyen küçük hata. 0: sonucu etkileyen hata. |
| Tutarlılık | 0–1 | Son cevap adımlardan çıkan sonuçla aynı |
| Eksiksizlik | 0–2 | 2: her işlem gösterilmiş. 1: atlanan ama kolay çıkarılabilen adım var. 0: kritik adım eksik. |
| Açıklık | 0–2 | 2: Türkçe ve anlaşılır. 1: dil karışması veya gereksiz tekrar var. 0: anlaşılmaz. |

Puanların yanında hata etiketleri de verilir: `hesap`, `kavram`, `yanlış_yorum`, `tutarsızlık`, `eksik_adım`, `biçim`, `dil`. Bir açıklama birden çok etiket alabilir.

Uygulama kuralları (25 Ekim'de, puanlama sırasında eklendi; bkz. Sapmalar):

- Model problemi yanlış ya da ters ifade etmiş ama çözümü doğru problem üzerinden yapmışsa `dil` etiketi verilir ve açıklıktan 1 puan düşülür. Çözüm de yanlış yorumu izliyorsa `yanlış_yorum` etiketi verilir.
- Son cevap promptun istediği biçime uymuyorsa `biçim` etiketi verilir ve eksiksizlikten 1 puan düşülür (en az 0). Örnekler: sadeleştirilmemiş kesir (`8/6`), kesin kesirli soruya ondalık cevap.
- Geçerli yanıt vermeyen deneme puanlanmaz. Yalnız `biçim` etiketi alır.

## Hata türleri

Değerlendirme kümesinde doğru olmayan her deneme (yanlış, doğrulanamadı, bozuk; tüm tekrarlar) tek bir **birincil neden** alır. Bu bölüm deneyden sonra, yanlış cevaplar okunmadan önce yazıldı (bkz. Sapmalar 3).

| Etiket | Tanım |
|---|---|
| `yanlış_yorum` | Problem yanlış okunmuş: farklı bir işlem, denklem ya da polinom çözülmüş. |
| `kavram` | Yanlış kural veya yöntem: işlem önceliği, işaret kuralı, kesir işlemi, taraf değiştirme. |
| `hesap` | Yöntem doğru, aritmetik bir adım yanlış. |
| `eksik_adım` | Gereken bir işlem ya da terim tamamen atlanmış (etiketleme sırasında eklendi, bkz. Sapmalar 3). |
| `tutarsızlık` | Adımlar doğru değere ulaşmış, son cevap farklı. |
| `biçim` | Değer doğru, ama son cevap kabul edilen biçimde değil: ondalık yaklaşım, virgüllü ondalık, başa eklenmiş artık, eksik JSON alanı. |
| `kesilme` | Yanıt 1024 token sınırında kesildi; tekrar döngüsü veya kontrolden çıkan hesap. |
| `doğrulayıcı` | Cevap doğru ve kabul edilebilir biçimde, ama doğrulayıcı reddetti. |

Kurallar:

- Birden çok hata varsa adımlardaki **ilk** hata etiketlenir.
- Tek etiketin yetmediği durum, notta açıklanır.
- Etiketleme, model adları gizli ve sıra karıştırılmış (seed 2026) bir listeden yapılır.

## Sınırlılıklar

- Tek değerlendirici vardır, değerlendiriciler arası uyum ölçülmez.
- Değerlendirme kümesi 90 soru ve üç konuyla sınırlıdır. Sorular şablondan üretildi ve yalnız otomatik denetlendi.
- Yalnız iki küçük yerel model (7–8B) karşılaştırılır. Sonuçlar model etiketine değil digest'e bağlıdır.
- Doğrulayıcı yalnız son cevabı denetler. Açıklamanın doğruluğu yalnız 15 soruluk örneklemde incelenir.
- Yanıt şeması `final_answer` alanını string olmaya zorlar. Bu, Qwen'de başa artık eklenmiş doğrulanamayan cevaplara yol açtı (sonradan bulundu, [#28](https://github.com/sadikbilal/bmu-proje/issues/28); ayrıntılar 26 Ekim haftalık raporunda). Qwen'in doğruluğu, özellikle GSM8K'de, olduğundan düşük ölçülmüş olabilir.
- Sıcaklık 0.7 tek bir çalışma noktasıdır. Sıcaklık 0 sonuçları (`math-solution-v1`) ön deneme olarak ayrıca raporlanır.

## Sapmalar

1. **Değerlendirici (25 Ekim):** Açıklama incelemesini insan yerine bir dil modeli değerlendirici yaptı. Puanlar kullanıcı tarafından kontrol edildi.
   - Değerlendirici model etiketlerini (`anahtar.json`) puanlama bitmeden görmedi.
   - Etiket karışımını üreten script'i de aynı değerlendirici yazdı ve puanlamadan önce toplam deney sonuçlarını görmüştü. Bu nedenle körlük tam değildir.
   - Değerlendirici bir dil modeli olduğu için, değerlendirilen modellere benzer yanılgıları olabilir.
2. **Rubrik uygulama kuralları (25 Ekim):** İnceleme bölümündeki `dil` ve `biçim` kuralları, yanıtlar okunduktan sonra ve kullanıcı onayıyla eklendi. Model etiketleri o sırada bilinmiyordu.
3. **Hata türleri (26 Ekim):** Hata türleri bölümü deney sonuçları görüldükten sonra eklendi.
   - Etiketlemeyi model değerlendirici yaptı.
   - Model adları gizli, sıra karıştırılmış listeyi geçici bir script üretti. Liste repoda değil, ama her etiket `attempt_id` ile veritabanındaki denemeye bağlı.
   - Etiketleme sırasında, bir işlemin ya da terimin tamamen atlandığı durumlar için inceleme rubriğindeki `eksik_adım` etiketi de kullanıldı. Bu etiket tabloda baştan yoktu.
   - Toplam sonuçları bilen birinin etiketlemesi, körlüğü yalnız model adıyla sınırlı tutar.
