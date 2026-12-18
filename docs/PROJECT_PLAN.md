# Proje planı

## Amaç ve araştırma soruları

1. Seçilen modeller, aynı matematik sorularında hangi son-cevap doğruluğuna ulaşıyor?
2. Hatalar soru konusu ve zorluk düzeyine göre nasıl dağılıyor?
3. Cevap anahtarı karşılaştırması ile sembolik/sayısal doğrulama hangi durumları güvenilir biçimde kapsıyor?

Tek geliştiricili ders projesi olarak öncelik küçük, çalışan ve ölçülebilir bir sistemdir. Model eğitimi yapılmayacak.

## Kapsam

Vize sürümü: aritmetik, rasyonel sayılar, tek bilinmeyenli doğrusal denklemler ve basit polinom değerlendirme. Son cevap türleri sayı, rasyonel sayı veya tek değişkenli ifade olarak açıkça tanımlanır. İlk etapta 30 elle kontrol edilmiş soru (konu başına 10) yeterlidir; bu küme geliştirme içindir.

Final hedefi: geliştirme kümesinden ayrı, en az 90 doğrulanmış soru (konu başına 30), iki gerçek model, aynı deney koşulları ve hata analizi. Bu sayılar dersin isterleri ve haftalık ilerleme doğrultusunda gözden geçirilebilir. Zorluk düzeyleri veri kümesi hazırlanırken tanımlanır. Kullanılan kaynakların izin/lisans bilgileri kaydedilir; özgün sorular tercih edilir.

İlk sürümün dışında: görsel/PDF/OCR, geometri çizimleri, ispat değerlendirme, çok değişkenli/karmaşık alanlı problemler, kullanıcı hesabı, model eğitimi. Kapsam genişlemesi önce issue olarak değerlendirilir.

## Bileşenler

- `backend/`: FastAPI uçları, şemalar, çözüm ve doğrulama servisleri.
- `frontend/`: Streamlit soru çözme ve karşılaştırma ekranları.
- `data/`: sürümlenmiş geliştirme/değerlendirme veri kümeleri ve kaynak açıklamaları.
- `experiments/`: deney yapılandırmaları, çalıştırıcı ve dışa aktarma.
- `tests/`: doğrulayıcı, sağlayıcı sözleşmesi ve uçtan uca testler.
- `docs/`: kararlar, haftalık raporlar ve final raporu.

Bu klasörler ilgili uygulama issue'ları sırasında oluşturulacak; gereksiz servis ayrımı yapılmayacak.

## Veri ve API taslağı

Soru: `id`, metin, konu, zorluk, cevap türü, doğrulanmış cevap, tanım kümesi/varsayımlar, kaynak, kontrol eden kişi/tarih ve veri kümesi sürümü.

Model yanıtı: açıklama adımları, son cevap ve ayrıştırma durumu. Sağlayıcı sözleşmesi model kimliği ve üretim ayarlarını alır; normalize edilmiş yanıt, süre ve varsa token kullanımını döndürür. Sahte sağlayıcı doğru, yanlış, bozuk biçimli ve zaman aşımı senaryolarını deterministik olarak üretebilir.

Kayıtlar: sorular, deneyler, çözüm denemeleri ve doğrulama sonuçları. Her deneme veri kümesi sürümü, model/sağlayıcı kimliği, prompt sürümü, ayarlar, ham yanıt, ayrıştırılmış cevap, süre, durum ve hata nedenine bağlıdır. Sahte sağlayıcı deneyleri açıkça işaretlenir ve gerçek model sonuçlarına karıştırılmaz.

Taslak uçlar:

- `GET /health`: uygulama sağlık kontrolü.
- `GET /questions`: veri kümesindeki soruları listeleme.
- `POST /solve`: soru kimliği ve sağlayıcı ile çözüm/doğrulama.
- `GET /attempts/{id}`: kayıtlı çözüm ve doğrulama sonucunu getirme.
- `GET /experiments/{id}/summary`: karşılaştırma özeti.

İlk uçtan uca sürüm kayıtlı sorularla çalışır. Serbest metin sorularda güvenilir cevap anahtarı yoksa sistem doğruluğu garanti etmez; desteklenmeyen doğrulama `unverifiable` olur.

## Doğrulama yaklaşımı

