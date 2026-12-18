# Sahte model yanıtları

`mock-v1.json`, 30 geliştirme sorusu için ayrı ve statik yanıt fixture'larıdır. Gerçek model çıktısı değildir. Başlangıçta geliştirme kümesindeki yazılı çözümlerden hazırlanmıştır; sağlayıcı çalışma sırasında cevap anahtarını, veri kümesini veya hesaplama araçlarını okumaz.

- `correct`: önceden hazırlanmış açıklama ve doğru son cevap.
- `incorrect`: son adımda kasıtlı hata; beklenen sayısal değerden bir fazla sonuç.
- `unverifiable`: JSON sözleşmesi geçerli, son cevap doğrulayıcının dili dışında.
- `malformed`: yarıda kesilmiş JSON.
- `timeout`: dosyada yanıt yok; sağlayıcı zaman aşımı durumu anında simüle edilir.

Her sorudaki `prompt_sha256`, sistem mesajı ile soru/varsayım mesajlarının hash'idir. Aynı kimlik altında soru, varsayım veya prompt değişirse eski fixture sessizce kullanılmaz. Bilinmeyen soru için cevap tahmin edilmez. Fixture güncellendiğinde model/fixture sürümü de birlikte güncellenmelidir.

Testler tüm doğru, yanlış ve doğrulanamayan fixture'ları gerçek doğrulama motoruyla kontrol eder. Bu sonuçlardan model başarı oranı veya performans karşılaştırması çıkarılmaz.
