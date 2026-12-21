"""Kullanım kılavuzunu (ekran görüntülü) HTML olarak yazar ve Edge ile PDF'e çevirir.

  uv run --locked python teslim/kaynak/kilavuz.py

Çıktı: teslim/BMU_Kullanim_Kilavuzu.pdf. Ekran görüntüleri teslim/ekran/ altındadır ve
uygulamanın gerçek çıktılarıdır (RTX 5070 Ti, 21 Aralık 2026).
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
<li>Senaryo 1: Hazır bir soruyu Akıllı Çözücü ile çözme</li>
<li>Senaryo 2: Zor bir soru ve güven düzeyleri</li>
<li>Senaryo 3: Kendi sorunuzu çözdürme</li>
<li>Senaryo 4: Kayıtlı deney sonuçlarını inceleme</li>
<li>Senaryo 5: Doğrulayıcı ve kalite raporu</li>
<li>Senaryo 6: API belgeleri ve komut satırı</li>
<li>Diğer özellikler</li>
<li>Sık karşılaşılan durumlar</li>
</ol>
<div class="note">Kurulum adımları ayrı teslim edilen <span class="mono">prompt.md</span>
dosyasındadır. Bu kılavuz, kurulum tamamlandıktan sonra uygulamanın nasıl kullanılacağını
anlatır. Kılavuzdaki bütün ekran görüntüleri ve çıktılar uygulamanın gerçek çıktılarıdır
(RTX 5070 Ti 16 GB, Windows 11, 21 Aralık 2026).</div>""",
        """<h1>1. Sistem hakkında</h1>
<p>Sistem, Türkçe matematik sorularını bilgisayarda yerel olarak çalışan açık kaynak dil
modelleriyle <b>adım adım</b> çözer ve modelin verdiği son cevabı modelden bağımsız bir
<b>SymPy doğrulayıcısıyla</b> denetler. Soru kümesinde 996 YKS (TYT/AYT) sorusu
bulunur; kullanıcı kendi sorusunu da yazabilir.</p>
<p>En iyi yöntem <b>Akıllı Çözücü (v3)</b>'tür. Hızlı model (<span class="mono">gpt-oss:20b</span>)
soruyu üç kez bağımsız çözer. Üç cevap matematiksel olarak aynıysa cevap kabul edilir; değilse
soru daha güçlü modele (<span class="mono">qwen3.6:35b-a3b</span>) aktarılır. Bu karar cevap
anahtarını kullanmaz; bu yüzden cevabı bilinmeyen sorularda da çalışır ve her cevapla birlikte
bir <b>güven düzeyi</b> bildirir. Ayrı test kümesinde (294 soru) doğruluğu %97.6'dır.</p>
<table>
<tr><th>Ekran</th><th>Ne için kullanılır</th></tr>
<tr><td>Soru Çözümü</td><td>Soru seçme veya yazma, Akıllı Çözücü, tek model çözüm, çoklu model
oylaması, ezber testi</td></tr>
<tr><td>Deney Sonuçları</td><td>Kayıtlı toplu deneylerin (14,940 deneme) doğruluk, güven
aralığı, konu ve oylama sonuçları</td></tr>
<tr><td>Doğrulayıcı &amp; Kalite Raporu</td><td>Doğrulayıcının güvenilirlik ölçümleri</td></tr>
<tr><td>API Belgesi</td><td>Uç noktaları tarayıcıdan denemek</td></tr>
</table>""",
        """<h1>2. Uygulamayı açma</h1>
<ol>
<li>Docker Desktop'ın açık olduğundan emin olun ve veritabanını başlatın:
<pre>docker compose up -d --wait db</pre></li>
<li>Ollama'nın çalıştığından emin olun (Akıllı Çözücü için gerekir; görev çubuğundaki Ollama
simgesi veya <span class="mono">ollama serve</span>).</li>
<li>Proje klasöründe API'yi başlatın ve terminali açık bırakın:
<pre>@@RUN@@</pre></li>
<li>Tarayıcıda <b>http://127.0.0.1:8001/app/</b> adresini açın.</li>
</ol>
<div class="ok">Adres <span class="mono">http://127.0.0.1:8001/health</span> açıldığında
<span class="mono">{"status":"ok"}</span> görünüyorsa sunucu çalışıyordur.</div>""",
        "<h1>3. Ana ekranın tanıtımı</h1>",
        img("01_ana_ekran", "Şekil 1. Soru Çözümü ekranı"),
        """<ol>
<li><b>Üst sekmeler:</b> Soru Çözümü, Deney Sonuçları, Doğrulayıcı &amp; Kalite Raporu; sağda
API Belgesi.</li>
<li><b>Veri kümesi (sol üst):</b> MEB YKS Denemeleri (996 soru) ana kümedir. Arama kutusuna soru
kimliği veya metinden bir parça yazılabilir; konu ve zorluk filtreleri ile <b>Rastgele</b>
düğmesi vardır. <b>✨ Özel Soru Yaz</b> kendi sorunuzu girmenizi sağlar.</li>
<li><b>Konu kartları:</b> Soruları konuya göre süzer.</li>
<li><b>Soru alanı:</b> Seçilen sorunun kimliği, konusu, zorluğu ve metni. <b>‹ Önceki /
Sonraki ›</b> ile sorular arasında gezilir.</li>
<li><b>Dil modelleri:</b> Kurulu modeller düğme olarak listelenir. Bir model seçiliyse tek model
çözüm, birden fazla seçiliyse çoklu model oylaması yapılır.</li>
<li><b>⚡ Akıllı Çözücü (v3):</b> Önerilen çözüm yöntemi; model seçimine bakmaz.</li>
<li><b>Çöz ve Doğrula:</b> Seçili model(ler)le çözer.</li>
</ol>""",
        f"""<h1>4. Senaryo 1: Hazır bir soruyu Akıllı Çözücü ile çözme</h1>
<p><b>Örnek girdi:</b> <span class="mono">MEB-26T13-14</span> (Sayı problemleri, TYT):
<i>Hüsnü Bey 2025'ten A yıl önceki doğum gününde "19AB yılında doğdum, BA yaşındayım."
demiştir. Buna göre 2025 yılında Hüsnü Bey kaç yaşındadır?</i> Cevap anahtarı: 78.</p>
<ol>
<li>Veri kümesi listesinden <b>MEB YKS Denemeleri (996 soru)</b>'nu seçin.</li>
<li>Arama kutusuna <span class="mono">MEB-26T13-14</span> yazın ve listede çıkan soruya
tıklayın.</li>
<li><b>⚡ Akıllı Çözücü (v3)</b> düğmesine basın. Hızlı model soruyu üç kez çözerken bekleme
göstergesi görünür.</li>
</ol>
{img("02_akilli_cozucu_calisiyor", "Şekil 2. Akıllı Çözücü çalışırken")}
{img("03_akilli_cozucu_sonuc", "Şekil 3. Akıllı Çözücü sonucu")}
<p><b>Beklenen çıktı:</b> Yeşil kutuda <b>Cevap: {s["s1_answer"]}</b> ve
<b>Güven: {s["s1_conf"]} · 3 çözüm oybirliğiyle aynı · {s["s1_time"]} sn · anahtarla
doğrulandı ✓</b>. Altında modelin çözüm adımları ve <b>Denemeler</b> tablosu bulunur. Tabloda
<span class="mono">gpt-oss:latest</span> için üç satır vardır: örnek numarası (seed), durum
(<span class="mono">success</span>), cevap, süre ve kullanılan token sayısı.</p>
<div class="note">Model çıktıları rastgele örneklendiği için çözüm adımlarının ifadesi ve süreler
her çalıştırmada değişebilir; son cevap 78 olmalıdır. <span class="mono">gpt-oss</span> çözüm
adımlarını çoğunlukla İngilizce yazar. Modelin ilk yüklenmesi 10–30 sn ek süre alabilir.</div>""",
        f"""<h1>5. Senaryo 2: Zor bir soru ve güven düzeyleri</h1>
<p><b>Örnek girdi:</b> <span class="mono">MEB-26T15-01</span>: <i>x ve y sıfırdan farklı iki sayı
olmak üzere x + y = 7/10 ve 1/x + 1/y = 5 eşitlikleri verilmiştir. Buna göre x · y çarpımı
kaçtır?</i> Aynı adımlarla soruyu açıp <b>⚡ Akıllı Çözücü (v3)</b>'ye basın.</p>
{img("04_akilli_cozucu_zor_soru", "Şekil 4. İkinci örnek sorunun sonucu", 115)}
<p><b>Bu çalıştırmadaki çıktı:</b> {s["s2_text"]}</p>
<p>Akıllı Çözücü'nün bildirdiği güven düzeyleri şöyle yorumlanır:</p>
<table>
<tr><th>Güven</th><th>Anlamı</th><th>Test kümesinde doğruluk</th></tr>
<tr><td>Yüksek (yeşil)</td><td>Hızlı modelin üç bağımsız çözümü aynı cevapta birleşti.</td>
<td>213/218 (%97.7)</td></tr>
<tr><td>Orta (sarı)</td><td>Üç çözüm ayrıştı; güçlü model çözdü ve cevabı ilk üç çözümden biriyle
aynı.</td><td>61/63 (%96.8)</td></tr>
<tr><td>Düşük (kırmızı)</td><td>Güçlü modelin cevabı ilk çözümlerle uyuşmuyor ya da güçlü model
geçerli cevap veremedi. Cevabı dikkatle kontrol edin.</td><td>13/13</td></tr>
</table>
<div class="note">Aktarılan sorularda güçlü model 16 GB kartta kısmen işlemcide çalıştığı için
çözüm 2–5 dakika sürebilir. Güçlü model kurulu değilse sistem ilk aşamanın çoğunluk cevabını
"düşük" güvenle döndürür.</div>""",
        f"""<h1>6. Senaryo 3: Kendi sorunuzu çözdürme</h1>
<ol>
<li>Sol üstteki <b>✨ Özel Soru Yaz</b> düğmesine basın.</li>
<li>Soru metnini yazın. Cevabı biliyorsanız <b>cevap anahtarı</b> alanına girin; bu alan
isteğe bağlıdır ve yalnız sonucu puanlamak için kullanılır.</li>
<li><b>Soruyu Laboratuvara Al →</b> düğmesine, ardından <b>⚡ Akıllı Çözücü (v3)</b>'ye basın.</li>
</ol>
{img("05_ozel_soru", "Şekil 5. Özel soru penceresi")}
{img("06_ozel_soru_sonuc", "Şekil 6. Özel sorunun sonucu")}
<p><b>Örnek girdi:</b> <i>Bir sınıftaki öğrencilerin 3/5'i kızdır. Erkek öğrenci sayısı 12
olduğuna göre sınıfta kaç öğrenci vardır?</i> (anahtar: 30). <b>Bu çalıştırmadaki çıktı:</b>
{s["s3_text"]}</p>
<p>Cevap anahtarı boş bırakılırsa sonuç yine cevap ve güven düzeyiyle gösterilir; yalnız
"anahtarla doğrulandı" ifadesi yer almaz. Gerçek kullanımda cevabı bilinmeyen sorular bu
şekilde çözülür.</p>""",
        """<h1>7. Senaryo 4: Kayıtlı deney sonuçlarını inceleme</h1>
<p>Bu senaryo ekran kartı gerektirmez. Üst menüden <b>Deney Sonuçları</b> sekmesine geçin.
v2 final deneyi (5 model × 996 soru × 3 tekrar = 14,940 deneme) kartı seçili gelir.</p>""",
        img("07_deney_sonuclari", "Şekil 7. Deney Sonuçları sekmesi (üst bölüm)"),
        """<p><b>Beklenen çıktı:</b> Model tablosunda <span class="mono">qwen3:8b</span> %31.8,
<span class="mono">qwen2.5:7b</span> %13.6, <span class="mono">gemma3:4b</span> %12.3,
<span class="mono">llama3.1:8b</span> %3.9, <span class="mono">mistral:7b</span> %0.7 doğruluk
görünür. Sayfada ayrıca %95 güven aralıkları, model farkları, konu ısı haritası, oylama sonuçları
ve tek tek denemelerin listelendiği <b>Kayıtlı Denemeler Gezgini</b> bulunur. Oylama
(konsensüs) tablosu ilk açılışta birkaç dakika hesaplanır; sonuç sunucuda saklandığı için sonraki
açılışlar anında yüklenir. Bir denemeye
tıklandığında modelin ham yanıtı ve doğrulama ayrıntısı açılır. <b>CSV İndir</b> ve <b>JSON
Özeti</b> düğmeleri sonuçları dosya olarak verir.</p>
<p>Akıllı Çözücü'nün (v3) test sonuçları ayrıca <span class="mono">reports/v3_test.md</span>
dosyasında ve proje raporunda yer alır.</p>""",
        "<h1>8. Senaryo 5: Doğrulayıcı ve kalite raporu</h1>"
        "<p><b>Doğrulayıcı &amp; Kalite Raporu</b> sekmesi doğrulayıcının ne kadar güvenilir "
        "olduğunu gösterir: ara adım doğrulayıcısının hesap hatalarını yakalama oranı (%65.5), "
        "doğru çözümlerde yanlış alarm oranı (%1.4), insan ile model değerlendirici arasındaki "
        "uyum (κ = 0.91 ve 0.85) ve modellerin anahtardan farklı cevapta birleştiği soruların "
        "denetimi. Kartlardaki soru kimliklerine tıklanınca soru Soru Çözümü ekranında açılır.</p>",
        img("08_kalite", "Şekil 8. Doğrulayıcı ve kalite raporu"),
        """<h1>9. Senaryo 6: API belgeleri ve komut satırı</h1>
<p>Sağ üstteki <b>API Belgesi</b> düğmesi veya <b>http://127.0.0.1:8001/docs</b> adresi bütün uç
noktaları listeler. Bir uç noktayı açıp <b>Try it out → Execute</b> ile tarayıcıdan
deneyebilirsiniz; örneğin <span class="mono">GET /questions</span> soruları,
<span class="mono">POST /solve_v3</span> Akıllı Çözücü'yü çalıştırır.</p>""",
        img("09_api_belgeleri", "Şekil 9. API belgeleri (Swagger)"),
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
        """<h1>10. Diğer özellikler</h1>
<table>
<tr><th>Özellik</th><th>Nasıl kullanılır</th></tr>
<tr><td>Tek model çözüm</td><td>Bir model düğmesini seçip <b>Çöz ve Doğrula</b>'ya basın. Cevap
anahtarla doğrulanır; ara adımlardaki eşitlikler tek tek denetlenip rozetlerle gösterilir.</td></tr>
<tr><td>Çoklu model oylaması</td><td><b>Tümünü Seç (Konsensüs)</b> ile birden fazla model seçip
<b>Modelle Oylat ve Doğrula</b>'ya basın. Cevaplar SymPy ile kümelenir ve adım doğruluğuna göre
ağırlıklı oylanır.</td></tr>
<tr><td>Öz-düzeltme</td><td><b>Hatalı Adımda Öz-Düzeltme</b> işaretliyse, adım doğrulayıcısı bir
hesap hatası bulduğunda modelden çözümünü düzeltmesi istenir.</td></tr>
<tr><td>Ezber testi (pertürbasyon)</td><td>Soru alanındaki <b>Ezber Testi</b> düğmesi sorudaki
sayıları değiştirip yeni cevabı SymPy ile hesaplar ve modelin değişen soruyu da çözüp
çözemediğini ölçer.</td></tr>
<tr><td>Son çözülen sorular</td><td>Çözdüğünüz sorular sayfanın altında listelenir; tıklayınca
sonuç geri yüklenir (tarayıcıda saklanır).</td></tr>
<tr><td>Streamlit paneli</td><td>İsteğe bağlı analiz paneli: <span class="mono">uv run --locked
--env-file .env python -m streamlit run frontend/app.py</span> → http://127.0.0.1:8501</td></tr>
</table>""",
        """<h1>11. Sık karşılaşılan durumlar</h1>
<table>
<tr><th>Durum</th><th>Ne yapılmalı</th></tr>
<tr><td>Sayfada "API'ye ulaşılamadı"</td><td>API terminalinin açık olduğunu ve
http://127.0.0.1:8001/health adresinin yanıt verdiğini kontrol edin.</td></tr>
<tr><td>Model düğmeleri boş</td><td>Ollama çalışmıyor ya da <span class="mono">.env</span>
dosyasındaki <span class="mono">BMU_OLLAMA_MODELS</span> listesi kurulu modellerle aynı değil
(<span class="mono">ollama list</span>). API'yi yeniden başlatın.</td></tr>
<tr><td>"Akıllı Çözücü Başarısız" veya "model not found"</td>
<td><span class="mono">gpt-oss:latest</span>
ve <span class="mono">qwen3.6:35b-a3b</span> adlarının <span class="mono">ollama list</span>
çıktısında olduğunu kontrol edin (prompt.md, 3. bölüm).</td></tr>
<tr><td>Çözüm çok yavaş</td><td>Ekran kartını kullanan başka bir uygulama (oyun, video düzenleme)
varsa kapatın. <span class="mono">ollama ps</span> çıktısında modelin %100 GPU'da olduğunu
kontrol edin.</td></tr>
<tr><td>Deney Sonuçları boş</td><td>Kayıtlı deneyi içe aktarın:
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
