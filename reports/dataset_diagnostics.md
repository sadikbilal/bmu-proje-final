# Veri Kümesi Zorluk, Hata ve Akıl Yürütme Teşhis Raporu

- **Oluşturulma Tarihi:** 2026-10-28 13:37:48 UTC
- **Kapsam:** Tümü
- **Toplam Soru Sayısı:** 1240
- **İncelenen Deney:** 162 adet
- **Toplam Deneme (Attempt):** 1855 adet

---

## 1. Veri Kümesi Dağılımı ve Meta-Veri Sağlığı

### Konu Dağılımı
| Konu | Soru Sayısı | Yüzde |
| :--- | :---: | :---: |
| `number_problems` | 201 | %16.2 |
| `geometry` | 199 | %16.0 |
| `calculus` | 116 | %9.4 |
| `word_problem` | 100 | %8.1 |
| `counting_probability` | 89 | %7.2 |
| `divisibility` | 81 | %6.5 |
| `polynomials_quadratics` | 81 | %6.5 |
| `sequences` | 43 | %3.5 |
| `arithmetic` | 40 | %3.2 |
| `linear_equation` | 40 | %3.2 |
| `polynomial` | 40 | %3.2 |
| `percent_profit` | 40 | %3.2 |
| `exponents_roots` | 39 | %3.1 |
| `trigonometry` | 39 | %3.1 |
| `functions` | 37 | %3.0 |
| `logarithms` | 29 | %2.3 |
| `absolute_inequality` | 26 | %2.1 |

### Zorluk Seviyesi Dağılımı
| Zorluk | Soru Sayısı | Yüzde |
| :--- | :---: | :---: |
| `medium` | 610 | %49.2 |
| `hard` | 549 | %44.3 |
| `easy` | 81 | %6.5 |

### Cevap Türü Dağılımı
| Tür | Soru Sayısı | Yüzde |
| :--- | :---: | :---: |
| `integer` | 1011 | %81.5 |
| `rational` | 187 | %15.1 |
| `algebraic` | 42 | %3.4 |

---

## 2. Model Başarım ve Akıl Yürütme Güvenilirliği

| Model | Toplam Deneme | Doğruluk |
| :--- | :---: | :---: |
| `qwen2.5:7b` | 881 | %72.5 |
| `llama3.1:8b` | 871 | %60.2 |
| `mock-v1` | 36 | %83.3 |
| `qwen3:8b` | 17 | %47.1 |
| `gemma3:4b` | 16 | %25.0 |
| `mistral:7b` | 12 | %0.0 |
| `deepseek-r1:8b` | 8 | %12.5 |
| `qwen2-math:7b` | 7 | %0.0 |
| `bazobehram/turkish-gemma-9b-t1` | 7 | %28.6 |

### Akıl Yürütme Sağlamlığı (Reasoning Soundness)
- **Gerçek Sağlam Akıl Yürütme (Adımlar Doğru + Sonuç Doğru):** `1185` (%71.1)
- **Şans Faktörü / Lucky Guess (Adımlarda Hata Var + Sonuç Doğru):** `23` (%1.4)
- **Adım Düzeyinde İşlem Hatası Sayısı:** `129`
- **Kavramsal / Modelleme Hatası:** `459`

---

## 3. Şüpheli / Çelişkili Cevap Anahtarları (Disputed Keys)
> **Önemli Not:** Aşağıdaki sorularda 2 veya daha fazla bağımsız model aynı son cevapta birleşmiş fakat veri kümesindeki cevap anahtarı ile uyuşmamıştır. İnsan denetimi sonucunda bu 4 sorunun da cevap anahtarının **%100 doğru olduğu**, modellerin aynı kavramsal tuzağa (ortak yanılsama / *shared hallucination*) düştüğü doğrulanmıştır.

| Soru ID | Konu | Anahtar | Modellerin Ortak Yanıtı | Model Sayısı | Modeller | İnsan Denetimi |
| :--- | :--- | :---: | :---: | :---: | :--- | :--- |
| `GSM-0731` | `word_problem` | `1` | `3` | 2 | qwen2.5:7b, llama3.1:8b | Anahtar doğru (1 kutu = 3 paket × 8 = 24); modeller kutu yerine paket sayısını (3) döndürmüş. |
| `GSM-1225` | `word_problem` | `3` | `4` | 2 | qwen2.5:7b, llama3.1:8b | Anahtar doğru (5 kişi × 2 = 10 ikram ⇒ 4c - 2 = 10 ⇒ c = 3); modeller kişi sayısını yanlış yorumlamış. |
| `MEB-21A-11` | `counting_probability` | `7/256` | `1/512` | 2 | qwen3:8b, gemma3:4b | Anahtar doğru ((9 + 4 + 1) / 2^9 = 14/512 = 7/256); modeller yalnız 3×3 kareyi (1/512) saymış. |
| `MEB-21A-27` | `calculus` | `1/2` | `-2` | 2 | gemma3:4b, bazobehram/turkish-gemma-9b-t1 | Anahtar doğru (çarpım türevinden -1 = -2 + 2f'(1) ⇒ f'(1) = 1/2); modeller türevde işaret hatası yapmış. |

