/* v1.38.0 / PWA v41 — çoklu alacaklı (Masaüstü + Mobil) */
(function () {
  "use strict";
  var MASAUSTU = !!document.getElementById("borclular") && !document.getElementById("borcluListesi");
  var ek = []; // mobil ek alacaklılar
  function $(s, k) { return (k || document).querySelector(s); }
  function $$(s, k) { return Array.prototype.slice.call((k || document).querySelectorAll(s)); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  var KURUM = /limited|ltd|anonim|a\.?\s?ş|şirket|sirket|ticaret|sanayi|bank|belediye|kooperatif|holding|vakf|derne|kurum|müdürl|bakanl/i;

  function tipBul(t) {
    var k = String(t.kimlik || t.tc_vkn || "").replace(/\D/g, "");
    if (t.tip === "kurum" || t.tip === "kisi") { if (k.length === 11) return "kisi"; if (k.length === 10 || k.length === 16) return "kurum"; return t.tip; }
    if (k.length === 11) return "kisi";
    if (k.length === 10 || k.length === 16) return "kurum";
    return KURUM.test(String(t.ad || "").replace(/İ/g, "i").replace(/I/g, "ı")) ? "kurum" : "kisi";
  }
  function adNorm(s) {
    s = String(s || "").toLocaleUpperCase("tr-TR").replace(/[^\wÇĞİÖŞÜ]+/g, " ");
    s = s.replace(/LİMİTED ŞİRKETİ/g, "LTD").replace(/LTD ŞTİ/g, "LTD").replace(/ŞTİ/g, "");
    return s.replace(/\s+/g, " ").trim();
  }
  function ayni(a, b) { a = adNorm(a); b = adNorm(b); return !!a && !!b && (a === b || a.indexOf(b) >= 0 || b.indexOf(a) >= 0); }
  function tarafN(x) {
    if (typeof x === "string") x = { ad: x };
    x = x || {};
    var t = { ad: String(x.ad || x.unvan || x.ad_soyad || "").replace(/^\s*\d\s*[-.)]\s*/, "").replace(/\s+[-–]\s*\d{10,16}\b.*$/, "").trim(), kimlik: String(x.kimlik || x.tc_vkn || "").trim(), mersis: String(x.mersis || ""),
      uets: typeof x.uets === "string" ? x.uets : "", adres: String(x.adres || ""), il: String(x.il || ""), ilce: String(x.ilce || ""), iban: String(x.iban || ""), vergi_dairesi: String(x.vergi_dairesi || "") };
    t.tip = tipBul(Object.assign({}, x, t));
    if (t.tip === "kurum" && !t.mersis && t.kimlik.replace(/\D/g, "").length === 16) t.mersis = t.kimlik;
    return t;
  }
  function listeN(h) { if (h && !Array.isArray(h) && typeof h === "object") h = [h]; return (Array.isArray(h) ? h : []).map(tarafN).filter(function (t) { return t.ad; }); }

  function baslikTaraflari(metin, etiket) {
    // v1.39: PDF metninde etiket ve ad ayrı satırlarda olabilir; ad alt satırlara taşabilir.
    if (!metin) return [];
    var satirlar = String(metin).split(/\r?\n/);
    var dur = /^\s*(?:DAVACI|DAVALI|VEK[İI]L|KARŞI|MÜDAHİL|DAVA\s*[:\-]|KARAR|İHBAR|TALEP|KONU)/i;
    var out = [];
    for (var idx = 0; idx < satirlar.length; idx++) {
      var m = new RegExp("^\\s*(?:" + etiket + ")\\s*(?:[:-]\\s*(.*))?$", "i").exec(satirlar[idx]);
      if (!m) continue;
      var ilk = (m[1] || "").trim();
      var j = idx + 1;
      if (!ilk) {
        while (j < satirlar.length && !satirlar[j].trim()) j++;
        if (j >= satirlar.length) continue;
        ilk = satirlar[j].replace(/^\s*[:-]\s*/, "").trim();
        j++;
      }
      if (!ilk) continue;
      var parcalar = [ilk], devam = [ilk];
      for (var q = j; q < satirlar.length; q++) {
        var s = satirlar[q].trim();
        if (!s) continue;
        if (dur.test(s)) break;
        if (/^\d\s*[-.)]\s*\S/.test(s)) { parcalar.push(s.replace(/^\d\s*[-.)]\s*/, "")); devam = [parcalar[parcalar.length - 1]]; }
        else if (/^[A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜ /._-]{1,35}\s*:/.test(s) || /^(?:ESAS(?: NO)?|KARAR(?: NO| TARİHİ)?|ADRES|DOSYA(?: NO)?|HAKİM|KATİP|TALEP|KONU|MAHKEME|TARİH|HÜKÜM|AÇIKLAMA)$/i.test(s)) break;
        else if (devam && !/^[-–]\s*\d/.test(s) && devam.length < 5 && !/\d{10,}/.test(devam[devam.length - 1])) { devam.push(s); parcalar[parcalar.length - 1] = devam.join(" "); }
        else break;
      }
      parcalar.forEach(function (p) {
        p = p.replace(/^\s*\d\s*[-.)]\s*/, "");
        p.split(/\s+ve\s+(?=[A-ZÇĞİÖŞÜ])/).forEach(function (ad) {
          ad = ad.split(/\s+[-–]\s+|\s+\[|\s+-\d/)[0].replace(/\s+\d{10,16}\b.*$/, "").replace(/^[\s\-–,]+|[\s\-–,]+$/g, "").replace(/\s+/g, " ");
          if (ad.length >= 3) out.push(tarafN({ ad: ad }));
        });
      });
    }
    return out;
  }

  function cokluTaraflar(sonuc, yerel, metin) {
    sonuc = sonuc || {};
    yerel = yerel || {};
    var tur = String(sonuc.tazminat_ilam_turu || yerel.tazminat_ilam_turu || "");
    var cikti = {};
    [["davaci", "davacilar", "DAVACI(?:LAR)?"], ["davali", "davalilar", "DAVALI(?:LAR)?"]].forEach(function (g) {
      var liste = [];
      var ilk = tarafN(sonuc[g[0]] || {});
      if (ilk.ad) liste.push(ilk);
      var aday = listeN(sonuc[g[1]]).concat(listeN(yerel[g[1]]), baslikTaraflari(metin || "", g[2]));
      if (["170", "68a", "169a"].indexOf(tur) >= 0) {
        if (g[0] === "davaci") aday = aday.concat(listeN(sonuc.takip_borclular || yerel.takip_borclular));
        else {
          var ta = sonuc.takip_alacakli || yerel.takip_alacakli;
          if (ta) aday = aday.concat(String(ta).split(/\s+ve\s+/).map(tarafN).filter(function (t) { return t.ad; }));
        }
      }
      // Başlıkta açıkça yazılı taraflar esas alınır: birleştirilmiş davacıları ayır,
      // başka tarafın adının karıştığı kayıtları temizle.
      var baslik = baslikTaraflari(metin || "", g[2]);
      var karsiBaslik = baslikTaraflari(metin || "", g[0] === "davaci" ? "DAVALI(?:LAR)?" : "DAVACI(?:LAR)?");
      if (baslik.length) {
        var temizle = function (x) {
          if (!x || !x.ad) return [x];
          var nx = adNorm(x.ad);
          var es = baslik.filter(function (h) { return nx.indexOf(adNorm(h.ad)) >= 0; });
          var ks = karsiBaslik.filter(function (h) {
            var full = adNorm(h.ad);
            var prefix = full.split(" ").slice(0, 3).join(" ");
            return full.length >= 5 && (nx.indexOf(full) >= 0 || (prefix.split(" ").length === 3 && nx.indexOf(prefix) >= 0));
          });
          if (es.length > 1) return es.map(function (h) { return Object.assign({}, h); });
          if (es.length === 1 && ks.length) return [Object.assign({}, es[0])];
          // Başlıkta eksik olmayan bir ünvan varken, ona başka tarafın parçası eklenmiş olabilir.
          var ilkHarfler = baslik.find(function (h) {
            var hn = adNorm(h.ad).split(" ").slice(0, 3).join(" ");
            return hn.split(" ").length === 3 && nx.indexOf(hn) === 0;
          });
          if (ilkHarfler && ks.length) return [Object.assign({}, ilkHarfler)];
          if (ks.length && !es.length) {
            // Başlıkta tek bir karşı taraf yoksa ve bu kayıt bütünüyle karşı tarafla kirlenmişse atılır.
            var own = baslik.length === 1 ? baslik[0] : null;
            if (own && nx.indexOf(adNorm(own.ad).split(" ")[0]) === 0) return [Object.assign({}, own)];
            return [];
          }
          return [x];
        };
        var yeniIlk = [];
        liste.forEach(function (x) { yeniIlk = yeniIlk.concat(temizle(x)); });
        liste = yeniIlk;
        var yeniAday = [];
        aday.forEach(function (x) { yeniAday = yeniAday.concat(temizle(x)); });
        aday = yeniAday;
      }
      var karsi = tarafN(sonuc[g[0] === "davaci" ? "davali" : "davaci"] || {});
      if (karsiBaslik && karsiBaslik.length && karsi.ad) {
        var kn = adNorm(karsi.ad);
        var karsiKirli = baslik.some(function (h) { return kn.indexOf(adNorm(h.ad)) >= 0; });
        if (karsiKirli) karsi = Object.assign({}, karsiBaslik[0]);
      }
      aday.forEach(function (a) {
        if (!a.ad || (karsi.ad && ayni(a.ad, karsi.ad))) return;
        var mev = null;
        for (var i = 0; i < liste.length; i++) if (ayni(liste[i].ad, a.ad)) { mev = liste[i]; break; }
        if (!mev) liste.push(a);
        else {
          ["kimlik", "mersis", "adres", "il", "ilce"].forEach(function (k) { if (!mev[k] && a[k]) mev[k] = a[k]; });
          var nm = adNorm(mev.ad), na = adNorm(a.ad);
          if (na.length > nm.length && na.indexOf(nm) >= 0) { mev.ad = a.ad; if (a.tip === "kurum") mev.tip = "kurum"; }
        }
      });
      var karsilar = [karsi].concat(listeN(sonuc[g[0] === "davaci" ? "davalilar" : "davacilar"]), baslikTaraflari(metin || "", g[0] === "davaci" ? "DAVALI(?:LAR)?" : "DAVACI(?:LAR)?"));
      var karsiIcerir = function (nx) {
        return karsilar.some(function (z) { var nz = adNorm(z.ad); return nz && nz.length >= 5 && nz !== nx && nx.indexOf(nz) >= 0; });
      };
      cikti[g[1]] = liste.filter(function (x) {
        var nx = adNorm(x.ad);
        return !(karsiIcerir(nx) && liste.some(function (y) { return y !== x && !karsiIcerir(adNorm(y.ad)); }));
      });
      cikti[g[0] + "_karsi"] = karsilar;
    });
    [["davaci", "davacilar", "davalilar"], ["davali", "davalilar", "davacilar"]].forEach(function (g) {
      var tek = sonuc[g[0]], lst = cikti[g[1]] || [];
      if (tek && typeof tek === "object" && lst.length) {
        var nt = adNorm(tek.ad);
        if (nt && !lst.some(function (x) { return adNorm(x.ad) === nt; }) && (cikti[g[2]] || []).some(function (z) { var nz = adNorm(z.ad); return nz && nz.length >= 5 && nt.indexOf(nz) >= 0; })) {
          tek.ad = lst[0].ad; if (lst[0].tip) tek.tip = lst[0].tip;
        }
      }
    });
    [["davacilar", "DAVACI(?:LAR)?"], ["davalilar", "DAVALI(?:LAR)?"]].forEach(function (g) {
      var bas = baslikTaraflari(metin || "", g[1]);
      if (bas.length < 1 || !cikti[g[0]]) return;
      var sira = function (x) { for (var i = 0; i < bas.length; i++) if (ayni(bas[i].ad, x.ad)) return i; return 99; };
      cikti[g[0]] = cikti[g[0]].map(function (x, i) { return [x, i]; }).sort(function (a, b) { return (sira(a[0]) - sira(b[0])) || (a[1] - b[1]); }).map(function (z) { return z[0]; });
    });
    if (cikti.davacilar && cikti.davacilar.length && sonuc.davaci && typeof sonuc.davaci === "object" && !ayni(sonuc.davaci.ad, cikti.davacilar[0].ad)) {
      var ilkD = cikti.davacilar[0];
      sonuc.davaci = Object.assign({}, ilkD);
    }
    [["davali", "davalilar"], ["davaci", "davacilar"]].forEach(function (g) {
      var tek = sonuc[g[0]], lst = cikti[g[1]] || [];
      if (!tek || typeof tek !== "object" || !lst.length) return;
      var nt = adNorm(tek.ad);
      var tam = lst.find(function (x) { var nx = adNorm(x.ad); return nt && nx.length > nt.length && nx.indexOf(nt) >= 0; });
      if (tam) { tek.ad = tam.ad; tek.tip = tam.tip; }
      else if (lst.some(function (x) { return adNorm(x.ad) === nt; }) && tek.tip !== "kurum" && lst.find(function (x) { return adNorm(x.ad) === nt; }).tip === "kurum") tek.tip = "kurum";
    });
    [["davaci", "davacilar", "DAVACI(?:LAR)?"], ["davali", "davalilar", "DAVALI(?:LAR)?"]].forEach(function (g) {
      var bas = baslikTaraflari(metin || "", g[2]), lst = cikti[g[1]] || [];
      if (!bas.length || !lst.length) return;
      var tek = sonuc[g[0]];
      if (!tek || typeof tek !== "object") return;
      var tn = adNorm(tek.ad);
      var exact = lst.some(function (x) { return adNorm(x.ad) === tn; });
      if (!exact) {
        var h = bas.find(function (b) { return tn.indexOf(adNorm(b.ad)) >= 0 || tn.indexOf(adNorm(b.ad).split(" ").slice(0, 3).join(" ")) === 0; });
        var found = h && lst.find(function (x) { return adNorm(x.ad) === adNorm(h.ad); });
        sonuc[g[0]] = Object.assign({}, found || lst[0]);
      }
    });
    sonuc.davacilar = cikti.davacilar;
    sonuc.davalilar = cikti.davalilar;
    return sonuc;
  }

  // ---------------- ek alacaklı listesi (platform bağımsız okuma) ----------------
  function ekAlacaklilar() {
    if (MASAUSTU) {
      try { return (typeof ekAlacakliTopla === "function" ? ekAlacakliTopla() : []).filter(function (a) { return String(a.ad || "").trim(); }); } catch (e) { return []; }
    }
    ekTopla();
    return ek.filter(function (a) { return String(a.ad || "").trim(); });
  }
  function ilkAlacakli() {
    if (MASAUSTU) { try { return tarafTopla("alacakli"); } catch (e) { return {}; } }
    try { var f = window.UYAP_BRIDGE && window.UYAP_BRIDGE.formuTopla ? window.UYAP_BRIDGE.formuTopla() : null; return (f && f.alacakli) || { ad: ($("#al_ad") || {}).value || "" }; } catch (e) { return {}; }
  }
  function tumAlacaklilar() { return [ilkAlacakli()].concat(ekAlacaklilar()); }

  // ---------------- Mobil kartlar ----------------
  function ekTopla() {
    if (MASAUSTU) return;
    $$("#ekAlacaklilar .ek-al-kart").forEach(function (c, i) {
      if (!ek[i]) ek[i] = {};
      ["tip", "ad", "kimlik", "mersis", "vergi_dairesi", "il", "ilce", "adres", "uets", "iban"].forEach(function (k) {
        var el = $(".ea-" + k, c); if (el) ek[i][k] = el.value.trim();
      });
    });
  }
  function mobilCiz() {
    var kap = $("#ekAlacaklilar"); if (!kap) return;
    kap.innerHTML = ek.map(function (a, i) {
      var kurum = a.tip === "kurum";
      var id = function (k) { return ' id="alEk_' + i + "_" + k + '"'; };
      return '<div class="alt-kart ek-al-kart" data-ek-alacakli="' + i + '"><div class="alt-baslik"><span>Alacaklı ' + (i + 2) + '</span><button type="button" class="btn-mini kirmizi ea-sil">Sil</button></div>'
        + '<div class="izgara2"><div class="alan"><label>Alacaklı Türü</label><select class="ea-tip"' + id("tip") + '><option value="kisi"' + (!kurum ? " selected" : "") + '>Gerçek Kişi (TC)</option><option value="kurum"' + (kurum ? " selected" : "") + '>Şirket / Kurum (VKN + MERSİS)</option></select></div>'
        + '<div class="alan"><label>' + (kurum ? "VKN (10 Hane)" : "TC Kimlik (11 Hane)") + '</label><input type="text" inputmode="numeric" class="ea-kimlik"' + id("kimlik") + ' value="' + esc(a.kimlik) + '" maxlength="' + (kurum ? 10 : 11) + '"></div></div>'
        + '<div class="alan" style="margin-top:8px"><label>' + (kurum ? "Tam MERSİS Ünvanı *" : "Ad Soyad *") + '</label><input type="text" class="ea-ad"' + id("ad") + ' value="' + esc(a.ad) + '"></div>'
        + (kurum ? '<div class="izgara2" style="margin-top:8px"><div class="alan"><label>MERSİS No (16 Hane)</label><input type="text" inputmode="numeric" class="ea-mersis"' + id("mersis") + ' value="' + esc(a.mersis) + '" maxlength="16"></div><div class="alan"><label>Vergi Dairesi</label><input type="text" class="ea-vergi_dairesi"' + id("vd") + ' value="' + esc(a.vergi_dairesi) + '"></div></div>' : '<input type="hidden" class="ea-mersis"><input type="hidden" class="ea-vergi_dairesi">')
        + '<div class="izgara2" style="margin-top:8px"><div class="alan"><label>İl</label><input type="text" class="ea-il"' + id("il") + ' value="' + esc(a.il) + '" placeholder="Örn: ANTALYA"></div><div class="alan"><label>İlçe</label><input type="text" class="ea-ilce"' + id("ilce") + ' value="' + esc(a.ilce) + '" placeholder="Örn: ALANYA"></div></div>'
        + '<div class="alan" style="margin-top:8px"><label>Adres</label><input type="text" class="ea-adres"' + id("adres") + ' value="' + esc(a.adres) + '" placeholder="Mahalle, Cadde, No..."></div>'
        + '<div class="alan" style="margin-top:8px"><label>PTT UETS Adresi</label><input type="text" class="ea-uets"' + id("uets") + ' maxlength="25" value="' + esc(a.uets) + '" placeholder="Örn: 11111-22222-33333"></div>'
        + '<div class="alan" style="margin-top:8px"><label>Alacaklı IBAN (TR... 26 Hane)</label><input type="text" class="ea-iban"' + id("iban") + ' maxlength="32" value="' + esc(a.iban) + '" placeholder="TR00 0000 0000 0000 0000 0000 00"></div>'
        + '</div>';
    }).join("");
    $$("#ekAlacaklilar .ea-sil").forEach(function (b, i) { b.addEventListener("click", function () { ekTopla(); ek.splice(i, 1); mobilCiz(); }); });
    $$("#ekAlacaklilar .ea-tip").forEach(function (s) { s.addEventListener("change", function () { ekTopla(); mobilCiz(); }); });
  }
  function mobilKur() {
    if (MASAUSTU || $("#alacakliEkleBtn")) return;
    var alAd = $("#al_ad"); if (!alAd) return;
    var kart = alAd.closest(".kart"); if (!kart) return;
    var d = document.createElement("div");
    d.innerHTML = '<div id="ekAlacaklilar"></div><div style="margin-top:8px"><button type="button" class="btn-mini" id="alacakliEkleBtn">➕ Alacaklı Ekle</button></div>';
    kart.appendChild(d);
    $("#alacakliEkleBtn").addEventListener("click", function () { ekTopla(); ek.push(tarafN({ tip: "kisi", ad: "" })); ek[ek.length - 1].ad = ""; mobilCiz(); });
  }
  function ekAyarla(liste) {
    liste = (liste || []).map(tarafN);
    if (MASAUSTU) { if (typeof ekAlacaklilariAyarla === "function") ekAlacaklilariAyarla(liste); return; }
    ek = liste; mobilCiz();
  }

  // ---------------- Mobil ilam: tüm davacı / davalılar ----------------
  function mobilIlamTaraflar(st, metin, yerel) {
    cokluTaraflar(st, yerel || {}, metin || "");
    mobilTarafSecUygula(st);
  }
  function mobilTarafSecUygula(st) {
    if (!st) return;
    var alListe = (st.taraf === "davali" ? st.davalilar : st.davacilar) || [];
    var boListe = (st.taraf === "davali" ? st.davacilar : st.davalilar) || [];
    var ilkAd = ($("#al_ad") || {}).value || (alListe[0] && alListe[0].ad) || "";
    ekAyarla(alListe.slice(1).filter(function (x) { return x && x.ad && !ayni(x.ad, ilkAd); }));
    if (window.UYAP_BRIDGE && window.UYAP_BRIDGE.borclularTopla) {
      try {
        var kartlarB = $$("#borcluListesi .alt-kart");
        for (var bi = kartlarB.length - 1; bi >= 1; bi--) {
          var bad = (($(".br-ad", kartlarB[bi]) || {}).value || "");
          if (bad && alListe.some(function (a) { return a && a.ad && ayni(a.ad, bad); }) && !boListe.some(function (b) { return b && b.ad && ayni(b.ad, bad); })) {
            var sb = $(".br-sil", kartlarB[bi]); if (sb) sb.click();
          }
        }
      } catch (e) { console.warn("v138 borçlu", e); }
    }
    if (boListe.length > 1 && window.UYAP_BRIDGE) {
      var mevcut = [];
      try { mevcut = (window.UYAP_BRIDGE.formuTopla().borclular || []); } catch (e) {}
      boListe.slice(1).forEach(function (b) {
        if (!b || !b.ad || mevcut.some(function (x) { return ayni(x.ad, b.ad); })) return;
        var btn = $("#borcluEkleBtn"); if (btn) btn.click();
        var kartlar = $$("#borcluListesi .alt-kart");
        var c = kartlar[kartlar.length - 1]; if (!c) return;
        var set = function (cls, v) { var el = $("." + cls, c); if (el && v) { el.value = v; el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("change", { bubbles: true })); } };
        set("br-tip", b.tip === "kurum" ? "kurum" : "kisi");
        var tipEl = $(".br-tip", c); if (tipEl) tipEl.dispatchEvent(new Event("change", { bubbles: true }));
        c = $$("#borcluListesi .alt-kart")[kartlar.length - 1] || c;
        set("br-ad", b.ad); set("br-kimlik", b.kimlik); set("br-mersis", b.mersis); set("br-adres", b.adres); set("br-il", b.il); set("br-ilce", b.ilce);
        mevcut.push(b);
      });
    }
  }

  // ---------------- XML: ek alacaklı tarafları ----------------
  function xmlCokluAlacakli(xml) {
    try {
      var ekler = ekAlacaklilar();
      if (!xml || !ekler.length || xml.indexOf("<exchangeData") < 0) return xml;
      var doc = new DOMParser().parseFromString(xml, "application/xml");
      if (doc.querySelector("parsererror")) return xml;
      var degisti = false;
      $$("dosya", doc).forEach(function (dosya) {
        var ilk = null;
        $$(":scope > taraf", dosya).forEach(function (t) { var r = t.querySelector("rolTur"); if (!ilk && r && r.getAttribute("rolID") === "21") ilk = t; });
        if (!ilk) return;
        var ilkId = ilk.getAttribute("id");
        var vekilRefs = $$(":scope > ref", ilk).filter(function (r) { return r.getAttribute("to") === "VekilKisi"; });
        var sablonKisi = ilk.querySelector("kisiTumBilgileri") ? "kisi" : "kurum";
        var yeniIdler = [];
        var son = ilk;
        ekler.forEach(function (a, n) {
          var tid = "taraf_ek" + (n + 1);
          while (doc.getElementById && doc.getElementById(tid)) tid += "x";
          var t = doc.createElement("taraf"); t.setAttribute("id", tid);
          var kk = doc.createElement("kisiKurumBilgileri"); kk.setAttribute("id", "kk_" + tid); kk.setAttribute("ad", a.ad);
          var tip = tipBul(a);
          if (tip === "kurum") {
            var ku = doc.createElement("kurum"); ku.setAttribute("id", "kurum_" + tid); ku.setAttribute("kurumAdi", a.ad);
            if (a.kimlik) ku.setAttribute("vergiNo", a.kimlik);
            var mer = a.mersis || (String(a.kimlik || "").replace(/\D/g, "").length === 16 ? a.kimlik : "");
            if (mer) ku.setAttribute("mersisNo", mer);
            if (sablonKisi === "kurum") { var sk = ilk.querySelector("kurum"); if (sk && sk.getAttribute("vergiDairesi")) ku.setAttribute("vergiDairesi", a.vergi_dairesi || sk.getAttribute("vergiDairesi")); ku.setAttribute("kamuOzel", "O"); ku.setAttribute("harcDurumu", "1"); }
            kk.appendChild(ku);
          } else {
            var p = String(a.ad).trim().split(/\s+/);
            var ki = doc.createElement("kisiTumBilgileri"); ki.setAttribute("id", "kisi_" + tid);
            if (a.kimlik) ki.setAttribute("tcKimlikNo", a.kimlik);
            ki.setAttribute("adi", p.slice(0, -1).join(" ") || p[0]); if (p.length > 1) ki.setAttribute("soyadi", p[p.length - 1]);
            ki.setAttribute("cinsiyeti", "E");
            kk.appendChild(ki);
          }
          var adr = String(a.adres || "");
          if (window.UYAP_UETS) adr = window.UYAP_UETS.birlestir(adr, a.uets || "");
          else if (a.uets) adr = (adr ? adr + " " : "") + a.uets;
          if (adr || a.il) {
            var ad = doc.createElement("adres"); ad.setAttribute("id", "adr_" + tid); ad.setAttribute("adres", adr);
            ad.setAttribute("adresTuru", tip === "kurum" ? "ADRTR00002" : "ADRTR00001");
            ad.setAttribute("adresTuruAciklama", tip === "kurum" ? "Yurt İçi İşyeri Adresi" : "Yurt İçi İkametgah Adresi");
            if (a.il) ad.setAttribute("il", a.il); if (a.ilce) ad.setAttribute("ilce", a.ilce);
            kk.appendChild(ad);
          }
          t.appendChild(kk);
          var rol = doc.createElement("rolTur"); rol.setAttribute("rolID", "21"); rol.setAttribute("Rol", "ALACAKLI"); t.appendChild(rol);
          var ib = doc.createElement("iban"); ib.setAttribute("no", String(a.iban || "").replace(/\s+/g, "")); t.appendChild(ib);
          vekilRefs.forEach(function (r) { t.appendChild(r.cloneNode(true)); });
          son.parentNode.insertBefore(t, son.nextSibling); son = t;
          yeniIdler.push(tid);
        });
        $$("alacakKalemi", dosya).forEach(function (k) {
          var bagli = $$(":scope > ref", k).some(function (r) { return r.getAttribute("to") === "taraf" && r.getAttribute("id") === ilkId; });
          if (bagli) yeniIdler.forEach(function (nid) { var r = doc.createElement("ref"); r.setAttribute("id", nid); r.setAttribute("to", "taraf"); k.appendChild(r); });
        });
        degisti = true;
      });
      if (!degisti) return xml;
      var out = new XMLSerializer().serializeToString(doc);
      if (out.indexOf("<?xml") !== 0) out = '<?xml version="1.0" encoding="utf-8"?>\n' + out;
      return out;
    } catch (e) { console.warn("v138 çoklu alacaklı xml", e); return xml; }
  }

  // ---------------- Önizleme / arşiv / dilekçe ----------------
  function ekAdlar() { return ekAlacaklilar().map(function (a) { return a.ad; }); }
  function arsivSar() {
    var V = window.UYAP_V129;
    if (!V || typeof V.arsivEkle !== "function" || V.__v138) return;
    var orig = V.arsivEkle;
    V.arsivEkle = function (k) {
      try {
        var ea = ekAlacaklilar();
        if (k && ea.length) {
          k.alacaklilar = tumAlacaklilar();
          var ad = (k.alacakli && k.alacakli.ad) || "";
          var eksik = ea.map(function (a) { return a.ad; }).filter(function (n) { return ad.indexOf(n) < 0; });
          if (eksik.length) k.alacakli = Object.assign({}, k.alacakli || {}, { ad: [ad].concat(eksik).filter(Boolean).join(" ve ") });
        }
      } catch (e) {}
      return orig.apply(this, arguments);
    };
    V.__v138 = true;
  }
  function dilekceSar() {
    if (!window.UYAP_V129) return;
    // dilekçe verisi arşiv kaydından gelir; kayıt adı zaten tüm alacaklıları içerir.
  }

  // ---------------- Taslak geri yükleme ----------------
  function taslakSar() {
    // v125 taslak alanları id / data-alan ile eşler; ek kartlar geri yüklemeden ÖNCE oluşturulmalı.
    var sayi = 0;
    try {
      var t = JSON.parse(localStorage.getItem("uyap_v125_taslak_oto") || "null");
      (t && t.alanlar || []).forEach(function (a) {
        var m = String(a.k || "").match(MASAUSTU ? /^alan:alacakliEk(\d+)\.ad:/ : /^id:alEk_(\d+)_ad$/);
        if (m && String(a.v || "").trim()) sayi = Math.max(sayi, Number(m[1]) + 1);
      });
    } catch (e) {}
    if (sayi > 0 && !ekAlacaklilar().length) {
      var liste = []; for (var i = 0; i < sayi; i++) liste.push({ tip: "kisi", ad: "" });
      if (MASAUSTU && typeof ekAlacaklilariAyarla === "function") { ekAlacaklilariAyarla(liste); }
      else if (!MASAUSTU) { ek = liste; mobilCiz(); }
    }
  }

  function baslat() {
    mobilKur();
    arsivSar();
    setTimeout(taslakSar, 0);
    if (!MASAUSTU) {
      // Mobil XML üretimi: tüm yollar
      if (window.UYAP_V125 && typeof window.UYAP_V125.mobilXmlIsle === "function" && !window.UYAP_V125.__v138) {
        var om = window.UYAP_V125.mobilXmlIsle;
        window.UYAP_V125.mobilXmlIsle = function (x) { return xmlCokluAlacakli(om.apply(this, arguments)); };
        window.UYAP_V125.__v138 = true;
      }
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { setTimeout(baslat, 300); });
  else setTimeout(baslat, 300);
  setTimeout(arsivSar, 2500);

  window.UYAP_V138 = { cokluTaraflar: cokluTaraflar, mobilIlamTaraflar: mobilIlamTaraflar, mobilTarafSecUygula: mobilTarafSecUygula,
    ekAlacaklilar: ekAlacaklilar, tumAlacaklilar: tumAlacaklilar, xmlCokluAlacakli: xmlCokluAlacakli, ekAyarla: ekAyarla, ekAdlar: ekAdlar };
})();
