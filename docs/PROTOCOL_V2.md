# v2 deney protokolü (Faz 2)

Durum: **donduruldu** (19 Kasım 2026; ön kayıt 31 Ekim 2026). Bu belge ön deneme çalıştırılmadan önce yazıldı; model seçim kuralı ön deneme sonuçlarına bakılmadan sabitlendi ([#30](https://github.com/sadikbilal/bmu-proje/issues/30)). Seçim yapıldıktan sonra "Seçilen modeller" bölümü doldurulur ve protokol, final deneyleri ([#33](https://github.com/sadikbilal/bmu-proje/issues/33)) başlamadan dondurulur. Faz 1 protokolü ([PROTOCOL.md](PROTOCOL.md)) ve sonuçları değişmez.

## Faz 1'den farklar

| Ayar | Faz 1 | v2 |
|---|---|---|
| Birincil küme | `bmu-evaluation` (90 soru, şablon) | `meb-yks` (996 soru, MEB/OGM denemelerinden şıksız) |
| Prompt | `math-solution-v2` | `math-solution-v3` (`final_answer` string veya sayı, #28) |
| Doğrulayıcı | sürüm 2 | sürüm 3 (rasyonel üs, küpkök, virgüllü ondalık, #35) |
| Model sayısı | 2 | en fazla 5 |

## Ön deneme

| Ayar | Değer |
|---|---|
| Küme | `bmu-yks-development` 1.0.0 (24 soru, SHA-256 `269ccec9…6998c`); değerlendirme kümesi kullanılmaz |
| Adaylar | `qwen2.5:7b`, `llama3.1:8b`, `qwen3:8b`, `deepseek-r1:8b`, `qwen2-math:7b`, `gemma3:4b`, `mistral:7b`, `bazobehram/turkish-gemma-9b-t1` |
| Üretim | Sıcaklık 0.7, 2 tekrar (seed 0, 1), 1024 token, 120 sn zaman aşımı |
| Düşünen modeller | `qwen3`, `deepseek-r1`: `think: false`; düşünme metni dönerse `thinking` alanında ayrı saklanır, cevap ayrıştırmasına girmez |
| Ölçülen | Model boyutu ve GPU'daki bölüm (`/api/ps` `size_vram`), medyan ve p95 süre, sonuç dağılımı, geçerli yanıt oranı, doğruluk |

Deneme sayısı: 24 × 2 × 8 = 384.

```bash
uv run --locked --env-file .env python -m scripts.run_experiment \
  --dataset bmu-yks-development --temperature 0.7 --repeats 2 \
  --models qwen2.5:7b llama3.1:8b qwen3:8b deepseek-r1:8b qwen2-math:7b gemma3:4b mistral:7b \
           bazobehram/turkish-gemma-9b-t1 \
  --output experiments/results/v2-pilot.json --csv experiments/results/v2-pilot.csv
```

**Geçerli yanıt:** sonucu `correct`, `incorrect` veya `unverifiable` olan deneme (bozuk JSON, zaman aşımı ve sağlayıcı hatası geçersizdir).

## Model seçim kuralı

1. **Uygunluk** (hepsi gerekir):
   - Geçerli yanıt oranı ≥ %90
   - Zaman aşımı oranı ≤ %5
   - Medyan süre ≤ 45 sn
   - Model 8 GB GPU'ya tamamen sığar (`size_vram` = `size`)
2. **Süreklilik:** `qwen2.5:7b` ve `llama3.1:8b` uygunsa seçilir (Faz 1 ile karşılaştırma).
3. **Kalan yerler:** Toplam 5 modele kadar, uygun adaylar ön deneme doğruluğuna göre sıralanıp seçilir. Seçilenler arasında aynı aileden (Qwen, Gemma) en fazla iki model olur. Eşitlikte medyan süresi kısa olan önce gelir.

## Final deney kapsamı

Sıcaklık 0.7 ve 3 tekrar (seed 0, 1, 2) Faz 1 ile aynı kalır. Tam küme için tahmini süre, ön denemedeki medyan sürelerden hesaplanır (996 × 3 × model başına medyan):

- Tahmin ≤ 48 saat ise `meb-yks` kümesinin tamamı kullanılır.
- Aşarsa, 48 saate sığan en büyük konu-katmanlı alt küme kullanılır. Alt küme en az 300 sorudur. Her konudan orantılı sayıda soru, sıralı kimliklerden `random.Random(2026).sample` ile seçilir ve soru kimlikleri bu belgeye yazılır.

## Seçilen modeller

Ön deneme 9 Kasım 2026'da tamamlandı (384/384 deneme, `experiments/results/v2-pilot.json`, deney kimliği `f22df587…53f21d9467b6`). GPU yerleşimi 19 Kasım 2026'da aynı Ollama sürümüyle (0.40.16, RTX 4060 Laptop 8 GB, bağlam 4096) her model tek başına yüklenerek `/api/ps` ile ölçüldü.

### Uygunluk

| Model | Geçerli yanıt | Zaman aşımı | Medyan / p95 süre | `size` / `size_vram` (GiB) | Doğruluk | Uygun |
|---|---|---|---|---|---|---|
| `qwen2.5:7b` | 48/48 (%100) | 0 | 4.2 / 7.6 sn | 4.43 / 4.43 | %79.2 | evet |
| `llama3.1:8b` | 45/48 (%93.8) | 0 | 4.5 / 20.7 sn | 4.92 / 4.92 | %39.6 | evet |
| `qwen3:8b` | 48/48 (%100) | 0 | 4.7 / 8.4 sn | 5.20 / 5.20 | %87.5 | evet |
| `deepseek-r1:8b` | 20/48 (%41.7) | 0 | 23.3 / 23.9 sn | 5.20 / 5.20 | %27.1 | hayır: geçerli yanıt |
| `qwen2-math:7b` | 45/48 (%93.8) | 0 | 3.2 / 9.0 sn | 4.19 / 4.19 | %60.4 | evet |
| `gemma3:4b` | 47/48 (%97.9) | 0 | 3.2 / 6.6 sn | 2.68 / 2.68 | %68.8 | evet |
| `mistral:7b` | 48/48 (%100) | 0 | 6.3 / 11.0 sn | 4.62 / 4.62 | %8.3 | evet |
| `bazobehram/turkish-gemma-9b-t1` | 47/48 (%97.9) | 0 | 6.6 / 15.9 sn | 6.25 / 5.91 | %64.6 | hayır: GPU'ya tam sığmıyor |

### Seçim

1. Süreklilik: `qwen2.5:7b`, `llama3.1:8b` uygun → seçildi.
2. Kalan üç yer, uygun adaylar doğruluğa göre: `qwen3:8b` (%87.5) seçildi; Qwen ailesinden iki model dolduğu için `qwen2-math:7b` (%60.4) elendi; `gemma3:4b` (%68.8) ve `mistral:7b` (%8.3) seçildi.

**Final modelleri:** `qwen2.5:7b`, `llama3.1:8b`, `qwen3:8b`, `gemma3:4b`, `mistral:7b`.

`mistral:7b` doğruluğu düşük olsa da kural gereği seçildi; 48 denemenin 23'ü `unverifiable` (geçerli yanıt sayılır). Bu durum final raporunda ayrıca ele alınır, kural sonradan değiştirilmez.

### Kapsam

Tahmini süre (996 × 3 × medyan): 3.46 + 3.74 + 3.88 + 2.63 + 5.22 = **18.9 saat** ≤ 48 saat → `meb-yks` kümesinin tamamı (996 soru) kullanılır. Deneme sayısı: 996 × 3 × 5 = 14 940.

```bash
uv run --locked --env-file .env python -m scripts.run_experiment \
  --dataset meb-yks --temperature 0.7 --repeats 3 \
  --models qwen2.5:7b llama3.1:8b qwen3:8b gemma3:4b mistral:7b \
  --output experiments/results/v2-final.json --csv experiments/results/v2-final.csv
```

Protokol bu bölümle birlikte **donduruldu** (19 Kasım 2026); sonraki değişiklikler ayrı bir sürüm notuyla yapılır.

## Sürüm notu 1: final koşusu donanımı (30 Kasım 2026)

Final koşusu süre nedeniyle RTX 4060 Laptop (8 GB) yerine RTX 5090 makinesinde yapılır. Adımlar [FINAL_RUN.md](FINAL_RUN.md) içindedir. Dondurulmuş ayarların hiçbiri değişmez: modeller ve digest'leri, `math-solution-v3`, doğrulayıcı sürümü 3, `meb-yks` 1.0.0, sıcaklık 0.7, 3 tekrar (seed 0, 1, 2), 1024 token, 120 sn zaman aşımı ve bağlam 4096.

- Modeller `ollama pull` ile değil, ön denemedeki dosyalar taşınarak kurulur. Koşudan önce `scripts.preflight_final` digest'leri `v2-pilot.json` ile karşılaştırır. Ayrıca her modelin GPU'ya tamamen yüklendiğini ve bağlamın 4096 olduğunu denetler.
- GPU, sürücü ve Ollama sürümü `experiments/results/v2-final-environment.json` dosyasına yazılır.
- Seçim kuralındaki 8 GB koşulu model seçimini belirledi. Final donanımı bu seçimi değiştirmez.
- Süre ölçümleri (medyan, p95) donanıma bağlıdır ve ön denemeyle doğrudan karşılaştırılmaz. Aynı seed farklı GPU'da kayan nokta farkı nedeniyle farklı metin üretebilir. Bu yüzden ön deneme ile final arasında tekrar düzeyinde karşılaştırma yapılmaz.

## Sürüm notu 2: final koşusunda gerçekleşenler (15 Aralık 2026)

Final koşusu 1 Aralık 2026'da tamamlandı (deney `3ff0253d-0c71-4878-b631-285a179246a6`, 14 940 / 14 940 deneme). Sonuçlar: [reports/v2_final.md](../reports/v2_final.md). Dondurulmuş ayarların hiçbiri değişmedi. Sürüm notu 1'den sapmalar:

- Modeller dosya olarak taşınmadı, 5090'da `ollama pull` ile alındı. Ön denetim beş modelin digest'inin `v2-pilot.json` ile aynı olduğunu doğruladı (`v2-final-environment.json`).
- Ollama sürümü 0.40.17 (ön deneme 0.40.16). Ön denetim bunu engelleyici olmayan uyarı olarak kaydetti.
- Koşu 8 367. denemeden sonra PostgreSQL bağlantı zaman aşımıyla durdu ve aynı deney `--resume` ile sürdürüldü. Her (soru, model, seed) üçlüsü ham kayıtta tam bir kez geçer.
- 1 deneme HTTP 500 aldı (`provider_error`). Yeniden denenmedi.

Raporda protokol dışı olarak yalnız keşifsel bir doğrulayıcı duyarlılık kontrolü yer alır; ana sonuçları değiştirmez.
