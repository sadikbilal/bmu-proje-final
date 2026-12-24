"""Final proje raporunu bölümün resmî şablonuna (02 - Proje Şablonu) doldurur.

  uv run --locked --with python-docx python teslim/kaynak/rapor.py

Çıktı: teslim/BMU_Proje_Raporu.docx (içindekiler ve sayfa sayısı Word ile güncellenir:
teslim/kaynak/word_pdf.ps1). Rapordaki sayıların tamamı reports/ ve experiments/results/
altındaki kayıtlı sonuç dosyalarından alınmıştır.

Özgeçmiş sayfası kişisel bilgi içerdiği için depodaki raporda boştur. Dolu sürüm depo
dışına yazılır:
  ... teslim/kaynak/rapor.py --ozgecmis data/local/ozgecmis.json --cikti <klasör>/rapor.docx
"""

import argparse
import copy
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "teslim/kaynak/sablon/02_proje_sablonu.docx"
OUTPUT = ROOT / "teslim/BMU_Proje_Raporu.docx"

# Kişisel bilgiler: boş bırakılanlar şablondaki yer tutucuyla kalır.
OGRENCI = "Sadık Bilal ŞAN"
DANISMAN = "Dr. Öğr. Üyesi Ali ÇETİNKAYA"
DANISMAN_EN = "Assist. Prof. Dr. Ali ÇETİNKAYA"
BASLIK_KUCUK = "Yerel Dil Modelleriyle Türkçe Matematik Sorusu Çözme ve Cevap Doğrulama Sistemi"
TARIH = "Aralık-2026"
BASLIK = "YEREL DİL MODELLERİYLE TÜRKÇE MATEMATİK SORUSU ÇÖZME VE CEVAP DOĞRULAMA SİSTEMİ"
BASLIK_EN = (
    "A SOLUTION AND ANSWER VERIFICATION SYSTEM FOR TURKISH MATHEMATICS QUESTIONS "
    "USING LOCAL LANGUAGE MODELS"
)

OZET = (
    "Bu projede Türkçe, açık uçlu matematik sorularını yerel (açık kaynak) büyük dil "
    "modelleriyle adım adım çözen ve son cevabı modelden bağımsız bir sembolik doğrulayıcıyla "
    "denetleyen bir sistem geliştirilmiştir. Sistem FastAPI arka ucu, PostgreSQL veritabanı, "
    "Ollama model sunucusu, SymPy tabanlı ve ayrı süreçte çalışan bir doğrulayıcı ile web "
    "arayüzünden oluşur. Değerlendirme için MEB deneme sınavlarından şıksız hâle getirilmiş 996 "
    "soruluk meb-yks kümesi hazırlanmıştır. Beş küçük modelin 14,940 denemelik karşılaştırmasında "
    "(v2) en iyi model qwen3:8b %31.8 doğrulukta kalmıştır. Bunun üzerine kademeli bir Akıllı "
    "Çözücü (v3) tasarlanmıştır: gpt-oss:20b soruyu üç kez bağımsız çözer; cevaplar eşdeğerse "
    "kabul edilir, değilse soru qwen3.6:35b-a3b modeline aktarılır. Karar hiçbir aşamada cevap "
    "anahtarı kullanmaz. Önceden dondurulan protokolle, ayarlamada kullanılmayan 294 test "
    "sorusunda kademeli sistem %97.6 (287/294; %95 güven aralığı 95.9–99.3) doğruluğa ulaşmış, "
    "aynı sorularda en iyi v2 modelini 66.0 puan geçmiştir. Ara adım doğrulayıcısı hesap "
    "hatalarının %65.5'ini yakalamış, doğru çözümlerde yanlış alarm oranı %1.4'te kalmıştır. "
    "Sistem fotoğraflı soruları da yerel bir görsel modelle çözebilmekte, 2025 ve 2026 YKS'nin 159 "
    "matematik sorusunda %89.3 doğruluk vermektedir. Düşünme süresi uzatıldıktan sonra, 2023 ve "
    "2024 YKS'nin daha önce kullanılmamış 67 şekilli sorusunda doğruluk %82.1'den %94.0'a "
    "çıkmıştır. "
    "Akıllı Çözücü (v3) sonuçları tek bir RTX 5070 Ti (16 GB) ekran kartıyla elde edilmiş, "
    "soru çözümünde ücretli servis kullanılmamıştır."
)
ANAHTAR = (
    "Büyük dil modelleri, Cevap doğrulama, Kademeli çözüm, Matematik eğitimi, SymPy, "
    "Türkçe doğal dil işleme, YKS"
)
ABSTRACT = (
    "This project presents a system that solves open-ended Turkish mathematics questions "
    "step by step with local (open-source) large language models and checks the final answer "
    "with a model-independent symbolic verifier. The system consists of a FastAPI back end, a "
    "PostgreSQL database, an Ollama model server, a SymPy-based verifier running in a separate "
    "process, and a web interface. For evaluation, the 996-question meb-yks set was built from "
    "Ministry of Education practice exams by removing the answer choices. In a 14,940-attempt "
    "comparison of five small models (v2), the best model, qwen3:8b, reached only 31.8% "
    "accuracy. A cascaded Smart Solver (v3) was therefore designed: gpt-oss:20b solves each "
    "question three times independently; the answer is accepted if all three are equivalent, "
    "otherwise the question is escalated to qwen3.6:35b-a3b. No stage uses the answer key. "
    "Under a protocol frozen in advance, on 294 held-out test questions the cascade reached "
    "97.6% accuracy (287/294; 95% confidence interval 95.9–99.3), 66.0 points above the best "
    "v2 model on the same questions. The step verifier caught 65.5% of calculation errors with "
    "a 1.4% false alarm rate on correct solutions. The system also solves photographed questions "
    "with a local vision model, reaching 89.3% on 159 mathematics questions from the 2025 and 2026 "
    "university entrance exams. A longer thinking budget then raised accuracy from 82.1% to "
    "94.0% on 67 previously unused figure questions from the 2023 and 2024 exams. The Smart "
    "Solver (v3) results were "
    "obtained on a single RTX 5070 Ti (16 GB) graphics card, and no paid service was used to "
    "solve the questions."
)
KEYWORDS = (
    "Answer verification, Cascaded solving, Large language models, Mathematics education, "
    "SymPy, Turkish natural language processing, University entrance exam"
)
ONSOZ = [
    "Bu çalışma, Selçuk Üniversitesi Teknoloji Fakültesi Bilgisayar Mühendisliği Bölümü "
    "Bilgisayar Mühendisliği Uygulamaları dersi kapsamında hazırlanmıştır. Projenin amacı, dil "
    "modellerinin matematik çözümlerini öğrenciye sunmadan önce otomatik ve şeffaf biçimde "
    "denetleyebilen, kurulumu kolay ve tamamen yerel çalışan bir sistem geliştirmektir.",
    "Çalışma boyunca bütün deney ayarları sonuçlar görülmeden önce yazılı protokollerle "
    "donduruldu; raporlanan her sayı depoda bulunan kayıtlı sonuç dosyalarından yeniden "
    "üretilebilir. Proje kaynak kodu, veri kümeleri ve deney kayıtlarıyla birlikte herkese "
    "açık depoda paylaşılmıştır.",
    "Çalışma süresince yönlendirmeleri ve geri bildirimleri için danışman hocama teşekkür ederim.",
]

KISALTMALAR = [
    ("API", "Uygulama programlama arayüzü (Application Programming Interface)"),
    ("AST", "Soyut sözdizimi ağacı (Abstract Syntax Tree)"),
    ("AYT", "Alan Yeterlilik Testi"),
    ("CoT", "Düşünce zinciri (Chain-of-Thought)"),
    ("GA", "Güven aralığı"),
    ("GPU", "Grafik işlem birimi"),
    ("JSON", "JavaScript nesne gösterimi (JavaScript Object Notation)"),
    ("LLM", "Büyük dil modeli (Large Language Model)"),
    ("MEB", "Millî Eğitim Bakanlığı"),
    ("MoE", "Uzmanlar karışımı (Mixture of Experts)"),
    ("OGM", "Ölçme, Değerlendirme ve Sınav Hizmetleri Genel Müdürlüğü"),
    ("REST", "Temsili durum aktarımı (Representational State Transfer)"),
    ("TYT", "Temel Yeterlilik Testi"),
    ("VRAM", "Ekran kartı belleği"),
    ("YKS", "Yükseköğretim Kurumları Sınavı"),
]
SIMGELER = [
    ("n", "Soru sayısı"),
    ("T", "Örnekleme sıcaklığı (temperature)"),
    ("κ", "Cohen kappa uyum katsayısı"),
]

# Metin işaretlemesi: **kalın**, *italik*. ("h1", metin) başlıklar; ("p", metin) paragraf;
# ("table", başlık, üst satır, satırlar); ("fig", dosya, başlık, genişlik cm); ("eq", metin, no)
BODY: list[tuple] = []


def h1(t):
    BODY.append(("h1", t))


def h2(t):
    BODY.append(("h2", t))


def h3(t):
    BODY.append(("h3", t))


def p(t):
    BODY.append(("p", t))


def bullets(items):
    for item in items:
        BODY.append(("bullet", item))


def table(caption, head, rows, widths=None):
    BODY.append(("table", caption, head, rows, widths))


def fig(path, caption, width=15.0):
    BODY.append(("fig", path, caption, width))


def eq(text, no):
    BODY.append(("eq", text, no))


