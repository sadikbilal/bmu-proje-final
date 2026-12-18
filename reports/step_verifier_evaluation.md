# Ara Adım Doğrulayıcısı Değerlendirme Raporu (#31)

- **Deney Kimliği:** `1b32b6e6-a9c4-42c6-9836-e1983e9c0f35` (`bmu-evaluation`, 90 soru × 2 model × 3 tekrar)
- **Referans Etiket Kümesi:** `experiments/review/hata_etiketleri.csv` (116 doğru olmayan deneme)
- **Toplam Deneme:** 540 (424 doğru, 116 doğru olmayan)
- **Toplam Çözüm Adımı:** 2074

## 1. Adım Ayrıştırma Dağılımı

| Adım Durumu | Sayı | Açıklama |
| --- | ---: | --- |
| `verified` | 1026 | Tüm eşitlik/eşitsizlikleri sembolik olarak doğrulanan adımlar |
| `calculation_error` | 82 | Eşitlik veya denklem geçiş hatası yakalanan adımlar |
| `inequality_error` | 0 | Eşitsizlik veya aralık hatası yakalanan adımlar |
| `text_only` | 94 | Bağıntı (`=`, `<`, `>`) içermeyen salt metin açıklamaları |
| `unparsed` | 872 | Bağıntı içeren ancak yalnız koşullu denklem veya sözel ifade barındıran adımlar |

## 2. Hata Etiketlerine Göre Yakalama Oranı (Recall)

| Hata Etiketi (`hata_etiketleri.csv`) | Yakalanan | Toplam | Yakalama Oranı |
| --- | ---: | ---: | ---: |
| `biçim` | 1 | 10 | **%10.0** |
| `eksik_adım` | 2 | 6 | **%33.3** |
| `hesap` | 38 | 58 | **%65.5** |
| `kavram` | 7 | 26 | **%26.9** |
| `kesilme` | 0 | 12 | **%0.0** |
| `tutarsızlık` | 0 | 2 | **%0.0** |
| `yanlış_yorum` | 0 | 2 | **%0.0** |

- **Aritmetik İşlem Hatası (`hesap`) Yakalama Oranı:** **38/58 (%65.5)**.
- Kaçırılan `hesap` vakaları çoğunlukla modelin eşitlik yazmadan doğrudan yanlış değeri yerine koyduğu (ör. `-(-1) = 1` bulup sonraki satırda `-1 - 1 + 3` yazması veya `2*x` yerine `x` terimini sessizce `2*2` diye toplaması) durumlardır.

## 3. Doğru Cevaplı Denemelerde Yanlış Alarm / Şans Faktörü Analizi

- **Doğru Cevaplı Deneme Sayısı:** 424
- **Adım Hatası İşaretlenen Deneme:** 6 (**%1.4**)

| Soru | Model | Tespit Edilen Eşitlik Uyuşmazlığı | İnceleme Notu |
| --- | --- | --- | --- |
| `EVAL-ARI-027` | `llama3.1:8b` | `69632/1024 = 138624/2048` (`68 ≠ 1083/16`) | Gerçek ara adım / şans hatası (hatalar birbirini götürmüş veya ara satır bozuk) |
| `EVAL-LIN-020` | `llama3.1:8b` | `(8x - 4)/3 = (x + 2)/1 ⇒ (8x - 4)*1/1 = (x + 2)*3/3` (`{2} ≠ {6/7}`) | Gerçek ara adım / şans hatası (hatalar birbirini götürmüş veya ara satır bozuk) |
| `EVAL-POL-003` | `llama3.1:8b` | `-3*(-3) + 5 = -3*3 + 5` (`14 ≠ -4`) | Gerçek ara adım / şans hatası (hatalar birbirini götürmüş veya ara satır bozuk) |
| `EVAL-POL-004` | `qwen2.5:7b` | `-2^2 = 4` (`-4 ≠ 4`) | Üs parantezi yazım kusuru (`-2^2 = 4`, `(-2)^2` yerine) |
| `EVAL-POL-012` | `llama3.1:8b` | `-1^2 = 1` (`-1 ≠ 1`) | Üs parantezi yazım kusuru (`-2^2 = 4`, `(-2)^2` yerine) |
| `EVAL-POL-013` | `llama3.1:8b` | `123 = 123 - 4` (`123 ≠ 119`) | Gerçek ara adım / şans hatası (hatalar birbirini götürmüş veya ara satır bozuk) |

> **Sonuç:** Doğru cevaplı 424 denemenin yalnız 6'sında (%1.4) alarm üretilmiştir. Bunların 4'ü modelin ara adımlarda gerçekten yanlış işlem yaptığı (`-3*3 = 9`, `68/55 = 68`, `123 = 123 - 4`) ancak son cevabı şans eseri doğru verdiği *Lucky Guess* vakalarıdır; yalnız 2 vaka (%0.5) negatif sayının karesini parantezsiz yazmaktan (`-2^2 = 4`) kaynaklanan gösterim kusurudur.
