# v3 Yerel Kademeli Çözücü: Test Sonuçları

- **Protokol:** [docs/PROTOCOL_V3.md](../docs/PROTOCOL_V3.md) (test koşusundan önce donduruldu; ek madde sonuçlar görülmeden eklendi)
- **Küme:** `meb-yks` 1.0.0 içinden kitapçık bazlı **test bölümü**: 294 soru (TYT/AYT 11–15. denemeler; 144 orta, 150 zor). Ayar ve prompt seçimi yalnız dev bölümündeki `tune20`/`tune100` sorularıyla yapıldı (`data/meb-yks/splits-v1.json`, `scripts/split_meb.py`).
- **Donanım:** RTX 5070 Ti 16 GB, 64 GB RAM, Windows 11; Ollama 0.40.21 (`OLLAMA_NUM_PARALLEL=4`, flash attention, q8_0 KV önbelleği)
- **Koşu:** 18 Aralık 2026. Aşama 1: 882 deneme, 5183 sn; aşama 2: 76 deneme, 2543 sn.

| Dosya | İçerik |
|---|---|
| `experiments/v3/test-stage1-gptoss.jsonl` | Aşama 1 ham kayıt (soru × seed: yanıt, düşünme uzunluğu, süre, token, doğrulama) |
| `experiments/v3/test-escalated.txt` | Oybirliği olmayan, aşama 2'ye aktarılan 76 soru |
| `experiments/v3/test-stage2-qwen36.jsonl` | Aşama 2 ham kayıt |
| `experiments/results/v3-test.json` | Özet: doğruluk ve bootstrap GA, güven düzeyleri, konu/zorluk, v2 karşılaştırması |

Yeniden üretim: `uv run --locked python -m scripts.evaluate_v3 report`.

## Sistem

1. **Aşama 1:** `gpt-oss:20b` (düşünme düzeyi `medium`), prompt `math-solution-v4`, sıcaklık 0.7, 3 bağımsız çözüm (seed 0, 1, 2), paralel.
2. **Karar (anahtarsız):** üç cevap doğrulayıcının eşdeğerlik ölçütüyle (`group_answers`, SymPy) aynı kümedeyse cevap kabul edilir → güven **yüksek**.
3. **Aşama 2:** aksi hâlde `qwen3.6:35b-a3b` (düşünme açık, 12 288 token) soruyu bir kez çözer; cevabı nihaidir. Aşama 1 cevaplarından biriyle uyuşursa güven **orta**, uyuşmazsa **düşük**. Aşama 2 geçerli yanıt vermezse aşama 1 çoğunluğu kullanılır (güven düşük).

Cevap anahtarı yalnız puanlamada kullanılır; seçim sırasında hiçbir aşama anahtarı görmez. Aynı sistem `POST /solve_v3` ucu ve arayüzdeki **Akıllı Çözücü** düğmesiyle çalışır.

## 1. Doğruluk (294 test sorusu)

Güven aralıkları soru düzeyinde bootstrap ile (10 000 örnek, seed 2026).

| Yöntem | Doğruluk [%95 GA] |
|---|---|
| **v3 kademeli sistem** | **%97.6** [95.9, 99.3] (287/294) |
| v3 aşama 1, 3 çözüm çoğunluk oylaması | %91.5 [88.1, 94.6] |
| v3 aşama 1, tek çözüm | %86.4 [82.3, 90.1] |
| v2 `qwen3:8b` (aynı 294 soru) | %31.6 [27.3, 36.1] |
| v2 `qwen2.5:7b` | %13.5 [10.7, 16.6] |
| v2 `gemma3:4b` | %13.0 [10.2, 16.1] |
| v2 `llama3.1:8b` | %4.1 [2.7, 5.6] |
| v2 `mistral:7b` | %0.6 [0.1, 1.1] |

Eşleştirilmiş fark (v3 kademe − v2 `qwen3:8b`): **+66.0 puan** [61.3, 70.5].