# ---------------------------------------------------------------- 1. GİRİŞ
h1("1. GİRİŞ")
p(
    "Büyük dil modelleri (LLM) son yıllarda matematik sorularını doğal dilde, adım adım "
    "açıklayarak çözebilir hâle gelmiştir. Bu yetenek, öğrencilere anında çözüm ve geri bildirim "
    "sunan eğitim uygulamaları için önemli bir fırsattır. Ancak modellerin ürettiği çözümler her "
    "zaman doğru değildir; akıcı ve ikna edici bir açıklama yanlış bir sonuca da varabilir. "
    "Doğruluğu denetlenmemiş bir çözümün öğrenciye sunulması, öğrenmeyi desteklemek yerine "
    "yanlış bilgiyi pekiştirebilir (Pardos ve Bhandari, 2024)."
)
p(
    "Türkiye'de yükseköğretime geçişte kullanılan YKS'nin matematik testleri, her yıl yüz "
    "binlerce öğrencinin hazırlandığı geniş bir soru alanıdır. Türkçe matematik değerlendirmesi "
    "üzerine yapılan çalışmalar ise çoğunlukla çoktan seçmeli sorulara ya da İngilizceden "
    "çevrilmiş veri kümelerine dayanır (Gedik ve Güngör, 2023; Yüksel ve ark., 2024). Açık uçlu "
    "Türkçe sorularda modelin kendi ürettiği cevabın otomatik olarak doğrulanması konusu ise "
    "sınırlı biçimde incelenmiştir."
)
h2("1.1. Projenin Amacı")
p(
    "Bu projenin amacı, Türkçe matematik sorularını yerel dil modelleriyle adım adım çözen, "
    "son cevabı modelden bağımsız bir doğrulayıcıyla denetleyen ve farklı modellerin "
    "başarımını tekrar üretilebilir biçimde karşılaştıran bir sistem geliştirmektir. Proje "
    "başında üç araştırma sorusu belirlenmiştir:"
)
bullets(
    [
        "Seçilen modeller aynı sorularda hangi son cevap doğruluğuna ulaşıyor?",
        "Hatalar konuya ve zorluk düzeyine göre nasıl dağılıyor?",
        "Cevap anahtarı karşılaştırması ile sembolik ve sayısal doğrulama hangi durumları "
        "güvenilir biçimde kapsıyor?",
    ]
)
p(
    "Proje ilerledikçe dördüncü bir soru eklenmiştir: Tek bir tüketici ekran kartıyla ve cevap "
    "anahtarı kullanmadan, YKS düzeyindeki Türkçe sorularda ne kadar yüksek ve güvenilir bir "
    "doğruluğa ulaşılabilir?"
)
h2("1.2. Projenin Özgün Yönü")
p(
    "Literatürdeki araç destekli çalışmalarda sembolik hesaplama genellikle modelin çözmesine "
    "yardım etmek için kullanılır (Gao ve ark., 2023; Chen ve ark., 2023). Bu projede ise SymPy "
    "modele araç olarak verilmez; dışarıdan, kısıtlı ve süre sınırlı bir **bağımsız "
    "doğrulayıcı** olarak çalışır ve doğrulayıcının karar veremediği durumlar yanlış sayılmak "
    "yerine ayrı raporlanır. Bunun yanında projenin özgün yönleri şunlardır: MEB deneme "
    "sınavlarından hazırlanan 996 soruluk açık uçlu Türkçe değerlendirme kümesi; ara adımlardaki "
    "eşitlikleri denetleyen adım doğrulayıcısı; anahtarsız çalışan ve kendi güven düzeyini "
    "bildiren kademeli Akıllı Çözücü; deneylerin sonuçlar görülmeden dondurulan protokollerle "
    "yürütülmesi ve bütün denemelerin veritabanında kayıtlı tutulması."
)
h2("1.3. Raporun Düzeni")
p(
    "İkinci bölümde konuyla ilgili çalışmalar özetlenmektedir. Üçüncü bölümde sistemin "
    "mimarisi, kullanılan veri kümeleri, modeller, doğrulama yöntemleri ve deney protokolleri "
    "anlatılmaktadır. Dördüncü bölümde üç aşamada (Faz 1, v2 ve v3) elde edilen sonuçlar, "
    "doğrulayıcının güvenilirlik ölçümleri ve yazılım testleri sunulup tartışılmaktadır. Beşinci "
    "bölümde sonuçlar özetlenmekte ve öneriler verilmektedir."
)

# ---------------------------------------------------------------- 2. KAYNAK ARAŞTIRMASI
h1("2. KAYNAK ARAŞTIRMASI")
p(
    "Kaynak taraması arXiv, ACL Anthology, NeurIPS/ICLR/ICML bildiri kitapları ve ilgili "
    "dergilerde, matematiksel akıl yürütme, cevap doğrulama, veri kirlenmesi ve Türkçe "
    "değerlendirme anahtar kelimeleriyle yapılmıştır. Bu bölümde projenin tasarımını doğrudan "
    "etkileyen çalışmalar dört başlık altında özetlenmektedir."
)
h2("2.1. Veri Kümeleri ve Değerlendirme")
p(
    "GSM8K, yaklaşık 8,500 ilkokul düzeyinde çok adımlı sözel problemden oluşur ve yalnız son "
    "sayısal cevap üzerinden değerlendirilir (Cobbe ve ark., 2021). Aynı çalışma, birden fazla "
    "aday çözüm üretip bunları ayrı bir doğrulayıcı modelle sıralamanın tek seferlik çözümden "
    "daha başarılı olduğunu göstermiştir. MATH kümesi 12,500 yarışma problemini konu ve "
    "zorluğa göre etiketler; cevaplar normalize edilmiş metin eşleşmesiyle puanlandığı için "
    "0.5 ile 1/2 gibi eşdeğer yazımlar kaçırılabilir (Hendrycks ve ark., 2021). Ahn ve ark. "
    "(2024), farklı değerlendirme ayarlarının sonuçların karşılaştırılmasını zorlaştırdığını "
    "vurgulamıştır. Bu bulgular projede konu ve zorluk etiketli bir soru şemasının, son cevap "
    "odaklı birincil ölçümün ve metin eşleşmesi yerine sembolik eşdeğerlik denetiminin "
    "seçilmesine yol açmıştır."
)
h2("2.2. İstem Teknikleri ve Çoklu Örnekleme")
p(
    "İsteme adım adım çözülmüş örnekler eklemek (düşünce zinciri, CoT) büyük modellerin "
    "aritmetik başarısını belirgin biçimde artırır (Wei ve ark., 2022); örnek verilmeden "
    "yalnız adım adım düşünülmesinin istenmesi de benzer kazanım sağlar (Kojima ve ark., 2022). "
    "Öz tutarlılık (self-consistency) yönteminde birden fazla çözüm örneklenir ve en sık çıkan "
    "cevap seçilir (Wang ve ark., 2023). Minerva, cevap eşdeğerliğini SymPy ile denetlemiştir "
    "(Lewkowycz ve ark., 2022). Projedeki Akıllı Çözücü, öz tutarlılık fikrini anahtarsız bir "
    "karar kuralına dönüştürür: üç bağımsız çözümün oybirliği kabul ölçütü, oybirliğinin "
    "olmaması ise daha güçlü modele aktarma işareti olarak kullanılır. Yeni nesil düşünen "
    "modeller (OpenAI, 2025; Yang ve ark., 2025) cevap vermeden önce uzun bir iç akıl yürütme "
    "üretir; v3'te bu modeller kullanılmıştır."
)
h2("2.3. Araç Destekli Çözüm ve Doğrulama")
p(
    "PAL ve Program-of-Thoughts yöntemleri modelin hesaplamayı Python kodu olarak yazmasını ve "
    "kodun yorumlayıcıda çalıştırılmasını önerir (Gao ve ark., 2023; Chen ve ark., 2023). "
    "MathPrompter aynı problem için birden fazla ifade üretip sonuçların uyuşmasına göre güven "
    "belirler (Imani ve ark., 2023). Toolformer modelin araçları ne zaman çağıracağını kendi "
    "öğrenebildiğini göstermiştir (Schick ve ark., 2023). SymPy, kesin rasyonel aritmetik ve "
    "ifade eşdeğerliği sağlayan açık kaynaklı bir sembolik hesaplama kütüphanesidir (Meurer ve "
    "ark., 2017). Lightman ve ark. (2024) yalnız son cevabı denetlemek ile her adımı ayrı "
    "denetlemeyi karşılaştırmış, doğru son cevabın doğru adımları garanti etmediğini "
    "göstermiştir. Bu bulgu projede ara adım doğrulayıcısının geliştirilmesine ve adım "
    "kalitesinin insan incelemesiyle ölçülmesine temel olmuştur."
)
h2("2.4. Güvenilirlik ve Türkçe Çalışmalar")
p(
    "Zhang ve ark. (2024), GSM8K'ye benzer biçimde hazırlanan yeni bir kümede bazı modellerin "
    "başarısının belirgin biçimde düştüğünü ve bunun eğitim verisine sızmış sorulara bağlı "
    "olabileceğini göstermiştir. GSM-Symbolic, sorulardaki sayılar değiştirildiğinde başarımın "
    "düştüğünü raporlamıştır (Mirzadeh ve ark., 2025). Turpin ve ark. (2023) ise düşünce "
    "zinciri açıklamalarının modelin cevabı verme nedenini her zaman yansıtmadığını "
    "göstermiştir. Projede bu nedenle değerlendirme kümesi geliştirme kümesinden ayrı tutulmuş, "
    "ayarlar yalnız geliştirme bölümünde yapılmış ve katsayıları değiştirerek ezberi sınayan "
    "bir pertürbasyon testi eklenmiştir."
)
p(
    "TurkishMMLU, lise müfredatından 10,000'den fazla çoktan seçmeli soru içerir ve modellerin "
    "özellikle matematikte zorlandığını raporlar (Yüksel ve ark., 2024). Gedik ve Güngör (2023) "
    "İngilizce sözel problem kümelerini Türkçeye çevirerek diziden diziye modelleri denemiştir. "
    "Pardos ve Bhandari (2024), dil modeli tarafından üretilen matematik ipuçlarının %32'sinin "
    "kalite kontrolünden geçemediğini ve öz tutarlılığın bu oranı düşürdüğünü göstermiştir. Bu "
    "çalışmalar, Türkçe ve açık uçlu sorularda otomatik doğrulanan çözümlerin incelenmesinde "
    "bir boşluk bulunduğunu ve çözümlerin denetimsiz sunulmasının riskli olduğunu "
    "göstermektedir."
)

