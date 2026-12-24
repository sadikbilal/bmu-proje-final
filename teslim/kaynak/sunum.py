"""Final sunumunu bölümün sunum şablonuyla (04 - Proje Sunum Şablonu) üretir.

  uv run --locked --with python-pptx python teslim/kaynak/sunum.py

Çıktı: teslim/BMU_Proje_Sunumu.pptx. Her slaytın konuşmacı notunda önerilen anlatım ve süre
vardır (toplam ~8 dk anlatım + ~2 dk soru-cevap).
"""

import copy
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Cm, Pt

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "teslim/kaynak/sablon/04_sunum_sablonu.pptx"
OUTPUT = ROOT / "teslim/BMU_Proje_Sunumu.pptx"

OKUL_NO = "233311004"
OGRENCI = "Sadık Bilal Şan"
DANISMAN = "Dr. Öğr. Üyesi Ali Çetinkaya"
BASLIK = "Yerel Dil Modelleriyle Türkçe Matematik Sorusu Çözme ve Cevap Doğrulama Sistemi"
FONT = "Bookman Old Style"
NAVY = RGBColor(0x00, 0x23, 0x4A)
GRAY = RGBColor(0x55, 0x55, 0x55)

# (başlık, içerik türü, içerik, konuşmacı notu)
SLIDES = [
    (
        "Giriş",
        "bullets",
        [
            "Dil modelleri matematik sorularını adım adım çözebiliyor, ama çözümler her zaman "
            "doğru değil.",
            "Denetlenmemiş bir çözüm öğrenciye yanlış bilgi öğretebilir.",
            "**Amaç:** Türkçe YKS sorularını yerel modellerle çözen ve cevabı modelden bağımsız "
            "olarak doğrulayan bir sistem.",
            "Ücretli API yok: her şey tek bir ekran kartında çalışıyor.",
            "**Soru:** Cevap anahtarı olmadan ne kadar yüksek ve güvenilir doğruluğa ulaşılabilir?",
        ],
        "30 sn. Problemi ve amacı söyle: model çözüyor, sistem bağımsız olarak denetliyor.",
    ),
    (
        "Kaynak Araştırması",
        "bullets",
        [
            "GSM8K, MATH: son cevap üzerinden değerlendirme; metin eşleşmesi 0.5 ile 1/2'yi "
            "kaçırabilir.",
            "Düşünce zinciri ve öz tutarlılık: birden fazla çözüm örneklemek doğruluğu artırıyor.",
            "Let's Verify Step by Step: doğru son cevap, doğru adım demek değil.",
            "GSM1k, GSM-Symbolic: veri kirlenmesi ve ezber riski.",
            "TurkishMMLU: Türkçe değerlendirme çoğunlukla çoktan seçmeli.",
            "**Boşluk:** Açık uçlu Türkçe sorularda otomatik doğrulanan çözümler.",
        ],
        "30 sn. Her çalışmadan tasarıma ne aldığımızı söyle: SymPy, çoklu örnekleme, "
        "adım doğrulayıcısı, ayrı test kümesi.",
    ),
    (
        "Materyal ve Yöntem: Mimari",
        "figure",
        ("teslim/sekil/mimari.png", "FastAPI · PostgreSQL · Ollama · SymPy · Docker · Python 3.12"),
        "40 sn. Akış: arayüz → API → model; cevap ayrı süreçteki doğrulayıcıya; her deneme "
        "veritabanına. Cevap anahtarı modele gönderilmiyor.",
    ),
    (
        "Materyal ve Yöntem: Veri ve Doğrulama",
        "bullets",
        [
            "**meb-yks:** MEB deneme sınavlarından 996 açık uçlu soru (501 TYT, 495 AYT, "
            "13 konu); şıklar kaldırıldı, her soru elle onaylandı.",
            "v3 için kitapçık bazlı ayrım: 702 geliştirme, **294 test** sorusu.",
            "**Son cevap doğrulayıcısı:** AST + SymPy, ayrı süreç, 3 sn sınır; doğru / yanlış / "
            "doğrulanamadı.",
            "**Ara adım doğrulayıcısı:** adımlardaki eşitlikleri tek tek denetler.",
            "Her deneyin ayarları sonuçlardan önce protokolle donduruldu; "
            "%95 bootstrap güven aralıkları.",
        ],
        "50 sn. Veri kümesinin nasıl hazırlandığını ve doğrulayıcının güvenli çalıştığını "
        "vurgula (eval yok, süre sınırı var).",
    ),
    (
        "Materyal ve Yöntem: Akıllı Çözücü (v3)",
        "figure",
        (
            "teslim/sekil/akilli_cozucu.png",
            "Karar cevap anahtarı kullanmaz · her cevapla bir güven düzeyi bildirilir",
        ),
        "50 sn. gpt-oss:20b üç kez çözer; üçü aynıysa kabul. Değilse güçlü model. Pahalı "
        "model yalnız soruların dörtte birinde çalışıyor.",
    ),
    (
        "Araştırma Sonuçları: v2 (Beş Küçük Model)",
        "table",
        (
            ["Model", "Doğruluk [%95 GA]"],
            [
                ["qwen3:8b", "%31.8 [29.4, 34.2]"],
                ["qwen2.5:7b", "%13.6 [12.0, 15.2]"],
                ["gemma3:4b", "%12.3 [10.8, 13.9]"],
                ["llama3.1:8b", "%3.9 [3.1, 4.8]"],
                ["mistral:7b", "%0.7 [0.4, 1.0]"],
            ],
            "996 soru × 3 tekrar × 5 model = 14,940 deneme. Elle kontrol: düşük doğruluk "
            "doğrulayıcıdan değil, modellerden.",
        ),
        "40 sn. Küçük modeller YKS düzeyinde yetersiz. Ama soruların %59'unda en az bir "
        "deneme doğru: doğru cevap var, seçilemiyor. Bu v3'ün çıkış noktası.",
    ),
    (
        "Araştırma Sonuçları: v3 Akıllı Çözücü",
        "figure",
        (
            "teslim/sekil/v3_v2_dogruluk.png",
            "294 test sorusu: %97.6 (287/294) · en iyi v2 modeline göre +66.0 puan",
        ),
        "60 sn. Tek çözüm %86.4, üç çözüm oylaması %91.5, kademe %97.6. Geometri %22'den "
        "%98'e. Soru başına ortalama ~26 sn.",
    ),
    (
        "Araştırma Sonuçları: Güvenilirlik",
        "bullets",
        [
            "**Güven düzeyi:** yüksek → 218 sorunun %97.7'si doğru; orta → 63 sorunun %96.8'i "
            "doğru.",
            "7 hatanın 5'i: üç çözüm aynı yanlış cevapta birleşmiş (anahtarsız kural "
            "ayırt edemez).",
            "**Ara adım doğrulayıcısı:** hesap hatalarının %65.5'ini yakaladı; doğru "
            "çözümlerde yanlış alarm %1.4.",
            "**İnsan × model değerlendirici uyumu:** κ = 0.91 (rubrik), κ = 0.85 (hata etiketi).",
            "**Yazılım:** 433 otomatik test; temiz kurulum prompt.md ile doğrulandı.",
        ],
        "40 sn. Sistem ne zaman emin olduğunu biliyor. Sınırlılık: aynı yanlışta birleşen "
        "üç çözüm.",
    ),
    (
        "Araştırma Sonuçları: Fotoğraflı YKS",
        "table",
        (
            ["Gerçek YKS soruları", "Doğru"],
            [
                ["2025 ve 2026 toplam", "142/159 (%89.3)"],
                ["2026 YKS", "70/79 (%88.6)"],
                ["2025 YKS", "72/80 (%90.0)"],
                ["Şekilsiz sorular", "93/95 (%97.9)"],
                ["Şekilli sorular", "49/64 (%76.6)"],
                ["Uzun düşünmeyle, 2023-2024 şekilli", "55/67 yerine 63/67 (%94.0)"],
            ],
            "Görsel model de yerelde çalışır; şekilli soru birkaç dakika sürebilir. "
            "Sorular ÖSYM'ye aittir.",
        ),
        "40 sn. Soru fotoğrafı yükleniyor; şekil yoksa Akıllı Çözücü, varsa görsel model "
        "çözüyor. Şekilli sorular en zayıf yandı; düşünme süresi uzatılınca "
        "yeni 67 soruda 55 doğrudan 63 doğruya çıktı. Modellerin bu soruları eğitimde görmüş olma "
        "ihtimali denetlenemedi.",
    ),
    (
        "Uygulama: Web Arayüzü",
        "figure",
        (
            "teslim/ekran/04_cozucu_sonuc.png",
            "Canlı demo: MEB-26T13-14, üç çözüm de 78 buldu, cevap anahtarıyla aynı",
        ),
        "40 sn veya canlı demo. Havuzdan soru seç, Çöz'e bas, üç çözümü ve adımları "
        "göster; Sonuçlar sekmesini aç.",
    ),
    (
        "Sonuçlar ve Öneriler",
        "bullets",
        [
            "Yerel modellerle çalışan, cevabı ve adımları bağımsız denetleyen, kayıtlı ve "
            "tekrar üretilebilir bir sistem geliştirildi.",
            "996 soruluk açık uçlu Türkçe meb-yks kümesi hazırlandı.",
            "Akıllı Çözücü anahtarsız olarak **%97.6**, fotoğraflı YKS sorularında **%89.3** "
            "doğruluğa ulaştı (tek 16 GB GPU).",
            "**Öneriler:** aynı yanlışta birleşen çözümler için kodla ikinci denetim; "
            "şekilli sorularda daha güçlü görsel modeller; canlı eğitim platformuna "
            "entegrasyon.",
        ],
        "40 sn. Üç ana çıktıyı tekrar et, önerilerle bitir.",
    ),
    (
        "Kaynaklar",
        "refs",
        [
            "Cobbe, K. ve ark., 2021, Training verifiers to solve math word problems, "
            "arXiv:2110.14168.",
            "Hendrycks, D. ve ark., 2021, Measuring mathematical problem solving with the "
            "MATH dataset, NeurIPS.",
            "Lightman, H. ve ark., 2024, Let's verify step by step, ICLR.",
            "Meurer, A. ve ark., 2017, SymPy: symbolic computing in Python, PeerJ Computer "
            "Science, 3, e103.",
            "Mirzadeh, I. ve ark., 2025, GSM-Symbolic, ICLR.",
            "OpenAI, 2025, gpt-oss-120b & gpt-oss-20b model card, arXiv:2508.10925.",
            "Wang, X. ve ark., 2023, Self-consistency improves chain of thought reasoning in "
            "language models, ICLR.",
            "Wei, J. ve ark., 2022, Chain-of-thought prompting elicits reasoning in large "
            "language models, NeurIPS.",
            "Yüksel, A. ve ark., 2024, TurkishMMLU, Findings of EMNLP.",
            "Tam liste: proje raporu, Kaynaklar bölümü.",
        ],
        "Geç; soru gelirse kullan.",
    ),
]


