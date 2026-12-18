# Literatür taraması

**Proje:** LLM ile Soru Çözümü ve Cevap Doğrulama Sistemi
**Hazırlayan:** Sadık Bilal Şan · **Tarih:** 12 Ekim 2026

## 1. Amaç ve tarama yöntemi

Bu taramada projenin üç araştırma sorusuyla ilgili çalışmalar incelendi ([proje planı](PROJECT_PLAN.md)):

1. LLM'lerin matematik sorularındaki son-cevap doğruluğu nasıl ölçülüyor?
2. Hatalar nasıl sınıflandırılıyor ve hangi faktörlere bağlı?
3. Model çıktısı sembolik/sayısal araçlarla nasıl doğrulanıyor ve bunun sınırları neler?

**Kaynaklar:** arXiv, ACL Anthology, NeurIPS/ICLR/ICML bildiri kitapları, PeerJ, PLOS ONE ve TÜBİTAK dergileri tarandı.
**Anahtar kelimeler:** *mathematical reasoning LLM*, *math word problems*, *chain-of-thought*, *program-aided*, *answer verification*, *process supervision*, *data contamination*, *Turkish benchmark*.
**Dahil etme ölçütleri:** hakemli yayın ya da alanda yaygın atıf alan ön baskı; 2017–2025 arası; metin tabanlı matematik ya da doğrulama ile doğrudan ilişki.
Görsel/geometri, teorem ispatı ve model eğitimi odaklı çalışmalar proje kapsamı dışında olduğu için çıkarıldı.

## 2. Tematik inceleme

### 2.1 Veri kümeleri ve değerlendirme

**GSM8K** [1], ilkokul düzeyindeki yaklaşık 8.500 çok adımlı sözel problemden oluşur. Değerlendirme yalnızca son sayısal cevap üzerinden yapılır. Çalışma, birden fazla aday çözüm üretip bunları ayrı bir *verifier* modeliyle sıralamanın, aynı modelin tek seferlik çıktısından daha iyi sonuç verdiğini gösterir.

**MATH** [2], yarışma düzeyindeki 12.500 problemi konu (cebir, sayılar kuramı vb.) ve 1–5 arası zorluk düzeyine göre etiketler. Cevaplar `\boxed{}` içinde verilir ve normalize edilmiş metin eşleşmesiyle puanlanır. Bu yöntem, eşdeğer ama farklı yazılmış cevapları (örn. `0.5` ile `1/2`) kaçırabilir.

Ahn vd. [16], matematik problem türlerini, veri kümelerini ve LLM tekniklerini sınıflandıran bir derleme sunar. Farklı değerlendirme ayarlarının sonuçların karşılaştırılmasını zorlaştırdığını vurgular.

**Projeye etkisi:** Konu ve zorluk etiketli soru şeması ile son-cevap odaklı birincil ölçüm, bu çalışmaların yaklaşımıyla uyumludur. Metin eşleşmesinin eşdeğerlik sorunu da projede SymPy doğrulayıcısını kullanma gerekçesidir.

### 2.2 İstem (prompt) teknikleri

**Chain-of-Thought (CoT)** [3]: İsteme adım adım çözülmüş örnekler eklemek, büyük modellerin aritmetik ve sözel problem başarısını belirgin biçimde artırır.
Kojima vd. [4], örnek vermeden yalnızca "Let's think step by step" ifadesinin de benzer kazanım sağladığını gösterir (*zero-shot CoT*).
**Self-consistency** [5]: Birden fazla akıl yürütme yolu örneklenir ve en sık çıkan son cevap seçilir; bu, tek yanıtlı CoT'ye göre doğruluğu artırır.
**Minerva** [6], bilimsel ve matematiksel metinlerle ek eğitim almış bir modelin MATH üzerinde dönemin en iyi sonuçlarına ulaştığını gösterir. Değerlendirmede SymPy ile cevap eşdeğerliği kontrolü de kullanılır.