# ---------------------------------------------------------------- 3. MATERYAL VE YÖNTEM
h1("3. MATERYAL VE YÖNTEM")
p(
    "Proje, birbirini izleyen üç aşamada geliştirilmiştir. **Faz 1**'de sistemin temel "
    "altyapısı kurulmuş ve 90 soruluk özgün bir kümede iki model karşılaştırılmıştır. **v2** "
    "aşamasında YKS düzeyindeki 996 soruluk meb-yks kümesi hazırlanmış ve beş model "
    "karşılaştırılmıştır. **v3** aşamasında ise kademeli Akıllı Çözücü geliştirilmiş ve ayrı bir "
    "test bölümünde değerlendirilmiştir. Her aşamanın ayarları, sonuçlar görülmeden önce depoda "
    "ayrı bir protokol belgesiyle dondurulmuştur."
)
h2("3.1. Sistem Mimarisi")
p(
    "Sistemin genel yapısı Şekil 3.1'de verilmiştir. Kullanıcı web arayüzünden bir soru seçer, "
    "kendi sorusunu yazar ya da sorunun fotoğrafını yükler. "
    "FastAPI arka ucu soruyu sürümlü bir istemle (prompt) birlikte "
    "Ollama üzerinde çalışan modele gönderir. Modelden adımları ve son cevabı ayrı alanlarda "
    "içeren JSON biçiminde bir yanıt istenir. Yanıt ayrıştırıldıktan sonra son cevap ve ara "
    "adımlar doğrulayıcıya verilir; deneme, ham yanıt, süre, model ve istem bilgileriyle "
    "birlikte tek bir işlemde (transaction) PostgreSQL'e yazılır. Cevap anahtarı hiçbir "
    "aşamada modele gönderilmez."
)
fig("teslim/sekil/mimari.png", "Şekil 3.1. Sistem mimarisi", 15.0)
p(
    "Arka uçtaki başlıca uç noktalar Çizelge 3.1'de, kullanılan teknolojiler Çizelge 3.2'de "
    "verilmiştir. Uç noktaların tam listesi ve denenebilir belgeleri uygulama çalışırken "
    "/docs adresinde otomatik olarak sunulur."
)
table(
    "Çizelge 3.1. Başlıca API uç noktaları",
    ["Uç nokta", "Görev"],
    [
        ["GET /questions", "Veri kümesindeki soruları listeler"],
        ["POST /solve", "Seçilen modelle tek çözüm üretir, doğrular ve kaydeder"],
        ["POST /solve_v3", "Akıllı Çözücü (kademeli, anahtarsız karar)"],
        ["POST /photo/read, /photo/solve", "Fotoğraftaki soruyu okur ve çözer"],
        ["POST /group", "Birden fazla cevabı eşdeğerliğe göre kümeler ve oylar"],
        ["GET /experiments/{id}/summary", "Toplu deneyin özetini, konu ve zorluk kırılımını verir"],
        ["GET /experiments/{id}/analysis", "Bootstrap güven aralıkları ve model farkları"],
        ["GET /attempts/{id}", "Kayıtlı bir denemenin tüm ayrıntıları"],
    ],
    [5.5, 10.0],
)
table(
    "Çizelge 3.2. Kullanılan teknolojiler",
    ["Katman", "Teknoloji", "Kullanım amacı"],
    [
        ["Dil ve paketleme", "Python 3.12, uv", "Kilit dosyasıyla tekrar üretilebilir kurulum"],
        ["Arka uç", "FastAPI, Pydantic", "REST API, veri doğrulama, otomatik belgeler"],
        ["Doğrulama", "SymPy", "Kesin rasyonel ve sembolik eşdeğerlik denetimi"],
        ["Veritabanı", "PostgreSQL 17, SQLAlchemy, Alembic", "Kalıcı kayıt ve şema göçleri"],
        ["Model sunucusu", "Ollama", "Açık kaynak modelleri yerel GPU'da çalıştırma"],
        ["Arayüz", "HTML, CSS, JavaScript, KaTeX; Streamlit", "Web arayüzü ve analiz paneli"],
        ["Kalite", "pytest, Ruff, GitHub Actions", "Birim/entegrasyon testi, biçim, sürekli test"],
        ["Altyapı", "Docker Compose", "Veritabanının tek komutla kurulması"],
    ],
    [3.2, 5.6, 6.7],
)
h2("3.2. Veri Kümeleri")
p(
    "Projede kullanılan soru kümeleri Çizelge 3.3'te verilmiştir. Her soru kimlik, konu, "
    "zorluk, cevap türü, tanım kümesi, varsayımlar, örnek çözüm, kaynak ve inceleme bilgisi "
    "içeren sürümlü bir JSON şemasıyla saklanır; deneyler kümenin sürümünü ve dosya özetini "
    "(SHA-256) birlikte kaydeder. Ana değerlendirme kümesi olan meb-yks, MEB/OGM tarafından "
    "yayımlanan TYT ve AYT deneme sınavlarındaki matematik sorularından, şıklar kaldırılarak "
    "açık uçlu hâle getirilmiştir. Cevabı şıklara bağlı olan sorular tek bir kesin değer "
    "isteyecek biçimde yeniden yazılmış, geometri sorularındaki şekiller metne çevrilmiştir. "
    "Soruların tamamı tek tek incelenip onaylanmıştır. ÖSYM sorularının telif durumu nedeniyle "
    "kümeye alınmamış, yalnız Bölüm 3.7'deki ölçümde yerel olarak kullanılmış ve "
    "dağıtılmamıştır."
)
table(
    "Çizelge 3.3. Soru kümeleri",
    ["Küme", "Soru", "İçerik", "Kullanıldığı yer"],
    [
        ["bmu-development", "30", "Aritmetik, doğrusal denklem, polinom", "Faz 1 geliştirme"],
        ["bmu-evaluation", "90", "Aynı konular; 36 kolay, 36 orta, 18 zor", "Faz 1 değerlendirme"],
        ["gsm8k-sample", "100", "GSM8K'den örneklem (İngilizce)", "Faz 1 ikincil ölçüm"],
        ["bmu-yks-development", "24", "YKS tarzı kısa sorular", "v2 ön deneme, model seçimi"],
        ["meb-yks", "996", "TYT 501 (orta) + AYT 495 (zor), 13 konu", "v2 ve v3 ana küme"],
    ],
    [3.6, 1.4, 6.0, 4.5],
)
p(
    "v3 aşamasında meb-yks kümesi kitapçık bazında ikiye ayrılmıştır: 11–15 numaralı TYT ve AYT "
    "denemelerinden oluşan 294 soruluk **test** bölümü ve kalan 702 soruluk **geliştirme** "
    "bölümü. Bütün ayarlar ve istem seçimi yalnız geliştirme bölümünden konu ve zorluk oranına "
    "göre seçilen 20 ve 100 soruluk alt kümelerde yapılmış, test bölümü protokol dondurulduktan "
    "sonra yalnız bir kez çalıştırılmıştır."
)
h2("3.3. Dil Modelleri")
p(
    "Karşılaştırılan ve soru çözen bütün modeller Ollama ile yerelde çalıştırılmış, soru "
    "çözümünde ücretli bir API kullanılmamıştır. Faz 1 "
    "ve v2 denemeleri RTX 4060 ve RTX 5090 ekran kartlarında, v3 ve bütün canlı denemeler RTX "
    "5070 Ti (16 GB VRAM, 64 GB RAM) üzerinde yapılmıştır. Kullanılan modeller Çizelge 3.4'te "
    "verilmiştir. Model dosyalarının özet değerleri (digest) her deneyde kaydedilmiş, koşu "
    "sırasında değişen model ile deneme sürdürülmesi engellenmiştir."
)
table(
    "Çizelge 3.4. Kullanılan dil modelleri",
    ["Model", "Parametre", "Kullanıldığı aşama"],
    [
        ["qwen2.5:7b", "7.6 milyar", "Faz 1, v2"],
        ["llama3.1:8b", "8.0 milyar", "Faz 1, v2"],
        ["qwen3:8b (düşünme kapalı)", "8.2 milyar", "v2"],
        ["gemma3:4b", "4.3 milyar", "v2"],
        ["mistral:7b", "7.2 milyar", "v2"],
        ["gpt-oss:20b (düşünme: orta)", "20.9 milyar (MoE)", "v3 aşama 1"],
        ["qwen3.6:35b-a3b (düşünme açık)", "34.7 milyar (MoE, 3 milyar etkin)", "v3 aşama 2"],
        ["qwen3.6-gorsel:35b", "Aynı model ve görme parçası", "Fotoğraflı sorular"],
    ],
    [5.6, 5.4, 4.5],
)
h2("3.4. Son Cevap Doğrulayıcısı")
p(
    "Doğrulayıcı, modelin son cevabını cevap anahtarıyla karşılaştırır ve üç sonuçtan birini "
    "verir: doğru, yanlış ya da doğrulanamadı. Model metni hiçbir zaman eval veya sympify ile "
    "doğrudan çalıştırılmaz. Cevap önce izin verilen düğümlerle sınırlı bir soyut sözdizimi "
    "ağacına (AST) ayrıştırılır; ifade boyutu ve karmaşıklığı sınırlanır ve karşılaştırma ayrı "
    "bir süreçte 3 saniyelik süre sınırıyla yapılır. Böylece kötü niyetli ya da aşırı büyük "
    "bir ifade sistemi kilitleyemez."
)
bullets(
    [
        "Tam sayı ve kesirler kesin rasyonel aritmetikle karşılaştırılır (2/4 ile 1/2 eşittir).",
        "Ondalık tolerans yalnız soru açıkça yaklaşık değer istiyorsa kullanılır.",
        "Sembolik ifadeler tanım kümesi korunarak karşılaştırılır; gerçek sayılarda x/x ile 1 "
        "eşit sayılmaz.",
        "Kök, üs, aralık, eşitsizlik ve küme cevapları desteklenir; desteklenmeyen biçimler "
        "yanlış değil doğrulanamadı olarak işaretlenir.",
        "Bozuk biçimli yanıtlar, zaman aşımları ve sağlayıcı hataları matematik hatası sayılmaz; "
        "ancak doğruluğun paydasında tutulur.",
    ]
)
p(
    "Birincil ölçüm Eşitlik 3.1'deki doğruluktur. Paydada geçersiz yanıtlar da bulunduğundan "
    "bir modelin biçim hataları doğruluğunu düşürür; bu sayede modeller arasında adil bir "
    "karşılaştırma yapılır."
)
eq("Doğruluk = Doğru deneme sayısı / Planlanan deneme sayısı", "(3.1)")
h2("3.5. Ara Adım Doğrulayıcısı ve Ağırlıklı Oylama")
p(
    "Doğru son cevap, çözümün doğru olduğunu garanti etmez (Lightman ve ark., 2024). Bu nedenle "
    "çözüm adımlarındaki eşitlik ve eşitsizlik zincirlerini ayıklayıp her geçişi SymPy ile "
    "denetleyen bir ara adım doğrulayıcısı geliştirilmiştir. Örneğin bir adımda yazılan "
    "-3·(-3) + 5 = -3·3 + 5 geçişi 14 ≠ -4 olduğu için hesap hatası olarak işaretlenir. Adım "
    "doğrulayıcısının çıktısı, birden fazla modelin cevaplarının oylandığı **süreç ağırlıklı "
    "oylamada** kullanılır: hatasız doğrulanmış adımlar içeren çözümün oyu 1.2, her hatalı "
    "adım içinse oy yarıya indirilir. Cevaplar oylanmadan önce doğrulayıcının eşitlik kuralına "
    "göre kümelenir; böylece 0.5 ile 1/2 aynı oy kümesine düşer."
)
h2("3.6. Akıllı Çözücü (v3)")
p(
    "v2 sonuçları, küçük modellerin YKS düzeyinde yetersiz kaldığını göstermiştir (Bölüm 4.2). "
    "Daha güçlü modeller ise daha yavaştır ve 16 GB belleğe tam sığmaz. Akıllı Çözücü bu "
    "dengeyi kademeli bir yapıyla kurar (Şekil 3.2):"
)
bullets(
    [
        "**Aşama 1:** gpt-oss:20b, math-solution-v4 istemiyle ve 0.7 sıcaklıkla soruyu üç kez "
        "bağımsız olarak çözer (seed 0, 1, 2). Üç istek paralel gönderilir.",
        "**Karar:** Üç cevap doğrulayıcının eşitlik kuralına göre aynı kümedeyse cevap kabul "
        "edilir; güven düzeyi **yüksek** olarak bildirilir.",
        "**Aşama 2:** Oybirliği yoksa (farklı cevap, geçersiz yanıt veya kesilme) soru "
        "qwen3.6:35b-a3b modeline aktarılır. Bu modelin cevabı aşama 1 cevaplarından biriyle "
        "uyuşursa güven **orta**, uyuşmazsa **düşük** olur. Aşama 2 de geçerli cevap veremezse "
        "aşama 1'in en çok oy alan cevabı düşük güvenle döndürülür.",
    ]
)
fig("teslim/sekil/akilli_cozucu.png", "Şekil 3.2. Akıllı Çözücü'nün karar akışı", 15.0)
p(
    "Karar kuralı cevap anahtarını hiçbir zaman kullanmaz; anahtar yalnız sonradan puanlama "
    "için kullanılır. Böylece aynı sistem, cevabı bilinmeyen gerçek kullanıcı sorularında da "
    "çalışır ve her cevapla birlikte bir güven düzeyi bildirir. Hızlı model soruların "
    "çoğunda oybirliğine vardığı için yavaş model yalnız zor sorularda devreye girer."
)
h2("3.7. Fotoğraflı Sorular")
p(
    "Akıllı Çözücü yalnız yazılı soruları çözer. YKS'de sorulan şekilli soruları da çözebilmek "
    "için sisteme bir fotoğraf yolu eklenmiştir. Görsel model (qwen3.6-gorsel:35b) önce soruyu "
    "yazıya döker: metin, şıklar ve şeklin olup olmadığı. Şekil yoksa okunan metin değişmeyen "
    "Akıllı Çözücü ile çözülür. Şekil varsa aynı görsel model doğrudan fotoğrafa bakarak iki "
    "bağımsız çözüm üretir; cevaplar ayrışırsa üçüncü bir çözümle oylama yapılır. Bu yolda da "
    "karar cevap anahtarını kullanmaz."
)
p(
    "Model ve karar kuralı, MEB'in MEBİ denemelerinden seçilen 24'er soruluk iki ayar bölümünde "
    "belirlenmiş, protokol sınav soruları çözülmeden önce dondurulmuştur "
    "(docs/PROTOCOL_PHOTO.md). Ölçümde 2026 YKS'nin 79 ve 2025 YKS'nin 80 TYT-AYT matematik "
    "sorusu, MEB OGM Materyal'in yayımladığı kitaplardaki görselleriyle kullanılmıştır. 2026 "
    "koşusunda görülen iki eksik (harf yerine değer yazılan cevabın şıkka çevrilmesi ve metin "
    "yolu cevap üretemezse fotoğraf yolunun denenmesi) 2025 koşusundan önce düzeltilmiş, 2026 "
    "sonucu değiştirilmemiştir. Bu ölçümde %95 Wilson güven aralığı verilmiştir."
)
p(
    "Yanlışların çoğu, modelin düşünme sınırına takıldığı şekilli sorularda görülmüştür. Bu "
    "nedenle sınırın 5000 parçadan 9000 parçaya çıkarılması ayrıca ölçülmüştür. Ayar, 40 MEBİ "
    "sorusunda seçilmiş (27 yerine 32 doğru), karar kuralı da ölçümden önce yazılmıştır: yeni "
    "sınır, 2023 ve 2024 YKS'nin daha önce kullanılmamış 67 şekilli sorusunda en az 3 soru fazla "
    "doğru yaparsa sisteme alınacaktır. İki sınır aynı üretimler üzerinde karşılaştırılmıştır: "
    "5000 parçada kesilen düşünmeden çıkan cevap ile 9000 parçadaki cevap."
)
h2("3.8. Deney Protokolleri ve İstatistiksel Yöntem")
p(
    "Her deney aşamasında veri kümesi sürümü, istem sürümü, modeller ve model özetleri, "
    "sıcaklık, tekrar sayısı, çıktı sınırı ve doğrulayıcı sürümü deneyden önce bir protokol "
    "belgesinde sabitlenmiştir (Çizelge 3.5). Deneme kimlikleri deney, model, soru ve tekrar "
    "sırasından türetildiği için kesilen bir deney mükerrer kayıt oluşturmadan sürdürülebilir. "
    "Protokol dışı yapılan her kontrol raporlarda keşifsel olarak ayrıca belirtilmiştir."
)
table(
    "Çizelge 3.5. Deney protokollerinin özeti",
    ["", "Faz 1", "v2", "v3"],
    [
        ["Küme", "bmu-evaluation (90)", "meb-yks (996)", "meb-yks test (294)"],
        ["Modeller", "qwen2.5:7b, llama3.1:8b", "5 model (Çizelge 3.4)", "gpt-oss:20b → qwen3.6"],
        ["İstem", "math-solution-v2", "math-solution-v3", "math-solution-v4"],
        ["Tekrar, sıcaklık", "3, T = 0.7", "3, T = 0.7", "3 (+1), T = 0.7"],
        ["Deneme sayısı", "540 (+600 GSM8K)", "14,940", "882 + 76"],
        ["Donanım", "RTX 4060 8 GB", "RTX 5090 32 GB", "RTX 5070 Ti 16 GB"],
    ],
    [3.0, 4.0, 4.0, 4.5],
)
p(
    "Güven aralıkları soru düzeyinde bootstrap yöntemiyle hesaplanmıştır (Efron ve Tibshirani, "
    "1993): sorular yerine koyarak 10,000 kez yeniden örneklenmiş (seed 2026), her örnekte "
    "doğruluk hesaplanmış ve %2.5 ile %97.5 yüzdelikleri alınmıştır. Aynı sorunun tekrarları "
    "bağımsız gözlem sayılmamıştır. İki yöntem arasındaki fark, aynı soru örneklemi üzerinde "
    "eşleştirilmiş bootstrap ile hesaplanmıştır. İnsan ve model değerlendiricilerin uyumu Cohen "
    "kappa katsayısıyla ölçülmüş (Cohen, 1960) ve Landis ve Koch (1977) ölçeğine göre "
    "yorumlanmıştır."
)
h2("3.9. Yazılım Testleri")
p(
    "Proje 33 test dosyasında 433 otomatik testle denetlenmektedir. Testler veri kümesi "
    "şemasını, doğrulayıcının sınır durumlarını (eşdeğer kesir, işaret, tolerans sınırı, tanım "
    "kümesi, desteklenmeyen ve kaynak tüketen ifadeler, süre aşımı), sağlayıcı sözleşmesini, "
    "yanıt ayrıştırıcısını, oylamayı, Akıllı Çözücü'nün karar kurallarını, API hata "
    "durumlarını ve arayüz yardımcılarını kapsar. PostgreSQL testleri geçici bir şemada şema "
    "göçlerini ileri-geri, deney sürdürmeyi ve yazma hatasında tam geri almayı sınar. Her "
    "değişiklikte GitHub Actions üzerinde biçim denetimi, testler ve veritabanı entegrasyon "
    "testleri çalıştırılmıştır."
)

