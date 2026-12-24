"""Kullanım kılavuzunu (ekran görüntülü) HTML olarak yazar ve Edge ile PDF'e çevirir.

  uv run --locked python teslim/kaynak/kilavuz.py

Çıktı: teslim/BMU_Kullanim_Kilavuzu.pdf. Ekran görüntüleri teslim/ekran/ altındadır ve
uygulamanın gerçek çıktılarıdır (RTX 5070 Ti, 24 Aralık 2026).
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_HTML = ROOT / "teslim/kaynak/kilavuz.html"
OUT_PDF = ROOT / "teslim/BMU_Kullanim_Kilavuzu.pdf"
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
RUN_CMD = (
    "uv run --locked --env-file .env python -m uvicorn backend.main:app"
    " --host 127.0.0.1 --port 8001"
)
IMPORT_CMD = "python -m scripts.transfer_experiment import experiments/raw/v2-final.jsonl.gz"
SHOTS = json.loads((ROOT / "teslim/ekran/sonuclar.json").read_text(encoding="utf-8"))

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5pt; color: #1a1a1a;
       line-height: 1.45; }
h1 { font-size: 17pt; color: #00234a; border-bottom: 3px solid #f9c80e; padding-bottom: 4px;
     margin-top: 0; page-break-before: always; }
h1.first { page-break-before: avoid; }
h2 { font-size: 12.5pt; color: #00234a; margin: 16px 0 6px; }
p { margin: 5px 0 7px; }
ol, ul { margin: 4px 0 8px; padding-left: 22px; }
li { margin: 2px 0; }
figure { margin: 10px 0 14px; text-align: center; page-break-inside: avoid; }
figure img { max-width: 100%; max-height: 165mm; border: 1px solid #cfd6e0;
             border-radius: 6px; }
figcaption { font-size: 9pt; color: #555; margin-top: 4px; }
code, .mono { font-family: Consolas, monospace; font-size: 9.5pt; background: #f2f4f7;
              padding: 1px 4px; border-radius: 3px; }
pre { font-family: Consolas, monospace; font-size: 9pt; background: #f2f4f7;
      padding: 8px 10px; border-radius: 6px; white-space: pre-wrap; page-break-inside: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6px 0 10px; font-size: 9.5pt;
        page-break-inside: avoid; }
th, td { border-bottom: 1px solid #d5dbe3; padding: 4px 6px; text-align: left;
         vertical-align: top; }
th { background: #00234a; color: white; }
.note { background: #fff8e1; border-left: 4px solid #f9c80e; padding: 6px 10px; margin: 8px 0;
        page-break-inside: avoid; }
.ok { background: #eaf7ec; border-left: 4px solid #0aac23; padding: 6px 10px; margin: 8px 0;
      page-break-inside: avoid; }
.cover { text-align: center; padding-top: 55mm; }
.cover .t1 { font-size: 13pt; font-weight: 600; color: #00234a; line-height: 1.6; }
.cover .t2 { font-size: 24pt; font-weight: 700; color: #00234a; margin: 28mm 0 6mm; }
.cover .t3 { font-size: 15pt; color: #333; margin-bottom: 30mm; }
.cover .bar { height: 8px; background: #f9c80e; margin: 10mm 30mm; }
.toc li { margin: 4px 0; }
"""


def img(name, caption, max_h=None):
    style = f' style="max-height:{max_h}mm"' if max_h else ""
    return (
        f'<figure><img src="../ekran/{name}.png" alt="{caption}"{style}>'
        f"<figcaption>{caption}</figcaption></figure>"
    )