Aşama 1'in deneme düzeyindeki doğruluğu %85.0'dir (750/882; 73 yanlış, 55 geçersiz yanıt, 4 doğrulanamayan). Aşama 2 aktarılan 76 sorunun 72'sinde doğru cevabı verdi (%94.7).

### Zorluk ve konu

| Zorluk | v3 kademe |
|---|---|
| Orta (TYT, 144) | %97.9 |
| Zor (AYT, 150) | %97.3 |

| Konu | Soru | v3 kademe | v2 `qwen3:8b` |
|---|---:|---:|---:|
| Sayı problemleri | 71 | %97.2 | %30.5 |
| Geometri | 61 | %98.4 | %21.9 |
| Türev/integral | 32 | %96.9 | %52.1 |
| Bölünebilme | 25 | %92.0 | %24.0 |
| Sayma ve olasılık | 23 | %95.7 | %21.7 |
| Polinom/ikinci derece | 16 | %100 | %56.3 |
| Yüzde/kâr | 12 | %100 | %11.1 |
| Diziler | 12 | %100 | %27.8 |
| Trigonometri | 11 | %100 | %30.3 |
| Üslü/köklü | 9 | %100 | %48.1 |
| Fonksiyonlar | 9 | %100 | %59.3 |
| Logaritma | 8 | %100 | %41.7 |
| Mutlak değer/eşitsizlik | 5 | %100 | %6.7 |

## 2. Güven düzeyi kalibrasyonu

| Güven | Soru | Doğru |
|---|---:|---:|
| Yüksek (aşama 1 oybirliği) | 218 | 213 (%97.7) |
| Orta (aşama 2 ile aşama 1'den biri uyuşuyor) | 63 | 61 (%96.8) |
| Düşük | 13 | 13 |

Sistemin kendi güven etiketi bu kümede yanlış cevapların hepsini ayırt edemiyor: 7 hatanın 5'i, üç çözümün aynı yanlış cevapta birleştiği sorulardır (`MEB-26A11-04`, `MEB-26A11-19`, `MEB-26A12-38`, `MEB-26A13-01`, `MEB-26T12-11`). Bunlarda anahtarın da yeniden kontrol edilmesi gerekir; bu rapor anahtarı değiştirmedi. Kalan 2 hata aşama 2'nin yanlış cevabıdır (`MEB-26T11-07`, `MEB-26T11-12`). Aşama 2'nin geçersiz yanıt verdiği 2 soruda ek madde gereği aşama 1 çoğunluğu kullanıldı ve ikisi de doğru çıktı.

## 3. Hız

- Aşama 1 tek deneme: medyan 15.3 sn (en uzun 102 sn), medyan 1320 çıktı token'ı.
- Aşama 2 tek deneme: medyan 120.5 sn (en uzun 325 sn), medyan 4530 çıktı token'ı; model bellekte %37 CPU / %63 GPU yerleşiminde.
- Toplu koşuda duvar saati: (5183 + 2543) / 294 ≈ **26 sn/soru** (4 paralel istek).
- Tek soru arayüzden çözüldüğünde: oybirliği olan sorularda (%74) yaklaşık 15–30 sn; aktarılanlarda buna 2–5 dk eklenir.

v2'de en iyi model soru başına 2 sn'de cevap veriyordu, ancak doğruluğu %31.6 idi. v3'te süre, kademeli yapı sayesinde yalnız zor sorulara harcanır.

## 4. Sınırlılıklar

- Test bölümü 294 sorudur (5 TYT + 5 AYT denemesi); konu kırılımlarında soru sayıları küçüktür, aralıklar geniştir.
- Aşama 2 modeli 16 GB VRAM'e sığmadığı için kısmen CPU'da çalışır; süre donanıma bağlıdır.
- `meb-yks` soruları MEB/OGM denemelerinden şıksız hâle getirilmiştir; modellerin bu denemeleri eğitimde görüp görmediği bilinmiyor.
- v2 ve v3 farklı donanım ve ayarlarla koşuldu; karşılaştırma aynı sorular üzerinde, her protokolün kendi ayarlarıyla yapılmıştır. v2 sonuçları değiştirilmedi ([reports/v2_final.md](v2_final.md)).
