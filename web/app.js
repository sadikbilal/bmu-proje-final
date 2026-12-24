/* Matematik Çözücü: web arayüzü. Aynı kaynaktaki API'yi çağırır, dış kaynak kullanmaz. */
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const sayi = (v, n = 1) => Number(v).toFixed(n).replace('.', ',');
const sn = (s) => `${sayi(s)} sn`;
const yuzde = (v) => `%${sayi(v)}`;
const oran = (v) => v == null ? '–' : yuzde(v * 100);
const binlik = (n) => Number(n).toLocaleString('tr');

const KUMELER = {
  'meb-yks': 'MEB denemeleri', 'bmu-evaluation': 'Özgün sorular', 'bmu-development': 'Temel sorular',
  'bmu-yks-development': 'YKS tarzı özgün', 'gsm8k-sample': 'GSM8K (İngilizce)',
};
const KONULAR = {
  number_problems: 'Sayı problemleri', geometry: 'Geometri', calculus: 'Limit, türev, integral', divisibility: 'Bölünebilme, EBOB-EKOK',
  counting_probability: 'Sayma ve olasılık', polynomials_quadratics: 'Polinom, 2. derece denklem', percent_profit: 'Yüzde, kâr-zarar',
  sequences: 'Diziler', trigonometry: 'Trigonometri', exponents_roots: 'Üslü ve köklü sayılar', functions: 'Fonksiyonlar',
  logarithms: 'Üstel fonksiyon, logaritma', absolute_inequality: 'Mutlak değer, eşitsizlik',
  arithmetic: 'Aritmetik', linear_equation: 'Doğrusal denklem', polynomial: 'Polinom', word_problem: 'Sözel problem',
};
const ZORLUKLAR = { easy: 'Kolay', medium: 'Orta', hard: 'Zor' };
const EZBER_KONULARI = ['arithmetic', 'linear_equation', 'polynomial'];
const DURUMLAR = {
  correct: ['Doğru', 'var(--c1)', 'iyi'], incorrect: ['Yanlış', 'var(--c3)', 'kotu'], unverifiable: ['Doğrulanamadı', 'var(--c2)', 'uyari'],
  invalid_response: ['Bozuk yanıt', 'var(--c5)', 'uyari'], timeout: ['Zaman aşımı', 'var(--cizgi2)', 'soluk'], provider_error: ['Model hatası', 'var(--soluk)', 'soluk'],
};
const NEDENLER = {
  exact_match: 'Değerler aynı', symbolic_match: 'İfadeler eşdeğer', within_tolerance: 'Kabul edilen yuvarlama payında',
  value_mismatch: 'Değerler farklı', expression_mismatch: 'İfadeler eşdeğer değil', domain_mismatch: 'Tanım kümeleri farklı',
  invalid_syntax: 'Cevabın yazımı bozuk', unsupported_syntax: 'Desteklenmeyen bir ifade var', empty_answer: 'Cevap boş', invalid_reference: 'Doğru cevap okunamadı',
};
const RENKLER = ['--c1', '--c2', '--c3', '--c4', '--c5'];
let palet = RENKLER;
/* Kaynak: experiments/results/v3-test.json, by_confidence (yüksek; orta + düşük) */
/* Fotoğraflı sorularda ölçülen başarı: [doğru, toplam]; null ise ekranda sayı yazılmaz. */
/* Kaynak: experiments/results/photo-2025.jsonl ve photo-2026.jsonl (docs/PROTOCOL_PHOTO.md) */
const FOTO_BASARISI = { anlaştı: [37, 43], çoğunluk: [9, 16], ayrıştı: [3, 5], oybirligi: [79, 79], guclu: [14, 16] };
const YOL_BASARISI = { oybirligi: [213, 218], guclu: [74, 76] };

/* Kaynak: experiments/results/v3-test.json */
const TEST = [
  ['Akıllı Çözücü', 97.6, 1], ['Üç çözüm, oylama', 91.5, 1], ['Tek çözüm (gpt-oss)', 86.4, 1],
  ['qwen3:8b', 31.6], ['qwen2.5:7b', 13.5], ['gemma3:4b', 13.0], ['llama3.1:8b', 4.1], ['mistral:7b', 0.6],
];
const KONU_SONUC = [
  ['number_problems', 71, 30.5, 97.2],
  ['geometry', 61, 21.9, 98.4],
  ['calculus', 32, 52.1, 96.9],
  ['divisibility', 25, 24.0, 92.0],
  ['counting_probability', 23, 21.7, 95.7],
  ['polynomials_quadratics', 16, 56.2, 100.0],
  ['percent_profit', 12, 11.1, 100.0],
  ['sequences', 12, 27.8, 100.0],
  ['trigonometry', 11, 30.3, 100.0],
  ['exponents_roots', 9, 48.1, 100.0],
  ['functions', 9, 59.3, 100.0],
  ['logarithms', 8, 41.7, 100.0],
  ['absolute_inequality', 5, 6.7, 100.0],
];
const ORNEKLER = [
  { id: 'C-A2026-349', not: 'Şekilli soru, 2026 AYT' },
  { id: 'MEB-26T13-14', not: 'Sayı problemi, MEB denemesinden' },
  { id: 'MEB-26A11-22', not: 'Türev; bazen güçlü modele aktarılır' },
  { metin: "Bir manav elindeki elmaların önce 1/4'ünü, sonra kalanın 1/3'ünü satıyor. Geriye 30 elma kaldığına göre başlangıçta kaç elma vardı?", not: 'Havuzda yok, cevap anahtarı verilmez' },
];
const DENEMELER = [['0.5', '1/2'], ['sqrt(8)', '2*sqrt(2)'], ['0.33', '1/3'], ['-1/2', '1/2'], ['yaklaşık 3', '3']];
const SANSLI = ['EVAL-ARI-027', 'EVAL-LIN-020', 'EVAL-POL-003', 'EVAL-POL-013'];
const KANITLAR = [
  ['gsm8k-sample', 'GSM-0731', '24', '3', '72 / 8 = 9 paket. 3 günde 1 kutu bittiğine göre bir kutuda 3 paket, yani 3 × 8 = 24 mendil var. Modeller mendil yerine paket sayısını vermiş.'],
  ['gsm8k-sample', 'GSM-1225', '3', '5', 'Jada ve 4 arkadaşı 5 kişi eder; kişi başı 2 ikramdan toplam 10. c + (3c − 2) = 10 ise c = 3. Modeller Jada\'yı saymamış.'],
  ['meb-yks', 'MEB-21A-11', '7/256', '1/512', '3×3 tabloda 14 kare var: 9 birim, 4 adet 2×2 ve 1 adet 3×3. Modeller yalnız 3×3 kareyi hesaba katmış.'],
  ['meb-yks', 'MEB-21A-27', '1/2', '-1/2', 'g\'(1) = f(1) + 2·f\'(1) = −1 ve f(1) = −2 olduğundan f\'(1) = 1/2. Modeller terimi karşıya geçirirken işaret hatası yapmış.'],
];

/* Fotoğraflı soruların görselleri depoda yoktur; yerel klasör yoksa bu kaynaklar listede görünmez. */
const FOTO_KUMELER = { yks: 'Çıkmış YKS soruları (fotoğraflı)', mebi: 'MEBİ denemeleri (fotoğraflı)' };
const fotoAdres = (q) => `/photo/pool/${q.id}.png`;
const fotoAd = (q) => `${q.year ? `${q.year} ${q.exam}` : `${q.exam} ${q.trial}. deneme`}, kitapta ${q.number}. soru`;
let sorular = [], secili = null, foto = null, mesgul = false, modelListesi = [];
const secilenModeller = new Set();

async function api(yol, govde, baslik) {
  const r = await fetch(yol, govde && { method: 'POST', headers: { 'Content-Type': 'application/json', ...baslik }, body: JSON.stringify(govde) })
    .catch(() => { throw new Error('Sunucuya ulaşılamadı.'); });
  const veri = await r.json().catch(() => null);
  if (!r.ok) throw new Error(veri?.error?.message || veri?.detail?.message || veri?.message || `Sunucu hatası (${r.status}).`);
  return veri;
}
const hataKutu = (baslik, mesaj, oneri = '') => `<div class="hata-kutu"><strong>${esc(baslik)}</strong> ${esc(mesaj)}${oneri ? `<br>${esc(oneri)}` : ''}</div>`;