# ---------------------------------------------------------------- 4. SONUÇLAR
h1("4. ARAŞTIRMA SONUÇLARI VE TARTIŞMA")
p(
    "Bu bölümde sırasıyla Faz 1, v2 ve v3 deneylerinin sonuçları, doğrulayıcının güvenilirliği "
    "ve yazılım testleri sunulmaktadır. Farklı aşamalar farklı küme, istem ve donanımla "
    "yürütüldüğünden yalnız aynı sorular üzerinde yapılan karşılaştırmalar birlikte "
    "yorumlanmıştır."
)
h2("4.1. Faz 1: Temel Kümede İki Model")
p(
    "Faz 1'de 90 soruluk özgün değerlendirme kümesinde iki model üçer tekrarla çalıştırılmıştır "
    "(Çizelge 4.1). qwen2.5:7b, llama3.1:8b'den 17.0 puan önde olmuş, fark güven aralığına göre "
    "anlamlı bulunmuştur (+8.9 ile +25.2). Altı cevabın oylandığı çoklu model oylaması 90 "
    "sorunun 86'sını (%96) doğru cevaplamıştır. Bu basit kümede modeller başarılı olmakla "
    "birlikte zor sorularda belirgin bir düşüş gözlenmiştir (qwen2.5:7b için 40/54)."
)
table(
    "Çizelge 4.1. Faz 1 değerlendirme kümesi sonuçları",
    ["Model", "Doğru", "Doğruluk [%95 GA]", "GSM8K örneklemi"],
    [
        ["qwen2.5:7b", "235/270", "%87.0 [81.5, 91.9]", "%65.3"],
        ["llama3.1:8b", "189/270", "%70.0 [62.6, 77.4]", "%56.3"],
        ["Oylama (2 model × 3)", "86/90 soru", "%96", "—"],
    ],
    [4.4, 3.0, 4.6, 3.5],
)
h2("4.2. v2: YKS Kümesinde Beş Model")
p(
    "v2 final deneyinde beş model meb-yks kümesinin 996 sorusunu üçer kez çözmüş, 14,940 "
    "denemenin tamamı kaydedilmiştir. Sonuçlar Çizelge 4.2'de verilmiştir. En iyi model "
    "qwen3:8b %31.8'de kalmıştır. Eşleştirilmiş farklara göre sıralama qwen3:8b > {qwen2.5:7b, "
    "gemma3:4b} > llama3.1:8b > mistral:7b biçimindedir; qwen2.5:7b ile gemma3:4b arasındaki "
    "farkın aralığı sıfırı içerdiği için bu iki model ayırt edilememiştir."
)
table(
    "Çizelge 4.2. v2 final deneyi sonuçları (meb-yks, 996 soru × 3 tekrar)",
    ["Model", "Doğruluk [%95 GA]", "Geçerli yanıtlarda", "Medyan süre"],
    [
        ["qwen3:8b", "%31.8 [29.4, 34.2]", "%34.8", "2.06 sn"],
        ["qwen2.5:7b", "%13.6 [12.0, 15.2]", "%14.6", "1.55 sn"],
        ["gemma3:4b", "%12.3 [10.8, 13.9]", "%16.4", "2.18 sn"],
        ["llama3.1:8b", "%3.9 [3.1, 4.8]", "%5.1", "1.63 sn"],
        ["mistral:7b", "%0.7 [0.4, 1.0]", "%2.8", "1.84 sn"],
        ["Süreç ağırlıklı oylama", "%32.2", "—", "—"],
    ],
    [4.4, 4.4, 3.4, 3.3],
)
p(
    "Düşük doğruluğun doğrulayıcıdan kaynaklanıp kaynaklanmadığı ayrıca denetlenmiştir. "
    "qwen3:8b'nin yanlış sayılan 1,779 denemesinden rastgele seçilen 25'i elle incelenmiş ve "
    "25'inin de gerçekten yanlış olduğu görülmüştür. Örtük çarpım (2√2) ve ondalık yaklaşım "
    "gibi doğrulayıcı sınırlılıkları en fazla 10 denemeyi (< %0.1) etkilemektedir. Geçersiz "
    "yanıtların çoğu çıktının 1024 token sınırında kesilmesinden kaynaklanmış; gemma3:4b "
    "denemelerinin %18.2'si bu nedenle cevapsız kalmıştır. mistral:7b denemelerinin %71'i ise "
    "sayı yerine açıklama ya da çözülmemiş ifade verdiği için doğrulanamamıştır."
)
p(
    "Konulara göre bakıldığında bütün modellerde en zayıf konular geometri, sayma-olasılık ve "
    "sözel problemlerdir (Şekil 4.1). Fonksiyonlar, logaritma, polinom ve analiz gibi sembolik "
    "işlem ağırlıklı konularda doğruluk belirgin biçimde yüksektir. Beş modelin oylanması en "
    "iyi tek modeli geçememiştir: üç model %14'ün altında olduğundan yanlış cevaplar oyları "
    "dağıtmıştır. Buna karşın soruların %58.9'unda en az bir denemenin doğru olması, doğru "
    "cevabın çoğu zaman adaylar arasında bulunduğunu, ancak küçük modellerle güvenilir biçimde "
    "seçilemediğini göstermiştir. Bu bulgu v3 tasarımının çıkış noktası olmuştur."
)
fig(
    "reports/charts/v2/model_accuracy_by_topic.png",
    "Şekil 4.1. v2 deneyinde modellerin konulara göre doğruluğu (%)",
    15.0,
)
h2("4.3. v3: Akıllı Çözücü")
p(
    "Akıllı Çözücü, protokol dondurulduktan sonra 294 soruluk test bölümünde bir kez "
    "çalıştırılmıştır (aşama 1: 882 deneme, aşama 2: 76 deneme). Sonuçlar Çizelge 4.3 ve Şekil "
    "4.2'de verilmiştir. Kademeli sistem 294 sorunun 287'sini doğru cevaplamış (%97.6), aynı "
    "sorularda en iyi v2 modeli olan qwen3:8b'yi eşleştirilmiş farkla 66.0 puan [61.3, 70.5] "
    "geçmiştir."
)
table(
    "Çizelge 4.3. v3 test sonuçları ve aynı 294 soruda v2 modelleri",
    ["Yöntem", "Doğruluk [%95 GA]"],
    [
        ["v3 Akıllı Çözücü (kademeli)", "%97.6 [95.9, 99.3]"],
        ["v3 aşama 1: üç çözüm çoğunluk oylaması", "%91.5 [88.1, 94.6]"],
        ["v3 aşama 1: tek çözüm (gpt-oss:20b)", "%86.4 [82.3, 90.1]"],
        ["v2 qwen3:8b", "%31.6 [27.3, 36.1]"],
        ["v2 qwen2.5:7b", "%13.5 [10.7, 16.6]"],
        ["v2 gemma3:4b", "%13.0 [10.2, 16.1]"],
        ["v2 llama3.1:8b", "%4.1 [2.7, 5.6]"],
        ["v2 mistral:7b", "%0.6 [0.1, 1.1]"],
    ],
    [9.5, 6.0],
)
fig(
    "teslim/sekil/v3_v2_dogruluk.png",
    "Şekil 4.2. Test bölümünde v3 yöntemleri ile v2 modellerinin doğruluğu",
    15.0,
)
p(
    "Aşamaların katkısı ayrı ayrı izlenebilir: tek bir gpt-oss:20b çözümü %86.4, aynı modelin "
    "üç çözümünün oylanması %91.5 doğruluk vermiştir. Oybirliği olmayan 76 sorunun (%26) "
    "aktarıldığı ikinci aşama bunların 72'sini doğru cevaplamıştır (%94.7). İkinci aşamanın "
    "geçerli cevap veremediği iki soruda aşama 1'in çoğunluk cevabı kullanılmış ve ikisi de "
    "doğru çıkmıştır; toplam doğruluk böylece %97.6'ya ulaşmıştır. Zorluğa göre "
    "doğruluk TYT sorularında %97.9, AYT sorularında %97.3 "
    "olmuştur. v2'de en zayıf konu olan geometride doğruluk %21.9'dan %98.4'e çıkmıştır. "
    "Toplu koşuda soru başına ortalama süre yaklaşık 26 saniyedir; oybirliği olan sorular arayüzde "
    "15–30 saniyede, aktarılan sorular ise ek olarak 2–5 dakikada cevaplanmaktadır."
)
h2("4.4. Güven Düzeyinin Kalibrasyonu")
p(
    "Akıllı Çözücü'nün bildirdiği güven düzeyinin gerçek doğrulukla ilişkisi Çizelge 4.4'te "
    "verilmiştir. Yüksek ve orta güvenli cevapların doğruluğu %96'nın üzerindedir. Yedi hatanın "
    "beşi, üç bağımsız çözümün aynı yanlış cevapta birleştiği sorulardır; bu tür hataları "
    "anahtarsız bir oybirliği kuralı ayırt edemez. Bu sorularda cevap anahtarının da yeniden "
    "kontrol edilmesi önerilmiştir. Kalan iki hata ikinci aşamanın yanlış cevabıdır."
)
table(
    "Çizelge 4.4. Güven düzeyine göre doğruluk (test bölümü)",
    ["Güven düzeyi", "Soru", "Doğru", "Doğruluk"],
    [
        ["Yüksek (aşama 1 oybirliği)", "218", "213", "%97.7"],
        ["Orta (aşama 2, aşama 1'den biriyle uyuşuyor)", "63", "61", "%96.8"],
        ["Düşük", "13", "13", "%100"],
    ],
    [7.5, 2.5, 2.5, 3.0],
)
h2("4.5. Doğrulayıcının Güvenilirliği")
p(
    "Ara adım doğrulayıcısı, Faz 1'deki 540 denemenin 2,074 çözüm adımı üzerinde, elle "
    "etiketlenmiş 116 hatalı deneme referans alınarak değerlendirilmiştir (Çizelge 4.5). "
    "Aritmetik ve cebirsel işlem hatalarının (hesap) %65.5'i otomatik olarak yakalanmıştır. "
    "Kaçırılan hataların çoğu, modelin eşitlik yazmadan yanlış değeri doğrudan bir sonraki "
    "adıma taşıdığı durumlardır. Doğru son cevaplı 424 denemenin yalnız 6'sında (%1.4) alarm "
    "üretilmiş; bunların 4'ünde modelin ara adımlarda gerçekten hata yapıp son cevabı şans "
    "eseri doğru bulduğu görülmüştür."
)
table(
    "Çizelge 4.5. Ara adım doğrulayıcısının hata türlerine göre yakalama oranı",
    ["Hata etiketi", "Yakalanan", "Toplam", "Oran"],
    [
        ["hesap (işlem hatası)", "38", "58", "%65.5"],
        ["kavram (yöntem hatası)", "7", "26", "%26.9"],
        ["eksik adım", "2", "6", "%33.3"],
        ["biçim", "1", "10", "%10.0"],
        ["kesilme, tutarsızlık, yanlış yorum", "0", "16", "%0.0"],
        ["Doğru çözümde yanlış alarm", "6", "424", "%1.4"],
    ],
    [7.0, 2.8, 2.8, 2.9],
)
p(
    "Açıklama kalitesi; adım doğruluğu, son cevapla tutarlılık, eksiksizlik ve açıklık "
    "ölçütlerinden oluşan bir rubrikle puanlanmıştır. Model değerlendiricinin puanlarının "
    "güvenilirliğini ölçmek için rastgele seçilen 10 açıklama ve 20 hata etiketi, ilk puanlar "
    "gizlenerek insan tarafından yeniden değerlendirilmiştir. Rubrikte 40 puanın 38'inde uyum "
    "sağlanmış (κ = 0.91, ağırlıklı κ = 0.94), hata etiketlerinde 20 denemenin 18'inde aynı "
    "etiket verilmiştir (κ = 0.85). Bu değerler Landis ve Koch (1977) ölçeğine göre çok yüksek "
    "uyuma karşılık gelir. Modellerin oybirliğiyle anahtardan farklı cevap verdiği 4 soru "
    "ayrıca incelenmiş ve dördünde de cevap anahtarının doğru olduğu görülmüştür."
)
h2("4.6. Fotoğraflı YKS Soruları")
p(
    "2025 ve 2026 YKS'nin 159 matematik sorusunun 142'si fotoğraftan doğru çözülmüştür (%89.3; "
    "Çizelge 4.6). Şekilsiz sorularda doğruluk %97.9 ile yazılı sorulardaki düzeye yakındır. "
    "Şekilli sorularda ise %76.6'ya düşmektedir; bu sorularda ilk iki çözüm aynıysa 43 cevabın "
    "37'si, çözümler ayrıştıysa 21 cevabın 12'si doğru çıkmıştır. Web arayüzü bu nedenle "
    "çözümlerin ayrıştığı cevaplarda elle kontrol ister. Ortanca süre 48 saniye, en uzun süre "
    "236 saniyedir."
)
table(
    "Çizelge 4.6. Fotoğraftan çözülen gerçek YKS matematik soruları",
    ["Bölüm", "Doğru", "Doğruluk [%95 GA]"],
    [
        ["2026 YKS", "70/79", "%88.6 [79.7, 93.9]"],
        ["2025 YKS", "72/80", "%90.0 [81.5, 94.8]"],
        ["Şekilsiz sorular (iki yıl)", "93/95", "%97.9"],
        ["Şekilli sorular (iki yıl)", "49/64", "%76.6 [64.9, 85.3]"],
        ["Toplam", "142/159", "%89.3 [83.5, 93.2]"],
    ],
    [6.5, 3.5, 5.5],
)
p(
    "Bu sonuçlar 5000 parçalık düşünme sınırıyla alınmıştır. Sınır 9000 parçaya çıkarıldığında, "
    "2023 ve 2024 YKS'nin 67 şekilli sorusunda doğru sayısı 55'ten (%82.1 [71.3, 89.4]) 63'e "
    "(%94.0 [85.6, 97.7]) yükselmiştir. Sekiz soru yalnız yeni sınırla doğru çözülmüş, yalnız eski "
    "sınırla doğru çözülen soru olmamıştır (işaret testi, p = 0.008). Önceden konan şart "
    "sağlandığı için sistem yeni sınırı kullanmaktadır. Bedeli süredir: şekilli bir sorunun çözümü "
    "ortanca 140, en çok 365 saniye sürmüştür. Sorular farklı yıllardan olduğu için bu oran "
    "Çizelge 4.6'daki %76.6 ile doğrudan karşılaştırılmamalıdır."
)
h2("4.7. Yazılım Testleri ve Kurulum")
p(
    "Teslim sürümünde PostgreSQL entegrasyon testleri dahil 433 otomatik testin tamamı "
    "başarıyla geçmiştir. Sistem, depodaki prompt.md yönergesi izlenerek boş bir "
    "klasöre kurulup çalıştırılmış ve kullanım kılavuzundaki örnek senaryo doğrulanmıştır. "
    "Ekran kartı olmayan bir bilgisayarda soru gezgini, kayıtlı 14,940 denemenin sonuç paneli "
    "ve kalite raporu çalışır; Akıllı Çözücü için en az 16 GB ekran kartı belleği gerekir."
)
fig(
    "teslim/ekran/04_cozucu_sonuc.png",
    "Şekil 4.3. Web arayüzünde Akıllı Çözücü ile çözülen örnek soru",
    15.0,
)
h2("4.8. Tartışma ve Sınırlılıklar")
p(
    "Sonuçlar, küçük modellerin Türkçe YKS sorularında yetersiz kaldığını, ancak orta "
    "büyüklükteki düşünen modellerin anahtarsız bir oybirliği kuralıyla birleştirildiğinde tek "
    "bir tüketici ekran kartında yüksek doğruluğa ulaşabildiğini göstermektedir. Bu bulgu öz "
    "tutarlılık (Wang ve ark., 2023) ve aday çözümlerin doğrulanması (Cobbe ve ark., 2021) "
    "yönündeki literatürle uyumludur. Kademeli yapının asıl katkısı, pahalı modeli yalnız "
    "belirsiz sorulara ayırması ve her cevapla birlikte anlamlı bir güven düzeyi bildirmesidir."
)
bullets(
    [
        "Test bölümü 294 sorudur; konu kırılımlarında soru sayıları küçük, aralıklar geniştir.",
        "meb-yks soruları kamuya açık MEB denemelerinden alınmıştır; modellerin bu denemeleri "
        "eğitimde görüp görmediği bilinmemektedir (Zhang ve ark., 2024).",
        "Sorular şıksız hâle getirildiği için sonuçlar şıklı sınavdaki başarıyla doğrudan "
        "karşılaştırılamaz; geometri şekillerinin metne çevrilmesinin etkisi ölçülmemiştir.",
        "v2 ve v3 farklı donanım ve ayarlarla koşulmuştur; karşılaştırma aynı sorular üzerinde, "
        "her protokolün kendi ayarlarıyla yapılmıştır.",
        "Aşama 2 modeli 16 GB belleğe sığmadığı için kısmen işlemcide çalışır ve süre donanıma "
        "bağlıdır. gpt-oss:20b adımları çoğunlukla İngilizce yazar; arayüz bunları Türkçeye "
        "çevirir, çevirinin kalitesi ölçülmemiştir.",
        "Modellerin 2023-2026 YKS sorularını eğitimde görüp görmediği denetlenememiştir. "
        "Fotoğraf ölçümü PDF'ten kesilmiş temiz görsellerle yapılmış, telefonla çekilmiş "
        "fotoğraflar ölçülmemiştir.",
        "Doğrulayıcı yalnız tek bir kesin cevabı olan soruları puanlayabilir; ispat ve açık "
        "uçlu yorum soruları kapsam dışıdır.",
    ]
)

