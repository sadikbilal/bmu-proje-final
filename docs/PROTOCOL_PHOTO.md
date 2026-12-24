# Fotoğraflı Soru Protokolü

**Durum:** 24 Aralık 2026, 03:25'te, sınav bölümlerinde hiçbir deneme yapılmadan donduruldu.
v2 ve v3 sonuçları değişmez; fotoğraflı sorular ayrı raporlanır.

## Amaç

Akıllı Çözücü (v3) yalnız yazılı soruları çözer. Bu protokol, soru **fotoğraf** olarak
verildiğinde, şekilli "yeni nesil" sorular dahil, yalnız yerel modellerle ne kadar başarı
alındığını ölçer. Karar cevap anahtarı kullanmaz.

## Sorular

Kaynak: MEB OGM Materyal'in yayımladığı "YKS Çıkmış Sorular 2018–2026" kitapları ve MEBİ YKS
denemeleri. Soruların hakları ÖSYM ve MEB'e aittir; soru metni, görseli ve PDF'ler depoya
konmaz, yalnız sonuçlar raporlanır. Sorular PDF'ten otomatik kesildi, cevaplar kitapların kendi
anahtarından alındı. MEBİ anahtarları, daha önce incelenen `meb-yks` havuzuyla ortak 807 soruda
karşılaştırıldı, hepsi aynı çıktı.

| Bölüm | Soru | Kullanım |
|---|---:|---|
| ayar1 | 24 | MEBİ, şekilli görünen sorular; model ve kural seçimi |
| ayar3 | 24 | MEBİ, şekilsiz görünen sorular; metin yolunun denetimi |
| final2026 | 79 | 2026 TYT (40) ve AYT (39) matematik; kurallar donduktan sonra bir kez |
| yedek2025 | 80 | 2025 TYT ve AYT matematik; aynı koşulla, süre yeterse |

AYT 2026'nın bir sorusu otomatik kesimde ayrılamadığı için kümede yok. Bölüm özetleri (sıralı
kimliklerin SHA-256 başı): final2026 `ec1549884e8c82e3`, yedek2025 `8dabb00a1ef03cd5`.

## Sistem

1. **Okuma:** `qwen3.6-gorsel:35b` (v3'ün güçlü modeli Qwen3.6-35B-A3B Q4_K_M ve aynı modelin
   görme parçası `mmproj-F16`) soruyu yazıya döker: metin, şekil, şıklar. Düşünme kapalı.
2. **Şekil yoksa** okunan metin, değişmeyen v3 ile çözülür. Şıklı soruda modelden harf istenir;
   değer gelirse matematiksel eşitlikle şıkka çevrilir, oylama harfler üzerinden yapılır.
3. **Şekil varsa** aynı görsel model doğrudan fotoğrafa bakarak iki bağımsız çözüm üretir
   (tohum 0 ve 1, sıcaklık 0.7). Aynı cevaptalarsa biter, değillerse üçüncü çözümle (tohum 2)
   oylanır. Üçü de farklıysa süresi dolmadan biten çözüm alınır.
4. **Düşünme bütçesi:** Model cevabı yazmaya geçmeden 5000 parça düşünürse durdurulur; kendi
   notları verilip karar istenir.

İstem özetleri (SHA-256 başı): çözüm `b71d8675165ce9cc`, okuma `92d5d5c650981e8a`, notlardan
karar `ca6ce9f8d3538665`. Kod: `backend/photo.py`, ölçüm: `scripts/evaluate_photo.py`.

## Ayar bulguları (sınav sonucu değildir)

| Yöntem, ayar1 (24 soru) | Doğru |
|---|---:|
| `qwen3.6-gorsel:35b`, bütçe 5000, tek çözüm (iki ayrı koşu) | 15 ve 15 |
| `gemma4:26b-a4b-it-qat`, bütçe 6000, tek çözüm (iki ayrı koşu) | 11 ve 12 |
| İki Qwen, ayrışırsa iki Gemma ile oylama | 15 |
| **İki Qwen, ayrışırsa üçüncü Qwen ile oylama (seçilen)** | **17** |