/* Düz metin matematiği okunur biçime çevirir: x^2 → üs, sqrt(2) → √2, a*b → a·b. LaTeX olan metne dokunmaz. */
function bicim(s) {
  const m = esc(s);
  if (/\$|\\[a-zA-Z([]/.test(m)) return m;
  return m.replace(/-(?:&gt;|>)/g, '→').replace(/_\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}|_([a-zA-Z0-9])(?![a-zA-Z0-9])/g, (_, a, b) => `<sub>${(a ?? b).replace(/\^\{?([+-])\}?/g, '<sup>$1</sup>')}</sub>`)
    .replace(/sqrt\((\w+)\)/g, '√$1').replace(/sqrt\(/g, '√(')
    .replace(/(\*\*|\^)(\{[^{}]*\}|\([^()]*\)|-?\w+)/g, (_, __, u) => `<sup>${u.replace(/^[({]|[)}]$/g, '')}</sup>`)
    .replace(/([\w)>])\s?\*\s?(?=[\w(√-])/g, '$1·');
}
function matematik(el) {
  if (window.renderMathInElement) window.renderMathInElement(el, { throwOnError: false, delimiters: [
    { left: '$$', right: '$$', display: true }, { left: '\\[', right: '\\]', display: true }, { left: '$', right: '$', display: false }, { left: '\\(', right: '\\)', display: false }] });
}

/* Düğmeler hemen çalışsın diye KaTeX sonra yüklenir; o ana kadar yazılan formüller burada dizilir. */
addEventListener('load', () => matematik(document.querySelector('main')));

/* ---------- Eğriler: her renk bir bağımsız çözüm ---------- */
/* Kendi düğmesi var: Windows'un "animasyon efektleri" ayarı performans için de kapatılabiliyor. */
let azHareket = localStorage.getItem('bmu-hareket') === 'az';
const renk = (ad) => getComputedStyle(document.documentElement).getPropertyValue(ad).trim();
let akis = null, fare = 0;
function tuvalHazirla(c) {
  const o = devicePixelRatio || 1, w = c.clientWidth, h = c.clientHeight;
  if (c.width !== Math.round(w * o) || c.height !== Math.round(h * o)) { c.width = Math.round(w * o); c.height = Math.round(h * o); }
  const g = c.getContext('2d'); g.setTransform(o, 0, 0, o, 0, 0); g.clearRect(0, 0, w, h); g.lineCap = g.lineJoin = 'round';
  return [g, w, h];
}
const yumusak = (x) => x * x * (3 - 2 * x);
const kis = (x) => Math.min(1, Math.max(0, x));
const dalga = (i, x, t) => Math.sin(x * (7 + i * 1.7) + t * (1.5 + i * .3) + i * 2) * .62 + Math.sin(x * (15 - i * 1.6) - t * 1.1 + i) * .38;
function isik(g, x, y, r, k, a = 1) {
  g.fillStyle = k; g.globalAlpha = a * .2; g.beginPath(); g.arc(x, y, r * 3.2, 0, 7); g.fill();
  g.globalAlpha = a; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); g.globalAlpha = 1;
}
function arkaCiz(t) {
  const [g, w, h] = tuvalHazirla($('arka')), kenar = (x) => kis(Math.abs(x / w - .5) * 3.9 - .95);
  RENKLER.slice(0, 3).forEach((ad, i) => {
    const r = g.createLinearGradient(0, 0, w, 0), k = renk(ad), yer = (x) => h * (.3 + i * .2) + dalga(i, x / w * 1.6, t * .8) * h * (.15 + .05 * Math.sin(t * .5 + i)) + fare * (i - 1) * 26;
    r.addColorStop(0, k); r.addColorStop(.25, 'transparent'); r.addColorStop(.75, 'transparent'); r.addColorStop(1, k);
    g.strokeStyle = r; g.lineWidth = 3; g.beginPath();
    for (let x = 0; x <= w; x += 6) x ? g.lineTo(x, yer(x)) : g.moveTo(x, yer(x));
    g.stroke();
    if (!azHareket) for (let n = 0; n < 9; n++) { const x = ((t * (.045 + i * .008) + n / 9 + i * .04) % 1) * w; isik(g, x, yer(x), 3, k, kenar(x)); }
  });
}
/* Parçacık hızı ve dalga boyu, o çözümün gerçekten yazdığı token hızını izler (y.hiz). */
function akisCiz(t, dt) {
  const c = $('tuval'); if (!c || !c.clientWidth) return;
  const [g, w, h] = tuvalHazirla(c), n = akis.yollar.length, gecen = akis.bitti ? (performance.now() - akis.bitti) / 1000 : 0;
  const p = akis.bitti ? (azHareket ? 1 : kis(gecen / 1.1)) : 0, b = yumusak(p);
  akis.yollar.forEach((y, i) => {
    if (y.bos) return;
    const k = renk(y.renk), y0 = h * (i + .5) / n, son = y.farkli ? w * .38 : w - 22, canli = !akis.bitti && !y.sirada && !y.durdu;
    y.guc = (y.guc ?? 0) + ((canli ? .55 + Math.min(.45, (y.hiz || 0) / 90) : y.sirada ? .06 : .3) - (y.guc ?? 0)) * Math.min(1, dt * 3);
    y.faz = (y.faz ?? i * .3) + dt * (akis.bitti ? .5 : canli ? .1 + Math.min(.4, (y.hiz || 0) / 140) : 0);
    const genlik = Math.min(38, h / n * .4) * (akis.bitti ? .75 - .4 * b : y.guc);
    const yer = (x) => {
      const u = x / w, birles = y.farkli ? 0 : b * yumusak(kis((u - .12) / .68)), sonum = Math.min(1, u * 6) * (1 - b * yumusak(Math.min(1, x / (son * .8))));
      return y0 + (h / 2 - y0) * (akis.bitti ? birles : .75 * yumusak(kis((u - .35) / .65))) + dalga(i, u * 1.3, y.durdu && !akis.bitti ? 2 : t * 1.7) * genlik * sonum * (akis.bitti ? 1 : 1 - .6 * u);
    };
    g.strokeStyle = k; g.lineWidth = 3.5; g.globalAlpha = y.sirada ? .25 : y.farkli ? 1 - .5 * b : akis.bitti ? 1 : canli ? .8 : .5;
    g.beginPath(); for (let x = 0; x <= son; x += 4) x ? g.lineTo(x, yer(x)) : g.moveTo(x, yer(x));
    g.stroke(); g.globalAlpha = 1;
    if (!azHareket && (canli || (akis.bitti && !y.farkli && gecen < 6))) {
      const sonme = akis.bitti ? kis(6 - gecen) : 1;
      for (let j = 0; j < 7; j++) { const x = ((y.faz + j / 7) % 1) * son; isik(g, x, yer(x), 3.6, k, sonme * Math.min(1, x / 50, (son - x) / 25 + .1)); }
    }
    if (akis.bitti && p > .5) isik(g, son, y.farkli ? y0 : h / 2, y.farkli ? 4 : 6, k, y.farkli ? .6 : 1);
  });
}
/* Bekleme küresi: çözümlerin renkleri iç içe döner, hızlandıkça açılır. */
function kureCiz(t) {
  const c = $('kure'); if (!c || !c.clientWidth) return;
  const [g, w, h] = tuvalHazirla(c), R = Math.min(w, h) * .36; g.globalCompositeOperation = document.documentElement.dataset.tema === 'acik' ? 'multiply' : 'lighter';
  akis.yollar.forEach((y, i) => {
    const guc = y.guc ?? .3, k = renk(y.renk), a = t * (.9 + i * .22) * (i % 2 ? -1 : 1) + i * 2;
    for (const [kalin, saydam] of [[9, .1], [2.5, .4 + .6 * guc]]) {
      g.strokeStyle = k; g.lineWidth = kalin; g.globalAlpha = saydam; g.beginPath();
      for (let j = 0; j <= 90; j++) { const f = j / 90 * Math.PI * 2, r = R * (1 + (Math.sin(f * 3 + a * 2) * .1 + Math.sin(f * 2 - a * 1.4 + i) * .09) * (.4 + guc)); g[j ? 'lineTo' : 'moveTo'](w / 2 + Math.cos(f + a * .4) * r, h / 2 + Math.sin(f + a * .4) * r); }
      g.stroke();
    }
    if (!y.sirada && !y.durdu) isik(g, w / 2 + Math.cos(a * 1.3) * R * 1.12, h / 2 + Math.sin(a * 1.3) * R * 1.12, 3.5, k);
  });
  g.globalAlpha = 1;
}
function patlamaCiz() {
  const c = $('patlama'); if (!c || !c.clientWidth) return;
  const [g, w, h] = tuvalHazirla(c), s = (performance.now() - akis.bitti) / 1000 - .75;
  if (azHareket || s < 0 || s > 1.5 || !akis.yollar.some((y) => !y.farkli && !y.bos)) return;
  const kalan = 1 - s / 1.5, acil = 1 - (1 - s / 1.5) ** 3, renkler = akis.yollar.filter((y) => !y.farkli && !y.bos).map((y) => renk(y.renk));
  for (let i = 0; i < 42; i++) { const a = i * 2.4, r = acil * (90 + (i * 53) % 170); isik(g, w * .35 + Math.cos(a) * r * 1.35, h / 2 + Math.sin(a) * r, 2 + i % 3, renkler[i % renkler.length], kalan * kalan); }
}
let sonKare = 0;
function kare(ms) {
  const t = azHareket ? 3 : ms / 1000, dt = Math.min(.05, (ms - sonKare) / 1000); sonKare = ms;
  if (!$('coz').hidden) {
    if (!document.body.classList.contains('cozumde')) arkaCiz(t);
    else if (akis) { akisCiz(t, dt); if (akis.bitti) patlamaCiz(); else { kureCiz(t); metinAk(dt); } }
  }
  requestAnimationFrame(kare);
}
const yolSatir = (i, kim, icerik, sinif = '') => `<div class="yol ${sinif}" id="yol${i}" style="--renk:var(${palet[i % palet.length]});--sira:${i}"><div class="kim">${kim}</div>${icerik}</div>`;
const akisHtml = (yollar, varis) => `<section class="akis"><div class="yollar">${yollar}</div><div class="tuval"><canvas id="tuval" aria-hidden="true"></canvas></div><div class="varis">${varis}</div></section>`;
const metinCevap = (m) => `<div class="ne metin">${m}</div>`;
/* Çözümü üreten model; etiket yanında ayrı satırda yazılır. */
const modelAdi = (m) => m === 'gpt-oss:latest' ? 'gpt-oss:20b' : m;
const hangi = (m) => `<small class="hangi">${m ? esc(modelAdi(m)) : ''}</small>`;
const cevapSatiri = (c) => c != null ? `<div class="ne">${bicim(c)}</div>` : metinCevap('Geçerli cevap yok');
/* Şıklı soruda harfin altında şıkkın değeri yazılır. */
const sikDegeri = (d) => d ? `<div class="sonuc-deger belir">${bicim(d)}</div>` : '';
const buyukCevap = (c) => `<canvas id="patlama" aria-hidden="true"></canvas><div class="cevap belir ${c.length > 9 ? 'uzun' : c.length > 4 ? 'orta' : ''}">${bicim(c)}</div>`;

/* ---------- Bekleme ekranı: modelin o an yazdığı metin (GET /live) ---------- */
const kimlik = () => Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, '0')).join('');
const DURUM_ADI = { waiting: 'Sırada', thinking: 'Düşünüyor', writing: 'Çözümü yazıyor', cancelled: 'Durduruldu' };
const satirIci = (i, ad) => yolSatir(i, `${esc(ad)} <span></span>${hangi()}`, metinCevap('Sırada'), 'bekler');
const panelIci = (i, ad) => `<div class="canli bekler" id="canli${i}" style="--renk:var(${palet[i % palet.length]})"><strong>${esc(ad)}</strong>${hangi()}<div class="pencere"><p></p></div></div>`;
function beklemeKur(adlar, asama) {
  akis = { yollar: adlar.map((_, i) => ({ renk: palet[i % palet.length], sirada: true })), adlar };
  $('cikti').innerHTML = akisHtml(adlar.map((ad, i) => satirIci(i, ad)).join(''), `<div class="kure"><canvas id="kure" aria-hidden="true"></canvas><div class="sayac" id="sayac" aria-hidden="true">0</div></div><div class="alt" id="asama">${asama}</div>`)
    + `<h2 class="canli-baslik">Şu an ne düşünüyorlar?<small>Modelin canlı metni; bazen İngilizce düşünür.</small></h2><div class="canlilar" id="canlilar">${adlar.map((ad, i) => panelIci(i, ad)).join('')}</div>`;
}
function yolEkle(ad) {
  const i = akis.yollar.length;
  akis.yollar.push({ renk: palet[i % palet.length], sirada: true });
  document.querySelector('.yollar').insertAdjacentHTML('beforeend', satirIci(i, ad)); $('canlilar').insertAdjacentHTML('beforeend', panelIci(i, ad));
}
function asamaYaz(metin) { const a = $('asama'); if (a && a.textContent !== metin) { a.textContent = metin; a.classList.remove('gir'); void a.offsetWidth; a.classList.add('gir'); } }
function yolGuncelle(i, k) {
  const y = akis?.yollar[i], satir = $(`yol${i}`), panel = $(`canli${i}`); if (!y || !satir || !panel) return;
  const an = performance.now();
  if (y.an) y.hiz = (y.hiz || 0) * .6 + .4 * Math.max(0, k.tokens - y.token) / ((an - y.an) / 1000);
  y.an = an; y.token = k.tokens; y.sirada = k.state === 'waiting'; y.durdu = k.state === 'done' || k.state === 'cancelled';
  y.metin = k.text; y.uzun = k.chars;
  satir.querySelector('.kim span').textContent = k.tokens ? `${binlik(k.tokens)} token` : '';
  if (k.model && y.model !== k.model) {
    y.model = k.model;
    if (modelAdi(k.model) !== akis.adlar?.[i]) for (const e of [satir, panel]) e.querySelector('.hangi').textContent = modelAdi(k.model);
  }
  if (y.son !== k.state) {
    y.son = k.state;
    satir.querySelector('.ne').outerHTML = k.state === 'done' ? cevapSatiri(k.answer) : metinCevap(DURUM_ADI[k.state]);
    satir.classList.toggle('bekler', y.sirada); satir.classList.toggle('calisir', !y.sirada && !y.durdu); satir.classList.toggle('geldi', k.state === 'done');
    panel.classList.toggle('bekler', y.sirada); panel.classList.toggle('bitti', y.durdu);
  }
}
/* Sunucudan toplu gelen metni daktilo gibi akıtır; geride kaldıkça hızlanır. */
function metinAk(dt) {
  akis.yollar.forEach((y, i) => {
    if (!y.metin) return;
    const hedef = y.uzun, once = Math.floor(y.yazilan ?? Math.max(0, hedef - 200));
    y.yazilan = y.durdu || azHareket ? hedef : Math.min(hedef, (y.yazilan ?? once) + dt * (20 + (hedef - once) * 2.2));
    const son = Math.floor(y.yazilan); if (son === once && y.cizildi) return;
    y.cizildi = true;
    const p = $(`canli${i}`)?.querySelector('p'); if (p) p.textContent = y.metin.slice(0, Math.max(0, y.metin.length - (hedef - son))).slice(-700);
  });
}
/* Çağrı sürerken canlı durumu izler; izleme aksarsa çözüm etkilenmez. */
async function izleyerek(yol, govde, guncelle) {
  const id = kimlik(); let surer = true;
  const dongu = (async () => { while (surer) { try { const d = await api(`/live/${id}`); if (surer && akis && !akis.bitti) guncelle(d.tracks); } catch { /* bir sonraki turda yeniden denenir */ } await new Promise((r) => setTimeout(r, 300)); } })();
  try { return await api(yol, govde, { 'X-Canli-Id': id }); } finally { surer = false; await dongu; }
}