1. Yanıtın biçimini ve son cevabın türünü doğrula. Bozuk yanıtı matematik hatasından ayır.
2. Tam sayı/rasyonel sonuçlarda kesin karşılaştırma; ondalıklarda önceden belirlenip raporlanan mutlak ve bağıl tolerans kullan.
3. Desteklenen ifadeleri SymPy ile belirtilen tanım kümesi altında karşılaştır. Sadeleştirme sonucu sıfır olması tek başına tanım kümesi eşitliğini kanıtlamaz; payda, kök ve tanımsız noktaları dikkate al.
4. Karar verilemiyorsa `unverifiable` döndür; yanlış diye etiketleme. Rastgele noktalarda sayısal eşleşmeyi sembolik eşdeğerlik kanıtı sayma.
5. Kullanıcı/model metnini `eval` ile çalıştırma. Kısıtlı dil/AST, izin verilen semboller ve operatörler kullan; doğrulamaya girdi boyutu, işlem karmaşıklığı ve zaman sınırı koy. Ham metni doğrudan SymPy ayrıştırıcısına verme.

Doğrulayıcı testleri: eşdeğer kesirler, işaret hataları, tolerans sınırları, tanım kümesi farkları, desteklenmeyen ifadeler, bozuk girişler ve kaynak tüketen ifadeler.

## Deney yöntemi

- En az iki gerçek model; tek bir sağlayıcının iki modeli olabilir.
- Tüm modeller için aynı sorular, prompt sürümü, cevap biçimi ve önceden belirlenmiş üretim ayarları. Sağlayıcıya özgü zorunlu farklar raporlanır.
- Prompt geliştirme yalnız geliştirme kümesinde yapılır. Değerlendirme kümesi deney öncesi dondurulur; cevap anahtarı prompta girmez.
- Hedef, soru/model başına üç tekrar; maliyet uygun değilse bir tekrar yapılır ve sınırlılık belirtilir. Tekrarlar bağımsız yeni sorular gibi sayılmaz.
- Birincil ölçüm: doğru sonuç sayısı / planlanan toplam deneme. Başarısız çağrılar, bozuk yanıtlar ve doğrulanamayanlar paydada kalır; durum dağılımı ayrıca gösterilir. Ek ölçüm olarak geçerli yanıtlar içindeki doğruluk ayrıca adlandırılır.
- Konu ve zorluk bazında doğruluk, doğrulanamayan oranı, servis/biçim hata oranı, medyan ve p95 süre raporlanır. Token/maliyet yalnız veri mevcutsa verilir.
- Yeniden deneme politikası ve deneme sayıları saklanır; başarılı sonucu seçip başarısızları gizleme yapılmaz.
- Yanlış son cevap, biçim/ayrıştırma hatası, zaman aşımı/servis hatası ve doğrulanamayan sonuç otomatik ayrılır. Akıl yürütme hatası, soruyu yanlış yorumlama ve açıklama-sonuç tutarsızlığı gibi nedenler insan incelemesiyle etiketlenir.
- Açıklama kalitesi için önceden belirlenmiş, konu dengeli en az 15 soru seçilir; iki modelin açıklamaları aynı rubrikle incelenir. Tek değerlendirici olması sınırlılık olarak yazılır.

Küçük veri kümesiyle tüm matematik yeteneği hakkında genelleme yapılmaz. Modelin daha önce benzer soru görmüş olabileceği, model sürümü değişiklikleri ve otomatik doğrulayıcının kapsama sınırları raporda belirtilir.

## Tamamlanma ölçütleri

Vize: temiz kurulumla PostgreSQL, API ve arayüz açılır; en az 30 örnek soru bulunur; sahte sağlayıcıdan gelen doğru/yanlış/doğrulanamayan sonuçlar ekranda ve veritabanında gösterilir; kritik doğrulama testleri geçer.

Final: sürümlenmiş değerlendirme kümesiyle iki gerçek model deneyi yapılır; aynı yapılandırmayla yeniden çalıştırılabilir; sonuçlar ve insan incelemesi rapora aktarılır; temiz kurulum ve demo akışı belgelenir. Gerçek API'nin demo günü erişilememesi için kayıtlı deney sonuçları ve açıkça etiketlenen sahte sağlayıcı bulunur.
