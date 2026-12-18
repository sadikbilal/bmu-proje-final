# v3 Protokolü: Yerel kademeli çözücü (ön kayıt)

**Durum:** 18 Aralık 2026'da, test bölümünde hiçbir deneme yapılmadan donduruldu.
v2 sonuçları ([reports/v2_final.md](../reports/v2_final.md)) değişmez; v3 ayrı raporlanır.

## Amaç

v2'de en iyi model `meb-yks` üzerinde %31.8'de kaldı. v3, aynı küme ve aynı doğrulayıcıyla,
yalnız yerel modellerle (tek RTX 5070 Ti 16 GB, 64 GB RAM, ücretli API yok) ulaşılabilecek
doğruluğu ve süreyi ölçer. Seçim cevap anahtarı kullanmadan yapılır; böylece aynı sistem
anahtarı olmayan canlı sorularda da çalışır.

## Bölümler

`scripts/split_meb.py` → `data/meb-yks/splits-v1.json` (küme SHA-256 dosyada):

| Bölüm | Soru | Kural |
|---|---:|---|
| test | 294 | `MEB-26T11`–`15` ve `MEB-26A11`–`15` kitapçıkları |
| dev | 702 | geri kalanı |
| tune100 / tune20 | 100 / 20 | dev içinden konu × zorluk oranlı, tohum 2026 |

Ayarlar yalnız `tune20` ve `tune100` üzerinde seçildi. Test bölümü yalnız bu protokolle bir
kez koşulur; sonuçlardan sonra ayar değiştirilirse yeni sürüm olarak raporlanır.

## Sistem

1. **Aşama 1:** `gpt-oss:latest` (20.9B MoE, MXFP4, digest `f38aa0c53da5`), düşünme `medium`,
   prompt `math-solution-v4`, sıcaklık 0.7, seed 0, 1, 2 (3 bağımsız çözüm), çıktı sınırı
   8192 token, bağlam 12288.
2. **Karar:** Üç cevap doğrulayıcının eşitlik kuralına göre aynı kümedeyse (oybirliği) bu
   cevap kabul edilir, güven = `yüksek`.
3. **Aşama 2:** Oybirliği yoksa (farklı cevap, geçersiz yanıt veya kesilme dahil) soru
   `qwen3.6:35b-a3b` modeline gider (34.7B MoE, Q4_K_M GGUF, digest `d5158478c8d9`; düşünme
   açık, aynı prompt, sıcaklık 0.7, seed 0, çıktı sınırı 12288, bağlam 16384). Bu modelin
   cevabı son cevaptır; güven = `orta` (aşama 1 cevaplarından biriyle aynıysa) veya `düşük`.
   Aşama 2 de geçerli cevap vermezse (kesilme, bozuk JSON) aşama 1'in en çok oy alan cevabı
   kullanılır, güven = `düşük` (test sonuçları görülmeden, 18 Aralık'ta eklendi).

Ollama 0.40.21, `OLLAMA_NUM_PARALLEL=4`, `OLLAMA_FLASH_ATTENTION=1`,
`OLLAMA_KV_CACHE_TYPE=q8_0`, 4 eşzamanlı istek. Doğrulayıcı sürümü 3 (değişmedi).
`math-solution-v4` SHA-256: `a380c5f81a4810a8e3db4537f6a46a6f2519d0fa62e15892edde71992f9a86cc`.

## Ölçümler

- Birincil: test bölümünde kademeli sistemin doğruluğu (doğru / 294), soru düzeyinde
  bootstrap %95 GA.
- İkincil: yalnız aşama 1'in ilk örneği (`tek`), aşama 1 üç örnek oylaması, aktarılan soru
  oranı, güven düzeyine göre doğruluk, soru başına ortalama duvar saati süresi.
- Karşılaştırma: v2 final koşusunun aynı 294 sorudaki model doğrulukları (koşu yeniden
  yapılmaz, `experiments/results/v2-final.csv` alt kümesi).

## Ayar bulguları (dev, raporlanacak ama test sonucu değildir)

| Ayar (tune20, 1 örnek) | Doğru |
|---|---:|
| `gpt-oss` medium, v3 prompt | 13/20 |
| `qwen3:8b` düşünme açık, v3 | 13/20 |
| `gemma4:12b` düşünme açık, v3 | 14/20 (5 kesilme) |
| `qwen3.6:35b-a3b` düşünme açık, v3 | 17/20 |

tune100, v4 prompt: `gpt-oss` tek örnek 80/100, üç örnek oylaması 89–90/100; oybirliği olan
72 sorunun %94.4'ü doğru; kalan 28 soru `qwen3.6`'ya aktarıldığında kademe 94/100, soru
başına ~29 sn.