/* ---------- Soru seçimi ---------- */
function boyutla() { const t = $('soru'); t.style.height = 'auto'; t.style.height = `${t.scrollHeight}px`; }
function sec(q) {
  if (mesgul) return;
  if (q?.foto) return void fotoSec(q);
  fotoIstek = null;
  secili = q; fotoKaldir();
  document.body.classList.remove('cozumde'); akis = null;
  $('soru').value = q ? q.text : '';
  $('soru').hidden = !!q; $('soruMetin').hidden = !q;
  if (q) { $('soruMetin').innerHTML = bicim(q.text); matematik($('soruMetin')); }
  $('kunyeSatir').hidden = !q;
  $('kunye').textContent = q ? `${q.id}, ${KONULAR[q.topic] || q.topic} (${KUMELER[q.dataset_id]}, ${ZORLUKLAR[q.difficulty] || q.difficulty})` : '';
  $('temizle').hidden = !q && !foto;
  $('anahtarKutu').hidden = !!q;
  $('anahtar').value = '';
  $('ezber').hidden = !q || !EZBER_KONULARI.includes(q.topic);
  gezCiz(q);
  anaEkran(); boyutla();
  if (q) isit(); else $('soru').focus();
}
/* Önceki/Sonraki süzülmüş listede gezer; arama tek soruya indiyse sorunun kendi kümesinde. */
const acikSoru = () => secili || foto?.soru;
function gezinti() { const l = suzulmus(), s = acikSoru(); return l.length > 1 && l.includes(s) ? l : sorular.filter((q) => q.dataset_id === s?.dataset_id); }
function gezCiz(q) {
  const l = gezinti(), i = q ? l.indexOf(q) : -1;
  $('gez').hidden = i < 0; $('onceki').disabled = i <= 0; $('sonraki').disabled = i >= l.length - 1;
}
function gezin(yon) { const l = gezinti(), q = l[l.indexOf(acikSoru()) + yon]; if (q) sec(q); }
function soruyuAc(kume, id) {
  const q = sorular.find((x) => x.id === id && x.dataset_id === kume);
  if (!q) return;
  for (const k of ['ara', 'konu', 'zorluk', 'kume']) $(k).value = '';
  sayfaAc('coz'); sec(q);
}
function suzulmus() {
  const a = $('ara').value.trim().toLocaleLowerCase('tr'), k = $('konu').value, d = $('kume').value, z = $('zorluk').value;
  if (d in FOTO_KUMELER) {
    const s = $('sinav').value, f = $('sekil').value;
    return sorular.filter((q) => q.dataset_id === d && (!s || q.sinav === s) && (!f || q.has_figure === (f === '1')) && (!a || q.ara.includes(a)));
  }
  return sorular.filter((q) => (!k || q.topic === k) && (!d || q.dataset_id === d) && (!z || q.difficulty === z) && (!a || q.ara.includes(a)));
}
/* Fotoğraflı kaynakta konu ve zorluk bilgisi yoktur; yerine sınav ve şekil süzgeci gelir. */
let suzgecKume = '';
function suzgecAyarla() {
  const d = $('kume').value, f = d in FOTO_KUMELER;
  for (const id of ['konu', 'zorluk']) $(id).hidden = f;
  for (const id of ['sinav', 'sekil']) $(id).hidden = !f;
  if (d === suzgecKume) return;
  suzgecKume = d; $('sekil').value = '';
  if (!f) return;
  const say = new Map();
  sorular.forEach((q) => { if (q.dataset_id === d) say.set(q.sinav, (say.get(q.sinav) || 0) + 1); });
  $('sinav').innerHTML = `<option value="">Tüm sınavlar</option>${[...say].map(([ad, n]) => `<option value="${esc(ad)}">${esc(ad)} (${n})</option>`).join('')}`;
}
function listele() {
  suzgecAyarla();
  const l = suzulmus();
  $('havuzBaslik').textContent = `Soru havuzu: ${binlik(l.length)} soru`;
  $('liste').innerHTML = l.slice(0, 150).map((q) => q.foto ? `<button type="button" class="soru-sat fotolu" data-i="${q.i}"><img src="${fotoAdres(q)}" alt="" loading="lazy"><span><span>${esc(q.text)}</span><small>${esc(fotoAd(q))}</small></span></button>` : `<button type="button" class="soru-sat" data-i="${q.i}"><span>${bicim(q.text)}</span><small>${esc(q.id)}, ${esc(KONULAR[q.topic] || q.topic)}</small></button>`).join('')
    + (l.length > 150 ? '<p class="durum" style="padding:0 14px">İlk 150 soru gösteriliyor. Daraltmak için ara ya da süzgeç seç.</p>' : '')
    || '<p class="durum" style="padding:14px">Bu aramaya uyan soru yok.</p>';
  $('liste').scrollTop = 0;
}

/* Soru seçilince ya da yazılmaya başlanınca hızlı model önceden yüklenir; "Çöz" denince yükleme beklenmez. */
let isinma = 0;
function isit() {
  if (mesgul || foto || $('yontem').value !== 'akilli' || Date.now() - isinma < 60000) return;
  isinma = Date.now(); api('/v3/warm', {}).catch(() => { isinma = 0; });
}

/* Geçmiş: yalnız bu tarayıcıda saklanır */
const DEPO = 'bmu-gecmis-v3';
function gecmis() { try { return JSON.parse(localStorage.getItem(DEPO)) || []; } catch { return []; } }
function gecmiseEkle(kayit) {
  const l = [kayit, ...gecmis().filter((k) => k.metin !== kayit.metin || k.tur !== kayit.tur)].slice(0, 8);
  try { localStorage.setItem(DEPO, JSON.stringify(l)); } catch { /* depolama kapalı ya da dolu: geçmiş tutulmaz */ }
}
function anaEkran() {
  const l = ORNEKLER.map((o) => ({ ...o, q: o.id && sorular.find((q) => q.id === o.id) })).filter((o) => o.metin || o.q).slice(0, 3), g = gecmis();
  $('cikti').innerHTML = (secili ? '' : `<div class="ornekler">${l.map((o, i) => `<button type="button" data-o="${i}">${o.q?.foto ? `<img src="${fotoAdres(o.q)}" alt="">` : `<span>${bicim(o.metin || o.q.text)}</span>`}<small>${esc(o.not)}</small></button>`).join('')}</div>`)
    + (g.length ? `<section class="gecmis"><div class="satir"><h2>Son çözülenler</h2><button type="button" class="hafif" id="gecmisSil">Temizle</button></div><ul>${g.map((k, i) => `<li><button type="button" data-g="${i}"><span>${bicim(k.metin)}</span><span>${k.cevap == null ? 'Karar yok' : bicim(k.cevap)}</span></button></li>`).join('')}</ul></section>` : '');
  $('cikti').querySelectorAll('[data-o]').forEach((b) => { b.onclick = () => {
    const o = l[b.dataset.o];
    sec(o.q || null);
    if (o.metin) { $('soru').value = o.metin; boyutla(); isit(); }
    $('cozBtn').focus(); scrollTo(0, 0);
  }; });
  $('cikti').querySelectorAll('[data-g]').forEach((b) => { b.onclick = () => {
    const k = g[b.dataset.g];
    sec(k.id ? sorular.find((q) => q.id === k.id && q.dataset_id === k.kume) || null : null);
    if (!secili) { $('soru').value = k.metin; $('anahtar').value = k.anahtar || ''; }
    $('yontem').value = k.tur; yontemAyarla();
    cozumEkrani();
    if (k.tur === 'akilli') akilliGoster(k.sonuc, null); else karsilastirmaGoster(k.sonuc.denemeler, k.sonuc.grup, null, k.sonuc.akilli);
  }; });
  if ($('gecmisSil')) $('gecmisSil').onclick = () => { localStorage.removeItem(DEPO); anaEkran(); };
}

/* ---------- Çözme ---------- */
const KILIT = ['cozBtn', 'fotoYukle', 'fotoSil', 'havuzAc', 'rastgele', 'temizle', 'yontem', 'ezber', 'anahtar', 'onceki', 'sonraki'];
function cozumEkrani() { $('temizle').hidden = false; document.body.classList.add('cozumde'); boyutla(); scrollTo(0, 0); }
async function calistir(is) {
  if (mesgul) return;
  if (!foto && $('soru').value.trim().length < 3) { $('soru').focus(); return; }
  mesgul = true;
  const eski = KILIT.map((id) => $(id).disabled);
  KILIT.forEach((id) => { $(id).disabled = true; }); $('soru').readOnly = true; modelleriCiz(); document.body.classList.add('bekliyor');
  cozumEkrani();
  const bas = performance.now(), gecen = () => (performance.now() - bas) / 1000;
  const sayac = setInterval(() => { const s = $('sayac'); if (s) s.textContent = Math.floor(gecen()); }, 250);
  try { await is(gecen); } catch (e) {
    akis = null;
    $('cikti').innerHTML = hataKutu('Soru çözülemedi.', e.message, 'Ollama\'nın ve veritabanının açık olduğunu kontrol edip yeniden dene.');
  } finally {
    clearInterval(sayac); mesgul = false; document.body.classList.remove('bekliyor');
    KILIT.forEach((id, i) => { $(id).disabled = eski[i]; }); $('soru').readOnly = false; modelleriCiz();
  }
}
const kayitTemel = () => ({ id: secili?.id, kume: secili?.dataset_id, metin: $('soru').value.trim(), anahtar: $('anahtar').value.trim(), at: Date.now() });