**Projeye etkisi:** İstem sürümünün sabitlenmesi ve tüm modellerde aynı ayarların kullanılması gerekiyor; CoT ve self-consistency sonuçları doğrudan değiştirdiği için bunlar deney değişkenidir. Self-consistency maliyeti tekrar sayısıyla birlikte arttığı için planda soru başına üç tekrar hedefi var ve yalnızca bütçe uygunsa uygulanacak.

### 2.3 Araç destekli çözüm ve doğrulama

**PAL** [7] ve **Program-of-Thoughts** [8], modelin hesaplamayı doğal dilde değil Python kodu olarak yazmasını ve kodun yorumlayıcıda çalıştırılmasını önerir. Böylece akıl yürütme ile aritmetik işlem birbirinden ayrılır ve hesaplama hataları azalır.
**MathPrompter** [9], aynı problem için birden fazla cebirsel ifade ya da Python fonksiyonu üretir. Bunların sonuçları birbiriyle uyuşuyorsa cevaba daha fazla güvenilir.
**Toolformer** [10], modelin hesap makinesi gibi araçları ne zaman çağıracağını kendi kendine öğrenebildiğini gösterir.
**SymPy** [15], projede kullanılan açık kaynaklı sembolik hesaplama kütüphanesidir. Kesin rasyonel aritmetik, sadeleştirme ve ifade eşdeğerliği kontrolü sağlar.

Lightman vd. [11], yalnızca son cevabı denetleyen *outcome supervision* ile her adımı ayrı denetleyen *process supervision* yaklaşımlarını karşılaştırır. Adım düzeyinde etiketlenmiş PRM800K veri kümesiyle eğitilen ödül modeli, çözümleri daha güvenilir şekilde seçer. Bu çalışma, doğru son cevabın her adımın doğru olduğu anlamına gelmediğini de açıkça gösterir.

**Projeye etkisi:** Bu çalışmalarda araç (kod/CAS) çoğunlukla *modelin çözmesine yardım etmek* için kullanılır. Bu projede ise SymPy, modelden bağımsız bir **dış doğrulayıcı** olarak çalışır; model araca erişmez ve cevap anahtarı modele gönderilmez. Adım doğruluğu [11]'deki gibi otomatik değerlendirilmez. Bunun yerine 15 soruluk bir örneklem insan incelemesiyle değerlendirilecek ve sınırlılık olarak raporlanacaktır.

### 2.4 Güvenilirlik: veri kirlenmesi, sağlamlık ve açıklama sadakati

Zhang vd. [13], GSM8K'ye benzer şekilde hazırlanmış yeni bir küme (GSM1k) oluşturur. Bazı model ailelerinde GSM8K'ye kıyasla belirgin doğruluk düşüşü gözlemler ve bunun eğitim verisine sızmış (ezberlenmiş) sorulara bağlı olabileceğini gösterir.
**GSM-Symbolic** [14], sorulardaki sayıların ve isimlerin şablonla değiştirildiği ya da soruya ilgisiz cümleler eklendiği durumlarda performansın düştüğünü ve sonuçların varyansının arttığını raporlar.
Turpin vd. [12], CoT açıklamalarının modelin cevabı hangi gerçek nedenle verdiğini her zaman yansıtmadığını (*unfaithful explanations*) gösterir.

**Projeye etkisi:** Kirlenme riskini azaltmak için özgün soruların tercih edilmesi, değerlendirme kümesinin geliştirme kümesinden ayrı tutulup dondurulması ve tekrarlı ölçüm yapılması planlandı. Açıklama ile son cevap arasındaki tutarsızlık, insan incelemesindeki hata etiketlerinden biri olacak.

### 2.5 Türkçe kaynaklar ve eğitim bağlamı

**TurkishMMLU** [17], Türkiye lise müfredatından 10.000'den fazla çoktan seçmeli soru içerir. Değerlendirilen modellerin özellikle matematik gibi akıl yürütme gerektiren derslerde zorlandığını raporlar.
Gedik ve Güngör [18], MAWPS, ASDiv-A, SVAMP ve MathQA veri kümelerini Türkçeye çevirmiş ve sözel problemleri denkleme dönüştüren *seq2seq* modelleri denemiştir.
Pardos ve Bhandari [19], ChatGPT'nin ürettiği matematik ipuçlarının insan eğitmenlerin yazdıklarıyla benzer öğrenme kazancı sağladığını bulur. Ancak üretilen yardımların %32'si kalite kontrolünden geçememiştir; bu oran self-consistency uygulandıktan sonra belirgin biçimde düşmüştür.