# ---------------------------------------------------------------- 5. SONUÇLAR VE ÖNERİLER
h1("5. SONUÇLAR VE ÖNERİLER")
h2("5.1. Sonuçlar")
bullets(
    [
        "Türkçe matematik sorularını yerel modellerle çözen, son cevabı ve ara adımları modelden "
        "bağımsız olarak denetleyen, bütün denemeleri kayıt altına alan ve web arayüzüyle "
        "kullanılabilen bir sistem geliştirilmiştir.",
        "MEB deneme sınavlarından 996 soruluk açık uçlu meb-yks değerlendirme kümesi "
        "hazırlanmıştır.",
        "Beş küçük modelin karşılaştırıldığı v2 deneyinde en iyi doğruluk %31.8'de kalmış; "
        "doğruluğun düşüklüğünün doğrulayıcıdan değil modellerden kaynaklandığı gösterilmiştir.",
        "Kademeli Akıllı Çözücü, cevap anahtarı kullanmadan ayrı test bölümünde %97.6 doğruluğa "
        "ulaşmış ve en iyi v2 modelini 66.0 puan geçmiştir. Bildirdiği güven düzeyi yüksek ve "
        "orta güvende %96'nın üzerinde doğrulukla örtüşmektedir.",
        "Ara adım doğrulayıcısı hesap hatalarının %65.5'ini yakalamış, doğru çözümlerde yanlış "
        "alarm oranı %1.4'te kalmıştır.",
        "Fotoğraflı sorular yerel bir görsel modelle çözülebilmektedir. 2025 ve 2026 YKS'nin 159 "
        "matematik sorusunda doğruluk %89.3, yalnız şekilli sorularda %76.6'dır. Düşünme sınırı "
        "uzatıldığında 2023 ve 2024'ün 67 şekilli sorusunda doğruluk %82.1'den %94.0'a çıkmıştır.",
        "Akıllı Çözücü (v3) sonuçları tek bir 16 GB ekran kartıyla elde edilmiştir. Soru "
        "çözümünde ücretli servis kullanılmamış, deneyler önceden dondurulan protokollerle "
        "yürütülmüştür; sonuçlar kayıtlı dosyalardan yeniden üretilebilir.",
    ]
)
h2("5.2. Öneriler")
bullets(
    [
        "Üç çözümün aynı yanlış cevapta birleştiği durumları yakalamak için Akıllı Çözücü'ye ara "
        "adım doğrulayıcısı ya da kodla hesaplama (Gao ve ark., 2023) tabanlı ikinci bir denetim "
        "eklenebilir.",
        "Şekilli sorulardaki doğruluk, daha güçlü görsel modeller ya da şekli önce geometrik "
        "ilişkilere çeviren bir ara adımla artırılabilir.",
        "Modelin çözüm adımlarını doğrudan Türkçe yazması ince ayarla sağlanabilir.",
        "Sistem, öğrenci bilgi sistemi gibi canlı bir eğitim platformuna bağlanarak çözümler "
        "yalnız yüksek güvenle sunulup düşük güvenli sorular öğretmene yönlendirilebilir.",
        "Kirlenme etkisini ölçmek için yeni ve yayımlanmamış sorulardan oluşan bir küme ile "
        "pertürbasyon testinin tüm kümeye uygulanması önerilir.",
    ]
)