const akilliCoz = (taze = false) => calistir((gecen) => akilliIs(gecen, taze));
async function akilliIs(gecen, taze) {
    palet = RENKLER;
    beklemeKur(['1. çözüm', '2. çözüm', '3. çözüm'], 'Model soruyu üç kez, birbirinden bağımsız çözüyor.');
    const govde = secili
      ? { question_id: secili.id, dataset_id: secili.dataset_id, dataset_version: secili.dataset_version }
      : { text: $('soru').value.trim(), expected: $('anahtar').value.trim() || null };
    const r = await izleyerek('/solve_v3', { ...govde, use_cache: !taze }, (hepsi) => {
      const kanallar = hepsi.filter((k) => k.model !== 'ceviri'), ceviri = hepsi.length > kanallar.length;
      if (kanallar.length > 3 && akis.yollar.length < 4) yolEkle('Güçlü model');
      kanallar.forEach((k, i) => yolGuncelle(i, k));
      const biten = kanallar.slice(0, 3).filter((k) => k.state === 'done').length;
      asamaYaz(ceviri ? 'Cevap hazır, adımlar Türkçeye çevriliyor.' : kanallar.length > 3 ? (kanallar[3].state === 'waiting' ? 'Çözümler ayrıştı. Güçlü model yükleniyor.' : 'Çözümler ayrıştı. Güçlü model karar veriyor.')
        : biten === 3 ? 'Üç cevap karşılaştırılıyor.' : biten ? `${biten} çözüm hazır, diğerleri bekleniyor.` : kanallar.some((k) => k.tokens) ? 'Model soruyu üç kez, birbirinden bağımsız çözüyor.' : 'Model hazırlanıyor.');
    });
    r.fotodan = !!foto;
    if (foto && r.final_answer == null) return false; // metinden cevap çıkmadı, fotoğraftan denenir
    gecmiseEkle({ ...kayitTemel(), tur: 'akilli', cevap: r.final_answer, sonuc: r });
    akilliGoster(r, gecen());
    return true;
}
function puanHtml(v) {
  return !v ? '<p class="puan">Cevap anahtarı verilmedi.</p>'
    : v.status === 'correct' ? '<p class="puan iyi">✓ Cevap anahtarıyla aynı</p>'
    : v.status === 'incorrect' ? `<p class="puan kotu">✗ Anahtardaki cevap farklı: ${bicim(v.normalized_expected)}</p>`
    : '<p class="puan">Anahtarla otomatik karşılaştırılamadı.</p>';
}
/* Model bütün çözümü tek adımda verebilir: satırlara bölünür, rozet denetlenen eşitliğin satırına konur. */
function adimlarHtml(adimlar, sv) {
  const sade = (x) => String(x).replace(/\s+/g, '');
  const denetim = Object.fromEntries((sv?.steps || []).map((x) => [x.step_index, x.checks || []]));
  let sira = 0;
  const l = (adimlar || []).flatMap((s, i) => {
    const satirlar = s.split('\n').filter((x) => x.trim());
    return satirlar.map((satir) => {
      const d = (denetim[i + 1] || []).filter((c) => satirlar.length === 1 || sade(satir).includes(sade(c.lhs))), hatali = d.filter((c) => !c.is_valid);
      const rozet = !d.length ? '' : !hatali.length ? '<span class="rozet">✓ işlem doğru</span>'
        : `<span class="rozet hata">✗ işlem hatalı${hatali[0].lhs_val != null ? `: ${bicim(hatali[0].lhs)} = ${bicim(hatali[0].lhs_val)}` : ''}</span>`;
      return `<li style="--sira:${sira++}">${bicim(satir.replace(/^\s*(\d+[.)]|adım\s*\d+\s*[:.])\s+/i, ''))}${rozet}</li>`;
    });
  }).join('');
  return l ? `<ol>${l}</ol>` : '<p class="durum">Model adım vermedi.</p>';
}
/* Kararın hangi yolla verildiğini ve o yolun testte ölçülen başarısını söyler. */
function akilliOzet(r) {
  const [dogru, toplam] = (r.fotodan ? FOTO_BASARISI : YOL_BASARISI)[r.escalated ? 'guclu' : 'oybirligi'];
  const kesin = r.final_answer != null && (!r.escalated || r.stage2?.final_answer != null);
  const olcum = `${r.fotodan ? '2025 ve 2026 YKS sorularında' : 'MEB testinde'} bu yolla verilen ${toplam} cevabın ${dogru} tanesi doğruydu.`;
  const yol = !kesin ? 'Güçlü model de cevap veremedi. Bu sonucu elle kontrol et.' : r.escalated ? `Zor soru: hızlı çözümler anlaşamadı, güçlü model çözdü. ${olcum}` : `Üç bağımsız çözüm aynı cevabı verdi. ${olcum}`;
  if (r.verification?.status === 'correct') return ['', '✓ Doğru cevap', `Cevap anahtarıyla aynı. ${yol}`];
  if (r.verification?.status === 'incorrect') return ['dusuk', '✗ Yanlış cevap', yol];
  return !kesin ? ['dusuk', 'Kesin cevap yok', yol] : ['', r.escalated ? 'Güçlü model çözdü' : 'Üç çözüm anlaştı', yol];
}
function akilliGoster(r, sure) {
  palet = RENKLER;
  const uyar = (a) => a.final_answer != null && (r.confidence === 'yüksek' || a.final_answer === r.final_answer);
  const denemeler = [...r.stage1].sort((a, b) => a.seed - b.seed), yollar = [], satirlar = [];
  const ekle = (a, i, kim) => {
    yollar.push({ renk: RENKLER[i], farkli: !uyar(a) });
    satirlar.push(yolSatir(i, `${kim} <span>${sn(a.elapsed_s)}</span>${hangi(a.model)}`, cevapSatiri(a.final_answer), uyar(a) ? '' : 'farkli'));
  };
  for (let i = 0; i < Math.max(3, denemeler.length); i++) {
    if (denemeler[i]) ekle(denemeler[i], i, `${i + 1}. çözüm`);
    else { yollar.push({ renk: RENKLER[i], bos: true }); satirlar.push(yolSatir(i, `${i + 1}. çözüm`, metinCevap('Beklenmedi, cevaplar ayrışmıştı'), 'farkli bos')); }
  }
  if (r.stage2) ekle(r.stage2, 3, 'Güçlü model');
  akis = { yollar, bitti: performance.now() };
  const [sinif, baslik, neden] = akilliOzet(r);
  $('cikti').innerHTML = akisHtml(satirlar.join(''), buyukCevap(r.final_answer ?? 'Cevap yok') + sikDegeri(r.choice_value))
    + `<div class="alt-izgara"><section class="kart ozet"><div class="guven ${sinif}">${baslik}</div><p>${neden}</p>${r.verification?.status === 'correct' ? '' : puanHtml(r.verification)}
        <p class="durum">${sure == null || r.cache_hit ? 'Bu soru daha önce çözüldü; kayıtlı sonuç gösteriliyor.' : `Toplam süre ${sn(sure)}`}</p>
        <button type="button" class="hafif" id="yeniden">Baştan çöz</button></section>
      <section class="kart adimlar"><h2>Çözüm adımları</h2>${adimlarHtml(r.steps, r.step_verification)}${r.steps_translated ? '<p class="durum">Model İngilizce çözdü; adımlar Türkçeye çevrildi.</p>' : ''}</section></div>`;
  $('yeniden').onclick = () => akilliCoz(true);
  matematik($('cikti'));
}

/* ---------- Fotoğraflı soru ---------- */
const FOTO_KENAR = 1600;
function fotoKaldir() {
  foto = null; $('foto').hidden = true; $('foto').parentElement.classList.remove('fotolu'); $('foto').classList.remove('buyuk', 'okunuyor'); $('fotoResim').removeAttribute('src');
  $('yontem').hidden = false; yontemAyarla(); $('soru').placeholder = 'Matematik sorusunu buraya yaz';
}
/* Büyük fotoğraf tarayıcıda küçültülür; resim yalnız bu bilgisayardaki sunucuya gider. */
async function fotoHazirla(dosya) {
  const b = await createImageBitmap(dosya), o = Math.min(1, FOTO_KENAR / Math.max(b.width, b.height)), c = document.createElement('canvas');
  c.width = Math.round(b.width * o); c.height = Math.round(b.height * o);
  const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height); g.drawImage(b, 0, 0, c.width, c.height);
  return c.toDataURL('image/jpeg', .92);
}
async function fotoSec(q) {
  const istek = fotoIstek = {};
  let dosya;
  try { const c = await fetch(fotoAdres(q)); if (!c.ok) throw 0; dosya = await c.blob(); } catch { dosya = null; }
  if (fotoIstek !== istek) return; // bu arada başka soru seçildi
  if (!dosya) { sec(null); $('cikti').innerHTML = hataKutu('Bu sorunun görseli açılamadı.', 'Başka bir soru seç.'); return; }
  return fotoAl(dosya, q);
}
let fotoIstek = null;
async function fotoAl(dosya, soru = null) {
  if (!dosya || mesgul) return;
  let veri;
  try { veri = await fotoHazirla(dosya); } catch { sec(null); $('cikti').innerHTML = hataKutu('Bu dosya fotoğraf olarak açılamadı.', 'JPG veya PNG biçiminde bir fotoğraf yükle.'); return; }
  sec(null);
  const f = foto = { veri, okunan: '', sekilli: true, soru };
  if (soru) { // havuzdan: cevap anahtarı kayıtlı, yalnız sonucu işaretlemek için kullanılır
    $('kunyeSatir').hidden = false; $('kunye').textContent = fotoAd(soru); $('anahtarKutu').hidden = true; $('anahtar').value = soru.answer; gezCiz(soru);
  }
  $('fotoResim').src = veri; $('foto').hidden = false; $('foto').parentElement.classList.add('fotolu'); $('foto').classList.add('okunuyor'); $('temizle').hidden = false; $('yontem').hidden = true; $('ayar').hidden = true;
  $('soru').placeholder = 'Soru metni okunuyor'; $('cikti').innerHTML = '';
  $('fotoDurum').textContent = 'Fotoğraf okunuyor. Beklemeden de çözdürebilirsin.';
  // Önceki/Sonraki ile hızla geçilen sorular modele gönderilmez.
  f.okuma = new Promise((r) => setTimeout(r, soru ? 800 : 0)).then(() => foto === f && fotoOku(f));
}
async function fotoOku(f) {
  try {
    const r = await api('/photo/read', { image: f.veri });
    if (foto !== f) return;
    f.okunan = r.text; f.sekilli = r.has_figure;
    if (!$('soru').value.trim()) { $('soru').value = r.text; boyutla(); }
    $('fotoDurum').textContent = `${r.has_figure ? 'Model çözerken şekle doğrudan fotoğraftan bakar.' : 'Şekil yok, soru okunan metinden çözülür.'} Okunan metinde yanlış varsa düzelt. Okuyan model: ${r.model}.`;
  } catch (e) {
    if (foto === f) $('fotoDurum').textContent = `${e.message} Yine de çözdürebilirsin, model fotoğrafa kendisi bakar.`;
  } finally { f.okuma = null; if (foto === f) { $('foto').classList.remove('okunuyor'); $('soru').placeholder = 'İstersen soruyu buraya yaz'; } }
}
function fotoCoz() {
  return calistir(async (gecen) => {
    const f = foto; palet = RENKLER;
    beklemeKur(['1. çözüm', '2. çözüm'], f.okuma ? 'Önce fotoğraf okunuyor.' : 'Görsel model hazırlanıyor.');
    await f.okuma;
    const metin = $('soru').value.trim();
    if (!f.sekilli && metin) {
      if (await akilliIs(gecen, false)) return;
      beklemeKur(['1. çözüm', '2. çözüm'], 'Metinden cevap çıkmadı, model fotoğrafa bakıyor.');
    }
    const r = await izleyerek('/photo/solve', { image: f.veri, text: metin && metin !== f.okunan.trim() ? metin : null, read_text: f.okunan || null, expected: $('anahtar').value.trim() || null }, (hepsi) => {
      const kanallar = hepsi.filter((k) => k.model !== 'ceviri');
      while (akis.yollar.length < kanallar.length) yolEkle(`${akis.yollar.length + 1}. çözüm`);
      kanallar.forEach((k, i) => yolGuncelle(i, k));
      const biten = kanallar.slice(0, 2).filter((k) => k.state === 'done').length;
      asamaYaz(kanallar.length > 2 ? 'İki çözüm ayrıştı. Yeni çözümlerle oylanacak.' : biten === 2 ? 'İki cevap karşılaştırılıyor.' : biten ? 'Bir çözüm hazır, diğeri bekleniyor.'
        : kanallar.some((k) => k.tokens) ? 'Model fotoğrafa bakarak soruyu iki kez, birbirinden bağımsız çözüyor.' : 'Görsel model hazırlanıyor.');
    });
    fotoGoster(r, gecen());
  });
}
function fotoOzet(r) {
  const o = FOTO_BASARISI[r.level], olcum = o ? ` 2025 ve 2026 YKS'nin şekilli sorularında bu durumda ${o[1]} cevabın ${o[0]} tanesi doğruydu.` : '';
  const yol = r.answer == null ? 'Model bu soruda geçerli bir cevap veremedi. Fotoğrafı daha yakından ve düz çekip yeniden dene.'
    : r.level === 'anlaştı' ? `İki bağımsız çözüm aynı cevabı verdi.${olcum}` : r.level === 'çoğunluk' ? `İlk iki çözüm ayrıştı; ${r.attempts.length} çözümden ${r.votes} tanesi bu cevapta birleşti. Elle kontrol et.${olcum}` : `Çözümler ayrıştı, bu cevap yalnız bir çözüme dayanıyor. Elle kontrol et.${olcum}`;
  if (r.correct === true) return ['', '✓ Doğru cevap', `Cevap anahtarıyla aynı. ${yol}`];
  if (r.correct === false) return ['dusuk', '✗ Yanlış cevap', yol];
  return r.answer == null ? ['dusuk', 'Cevap bulunamadı', yol] : r.level === 'anlaştı' ? ['', 'İki çözüm anlaştı', yol] : r.level === 'çoğunluk' ? ['orta', 'Çoğunluk kararı', yol] : ['orta', 'Çözümler ayrıştı', yol];
}
function fotoGoster(r, sure) {
  const deger = (a) => a.choice || a.result, ayni = (a) => deger(a) != null && (deger(a) === r.answer || (!a.choice && r.votes === r.attempts.length));
  akis = { yollar: r.attempts.map((a, i) => ({ renk: RENKLER[i], farkli: !ayni(a) })), bitti: performance.now() };
  const satirlar = r.attempts.map((a, i) => yolSatir(i, `${i + 1}. çözüm <span>${sn(a.elapsed_s)}</span>${hangi(a.model)}`, cevapSatiri(deger(a)), ayni(a) ? '' : 'farkli')).join('');
  const [sinif, baslik, neden] = fotoOzet(r);
  $('cikti').innerHTML = akisHtml(satirlar, buyukCevap(r.answer ?? 'Cevap yok') + sikDegeri(r.choice && r.result))
    + `<div class="alt-izgara"><section class="kart ozet"><div class="guven ${sinif}">${baslik}</div><p>${neden}</p><p class="durum">Toplam süre ${sn(sure)}</p><button type="button" class="hafif" id="yeniden">Baştan çöz</button></section>
      <section class="kart adimlar"><h2>Çözüm adımları</h2>${adimlarHtml(r.steps, null)}</section></div>`;
  $('yeniden').onclick = fotoCoz;
  matematik($('cikti'));
}