def clone_slide(prs, src):
    new = prs.slides.add_slide(src.slide_layout)
    for shp in list(new.shapes):
        shp._element.getparent().remove(shp._element)
    src_bg = src._element.cSld.find(qn("p:bg"))
    if src_bg is not None:
        new._element.cSld.insert(0, copy.deepcopy(src_bg))
    rid_map = {}
    for rel in src.part.rels.values():
        if rel.reltype.endswith("/image"):
            rid_map[rel.rId] = new.part.relate_to(rel.target_part, rel.reltype)
    for shp in src.shapes:
        el = copy.deepcopy(shp._element)
        for blip in el.iter(qn("a:blip")):
            rid = blip.get(qn("r:embed"))
            if rid in rid_map:
                blip.set(qn("r:embed"), rid_map[rid])
        new.shapes._spTree.append(el)
    return new


def set_text(shape, text):
    tf = shape.text_frame
    para = tf.paragraphs[0]
    runs = para.runs
    if runs:
        runs[0].text = text
        for r in runs[1:]:
            r.text = ""
    else:
        para.text = text
    for extra in tf.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)


def find(slide, startswith):
    for shp in slide.shapes:
        if shp.has_text_frame and shp.text_frame.text.strip().startswith(startswith):
            return shp
    return None


def add_rich(para, text, size, color=None):
    parts = text.split("**")
    for i, part in enumerate(parts):
        if not part:
            continue
        run = para.add_run()
        run.text = part
        run.font.name = FONT
        run.font.size = Pt(size)
        run.font.bold = i % 2 == 1
        run.font.color.rgb = color or RGBColor(0, 0, 0)