- Şekli yazıya döküp `gpt-oss` ile üç kez çözdürmek ilk 15 soruda 5 doğru verdi (aynı sorularda
  fotoğrafa bakan tek çözüm 10 doğru); yarıda bırakıldı.
- `qwen3.5:9b` düşünürken döngüye girdi, ilk sorularda bırakıldı.
- Bütçeyi 10 000'e çıkarmak zor sorularda ek doğru getirmedi (denenen 8 sorunun 2'si doğru).
- Kural ayar1 üzerinde seçildiği için 17/24 iyimser olabilir; asıl ölçüm sınav bölümleridir.
- ayar3'te 24 fotoğrafın 22'si metin yoluna gitti, 22'si de doğru çözüldü.

## Sürüm notu 1 (24 Aralık, 04:41; yedek2025 koşusundan önce)

final2026 koşusu sürerken iki eksik görüldü. O koşu dondurulan kodla tamamlanır ve sonucu
değiştirilmez. Düzeltmeler yalnız siteye ve yedek2025 koşusuna girer:

- Fotoğraf yolunda model harf yerine değer yazarsa (ör. `242`), değer okunan şıklarla
  eşleştirilip harfe çevrilir. Önceden bu cevap yanlış sayılıyordu.
- Metin yolu hiç cevap üretemezse soru fotoğraf yoluyla da denenir.

Modeller, istemler, bütçe ve oylama kuralı aynıdır. yedek2025 bu düzeltmeler yapılırken
kullanılmadı.

## Sonuçlar

Kayıtlar: `experiments/results/photo-2026.jsonl`, `experiments/results/photo-2025.jsonl`.
Donanım: tek RTX 5070 Ti 16 GB. Aralıklar %95 Wilson aralığıdır.

| | 2026 (dondurulan kod) | 2025 (sürüm notu 1) | İki yıl |
|---|---:|---:|---:|
| **Toplam** | **70/79 (%88,6)** [79,7–93,9] | **72/80 (%90,0)** [81,5–94,8] | **142/159 (%89,3)** [83,5–93,2] |
| TYT | 34/40 | 35/40 | 69/80 (%86,2) |
| AYT | 36/39 | 37/40 | 73/79 (%92,4) |
| Metin yolu (şekil yok) | 46/47 | 47/48 | 93/95 (%97,9) |
| Fotoğraf yolu (şekilli) | 24/32 | 25/32 | 49/64 (%76,6) [64,9–85,3] |
| Ortanca süre | 59 sn | 42 sn | 48 sn (en uzun 236 sn) |

Cevabın nasıl çıktığına göre, iki yıl birlikte:

| Durum | Doğru |
|---|---:|
| Metin: üç çözüm aynı | 79/79 |
| Metin: güçlü model karar verdi | 14/16 |
| Fotoğraf: ilk iki çözüm aynı | 37/43 |
| Fotoğraf: üç çözümden ikisi aynı | 9/16 |
| Fotoğraf: hepsi farklı | 3/5 |

### Sınırlılıklar

- Modellerin eğitim verisinde bu sınav soruları bulunabilir; bu denetlenemedi.
- 2026 sonucundaki bir yanlış (`C-T2026-205`) harf yerine değer yazılmasından, biri
  (`C-T2026-107`) metin yolunun cevap üretememesinden geldi. Sonuç düzeltilmedi.
- İki yılın kodu sürüm notu 1'deki iki ek dışında aynıdır; toplam sütunu bu farkla okunmalıdır.
- Sorular PDF'ten kesilmiş temiz görsellerdir. Telefonla çekilmiş eğik veya bulanık fotoğraflar
  ölçülmedi.
- Şekilli sorularda ayrışan çözümler güvenilir değildir; site bu cevaplarda elle kontrol ister.
