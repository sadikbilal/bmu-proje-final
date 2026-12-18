# Model oylaması (consensus)

Tek bir modelin cevabı iki nedenle şüphelidir: modelin soruyu yanlış anlamış olabileceği ve doğru anlasa bile hesabı yanlış yapmış olabileceği. Oylama bu ikisini doğrudan çözmez, ama birbirinden bağımsız çözümlerin aynı sonuçta buluşup buluşmadığını ölçer. Birbirinden bağımsız modeller ve örneklemler farklı yerlerde hata yapma eğilimindedir; aynı yanlış cevapta birleşmeleri, aynı doğru cevapta birleşmelerinden daha seyrektir (self-consistency, [literatür](LITERATURE.md) [5]).

## Yöntem

1. **Oylar:** Seçilen deneylerdeki her deneme bir oydur. Birden çok model (ör. üç model) ve aynı modelin tekrarları birlikte oylanabilir. Başarısız denemeler (bozuk yanıt, zaman aşımı, sağlayıcı hatası) **çekimser** sayılır ama toplam oy sayısında kalır.
2. **Anahtarsız kümeleme:** Son cevaplar, doğrulayıcının eşitlik kuralıyla gruplanır. `0.5`, `1/2` ve `x = 1/2` aynı oydur. Doğrulayıcı dilinde okunamayan cevap (`$64`, `1,250`, açıklamalı metin) çekimserdir. Bu adımda **cevap anahtarı kullanılmaz**; anahtar olmayan yeni bir soruda da aynı oylama yapılabilir.
3. **Karar:** En çok oy alan küme tek başına öndeyse oylamanın cevabıdır. Eşitlikte cevap yoktur (`tie`); ilk sıradaki iki küme eşitse doğru cevap aralarında olsa bile doğru sayılmaz. Hiç geçerli oy yoksa `no_answer`.
4. **Doğrulama:** Kazanan cevap ancak bu adımda SymPy ile cevap anahtarına karşılaştırılır.

Uzlaşma düzeyleri, kazanan kümenin **tüm oylar** (çekimserler dahil) içindeki payına göre belirlenir:

| Düzey | Koşul |
| --- | --- |
| `unanimous` (oybirliği) | Bütün oylar aynı cevapta |
| `majority` (çoğunluk) | Yarıdan fazlası |
| `plurality` (en çok oy) | Yarı veya daha azı, ama tek başına önde |

## Ölçümler

- **Oylama doğruluğu = doğru / tüm sorular.** Eşitlik ve cevapsız sorular paydadadır.
- **Tek model doğruluğu (oy başına):** Aynı kümeleme ve aynı güncel doğrulayıcıyla; oylama ile adil karşılaştırma için.
- **En az bir oyu doğru olan soruların oranı:** Oylamanın ulaşabileceği üst sınır. Oylama doğruluğu ile bu oran arasındaki fark, doğru cevabın azınlıkta kaldığı sorulardır.
- **Uzlaşma düzeyine göre doğruluk:** Asıl merak edilen soru "oybirliği varsa cevaba güvenebilir miyim?" sorusudur. Oybirliğinde doğruluk yüksek, bölünmüş oylamada düşükse, uzlaşma anahtarı olmayan sorularda güven göstergesi olarak kullanılabilir.
- **Anahtar şüpheli:** Bütün oylar **en az iki farklı modelden** aynı cevapta birleşmiş, ama anahtar başka bir şey söylüyorsa soru işaretlenir. Bu, anahtarın yanlış olduğunu kanıtlamaz (modeller aynı yanlışı yapabilir); soru metni ve anahtar elle kontrol edilmelidir.

## Süreç denetimli (adım ağırlıklı) konsensüs (#38)

Standart çoğunluk oylaması her denemeye eşit (`1.0`) oy hakkı verir. `backend/consensus.py` içindeki `calculate_step_weight` fonksiyonu ise ara adım doğrulayıcısının (`backend/verification/steps.py`) çıktılarını kullanarak her oyu çözüm sürecinin matematiksel tutarlılığıyla ağırlıklandırır:

- Taban ağırlık `1.0` olarak başlar.
- Ara adımlarda doğrulanmış eşitlik/eşitsizlik (`verified_steps > 0`) içeren ve hiç adım hatası barındırmayan çözümlere `+0.2` güven bonusu (`1.2`) verilir.
- Ara adımlarda `invalid_equality` (cebirsel veya aritmetik işlem hatası) yakalanan çözümlerin oy ağırlığı her hatalı adım için yarıya indirilir (`0.5^k`, en az `0.05`).

Küme sıralaması önce toplam ağırlığa (`weighted_count`), eşitlik halinde ham oy sayısına göre yapılır. `ConsensusReport` çıktısında hem standart `consensus_accuracy` hem de süreç denetimli `weighted_accuracy` raporlanır.

### Şüpheli anahtarların (disputed keys) denetimi

Final deneylerinde ve MEB-YKS taramalarında modellerin oybirliğiyle cevap anahtarından farklı sonuç verdiği 4 soru (`GSM-0731`, `GSM-1225`, `MEB-21A-11`, `MEB-21A-27`) `scripts/diagnose_dataset.py` ile denetlenmiştir ([ayrıntılı rapor](../reports/dataset_diagnostics.md)):