**Projeye etkisi:** Türkçe matematik değerlendirmesi ağırlıkla çoktan seçmeli ya da çeviri veri kümelerine dayanıyor. Açık uçlu, açıklamalı ve otomatik doğrulanan Türkçe çözümleri inceleyen çalışma sayısı az. Eğitim bağlamında ise [19], LLM açıklamalarının otomatik ya da insan denetimi olmadan öğrenciye sunulmasının riskli olduğunu gösteriyor.

## 3. Karşılaştırma tablosu

| # | Çalışma | Odak | Doğrulama yöntemi | Bu projeyle ilişkisi |
| --- | --- | --- | --- | --- |
| [1] | GSM8K | Veri kümesi + verifier | Son sayısal cevap; öğrenilmiş verifier | Son-cevap ölçümü |
| [2] | MATH | Veri kümesi | Normalize metin eşleşmesi | Konu/zorluk etiketleri; eşleşmenin sınırları |
| [3]–[5] | CoT, zero-shot CoT, self-consistency | İstem | Son cevap / çoğunluk oyu | Sabit istem sürümü, tekrar sayısı |
| [6] | Minerva | Alan eğitimi | SymPy eşdeğerliği | Sembolik eşdeğerlik |
| [7]–[9] | PAL, PoT, MathPrompter | Kod ile çözüm | Yorumlayıcı çıktısı / tutarlılık | Hesap ile akıl yürütmenin ayrılması |
| [10] | Toolformer | Araç kullanımı | — | Araç modele değil, doğrulayıcıya verildi |
| [11] | Let's Verify Step by Step | Adım denetimi | Süreç ödül modeli | Adım doğrulaması → insan incelemesi |
| [12] | Turpin vd. | Açıklama sadakati | — | Açıklama–sonuç tutarsızlığı etiketi |
| [13], [14] | GSM1k, GSM-Symbolic | Kirlenme/sağlamlık | Yeni ya da şablonla değiştirilmiş sorular | Özgün ve dondurulmuş değerlendirme kümesi |
| [15] | SymPy | CAS | Sembolik/kesin hesaplama | Doğrulayıcı altyapısı |
| [17], [18] | TurkishMMLU, Türkçe MWP | Türkçe | Çoktan seçmeli / denklem doğruluğu | Türkçe açık uçlu boşluk |
| [19] | Pardos & Bhandari | Eğitim | İnsan kalite kontrolü | Açıklamaların denetlenmesi gereği |

## 4. Boşluk ve projenin katkısı

Taranan çalışmaların büyük kısmı İngilizce, büyük ölçekli kümeler ve tek bir doğruluk sayısı üzerinden modelin *çözme yeteneğini* artırmaya odaklanıyor. Bu projenin farkı daha mütevazı ve uygulamaya dönük:

1. **Türkçe, açık uçlu sorular:** Çoktan seçmeli değil; serbest biçimli son cevap ve açıklama üretiliyor.
2. **Modelden bağımsız doğrulama:** SymPy, modele araç olarak verilmiyor; dışarıdan ve kısıtlı (AST, zaman sınırı, ayrı süreç) bir doğrulayıcı olarak çalışıyor. Sonuçlar `correct / incorrect / unverifiable` olarak ayrılıyor ve doğrulayıcının karar veremediği durumlar yanlış sayılmıyor. Bu ayrım [2]'deki metin eşleşmesinde yok.
3. **Şeffaf ölçüm:** Bozuk yanıtlar, zaman aşımları ve doğrulanamayan sonuçlar paydada tutuluyor; durum dağılımı ayrıca raporlanıyor.
4. **Tekrar üretilebilirlik:** Veri kümesi sürümü/hash'i, istem sürümü, model ayarları ve tüm denemeler PostgreSQL'de kayıtlı.