/* ---------- Model karşılaştırma ---------- */
function modelleriCiz() {
  $('modeller').innerHTML = modelListesi.map((m) => `<button type="button" class="model" aria-pressed="${secilenModeller.has(m)}" ${mesgul ? 'disabled' : ''} data-m="${esc(m)}">${esc(m)}</button>`).join('') || '<span class="durum">Kurulu model bulunamadı.</span>';
}
const karar = (a) => a.provider.status !== 'success' ? [a.provider.error_code === 'output_truncated' ? 'Cevap yarım kaldı' : a.provider.status === 'invalid_response' ? 'Bozuk yanıt' : a.provider.status === 'timeout' ? 'Zaman aşımı' : 'Model hatası', 'uyari', a.provider.error_code || a.provider.status]
  : !a.verification ? ['Anahtar yok', 'soluk', 'Yalnız adımlar denetlendi'] : [DURUMLAR[a.verification.status]?.[0] || a.verification.status, DURUMLAR[a.verification.status]?.[2] || '', NEDENLER[a.verification.reason] || a.verification.reason];
/* Oy ağırlığı: her hatalı adım yarıya indirir, doğrulanmış adım 1,2 ile çarpar (docs/CONSENSUS.md) */
function agirlik(a) {
  const sv = a.step_verification;
  if (!sv) return 1;
  if (sv.has_calculation_error) return Math.max(.05, .5 ** (sv.steps.filter((s) => s.status === 'calculation_error' || s.status === 'inequality_error').length || 1));
  return sv.verified_steps > 0 ? 1.2 : 1;
}
const KIYAS_PALETI = ['--c1', '--c2', '--c3', '--c5', '--c6'];
const AKILLI = 'Akıllı Çözücü';
function karsilastir() {
  const modeller = modelListesi.filter((m) => secilenModeller.has(m));
  if (!modeller.length) { $('modeller').querySelector('button')?.focus(); return; }
  return calistir(async (gecen) => {
    isinma = 0;
    const denemeler = [], n = modeller.length;
    palet = [...KIYAS_PALETI.slice(0, n), '--c4'];
    beklemeKur([...modeller, AKILLI], 'Önce küçük modeller tek başına çözüyor.');
    for (let i = 0; i < n; i++) {
      const ortak = { provider: 'ollama', model_id: modeller[i], settings: { timeout_seconds: 150, max_output_tokens: +$('token').value }, enable_reflection: $('duzelt').checked };
      /* İkinci kanal açıldıysa model, bulunan işlem hatasını düzeltiyordur. */
      const guncelle = (kanallar) => { const k = kanallar.at(-1); if (k) yolGuncelle(i, k); asamaYaz(kanallar.length > 1 ? `${modeller[i]} hatalı adımını düzeltiyor.` : k?.tokens ? `${modeller[i]} tek başına çözüyor.` : `${modeller[i]} yükleniyor.`); };
      const a = await (secili
        ? izleyerek('/solve', { ...ortak, question_id: secili.id, dataset_id: secili.dataset_id, dataset_version: secili.dataset_version }, guncelle)
        : izleyerek('/solve_custom', { ...ortak, text: $('soru').value.trim(), expected: $('anahtar').value.trim() || null }, guncelle));
      denemeler.push(a);
      const y = akis.yollar[i];
      yolGuncelle(i, { state: 'done', tokens: y.token || 0, text: y.metin || '', chars: y.uzun || 0, answer: a.provider.solution?.final_answer });
    }
    const akilli = await izleyerek('/solve_v3', secili
      ? { question_id: secili.id, dataset_id: secili.dataset_id, dataset_version: secili.dataset_version, use_cache: true }
      : { text: $('soru').value.trim(), expected: $('anahtar').value.trim() || null, use_cache: true }, (hepsi) => {
      const kanallar = hepsi.filter((k) => k.model !== 'ceviri'), ceviri = hepsi.length > kanallar.length;
      if (!kanallar.length) return;
      const guclu = kanallar[3], k = guclu || kanallar[0], y = akis.yollar[n], toplam = kanallar.reduce((t, x) => t + x.tokens, 0);
      if (guclu && !y.gecti) { y.gecti = true; y.yazilan = undefined; }
      yolGuncelle(n, { ...k, tokens: toplam, state: !toplam ? 'waiting' : k.state === 'done' ? 'writing' : k.state });
      asamaYaz(ceviri ? 'Cevap hazır, adımlar Türkçeye çevriliyor.' : guclu ? (guclu.tokens ? `${AKILLI}: güçlü model karar veriyor.` : `${AKILLI}: güçlü model yükleniyor.`) : toplam ? `${AKILLI} üç bağımsız çözüm üretiyor.` : `${AKILLI} hazırlanıyor.`);
    });
    const beklenen = [akilli, ...denemeler].find((a) => a.verification)?.verification.normalized_expected || $('anahtar').value.trim() || null;
    const grup = await api('/group', { answers: [...denemeler.map((a) => a.provider.solution?.final_answer ?? null), akilli.final_answer], expected: beklenen });
    karsilastirmaGoster(denemeler, grup, gecen(), akilli);
    gecmiseEkle({ ...kayitTemel(), tur: 'karsilastir', cevap: akilli.final_answer, sonuc: { denemeler, grup, akilli } });
  });
}
function karsilastirmaGoster(tekler, grup, sure, akilli) {
  const n = tekler.length;
  palet = [...KIYAS_PALETI.slice(0, n), '--c4'];
  const hepsi = [...tekler, { provider: { model_id: AKILLI, status: 'success', elapsed_ms: akilli.elapsed_s * 1000, solution: akilli.final_answer == null ? null : { restatement: akilli.restatement, steps: akilli.steps, final_answer: akilli.final_answer } }, verification: akilli.verification, step_verification: akilli.step_verification }];
  const cevap = (i) => hepsi[i].provider.solution?.final_answer ?? null;
  const uyar = (i) => i === n ? cevap(n) != null : cevap(i) != null && (grup.labels[n] != null ? grup.labels[i] === grup.labels[n] : cevap(i) === cevap(n));
  akis = { yollar: hepsi.map((_, i) => ({ renk: palet[i], farkli: !uyar(i) })), bitti: performance.now() };
  /* Küçük modellerin kendi oylaması; Akıllı Çözücü'nün cevabı oya katılmaz. */
  const oy = {};
  tekler.forEach((a, i) => { const l = grup.labels[i]; if (l != null) { oy[l] ??= { l, n: 0, w: 0 }; oy[l].n++; oy[l].w += agirlik(a); } });
  const sirali = Object.values(oy).sort((a, b) => b.w - a.w), toplam = sirali.reduce((t, o) => t + o.w, 0);
  const esit = sirali.length > 1 && Math.abs(sirali[0].w - sirali[1].w) < 1e-6;
  const oyCevap = !sirali.length ? 'geçerli cevap yok' : esit ? 'eşit, karar çıkmadı' : bicim(grup.clusters[sirali[0].l].representative);
  const dogru = tekler.filter((a) => a.verification?.status === 'correct').length, [sinif, baslik, neden] = akilliOzet(akilli);
  const kiyas = akilli.verification ? `Tek başına çözen ${n} küçük modelden ${dogru || 'hiç'}${dogru ? ' tanesi' : 'biri'} doğru ${dogru ? 'buldu' : 'bulamadı'}.` : `${n} küçük modelden ${tekler.filter((_, i) => uyar(i)).length} tanesi aynı cevabı verdi.`;
  const adim = (a) => { const sv = a.step_verification; return !sv ? '–' : sv.has_calculation_error ? '<span class="kotu">İşlem hatası var</span>' : !sv.verified_steps ? 'Denetlenecek işlem yok' : a.verification?.status === 'incorrect' ? `${sv.verified_steps} işlem doğru, ama sonuç yanlış` : `${sv.verified_steps} işlem doğru`; };
  $('cikti').innerHTML = akisHtml(hepsi.map((a, i) => yolSatir(i, `${esc(a.provider.model_id)} <span>${sn(a.provider.elapsed_ms / 1000)}</span>`, cevapSatiri(a.provider.solution?.final_answer), `${uyar(i) ? '' : 'farkli'} ${i === n ? 'asil' : ''}`)).join(''), buyukCevap(akilli.final_answer ?? 'Cevap yok'))
    + `<div class="alt-izgara"><section class="kart ozet"><div class="guven ${sinif}">${baslik}</div><p>${neden}</p>${akilli.verification?.status === 'correct' ? '' : puanHtml(akilli.verification)}
        <p class="puan">${kiyas}</p>
        ${n > 1 ? `<details class="dusunce"><summary>Küçük modellerin oylaması: ${oyCevap}</summary><div class="oylar">${sirali.map((o, i) => `<div class="oy ${!i && !esit ? 'ilk' : ''}"><div><strong>${bicim(grup.clusters[o.l].representative)}</strong><span>${o.n} oy, ağırlık ${sayi(o.w, 2)}</span></div><i style="width:${100 * o.w / toplam}%"></i></div>`).join('')}</div></details>` : ''}
        <p class="durum" style="margin-top:16px">${sure == null ? 'Kayıtlı sonuç gösteriliyor.' : `Toplam süre ${sn(sure)}`}</p>
        <button type="button" class="hafif" id="yeniden">Baştan çöz</button></section>
      <section class="kart adimlar"><h2>Kim ne buldu?</h2><div class="kaydir"><table><thead><tr><th>Çözen</th><th class="sol">Cevap</th><th class="sol">Sonuç</th><th class="sol">Ara adımlar</th></tr></thead><tbody id="modelSatir">${[n, ...tekler.keys()].map((i) => {
        const a = hepsi[i], [d, s] = karar(a);
        return `<tr class="tik" data-i="${i}"><td><button type="button" class="dugme-metin">${i === n ? `<strong>${AKILLI}</strong>` : esc(a.provider.model_id)}</button></td><td class="sol">${a.provider.solution ? bicim(a.provider.solution.final_answer) : '–'}</td><td class="sol ${s}">${d}</td><td class="sol">${adim(a)}</td></tr>`;
      }).join('')}</tbody></table></div><div class="secili-cozum" id="seciliCozum"></div></section></div>`;
  const goster = (i) => {
    $('modelSatir').querySelectorAll('tr').forEach((t) => t.setAttribute('aria-selected', t.dataset.i === String(i)));
    $('seciliCozum').innerHTML = `<h2>${esc(hepsi[i].provider.model_id)} nasıl çözdü?</h2>${cozumDetay(hepsi[i])}`; matematik($('seciliCozum'));
  };
  $('modelSatir').onclick = (e) => { const t = e.target.closest('tr'); if (t) goster(+t.dataset.i); };
  goster(n);
  $('yeniden').onclick = () => karsilastir();
}
function cozumDetay(a) {
  const s = a.provider.solution, r = a.reflection;
  return `${s?.restatement ? `<p class="anlatim">${bicim(s.restatement)}</p>` : ''}
    ${r?.triggered ? `<div class="duzeltme"><strong>${r.fixed_final_answer || r.fixed_step_error ? 'Model hatasını düzeltti' : 'Düzeltme denendi, sonuç değişmedi'}</strong><br>İlk cevap ${bicim(r.original_answer ?? '–')}, düzeltme sonrası ${bicim(r.corrected_answer ?? '–')} (${sn(r.elapsed_ms / 1000)})</div>` : ''}
    ${s ? adimlarHtml(s.steps, a.step_verification) : `<pre class="ham">${esc(a.provider.raw_response || 'Model yanıt vermedi.')}</pre>`}
    ${a.provider.thinking ? `<details class="dusunce"><summary>Modelin düşünme metni</summary><pre class="ham">${esc(a.provider.thinking)}</pre></details>` : ''}`;
}
function ezberTesti() {
  const model = modelListesi.find((m) => secilenModeller.has(m));
  if (!model) { $('modeller').querySelector('button')?.focus(); return; }
  return calistir(async (gecen) => {
    palet = RENKLER;
    beklemeKur(['Özgün soru', 'Sayıları değişmiş soru'], `${esc(model)} iki soruyu da çözüyor.`);
    const r = await izleyerek(`/questions/${secili.id}/perturb-solve`, { dataset_id: secili.dataset_id, dataset_version: secili.dataset_version, provider: 'ollama', model_id: model, delta: 2, settings: { timeout_seconds: 150, max_output_tokens: +$('token').value } }, (kanallar) => kanallar.forEach((k, i) => yolGuncelle(i, k)));
    akis = null;
    const baslik = { robust_reasoning: ['', 'Ezber belirtisi yok', 'Model, sayılar değişince de doğru sonucu buldu.'], memorization_detected: ['dusuk', 'Ezber belirtisi var', 'Model özgün soruyu bildi, sayılar değişince bilemedi. Tek deneme kesin kanıt sayılmaz.'], failed_both: ['orta', 'İki soruyu da çözemedi', 'Ezber hakkında bir şey söylenemez.'], perturbed_only: ['orta', 'Yalnız değişen soruyu çözdü', 'Model özgün soruda takıldı, sayıları değişmiş olanı çözdü.'] }[r.verdict] || ['orta', 'Sonuç belirsiz'];
    const taraf = (ad, metin, anahtar, cevap, dogru) => `<section class="kart"><h2>${ad}</h2><p style="color:inherit;margin:10px 0 0">${bicim(metin)}</p><dl class="uclu"><div><dt>Model</dt><dd class="${dogru ? 'iyi' : 'kotu'}">${dogru ? '✓' : '✗'} ${bicim(cevap ?? '–')}</dd></div><div><dt>Doğru cevap</dt><dd>${bicim(anahtar)}</dd></div></dl></section>`;
    $('cikti').innerHTML = `<div class="baslik" style="padding-bottom:20px"><div class="guven ${baslik[0]}" style="font-size:30px">${baslik[1]}</div><p>${baslik[2] || ''}</p></div>
      <div class="iki">${taraf('Özgün soru', r.original_text, r.original_expected, r.original_answer, r.original_correct)}${taraf('Sayıları değişmiş soru', r.perturbed_text, r.perturbed_expected, r.perturbed_answer, r.perturbed_correct)}</div><p class="durum">${esc(model)}, toplam ${sn(gecen())}. Yeni sorunun cevabını kod hesapladı.</p>`;
    matematik($('cikti'));
  });
}