REFERENCES = [
    "Ahn, J., Verma, R., Lou, R., Liu, D., Zhang, R. and Yin, W., 2024, Large language models "
    "for mathematical reasoning: Progresses and challenges, *Proceedings of the 18th Conference "
    "of the European Chapter of the ACL: Student Research Workshop*, St. Julian's-Malta, "
    "225-237.",
    "Chen, W., Ma, X., Wang, X. and Cohen, W. W., 2023, Program of thoughts prompting: "
    "Disentangling computation from reasoning for numerical reasoning tasks, *Transactions on "
    "Machine Learning Research*.",
    "Cobbe, K., Kosaraju, V., Bavarian, M., Chen, M., Jun, H., Kaiser, L. and ark., 2021, "
    "Training verifiers to solve math word problems, *arXiv preprint*, arXiv:2110.14168.",
    "Cohen, J., 1960, A coefficient of agreement for nominal scales, *Educational and "
    "Psychological Measurement*, 20 (1), 37-46.",
    "Efron, B. and Tibshirani, R. J., 1993, An introduction to the bootstrap, *Chapman & "
    "Hall*, New York.",
    "Gao, L., Madaan, A., Zhou, S., Alon, U., Liu, P., Yang, Y., Callan, J. and Neubig, G., "
    "2023, PAL: Program-aided language models, *Proceedings of the 40th International "
    "Conference on Machine Learning*, PMLR 202, Honolulu-USA, 10764-10799.",
    "Gedik, E. ve Güngör, T., 2023, Solving Turkish math word problems by sequence-to-sequence "
    "encoder-decoder models, *Turkish Journal of Electrical Engineering and Computer Sciences*, "
    "31 (2), 431-447.",
    "Hendrycks, D., Burns, C., Kadavath, S., Arora, A., Basart, S., Tang, E., Song, D. and "
    "Steinhardt, J., 2021, Measuring mathematical problem solving with the MATH dataset, "
    "*NeurIPS Datasets and Benchmarks Track*.",
    "Imani, S., Du, L. and Shrivastava, H., 2023, MathPrompter: Mathematical reasoning using "
    "large language models, *Proceedings of the 61st Annual Meeting of the ACL: Industry "
    "Track*, Toronto-Canada, 37-42.",
    "Kojima, T., Gu, S. S., Reid, M., Matsuo, Y. and Iwasawa, Y., 2022, Large language models "
    "are zero-shot reasoners, *Advances in Neural Information Processing Systems*, 35, "
    "22199-22213.",
    "Landis, J. R. and Koch, G. G., 1977, The measurement of observer agreement for "
    "categorical data, *Biometrics*, 33 (1), 159-174.",
    "Lewkowycz, A., Andreassen, A., Dohan, D., Dyer, E., Michalewski, H., Ramasesh, V. and "
    "ark., 2022, Solving quantitative reasoning problems with language models, *Advances in "
    "Neural Information Processing Systems*, 35, 3843-3857.",
    "Lightman, H., Kosaraju, V., Burda, Y., Edwards, H., Baker, B., Lee, T., Leike, J., "
    "Schulman, J., Sutskever, I. and Cobbe, K., 2024, Let's verify step by step, *The Twelfth "
    "International Conference on Learning Representations (ICLR)*, Vienna-Austria.",
    "Meurer, A., Smith, C. P., Paprocki, M., Čertík, O., Kirpichev, S. B., Rocklin, M. and "
    "ark., 2017, SymPy: symbolic computing in Python, *PeerJ Computer Science*, 3, e103.",
    "Mirzadeh, I., Alizadeh, K., Shahrokhi, H., Tuzel, O., Bengio, S. and Farajtabar, M., "
    "2025, GSM-Symbolic: Understanding the limitations of mathematical reasoning in large "
    "language models, *The Thirteenth International Conference on Learning Representations "
    "(ICLR)*, Singapore.",
    "OpenAI, 2025, gpt-oss-120b & gpt-oss-20b model card, *arXiv preprint*, arXiv:2508.10925.",
    "Pardos, Z. A. and Bhandari, S., 2024, ChatGPT-generated help produces learning gains "
    "equivalent to human tutor-authored help on mathematics skills, *PLOS ONE*, 19 (5), "
    "e0304013.",
    "Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., Lomeli, M., Hambro, E., "
    "Zettlemoyer, L., Cancedda, N. and Scialom, T., 2023, Toolformer: Language models can "
    "teach themselves to use tools, *Advances in Neural Information Processing Systems*, 36.",
    "Turpin, M., Michael, J., Perez, E. and Bowman, S. R., 2023, Language models don't always "
    "say what they think: Unfaithful explanations in chain-of-thought prompting, *Advances in "
    "Neural Information Processing Systems*, 36.",
    "Wang, X., Wei, J., Schuurmans, D., Le, Q., Chi, E., Narang, S., Chowdhery, A. and Zhou, "
    "D., 2023, Self-consistency improves chain of thought reasoning in language models, *The "
    "Eleventh International Conference on Learning Representations (ICLR)*, Kigali-Rwanda.",
    "Wei, J., Wang, X., Schuurmans, D., Bosma, M., Ichter, B., Xia, F., Chi, E., Le, Q. and "
    "Zhou, D., 2022, Chain-of-thought prompting elicits reasoning in large language models, "
    "*Advances in Neural Information Processing Systems*, 35, 24824-24837.",
    "Yang, A., Li, A., Yang, B., Zhang, B., Hui, B., Zheng, B. and ark., 2025, Qwen3 technical "
    "report, *arXiv preprint*, arXiv:2505.09388.",
    "Yüksel, A., Köksal, A., Şenel, L. K., Korhonen, A. and Schütze, H., 2024, TurkishMMLU: "
    "Measuring massive multitask language understanding in Turkish, *Findings of the "
    "Association for Computational Linguistics: EMNLP 2024*, Miami-USA, 7035-7055.",
    "Zhang, H., Da, J., Lee, D., Robinson, V., Wu, C., Song, W. and ark., 2024, A careful "
    "examination of large language model performance on grade school arithmetic, *NeurIPS "
    "Datasets and Benchmarks Track*.",
]