**Sınırlılıklar:** Küçük ölçek (hedef 90 değerlendirme sorusu), tek değerlendirici, sınırlı konu kapsamı. Literatürdeki büyük ölçekli sonuçlarla doğrudan karşılaştırma yapılmayacak.

## 5. Kaynakça

[1] K. Cobbe vd., "Training Verifiers to Solve Math Word Problems," *arXiv:2110.14168*, 2021.

[2] D. Hendrycks vd., "Measuring Mathematical Problem Solving With the MATH Dataset," *NeurIPS Datasets and Benchmarks Track*, 2021. arXiv:2103.03874.

[3] J. Wei vd., "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models," *NeurIPS*, 2022. arXiv:2201.11903.

[4] T. Kojima, S. S. Gu, M. Reid, Y. Matsuo, Y. Iwasawa, "Large Language Models are Zero-Shot Reasoners," *NeurIPS*, 2022. arXiv:2205.11916.

[5] X. Wang vd., "Self-Consistency Improves Chain of Thought Reasoning in Language Models," *ICLR*, 2023. arXiv:2203.11171.

[6] A. Lewkowycz vd., "Solving Quantitative Reasoning Problems with Language Models," *NeurIPS*, 2022. arXiv:2206.14858.

[7] L. Gao vd., "PAL: Program-aided Language Models," *ICML*, PMLR 202, 2023. arXiv:2211.10435.

[8] W. Chen, X. Ma, X. Wang, W. W. Cohen, "Program of Thoughts Prompting: Disentangling Computation from Reasoning for Numerical Reasoning Tasks," *Transactions on Machine Learning Research*, 2023. arXiv:2211.12588.

[9] S. Imani, L. Du, H. Shrivastava, "MathPrompter: Mathematical Reasoning using Large Language Models," *ACL 2023 Industry Track*, ss. 37–42, 2023. doi:10.18653/v1/2023.acl-industry.4.

[10] T. Schick vd., "Toolformer: Language Models Can Teach Themselves to Use Tools," *NeurIPS*, 2023. arXiv:2302.04761.

[11] H. Lightman vd., "Let's Verify Step by Step," *ICLR*, 2024. arXiv:2305.20050.

[12] M. Turpin, J. Michael, E. Perez, S. R. Bowman, "Language Models Don't Always Say What They Think: Unfaithful Explanations in Chain-of-Thought Prompting," *NeurIPS*, 2023. arXiv:2305.04388.

[13] H. Zhang vd., "A Careful Examination of Large Language Model Performance on Grade School Arithmetic," *NeurIPS Datasets and Benchmarks Track*, 2024. arXiv:2405.00332.

[14] I. Mirzadeh vd., "GSM-Symbolic: Understanding the Limitations of Mathematical Reasoning in Large Language Models," *ICLR*, 2025. arXiv:2410.05229.

[15] A. Meurer vd., "SymPy: symbolic computing in Python," *PeerJ Computer Science*, c. 3, e103, 2017. doi:10.7717/peerj-cs.103.

[16] J. Ahn, R. Verma, R. Lou, D. Liu, R. Zhang, W. Yin, "Large Language Models for Mathematical Reasoning: Progresses and Challenges," *EACL 2024 Student Research Workshop*, ss. 225–237, 2024. doi:10.18653/v1/2024.eacl-srw.17.

[17] A. Yüksel, A. Köksal, L. K. Şenel, A. Korhonen, H. Schütze, "TurkishMMLU: Measuring Massive Multitask Language Understanding in Turkish," *Findings of EMNLP 2024*, ss. 7035–7055, 2024. arXiv:2407.12402.

[18] E. Gedik, T. Güngör, "Solving Turkish math word problems by sequence-to-sequence encoder-decoder models," *Turkish Journal of Electrical Engineering and Computer Sciences*, c. 31, s. 2, ss. 431–447, 2023. doi:10.55730/1300-0632.3993.

[19] Z. A. Pardos, S. Bhandari, "ChatGPT-generated help produces learning gains equivalent to human tutor-authored help on mathematics skills," *PLOS ONE*, c. 19, s. 5, e0304013, 2024. doi:10.1371/journal.pone.0304013.
