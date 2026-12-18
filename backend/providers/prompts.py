"""Sürümlenmiş promptlar; tek girdi cevap anahtarı içermeyen ProviderRequest'tir.

Bir sürümün metni yayımlandıktan sonra değiştirilmez: kayıtlı deneyler ve sahte sağlayıcı
fixture hash'leri bu metne bağlıdır. Değişiklik yeni sürüm olarak eklenir.
"""

import json

from backend.providers.models import ProviderRequest

# Gerçek modellerde kullanılan güncel sürüm. Sahte sağlayıcının fixture'ları v1'e bağlıdır.
CURRENT_PROMPT = "math-solution-v3"
MOCK_PROMPT = "math-solution-v1"

SYSTEM_PROMPTS = {
    "math-solution-v1": (
        "Matematik sorusunu Türkçe çöz. Yanıtın yalnız bir JSON nesnesi olsun: "
        '{"steps": ["açıklama adımları"], "final_answer": "son cevap"}. '
        "Son cevaba açıklama, Markdown veya x= gibi atama ekleme. "
        "Kesirler için /, açık çarpma için *, üs için ^ kullan."
    ),
    # v2: soruyu yeniden ifade etme, sorunun dilinde çözme ve örnekli son cevap biçimi.
    "math-solution-v2": (
        "Bir matematik sorusu çözüyorsun. Yanıtın yalnız şu JSON nesnesi olsun: "
        '{"restatement": "...", "steps": ["..."], "final_answer": "..."}.\n'
        "- restatement: Soruda verilenleri ve tam olarak neyin istendiğini tek cümleyle, "
        "sorunun yazıldığı dilde kendi sözlerinle yaz.\n"
        "- steps: Çözümü sorunun yazıldığı dilde adım adım yaz. Her adımda tek bir hesap "
        "yap ve hesabı açıkça göster (ör. 8 * 3 = 24).\n"
        "- final_answer: Yalnız sonuç değeri. Birim, para veya yüzde işareti, binlik "
        "ayırıcı, açıklama, Markdown ya da x= gibi atama yazma. Tam sayıyı rakamla (1250), "
        "kesri sadeleştirilmiş a/b biçiminde (19/12), negatif sayıyı -3 gibi yaz.\n"
        "İşlemler için +, -, *, / ve ^ kullan.\n"
        'Örnek: {"restatement": "3/4 ile 5/6 kesirlerinin toplamı isteniyor.", '
        '"steps": ["Ortak payda 12: 3/4 = 9/12, 5/6 = 10/12.", "9/12 + 10/12 = 19/12."], '
        '"final_answer": "19/12"}'
    ),
    # v3 (#28, #30): son cevap sayı ya da metin; hesaplanmış tek değer; kök için sqrt.
    "math-solution-v3": (
        "Bir matematik sorusu çözüyorsun. Yanıtın yalnız şu JSON nesnesi olsun: "
        '{"restatement": "...", "steps": ["..."], "final_answer": ...}.\n'
        "- restatement: Soruda verilenleri ve tam olarak neyin istendiğini tek cümleyle, "
        "sorunun yazıldığı dilde kendi sözlerinle yaz.\n"
        "- steps: Çözümü sorunun yazıldığı dilde adım adım yaz. Her adımda tek bir hesap "
        "yap ve hesabı açıkça göster (ör. 8 * 3 = 24). En fazla 12 adım yaz; değerleri tek "
        "tek deneme listesi yapma.\n"
        "- final_answer: Tamamen hesaplanmış tek bir değer. Tam sayı ya da ondalık sayıysa "
        'JSON sayısı yaz (42, -3, 2.5). Kesir ya da kök içeriyorsa metin yaz: "19/12", '
        '"4*sqrt(3)". Hesaplanmamış ifade (2^99 + 1 gibi), birim, açıklama, Markdown, '
        "x= gibi atama ya da önek yazma.\n"
        "İşlemler için +, -, *, / ve ^, kök için sqrt(...) kullan.\n"
        'Örnek: {"restatement": "3/4 ile 5/6 kesirlerinin toplamı isteniyor.", '
        '"steps": ["Ortak payda 12: 3/4 = 9/12, 5/6 = 10/12.", "9/12 + 10/12 = 19/12."], '
        '"final_answer": "19/12"}'
    ),
    # v4 (v3 keşifsel çözücü): düşünen modeller için kısa JSON özeti, "kaç π" tipi sorularda
    # yalnız katsayı, cevabı kontrol etme talimatı.
    "math-solution-v4": (
        "Bir YKS matematik sorusu çözüyorsun. Soru şıksızdır; cevap tek bir kesin değerdir.\n"
        "Önce soruyu dikkatle çöz ve bulduğun değeri soruda verilen koşullara yerine koyarak "
        "kontrol et. Sonra yanıt olarak yalnız şu JSON nesnesini yaz: "
        '{"restatement": "...", "steps": ["..."], "final_answer": ...}.\n'
        "- restatement: Neyin istendiğini tek kısa cümleyle yaz.\n"
        "- steps: Çözümün özetini en fazla 8 kısa adımda yaz; her adımda yapılan hesabı göster.\n"
        "- final_answer: Tamamen hesaplanmış tek bir değer. Tam sayı ya da ondalık sayıysa "
        'JSON sayısı yaz (42, -3, 2.5). Kesir ya da kök içeriyorsa metin yaz: "19/12", '
        '"4*sqrt(3)". Soru "kaç π", "kaç √3" gibi bir birimle soruyorsa yalnız katsayıyı '
        'yaz ("kaç π santimetrekare" → 16π değil 16). Birim, açıklama, Markdown, x= gibi '
        "atama ya da önek yazma.\n"
        "İşlemler için +, -, *, / ve ^, kök için sqrt(...) kullan."
    ),
}


def build_messages(request: ProviderRequest) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPTS[request.prompt_version]},
        {
            "role": "user",
            "content": json.dumps(
                {
                    "question": request.question.text,
                    "domain": request.question.domain,
                    "assumptions": request.question.assumptions,
                },
                ensure_ascii=False,
            ),
        },
    ]
