/* v1.39.0 / PWA v42 — ilam tazminat kodu (9472/9227) ve ilam satırlarında elle UYAP kodu seçimi */
(function () {
  "use strict";
  var MASAUSTU = !!document.getElementById("borclular") && !document.getElementById("borcluListesi");
  function $(s, k) { return (k || document).querySelector(s); }
  function $$(s, k) { return Array.prototype.slice.call((k || document).querySelectorAll(s)); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  var KODLAR = [["7172","Asıl Alacak"],["7168","Asıl Alacak (İlamsız)"],["6913","Kira Alacağı"],["9472","İcra İnkâr Tazminatı"],["9227","Kötü Niyet Tazminatı"],
    ["7188","Mahkeme Vekalet Ücreti"],["8709","Yargı Giderleri"],["8732","Harç"],["8719","Kıdem Tazminatı"],["6664","İhbar Tazminatı"],["8723","Fazla Mesai"],
    ["9220","UBGT Ücreti"],["8721","Yıllık İzin Ücreti"],["9984","İşçi Ücret Alacağı"],["12800","Maddi Tazminat"],["12032","Manevi Tazminat"],["10496","Diğer Alacaklar"]];
  var AD = {}; KODLAR.forEach(function (x) { AD[x[0]] = x[1]; });
  AD["9472"] = "İcra İnkâr Tazminatı"; AD["9227"] = "Kötü Niyet Tazminatı";
  var NOT = "kod ilamdaki ifadeye göre kontrol ediniz";
  // İlamda iki ifadeden yalnız biri yoksa kullanılacak varsayılan kod. Tek satırdan değiştirilir: "9227" veya "9472".
  var VARSAYILAN_IIK170_TAZMINAT_KODU = "9227";
  var VARSAYILAN_IIK67_TAZMINAT_KODU = "9472";
  var ilamSonucTur = "";
  var metinSon = "";
  var mobilKod = { mGenelKalemListe: [], mKiraKalemListe: [], mRehinKalemListe: [], mfPanelNafaka: [] };
  function mobilListe(id) {
    var kap = document.getElementById(id); if (!kap) return [];
    var n = kap.children.length, arr = mobilKod[id];
    while (arr.length < n) arr.push({});
    return arr;
  }

  function katla(s) {
    s = String(s || "").replace(/İ/g, "i").replace(/I/g, "ı").toLowerCase();
    return s.replace(/â/g, "a").replace(/î/g, "i").replace(/û/g, "u").replace(/ı/g, "i").replace(/ö/g, "o").replace(/ü/g, "u").replace(/ş/g, "s").replace(/ç/g, "c").replace(/ğ/g, "g");
  }
  function ifadeBul(m) { var t = katla(m); return { inkar: /icra\s+inkar\w*\s+tazminat/.test(t), kotu: /kotu\s*niyet\w*\s+tazminat/.test(t) }; }
  function tazminatMi(k) {
    if (!k) return false;
    var kod = String(k.tur_kodu || k.kod || "");
    if (kod === "9472" || kod === "9227" || k.v132_tazminat) return true;
    var ad = katla(k.ad);
    return ad.indexOf("tazminat") >= 0 && /inkar|kotu.*niyet|imzaya|170|68\/a|169/.test(ad + " " + katla(k.aciklama || "")) && !/maddi|manevi|kidem|ihbar/.test(ad);
  }
  function adGuncelle(k, kod) {
    var ad = String(k.ad || "");
    var par = ad.match(/\(([^)]*)\)\s*$/);
    k.ad = (AD[kod] || ad) + (par && par[1] !== "İlamdan" && (kod === "9472" || kod === "9227") ? " (" + par[1] + ")" : "");
  }
  function ilamKalemListeleri() {
    var out = [];
    try { if (MASAUSTU && typeof ilamDurum !== "undefined") { out.push(ilamDurum.kalemler || []); if (ilamDurum.tumKalemler) out.push(ilamDurum.tumKalemler); } } catch (e) {}
    try { if (!MASAUSTU && window.UYAP_ILAM && window.UYAP_ILAM.durum) { var s = window.UYAP_ILAM.durum(); out.push(s.kalemler || []); if (s.tumKalemler) out.push(s.tumKalemler); } } catch (e) {}
    return out;
  }
  function ilamYenidenCiz() {
    try { if (MASAUSTU && typeof ilamKalemCiz === "function") { ilamKalemCiz(); if (typeof ilamHesaplaCanli === "function") ilamHesaplaCanli(); } } catch (e) {}
    try { if (!MASAUSTU) { var b = document.querySelector("#m_ilam_kalemler"); if (b && window.UYAP_ILAM && window.UYAP_ILAM.yenidenCiz) window.UYAP_ILAM.yenidenCiz(); } } catch (e) {}
  }
  function ilamTuru(metin) {
    if (ilamSonucTur) return ilamSonucTur;
    var durum = MASAUSTU ? (typeof ilamDurum !== "undefined" ? ilamDurum : {}) : window.UYAP_ILAM.durum();
    var davaEl = document.getElementById(MASAUSTU ? "ilam_dava_turu" : "m_ilam_dava_turu");
    var dava = katla(davaEl && davaEl.value);
    if (dava.indexOf("itirazin iptali") >= 0) return "67";
    if (dava.indexOf("imzaya itiraz") >= 0) return "170";
    if (durum && durum.tazminat_ilam_turu) return String(durum.tazminat_ilam_turu);
    var t = katla(metin);
    var i67 = /itirazin\s+iptali/.test(t), i170 = /imzaya\s+itiraz|170\s*\/\s*3/.test(t);
    if (i67 && !i170) return "67";
    return i170 ? "170" : "";
  }
  // Okuma sonrası: ilam türü ve ilamdaki ifadeye göre kod
  function okumaSonrasi(metin) {
    if (metin) metinSon = metin;
    if (!String(metinSon || "").trim()) { setTimeout(kartSecimiCiz, 50); return { hedef: "", not: "" }; }
    var f = ifadeBul(metinSon), tur = ilamTuru(metinSon), ikisi = f.inkar && f.kotu;
    var hedef = "";
    if (tur === "67") hedef = (f.kotu && !f.inkar) ? "9227" : VARSAYILAN_IIK67_TAZMINAT_KODU;
    else if (f.inkar && !f.kotu) hedef = "9472";
    else if (f.kotu && !f.inkar) hedef = "9227";
    else if (tur === "170" || tur === "68a") hedef = VARSAYILAN_IIK170_TAZMINAT_KODU;
    var not = ikisi ? NOT : "";
    ilamKalemListeleri().forEach(function (liste) {
      liste.forEach(function (k) {
        if (!k || !tazminatMi(k) || k.kod_elle) return;
        if (hedef) {
          if (String(k.tur_kodu || k.kod) !== hedef) adGuncelle(k, hedef);
          k.tur_kodu = hedef; if (k.kod) k.kod = hedef;
        }
        if (ikisi) k.tazminat_kod_notu = NOT; else delete k.tazminat_kod_notu;
      });
    });
    setTimeout(kartSecimiCiz, 50);
    return { hedef: hedef, not: not };
  }
  function elleSec(k, kod) {
    if (!k) return;
    var eski = String(k.tur_kodu || k.kod || "");
    k.kod_elle = true;
    k.tur_kodu = kod; if ("kod" in k) k.kod = kod;
    if (eski !== kod && (tazminatMi(k) || eski === "9472" || eski === "9227")) {
      adGuncelle(k, kod);
      if (!k._ackElle && !k.aciklama_elle) { k.aciklama = ""; }
    }
    delete k.tazminat_kod_notu;
  }

  // ---- %20 Tazminat kartına kod seçimi ----
  function kartSecimiCiz() {
    var kart = document.getElementById("v132TazSonuc");
    if (!kart) { var eski = document.getElementById("v139KodSecim"); if (eski) eski.remove(); return; }
    var liste = ilamKalemListeleri()[0] || [];
    var k = null, idx = -1;
    liste.forEach(function (x, i) { if (!k && x && tazminatMi(x)) { k = x; idx = i; } });
    var kap = document.getElementById("v139KodSecim");
    if (!k) { if (kap) kap.remove(); return; }
    if (!kap) {
      kap = document.createElement("div");
      kap.id = "v139KodSecim";
      kap.style.cssText = "margin-top:8px;padding:10px;background:#eff6ff;border:2px solid #2563eb;border-radius:8px;font-size:14px";
      kart.parentNode.insertBefore(kap, kart.nextSibling);
    }
    var kod = String(k.tur_kodu || k.kod || "");
    var opts = KODLAR.map(function (x) { return '<option value="' + x[0] + '"' + (x[0] === kod ? " selected" : "") + ">" + x[0] + " - " + esc(x[1]) + "</option>"; }).join("");
    var not = (!k.kod_elle && k.tazminat_kod_notu) ? '<div style="margin-top:5px;padding:5px 8px;background:#fffbeb;border-left:4px solid #d97706;color:#92400e">⚠️ ' + esc(NOT) + "</div>" : "";
    var html = '<label><b>Tazminat UYAP Kodu (değiştirmek için seçin):</b> <select id="v139TazKod" style="font-size:14px;padding:4px 6px;border:2px solid #2563eb;border-radius:6px;background:#fff" data-i="' + idx + '">' + opts + "</select></label>"
      + (k.kod_elle ? ' <span style="color:#1d4ed8">Elle seçildi</span>' : "") + not;
    if (kap.dataset.html !== html) { kap.innerHTML = html; kap.dataset.html = html; }
    var sel = document.getElementById("v139TazKod");
    if (sel) sel.onchange = function () {
      var i = +sel.dataset.i, v = sel.value;
      var sec = liste[i];
      ilamKalemListeleri().forEach(function (l) {
        var eslesen = l === liste ? sec : (l.find(function (x) { return x === sec; }) || l.find(function (x) { return x && sec && tazminatMi(x) && String(x.tutar) === String(sec.tutar) && (x.para_birimi || "TL") === (sec.para_birimi || "TL"); }));
        if (eslesen) elleSec(eslesen, v);
      });
      kodKaydet();
      ilamYenidenCiz();
      kap.dataset.html = "";
      setTimeout(kartSecimiCiz, 30);
    };
  }

  // ---- ilam satır kod seçimi: elle seçim işareti ----
  function ilamSatirKancasi() {
    document.addEventListener("change", function (e) {
      var el = e.target; if (!el) return;
      var i = -1;
      if (MASAUSTU && el.tagName === "SELECT" && el.closest("#ilamKalemGovde") && /tur_kodu=this\.value/.test(el.getAttribute("onchange") || "")) {
        var sels = $$("#ilamKalemGovde select").filter(function (s) { return /tur_kodu=this\.value/.test(s.getAttribute("onchange") || ""); });
        i = sels.indexOf(el);
      } else if (!MASAUSTU && el.matches && el.matches('[data-ik="tur_kodu"]')) {
        i = +el.dataset.i;
      }
      if (i < 0) return;
      var v = el.value;
      var l0 = ilamKalemListeleri()[0] || [];
      var sec = l0[i];
      ilamKalemListeleri().forEach(function (l, li) {
        var k = l[i];
        if (li > 0 && sec) {
          k = l.find(function (x) { return x === sec; }) || l.find(function (x) { return x && String(x.tutar) === String(sec.tutar) && x.ad === sec.ad; });
        }
        if (k) elleSec(k, v);
      });
      kodKaydet();
      setTimeout(function () { if (sec && (sec.tur_kodu === "9472" || sec.tur_kodu === "9227")) ilamYenidenCiz(); kartSecimiCiz(); }, 30);
    }, true);
    document.addEventListener("input", function (e) {
      var el = e.target; if (!el || !el.matches) return;
      if (el.matches('#ilamKalemGovde input') || el.matches('[data-ik="aciklama"]')) {
        // açıklama elle düzenlendiyse kod değişince üzerine yazılmaz
        if (el.matches('[data-ik="aciklama"]')) { var l = ilamKalemListeleri()[0] || []; if (l[+el.dataset.i]) l[+el.dataset.i].aciklama_elle = true; }
      }
    }, true);
  }

  function satirKodlariEkle() {}
  function xmlKodUygula(xml) { return xml; }

  // Okuma tamamlandığında uygulamanın kendisi çağırır (PDF, UDF, resim; Gemini veya yerel).
  function okumaTamam(liste, metin, sonuc) {
    dosyaImza = (liste || []).map(function (f) { return (f && f.name || "") + "|" + (f && f.size || 0); }).join(";");
    if (!String(metin || "").trim() && sonuc && sonuc.tazminat_kod_ifadesi) {
      metin = { icra_inkar: "icra inkâr tazminatı", kotu_niyet: "kötü niyet tazminatı", ikisi: "icra inkâr tazminatı ve kötü niyet tazminatı", yok: "tazminat" }[sonuc.tazminat_kod_ifadesi] || "";
    }
    ilamSonucTur = String((sonuc && (sonuc.tazminat_kod_turu || sonuc.tazminat_ilam_turu)) || "");
    metinSon = metin || "";
    if (!MASAUSTU) okumaSonrasi(metinSon);
    geriYuklendi = false;
    kodGeriYukle();
    if (!geriYuklendi) geriYuklendi = true;
    kodKaydet();
    ilamYenidenCiz();
    setTimeout(kartSecimiCiz, 50);
  }

  // ---- elle seçilen kodların kalıcılığı (yeniden yükleme / yeniden okuma) ----
  var LS_KOD = "uyap_v139_kod";
  function kodOku() { try { return JSON.parse(localStorage.getItem(LS_KOD) || "null") || {}; } catch (e) { return {}; } }
  function kodKaydet() {
    try {
      var d = { ilam: [], dosya: dosyaImza };
      (ilamKalemListeleri()[0] || []).forEach(function (k, i) {
        if (k && k.kod_elle) d.ilam.push({ i: i, kod: String(k.tur_kodu || k.kod || ""), ackElle: !!(k.aciklama_elle || k._ackElle), aciklama: k.aciklama || "", tutar: k.tutar, para: k.para_birimi || "TL" });
      });
      var tum = kodOku();
      if (!tum.belgeler) tum = { belgeler: {} };
      if (dosyaImza) tum.belgeler[dosyaImza] = d;
      var anahtarlar = Object.keys(tum.belgeler);
      while (anahtarlar.length > 20) delete tum.belgeler[anahtarlar.shift()];
      localStorage.setItem(LS_KOD, JSON.stringify(tum));
    } catch (e) {}
  }
  var dosyaImza = "";
  var geriYuklendi = false;
  function kodGeriYukle() {
    if (geriYuklendi) return;
    var tum = kodOku();
    var d = tum.belgeler && dosyaImza ? tum.belgeler[dosyaImza] : null;
    if (!d) { geriYuklendi = true; return; }
    var l = ilamKalemListeleri()[0] || [];
    if ((d.ilam || []).length && !l.length) return;
    var degisti = false;
    (d.ilam || []).forEach(function (m) {
      ilamKalemListeleri().forEach(function (lst, li) {
        var k = lst[m.i];
        if (li > 0) {
          k = null;
          lst.forEach(function (x) { if (!k && x && String(x.tutar) === String(m.tutar) && (x.para_birimi || "TL") === m.para && (tazminatMi(x) || String(x.tur_kodu || "") === m.kod)) k = x; });
        }
        if (!k || !m.kod) return;
        if (m.tutar !== undefined && String(k.tutar) !== String(m.tutar)) return;
        if (!(k.kod_elle && String(k.tur_kodu || k.kod) === m.kod)) elleSec(k, m.kod);
        if (m.ackElle) { k.aciklama_elle = true; k.aciklama = m.aciklama; }
        degisti = true;
      });
    });
    geriYuklendi = true;
    if (degisti) ilamYenidenCiz();
  }
  function baslat() {
    ilamSatirKancasi();
    setInterval(function () { kodGeriYukle(); kartSecimiCiz(); satirKodlariEkle(); if (geriYuklendi && dosyaImza && (ilamKalemListeleri()[0] || []).length) kodKaydet(); }, 1200);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { setTimeout(baslat, 500); });
  else setTimeout(baslat, 500);
  function taslakKaydi() {
    var l = ilamKalemListeleri()[0] || [];
    if (!l.length) return null;
    try {
      var durum = MASAUSTU ? ilamDurum : window.UYAP_ILAM.durum();
      return JSON.parse(JSON.stringify({ tumKalemler: durum.tumKalemler || [], kalemler: l, davaci: durum.davaci || {}, davali: durum.davali || {}, davacilar: durum.davacilar || [], davalilar: durum.davalilar || [], taraf: durum.taraf || "davaci", dosya: dosyaImza }));
    } catch (e) { return null; }
  }
  function taslakGeriYukle(d) {
    if (!d || !Array.isArray(d.kalemler)) return;
    var durum = MASAUSTU ? ilamDurum : window.UYAP_ILAM.durum();
    ["tumKalemler", "kalemler", "davaci", "davali", "davacilar", "davalilar", "taraf"].forEach(function (k) { if (d[k] !== undefined) durum[k] = d[k]; });
    dosyaImza = d.dosya || "";
    geriYuklendi = true;
    ilamYenidenCiz(); kartSecimiCiz();
  }
  window.UYAP_V139 = { taslakKaydi: taslakKaydi, taslakGeriYukle: taslakGeriYukle, okumaTamam: okumaTamam, okumaSonrasi: okumaSonrasi, ifadeBul: ifadeBul, xmlKodUygula: xmlKodUygula, KODLAR: KODLAR, elleSec: elleSec };
})();