/* ---------- Deneyler ---------- */
let deneyler = null, deney = null, denemeSiniri = 50;
const suzgec = { model: '', konu: '', durum: '', ara: '' };
async function deneyleriYukle() {
  $('deneyIcerik').innerHTML = '<p class="durum">Deneyler yükleniyor…</p>';
  /* v2 veritabanından, diğer deneyler depodaki kayıtlardan (scripts/build_web_archive.py) gelir. */
  const [veritabani, dosya] = await Promise.allSettled([api('/experiments'), api('arsiv/liste.json')]);
  const [ilk = [], ...kalan] = dosya.value || [];
  deneyler = [ilk, ...[...kalan, ...(veritabani.value || [])].sort((x, y) => new Date(y.created_at) - new Date(x.created_at))].flat();
  if (!deneyler.length && veritabani.reason) { deneyler = null; $('deneyIcerik').innerHTML = hataKutu('Deneyler alınamadı.', veritabani.reason.message, 'Veritabanının açık olduğunu kontrol edip Yenile\'ye bas.'); return; }
  $('sahteKutu').hidden = !deneyler.some((d) => d.is_mock);
  deneyListesi();
}
function deneyListesi() {
  const l = deneyler.filter((d) => !d.is_mock || $('sahte').checked);
  if (!l.length) { $('deneySec').innerHTML = '<option>Deney yok</option>'; $('deneyIcerik').innerHTML = '<p class="durum">Kayıtlı deney yok. prompt.md dosyasındaki 2.7 adımı v2 deneyini içe aktarır.</p>'; return; }
  $('deneySec').innerHTML = l.map((d) => `<option value="${esc(d.id)}">${new Date(d.created_at).toLocaleDateString('tr', { day: 'numeric', month: 'long', year: 'numeric' })}: ${esc(d.ad || KUMELER[d.dataset_id] || d.dataset_id)}, ${(d.models || []).length > 1 ? `${d.models.length} model, ` : ''}${binlik(d.question_count)} soru${d.repeats > 1 ? ` × ${d.repeats}` : ''}${d.is_mock ? ' (sahte model)' : ''}</option>`).join('');
  if (deney && l.some((d) => d.id === deney.id)) $('deneySec').value = deney.id;
  deneyAc($('deneySec').value);
}
async function deneyAc(id) {
  deney = { id };
  $('deneyIcerik').innerHTML = '<p class="durum">Özet ve güven aralıkları hesaplanıyor…</p>';
  try {
    const bilgi = deneyler.find((d) => d.id === id);
    const [ozet, denemeler, analiz] = bilgi?.arsiv ? await api(`arsiv/${id}.json`).then((v) => [v.ozet, v.denemeler, v.analiz]) : await Promise.all([api(`/experiments/${id}/summary`), api(`/experiments/${id}/attempts`), api(`/experiments/${id}/analysis`).catch(() => null)]);
    if (deney.id !== id) return;
    deney = { id, ozet, denemeler, analiz, bilgi };
    Object.assign(suzgec, { model: '', konu: '', durum: '', ara: '' }); denemeSiniri = 50;
    deneyCiz();
  } catch (e) { if (deney.id === id) $('deneyIcerik').innerHTML = hataKutu('Deney açılamadı.', e.message); }
}
function deneyCiz() {
  const { ozet, analiz, bilgi } = deney, a = ozet.configuration?.settings || {};
  const modeller = [...(ozet.models || [])].sort((x, y) => (y.accuracy || 0) - (x.accuracy || 0));
  if (!modeller.length) { $('deneyIcerik').innerHTML = '<p class="durum">Bu deneyde tamamlanmış deneme yok.</p>'; return; }
  const tekSefer = (ozet.configuration?.repeats || 1) === 1;
  const ga = Object.fromEntries((analiz?.models || []).map((m) => [m.model_id, m]));
  const varOlan = Object.keys(DURUMLAR).filter((d) => modeller.some((m) => m.outcomes[d]));
  const gruplar = (alan, adlar) => [...new Set(modeller.flatMap((m) => Object.keys(m[alan] || {})))].sort((x, y) => (modeller[0][alan][y]?.accuracy || 0) - (modeller[0][alan][x]?.accuracy || 0)).map((k) => `<tr><td>${esc(adlar[k] || k)}</td>${modeller.map((m) => {
    const v = m[alan][k]; if (!v) return '<td></td>';
    const renkli = `style="background:color-mix(in srgb, var(--c1) ${Math.round(v.accuracy * 90)}%, var(--kart2))"`;
    return `<td><button type="button" ${renkli} data-model="${esc(m.model_id)}" data-alan="${alan}" data-k="${esc(k)}" title="${v.correct}/${v.attempts} doğru">${Math.round(v.accuracy * 100)}</button></td>`;
  }).join('')}</tr>`).join('');
  $('deneyIcerik').innerHTML = `
    ${ozet.planned_attempts && ozet.completed_attempts < ozet.planned_attempts ? `<p class="durum uyari">Deney tamamlanmamış: ${binlik(ozet.completed_attempts)} / ${binlik(ozet.planned_attempts)} deneme.</p>` : ''}
    ${bilgi?.is_mock ? '<p class="durum uyari">Bu deney sahte modelle çalıştı; başarı ölçümü sayılmaz.</p>' : ''}
    ${bilgi?.reverified_from ? `<p class="durum">Bu kayıt, ${esc(bilgi.reverified_from)} deneyinin yeniden doğrulanmış hâlidir.</p>` : ''}
    <section class="kart"><div class="kart-ust"><div><h2>Modellerin doğruluğu</h2><p>${binlik(ozet.completed_attempts)} deneme. Çizgi %95 güven aralığını gösterir.${a.temperature == null ? '' : ` Sıcaklık ${esc(a.temperature)}, en çok ${esc(a.max_output_tokens ?? '–')} token.`}</p></div></div>
      <div class="kaydir"><table><thead><tr><th>Model</th><th class="sol">Doğruluk</th><th></th><th>Güven aralığı</th><th>Geçerli cevaplarda</th><th>Ortanca süre</th><th>En yavaş %5</th></tr></thead><tbody>${modeller.map((m) => {
        const g = ga[m.model_id]?.accuracy;
        return `<tr class="tik" data-model="${esc(m.model_id)}"><td><button type="button" class="dugme-metin">${esc(m.model_id)}</button></td><td class="sol"><div class="aralik"><i style="width:${m.accuracy * 100}%"></i>${g ? `<b style="left:${g.low * 100}%;width:${(g.high - g.low) * 100}%"></b>` : ''}</div></td><td><strong>${oran(m.accuracy)}</strong></td><td>${g ? `${sayi(g.low * 100)}–${sayi(g.high * 100)}` : '–'}</td><td>${oran(m.accuracy_valid_only)}</td><td>${sn(m.median_ms / 1000)}</td><td>${sn(m.p95_ms / 1000)}</td></tr>`;
      }).join('')}</tbody></table></div></section>
    <div class="iki" style="margin-top:14px">
      <section class="kart"><h2>Denemeler nasıl sonuçlandı?</h2><p>Bozuk yanıt ve zaman aşımı yanlış cevaptan ayrı sayılır.</p>${modeller.map((m) => `<div class="cubuk" style="grid-template-columns:120px 1fr;color:inherit"><span>${esc(m.model_id)}</span><div class="dagilim">${varOlan.map((d) => `<i title="${DURUMLAR[d][0]}: ${binlik(m.outcomes[d] || 0)}" style="border-radius:0;min-width:0;width:${100 * (m.outcomes[d] || 0) / m.attempts}%;background:${DURUMLAR[d][1]}"></i>`).join('')}</div></div>`).join('')}<div class="gosterge">${varOlan.map((d) => `<span><i style="background:${DURUMLAR[d][1]}"></i>${DURUMLAR[d][0]}</span>`).join('')}</div></section>
      ${tekSefer ? '' : `<section class="kart"><h2>Tekrarlarda tutarlılık</h2><p>Her soru ${ozet.configuration?.repeats || 1} kez çözüldü.</p>${analiz ? `<table><thead><tr><th>Model</th><th>Hep doğru</th><th>Hiç doğru değil</th><th>Hep aynı sonuç</th></tr></thead><tbody>${modeller.map((m) => { const g = ga[m.model_id]; return g ? `<tr><td>${esc(m.model_id)}</td><td>${g.all_correct_questions}</td><td>${g.none_correct_questions}</td><td>${g.consistent_questions}</td></tr>` : ''; }).join('')}</tbody></table>` : '<p>Bu deney için hesaplanamadı.</p>'}</section>`}
    </div>
    <section class="kart" id="isiHarita" style="margin-top:14px"><h2>${tekSefer ? 'Hangi sorularda daha iyi?' : 'Hangi konuda kim daha iyi?'}</h2><p>Doğru cevap yüzdesi. Bir kareye tıklayınca o denemeler aşağıda listelenir.</p><div class="kaydir"><table class="isi"><thead><tr><th></th>${modeller.map((m) => `<th>${esc(m.model_id)}</th>`).join('')}</tr></thead><tbody>${gruplar('by_topic', KONULAR)}<tr class="ara"><td>${ozet.models[0].by_difficulty.TYT ? 'Sınava göre' : 'Zorluğa göre'}</td></tr>${gruplar('by_difficulty', ZORLUKLAR)}</tbody></table></div></section>
    ${bilgi?.arsiv ? '' : `<section class="kart"><h2>Oylama işe yarıyor mu?</h2><p>Aynı soruya verilen cevaplar anahtar kullanılmadan gruplanır ve en çok oyu alan seçilir. Büyük deneyde ilk hesap birkaç dakika sürebilir.</p><div id="oylama"><button type="button" class="hafif" id="oylamaBtn">Oylamayı hesapla</button></div></section>`}
    ${analiz?.differences?.length ? `<section class="kart"><details><summary><strong>Modeller arasındaki farklar</strong> (${analiz.differences.length} ikili)</summary><div class="kaydir"><table><thead><tr><th>Karşılaştırma</th><th>Fark (puan)</th><th>%95 güven aralığı</th><th>İlki daha iyi</th><th>İkincisi daha iyi</th></tr></thead><tbody>${analiz.differences.map((d) => `<tr><td>${esc(d.model_a)} ile ${esc(d.model_b)}</td><td>${d.difference.estimate > 0 ? '+' : ''}${sayi(d.difference.estimate * 100)}</td><td>${sayi(d.difference.low * 100)} ile ${sayi(d.difference.high * 100)}</td><td>${d.a_better_questions} soru</td><td>${d.b_better_questions} soru</td></tr>`).join('')}</tbody></table></div></details></section>` : ''}
    <section class="kart" id="gezgin"><h2>Tek tek denemeler</h2><div class="satir suz"><select id="sModel" aria-label="Model">${secenek('Tüm modeller', Object.fromEntries(modeller.map((m) => [m.model_id, m.model_id])))}</select><select id="sKonu" aria-label="Konu veya zorluk">${secenek('Tüm konular', { ...Object.fromEntries([...new Set(deney.denemeler.map((x) => x.topic))].map((k) => [k, KONULAR[k] || k])), ...ZORLUKLAR })}</select><select id="sDurum" aria-label="Sonuç">${secenek('Tüm sonuçlar', Object.fromEntries(varOlan.map((d) => [d, DURUMLAR[d][0]])))}</select><input id="sAra" type="search" placeholder="Soru numarası veya cevap" aria-label="Deneme ara"></div><div class="kaydir"><table><thead><tr><th>Soru</th><th class="sol">Model</th><th class="sol">Konu</th><th class="sol">Zorluk</th><th class="sol">Cevap</th><th class="sol">Sonuç</th><th>Süre</th></tr></thead><tbody id="denemeSatir"></tbody></table></div><div class="arac"><span class="durum" id="denemeSayi"></span><button type="button" class="hafif" id="dahaFazla">Daha fazla göster</button></div></section>`;
  const suz = (yeni, kay) => { Object.assign(suzgec, yeni); denemeSiniri = 50; $('sModel').value = suzgec.model; $('sKonu').value = suzgec.konu; $('sDurum').value = suzgec.durum; denemeleriCiz(); if (kay) $('gezgin').scrollIntoView({ behavior: azHareket ? 'auto' : 'smooth' }); };
  $('deneyIcerik').querySelectorAll('tr[data-model]').forEach((t) => { t.onclick = () => suz({ model: t.dataset.model, konu: '' }, true); });
  $('isiHarita').onclick = (e) => { const b = e.target.closest('button'); if (b) suz({ model: b.dataset.model, konu: b.dataset.k }, true); };
  $('sModel').onchange = (e) => suz({ model: e.target.value }); $('sKonu').onchange = (e) => suz({ konu: e.target.value }); $('sDurum').onchange = (e) => suz({ durum: e.target.value });
  $('sAra').oninput = (e) => suz({ ara: e.target.value.trim().toLocaleLowerCase('tr') });
  $('dahaFazla').onclick = () => { denemeSiniri += 100; denemeleriCiz(); };
  $('denemeSatir').onclick = (e) => { const t = e.target.closest('tr[data-id]'); if (t) denemeAc(t.dataset.id); };
  if ($('oylamaBtn')) $('oylamaBtn').onclick = oylamaYukle;
  denemeleriCiz();
}
function denemeleriCiz() {
  const s = suzgec, l = deney.denemeler.filter((x) => (!s.model || x.model_id === s.model) && (!s.konu || x.topic === s.konu || x.difficulty === s.konu) && (!s.durum || x.outcome === s.durum) && (!s.ara || `${x.question_id} ${x.final_answer ?? ''}`.toLocaleLowerCase('tr').includes(s.ara)));
  $('denemeSatir').innerHTML = l.slice(0, denemeSiniri).map((x) => `<tr class="tik" data-id="${esc(x.attempt_id)}"><td><button type="button" class="dugme-metin">${esc(x.question_id)}</button></td><td class="sol">${esc(x.model_id)}</td><td class="sol">${esc(KONULAR[x.topic] || x.topic)}</td><td class="sol">${esc(ZORLUKLAR[x.difficulty] || x.difficulty)}</td><td class="sol">${x.final_answer == null ? '–' : bicim(x.final_answer.length > 40 ? `${x.final_answer.slice(0, 40)}…` : x.final_answer)}</td><td class="sol ${DURUMLAR[x.outcome]?.[2] || ''}">${DURUMLAR[x.outcome]?.[0] || esc(x.outcome)}</td><td>${sn(x.elapsed_ms / 1000)}</td></tr>`).join('') || '<tr><td colspan="7">Bu seçime uyan deneme yok.</td></tr>';
  $('denemeSayi').textContent = `${binlik(l.length)} denemeden ${binlik(Math.min(l.length, denemeSiniri))} tanesi gösteriliyor.`;
  $('dahaFazla').hidden = l.length <= denemeSiniri;
}
async function denemeAc(id) {
  $('ayrintiBaslik').textContent = 'Deneme'; $('ayrintiIc').innerHTML = '<p class="durum">Yükleniyor…</p>'; $('ayrintiAc').hidden = true; $('ayrinti').showModal();
  if (deney.bilgi?.arsiv) return void arsivAc(deney.denemeler.find((x) => x.attempt_id === id));
  try {
    const a = await api(`/attempts/${id}`), [d, s, neden] = karar(a);
    $('ayrintiBaslik').textContent = `${a.question.id}, ${a.provider.model_id}`;
    $('ayrintiIc').innerHTML = `<p style="font-size:19px">${bicim(a.question.text)}</p><dl class="uclu"><div><dt>Modelin cevabı</dt><dd>${bicim(a.provider.solution?.final_answer ?? '–')}</dd></div><div><dt>Doğru cevap</dt><dd>${bicim(a.verification?.normalized_expected ?? '–')}</dd></div><div><dt>Sonuç</dt><dd class="${s}">${d}</dd></div><div><dt>Süre</dt><dd>${sn(a.provider.elapsed_ms / 1000)}</dd></div></dl><p class="durum">${esc(neden)}</p><div class="adimlar">${cozumDetay(a)}</div>`;
    $('ayrintiAc').hidden = false; $('ayrintiAc').onclick = () => { $('ayrinti').close(); soruyuAc(a.question.dataset_id, a.question.id); };
    matematik($('ayrintiIc'));
  } catch (e) { $('ayrintiIc').innerHTML = hataKutu('Deneme açılamadı.', e.message); }
}
/* Dosyadan gelen deneme: ham yanıtın tamamı değil, kayıtta duran bilgiler gösterilir. */
function arsivAc(x) {
  const q = sorular.find((s) => s.id === x.question_id), [ad, , s] = DURUMLAR[x.outcome];
  $('ayrintiBaslik').textContent = `${x.question_id}, ${x.model_id}`;
  $('ayrintiIc').innerHTML = `${q?.foto ? `<img src="${fotoAdres(q)}" alt="Soru görseli" style="max-width:100%;max-height:50vh;border-radius:8px">` : q ? `<p style="font-size:19px">${bicim(q.text)}</p>` : '<p class="durum">Soru metni bu bilgisayarda yok.</p>'}<dl class="uclu"><div><dt>Modelin cevabı</dt><dd>${bicim(x.final_answer ?? '–')}</dd></div><div><dt>Doğru cevap</dt><dd>${bicim(x.beklenen ?? '–')}</dd></div><div><dt>Sonuç</dt><dd class="${s}">${ad}</dd></div><div><dt>Süre</dt><dd>${sn(x.elapsed_ms / 1000)}</dd></div></dl>${x.not ? `<p class="durum">${esc(x.not)}</p>` : ''}${x.adimlar?.length ? `<div class="adimlar">${adimlarHtml(x.adimlar)}</div>` : ''}`;
  $('ayrintiAc').hidden = !q; $('ayrintiAc').onclick = () => { $('ayrinti').close(); soruyuAc(q.dataset_id, q.id); };
  matematik($('ayrintiIc'));
}
async function oylamaYukle() {
  const id = deney.id, modeller = deney.ozet.models.map((m) => m.model_id), tekrar = deney.ozet.configuration?.repeats || 1;
  $('oylama').innerHTML = '<p class="durum">Hesaplanıyor… Bu sırada sayfayı kullanabilirsin.</p>';
  try {
    const u = `/consensus?experiment=${encodeURIComponent(id)}`;
    const [hepsi, ...tek] = await Promise.all([api(u), ...modeller.map((m) => api(`${u}&model=${encodeURIComponent(m)}`))]);
    if (deney.id !== id) return;
    const satir = (ad, oy, c) => `<tr><td>${esc(ad)}</td><td>${oy}</td><td>${oran(c.accuracy)}</td><td>${oran(c.weighted_accuracy)}</td><td>${c.by_agreement?.unanimous ? `${c.by_agreement.unanimous.correct}/${c.by_agreement.unanimous.attempts}` : '–'}</td><td>${c.outcomes.tie || 0}</td><td>${oran(c.any_correct)}</td></tr>`;
    $('oylama').innerHTML = `<div class="kaydir"><table><thead><tr><th>Oy verenler</th><th>Soru başına oy</th><th>Düz oylama</th><th>Adım ağırlıklı</th><th>Oybirliğinde doğru</th><th>Eşitlik</th><th>En az biri doğru</th></tr></thead><tbody>${modeller.map((m, i) => satir(`${m}, kendi tekrarları`, tekrar, tek[i])).join('')}${modeller.length > 1 ? satir('Bütün modeller', modeller.length * tekrar, hepsi) : ''}</tbody></table></div>`;
  } catch (e) { if (deney.id === id) $('oylama').innerHTML = hataKutu('Oylama hesaplanamadı.', e.message); }
}
function indir(icerik, ad, tur) { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([icerik], { type: tur })); a.download = ad; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); }

