/* v1.35.0 / Mobil PWA v35 — Çoklu vekil ve ofis modu (Masaüstü + Mobil ortak) */
(function () {
  "use strict";
  if (typeof document === "undefined" || window.__v135) return;
  window.__v135 = true;
  var MASAUSTU = !document.querySelector(".sekme-btn[data-tur]");
  var LS_OFIS = "uyap_v135_ofis_v1";
  var LS_ESKI_VEKIL = "uyap_pwa_vekil_v1";
  var LS_GEMINI = "uyap_pwa_gemini_key_v1";
  var LS_SECIM = "uyap_v135_secim_v1";
  var ALANLAR = ["adsoyad", "tc", "baro", "sicil", "uets", "adres", "buro", "il", "ilce"];
  var ofis = { vekiller: [], varsayilan_id: "", silinen: [], tasindi: false };
  var secim = null; // null = varsayılan; dizi = seçili id'ler
  var vekilsiz = false;
  var hazir = false;
  var sonAnahtarKaynagi = "";
  var CIT = String.fromCharCode(96, 96, 96);

  function $(s, p) { return (p || document).querySelector(s); }
  function $$(s, p) { return Array.prototype.slice.call((p || document).querySelectorAll(s)); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function temiz(s) { return String(s == null ? "" : s).replace(/\s+/g, " ").trim(); }
  function katla(s) {
    return temiz(s).replace(/^\s*(av\.?|avukat)\s+/i, "").replace(/İ/g, "i").replace(/I/g, "ı").toLowerCase()
      .replace(/ı/g, "i").replace(/ş/g, "s").replace(/ğ/g, "g").replace(/ü/g, "u").replace(/ö/g, "o").replace(/ç/g, "c").replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();
  }
  function uid() { return "vk_" + Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4); }
  var orijFetch = (window.__v130OrigFetch || window.fetch).bind(window);
  function api(yol, veri) {
    var opt = veri === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(veri) };
    return orijFetch(yol, opt).then(function (r) { return r.json().then(function (j) { if (!r.ok || j.ok === false) throw new Error(j.hata || ("HTTP " + r.status)); return j; }); });
  }

  /* ---------------- depolama ---------------- */
  function kayitYap(v, kaynak) {
    v = v || {};
    var ad = temiz(v.adsoyad || v.ad_soyad || ((v.ad || v.adi || "") + " " + (v.soyad || v.soyadi || "")));
    if (!ad) return null;
    var k = { id: temiz(v.id) || uid() };
    ALANLAR.forEach(function (a) { k[a] = temiz(v[a]); });
    k.adsoyad = ad;
    k.tc = k.tc.replace(/\D/g, "");
    if (!k.sicil) k.sicil = temiz(v.baro_sicil);
    k.gemini_api_key = temiz(v.gemini_api_key);
    if (kaynak) k.kaynak = kaynak;
    return k;
  }
  function ayni(a, b) {
    if (a.tc && b.tc && a.tc === b.tc) return true;
    return !!katla(a.adsoyad) && katla(a.adsoyad) === katla(b.adsoyad);
  }
  function varsayilanDuzelt() {
    var ids = ofis.vekiller.map(function (v) { return v.id; });
    if (!ids.length) ofis.varsayilan_id = "";
    else if (ids.indexOf(ofis.varsayilan_id) < 0) ofis.varsayilan_id = ids[0];
  }
  function mobilOku() {
    var d = null;
    try { d = JSON.parse(localStorage.getItem(LS_OFIS) || "null"); } catch (e) {}
    if (!d || !Array.isArray(d.vekiller)) {
      d = { vekiller: [], varsayilan_id: "", silinen: [], tasindi: true };
      var eski = null;
      try { eski = JSON.parse(localStorage.getItem(LS_ESKI_VEKIL) || "null"); } catch (e) {}
      var k = eski ? kayitYap(eski, "uyap_pwa_vekil_v1") : null;
      if (k) { d.vekiller.push(k); d.varsayilan_id = k.id; }
      try { localStorage.setItem(LS_OFIS, JSON.stringify(d)); } catch (e) {}
    }
    ofis = d;
    ofis.vekiller = ofis.vekiller.map(function (v) { return kayitYap(v); }).filter(Boolean);
    ofis.silinen = ofis.silinen || [];
    varsayilanDuzelt();
  }
  function mobilYaz() { try { localStorage.setItem(LS_OFIS, JSON.stringify(ofis)); } catch (e) {} eskiVekiliEsitle(); }
  function eskiVekiliEsitle() {
    if (MASAUSTU) return;
    var v = varsayilan();
    try {
      if (v) localStorage.setItem(LS_ESKI_VEKIL, JSON.stringify({ adsoyad: v.adsoyad, tc: v.tc, buro: v.buro || v.adsoyad, adres: adresUets(v), il: v.il, ilce: v.ilce }));
    } catch (e) {}
  }
  function sunucudanAl(j) {
    ofis.vekiller = (j.vekiller || []).map(function (v) { var k = kayitYap(v); if (k) { k.gemini_tanimli = !!v.gemini_tanimli; k.vekil_no = v.vekil_no || ""; } return k; }).filter(Boolean);
    ofis.varsayilan_id = j.varsayilan_id || "";
    varsayilanDuzelt();
  }
  function yukle() {
    if (MASAUSTU) return api("/api/v135/vekiller").then(function (j) { sunucudanAl(j); return ofis; });
    mobilOku();
    return Promise.resolve(ofis);
  }
  function varsayilan() { return ofis.vekiller.filter(function (v) { return v.id === ofis.varsayilan_id; })[0] || ofis.vekiller[0] || null; }
  function adresUets(v) {
    var a = temiz(v.adres), m = /(\d{5}-\d{5}-\d{5})/.exec(v.uets || "");
    if (m && a.indexOf(m[1]) < 0) return (a ? a + " · " : "") + "PTT UETS Adresi: " + m[1];
    return a;
  }

  /* ---------------- seçim ---------------- */
  function secimOku() {
    try { var d = JSON.parse(sessionStorage.getItem(LS_SECIM) || "null"); if (d && Array.isArray(d.ids)) { secim = d.ids; vekilsiz = !!d.vekilsiz; } } catch (e) {}
  }
  function secimYaz() { try { sessionStorage.setItem(LS_SECIM, JSON.stringify({ ids: secim, vekilsiz: vekilsiz })); } catch (e) {} }
  function seciliIdler() {
    var ids = ofis.vekiller.map(function (v) { return v.id; });
    if (secim === null) { var v = varsayilan(); return v ? [v.id] : []; }
    return secim.filter(function (id) { return ids.indexOf(id) >= 0; });
  }
  function seciliVekiller() {
    var s = seciliIdler();
    var liste = ofis.vekiller.filter(function (v) { return s.indexOf(v.id) >= 0; });
    liste.sort(function (a, b) { return (a.id === ofis.varsayilan_id ? 0 : 1) - (b.id === ofis.varsayilan_id ? 0 : 1); });
    return liste;
  }
  function mevcutVekilsiz() {
    if (!MASAUSTU) { try { return localStorage.getItem("uyap_pwa_vekilsiz") === "1"; } catch (e) { return false; } }
    var r = document.querySelector("input[name=vekil]:checked");
    return !!(r && r.value === "yok");
  }

  /* ---------------- XML (mobil) ---------------- */
  function cocuk(el, ad) { for (var i = 0; i < el.children.length; i++) if (el.children[i].tagName === ad) return el.children[i]; return null; }
  function vekilAdiXml(vk) {
    var k = cocuk(vk, "kisiTumBilgileri"), v = cocuk(vk, "vekil");
    var ad = "", soyad = "";
    if (k) { ad = k.getAttribute("adi") || ""; soyad = k.getAttribute("soyadi") || ""; }
    if (!(ad || soyad) && v) { ad = v.getAttribute("adi") || ""; soyad = v.getAttribute("soyadi") || ""; }
    return katla(ad + " " + soyad);
  }
  function vekilYaz(vk, v) {
    var p = temiz(v.adsoyad).replace(/^\s*(av\.?|avukat)\s+/i, "").split(" ");
    var soyad = p.length > 1 ? p[p.length - 1] : "", ad = p.length > 1 ? p.slice(0, -1).join(" ") : p[0];
    ad = ad.toLocaleUpperCase("tr-TR"); soyad = soyad.toLocaleUpperCase("tr-TR");
    var ve = cocuk(vk, "vekil"), ki = cocuk(vk, "kisiTumBilgileri"), adr = cocuk(vk, "adres");
    if (ve) {
      if (ve.hasAttribute("avukatlikBuroAdi")) ve.setAttribute("avukatlikBuroAdi", v.buro || v.adsoyad);
      if (ve.hasAttribute("vergiNo")) ve.setAttribute("vergiNo", v.tc || "");
      if (ve.hasAttribute("adi")) ve.setAttribute("adi", ad);
      if (ve.hasAttribute("soyadi")) ve.setAttribute("soyadi", soyad);
      ve.setAttribute("borcluVekiliMi", "H");
    }
    if (ki) {
      ki.setAttribute("adi", ad);
      if (soyad || ki.hasAttribute("soyadi")) ki.setAttribute("soyadi", soyad);
      if (v.tc || ki.hasAttribute("tcKimlikNo")) ki.setAttribute("tcKimlikNo", v.tc || "");
    }
    if (adr) adr.setAttribute("adres", adresUets(takipUets[v.id] != null && uetsKod(takipUets[v.id]) ? Object.assign({}, v, { uets: uetsKod(takipUets[v.id]), adres: String(v.adres || "").replace(/\s*·?\s*PTT UETS Adresi:\s*\d{5}-\d{5}-\d{5}/, "") }) : v));
  }
  function xmlUygula(xml) {
    try {
      if (!xml || xml.indexOf("<exchangeData") < 0 || !hazir) return xml;
      if (mevcutVekilsiz()) return xml;
      var sec = seciliVekiller();
      if (!sec.length) return xml;
      var doc = new DOMParser().parseFromString(xml, "application/xml");
      if (doc.querySelector("parsererror")) return xml;
      var degisti = false;
      $$("dosya", doc).forEach(function (dosya) {
        var vks = Array.prototype.filter.call(dosya.children, function (c) { return c.tagName === "VekilKisi"; });
        var alacakliVk = vks.filter(function (vk) { var ve = cocuk(vk, "vekil"); return !(ve && ve.getAttribute("borcluVekiliMi") === "E"); });
        var alacaklilar = $$("taraf", dosya).filter(function (t) { var r = cocuk(t, "rolTur"); return r && r.getAttribute("rolID") === "21"; });
        if (!alacaklilar.length) return;
        var ilk = sec[0];
        if (!alacakliVk.length) {
          var vk = doc.createElement("VekilKisi"); vk.setAttribute("id", "VekilKisi_1");
          var ve = doc.createElement("vekil");
          [["kurumAvukatiMi", "H"], ["avukatlikBuroAdi", ilk.buro || ilk.adsoyad], ["borcluVekiliMi", "H"], ["vekilTipi", "S"], ["sigortaliMi", "H"], ["vergiNo", ilk.tc || ""]].forEach(function (x) { ve.setAttribute(x[0], x[1]); });
          var ki = doc.createElement("kisiTumBilgileri"); ki.setAttribute("id", "kisiTumBilgileri_1"); ki.setAttribute("cinsiyeti", "E");
          var ad = doc.createElement("adres"); ad.setAttribute("id", "adres_1"); ad.setAttribute("adresTuruAciklama", "Yurt İçi İkametgah Adresi"); ad.setAttribute("adresTuru", "ADRTR00001");
          vk.appendChild(ve); vk.appendChild(ki); vk.appendChild(ad);
          vekilYaz(vk, ilk);
          dosya.insertBefore(vk, dosya.firstChild);
          alacaklilar.forEach(function (t) { var r = doc.createElement("ref"); r.setAttribute("id", "VekilKisi_1"); r.setAttribute("to", "VekilKisi"); t.appendChild(r); });
          alacakliVk = [vk];
          degisti = true;
        } else {
          var yazili = vekilAdiXml(alacakliVk[0]);
          var seciliAdlar = sec.map(function (v) { return katla(v.adsoyad); });
          if (seciliAdlar.indexOf(yazili) < 0) { vekilYaz(alacakliVk[0], ilk); degisti = true; }
        }
        var mevcut = alacakliVk.map(vekilAdiXml);
        var idler = $$("*", doc).map(function (e) { return e.getAttribute("id"); });
        var son = alacakliVk[alacakliVk.length - 1], n = 1;
        sec.forEach(function (v) {
          var a = katla(v.adsoyad);
          if (mevcut.indexOf(a) >= 0) return;
          while (idler.indexOf("VekilKisi_E" + n) >= 0) n++;
          var vid = "VekilKisi_E" + n; idler.push(vid);
          var yeni = alacakliVk[0].cloneNode(true);
          yeni.setAttribute("id", vid);
          $$("*", yeni).forEach(function (e) { if (e.hasAttribute("id")) e.setAttribute("id", e.getAttribute("id").replace(/_1$/, "") + "_E" + n); });
          vekilYaz(yeni, v);
          dosya.insertBefore(yeni, son.nextSibling);
          son = yeni;
          alacaklilar.forEach(function (t) { var r = doc.createElement("ref"); r.setAttribute("id", vid); r.setAttribute("to", "VekilKisi"); t.appendChild(r); });
          mevcut.push(a);
          degisti = true;
        });
      });
      if (!degisti) return xml;
      var decl = (xml.match(/^\s*(<\?xml[^>]*\?>)/) || [])[1] || '<?xml version="1.0" encoding="UTF-8"?>';
      var s = new XMLSerializer().serializeToString(doc.documentElement).replace(/\s+xmlns=""/g, "").replace(/></g, ">\n<");
      var out = decl + "\n" + s + "\n";
      if (window.UYAP_V122 && window.UYAP_V122.dtdNormalize) { try { out = window.UYAP_V122.dtdNormalize(out); } catch (e) {} }
      return out;
    } catch (e) { try { console.warn("v135 xml", e); } catch (_) {} return xml; }
  }

  /* ---------------- Gemini anahtarları ---------------- */
  function yzKapali() {
    try {
      if (localStorage.getItem("uyap_yapay_zekasiz") === "1") return true;
      var cb = document.getElementById("v129YzToggle") || document.querySelector("[data-yapay-zekasiz]");
      if (cb && cb.type === "checkbox" && cb.checked) return true;
    } catch (e) {}
    return false;
  }
  function ortakAnahtar() { try { return temiz(localStorage.getItem(LS_GEMINI)); } catch (e) { return ""; } }
  function anahtarSirasi() {
    var out = [];
    seciliVekiller().forEach(function (v) {
      var k = temiz(v.gemini_api_key);
      if (k && !out.some(function (x) { return x.k === k; })) out.push({ k: k, ad: "Av. " + v.adsoyad + " anahtarı" });
    });
    var o = ortakAnahtar();
    if (o && !out.some(function (x) { return x.k === o; })) out.push({ k: o, ad: "Ofis Ortak Gemini Anahtarı" });
    return out;
  }
  function kotaVeyaYetki(status, text) {
    if (status === 401 || status === 403 || status === 429) return true;
    return status === 400 && /API_KEY_INVALID|API key not valid/i.test(text || "");
  }
  function notGoster(ad) {
    sonAnahtarKaynagi = ad || "";
    $$(".v135AnahtarNotu").forEach(function (e) { e.textContent = ad ? "Gemini anahtarı: " + ad : ""; e.style.display = ad ? "block" : "none"; });
  }
  function notEkle() {
    var rozet = MASAUSTU ? $("#geminiRozet") : $("#vekilOzet");
    if (!rozet || !rozet.parentNode || rozet.parentNode.querySelector(".v135AnahtarNotu")) return;
    var n = document.createElement("span");
    n.className = "v135AnahtarNotu";
    n.style.cssText = "display:none;font-size:10.5px;margin-left:6px;line-height:1.3;color:" + (MASAUSTU ? "#e2e8f0" : "#475569");
    rozet.parentNode.insertBefore(n, rozet.nextSibling);
  }

  var oncekiFetch = window.fetch.bind(window);
  window.fetch = async function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url) || "";
    if (MASAUSTU && /\/api\//.test(url) && hazir) {
      init = Object.assign({}, init || {});
      var h = new Headers(init.headers || (typeof input !== "string" && input && input.headers) || {});
      h.set("X-V135-Secili", JSON.stringify(mevcutVekilsiz() ? [] : seciliIdler()));
      init.headers = h;
      if (/\/api\/(xml|ilam-xml|kira-xml|nafaka-xml|genel-xml|rehin-xml|toplu-xml)$/.test(url.split("?")[0]) && typeof init.body === "string") {
        try { var b = JSON.parse(init.body); b.v135_secili = mevcutVekilsiz() ? [] : seciliIdler(); b.v135_uets = takipUets; init.body = JSON.stringify(b); } catch (e) {}
      }
      var r = await oncekiFetch(input, init);
      if (/\/api\/(oku|ilam-oku|kira-oku|nafaka-oku|genel-oku|rehin-oku|v129\/odeme-emri-oku|xml-gemini-kontrol)/.test(url)) kaynakYenile();
      if (/\/api\/(ilam-oku|oku|kira-oku|nafaka-oku|genel-oku|rehin-oku|v129\/odeme-emri-oku)/.test(url)) { try { var j = await r.clone().json(); setTimeout(function () { if (/ilam-oku/.test(url)) ilamEslesmesi(j); uetsIsle(j.sonuc || j.veri || j); }, 500); } catch (e) {} }
      return r;
    }
    if (!MASAUSTU && /generativelanguage\.googleapis\.com/i.test(url) && hazir && !yzKapali()) {
      var sira = anahtarSirasi();
      var kullanilan = (url.match(/[?&]key=([^&]*)/) || [])[1];
      if (sira.length && (sira.length > 1 || !kullanilan || decodeURIComponent(kullanilan) !== sira[0].k)) {
        var son = null;
        for (var i = 0; i < sira.length; i++) {
          var u = /[?&]key=/.test(url) ? url.replace(/([?&]key=)[^&]*/, "$1" + encodeURIComponent(sira[i].k)) : url + (url.indexOf("?") >= 0 ? "&" : "?") + "key=" + encodeURIComponent(sira[i].k);
          var ini = init ? Object.assign({}, init) : init;
          if (ini && ini.headers) {
            var hh = new Headers(ini.headers);
            if (hh.has("x-goog-api-key")) hh.set("x-goog-api-key", sira[i].k);
            ini.headers = hh;
          }
          son = await oncekiFetch(u, ini);
          var t = "";
          if (son.status !== 200) { try { t = await son.clone().text(); } catch (e) {} }
          notGoster(sira[i].ad);
          if (!kotaVeyaYetki(son.status, t)) { ilamYanitiKontrol(son.clone()); return son; }
        }
        return son;
      }
    }
    var rr = await oncekiFetch(input, init);
    if (!MASAUSTU && /generativelanguage\.googleapis\.com/i.test(url)) { try { ilamYanitiKontrol(rr.clone()); } catch (e) {} }
    return rr;
  };
  function kaynakYenile() {
    if (!MASAUSTU) return;
    orijFetch("/api/v135/anahtar-kaynagi", { headers: { "X-V135-Secili": JSON.stringify(mevcutVekilsiz() ? [] : seciliIdler()) } }).then(function (r) { return r.json(); }).then(function (j) { notGoster(j.kaynak || ""); }).catch(function () {});
  }
  function ilamYanitiKontrol(r) {
    r.json().then(function (j) {
      var txt = "";
      try { txt = j.candidates[0].content.parts.map(function (p) { return p.text || ""; }).join(""); } catch (e) { return; }
      if (!/davaci_vekilleri|davali_vekilleri/.test(txt)) return;
      try { var d = JSON.parse(txt.split(CIT).join("").replace(/^\s*json\s*/, "")); setTimeout(function () { ilamEslesmesi(d); uetsIsle(d); }, 800); } catch (e) {}
    }).catch(function () {});
  }

  /* ---------------- ilam taraf eşleşmesi ---------------- */
  function adlar(l) {
    if (!l) return [];
    if (!Array.isArray(l)) l = [l];
    return l.map(function (x) { return typeof x === "string" ? x : (x && (x.ad_soyad || x.ad || x.isim)) || ""; }).filter(Boolean);
  }
  function eslesir(a, b) {
    var x = katla(a), y = katla(b);
    if (!x || !y) return false;
    if (x === y) return true;
    var xs = x.split(" "), ys = y.split(" ");
    return xs.length > 1 && ys.length > 1 && xs[xs.length - 1] === ys[ys.length - 1] && xs[0] === ys[0];
  }
  function ilamEslesmesi(d) {
    if (!d || !ofis.vekiller.length) return;
    d = d.sonuc || d.veri || d;
    var dv = adlar(d.davaci_vekilleri || d.davaci_vekili), dl = adlar(d.davali_vekilleri || d.davali_vekili);
    if (!dv.length && !dl.length) return;
    var eslesen = ofis.vekiller.filter(function (v) { return dv.concat(dl).some(function (n) { return eslesir(v.adsoyad, n); }); });
    if (!eslesen.length) return;
    secim = eslesen.map(function (v) { return v.id; });
    vekilsiz = false;
    if (!MASAUSTU) { try { localStorage.setItem("uyap_pwa_vekilsiz", "0"); } catch (e) {} }
    else {
      var yok = document.querySelector('input[name=vekil][value="yok"]');
      if (yok && yok.checked) {
        var ilk = document.querySelector('#vekiller input[name=vekil]:not([value="yok"])');
        if (ilk) { ilk.checked = true; ilk.dispatchEvent(new Event("change", { bubbles: true })); }
      }
    }
    secimYaz();
    secimCiz();
  }


  /* ---------------- UETS (v1.35.0 ek) ---------------- */
  var uetsKararlari = {};
  function uetsKod(s) { var m = /(?<!\d)(\d{5})\s*-\s*(\d{5})\s*-\s*(\d{5})(?!\d)/.exec(String(s || "")); return m ? m[1] + "-" + m[2] + "-" + m[3] : ""; }
  function uetsMetinden(metin) {
    var out = [], taraf = "";
    if (!metin) return out;
    String(metin).replace(/\[([\d\-]{6,16})\s*\n\s*([\d\-]{1,10})\]/g, function (m, a, b) { return "[" + a + b + "]"; }).split(/\r?\n/).forEach(function (satir) {
      var st = satir.trim();
      var mt = /^(DAVACI(?:LAR)?|KARŞI\s+DAVACI|DAVALI(?:LAR)?|ALACAKLI(?:LAR)?|BORÇLU(?:LAR)?)\s*[:\-]/i.exec(st);
      if (mt) taraf = /^(DAVALI|BOR)/i.test(mt[1]) ? "davali" : "davaci";
      var mv = /^(?:VEK[İI]L(?:İ|LERİ)?|AVUKAT(?:I|LARI)?)\s*[:\-]\s*(.+)$/i.exec(st);
      if (!mv) return;
      var kod = uetsKod(mv[1]); if (!kod) return;
      var ad = mv[1].split(/\s+[-–]\s+|\s*\[|\s{2,}|,/)[0].replace(/\s+\d{5,}.*$/, "").replace(/^\s*(av\.?|avukat)\s+/i, "").trim();
      if (ad) out.push({ ad: ad, tc: "", uets: kod, taraf: taraf });
    });
    return out;
  }
  function uetsTopla(d, metin) {
    var out = [];
    function ekle(x) {
      if (!x || !x.uets || !x.ad) return;
      if (out.some(function (y) { return katla(y.ad) === katla(x.ad); })) return;
      out.push(x);
    }
    (d && d.v135_uets || []).forEach(ekle);
    ["davaci", "davali"].forEach(function (t) {
      var l = d ? (d[t + "_vekilleri"] || d[t + "_vekili"]) : null;
      if (!l) return;
      if (!Array.isArray(l)) l = [l];
      l.forEach(function (v) {
        if (typeof v === "string") return;
        var kod = uetsKod(v.uets || v.uets_adresi || v.adres);
        if (kod) ekle({ ad: String(v.ad_soyad || v.ad || "").replace(/^\s*(av\.?|avukat)\s+/i, ""), tc: String(v.tc || v.kimlik || "").replace(/\D/g, ""), uets: kod, taraf: t });
      });
    });
    uetsMetinden(metin).forEach(ekle);
    return out;
  }
  function kayitliBul(x) {
    return ofis.vekiller.filter(function (v) { return (x.tc && v.tc && x.tc === v.tc) || eslesir(v.adsoyad, x.ad); })[0] || null;
  }
  function uetsAlani() {
    var kutu = document.getElementById("v135Secim");
    if (!kutu) return null;
    var a = document.getElementById("v135TakipUets");
    if (!a) {
      a = document.createElement("div");
      a.id = "v135TakipUets";
      a.style.cssText = "margin-top:6px;font-size:12.5px";
      kutu.parentNode.insertBefore(a, kutu.nextSibling);
    }
    return a;
  }
  var takipUets = {};
  function uetsAlaniCiz() {
    var a = uetsAlani(); if (!a) return;
    var sec = seciliVekiller();
    var html = sec.map(function (v) {
      var u = takipUets[v.id] != null ? takipUets[v.id] : (v.uets || "");
      return '<label style="display:flex;gap:6px;align-items:center;margin-top:3px;flex-wrap:wrap"><span>Av. ' + esc(v.adsoyad.replace(/^\s*av\.?\s+/i, "")) + ' — PTT UETS Adresi</span><input type="text" data-v135-uets="' + esc(v.id) + '" maxlength="25" value="' + esc(u) + '" placeholder="00000-00000-00000" style="padding:4px 6px;border:1px solid #c9dcf0;border-radius:6px"></label>';
    }).join("");
    if (a.__h !== html && !a.contains(document.activeElement)) { a.innerHTML = html; a.__h = html; }
    if (!a.__bagli) {
      a.__bagli = true;
      a.addEventListener("input", function (e) { var t = e.target; if (t && t.hasAttribute("data-v135-uets")) takipUets[t.getAttribute("data-v135-uets")] = t.value; });
    }
  }
  function karsiBloklar() {
    var out = [];
    $$('#karsiVekilPanel input[data-kv-k="ad_soyad"]').forEach(function (inp) {
      var blok = inp.closest(".kvAlanlar") || inp.parentNode.parentNode;
      out.push({ ad: inp, uets: blok ? blok.querySelector('[data-kv-k="uets"]') : null });
    });
    $$('input[data-bv="ad_soyad"]').forEach(function (inp) {
      var blok = inp.parentNode.parentNode;
      out.push({ ad: inp, uets: blok ? blok.querySelector('[data-bv="uets"]') : null });
    });
    return out.filter(function (b) { return b.uets; });
  }
  function uetsYaz(u, kod) {
    if (uetsKod(u.value)) return false;
    u.value = kod;
    u.dispatchEvent(new Event("input", { bubbles: true }));
    u.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }
  function karsiUetsDoldur(x) {
    var bloklar = karsiBloklar();
    var yapildi = false;
    bloklar.forEach(function (b) { if (eslesir(b.ad.value, x.ad) && uetsYaz(b.uets, x.uets)) yapildi = true; });
    if (!yapildi && bloklar.length === 1 && !String(bloklar[0].ad.value || "").trim() && bilinmeyenSayisi === 1) {
      bloklar[0].ad.value = /^av\.?\s/i.test(x.ad) ? x.ad : "Av. " + x.ad;
      bloklar[0].ad.dispatchEvent(new Event("input", { bubbles: true }));
      yapildi = uetsYaz(bloklar[0].uets, x.uets);
    }
    return yapildi;
  }
  var bilinmeyenSayisi = 0;
  function uetsKarti(v, x) {
    var kap = document.getElementById("v135UetsKartlari");
    if (!kap) {
      kap = document.createElement("div"); kap.id = "v135UetsKartlari";
      var a = uetsAlani() || document.getElementById("v135Secim");
      if (a) a.parentNode.insertBefore(kap, a.nextSibling); else document.body.appendChild(kap);
    }
    var id = "v135Uets_" + v.id;
    if (document.getElementById(id)) return;
    var c = document.createElement("div");
    c.id = id;
    c.setAttribute("role", "status");
    c.style.cssText = "margin:6px 0;padding:8px 10px;background:#fffbeb;border:1px solid #f59e0b;border-radius:8px;color:#78350f;font-size:13px";
    c.innerHTML = '<div style="font-weight:700;margin-bottom:6px">Av. ' + esc(v.adsoyad) + ' — İlamdaki UETS adresi farklı: ' + esc(x.uets) + ' — kayda işlensin mi?</div>'
      + '<button type="button" data-evet style="margin-right:6px;padding:5px 10px;border-radius:6px;border:1px solid #b45309;background:#b45309;color:#fff;cursor:pointer">Evet</button>'
      + '<button type="button" data-hayir style="padding:5px 10px;border-radius:6px;border:1px solid #b45309;background:#fff;color:#b45309;cursor:pointer">Hayır</button>';
    kap.appendChild(c);
    c.querySelector("[data-evet]").onclick = function () {
      takipUets[v.id] = x.uets;
      if (MASAUSTU) api("/api/v135/uets-kaydet", { id: v.id, uets: x.uets }).then(function (j) { sunucudanAl(j); uetsAlaniCiz(); }).catch(function () {});
      else { var y = ofis.vekiller.filter(function (z) { return z.id === v.id; })[0]; if (y) { y.uets = x.uets; mobilYaz(); } uetsAlaniCiz(); }
      c.remove();
    };
    c.querySelector("[data-hayir]").onclick = function () { c.remove(); };
  }
  function uetsIsle(d, metin) {
    try {
      if (!hazir) return;
      var liste = uetsTopla(d || {}, metin);
      if (!liste.length) return;
      bilinmeyenSayisi = liste.filter(function (x) { return !kayitliBul(x); }).length;
      try {
        var KV = window.UYAP_KV;
        var bilinen = liste.filter(function (x) { return kayitliBul(x) && x.taraf; });
        var karsiAday = liste.filter(function (x) {
          if (kayitliBul(x) || !x.taraf) return false;
          return bilinen.some(function (b) { return b.taraf !== x.taraf; });
        });
        if (KV && karsiAday.length && typeof KV.ocr === "function") {
          var tur = (document.querySelector(".sekme-btn.aktif[data-tur]") || {}).getAttribute ? document.querySelector(".sekme-btn.aktif[data-tur]").getAttribute("data-tur") : "";
          if (MASAUSTU) { var ab = document.querySelector("[data-evrak].aktif"); tur = ab ? ab.getAttribute("data-evrak") : tur; }
          var mevcut = typeof KV.dolu === "function" && tur ? KV.dolu(tur) : [];
          if (tur && (!mevcut || !mevcut.length)) KV.ocr(tur, karsiAday.map(function (x) { return { ad_soyad: /^av\.?\s/i.test(x.ad) ? x.ad : "Av. " + x.ad, uets: x.uets, tc: x.tc || "" }; }));
        }
      } catch (e) {}
      liste.forEach(function (x) {
        var v = kayitliBul(x);
        if (v) {
          takipUets[v.id] = x.uets;
          if (!mevcutVekilsiz() && seciliIdler().indexOf(v.id) < 0) { secim = seciliIdler().concat([v.id]); secimYaz(); secimCiz(); } // bu takibin vekil bölümüne yazılır
          var kayitli = uetsKod(v.uets);
          if (!kayitli) {
            if (MASAUSTU) api("/api/v135/uets-kaydet", { id: v.id, uets: x.uets }).then(function (j) { sunucudanAl(j); listeCiz(); }).catch(function () {});
            else { v.uets = x.uets; mobilYaz(); listeCiz(); }
          } else if (kayitli !== x.uets) {
            uetsKarti(v, x);
          }
        } else {
          var deneme = 0;
          (function tekrar() { if (!karsiUetsDoldur(x) && deneme++ < 6) setTimeout(tekrar, 500); })();
        }
      });
      uetsAlaniCiz();
    } catch (e) { try { console.warn("v135 uets", e); } catch (_) {} }
  }

  /* ---------------- seçim arayüzü ---------------- */
  function secimKabi() {
    if (MASAUSTU) return document.getElementById("vekiller");
    return document.getElementById("mobilAlacakliVekil");
  }
  function secimCiz() {
    var kap = secimKabi();
    if (!kap) return;
    var kutu = document.getElementById("v135Secim");
    if (!kutu) {
      kutu = document.createElement("div");
      kutu.id = "v135Secim";
      kutu.style.cssText = "margin-top:8px;padding:8px 10px;border:1px solid #c7d7ee;border-radius:8px;background:#f8fbff";
      kap.parentNode.insertBefore(kutu, kap.nextSibling);
      kutu.addEventListener("change", function (e) {
        var t = e.target;
        if (!t || !t.hasAttribute("data-v135-sec")) return;
        var id = t.getAttribute("data-v135-sec");
        var s = seciliIdler();
        if (t.checked) { if (s.indexOf(id) < 0) s.push(id); } else s = s.filter(function (x) { return x !== id; });
        secim = s;
        if (!MASAUSTU) { try { localStorage.setItem("uyap_pwa_vekilsiz", "0"); } catch (e2) {} }
        else {
          var yok = document.querySelector('input[name=vekil][value="yok"]');
          if (yok && yok.checked) { var ilk = document.querySelector('#vekiller input[name=vekil]:not([value="yok"])'); if (ilk) { ilk.checked = true; if (window.alacakliVekilBaslangicSec) alacakliVekilBaslangicSec(); } }
        }
        secimYaz(); secimCiz(); kaynakYenile();
      });
    }
    if (!ofis.vekiller.length) { kutu.style.display = "none"; return; }
    kutu.style.display = "block";
    if (MASAUSTU) {
      $$('#vekiller input[name=vekil]').forEach(function (r) {
        if (r.value !== "4" && r.value !== "yok") { var l = r.closest("label"); if (l) l.style.display = "none"; }
      });
      var dort = document.querySelector('#vekiller input[name=vekil][value="4"]');
      if (dort && dort.closest("label")) dort.closest("label").style.display = "none";
      var dvk = $("#digerVekil"); if (dvk && dvk.style.display !== "none") dvk.style.display = "none";
    } else {
      $$('#mobilAlacakliVekil label').forEach(function (l) { var r = l.querySelector("input"); if (r && r.value === "vekil") l.style.display = "none"; });
    }
    var s = seciliIdler(), vsiz = mevcutVekilsiz();
    var html = '<div style="font-weight:700;color:#1e3a8a;font-size:13px;margin-bottom:4px">Bu takipte yer alacak alacaklı vekilleri</div><div style="display:flex;flex-wrap:wrap;gap:6px 14px">'
      + ofis.vekiller.map(function (v) {
        var chk = !vsiz && s.indexOf(v.id) >= 0;
        return '<label style="display:inline-flex;align-items:center;gap:5px;cursor:pointer;font-size:13.5px"><input type="checkbox" data-v135-sec="' + esc(v.id) + '"' + (chk ? " checked" : "") + ' style="width:auto"> Av. ' + esc(v.adsoyad.replace(/^\s*av\.?\s+/i, "")) + (v.id === ofis.varsayilan_id ? ' <span style="font-size:11px;color:#166534;font-weight:700">(Varsayılan)</span>' : "") + "</label>";
      }).join("") + "</div>"
      + '<div style="font-size:11.5px;color:#475569;margin-top:4px">Varsayılan vekil tek başına takip açabilir; diğer vekilleri işaretleyerek birlikte ekleyebilirsiniz. Vekilsiz takip için "Vekilsiz / Asil Takip" seçeneğini kullanın.</div>';
    if (kutu.__h !== html) { kutu.innerHTML = html; kutu.__h = html; }
  }

  /* ---------------- ayarlar: vekil yönetimi ---------------- */
  function ayarKabi() {
    if (MASAUSTU) return document.getElementById("ayarlarModal");
    return ($("#vk_adsoyad") && ($("#vk_adsoyad").closest(".modalKutu") || $("#vk_adsoyad").parentNode.parentNode.parentNode)) || null;
  }
  function ayarCiz() {
    var modal = ayarKabi();
    if (!modal || document.getElementById("v135VekilYonetimi")) return;
    var bolum = document.createElement("div");
    bolum.id = "v135VekilYonetimi";
    bolum.className = MASAUSTU ? "onizlemeBolum" : "";
    bolum.style.cssText = MASAUSTU ? "" : "margin:10px 0;padding:10px;border:1px solid #d6e0f0;border-radius:8px;background:#fff;";
    bolum.innerHTML = '<h4 style="margin:0 0 6px">Ofis Vekilleri — ➕ Vekil Ekle</h4>'
      + '<div class="kucuk" style="margin-bottom:8px;font-size:12.5px">Birden fazla avukatın çalıştığı ofisler için sınırsız vekil ekleyebilirsiniz. Bilgiler yalnızca bu cihazda saklanır. Her vekil kendi ücretsiz Gemini anahtarını ekleyebilir; vekilin anahtarı yoksa "Ofis Ortak Gemini Anahtarı" kullanılır.</div>'
      + '<div id="v135Liste"></div>'
      + '<div id="v135Form" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:6px;margin-top:8px">'
      + '<input type="hidden" id="v135Id">'
      + '<input id="v135Ad" placeholder="Ad Soyad *"><input id="v135Tc" placeholder="TC Kimlik No" inputmode="numeric">'
      + '<input id="v135Baro" placeholder="Baro"><input id="v135Sicil" placeholder="Sicil No">'
      + '<input id="v135Uets" placeholder="UETS (XXXXX-XXXXX-XXXXX)"><input id="v135Adres" placeholder="Adres">'
      + '<input id="v135Key" type="password" placeholder="Gemini API anahtarı (isteğe bağlı)" autocomplete="off">'
      + '<label style="display:flex;align-items:center;gap:5px;font-size:13px"><input type="checkbox" id="v135Varsayilan" style="width:auto"> Varsayılan vekil yap</label>'
      + '</div>'
      + '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px">'
      + '<button type="button" id="v135EkleBtn">➕ Vekil Ekle</button>'
      + '<button type="button" id="v135VazgecBtn" style="display:none">Düzenlemeyi iptal et</button>'
      + '</div>'
      + '<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:10px;border-top:1px dashed #cbd5e1;padding-top:8px">'
      + '<button type="button" id="v135DisaBtn">⬇️ Vekil Listesini Dışa Aktar (JSON)</button>'
      + '<label style="font-size:12.5px;display:inline-flex;gap:4px;align-items:center"><input type="checkbox" id="v135AnahtarDahil" style="width:auto"> API anahtarlarını da dahil et</label>'
      + '<label style="display:inline-block;padding:6px 10px;border:1px solid #1e3a8a;border-radius:6px;cursor:pointer;font-size:13px">⬆️ Vekil Listesini İçe Aktar (JSON)<input type="file" id="v135IceDosya" accept=".json,application/json" style="display:none"></label>'
      + '</div><div id="v135Mesaj" style="font-size:12.5px;margin-top:6px"></div>';
    $$("input", bolum).forEach(function (i) { if (i.type !== "checkbox" && i.type !== "file" && i.type !== "hidden") i.style.cssText = "padding:6px 8px;border:1.5px solid #c9dcf0;border-radius:7px;font:inherit"; });
    var yer = MASAUSTU ? modal.querySelector("#ayarVekilAd") : modal.querySelector("#vk_adsoyad");
    var hedef = yer ? (yer.closest(".onizlemeBolum") || yer.closest(".alan").parentNode) : null;
    if (hedef && hedef.parentNode) hedef.parentNode.insertBefore(bolum, hedef.nextSibling);
    else modal.appendChild(bolum);
    $("#v135EkleBtn").onclick = vekilKaydetUi;
    $("#v135VazgecBtn").onclick = formTemizle;
    $("#v135DisaBtn").onclick = disaAktar;
    $("#v135IceDosya").onchange = function (e) { var f = e.target.files && e.target.files[0]; if (f) iceAktar(f); e.target.value = ""; };
    $("#v135Liste").addEventListener("click", listeTikla);
    $("#v135Liste").addEventListener("change", function (e) {
      var t = e.target;
      if (t && t.hasAttribute("data-v135-vars")) varsayilanYap(t.getAttribute("data-v135-vars"));
    });
    listeCiz();
  }
  function mesaj(t, hata) { var m = $("#v135Mesaj"); if (m) { m.textContent = t || ""; m.style.color = hata ? "#b91c1c" : "#166534"; } }
  function listeCiz() {
    var l = $("#v135Liste"); if (!l) return;
    if (!ofis.vekiller.length) { l.innerHTML = '<div class="kucuk">Henüz kayıtlı vekil yok.</div>'; return; }
    l.innerHTML = '<table style="width:100%;border-collapse:collapse;font-size:12.5px"><thead><tr><th>Varsayılan</th><th style="text-align:left">Ad Soyad</th><th style="text-align:left">Baro / Sicil</th><th>Gemini</th><th></th></tr></thead><tbody>'
      + ofis.vekiller.map(function (v) {
        var keyVar = MASAUSTU ? v.gemini_tanimli : !!v.gemini_api_key;
        return '<tr style="border-top:1px solid #e2e8f0"><td style="text-align:center"><input type="radio" name="v135VarsayilanSec" data-v135-vars="' + esc(v.id) + '"' + (v.id === ofis.varsayilan_id ? " checked" : "") + ' style="width:auto"></td>'
          + '<td>Av. ' + esc(v.adsoyad.replace(/^\s*av\.?\s+/i, "")) + (v.tc ? '<br><span style="color:#64748b">TC: ' + esc(v.tc) + "</span>" : "") + "</td>"
          + '<td>' + esc([v.baro, v.sicil].filter(Boolean).join(" / ")) + "</td>"
          + '<td style="text-align:center">' + (keyVar ? "✅" : "—") + "</td>"
          + '<td style="white-space:nowrap"><button type="button" data-v135-duzenle="' + esc(v.id) + '">✏️</button> <button type="button" data-v135-sil="' + esc(v.id) + '">🗑️</button></td></tr>';
      }).join("") + "</tbody></table>";
  }
  function formTemizle() {
    ["v135Id", "v135Ad", "v135Tc", "v135Baro", "v135Sicil", "v135Uets", "v135Adres", "v135Key"].forEach(function (id) { var e = $("#" + id); if (e) e.value = ""; });
    $("#v135Varsayilan").checked = false;
    $("#v135EkleBtn").textContent = "➕ Vekil Ekle";
    $("#v135VazgecBtn").style.display = "none";
  }
  function listeTikla(e) {
    var t = e.target.closest("button"); if (!t) return;
    if (t.hasAttribute("data-v135-duzenle")) {
      var v = ofis.vekiller.filter(function (x) { return x.id === t.getAttribute("data-v135-duzenle"); })[0]; if (!v) return;
      $("#v135Id").value = v.id; $("#v135Ad").value = v.adsoyad; $("#v135Tc").value = v.tc; $("#v135Baro").value = v.baro;
      $("#v135Sicil").value = v.sicil; $("#v135Uets").value = v.uets; $("#v135Adres").value = v.adres; $("#v135Key").value = "";
      $("#v135Key").placeholder = (MASAUSTU ? v.gemini_tanimli : v.gemini_api_key) ? "Kayıtlı anahtarı korumak için boş bırakın" : "Gemini API anahtarı (isteğe bağlı)";
      $("#v135Varsayilan").checked = v.id === ofis.varsayilan_id;
      $("#v135EkleBtn").textContent = "💾 Değişiklikleri Kaydet";
      $("#v135VazgecBtn").style.display = "";
    } else if (t.hasAttribute("data-v135-sil")) {
      var id = t.getAttribute("data-v135-sil");
      var vv = ofis.vekiller.filter(function (x) { return x.id === id; })[0];
      if (!vv || !confirm("Av. " + vv.adsoyad + " listeden silinsin mi?")) return;
      vekilSil(id);
    }
  }
  function tcGecerliMi(tc) {
    if (!/^[1-9]\d{10}$/.test(tc)) return false;
    var d = tc.split("").map(Number);
    var d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10;
    if (d10 < 0) d10 += 10;
    return d10 === d[9] && (d.slice(0, 10).reduce(function (a, b) { return a + b; }, 0) % 10) === d[10];
  }
  function formOku() {
    return { id: $("#v135Id").value, adsoyad: temiz($("#v135Ad").value), tc: $("#v135Tc").value.replace(/\D/g, ""), baro: temiz($("#v135Baro").value),
      sicil: temiz($("#v135Sicil").value), uets: temiz($("#v135Uets").value), adres: temiz($("#v135Adres").value),
      gemini_api_key: temiz($("#v135Key").value), varsayilan: $("#v135Varsayilan").checked };
  }
  function sonra() { listeCiz(); secimCiz(); eskiVekiliEsitle(); }
  function vekilKaydetUi() {
    var f = formOku();
    if (!f.adsoyad) { mesaj("Vekil ad soyad girin.", true); return; }
    if (f.tc && !tcGecerliMi(f.tc)) { mesaj("Vekil TC kimlik numarası geçersiz.", true); return; }
    if (MASAUSTU) {
      api("/api/v135/vekil-kaydet", f).then(function (j) { sunucudanAl(j); mesaj("Vekil kaydedildi."); formTemizle(); sonra(); masaustuRadyolariYenile(); }).catch(function (e) { mesaj(e.message, true); });
      return;
    }
    var mevcut = f.id ? ofis.vekiller.filter(function (x) { return x.id === f.id; })[0] : null;
    if (mevcut) {
      ["adsoyad", "tc", "baro", "sicil", "uets", "adres"].forEach(function (a) { mevcut[a] = f[a]; });
      if (f.gemini_api_key) mevcut.gemini_api_key = f.gemini_api_key;
    } else {
      if (ofis.vekiller.some(function (x) { return ayni(x, f); })) { mesaj("Bu vekil zaten kayıtlı.", true); return; }
      var k = kayitYap(f); ofis.vekiller.push(k); mevcut = k;
    }
    if (f.varsayilan || !ofis.varsayilan_id) ofis.varsayilan_id = mevcut.id;
    varsayilanDuzelt(); mobilYaz(); mesaj("Vekil kaydedildi."); formTemizle(); sonra();
  }
  function vekilSil(id) {
    if (MASAUSTU) { api("/api/v135/vekil-sil", { id: id }).then(function (j) { sunucudanAl(j); mesaj("Vekil silindi."); sonra(); masaustuRadyolariYenile(); }).catch(function (e) { mesaj(e.message, true); }); return; }
    ofis.vekiller = ofis.vekiller.filter(function (x) { return x.id !== id; });
    varsayilanDuzelt();
    if (!ofis.vekiller.length) { try { localStorage.removeItem(LS_ESKI_VEKIL); } catch (e) {} }
    mobilYaz(); mesaj("Vekil silindi."); sonra();
  }
  function varsayilanYap(id) {
    secim = null; secimYaz();
    if (MASAUSTU) { api("/api/v135/varsayilan", { id: id }).then(function (j) { sunucudanAl(j); sonra(); masaustuRadyolariYenile(); }); return; }
    ofis.varsayilan_id = id; mobilYaz(); sonra();
  }
  function masaustuRadyolariYenile() {
    if (!MASAUSTU) return;
    orijFetch("/api/durum").then(function (r) { return r.json(); }).then(function (j) {
      var v = $("#vekiller"); if (!v) return;
      var liste = (j.vekiller || []).concat([{ secim: "4", ad: "Alacaklı Vekili (Kendi Bilgileriniz)" }, { secim: "yok", ad: "Vekilsiz / Asil Takip" }]);
      var vars = liste[0].secim;
      v.innerHTML = "";
      liste.forEach(function (x) { var l = document.createElement("label"); l.innerHTML = '<input type="radio" name="vekil" value="' + x.secim + '">' + esc(x.ad); if (x.secim === vars) { l.classList.add("secili"); l.querySelector("input").checked = true; } v.appendChild(l); });
      $$("#vekiller input").forEach(function (i) { i.onchange = function () { if (window.alacakliVekilBaslangicSec) alacakliVekilBaslangicSec(); var dv = $("#digerVekil"); if (dv && window.vekilSecim) dv.style.display = vekilSecim() === "4" ? "grid" : "none"; secimCiz(); }; });
      if (window.alacakliVekilBaslangicSec) alacakliVekilBaslangicSec();
      secimCiz();
    }).catch(function () {});
  }
  function indir(ad, metin) {
    var b = new Blob([metin], { type: "application/json" });
    var a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = ad; document.body.appendChild(a); a.click(); a.remove();
  }
  function disaAktar() {
    var dahil = $("#v135AnahtarDahil").checked;
    if (MASAUSTU) {
      api("/api/v135/disa-aktar?anahtarlar=" + (dahil ? "1" : "0")).then(function (j) { indir("uyap_vekil_listesi.json", JSON.stringify(j, null, 2)); mesaj("Vekil listesi dışa aktarıldı."); }).catch(function (e) { mesaj(e.message, true); });
      return;
    }
    var j = { bicim: "uyap-vekil-listesi", surum: "1.35.0", varsayilan_id: ofis.varsayilan_id, anahtarlar_dahil: dahil,
      vekiller: ofis.vekiller.map(function (v) { var d = { id: v.id }; ALANLAR.forEach(function (a) { d[a] = v[a] || ""; }); if (dahil) d.gemini_api_key = v.gemini_api_key || ""; return d; }) };
    indir("uyap_vekil_listesi.json", JSON.stringify(j, null, 2)); mesaj("Vekil listesi dışa aktarıldı.");
  }
  function iceAktarYerel(veri) {
    var liste = Array.isArray(veri) ? veri : (veri && veri.vekiller);
    if (!Array.isArray(liste)) throw new Error("Geçersiz vekil listesi dosyası");
    var harita = {}, eklenen = 0;
    liste.forEach(function (x) {
      var k = kayitYap(x); if (!k) return;
      var m = ofis.vekiller.filter(function (y) { return ayni(y, k); })[0];
      if (m) { ALANLAR.forEach(function (a) { if (k[a]) m[a] = k[a]; }); if (k.gemini_api_key) m.gemini_api_key = k.gemini_api_key; harita[x.id] = m.id; }
      else { k.id = uid(); ofis.vekiller.push(k); harita[x.id] = k.id; eklenen++; }
    });
    if (veri && !Array.isArray(veri) && !ofis.varsayilan_id) ofis.varsayilan_id = harita[veri.varsayilan_id] || "";
    varsayilanDuzelt(); mobilYaz();
    return eklenen;
  }
  function iceAktar(f) {
    f.text().then(function (s) {
      var veri = JSON.parse(s);
      if (MASAUSTU) return api("/api/v135/ice-aktar", veri).then(function (j) { sunucudanAl(j); mesaj("İçe aktarıldı. Eklenen vekil: " + j.eklenen); sonra(); masaustuRadyolariYenile(); });
      var n = iceAktarYerel(veri); mesaj("İçe aktarıldı. Eklenen vekil: " + n); sonra();
    }).catch(function (e) { mesaj("İçe aktarılamadı: " + e.message, true); });
  }

  /* ---------------- taslak ve arşiv ---------------- */
  function yerelMetinSar() {
    var V = window.UYAP_V129;
    if (V && !V.__v135uets && typeof V.udfOku === "function") {
      V.__v135uets = true;
      var u = V.udfOku;
      V.udfOku = async function () { var r = await u.apply(this, arguments); try { if (r && r.metin) setTimeout(function () { uetsIsle(null, r.metin); }, 1200); } catch (e) {} return r; };
    }
    var T = window.UYAP_V130;
    if (T && !T.__v135uets && typeof T.pdfDosyaMetni === "function") {
      T.__v135uets = true;
      var f = T.pdfDosyaMetni;
      T.pdfDosyaMetni = async function () { var r = await f.apply(this, arguments); try { var m = typeof r === "string" ? r : (r && (r.metin || r.text)) || ""; if (m) setTimeout(function () { uetsIsle(null, m); }, 1200); } catch (e) {} return r; };
    }
  }
  function taslakSar() {
    var V = window.UYAP_V125;
    if (!V || V.__v135 || typeof V.taslakAl !== "function") return;
    V.__v135 = true;
    var al = V.taslakAl, uyg = V.taslakUygula;
    V.taslakAl = function () { var t = al.apply(this, arguments); try { t.v135_secim = { ids: seciliIdler(), vekilsiz: mevcutVekilsiz() }; } catch (e) {} return t; };
    V.taslakUygula = function (t) {
      var r = uyg.apply(this, arguments);
      if (t && t.v135_secim && Array.isArray(t.v135_secim.ids)) {
        setTimeout(function () {
          secim = t.v135_secim.ids.slice(); vekilsiz = !!t.v135_secim.vekilsiz;
          if (!MASAUSTU) { try { localStorage.setItem("uyap_pwa_vekilsiz", vekilsiz ? "1" : "0"); } catch (e) {} }
          secimYaz(); secimCiz();
        }, 900);
      }
      return r;
    };
  }
  function arsivSar() {
    var V = window.UYAP_V129;
    if (!V || V.__v135 || typeof V.arsivEkle !== "function") return;
    V.__v135 = true;
    var ekle = V.arsivEkle;
    V.arsivEkle = function (k) {
      try {
        if (!mevcutVekilsiz()) {
          var s = seciliVekiller();
          if (s.length) { k = Object.assign({}, k, { alacakli_vekili: s.length === 1 && k && k.alacakli_vekili && katla(k.alacakli_vekili) === katla(s[0].adsoyad) ? k.alacakli_vekili : s.map(function (v) { return v.adsoyad.replace(/^\s*av\.?\s+/i, ""); }).join(", "), v135_vekiller: s.map(function (v) { return v.id; }), v135_secim: { ids: s.map(function (v) { return v.id; }), vekilsiz: false } }); }
        }
      } catch (e) {}
      return ekle.call(this, k);
    };
  }

  function secimKaydi() {
    if (!hazir || !ofis.vekiller.length) return null;
    var ids = seciliIdler().slice(), vsiz = mevcutVekilsiz(), v = varsayilan();
    return { ids: ids, vekilsiz: vsiz, degisti: vsiz || !(v && ids.length === 1 && ids[0] === v.id) };
  }
  function secimGeriYukle(k) {
    if (!k || !Array.isArray(k.ids)) return;
    var mevcut = ofis.vekiller.map(function (v) { return v.id; });
    secim = k.ids.map(String).filter(function (id) { return mevcut.indexOf(id) >= 0; });
    vekilsiz = !!k.vekilsiz;
    if (!MASAUSTU) {
      try { localStorage.setItem("uyap_pwa_vekilsiz", vekilsiz ? "1" : "0"); } catch (e) {}
      var mob = document.querySelector('input[name="mobilAlacakliVekilSecim"][value="' + (vekilsiz ? "yok" : "vekil") + '"]') ;
      if (mob && !mob.checked) { mob.checked = true; mob.dispatchEvent(new Event("change", { bubbles: true })); }
      try { localStorage.setItem("uyap_pwa_vekilsiz", vekilsiz ? "1" : "0"); } catch (e) {}
    } else {
      var hedef = vekilsiz ? document.querySelector('input[name=vekil][value="yok"]') : document.querySelector('#vekiller input[name=vekil]:not([value="yok"])');
      if (hedef && (vekilsiz ? !hedef.checked : mevcutVekilsiz())) {
        hedef.checked = true;
        hedef.dispatchEvent(new Event("change", { bubbles: true }));
      }
    }
    secimYaz(); secimCiz(); uetsAlaniCiz(); kaynakYenile();
  }
  function arsivdenGeriYukle(k) {
    if (!k) return;
    var s = k.v135_secim;
    var ids = s && Array.isArray(s.ids) ? s.ids : (Array.isArray(k.v135_vekiller) ? k.v135_vekiller : []);
    var mevcut = ids.filter(function (id) { return ofis.vekiller.some(function (v) { return v.id === id; }); });
    if (!s && String(k.alacakli_vekili || "").trim()) {
      var adlar = String(k.alacakli_vekili).split(/,\s*/);
      var eksik = adlar.length !== mevcut.length;
      if (eksik || !mevcut.length) {
        var bulunan = [];
        adlar.forEach(function (ad) {
          var v = ofis.vekiller.filter(function (x) { return katla(x.adsoyad) === katla(ad); })[0];
          if (v && bulunan.indexOf(v.id) < 0) bulunan.push(v.id);
        });
        mevcut = bulunan;
      }
    }
    if (!mevcut.length && !(s && s.vekilsiz)) {
      alert("Bu arşiv kaydındaki vekiller güncel ofis listesinde bulunamadı.");
      return;
    }
    var tur = String(k.takip_turu || "");
    var turEsle = tur.toLowerCase();
    if (/ilam/.test(turEsle)) tur = "ilam";
    else if (/kira/.test(turEsle)) tur = "kira";
    else if (/nafaka/.test(turEsle)) tur = "nafaka";
    else if (/ipotek|rehin/.test(turEsle)) tur = "rehin";
    else if (turEsle === "cek" || turEsle === "çek") tur = "cek";
    if (["bono","cek","adi","ilam","kira","nafaka","genel","rehin"].indexOf(tur) >= 0) {
      var b = MASAUSTU ? document.querySelector('[data-evrak="' + tur + '"]') : document.querySelector('.sekme-btn[data-tur="' + tur + '"]');
      if (b) b.click();
    }
    secimGeriYukle({ ids: mevcut, vekilsiz: !!(s && s.vekilsiz) });
    var kapat = document.getElementById("v129IhKapatBtn"); if (kapat) kapat.click();
    document.dispatchEvent(new Event("change", { bubbles: true }));
  }
  function arsivButonlari() {
    $$("#v129ArsivListe .v129DilAc").forEach(function (b) {
      if (window.UYAP_V129 && b.parentNode && !b.parentNode.querySelector(".v135ArsivAc") && b.__v135arsiv) {
        var k = b.__v135arsiv;
        if (!k.v135_secim && !k.v135_vekiller && !k.alacakli_vekili) return;
        var a = document.createElement("button");
        a.type = "button"; a.className = "v135ArsivAc";
        a.style.cssText = "padding:10px 12px;border-radius:8px;border:1px solid #1e3a8a;background:#fff;color:#1e3a8a;font-weight:700;cursor:pointer";
        a.textContent = "↩ Vekilleri Geri Yükle";
        a.addEventListener("click", function () { arsivdenGeriYukle(k); });
        b.parentNode.appendChild(a);
        b.parentNode.style.flexWrap = "wrap";
      }
    });
  }

  /* ---------------- takip türü düğmeleri ---------------- */
  function dugmeStili() {
    if (document.getElementById("v135DugmeStil")) return;
    var st = document.createElement("style");
    st.id = "v135DugmeStil";
    st.textContent = [
      ".ustSekmeBar button,.sekmeler .sekme-btn,#v122TopluSekme,#v129IhSekmeBtn{white-space:normal!important;overflow-wrap:anywhere;min-width:0;max-width:100%;box-sizing:border-box;text-align:center;line-height:1.25;display:inline-flex;align-items:center;justify-content:center}",
      "#sekmeKart #v122TopluSekme,#sekmeKart #v129IhSekmeBtn,.ustSekmeBar #v122TopluSekme,.ustSekmeBar #v129IhSekmeBtn{margin:0!important;min-height:46px;padding:10px 8px;font-size:14px;border-radius:11px}",
      ".ustSekmeBar #v129IhSekmeBtn,#sekmeKart #v129IhSekmeBtn,.ustSekmeBar #v122TopluSekme,#sekmeKart #v122TopluSekme{grid-column:span 2}",
      ".sekmeler #v129IhSekmeBtn,.sekmeler #v122TopluSekme{grid-column:span 3;min-height:44px;padding:10px 6px}",
      "@media (max-width:380px){.sekmeler .sekme-btn{font-size:13px;padding:8px 3px}}"
    ].join("\n");
    document.head.appendChild(st);
  }
  function dugmeleriYerlestir() {
    var kap = MASAUSTU ? document.getElementById("evrakSekme") : ($(".sekme-btn[data-tur]") && $(".sekme-btn[data-tur]").parentNode);
    if (!kap) return;
    ["v122TopluSekme", "v129IhSekmeBtn"].forEach(function (id) {
      var b = document.getElementById(id);
      if (b && b.parentNode !== kap) kap.appendChild(b);
    });
  }

  /* ---------------- yardım metinleri ---------------- */
  function yardim() {
    $$("#ayarGeminiKey, #ay_gemini").forEach(function (i) {
      var alan = i.closest(".alan") || i.parentNode;
      var lab = alan.querySelector("label");
      if (!lab) { var onceki = i.previousElementSibling; if (onceki && onceki.tagName === "LABEL") lab = onceki; }
      if (lab && lab.textContent.indexOf("Ofis Ortak") < 0 && /Gemini API Anahtarı/.test(lab.textContent)) lab.textContent = lab.textContent.replace(/Google Gemini API Anahtarı|Gemini API Anahtarı/, "Ofis Ortak Gemini Anahtarı");
    });
    var h = document.querySelector("#ayarlarModal h4");
    if (MASAUSTU) $$("#ayarlarModal h4").forEach(function (x) { if (/Google Gemini API Anahtarı/.test(x.textContent)) x.textContent = x.textContent.replace("Google Gemini API Anahtarı", "Ofis Ortak Gemini Anahtarı"); });
    $$("details.kurulumRehber").forEach(function (d, i) {
      if (d.querySelector(".v135OfisYardim")) return;
      var p = document.createElement("p");
      p.className = "v135OfisYardim";
      p.style.cssText = "margin-top:8px;padding:8px 10px;background:#f0fdf4;border-left:4px solid #16a34a;border-radius:6px;font-size:13px";
      p.innerHTML = "<b>🏢 Ofis kullanımı (v1.35):</b> Ayarlar bölümündeki <b>➕ Vekil Ekle</b> ile ofisteki tüm avukatları ekleyebilir, birini <b>Varsayılan</b> seçebilirsiniz. Her avukat kendi ücretsiz Gemini anahtarını alabilir; okuma sırasında önce seçili vekilin anahtarı, kota dolarsa sıradaki vekilin anahtarı, en son <b>Ofis Ortak Gemini Anahtarı</b> kullanılır. Her takipte alacaklı vekillerini onay kutularıyla seçin. Vekil listesi JSON olarak dışa aktarılıp diğer bilgisayarlara aktarılabilir (API anahtarları varsayılan olarak dahil edilmez).";
      d.appendChild(p);
    });
  }

  /* ---------------- başlangıç ---------------- */
  function periyodik() {
    arsivButonlari(); ayarCiz(); secimCiz(); uetsAlaniCiz(); dugmeleriYerlestir(); taslakSar(); yerelMetinSar(); arsivSar(); notEkle(); yardim();
  }
  function baslat() {
    dugmeStili();
    secimOku();
    yukle().then(function () { hazir = true; eskiVekiliEsitle(); periyodik(); kaynakYenile(); }).catch(function () { hazir = true; });
    setInterval(periyodik, 1200);
    document.addEventListener("change", function (e) {
      var t = e.target;
      if (t && (t.name === "vekil" || t.name === "mobilAlacakliVekilSecim")) { setTimeout(function () { secimCiz(); kaynakYenile(); }, 20); }
    }, true);
    if (!MASAUSTU && window.UYAP_V125 && typeof window.UYAP_V125.mobilXmlIsle === "function") {
      var eski = window.UYAP_V125.mobilXmlIsle;
      window.UYAP_V125.mobilXmlIsle = function (xml) { return xmlUygula(eski.apply(this, arguments)); };
    }
  }
  if (!MASAUSTU) {
    var OB = window.Blob;
    var NB = function (parts, opts) {
      try { if (parts && parts.length === 1 && typeof parts[0] === "string" && parts[0].indexOf("<exchangeData") >= 0) parts = [xmlUygula(parts[0])]; } catch (e) {}
      return new OB(parts, opts);
    };
    NB.prototype = OB.prototype; window.Blob = NB;
  }
  document.addEventListener("v135ArsivCizildi", arsivButonlari);
  window.UYAP_V135 = { secimKaydi: secimKaydi, secimGeriYukle: secimGeriYukle, arsivdenGeriYukle: arsivdenGeriYukle, uetsIsle: uetsIsle, xmlUygula: xmlUygula, seciliVekiller: seciliVekiller, ofis: function () { return ofis; }, anahtarSirasi: anahtarSirasi, ilamEslesmesi: ilamEslesmesi, yenile: function () { return yukle().then(sonra); } };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", baslat); else baslat();
})();
