# GitHub issue listesi

Kaynak: [backlog.json](backlog.json). Tüm işler `sadikbilal` kullanıcısına atanır.

| İş | Aşama | GitHub |
| --- | --- | --- |
| B01 — Proje iskeleti, geliştirme ortamı ve CI kurulumu | Vize | [Issue](https://github.com/sadikbilal/bmu-proje/issues/1) |
| B02 — Soru şeması ve 30 soruluk doğrulanmış geliştirme kümesi | Vize | [Issue](https://github.com/sadikbilal/bmu-proje/issues/2) |
| B03 — SymPy tabanlı son-cevap doğrulama servisi | Vize | [Issue](https://github.com/sadikbilal/bmu-proje/issues/3) |
| B04 — LLM sağlayıcı sözleşmesi ve deterministik sahte sağlayıcı | Vize | [Issue](https://github.com/sadikbilal/bmu-proje/issues/4) |
| B05 — Çözüm API'si ve PostgreSQL kayıt akışı | Vize | [Issue](https://github.com/sadikbilal/bmu-proje/issues/5) |
| B06 — Streamlit soru çözme ve doğrulama ekranı | Vize | [Issue](https://github.com/sadikbilal/bmu-proje/issues/6) |
| B07 — Vize demosu, ara rapor ve hoca geri bildirimi | Vize | [Issue](https://github.com/sadikbilal/bmu-proje/issues/7) |
| B08 — Gerçek sağlayıcı seçimi ve en az iki model entegrasyonu | Final | [Issue](https://github.com/sadikbilal/bmu-proje/issues/8) |
| B09 — Tekrar üretilebilir toplu deney çalıştırıcısı | Final | [Issue](https://github.com/sadikbilal/bmu-proje/issues/9) |
| B10 — 90 soruluk bağımsız değerlendirme kümesi ve deney protokolünü dondurma | Final | [Issue](https://github.com/sadikbilal/bmu-proje/issues/10) |
| B11 — Model karşılaştırma deneyleri ve hata analizi | Final | [Issue](https://github.com/sadikbilal/bmu-proje/issues/11) |
| B12 — Deney sonuçları ve model karşılaştırma paneli | Final | [Issue](https://github.com/sadikbilal/bmu-proje/issues/12) |
| B13 — Final raporu, temiz kurulum ve sunum provası | Final | [Issue](https://github.com/sadikbilal/bmu-proje/issues/13) |

İlk iş: B01. Bağımlılıklar issue açıklamalarında bulunur.

Listeyi doğrulama: `python scripts/publish_issues.py`.
GitHub'a aktarma: `python scripts/publish_issues.py --publish` (yetkili `gh` oturumu gerekir).
Tekrar çalıştırma mevcut işaretli issue'ları yeniden oluşturmaz; var olan issue içeriklerini güncellemez.