---

## 4. En Zor Sorular (En Düşük Model Başarımı)

### 1. MEB-21A-02 (`meb-yks`)
- **Konu:** `exponents_roots` | **Zorluk:** `hard` | **Başarım:** `0/9` (%0)
- **Beklenen Cevap:** `42`
- **Soru Özeti:** *"n · 2^n − 1 şeklinde ifade edilen sayılara Woodall sayıları, n · 2^n + 1 şeklinde ifade edilen sayılara Cullen sayıları denir (n pozitif tam sayı). Musa en büyü..."*
- **Model Yanıtları:**
  - `qwen2.5:7b`: `user:14` (unverifiable)
  - `qwen3:8b`: `99 · 2^99 − 10 · 2^10 + 2` (unverifiable)
  - `gemma3:4b`: `510` (incorrect)

### 2. EVAL-POL-028 (`bmu-evaluation`)
- **Konu:** `polynomial` | **Zorluk:** `hard` | **Başarım:** `0/8` (%0)
- **Beklenen Cevap:** `265/108`
- **Soru Özeti:** *"P(x) = -(5/2)x^3 + (5/2)x^2 + (5/4)x + 5/4 polinomu için P(2/3) değerini bulunuz."*
- **Model Yanıtları:**
  - `qwen2.5:7b`: `475/432` (incorrect)
  - `llama3.1:8b`: `55/27` (incorrect)

### 3. GSM-0589 (`gsm8k-sample`)
- **Konu:** `word_problem` | **Zorluk:** `easy` | **Başarım:** `0/8` (%0)
- **Beklenen Cevap:** `15`
- **Soru Özeti:** *"If Martin eats Cheerios every day for breakfast, he'll lose 1.25 pounds/week. If he eats donuts every day for breakfast, he'll gain 1.75 pounds/week. What will ..."*
- **Model Yanıtları:**
  - `qwen2.5:7b`: `2.5` (incorrect)
  - `llama3.1:8b`: `5` (incorrect)

### 4. GSM-1029 (`gsm8k-sample`)
- **Konu:** `word_problem` | **Zorluk:** `hard` | **Başarım:** `0/8` (%0)
- **Beklenen Cevap:** `34`
- **Soru Özeti:** *"As Sally walked to school, she was holding the strings to 25 red balloons, 7 green balloons, and 12 yellow balloons. Suddenly, a gust of wind caused 40% of the ..."*
- **Model Yanıtları:**
  - `qwen2.5:7b`: `27` (incorrect)
  - `llama3.1:8b`: `12` (incorrect)

### 5. GSM-1137 (`gsm8k-sample`)
- **Konu:** `word_problem` | **Zorluk:** `medium` | **Başarım:** `0/8` (%0)
- **Beklenen Cevap:** `68`
- **Soru Özeti:** *"Donny can only drink water if it's at least 40 degrees. He has two mugs of water. One mug is 33 degrees. The other is an unknown temperature. If he pours 4 ounc..."*
- **Model Yanıtları:**
  - `qwen2.5:7b`: `s68` (unverifiable)
  - `llama3.1:8b`: `40` (incorrect)

### 6. MEB-21A-11 (`meb-yks`)
- **Konu:** `counting_probability` | **Zorluk:** `hard` | **Başarım:** `0/8` (%0)
- **Beklenen Cevap:** `7/256`
- **Soru Özeti:** *"1'den 9'a kadar numaralandırılmış dokuz eş kare 3 × 3'lük bir kare ızgara oluşturmaktadır (üst sıra 1, 2, 3; orta sıra 4, 5, 6; alt sıra 7, 8, 9). Bu karelerin ..."*
- **Model Yanıtları:**
  - `qwen2.5:7b`: `0.001953125` (incorrect)
  - `llama3.1:8b`: `1/256` (incorrect)
  - `qwen3:8b`: `1/512` (incorrect)
  - `gemma3:4b`: `1/512` (incorrect)
  - `mistral:7b`: `Bu işlemin sonunda boyalı karelerin tamamının içi dolu bir kare şekli oluşturma olasılığı 0% (yani olasılığı yoktur). Bu durum, 1, 3, 5, 7 ve 9 küpüne karşın 4, 6 ve 8 küpüne ait olan çift sayıların bulunması nedeniyle oluşur.` (unverifiable)
  - `qwen2-math:7b`: `0.017578125` (incorrect)

