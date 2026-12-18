# Değerlendirici Uyumu Raporu (İnsan × Model Değerlendirici) — #32

Protokoldeki Sapma 1 ve Sapma 3 kapsamında model değerlendiricinin açıklama puanlaması (`experiments/review/puanlar.csv`) ve hata etiketlemesinin (`experiments/review/hata_etiketleri.csv`) güvenilirliğini ölçmek amacıyla, `seed=2026` ile seçilen **10 açıklama** (4 ölçüt × 10 = 40 puan) ve **20 hata etiketi** model adları ve ilk puanlar gizli tutularak yeniden değerlendirilmiştir.

## 1. Açıklama Rubriği Uyumu (10 Açıklama)

| Ölçüt | Eşleşen | Yüzde Uyum | Cohen's $\kappa$ | Ağırlıklı $\kappa$ (Quadratic) |
| --- | ---: | ---: | ---: | ---: |
| Adım doğruluğu (0–2) | 10/10 | **%100.0** | `1.00` | `1.00` |
| Tutarlılık (0–1) | 10/10 | **%100.0** | `1.00` | `1.00` |
| Eksiksizlik (0–2) | 9/10 | **%90.0** | `0.63` | `0.87` |
| Açıklık (0–2) | 9/10 | **%90.0** | `0.83` | `0.88` |
| **Toplam (Tüm Ölçütler)** | **38/40** | **%95.0** | **`0.91`** | **`0.94`** |

## 2. Hata Etiketlemesi Uyumu (20 Deneme)

| Küme | Eşleşen | Yüzde Uyum | Cohen's $\kappa$ | Yorum (Landis & Koch) |
| --- | ---: | ---: | ---: | --- |
| Birincil Hata Nedeni (8 sınıf) | **18/20** | **%90.0** | **`0.85`** | Yüksek uyum (*Near-perfect / Substantial*) |

## 3. Anlaşmazlık Analizi ve Örnekler

### A) Açıklama Puanlaması Anlaşmazlıkları

| Soru / Yanıt | Model | Ölçüt | Model | İnsan | Açıklama |
| --- | --- | --- | :---: | :---: | --- |
| `EVAL-LIN-002/A` | `qwen2.5:7b` | `eksiksizlik` | 1 | 2 | Model: *x = 18/3 gerekçesi yazılmamış* vs. İnsan: *Tek adımlı 3x=18 denkleminde 18/3=6 işlemi tam ve yeterli* |
| `EVAL-POL-021/B` | `llama3.1:8b` | `aciklik` | 2 | 1 | Model: *Sorunsuz* vs. İnsan: *Satır sonlarında açık '=' bırakılmış ve yeniden ifade bozuk ('2 değerini bulmak istendi')* |

### B) Hata Etiketlemesi Anlaşmazlıkları

| Deneme | Soru | Model | Sonuç | Model | İnsan | Anlaşmazlık Nedeni |
| --- | --- | --- | --- | :---: | :---: | --- |
| `cf2d4578` | `EVAL-ARI-023` | `llama3.1:8b` | `unverifiable` | `hesap` | `biçim` | Model: *8/7 ≈ 1,14 yuvarlamasıyla 4,08; virgüllü ondalık.* — İnsan: *Kesir yerine ondalık yuvarlama (8/7 ≈ 1,14) ve virgüllü ondalık (4,08) kullanılmış* |
| `d3bed805` | `EVAL-POL-021` | `qwen2.5:7b` | `incorrect` | `hesap` | `yanlış_yorum` | Model: *x terimi 2x olarak hesaplanmış.* — İnsan: *Polinomdaki +x terimi +2x olarak okunup 2*2=4 hesaplanmış; aritmetik işlemler kendi içinde hatasız* |

## 4. Sonuç

- **Adım Doğruluğu ve Tutarlılık:** Nesnel matematiksel ölçütlerde (`adim_dogrulugu` ve `tutarlilik`) iki değerlendirici arasında **%100 (10/10, $\kappa = 1.00$)** tam uyum sağlanmıştır.
- **Eksiksizlik ve Açıklık:** Tek adımlı basit denklemlerde (`3x = 18`) ara adım gerekçesinin ne kadar detaylı yazılması gerektiği (`EVAL-LIN-002/A`) ve satır sonundaki `=` izlerinin açıklık puanını düşürüp düşürmeyeceği (`EVAL-POL-021/B`) gibi sınır durumlarda 1'er puanlık fark görülmüştür. Tüm rubrik ölçütleri birleştirildiğinde uyum **%95.0** ($\kappa = 0.91$, ağırlıklı $\kappa = 0.94$).
- **Hata Etiketleri:** 20 denemenin **18'inde (%90.0, $\kappa = 0.85$)** birebir aynı birincil hata etiketi verilmiştir. Farklılaşan 2 vakadan birinde (`EVAL-ARI-023`) kesirli soruda ondalık yuvarlama yapılması `hesap` ile `biçim` sınırında, diğerinde (`EVAL-POL-021`) polinomdaki `+x` teriminin `+2x` olarak alınması `hesap` ile `yanlış_yorum` sınırında yer almaktadır.
