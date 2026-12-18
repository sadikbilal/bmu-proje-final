# Geliştirme süreci

1. Yapılacak işi bir GitHub issue'sunda tanımla. Amaç, kapsam ve gözlenebilir kabul ölçütleri yaz.
2. Issue'yu `sadikbilal` kullanıcısına ata. Tek seferde bir ana geliştirme işine odaklan.
3. `feat/<issue-no>-kisa-ad` veya `fix/<issue-no>-kisa-ad` dalı aç.
4. Küçük commit'ler oluştur; gizli anahtarları ve `.env` dosyalarını Git'e ekleme.
5. Kabul ölçütlerini ve ilgili testleri doğrula. PR açıklamasında yapılan işi, doğrulama komutlarını ve `Closes #<issue-no>` bağlantısını belirt.
6. Kontrolleri inceleyerek PR'ı birleştir. Haftalık rapora issue/PR ve demo kanıtını ekle.

Tek kişilik projede de PR kullanımı değişiklik geçmişini ve haftalık ilerlemeyi görünür tutar. Issue bağımlılıkları tamamlanmadan bağlı iş tamamlandı sayılmaz.

Planlama belgeleri çalıştırılabilir uygulama değildir. Test, deney ve doğruluk sayıları yalnız gerçekten çalıştırıldığında raporlanır.
