/* v1.39.0 / PWA v42 — ilam tazminat kodu (9472/9227) ve her kalem satırında UYAP kodu seçimi */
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
  var VARSAYILAN_IIK170_TAZMINAT_KODU = "9472";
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
  function ifadeBul(m) { var t = katla(m); return { inkar: /(icra\s+)?inkar\w*\s+tazminat/.test(t), kotu: /kotu\s*niyet\w*\s+tazminat/.test(t) }; }
  function tazminatMi(k) {
    var kod = String((k && (k.tur_kodu || k.kod)) || "");
    if (kod === "9472" || kod === "9227" || (k && k.v132_tazminat)) return true;
    var ad = katla(k && k.ad);
    return ad.indexOf("tazminat") >= 0 && !/maddi|manevi|kidem|ihbar/.test(ad);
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
  // Okuma sonrası: ilamdaki ifadeye göre kod
  function okumaSonrasi(metin) {
    if (metin) metinSon = metin;
    if (!String(metinSon || "").trim()) { setTimeout(kartSecimiCiz, 50); return { hedef: "", not: "" }; }
    var f = ifadeBul(metinSon);
    var hedef = (f.inkar && !f.kotu) ? "9472" : ((f.kotu && !f.inkar) ? "9227" : "");
    var not = "";
    ilamKalemListeleri().forEach(function (liste) {
      liste.forEach(function (k) {
        if (!k || !tazminatMi(k)) return;
        if (k.kod_elle) return;
        if (hedef) {
          if (String(k.tur_kodu || k.kod) !== hedef) { adGuncelle(k, hedef); }
          k.tur_kodu = hedef; if (k.kod) k.kod = hedef;
          delete k.tazminat_kod_notu;
        } else {
          var v = VARSAYILAN_IIK170_TAZMINAT_KODU;
          if (AD[v] && String(k.tur_kodu || k.kod || "") !== v) adGuncelle(k, v);
          if (AD[v]) { k.tur_kodu = v; if (k.kod) k.kod = v; }
          k.tazminat_kod_notu = NOT; not = NOT;
        }
      });
    });
    setTimeout(function () { kartSecimiCiz(); satirKodlariEkle(); }, 50);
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
      ilamKalemListeleri().forEach(function (l) {
        var hedefAd = String((liste[i] || {}).ad || "");
        l.forEach(function (x) { if (x && tazminatMi(x) && (l === liste ? x === liste[i] : tazminatMi(x))) elleSec(x, v); });
      });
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
      ilamKalemListeleri().forEach(function (l) { if (l[i]) { l[i].kod_elle = true; delete l[i].tazminat_kod_notu; if (l[i].kod) l[i].kod = el.value; } });
      setTimeout(kartSecimiCiz, 30);
    }, true);
    document.addEventListener("input", function (e) {
      var el = e.target; if (!el || !el.matches) return;
      if (el.matches('#ilamKalemGovde input') || el.matches('[data-ik="aciklama"]')) {
        // açıklama elle düzenlendiyse kod değişince üzerine yazılmaz
        if (el.matches('[data-ik="aciklama"]')) { var l = ilamKalemListeleri()[0] || []; if (l[+el.dataset.i]) l[+el.dataset.i].aciklama_elle = true; }
      }
    }, true);
  }

  // ---- diğer kalem tabloları: UYAP kodu seçimi ----
  var TABLOLAR = [
    { govde: "#genelKalemGovde", liste: function () { return typeof ekDurum !== "undefined" ? ekDurum.genelKalemler : []; }, vars: "7168" },
    { govde: "#kiraKalemGovde", liste: function () { return typeof ekDurum !== "undefined" ? ekDurum.kiraKalemler : []; }, vars: "6913" },
    { govde: "#nafakaKalemGovde", liste: function () { return typeof ekDurum !== "undefined" ? ekDurum.nafakaKalemler : []; }, vars: "7172" },
    { govde: "#rehinKalemGovde", liste: function () { return typeof ekDurum !== "undefined" ? ekDurum.rehinKalemler : []; }, vars: "7172" }
  ];
  var MOBIL = [
    { kap: "#mGenelKalemListe", liste: function () { return mobilListe("mGenelKalemListe"); }, vars: "7168", satir: ":scope > div" },
    { kap: "#mKiraKalemListe", liste: function () { return mobilListe("mKiraKalemListe"); }, vars: "6913", satir: ":scope > div" },
    { kap: "#mRehinKalemListe", liste: function () { return mobilListe("mRehinKalemListe"); }, vars: "7172", satir: ":scope > div" },
    { kap: "#mfPanelNafaka", liste: function () { return mobilListe("mfPanelNafaka"); }, vars: "7172", satir: ".mfSatir" }
  ];
  function secenekHtml(kod, vars) {
    var liste = KODLAR.slice();
    if (kod && !AD[kod]) liste.unshift([kod, kod]);
    var h = '<option value="">Varsayılan (' + vars + ")</option>";
    return h + liste.map(function (x) { return '<option value="' + x[0] + '"' + (x[0] === kod ? " selected" : "") + ">" + x[0] + " - " + esc(x[1]) + "</option>"; }).join("");
  }
  function satirKodlariEkle() {
    if (MASAUSTU) {
      TABLOLAR.forEach(function (t) {
        var tb = $(t.govde); if (!tb) return;
        var liste = []; try { liste = t.liste() || []; } catch (e) {}
        $$(":scope > tr", tb).forEach(function (tr, i) {
          var k = liste[i]; if (!k) return;
          var sel = $("select.v139kod", tr);
          if (!sel) {
            var td = document.createElement("td");
            sel = document.createElement("select"); sel.className = "v139kod"; sel.title = "UYAP Kodu";
            td.appendChild(sel); tr.insertBefore(td, tr.lastElementChild);
            sel.addEventListener("input", function (ev) { ev.stopPropagation(); });
            sel.addEventListener("change", function (ev) { ev.stopPropagation(); var kk = (t.liste() || [])[i]; if (kk) { kk.kod = sel.value; kk.kod_elle = !!sel.value; } });
          }
          if (document.activeElement !== sel) { var h = secenekHtml(k.kod || "", t.vars); if (sel.dataset.h !== h) { sel.innerHTML = h; sel.dataset.h = h; } }
        });
        var tablo = tb.closest("table"), bas = tablo && tablo.querySelector("thead tr");
        if (bas && !bas.querySelector(".v139kodBas")) { var th = document.createElement("th"); th.className = "v139kodBas"; th.textContent = "UYAP Kodu"; bas.insertBefore(th, bas.lastElementChild); }
      });
    } else {
      MOBIL.forEach(function (t) {
        var kap = $(t.kap);
        if (!kap) { var b = document.querySelector(t.kap === "#mGenelKalemListe" ? "#mGenelKalemEkleBtn" : "#mKiraKalemEkleBtn"); }
        if (!kap) return;
        var liste = []; try { liste = t.liste() || []; } catch (e) {}
        $$(t.satir, kap).forEach(function (d, i) {
          var k = liste[i]; if (!k) return;
          var sel = $("select.v139kod", d);
          if (!sel) {
            sel = document.createElement("select"); sel.className = "v139kod"; sel.title = "UYAP Kodu";
            d.appendChild(sel);
            sel.addEventListener("input", function (ev) { ev.stopPropagation(); });
            sel.addEventListener("change", function (ev) { ev.stopPropagation(); var kk = (t.liste() || [])[i]; if (kk) { kk.kod = sel.value; kk.kod_elle = !!sel.value; } });
          }
          if (document.activeElement !== sel) { var h = secenekHtml(k.kod || "", t.vars); if (sel.dataset.h !== h) { sel.innerHTML = h; sel.dataset.h = h; } }
        });
      });
    }
    // ilam satırlarında kod notu
    var l0 = ilamKalemListeleri()[0] || [];
    l0.forEach(function (k, i) {
      if (!k) return;
    });
  }

  // ---- XML: seçilen kodları yaz ----
  function kodAdi(kod) { return AD[kod] || ""; }
  function xmlKodUygula(xml) {
    try {
      if (!xml || xml.indexOf("<exchangeData") < 0) return xml;
      var secimler = [];
      if (MASAUSTU) {
        var tur = ""; try { tur = (typeof aktifUstSekmeBul === "function" && aktifUstSekmeBul()) || ""; } catch (e) {}
        if (tur === "genel" && typeof ekDurum !== "undefined") secimler = (ekDurum.genelKalemler || []).filter(function (k) { return k.secili !== false; });
        else if (tur === "kira" && typeof ekDurum !== "undefined") secimler = (ekDurum.kiraKalemler || []).filter(function (k) { return k.secili !== false; });
        else if (tur === "nafaka" && typeof ekDurum !== "undefined") secimler = (ekDurum.nafakaKalemler || []).filter(function (k) { return k.secili !== false; });
        else if (tur === "rehin" && typeof ekDurum !== "undefined") secimler = (ekDurum.rehinKalemler || []).filter(function (k) { return k.secili !== false; });
      } else {
        var t2 = ""; try { t2 = document.querySelector(".sekme-btn.aktif") ? document.querySelector(".sekme-btn.aktif").dataset.tur : ""; } catch (e) {}
        if (t2 === "genel") secimler = mobilListe("mGenelKalemListe");
        else if (t2 === "kira") secimler = mobilListe("mKiraKalemListe");
        else if (t2 === "rehin") secimler = mobilListe("mRehinKalemListe");
        else if (t2 === "nafaka") secimler = mobilListe("mfPanelNafaka");
      }
      if (!secimler.some(function (k) { return k && k.kod; })) return xml;
      var doc = new DOMParser().parseFromString(xml, "application/xml");
      if (doc.querySelector("parsererror")) return xml;
      var ana = $$("alacakKalemi", doc).filter(function (a) { return a.getAttribute("alacakKalemKodTuru") !== "2" && !/^kalem_faiz/.test(a.getAttribute("id") || ""); });
      var n = Math.min(ana.length, secimler.length);
      for (var i = 0; i < n; i++) {
        var k = secimler[i];
        if (k && k.kod) {
          ana[i].setAttribute("alacakKalemKod", k.kod);
          if (kodAdi(k.kod)) ana[i].setAttribute("alacakKalemAdi", kodAdi(k.kod));
        }
      }
      var out = new XMLSerializer().serializeToString(doc);
      if (out.indexOf("<?xml") !== 0) out = '<?xml version="1.0" encoding="utf-8"?>\n' + out;
      return out;
    } catch (e) { console.warn("v139 kod", e); return xml; }
  }

  // ---- okuma kancaları ----
  function okumaKancasi() {
    document.addEventListener("change", function (e) {
      var f = e.target && e.target.files && e.target.files[0];
      if (!f) return;
      var id = e.target.id || "";
      if (!/ilam/i.test(id)) return;
      var imza = (f.name || "") + "|" + (f.size || 0);
      try { var dd = JSON.parse(localStorage.getItem(LS_KOD) || "null"); if (dd && dd.dosya && dd.dosya !== imza) localStorage.removeItem(LS_KOD); } catch (e) {}
      dosyaImza = imza; geriYuklendi = false;
      if (/\.pdf$/i.test(f.name || "") && window.UYAP_V130 && window.UYAP_V130.pdfDosyaMetni) {
        window.UYAP_V130.pdfDosyaMetni(f).then(function (t) {
          metinSon = t || "";
          [800, 2500, 6000, 10000].forEach(function (ms) { setTimeout(function () { okumaSonrasi(metinSon); ilamYenidenCiz(); }, ms); });
        }).catch(function () {});
      } else if (false) {
        f.arrayBuffer().then(function (buf) { return window.pdfjsLib.getDocument({ data: buf }).promise; }).then(async function (doc) {
          var out = [];
          for (var i = 1; i <= doc.numPages; i++) { var tc = await (await doc.getPage(i)).getTextContent(); out.push(tc.items.map(function (it) { return it.str; }).join(" ")); }
          metinSon = out.join("\n");
          [1500, 4000, 8000].forEach(function (ms) { setTimeout(function () { okumaSonrasi(metinSon); ilamYenidenCiz(); }, ms); });
        }).catch(function () {});
      }
    }, true);
  }


  // ---- elle seçilen kodların kalıcılığı (taslak / yeniden yükleme) ----
  var LS_KOD = "uyap_v139_kod";
  var geriYuklendi = false;
  var dosyaImza = "";
  function kodKaydet() {
    try {
      var d = { ilam: [], diger: {}, dosya: dosyaImza || ((JSON.parse(localStorage.getItem(LS_KOD) || "null") || {}).dosya || "") };
      (ilamKalemListeleri()[0] || []).forEach(function (k, i) { if (k && k.kod_elle) d.ilam.push({ i: i, kod: String(k.tur_kodu || k.kod || ""), ackElle: !!(k.aciklama_elle || k._ackElle), aciklama: k.aciklama || "" }); });
      Object.keys(mobilKod).forEach(function (id) { d.diger[id] = mobilKod[id].map(function (k) { return k && k.kod ? k.kod : ""; }); });
      if (MASAUSTU && typeof ekDurum !== "undefined") {
        ["genel", "kira", "nafaka", "rehin"].forEach(function (t) { d.diger[t] = (ekDurum[t + "Kalemler"] || []).map(function (k) { return k && k.kod ? k.kod : ""; }); });
      }
      localStorage.setItem(LS_KOD, JSON.stringify(d));
    } catch (e) {}
  }
  function kodGeriYukle() {
    if (geriYuklendi) return;
    var d = null; try { d = JSON.parse(localStorage.getItem(LS_KOD) || "null"); } catch (e) {}
    if (!d) { geriYuklendi = true; return; }
    var l = ilamKalemListeleri()[0] || [];
    if ((d.ilam || []).length && !l.length) return;
    (d.ilam || []).forEach(function (m) {
      ilamKalemListeleri().forEach(function (lst) { var k = lst[m.i]; if (k && m.kod) { elleSec(k, m.kod); if (m.ackElle) { k.aciklama_elle = true; k.aciklama = m.aciklama; } } });
    });
    Object.keys(d.diger || {}).forEach(function (id) {
      var arr = d.diger[id] || [];
      if (mobilKod[id]) arr.forEach(function (kod, i) { if (kod) { while (mobilKod[id].length <= i) mobilKod[id].push({}); mobilKod[id][i].kod = kod; mobilKod[id][i].kod_elle = true; } });
      else if (MASAUSTU && typeof ekDurum !== "undefined" && ekDurum[id + "Kalemler"]) arr.forEach(function (kod, i) { var k = ekDurum[id + "Kalemler"][i]; if (k && kod) { k.kod = kod; k.kod_elle = true; } });
    });
    geriYuklendi = true;
    if ((d.ilam || []).length) ilamYenidenCiz();
  }
  function arsivKancasi() {
    try {
      if (!window.UYAP_V129 || typeof window.UYAP_V129.arsivEkle !== "function" || window.UYAP_V129.__v139) return;
      var oa = window.UYAP_V129.arsivEkle;
      window.UYAP_V129.arsivEkle = function (kayit) {
        try {
          var kodlar = [];
          if (kayit && kayit.xml) { var re = /alacakKalemKod="(\d+)"/g, m; while ((m = re.exec(kayit.xml))) kodlar.push(m[1]); }
          var elle = (ilamKalemListeleri()[0] || []).some(function (k) { return k && k.kod_elle; });
          kayit = Object.assign({}, kayit || {}, { v139_kalem_kodlari: kodlar, v139_kod_elle: elle });
        } catch (e) {}
        return oa.call(this, kayit);
      };
      window.UYAP_V129.__v139 = true;
    } catch (e) {}
  }
  function baslat() {
    ilamSatirKancasi();
    arsivKancasi();
    okumaKancasi();
    setInterval(function () { kodGeriYukle(); kartSecimiCiz(); satirKodlariEkle(); if (geriYuklendi) kodKaydet(); }, 1200);
    if (!MASAUSTU && window.UYAP_V125 && typeof window.UYAP_V125.mobilXmlIsle === "function" && !window.UYAP_V125.__v139) {
      var om = window.UYAP_V125.mobilXmlIsle;
      window.UYAP_V125.mobilXmlIsle = function (x) { return xmlKodUygula(om.apply(this, arguments)); };
      window.UYAP_V125.__v139 = true;
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { setTimeout(baslat, 500); });
  else setTimeout(baslat, 500);
  window.UYAP_V139 = { okumaSonrasi: okumaSonrasi, ifadeBul: ifadeBul, xmlKodUygula: xmlKodUygula, KODLAR: KODLAR, elleSec: elleSec };
})();