/* ---------- Doğrulama ---------- */
let deneZaman, deneSira = 0;
async function dogrulayiciDene() {
  const a = $('dA').value.trim(), b = $('dB').value.trim(), sira = ++deneSira;
  if (!a || !b) { $('deneSonuc').innerHTML = '<span>İki kutuyu da doldur.</span>'; return; }
  try {
    const g = await api('/group', { answers: [a], expected: b }), v = g.clusters[0]?.verification;
    if (sira !== deneSira) return;
    const [s, baslik] = v?.status === 'correct' ? ['iyi', '✓ Aynı cevap'] : v?.status === 'incorrect' ? ['kotu', '✗ Farklı cevap'] : ['uyari', 'Karar veremedi'];
    $('deneSonuc').innerHTML = `<strong class="${s}">${baslik}</strong><span>${v ? esc(NEDENLER[v.reason] || v.reason) : 'Cevap okunamadı, yanlış sayılmaz. Sayı, kesir veya kök yaz: 3/4 ya da 2*sqrt(2) gibi.'}</span>`;
  } catch (e) { if (sira === deneSira) $('deneSonuc').innerHTML = `<strong class="uyari">Denenemedi</strong><span>${esc(e.message)}</span>`; }
}

/* ---------- Sayfalar ve başlangıç ---------- */
const SAYFALAR = ['coz', 'sonuclar', 'deneyler', 'dogrulama'];
const ESKI_ADLAR = { solve: 'coz', results: 'deneyler', quality: 'dogrulama' };
function sayfaAc(ad) {
  if (document.startViewTransition && !azHareket && !$(ad).contains(document.activeElement) && $(ad).hidden) document.startViewTransition(() => sayfaDegistir(ad)); else sayfaDegistir(ad);
}
function sayfaDegistir(ad) {
  for (const s of SAYFALAR) $(s).hidden = s !== ad;
  document.querySelectorAll('nav button').forEach((b) => b.dataset.sayfa === ad ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current'));
  if (location.hash !== `#${ad}`) history.pushState(null, '', `#${ad}`);
  scrollTo(0, 0);
  if (ad === 'deneyler' && !deneyler) deneyleriYukle();
  if (ad === 'dogrulama' && !$('deneSonuc').innerHTML) dogrulayiciDene();
}
function adrestenAc() { const h = location.hash.slice(1), ad = ESKI_ADLAR[h] || h; sayfaAc(SAYFALAR.includes(ad) ? ad : 'coz'); }
const secenek = (ilk, adlar, n) => `<option value="">${ilk}</option>` + Object.keys(adlar).filter((k) => !n || n[k]).map((k) => `<option value="${esc(k)}">${esc(adlar[k])}${n ? ` (${n[k]})` : ''}</option>`).join('');
function temaAyarla(acik) { document.documentElement.dataset.tema = acik ? 'acik' : 'koyu'; $('tema').textContent = acik ? 'Koyu tema' : 'Açık tema'; }
function yontemAyarla() { const k = $('yontem').value === 'karsilastir'; $('ayar').hidden = !k; }
const coz = () => foto ? fotoCoz() : $('yontem').value === 'karsilastir' ? karsilastir() : akilliCoz();

$('noktalar').innerHTML = Array.from({ length: 294 }, (_, i) => `<i class="${i >= 287 ? 'y' : ''}" style="--n:${i}"></i>`).join('');
$('cubuklar').innerHTML = TEST.map(([ad, v, v3]) => `<div class="cubuk ${v3 ? 'v3' : ''}"><span>${ad}</span><div><i style="width:${v}%"></i></div><output>${yuzde(v)}</output></div>`).join('');
$('konuTablo').innerHTML = KONU_SONUC.map(([k, n, a, b]) => `<tr><td>${KONULAR[k]}</td><td>${n}</td><td>${yuzde(a)}</td><td><strong>${yuzde(b)}</strong></td></tr>`).join('');
$('deneOrnek').innerHTML = DENEMELER.map(([a, b], i) => `<button type="button" class="hafif" data-i="${i}">${bicim(a)} ile ${bicim(b)}</button>`).join('');
$('sansli').innerHTML = SANSLI.map((id) => `<button type="button" class="hafif" data-kume="bmu-evaluation" data-soru="${id}">${id}</button>`).join('');
$('kanitlar').innerHTML = KANITLAR.map(([k, id, anahtar, model, metin]) => `<div class="kanit"><div><button type="button" class="dugme-metin" data-kume="${k}" data-soru="${id}"><strong>${id}</strong></button><small>Anahtar ${esc(anahtar)}, modeller ${esc(model)}</small></div><p>${esc(metin)}</p></div>`).join('');

function hareketAyarla() { document.documentElement.dataset.hareket = azHareket ? 'az' : 'tam'; $('hareket').textContent = azHareket ? 'Animasyonu aç' : 'Animasyonu kapat'; }
hareketAyarla();
$('hareket').onclick = () => { azHareket = !azHareket; localStorage.setItem('bmu-hareket', azHareket ? 'az' : 'tam'); hareketAyarla(); };
addEventListener('pointermove', (e) => { fare += ((e.clientY / innerHeight - .5) * 2 - fare) * .08; });
temaAyarla(localStorage.getItem('bmu-tema') === 'acik');
$('tema').onclick = () => { const acik = document.documentElement.dataset.tema !== 'acik'; localStorage.setItem('bmu-tema', acik ? 'acik' : 'koyu'); temaAyarla(acik); };
document.querySelectorAll('nav button').forEach((b) => { b.onclick = () => sayfaAc(b.dataset.sayfa); });
addEventListener('popstate', adrestenAc);
addEventListener('resize', boyutla);
document.querySelectorAll('dialog').forEach((d) => { d.addEventListener('click', (e) => { if (e.target === d || e.target.closest('[data-kapat]')) d.close(); }); });
$('soru').addEventListener('input', () => { boyutla(); isit(); });
$('soru').addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); coz(); } });
$('cozBtn').onclick = coz;
$('fotoYukle').onclick = () => $('fotoDosya').click();
$('fotoDosya').onchange = (e) => { fotoAl(e.target.files[0]); e.target.value = ''; };
$('fotoSil').onclick = () => sec(null);
$('fotoAc').onclick = () => $('foto').classList.toggle('buyuk');
addEventListener('paste', (e) => { const d = [...(e.clipboardData?.files || [])].find((x) => x.type.startsWith('image/')); if (d && !$('coz').hidden) { e.preventDefault(); fotoAl(d); } });
for (const [ad, acik] of [['dragover', true], ['dragleave', false], ['drop', false]]) addEventListener(ad, (e) => {
  if (![...(e.dataTransfer?.types || [])].includes('Files')) return;
  e.preventDefault(); document.body.classList.toggle('birak', acik && !mesgul && !$('coz').hidden);
  if (ad === 'drop' && !$('coz').hidden) fotoAl([...e.dataTransfer.files].find((x) => x.type.startsWith('image/')) || e.dataTransfer.files[0]);
});
$('yontem').onchange = yontemAyarla;
$('ezber').onclick = ezberTesti;
$('modeller').onclick = (e) => { const m = e.target.closest('[data-m]')?.dataset.m; if (!m) return; secilenModeller.has(m) ? secilenModeller.delete(m) : secilenModeller.add(m); modelleriCiz(); };
$('temizle').onclick = () => sec(null);
$('onceki').onclick = () => gezin(-1); $('sonraki').onclick = () => gezin(1);
$('havuzAc').onclick = () => { listele(); $('havuz').showModal(); $('ara').focus(); };
$('rastgele').onclick = () => { const s = suzulmus(), l = s.length < sorular.length ? s : sorular.filter((q) => q.dataset_id === 'meb-yks' || q.foto); if (l.length) sec(l[Math.floor(Math.random() * l.length)]); };
for (const id of ['ara', 'konu', 'zorluk', 'kume', 'sinav', 'sekil']) $(id).addEventListener('input', listele);
$('liste').onclick = (e) => { const b = e.target.closest('[data-i]'); if (b) { $('havuz').close(); sec(sorular[b.dataset.i]); } };
$('dogrulama').addEventListener('click', (e) => { const b = e.target.closest('[data-soru]'); if (b) soruyuAc(b.dataset.kume, b.dataset.soru); });
for (const id of ['dA', 'dB']) $(id).addEventListener('input', () => { clearTimeout(deneZaman); deneZaman = setTimeout(dogrulayiciDene, 300); });
$('deneOrnek').onclick = (e) => { const b = e.target.closest('[data-i]'); if (b) { [$('dA').value, $('dB').value] = DENEMELER[b.dataset.i]; dogrulayiciDene(); } };
$('deneySec').onchange = (e) => deneyAc(e.target.value);
$('deneyYenile').onclick = deneyleriYukle; $('sahte').onchange = deneyListesi;
$('csv').onclick = () => {
  if (!deney?.denemeler) return;
  const alan = ['attempt_id', 'question_id', 'model_id', 'topic', 'difficulty', 'outcome', 'final_answer', 'elapsed_ms'];
  indir(`\ufeff${alan.join(',')}\n${deney.denemeler.map((x) => alan.map((k) => `"${String(x[k] ?? '').replace(/"/g, '""')}"`).join(',')).join('\n')}`, `deney-${deney.id}.csv`, 'text/csv;charset=utf-8');
};
$('json').onclick = () => { if (deney?.ozet) indir(JSON.stringify(deney.ozet, null, 2), `deney-${deney.id}-ozet.json`, 'application/json'); };