def bullets(slide, items, left, top, width, height, size=20, bullet="•"):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.space_after = Pt(10)
        add_rich(para, f"{bullet} {item}" if bullet else item, size)
    return box


def caption(slide, text):
    box = slide.shapes.add_textbox(Cm(1.0), Cm(16.55), Cm(31.9), Cm(1.2))
    para = box.text_frame.paragraphs[0]
    para.alignment = PP_ALIGN.CENTER
    add_rich(para, text, 16, NAVY)


def picture(slide, path):
    top, max_h, max_w = Cm(3.75), Cm(12.6), Cm(31.0)
    from PIL import Image

    w, h = Image.open(ROOT / path).size
    scale = min(max_w / w, max_h / h)
    pw, ph = int(w * scale), int(h * scale)
    left = int((Cm(33.87) - pw) / 2)
    slide.shapes.add_picture(str(ROOT / path), left, top, pw, ph)


def table(slide, head, rows):
    shape = slide.shapes.add_table(len(rows) + 1, len(head), Cm(4.5), Cm(4.3), Cm(18.0), Cm(9.5))
    tbl = shape.table
    tbl.columns[0].width = Cm(8.0)
    tbl.columns[1].width = Cm(10.0)
    for c, text in enumerate(head):
        cell = tbl.cell(0, c)
        cell.text = ""
        add_rich(cell.text_frame.paragraphs[0], f"**{text}**", 20, RGBColor(255, 255, 255))
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
    for r, row in enumerate(rows, start=1):
        for c, text in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = ""
            bold = r == 1
            add_rich(cell.text_frame.paragraphs[0], f"**{text}**" if bold else text, 20)
            cell.fill.solid()
            cell.fill.fore_color.rgb = (
                RGBColor(0xFF, 0xF4, 0xC7) if bold else RGBColor(0xFF, 0xFF, 0xFF)
            )


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def build():
    prs = Presentation(str(TEMPLATE))
    originals = list(prs.slides)
    cover_src, toc_src, content_src, thanks_src = (
        originals[0],
        originals[1],
        originals[2],
        originals[8],
    )
    total = len(SLIDES) + 3

    cover = clone_slide(prs, cover_src)
    title = find(cover, "PROJE ADI")
    set_text(title, BASLIK)
    for para in title.text_frame.paragraphs:
        for run in para.runs:
            run.font.size = Pt(30)
            run.font.bold = True
    sub = find(cover, "Numaranız")
    lines = [p for p in sub.text_frame.paragraphs]
    first = f"{OKUL_NO or 'Numaranız'} {OGRENCI}"
    lines[0].runs[0].text = first
    for r in lines[0].runs[1:]:
        r.text = ""
    if DANISMAN:
        for para in lines:
            if "Danışman" in "".join(r.text for r in para.runs):
                para.runs[0].text = DANISMAN
                for r in para.runs[1:]:
                    r.text = ""
    notes(cover, "10 sn. Kendini ve projeyi tanıt. Toplam: ~8 dk anlatım + 2 dk soru.")

    toc = clone_slide(prs, toc_src)
    set_text(find(toc, f"2/{9}"), f"2/{total}")
    notes(toc, "10 sn. Sunumun akışı.")

    for number, (head, kind, content, note) in enumerate(SLIDES, start=3):
        slide = clone_slide(prs, content_src)
        set_text(find(slide, "Giriş"), f" {head}")
        if len(head) > 26:
            for run in find(slide, head[:10]).text_frame.paragraphs[0].runs:
                run.font.size = Pt(28)
        set_text(find(slide, "3/9"), f"{number}/{total}")
        placeholder = [s for s in slide.shapes if s.name.startswith("İçerik Yer Tutucusu")]
        for shp in placeholder:
            shp._element.getparent().remove(shp._element)
        illustration = [s for s in slide.shapes if s.name.startswith("Resim")]
        if kind in ("figure", "table", "refs"):
            for shp in illustration:
                shp._element.getparent().remove(shp._element)
        if kind == "bullets":
            bullets(slide, content, Cm(1.2), Cm(4.0), Cm(23.4), Cm(13.5), size=20)
        elif kind == "refs":
            bullets(slide, content, Cm(1.2), Cm(3.8), Cm(31.5), Cm(14.0), size=14, bullet="")
        elif kind == "figure":
            path, text = content
            picture(slide, path)
            caption(slide, text)
        elif kind == "table":
            head_row, rows, text = content
            table(slide, head_row, rows)
            caption(slide, text)
        notes(slide, note)

    thanks = clone_slide(prs, thanks_src)
    set_text(find(thanks, "9/9"), f"{total}/{total}")
    notes(thanks, "Soru-cevap (~2 dk).")

    for slide in prs.slides:
        for shp in slide.shapes:
            if shp.has_text_frame and "Adınız ve Soyadınız" in shp.text_frame.text:
                set_text(shp, f" {OGRENCI}")

    # Şablonun orijinal 9 slaytı kaldırılır
    sld_ids = prs.slides._sldIdLst
    for slide in originals:
        for sld in list(sld_ids):
            if prs.part.related_part(sld.rId) is slide.part:
                prs.part.drop_rel(sld.rId)
                sld_ids.remove(sld)

    prs.core_properties.author = OGRENCI
    prs.core_properties.last_modified_by = OGRENCI
    prs.core_properties.title = BASLIK
    prs.save(str(OUTPUT))
    print("Yazıldı:", OUTPUT.relative_to(ROOT), f"({total} slayt)")


if __name__ == "__main__":
    build()