def build_html():
    s = SHOTS
    parts = [
        """<div class="cover">
<div class="t1">T.C.<br>SELÇUK ÜNİVERSİTESİ<br>TEKNOLOJİ FAKÜLTESİ<br>
BİLGİSAYAR MÜHENDİSLİĞİ BÖLÜMÜ</div>
<div class="bar"></div>
<div class="t2">Yerel Dil Modelleriyle Türkçe Matematik Sorusu Çözme ve Cevap Doğrulama
Sistemi</div>
<div class="t3">Kullanım Kılavuzu</div>
<div class="t1">Sadık Bilal Şan<br>Bilgisayar Mühendisliği Uygulamaları<br>Aralık 2026</div>
</div>""",
        """<h1>İçindekiler</h1>
<ol class="toc">
<li>Sistem hakkında</li>
<li>Uygulamayı açma</li>
<li>Ana ekranın tanıtımı</li>
<li>Senaryo 1: Havuzdan bir soruyu Akıllı Çözücü ile çözme</li>
<li>Güven düzeyleri nasıl okunur?</li>
<li>Senaryo 2: Kendi sorunuzu yazma</li>
<li>Senaryo 3: Fotoğraftan soru çözme</li>
<li>Senaryo 4: Test sonuçlarını inceleme</li>
<li>Senaryo 5: Kayıtlı deneyleri inceleme</li>
<li>Senaryo 6: Doğrulayıcıyı deneme</li>
<li>Senaryo 7: API belgeleri ve komut satırı</li>
<li>Diğer özellikler</li>
<li>Sık karşılaşılan durumlar</li>
</ol>
<div class="note">Kurulum adımları ayrı teslim edilen <span class="mono">prompt.md</span>
dosyasındadır. Bu kılavuz, kurulum tamamlandıktan sonra uygulamanın nasıl kullanılacağını
anlatır. Kılavuzdaki bütün ekran görüntüleri ve çıktılar uygulamanın gerçek çıktılarıdır
(RTX 5070 Ti 16 GB, Windows 11, 24 Aralık 2026). Site koyu temayla açılır; görüntüler baskıda
okunaklı olsun diye açık temada alındı (sağ üstteki <b>Açık tema</b> düğmesi).</div>""",
        """<h1>1. Sistem hakkında</h1>
<p>Sistem, Türkçe matematik sorularını bilgisayarda yerel olarak çalışan açık kaynak dil
modelleriyle <b>adım adım</b> çözer ve modelin verdiği son cevabı modelden bağımsız bir
<b>SymPy doğrulayıcısıyla</b> denetler. Soru yazılabilir, fotoğrafı yüklenebilir ya da içinde
996 MEB deneme sorusu bulunan havuzdan seçilebilir.</p>
<p>Yazılı sorular <b>Akıllı Çözücü</b> ile çözülür. Hızlı model
(<span class="mono">gpt-oss:20b</span>) soruyu üç kez bağımsız çözer. Üç cevap matematiksel
olarak aynıysa cevap kabul edilir; değilse soru daha güçlü modele
(<span class="mono">qwen3.6:35b-a3b</span>) aktarılır. Bu karar cevap anahtarını kullanmaz; bu
yüzden cevabı bilinmeyen sorularda da çalışır ve her cevapla birlikte bir <b>güven düzeyi</b>
bildirir. Ayrı test kümesinde (294 soru) doğruluğu %97.6'dır.</p>
<p>Fotoğraflı sorularda görsel model soruyu okur. Şekil yoksa okunan metin Akıllı Çözücü'ye
gider; şekil varsa model doğrudan fotoğrafa bakarak çözer. 2025 ve 2026 YKS'nin 159 matematik
sorusunda doğruluk %89.3'tür (şekilsiz sorularda 93/95, şekilli sorularda 49/64). Düşünme süresi
uzatıldıktan sonra 2023 ve 2024 YKS'nin 67 şekilli sorusunda doğru sayısı 55'ten 63'e çıkmıştır.</p>
<table>
<tr><th>Sekme</th><th>Ne için kullanılır</th></tr>
<tr><td>Soru çöz</td><td>Soru yazma, fotoğraf yükleme, havuzdan seçme ve çözme; küçük modellerle
karşılaştırma</td></tr>
<tr><td>Sonuçlar</td><td>Akıllı Çözücü'nün ve fotoğraflı soruların test sonuçları</td></tr>
<tr><td>Deneyler</td><td>Kayıtlı deneylerin (v3, fotoğraf, v2 ve ilk aşama) ayrıntıları</td></tr>
<tr><td>Doğrulama</td><td>Doğrulayıcıyı deneme ve güvenilirlik ölçümleri</td></tr>
<tr><td>API</td><td>Uç noktaları tarayıcıdan denemek</td></tr>
</table>""",
        """<h1>2. Uygulamayı açma</h1>
<ol>
<li>Docker Desktop'ın açık olduğundan emin olun ve veritabanını başlatın:
<pre>docker compose up -d --wait db</pre></li>
<li>Ollama'nın çalıştığından emin olun (soru çözmek için gerekir; görev çubuğundaki Ollama
simgesi veya <span class="mono">ollama serve</span>).</li>
<li>Proje klasöründe API'yi başlatın ve terminali açık bırakın:
<pre>@@RUN@@</pre></li>
<li>Tarayıcıda <b>http://127.0.0.1:8001/app/</b> adresini açın.</li>
</ol>
<div class="ok">Adres <span class="mono">http://127.0.0.1:8001/health</span> açıldığında
<span class="mono">{"status":"ok"}</span> görünüyorsa sunucu çalışıyordur.</div>""",
        "<h1>3. Ana ekranın tanıtımı</h1>",
        img("01_ana_ekran", "Şekil 1. Soru çöz ekranı"),
        """<ol>
<li><b>Üst menü:</b> Soru çöz, Sonuçlar, Deneyler, Doğrulama ve API; sağda animasyonu kapatma ve
tema düğmeleri.</li>
<li><b>Soru kutusu:</b> Soru buraya yazılır.</li>
<li><b>Fotoğraf yükle:</b> Sorunun fotoğrafı seçilir. Fotoğraf kutuya sürüklenebilir ya da
<b>Ctrl+V</b> ile yapıştırılabilir.</li>
<li><b>Soru havuzu</b> ve <b>Rastgele:</b> Hazır sorulardan seçme. Havuzda 996 MEB deneme sorusu
ve geliştirme sırasında kullanılan 244 soru vardır.</li>
<li><b>Cevabı (varsa):</b> Doğru cevap biliniyorsa yazılır. İsteğe bağlıdır, modele
gönderilmez; yalnız sonucu puanlamak için kullanılır.</li>
<li><b>Çözüm yöntemi:</b> <b>Akıllı Çözücü</b> önerilen yöntemdir. <b>Küçük modellerle
kıyasla</b> aynı soruyu seçilen küçük modellere de çözdürür.</li>
<li><b>Çöz:</b> Çözümü başlatır. Alttaki örnek kartlarına tıklayınca örnek soru
kutuya gelir.</li>
</ol>""",
        f"""<h1>4. Senaryo 1: Havuzdan bir soruyu Akıllı Çözücü ile çözme</h1>
<p><b>Örnek girdi:</b> <span class="mono">MEB-26T13-14</span> (Sayı problemleri, TYT):
<i>Hüsnü Bey 2025'ten A yıl önceki doğum gününde "19AB yılında doğdum, BA yaşındayım."
demiştir. Buna göre 2025 yılında Hüsnü Bey kaç yaşındadır?</i> Cevap anahtarı: 78.</p>
<ol>
<li><b>Soru havuzu</b> düğmesine basın.</li>
<li>Arama kutusuna <span class="mono">MEB-26T13-14</span> yazın ve çıkan soruya tıklayın.</li>
<li><b>Çöz</b> düğmesine basın. Beklerken üç çözümün ilerleyişi ve modelin o anda yazdığı metin
canlı görünür.</li>
</ol>
{img("02_soru_havuzu", "Şekil 2. Soru havuzunda arama", 95)}
{img("03_cozucu_calisiyor", "Şekil 3. Akıllı Çözücü çalışırken", 105)}
{img("04_cozucu_sonuc", "Şekil 4. Akıllı Çözücü'nün sonucu", 150)}
<p><b>Beklenen çıktı:</b> {s["s1_text"]}</p>
<div class="note">Model çıktıları rastgele örneklendiği için çözüm adımlarının ifadesi ve süreler
her çalıştırmada değişebilir; son cevap 78 olmalıdır. Model İngilizce çözerse adımlar Türkçeye
çevrilir ve bu durum ekranda belirtilir. Modelin ilk yüklenmesi 10–30 sn ek süre
alabilir.</div>""",
        """<h1>5. Güven düzeyleri nasıl okunur?</h1>
<p>Sonuç kartı cevabın hangi yolla bulunduğunu ve bu yolun testte ne kadar doğru çıktığını
yazar. Cevap anahtarı verildiyse kartın başlığı <b>Doğru cevap</b> ya da <b>Yanlış cevap</b>
olur; verilmediyse aşağıdaki başlıklar görünür:</p>
<table>
<tr><th>Başlık</th><th>Anlamı</th><th>Testte doğruluk</th></tr>
<tr><td>Üç çözüm anlaştı</td><td>Hızlı modelin üç bağımsız çözümü aynı cevapta birleşti (yüksek
güven).</td><td>213/218 (%97.7)</td></tr>
<tr><td>Güçlü model çözdü</td><td>Üç çözüm ayrıştı, soruyu güçlü model çözdü. Cevabı ilk
çözümlerden biriyle aynıysa güven orta, değilse düşüktür.</td>
<td>Orta 61/63 (%96.8), düşük 13/13 (soru sayısı az)</td></tr>
<tr><td>Kesin cevap yok</td><td>Güçlü model de geçerli cevap veremedi; cevap elle kontrol
edilmelidir.</td><td>–</td></tr>
</table>
<div class="note">Güçlü modele aktarılan sorularda çözüm 2–5 dakika sürebilir, çünkü bu model
16 GB kartta kısmen işlemcide çalışır. Güçlü model kurulu değilse sistem ilk aşamanın çoğunluk
cevabını düşük güvenle döndürür.</div>
<p>Aynı soru bir saat içinde yeniden sorulursa kayıtlı sonuç gösterilir. Soruyu gerçekten yeniden
çözdürmek için sonuç ekranındaki <b>Baştan çöz</b> düğmesine basın.</p>""",
        f"""<h1>6. Senaryo 2: Kendi sorunuzu yazma</h1>
<ol>
<li>Ana ekrandaki kutuya soruyu yazın. Başka bir soru açıksa önce <b>Yeni soru</b> düğmesine
basın.</li>
<li>Doğru cevabı biliyorsanız <b>Cevabı (varsa)</b> alanına yazın.</li>
<li><b>Çöz</b> düğmesine basın.</li>
</ol>
<p><b>Örnek girdi:</b> <i>Bir sınıftaki öğrencilerin 3/5'i kızdır. Erkek öğrenci sayısı 12
olduğuna göre sınıfta kaç öğrenci vardır?</i> (cevap: 30)</p>
{img("05_kendi_sorun", "Şekil 5. Yazılan sorunun sonucu", 150)}
<p><b>Bu çalıştırmadaki çıktı:</b> {s["s2_text"]}</p>
<p>Cevap alanı boş bırakılırsa sonuç yine cevap ve güven düzeyiyle gösterilir; yalnız cevap
anahtarıyla karşılaştırma yapılmaz.</p>""",
        f"""<h1>7. Senaryo 3: Fotoğraftan soru çözme</h1>
<p>Bu senaryo görsel modeli gerektirir (<span class="mono">prompt.md</span>, 3. bölüm). Örnek
fotoğraf depodadır: <span class="mono">teslim/ekran/ornek_geometri.png</span>.</p>
{img("ornek_geometri", "Şekil 6. Örnek girdi", 65)}
<ol>
<li><b>Fotoğraf yükle</b> düğmesine basıp dosyayı seçin. Görsel model soruyu okur; okunan metin
kutuda görünür. Yanlış okunan yer varsa metni düzeltebilirsiniz.</li>
<li>Doğru cevap olarak <span class="mono">D</span> yazın (isteğe bağlı).</li>
<li><b>Çöz</b> düğmesine basın.</li>
</ol>
{img("06_fotograf_sonuc", "Şekil 7. Fotoğraflı sorunun sonucu", 150)}
<p><b>Bu çalıştırmadaki çıktı:</b> {s["s3_text"]}</p>
<p>Şekilli soruda model fotoğrafa iki kez bağımsız bakar; cevaplar ayrılırsa üçüncü bir çözüm
yapılır. 67 gerçek YKS sorusunda şekilli bir sorunun çözümü ortanca 140, en çok 365 saniye
sürmüştür. Daha kısa bekleme için <span class="mono">.env</span> dosyasına
<span class="mono">BMU_PHOTO_BUDGET=5000</span> yazılabilir; doğruluk düşer.</p>
<div class="note">2023 ve 2024 YKS'nin şekilli sorularında doğruluk %94.0'dır (63/67). Çözümler
birbirinden ayrıldıysa ekranda "Elle kontrol et" uyarısı çıkar. Fotoğraf yalnız
bilgisayardaki modele gönderilir ve kaydedilmez. Telefonla çekilmiş eğik ya da
bulanık fotoğraflarda başarı ölçülmemiştir.</div>""",
        """<h1>8. Senaryo 4: Test sonuçlarını inceleme</h1>
<p>Bu senaryo ekran kartı gerektirmez. Üst menüden <b>Sonuçlar</b> sekmesine geçin.</p>""",
        img("07_sonuclar", "Şekil 8. Sonuçlar sekmesi", 190),
        """<p><b>Beklenen çıktı:</b> Akıllı Çözücü 294 test sorusunun 287'sini doğru cevaplamıştır
(%97.6). Sayfada aynı sorularda küçük modellerle karşılaştırma, güven düzeyine göre doğruluk,
gerçek YKS sorularının fotoğraftan çözüm sonuçları ve konu tablosu bulunur. Ayrıntılar
<span class="mono">reports/v3_test.md</span> ve <span class="mono">docs/PROTOCOL_PHOTO.md</span>
dosyalarındadır.</p>""",
        """<h1>9. Senaryo 5: Kayıtlı deneyleri inceleme</h1>
<p>Bu senaryo da ekran kartı gerektirmez. <b>Deneyler</b> sekmesi Akıllı Çözücü'nün
final testiyle açılır; listede fotoğraflı YKS ölçümleri, v2 ve ilk aşama deneyleri de vardır.
<b>Örnek girdi:</b> listeden "MEB denemeleri, 5 model, 996 soru × 3" (14,940 deneme) seçin.</p>""",
        img("08_deneyler", "Şekil 9. Deneyler sekmesi (üst bölüm)", 185),
        """<p><b>Beklenen çıktı:</b> Model tablosunda <span class="mono">qwen3:8b</span> %31.8,
<span class="mono">qwen2.5:7b</span> %13.6, <span class="mono">gemma3:4b</span> %12.3,
<span class="mono">llama3.1:8b</span> %3.9, <span class="mono">mistral:7b</span> %0.7 doğruluk
görünür. Bir modele ya da konu karesine tıklayınca ilgili denemeler sayfanın altındaki <b>Tek tek
denemeler</b> listesinde açılır; bir denemeye tıklayınca modelin çözümü ve doğrulama ayrıntısı
görünür. <b>Oylamayı hesapla</b> düğmesi yalnız v2 deneyinde vardır ve ilk kullanımda birkaç
dakika sürebilir. <b>CSV indir</b>
ve <b>Özeti indir (JSON)</b> düğmeleri sonuçları dosya olarak verir.</p>""",
        """<h1>10. Senaryo 6: Doğrulayıcıyı deneme</h1>
<p><b>Doğrulama</b> sekmesinde iki ifade yazılır ve doğrulayıcının kararı anında görülür.
<b>Örnek girdi:</b> <span class="mono">0.5</span> ile <span class="mono">1/2</span>.
<b>Beklenen çıktı:</b> iki ifade eşit kabul edilir. Kutunun altındaki hazır örnekler de
denenebilir.</p>
<p>Sayfanın devamında doğrulayıcının ne kadar güvenilir olduğu gösterilir: hesap hatalarını
yakalama oranı (%65.5), doğru çözümlerde yanlış alarm oranı (%1.4) ve insan ile model
değerlendirici arasındaki uyum (κ = 0.91 ve 0.85). Soru numaralarına tıklayınca soru çözücüde
açılır.</p>""",
        img("09_dogrulama", "Şekil 10. Doğrulama sekmesi", 170),
        """<h1>11. Senaryo 7: API belgeleri ve komut satırı</h1>
<p>Üst menüdeki <b>API</b> bağlantısı veya <b>http://127.0.0.1:8001/docs</b> adresi bütün uç
noktaları listeler. Bir uç noktayı açıp <b>Try it out</b>, ardından <b>Execute</b> ile
tarayıcıdan deneyebilirsiniz; örneğin <span class="mono">GET /questions</span> soruları listeler,
<span class="mono">POST /solve_v3</span> Akıllı Çözücü'yü çalıştırır.</p>""",
        img("10_api_belgeleri", "Şekil 11. API belgeleri (Swagger)", 105),
        """<p><b>Model gerektirmeyen doğrulama demosu</b> (proje klasöründe):</p>
<pre>uv run --locked python -m scripts.demo_provider --scenario correct</pre>
<p>Çıktının sonundaki doğrulama bölümü:</p>
<pre>"verification": {
    "status": "correct",
    "reason": "exact_match",
    "normalized_candidate": "19/12",
    "normalized_expected": "19/12",</pre>
<p><b>Akıllı Çözücü test sonuçlarını kayıtlı çıktılardan yeniden hesaplama</b> (model gerekmez,
bootstrap hesabı birkaç dakika sürebilir):</p>
<pre>uv run --locked python -m scripts.evaluate_v3 report
v3 kademe                    %97.6 [95.9, 99.3]
v3 aşama 1 oylama (3)        %91.5 [88.1, 94.6]
v3 aşama 1 tek               %86.4 [82.3, 90.1]
...</pre>""",
        """<h1>12. Diğer özellikler</h1>
<table>
<tr><th>Özellik</th><th>Nasıl kullanılır</th></tr>
<tr><td>Küçük modellerle kıyaslama</td><td>Çözüm yöntemini <b>Küçük modellerle kıyasla</b> yapıp
modelleri seçin ve <b>Çöz</b>'e basın. Akıllı Çözücü ile küçük modellerin cevapları yan yana
gösterilir, küçük modellerin cevapları ayrıca oylanır.</td></tr>
<tr><td>Hatalı adımı düzelttirme</td><td>Kıyaslama ayarlarında <b>Hatalı adımı düzelttir</b>
işaretliyse, ara adımda hesap hatası bulunduğunda modelden çözümünü düzeltmesi
istenir.</td></tr>
<tr><td>Ezber testi</td><td>Kıyaslama ayarlarındaki <b>Ezber testi</b> düğmesi sorudaki sayıları
değiştirir, yeni cevabı SymPy ile hesaplar ve modelin değişen soruyu da çözüp çözemediğini
ölçer. Yalnız uygun sorularda görünür.</td></tr>
<tr><td>Son çözülenler</td><td>Çözdüğünüz sorular ana ekranda listelenir (tarayıcıda
saklanır).</td></tr>
<tr><td>Streamlit paneli</td><td>İsteğe bağlı analiz paneli: <span class="mono">uv run --locked
--env-file .env python -m streamlit run frontend/app.py</span>, adres
http://127.0.0.1:8501</td></tr>
</table>""",
        """<h1>13. Sık karşılaşılan durumlar</h1>
<table>
<tr><th>Durum</th><th>Ne yapılmalı</th></tr>
<tr><td>Sayfada "API'ye ulaşılamadı"</td><td>API terminalinin açık olduğunu ve
http://127.0.0.1:8001/health adresinin yanıt verdiğini kontrol edin.</td></tr>
<tr><td>Kıyaslamada model listesi boş</td><td>Ollama çalışmıyor ya da <span class="mono">.env</span>
dosyasındaki <span class="mono">BMU_OLLAMA_MODELS</span> listesi kurulu modellerle aynı değil
(<span class="mono">ollama list</span>). API'yi yeniden başlatın.</td></tr>
<tr><td>Çözüm hata veriyor ("model not found")</td>
<td><span class="mono">gpt-oss:latest</span>
ve <span class="mono">qwen3.6:35b-a3b</span> adlarının <span class="mono">ollama list</span>
çıktısında olduğunu kontrol edin (prompt.md, 3. bölüm).</td></tr>
<tr><td>Fotoğraf okunamıyor</td><td><span class="mono">qwen3.6-gorsel:35b</span> modeli kurulu
olmalıdır (prompt.md, 3. bölüm). Soru yazılarak da çözülebilir.</td></tr>
<tr><td>Çözüm çok yavaş</td><td>Ekran kartını kullanan başka bir uygulama (oyun, video düzenleme)
varsa kapatın. <span class="mono">ollama ps</span> çıktısında modelin %100 GPU'da olduğunu
kontrol edin.</td></tr>
<tr><td>Deneyler listesinde v2 deneyi yok</td><td>Kayıtlı deneyi içe aktarın:
<span class="mono">@@IMPORT@@</span>
(prompt.md, 2.7).</td></tr>
<tr><td>Kapatma</td><td>API terminalinde <b>Ctrl+C</b>, ardından
<span class="mono">docker compose stop db</span>. Kayıtlar silinmez.</td></tr>
</table>""",
    ]
    body = ("\n".join(parts).replace("@@RUN@@", RUN_CMD).replace("@@IMPORT@@", IMPORT_CMD)).replace(
        "<h1>İçindekiler</h1>", '<h1 class="">İçindekiler</h1>', 1
    )
    return (
        "<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'>"
        f"<title>Kullanım Kılavuzu</title><style>{CSS}</style></head><body>{body}</body></html>"
    )


def main():
    OUT_HTML.write_text(build_html(), encoding="utf-8")
    subprocess.run(
        [
            str(EDGE),
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={OUT_PDF}",
            OUT_HTML.as_uri(),
        ],
        check=True,
        timeout=120,
    )
    print("Yazıldı:", OUT_PDF.relative_to(ROOT))


if __name__ == "__main__":
    main()