(async () => {
  requestAnimationFrame(kare);
  yontemAyarla(); adrestenAc(); anaEkran();
  const [saglayici, fotolu, ...gelen] = await Promise.allSettled([api('/providers'), api('/photo/pool'), ...Object.keys(KUMELER).map((d) => api(`/questions?dataset_id=${d}`))]);
  if (saglayici.status === 'fulfilled') modelListesi = saglayici.value.find((p) => p.id === 'ollama')?.models || [];
  modelListesi.slice(0, 3).forEach((m) => secilenModeller.add(m)); modelleriCiz();
  const fotolar = (fotolu.status === 'fulfilled' ? fotolu.value : []).map((q) => ({ ...q, foto: true, dataset_id: q.source, sinav: q.year ? `${q.year} ${q.exam}` : `${q.exam} ${q.trial}. deneme` }));
  sorular = [...gelen.flatMap((g) => g.status === 'fulfilled' ? g.value : []), ...fotolar].map((q, i) => ({ ...q, i, ara: `${q.id} ${q.sinav || ''} ${q.text}`.toLocaleLowerCase('tr') }));
  if (!sorular.length) { $('kunyeSatir').hidden = false; $('gez').hidden = true; $('kunye').textContent = 'Soru havuzu yüklenemedi; kendi sorunu yazabilirsin'; $('havuzAc').disabled = $('rastgele').disabled = true; return; }
  if (!secili && !mesgul && !document.body.classList.contains('cozumde')) anaEkran();
  $('havuzAc').textContent = `Soru havuzu (${binlik(sorular.length)})`;
  const say = (alan) => sorular.reduce((m, q) => (m[q[alan]] = (m[q[alan]] || 0) + 1, m), {});
  $('konu').innerHTML = secenek('Tüm konular', KONULAR, say('topic'));
  $('zorluk').innerHTML = secenek('Tüm zorluklar', ZORLUKLAR, say('difficulty'));
  $('kume').innerHTML = secenek('Tüm kaynaklar', { ...KUMELER, ...FOTO_KUMELER }, say('dataset_id'));
})();
