
// v1.35.3: Masaüstü ve mobilde ortak taslak uyarısı.
const fs = require("fs"), path = require("path"), vm = require("vm"), assert = require("assert");
const src = fs.readFileSync(path.resolve(__dirname, "../docs/v125.js"), "utf8");
function extract(name) {
  const start = src.indexOf("\n  function " + name + "(");
  assert(start >= 0, name);
  const end = src.indexOf("\n  }", start);
  return src.slice(start + 1, end + 4);
}
const LS = "uyap_v125_taslak_oto";
for (const platform of ["masaustu", "mobil"]) {
  const store = new Map([["uyap_v129_arsiv", "arsiv"], ["manuel_taslak", "manuel"]]);
  let prompt = null, buttons = {}, restored = null, canceled = [];
  const document = {
    getElementById: () => prompt,
    createElement: () => ({ style: {}, remove() { prompt = null; } }),
    body: { appendChild(b) { prompt = b; } }
  };
  const ctx = {
    LS, OTO_YOKSAY: LS + "_yoksayilan", document, Date, JSON,
    localStorage: {
      getItem: k => store.has(k) ? store.get(k) : null,
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: k => store.delete(k)
    },
    $: q => buttons[q] || (buttons[q] = {}),
    esc: s => s,
    clearTimeout: id => canceled.push(id),
    taslakUygula: t => { restored = t; },
    otoBazAl() {},
    otoHazir: true, otoGeriYukleme: 0, otoZaman: 7, otoBekleyen: null
  };
  vm.createContext(ctx);
  vm.runInContext(["otoIcerik", "otoKaydetHemen", "taslakGeriYuklemeSor"].map(extract).join("\n"), ctx);
  let meaningful = false;
  let draft = { bicim: "uyap-taslak", platform, zaman: "2026-12-31T10:00:00.000Z", alanlar: [{ k: "id:al_ad", v: "Deneme", t: "text" }] };
  ctx.taslakAl = () => JSON.parse(JSON.stringify(draft));
  ctx.otoElemanlariKaydet = () => {};
  ctx.otoAnlamli = () => meaningful;
  const open = () => { prompt = null; buttons = {}; ctx.taslakGeriYuklemeSor(); return !!prompt; };

  ctx.otoKaydetHemen();
  assert(!store.has(LS), "Varsayılan form kaydedilmemeli");
  store.set(LS, JSON.stringify(draft));
  assert(open());
  const old = JSON.stringify(draft);
  ctx.otoZaman = 7;
  buttons["#v125TaslakYoksay"].onclick();
  assert(canceled.includes(7));
  assert(!store.has(LS));
  for (let i = 0; i < 3; i++) assert(!open());
  store.set(LS, old);
  assert(!open(), "Yoksayılan eski taslak yeniden sorulmamalı");

  meaningful = true;
  draft.zaman = "2026-12-31T10:01:00.000Z";
  ctx.otoKaydetHemen();
  assert(open(), "Yeni taslak sorulmalı");
  buttons["#v125TaslakDevam"].onclick();
  assert(restored.alanlar[0].v === "Deneme");
  assert.strictEqual(store.get("uyap_v129_arsiv"), "arsiv");
  assert.strictEqual(store.get("manuel_taslak"), "manuel");
}
console.log("v1.35.3 taslak testleri geçti: masaüstü + mobil");