EK2 = (
    "EK-2 Proje dosya yapısı ve yeniden üretim komutları",
    [
        ("backend/", "FastAPI uygulaması, sağlayıcılar, doğrulayıcı, oylama, Akıllı Çözücü"),
        ("web/", "Web arayüzü (/app)"),
        ("frontend/", "Streamlit analiz paneli"),
        ("data/", "Sürümlü soru kümeleri (JSON) ve kitapçık bölümleri"),
        ("scripts/", "Deney çalıştırma, analiz, oylama, aktarma ve rapor betikleri"),
        ("experiments/", "Ham deney kayıtları ve sonuç dosyaları"),
        ("reports/", "Deney raporları ve grafikler"),
        ("docs/", "Protokoller (PROTOCOL, _V2, _V3, _PHOTO), literatür, API"),
        ("migrations/", "Alembic veritabanı şema göçleri"),
        ("tests/", "433 otomatik test"),
        ("prompt.md", "Kurulum ve çalıştırma yönergesi"),
    ],
    [
        "uv run --locked python -m scripts.evaluate_v3 report",
        "uv run --locked --env-file .env python -m scripts.transfer_experiment import "
        "experiments/raw/v2-final.jsonl.gz",
        "uv run --locked python -m pytest -q",
    ],
)


# ---------------------------------------------------------------- belge işlemleri
def para_text(el) -> str:
    return "".join(t.text or "" for t in el.iter(qn("w:t")))


def replace_in_paragraph(el, old: str, new: str) -> bool:
    texts = list(el.iter(qn("w:t")))
    joined = "".join(t.text or "" for t in texts)
    if old not in joined:
        return False
    texts[0].text = joined.replace(old, new)
    texts[0].set(qn("xml:space"), "preserve")
    for t in texts[1:]:
        t.text = ""
    return True


def replace_everywhere(doc, old: str, new: str, limit: int | None = None) -> int:
    n = 0
    for el in doc.element.body.iter(qn("w:p")):
        if replace_in_paragraph(el, old, new):
            n += 1
            if limit and n >= limit:
                break
    return n


def set_paragraph(el, text: str):
    texts = list(el.iter(qn("w:t")))
    texts[0].text = text
    texts[0].set(qn("xml:space"), "preserve")
    for t in texts[1:]:
        t.text = ""


def add_runs(par, text: str, size: float | None = None):
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*)", text):
        if not part:
            continue
        if part.startswith("**"):
            run = par.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("*"):
            run = par.add_run(part[1:-1])
            run.italic = True
        else:
            run = par.add_run(part)
        if size:
            run.font.size = Pt(size)


class Writer:
    """Paragrafları şablondaki bir çapa öğesinin önüne ekler."""

    def __init__(self, doc, anchor, table_proto):
        self.doc = doc
        self.anchor = anchor
        self.table_proto = table_proto

    def _insert(self, el):
        self.anchor.addprevious(el)

    def par(self, style: str, text: str = "", align=None, size=None, indent=None):
        par = self.doc.add_paragraph(style=style)
        add_runs(par, text, size)
        if align is not None:
            par.alignment = align
        if indent is not None:
            par.paragraph_format.first_line_indent = indent
        self._insert(par._p)
        return par

    def table(self, caption, head, rows, widths):
        self.par("Tez Metni_1.5 Satır")
        self.par("Çizelge Açıklaması", caption).paragraph_format.keep_with_next = True
        tbl = self.doc.add_table(rows=1 + len(rows), cols=len(head))
        old_pr = tbl._tbl.tblPr
        new_pr = copy.deepcopy(self.table_proto.tblPr)
        old_pr.getparent().replace(old_pr, new_pr)
        for c, text in enumerate(head):
            self._cell(tbl.cell(0, c), text, bold=True)
        for r, row in enumerate(rows, start=1):
            for c, text in enumerate(row):
                self._cell(tbl.cell(r, c), text)
        if widths:
            self._widths(tbl, widths)
        self._borders(tbl)
        self._insert(tbl._tbl)
        self.par("Tez Metni_1.5 Satır")

    def _cell(self, cell, text, bold=False):
        par = cell.paragraphs[0]
        par.style = self.doc.styles["Çizelge İçi Soldan"]
        add_runs(par, f"**{text}**" if bold and text else text, size=10)

    @staticmethod
    def _widths(tbl, widths):
        tbl.autofit = False
        pr = tbl._tbl.tblPr
        for tag in ("w:tblW", "w:tblLayout", "w:jc"):
            for old in pr.findall(qn(tag)):
                pr.remove(old)
        tw = OxmlElement("w:tblW")
        tw.set(qn("w:w"), str(int(sum(widths) * 567)))
        tw.set(qn("w:type"), "dxa")
        pr.append(tw)
        jc = OxmlElement("w:jc")
        jc.set(qn("w:val"), "center")
        pr.append(jc)
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        pr.append(layout)
        for col, w in zip(tbl._tbl.tblGrid.findall(qn("w:gridCol")), widths, strict=False):
            col.set(qn("w:w"), str(int(w * 567)))
        for row in tbl.rows:
            for c, w in enumerate(widths):
                row.cells[c].width = Cm(w)

    @staticmethod
    def _borders(tbl):
        pr = tbl._tbl.tblPr
        for old in pr.findall(qn("w:tblBorders")):
            pr.remove(old)
        borders = OxmlElement("w:tblBorders")
        for side in ("top", "bottom", "insideH"):
            b = OxmlElement(f"w:{side}")
            b.set(qn("w:val"), "single")
            b.set(qn("w:sz"), "6")
            b.set(qn("w:color"), "000000")
            borders.append(b)
        pr.append(borders)

    def figure(self, path, caption, width):
        self.par("Tez Metni_1.5 Satır")
        par = self.par("Şekil")
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.add_run().add_picture(str(ROOT / path), width=Cm(width))
        self.par("Tez Metni_1.0 Satır")
        self.par("Şekil Açıklaması", caption)
        self.par("Tez Metni_1.5 Satır")


