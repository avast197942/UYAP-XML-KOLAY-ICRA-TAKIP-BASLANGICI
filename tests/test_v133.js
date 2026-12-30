// v1.33.0: İki platformda ortak, engellemeyen karşılaştırma kartı testi.
// Çalıştırma: node tests/test_v133.js
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("assert");
const root = path.resolve(__dirname, "..");
const src = fs.readFileSync(path.join(root, "docs/v129.js"), "utf8");

function extract(name) {
  const re = new RegExp("\\n  (?:async )?function " + name + "\\(");
  const m = re.exec(src);
  assert(m, "Fonksiyon bulunamadı: " + name);
  const start = m.index + 1;
  const lineEnd = src.indexOf("\n", start);
  const first = src.slice(start, lineEnd);
  if (first.endsWith("}") && (first.match(/{/g) || []).length === (first.match(/}/g) || []).length) return first;
  const end = src.indexOf("\n  }", start);
  assert(end > start);
  return src.slice(start, end + 4);
}

function setup() {
  const els = {};
  function el(id) {
    const listeners = {};
    return {
      id, style: {}, files: [], clicked: 0, _html: "",
      setAttribute() {},
      focus() {},
      scrollIntoView() {},
      insertBefore(child) { els[child.id] = child; },
      addEventListener(n, f) { (listeners[n] ||= []).push(f); },
      dispatch(n) { (listeners[n] || []).forEach(f => f()); },
      click() { this.clicked++; },
      set innerHTML(v) {
        this._html = v;
        for (const m of v.matchAll(/id="([^"]+)"/g)) els[m[1]] = el(m[1]);
      },
      get innerHTML() { return this._html; }
    };
  }
  for (const id of ["v129IlamPanel", "v129ItirazKutu", "v129OeDosya", "v129OeSonuc", "v129TazUyari"]) els[id] = el(id);
  let uploads = 0, comparison = null;
  const ctx = vm.createContext({
    document: {
      getElementById(id) { return els[id] || null; },
      createElement() { return el(""); }
    },
    okuSira132: 0, sonOdemeEmri: null, sonIlamVerisi: null
  });
  const names = ["paraFmt", "rnd132", "n132", "uniq132", "normCase132", "trFold", "icraDosyaNorm", "baseExists132", "v132Hesapla", "yeniIlam132", "kart133"];
  ctx.odemeEmriYukleVeOku = function () {
    uploads++;
    ctx.sonOdemeEmri = {icra_dairesi: "Konya 3. İcra Müdürlüğü", dosya_no: "2025/9999 E.", asil_alacak: 200000};
    comparison = ctx.v132Hesapla(ctx.sonIlamVerisi, ctx.sonOdemeEmri, "");
    ctx.kart133(ctx.sonIlamVerisi, els.v129ItirazKutu);
  };
  const num = src.match(/var NUM132 = .*;/)[0];
  vm.runInContext(num + "\nvar kart133Durum = \"\";\n" + names.map(extract).join("\n"), ctx);
  return {els, ctx, uploads: () => uploads, comparison: () => comparison};
}

const base = {itirazin_iptali_mi: true, tazminat_orani: 20, takip_icra_dairesi: "Konya 3. İcra Müdürlüğü", takip_dosya_no: "2025/1234 E."};
const cases = [
  [{tazminat_tutar: 48000}, "Tazminat tutarı ilamdan alındı (48.000,00 TL)", 48000],
  [{tazminat_tutar: 48000, takip_asil_alacak: 250000}, "Asıl alacak / takip çıkışı ilamdan alındı (250.000,00 TL)", 48000],
  [{iptal_edilen_tutar: 150000}, "Asıl alacak / takip çıkışı ilamdan alındı (150.000,00 TL)", 30000],
  [{takip_asil_alacak: 250000}, "Asıl alacak / takip çıkışı ilamdan alındı (250.000,00 TL)", 50000],
  [{takip_cikisi: 275000}, "Asıl alacak / takip çıkışı ilamdan alındı (275.000,00 TL)", 55000]
];

for (const [values, expected, amount] of cases) {
  const t = setup();
  const d = Object.assign({}, base, values);
  const box = t.els.v129ItirazKutu;
  const render = () => t.ctx.kart133(d, box);
  t.ctx.yeniIlam132(d);
  render();
  const card = t.els.v133Karsilastirma;
  assert.equal(card.style.display, "block");
  assert.equal(t.els.v133KarsilastirmaMetin.textContent, expected + ". Karşılaştırma için ödeme emrini yüklemek ister misiniz?");
  assert(card.innerHTML.includes("Evet, yükle"));
  assert(card.innerHTML.includes("Hayır, ilamdakiyle devam et"));
  assert(!card.innerHTML.includes("required"));
  assert.equal(t.ctx.v132Hesapla(d, {}, "").tazminat_tutar, amount);

  t.els.v133Hayir.dispatch("click");
  render();
  assert.equal(card.style.display, "none");
  assert.equal(t.ctx.v132Hesapla(d, {}, "").tazminat_tutar, amount);
  assert.equal(t.uploads(), 0);

  t.ctx.yeniIlam132(d);
  render();
  assert.equal(card.style.display, "block");
  box.open = false;
  t.els.v133Evet.dispatch("click");
  assert.equal(box.open, true);
  assert.equal(t.els.v129OeDosya.clicked, 1);

  t.els.v129OeDosya.files = [{}];
  t.els.v129OeDosya.dispatch("change");
  assert.equal(t.uploads(), 1);
  assert(t.comparison().dosya_no_uyusmazlik);
  assert(t.comparison().tutar_uyusmazlik);
  assert.equal(t.comparison().tazminat_tutar, amount);
  assert.equal(card.style.display, "none");
}

{
  const t = setup();
  for (const d of [base, Object.assign({}, base, {itirazin_iptali_mi: false, takip_asil_alacak: 1}), Object.assign({}, base, {tazminat_reddedildi: true, takip_asil_alacak: 1})]) {
    t.ctx.yeniIlam132(d);
    t.ctx.kart133(d, t.els.v129ItirazKutu);
    assert.equal(t.els.v133Karsilastirma.style.display, "none");
  }
}

assert(src.includes("kart133(d,box);"));
assert(fs.readFileSync(path.join(root, "docs/index.html"), "utf8").includes("v129.js"));
assert(fs.readFileSync(path.join(root, "uyap_web.py"), "utf8").includes("v129.js"));
console.log("v1.33.0: karşılaştırma kartı testleri PASS");