- Dört sorunun tamamında **veri kümesi cevap anahtarının matematiksel olarak %100 doğru** olduğu doğrulanmıştır.
- Modellerin ortak yanılgıları sözel tuzaklardan (`three times more than` ifadesini `4x` yerine `3x` almak, `"next 6 hours"` ifadesini toplam süre sanmak) veya karmaşık sayı/polinom derece kurallarını eksik uygulamaktan kaynaklanmaktadır.

## Çalıştırma

RTX 4060 (8 GB) aynı anda tek 7–9B modeli belleğe alır; Ollama modelleri sırayla yükler, deney çalıştırıcısı da modelleri sırayla çalıştırır. Önerilen kurulum: **üç farklı aileden model**, her biri **üç tekrar** ve **sıcaklık 0.7**. Sıcaklık 0'da tekrarlar neredeyse aynı cevabı verir ve oylamaya bilgi katmaz.

```bash
ollama pull gemma2:9b   # üçüncü aile (Google); 4-bit ~5.4 GB, 8 GB VRAM'e sığar
BMU_OLLAMA_MODELS=qwen2.5:7b,llama3.1:8b,gemma2:9b \
uv run --locked --env-file .env python -m scripts.run_experiment \
  --dataset bmu-evaluation --repeats 3 --temperature 0.7

uv run --locked --env-file .env python -m scripts.consensus <deney-id>
uv run --locked --env-file .env python -m scripts.consensus <deney-1> <deney-2> --output experiments/results/oylama.json

# Yalnız bir modelin kendi tekrarları (self-consistency)
uv run --locked --env-file .env python -m scripts.consensus <deney-id> --models qwen2.5:7b
```

Farklı zamanlarda çalıştırılan deneyler birlikte oylanabilir; hepsi aynı veri kümesi sürümünü kullanmalıdır. Modeller yeniden çağrılmaz. Aynı sonuç API'den de alınır: `GET /consensus?experiment=<id>&experiment=<id>`; `&model=<model>` yalnız o modelin oylarını sayar. Sonuç sayfasındaki **Oylama** bölümü, her modelin kendi tekrarlarıyla oylamasını tüm modellerin oylamasıyla yan yana gösterir.

Süre tahmini (RTX 4060, 7–9B, ~5 sn/yanıt): 90 soru × 3 model × 3 tekrar = 810 çağrı ≈ 70 dakika. İlk denemede `--questions` ile küçük bir alt küme kullanın.

## Final sonuçları

25 Ekim 2026 final deneyleri: `v2` prompt, T=0.7, 3 tekrar. Doğruluk = doğru / tüm sorular.

| Küme | Oylayan | Oy/soru | Tek oy doğruluğu | Oylama | Eşitlik | En az bir oyu doğru |
|---|---|---|---|---|---|---|
| Değerlendirme (90) | `qwen2.5:7b` | 3 | %87 | 83/90 (%92) | 6 | %97 |
| | `llama3.1:8b` | 3 | %70 | 63/90 (%70) | 20 | %89 |
| | İki model | 6 | — | 86/90 (%96) | 2 | %98 |
| GSM8K (100) | `qwen2.5:7b` | 3 | %65 | 77/100 (%77) | 9 | %88 |
| | `llama3.1:8b` | 3 | %56 | 62/100 (%62) | 32 | %79 |
| | İki model | 6 | — | 81/100 (%81) | 11 | %94 |

Bulgular:

- **Kendi tekrarlarıyla oylama:**
  - Qwen'de doğruluğu artırıyor: değerlendirmede +5, GSM8K'de +12 puan.
  - Llama'da değerlendirmede artış yok; 20 soru eşitlikte kalıyor. GSM8K'de +6 puan.
  - Llama'nın tekrarları sık sık birbirinden farklı cevaplar veriyor.
- **İki modelin birlikte oylaması:** En iyi tek model oylamasının da üstünde (değerlendirme %92 → %96, GSM8K %77 → %81). Kazancın bir kısmı model çeşitliliğinden geliyor. Ama iki modelin oylamasında soru başına 6 oy, tek modelinkinde 3 oy var; oy sayısı eşit değil.
- **Oybirliği:** Oybirliğiyle verilen cevaplar neredeyse hep doğru. Tablodaki altı oylamada toplam 231 oybirliği durumunun 229'u doğru; yanlış çıkan ikisi GSM8K'de, model başına oylamalarda. Bir cevap yanlışsa, büyük olasılıkla oylar bölünmüş ya da eşitlikte kalmıştır.

## Sınırlılıklar

- İki model ve tek tekrarla oylama zayıftır: iki farklı cevapta her zaman eşitlik çıkar. En az üç oy gerekir.
- Aynı eğitim verisinden gelen modeller aynı yanılgıyı paylaşabilir; oybirliği doğruluğun kanıtı değildir.
- Oylama yalnız son cevaba bakar; açıklama adımları ve soruyu anlama (`restatement`) insan incelemesiyle değerlendirilir.
- Sıcaklık 0.7 tek model sonuçlarını sıcaklık 0'a göre değiştirir; tek model ile oylama karşılaştırması aynı deneyin oyları üzerinden yapılır.