def fill_cv(doc, cv, table_proto):
    kisisel, egitim, isler = doc.tables[-3:]
    for row in kisisel.rows:
        for label, value in cv["kisisel"].items():
            if value and row.cells[0].text.startswith(label):
                row.cells[0].paragraphs[0].add_run(f"   {value}").bold = False
    for row in egitim.rows[1:]:
        for label, values in cv["egitim"].items():
            if row.cells[0].text.startswith(label):
                for cell, value in zip(row.cells[1:], values, strict=True):
                    cell.paragraphs[0].add_run(value)
    for row, values in zip(isler.rows[1:], cv["is"], strict=True):
        for cell, value in zip(row.cells, values, strict=True):
            cell.paragraphs[0].add_run(value)
    for heading, lines in cv["bolumler"].items():
        el = [p for p in doc.element.body.iter(qn("w:p")) if para_text(p).strip() == heading][-1]
        nxt = el.getnext()
        w = Writer(doc, nxt, table_proto)
        for line in lines:
            w.par("Tez Metni_1.0 Satır", line if len(lines) == 1 else f"– {line}", indent=Cm(0))


def build(output: Path = OUTPUT, cv: dict | None = None):
    doc = Document(str(TEMPLATE))
    body = doc.element.body
    children = list(body.iterchildren())

    # Kapak, iç kapak ve özel sayfalar
    replace_everywhere(doc, "PROJE BAŞLIĞINI BURAYA YAZINIZ", BASLIK)
    replace_everywhere(doc, "PROJE BAŞLIĞININ İNGİLİZCE’SİNİ BURAYA YAZINIZ", BASLIK_EN)
    replace_everywhere(doc, "Öğrencinin Adı SOYADI", OGRENCI)
    replace_everywhere(
        doc,
        "MÜHENDİSLİK TASARIMI / BİLGİSAYAR MÜHENDİSLİĞİ UYGULAMALARI",
        "BİLGİSAYAR MÜHENDİSLİĞİ UYGULAMALARI PROJESİ",
    )
    replace_everywhere(
        doc,
        "MÜHENDİSLİK TASARIMI /BİLGİSAYAR MÜHENDİSLİĞİ UYGULAMALARI PROJESİ",
        "BİLGİSAYAR MÜHENDİSLİĞİ UYGULAMALARI PROJESİ",
    )
    replace_everywhere(
        doc,
        "ENGINEERING DESIGN / COMPUTER ENGINEERING APPLICATIONS PROJECT",
        "COMPUTER ENGINEERING APPLICATIONS PROJECT",
    )
    replace_everywhere(doc, "Ay-Yıl", TARIH)
    replace_everywhere(doc, "Konya / Yıl", "Konya / 2026")
    replace_everywhere(doc, "Yıl, … Sayfa (Örnek: 2024, 105 Sayfa) ", "2026, {SAYFA} Sayfa")
    replace_everywhere(doc, "Year, … Pages (2024, 105 Pages)", "2026, {SAYFA} Pages")
    if DANISMAN:
        replace_everywhere(doc, "Danışman: Unvanı Adı SOYADI", f"Danışman: {DANISMAN}")
        replace_everywhere(doc, "Advisor: Title Unvanı Adı SOYADI", f"Advisor: {DANISMAN_EN}")
        replace_everywhere(doc, "Advisor Danışmanın Unvanı Adı SOYADI", f"Advisor {DANISMAN_EN}")
        replace_everywhere(doc, "Danışmanın Unvanı Adı SOYADI", DANISMAN)
        replace_everywhere(doc, "Unvanı Adı SOYADI", DANISMAN, limit=1)
        # Diğer jüri üyeleri henüz belli değil: elle yazılmak üzere boş bırakılır.
        replace_everywhere(doc, "Diğer Üyenin Unvanı Adı SOYADI", "")
        replace_everywhere(doc, "Unvanı Adı SOYADI", "", limit=2)
        # Ek-1 kontrol listesinin altındaki ad satırları (imza satırları elle doldurulur)
        replace_everywhere(doc, "………………………..…..……..……….", OGRENCI, limit=1)
        replace_everywhere(doc, "………………………………..….……….", DANISMAN, limit=1)
    else:
        replace_everywhere(doc, "Advisor: Title Unvanı Adı SOYADI", "Advisor: Unvanı Adı SOYADI")

    # Kabul ve onay metni; destek ve ikinci danışman notları kaldırılır
    set_paragraph(
        children[6],
        f"{OGRENCI} tarafından hazırlanan “{BASLIK_KUCUK}” adlı proje çalışması …/…/…… "
        "tarihinde aşağıdaki jüri üyeleri tarafından oy birliği/oy çokluğu ile Selçuk "
        "Üniversitesi Teknoloji Fakültesi Bilgisayar Mühendisliği bölümünde Bilgisayar "
        "Mühendisliği Uygulamaları Projesi olarak kabul edilmiştir.",
    )
    for i in (17, 18, 21, 22):
        body.remove(children[i])

    # Özet, abstract, önsöz
    set_paragraph(children[65], OZET)
    set_paragraph(children[67], f"Anahtar Kelimeler: {ANAHTAR}.")
    set_paragraph(children[89], ABSTRACT)
    set_paragraph(children[91], f"Keywords: {KEYWORDS}.")
    set_paragraph(children[95], ONSOZ[0])
    w = Writer(doc, children[96], doc.tables[5]._tbl)
    for text in ONSOZ[1:]:
        w.par("Tez Metni_1.0 Satır", text, indent=Cm(1.25))

    # Simgeler ve kısaltmalar
    w = Writer(doc, children[131], doc.tables[5]._tbl)
    for sym, desc in SIMGELER:
        w.par("Tez Metni_1.0 Satır", f"{sym}\t: {desc}")
    body.remove(children[130])
    w = Writer(doc, children[136], doc.tables[5]._tbl)
    for abbr, desc in KISALTMALAR:
        w.par("Tez Metni_1.0 Satır", f"{abbr}\t: {desc}")
    body.remove(children[135])

    # Ana metin: şablondaki örnek bölümler (1. GİRİŞ … örnek kaynaklar) silinir
    table_proto = copy.deepcopy(doc.tables[5]._tbl)
    anchor = children[266]  # EKLER öncesindeki sayfa sonu paragrafı
    for el in children[145:266]:
        body.remove(el)
    w = Writer(doc, anchor, table_proto)
    first = True
    for block in BODY:
        kind = block[0]
        if kind == "h1":
            # Ayrı sayfa sonu paragrafı dolu sayfadan taşıp boş sayfa bırakabildiği için
            # sayfa sonu başlığın kendi özelliğidir.
            w.par("Başlık 1. derece", block[1]).paragraph_format.page_break_before = not first
            first = False
            w.par("Tez Metni_1.5 Satır")
        elif kind == "h2":
            w.par("Tez Metni_1.5 Satır")
            # Başlık ve altındaki boş satır, bölümün ilk paragrafıyla aynı sayfada kalır
            w.par("Başlık 2. derece", block[1]).paragraph_format.keep_with_next = True
            w.par("Tez Metni_1.5 Satır").paragraph_format.keep_with_next = True
        elif kind == "h3":
            w.par("Başlık 3. derece", block[1])
        elif kind == "p":
            w.par("Tez Metni_1.5 Satır", block[1], indent=Cm(1.25))
        elif kind == "bullet":
            w.par("Tez Metni_1.5 Satır", "– " + block[1], indent=Cm(0.0))
        elif kind == "table":
            w.table(*block[1:])
        elif kind == "fig":
            w.figure(*block[1:])
        elif kind == "eq":
            w.par("Tez Metni_1.5 Satır")
            par = w.par("Tez Metni_1.5 Satır", f"{block[1]}\t{block[2]}")
            par.paragraph_format.tab_stops.add_tab_stop(Cm(15.5), alignment=2)
            w.par("Tez Metni_1.5 Satır")
    w.par("Başlık 1. derece", "KAYNAKLAR").paragraph_format.page_break_before = True
    for ref in sorted(REFERENCES, key=lambda r: r.replace("Ö", "Oz").replace("Ç", "Cz")):
        w.par("Kaynaklar Listesi")
        w.par("Kaynaklar Listesi", ref)

    # EK-2
    ek2 = [el for el in body.iterchildren() if para_text(el).startswith("EK-2 Uygun")][0]
    set_paragraph(ek2, EK2[0])
    nxt = ek2.getnext()
    w = Writer(doc, nxt, table_proto)
    w.par("Tez Metni_1.0 Satır")
    w.table(
        "Çizelge Ek-2.1. Depodaki başlıca klasörler",
        ["Yol", "İçerik"],
        [list(r) for r in EK2[1]],
        [3.5, 12.0],
    )
    w.par("Tez Metni_1.0 Satır", "Kayıtlı sonuçları yeniden üretmek için:")
    for cmd in EK2[2]:
        par = w.par("Tez Metni_1.0 Satır", cmd)
        for run in par.runs:
            run.font.name = "Consolas"
            run.font.size = Pt(9)
    w.par("Tez Metni_1.0 Satır", "Kaynak kod: https://github.com/sadikbilal/bmu-proje-final")

    # Özgeçmiş: yalnız ad; diğer alanlar öğrenci tarafından doldurulur
    t = doc.tables[-3]
    t.cell(0, 1).paragraphs[0].add_run(OGRENCI)
    t.cell(1, 1).paragraphs[0].add_run("T.C.")
    if cv:
        fill_cv(doc, cv, table_proto)

    # Şablonun sarı vurgusu yalnız doldurulmamış yer tutucularda kalır
    for par in body.iter(qn("w:p")):
        if "SOYADI" in para_text(par) or "…" in para_text(par):
            continue
        for hl in list(par.iter(qn("w:highlight"))):
            hl.getparent().remove(hl)
    # Simgeler bölümü sayfa numarasını sürdürür (şablonda iv'ten yeniden başlıyordu)
    sect = doc.sections[2]._sectPr.find(qn("w:pgNumType"))
    if sect is not None and sect.get(qn("w:start")):
        del sect.attrib[qn("w:start")]

    doc.core_properties.author = OGRENCI
    doc.core_properties.last_modified_by = OGRENCI
    doc.core_properties.title = BASLIK.title()
    doc.core_properties.comments = ""
    doc.save(str(output))
    print("Yazıldı:", output)


def _page_break_run():
    r = OxmlElement("w:r")
    br = OxmlElement("w:br")
    br.set(qn("w:type"), "page")
    r.append(br)
    return r


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ozgecmis", type=Path)
    parser.add_argument("--cikti", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.ozgecmis and args.cikti.resolve().is_relative_to(ROOT):
        parser.error("Özgeçmişli rapor depo içine yazılmaz; --cikti ile başka klasör verin.")
    build(
        args.cikti,
        json.loads(args.ozgecmis.read_text(encoding="utf-8")) if args.ozgecmis else None,
    )
