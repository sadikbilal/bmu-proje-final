# Haftalık yol haritası

Tarihler 2026'dır; final aralığı 3 Ocak 2027'ye uzanır. Haftalar kapasiteye göre ayarlanabilir; vize ve final hedefleri korunur.

| Hafta | Odak | Hocaya gösterilecek çıktı |
| --- | --- | --- |
| 5–11 Ekim | Kapsam, repo, issue'lar, proje iskeleti | Proje planı, iş listesi, sağlık kontrolü |
| 12–18 Ekim | Veri kümesi ve doğrulayıcı | 30 kontrollü soru, doğru/yanlış/sınır durum testleri |
| 19–25 Ekim | Sahte sağlayıcı, çözüm API'si, kalıcılık | Bir sorunun çözülüp PostgreSQL'e kaydedilmesi |
| 26 Ekim–1 Kasım | Streamlit ve uçtan uca demo | Arayüzden soru seçimi, açıklama ve doğrulama |
| 2–8 Kasım | Vize demosu ve geri bildirim | Çalışan sahte-model demosu, kısa ara rapor |
| 9–15 Kasım | Gerçek sağlayıcı/model seçimi ve bağlantı | Küçük soru grubunda gerçek yanıt; bütçe kararı |
| 16–22 Kasım | Deney çalıştırıcısı | Aynı sorularda iki model, tekrar ve hata kayıtları |
| 23–29 Kasım | Ayrı değerlendirme kümesi | En az 90 doğrulanmış soru ve dondurulmuş deney ayarları |
| 30 Kasım–6 Aralık | Karşılaştırma deneyleri | İlk ölçümler, konu bazlı doğruluk ve süreler |
| 7–13 Aralık | Hata ve açıklama analizi | Etiketlenmiş hatalar, 15 soruluk insan incelemesi |
| 14–20 Aralık | Sonuç ekranı ve rapor | Grafikler, deney yöntemi ve bulgular |
| 21–25 Aralık | Temiz kurulum, demo provası, düzeltmeler | Tekrar üretilebilir final demosu |
| 26 Aralık–3 Ocak | Final sunumu | Bitmiş uygulama, kaynak kodu ve rapor |

Her görüşmede [haftalık şablon](weekly/TEMPLATE.md) kopyalanır; yapılan işler, kanıtlar ve hocanın geri bildirimi kaydedilir. Geri bildirimler sonraki haftanın issue'larına dönüştürülür.

Risk yönetimi: önce vizeyi sağlayan küçük akış tamamlanır. Model erişimi/bütçesi gecikirse sahte sağlayıcı ile uygulama geliştirmesi devam eder; gerçek model deneyleri yapılmadan karşılaştırma hedefi tamamlandı sayılmaz. Son iki hafta yeni özellik yerine rapor, tekrar üretilebilirlik ve düzeltmelere ayrılır.