### 7. MEB-21A-27 (`meb-yks`)
- **Konu:** `calculus` | **Zorluk:** `hard` | **Başarım:** `0/8` (%0)
- **Beklenen Cevap:** `1/2`
- **Soru Özeti:** *"∫ x · f(x) dx = (x^2 + 1) · f(x) ve f(1) = −1 olduğuna göre f'(1) değeri kaçtır?"*
- **Model Yanıtları:**
  - `qwen2.5:7b`: `0` (incorrect)
  - `qwen3:8b`: `-0.5` (incorrect)
  - `gemma3:4b`: `-2` (incorrect)
  - `deepseek-r1:8b`: `\frac{1}{2}` (unverifiable)
  - `mistral:7b`: `-1` (incorrect)
  - `qwen2-math:7b`: `f'(1) = 1/2` (unverifiable)
  - `bazobehram/turkish-gemma-9b-t1`: `-2` (incorrect)

### 8. MEB-26A09-37 (`meb-yks`)
- **Konu:** `geometry` | **Zorluk:** `hard` | **Başarım:** `0/8` (%0)
- **Beklenen Cevap:** `44`
- **Soru Özeti:** *"O merkezli, [OA] ve [OC] dik yarıçaplarına sahip bir çeyrek çember veriliyor. B noktası çember yayı üzerinde, D noktası [OC] yarıçapının orta noktasıdır. [AB] ⊥..."*
- **Model Yanıtları:**
  - `qwen2.5:7b`: `128*sqrt(5)/5` (incorrect)
  - `llama3.1:8b`: `32` (incorrect)
  - `qwen3:8b`: `45` (incorrect)
  - `gemma3:4b`: `16*sqrt(2) + 8*sqrt(6)` (incorrect)
  - `mistral:7b`: `Alani` (unverifiable)
  - `qwen2-math:7b`: `40` (incorrect)
  - `bazobehram/turkish-gemma-9b-t1`: `0` (incorrect)

### 9. DEV-POL-009 (`bmu-development`)
- **Konu:** `polynomial` | **Zorluk:** `hard` | **Başarım:** `0/5` (%0)
- **Beklenen Cevap:** `24`
- **Soru Özeti:** *"P(x) = x^4 - 2x^3 + x - 6 polinomu için P(-2) değerini bulunuz."*
- **Model Yanıtları:**
  - `qwen2.5:7b`: `x = -2 için P(x) = 16` (unverifiable)
  - `llama3.1:8b`: `16` (incorrect)

### 10. MEB-21A-06 (`meb-yks`)
- **Konu:** `polynomials_quadratics` | **Zorluk:** `hard` | **Başarım:** `0/5` (%0)
- **Beklenen Cevap:** `-32`
- **Soru Özeti:** *"x^2 + (3m^2 − 4)x − (m^2 − 13) = 0 denkleminin bir kökü, diğerinin çarpma işlemine göre tersi olduğuna göre denklemin köklerinin toplamı kaçtır?"*
- **Model Yanıtları:**
  - `qwen2.5:7b`: `4 - 3m^2` (unverifiable)
  - `llama3.1:8b`: `sqrt(3m^2 − 39)` (unverifiable)
  - `gemma3:4b`: `4 - 3m^2` (unverifiable)
  - `mistral:7b`: `x1 + x2 + x3 + x4` (unverifiable)

---

## 5. Akademik Tez ve Geliştirme İçin Çıkarımlar
1. **Kör Noktalar:** Calculus ve counting_probability konularında modeller yüksek oranda ortak yanılsamalara (shared hallucinations) düşmektedir.
2. **Çözüm Adımı Doğrulama Zorunluluğu:** Salt son cevaba bakıldığında modellerin yaklaşık %1.4 oranında hatalı ara işlemlerle tesadüfen doğru sonuca ulaştığı ('Lucky Guess') görülmektedir.
3. **Kendi Kendini Düzeltme (Self-Correction):** Tespit edilen işlem hatalarının LLM'e formal eleştiri olarak geri beslenmesi, bu zor sorulardaki kör noktaları önemli ölçüde azaltmaktadır.