/* v1.36.0 / Mobil PWA v39 ortak katman (masaüstü + mobil)
 * 1) Yüklemeden önce kontrol raporu (engellemez)
 * 2) Zamanaşımı ve süre uyarısı (yalnızca bilgilendirme)
 * 3) Mükerrer takip uyarısı (yerel arşiv)
 * 4) Otomatik yedekleme / yedekten geri yükleme
 * 5) Çevrimdışı çalışma bildirimi
 */
(function (root) {
  "use strict";
  if (typeof document === "undefined" || root.UYAP_V136) return;
  var MASAUSTU = !document.querySelector('.sekme-btn[data-tur]');
  var GUN = 86400000;

  function $(s, k) { return (k || document).querySelector(s); }
  function $$(s, k) { return Array.prototype.slice.call((k || document).querySelectorAll(s)); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function deger(el) { return el ? String(el.value || "").trim() : ""; }
  function rakam(s) { return String(s || "").replace(/\D/g, ""); }
  function gorunur(el) { return !!(el && el.getClientRects && el.getClientRects().length); }

  // ---------------- doğrulama ----------------
  function tcGecerli(tc) {
    tc = rakam(tc);
    if (!/^[1-9]\d{10}$/.test(tc)) return false;
    var d = tc.split("").map(Number);
    var d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10;
    if (d10 < 0) d10 += 10;
    return d10 === d[9] && d.slice(0, 10).reduce(function (a, b) { return a + b; }, 0) % 10 === d[10];
  }
  function vknGecerli(v) {
    v = rakam(v);
    if (!/^\d{10}$/.test(v)) return false;
    var d = v.split("").map(Number), toplam = 0;
    for (var i = 0; i < 9; i++) {
      var tmp = (d[i] + 9 - i) % 10;
      var katki = tmp === 0 ? 0 : (tmp * Math.pow(2, 9 - i)) % 9;
      if (tmp !== 0 && katki === 0) katki = 9;
      toplam += katki;
    }
    return (10 - (toplam % 10)) % 10 === d[9];
  }
  function ibanGecerli(v) {
    var s = String(v || "").replace(/\s+/g, "").toUpperCase();
    if (!/^TR\d{24}$/.test(s)) return false;
    var y = s.slice(4) + s.slice(0, 4), n = "";
    for (var i = 0; i < y.length; i++) { var c = y[i]; n += /[A-Z]/.test(c) ? String(c.charCodeAt(0) - 55) : c; }
    var rem = 0;
    for (var j = 0; j < n.length; j++) rem = (rem * 10 + Number(n[j])) % 97;
    return rem === 1;
  }
  function mersisGecerli(m) { return /^\d{16}$/.test(rakam(m)) && rakam(m) === String(m || "").replace(/\s+/g, ""); }

  function tarihCoz(s) {
    s = String(s || "").trim();
    var m = s.match(/^(\d{1,2})[\/.\-](\d{1,2})[\/.\-](\d{4})$/);
    if (!m) { var iso = s.match(/^(\d{4})-(\d{2})-(\d{2})/); if (!iso) return null; m = [null, iso[3], iso[2], iso[1]]; }
    var g = +m[1], a = +m[2], y = +m[3];
    var d = new Date(Date.UTC(y, a - 1, g));
    if (d.getUTCFullYear() !== y || d.getUTCMonth() !== a - 1 || d.getUTCDate() !== g) return { gecersiz: true, metin: s };
    return { t: d.getTime(), metin: s };
  }
  function tarihTr(t) { var d = new Date(t); return String(d.getUTCDate()).padStart(2, "0") + "/" + String(d.getUTCMonth() + 1).padStart(2, "0") + "/" + d.getUTCFullYear(); }
  function bugunT() { var d = new Date(); return Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()); }
  function yilEkle(t, n) { var d = new Date(t); var g = d.getUTCDate(); d.setUTCFullYear(d.getUTCFullYear() + n); if (d.getUTCDate() !== g) d.setUTCDate(0); return d.getTime(); }
  function ayEkle(t, n) { var d = new Date(t); var g = d.getUTCDate(); d.setUTCDate(1); d.setUTCMonth(d.getUTCMonth() + n); var son = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate(); d.setUTCDate(Math.min(g, son)); return d.getTime(); }
  function sayiOku(s) {
    s = String(s == null ? "" : s).trim().replace(/\s/g, "");
    if (!s) return null;
    if (s.indexOf(",") >= 0 && s.indexOf(".") >= 0) s = s.lastIndexOf(",") > s.lastIndexOf(".") ? s.replace(/\./g, "").replace(",", ".") : s.replace(/,/g, "");
    else if (s.indexOf(",") >= 0) s = s.replace(",", ".");
    else if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, "");
    var f = Number(s);
    return isFinite(f) ? f : null;
  }
  function katla(s) {
    return String(s || "").toLocaleUpperCase("tr-TR").replace(/İ/g, "I").replace(/Ş/g, "S").replace(/Ğ/g, "G").replace(/Ü/g, "U").replace(/Ö/g, "O").replace(/Ç/g, "C").replace(/[^A-Z0-9 ]/g, " ").replace(/\s+/g, " ").trim();
  }

  // ---------------- form okuma ----------------
  function aktifTur() {
    if (!MASAUSTU) { var b = $(".sekme-btn.aktif"); return b ? b.dataset.tur : "bono"; }
    try { if (typeof aktifUstSekmeBul === "function") { var t = aktifUstSekmeBul(); if (t) return t; } } catch (e) {}
    try { if (typeof durum !== "undefined" && durum.aktifSekme) return durum.aktifSekme; } catch (e) {}
    var st = $('[data-alan="senet.tur"]');
    return st && st.value ? st.value : "bono";
  }
  function takipTarihi(tur) {
    if (!MASAUSTU) return deger($("#takipTarihi"));
    var id = { ilam: "ilam_takip_tarihi", kira: "kira_takip_tarihi", nafaka: "naf_takip_tarihi", genel: "genel_takip_tarihi", rehin: "rehin_takip_tarihi" }[tur] || "takip";
    return deger(document.getElementById(id)) || deger($("#takip"));
  }
  function tarafTipi(tip, kimlik, mersis, ad) {
    if (tip === "kurum" || tip === "tuzel") return "kurum";
    if (tip === "kisi") return "kisi";
    var k = rakam(kimlik);
    if (rakam(mersis).length === 16 || k.length === 10) return "kurum";
    if (k.length === 11) return "kisi";
    if (/LİMİTED|LIMITED|LTD|A\.?\s?Ş|ANONİM|ŞİRKET|BANK|KOOPERATİF|BELEDİYE/i.test(ad || "")) return "kurum";
    return "";
  }
  function taraflar() {
    var out = [];
    if (MASAUSTU) {
      var onekler = ["alacakli"];
      $$("[data-alan]").forEach(function (el) {
        var m = (el.getAttribute("data-alan") || "").match(/^(borclu\d+)\.ad$/);
        if (m && onekler.indexOf(m[1]) < 0) onekler.push(m[1]);
        var m2 = (el.getAttribute("data-alan") || "").match(/^(alacakliEk\d+)\.ad$/);
        if (m2 && onekler.indexOf(m2[1]) < 0) onekler.push(m2[1]);
      });
      onekler.forEach(function (o) {
        var al = function (a) { return deger($('[data-alan="' + o + "." + a + '"]')); };
        var el = $('[data-alan="' + o + '.ad"]');
        if (!el) return;
        out.push({ rol: o === "alacakli" ? "Alacaklı" : (o.indexOf("alacakliEk") === 0 ? "Alacaklı " + (Number(o.replace("alacakliEk", "")) + 2) : "Borçlu ") + (Number(o.replace("borclu", "")) + 1), ad: al("ad"), tip: al("tip"), kimlik: al("kimlik"), mersis: al("mersis"), iban: al("iban") });
      });
    } else {
      out.push({ rol: "Alacaklı", ad: deger($("#al_ad")), tip: deger($("#al_tip")), kimlik: deger($("#al_kimlik")), mersis: deger($("#al_mersis")), iban: deger($("#al_iban")) });
      $$("#ekAlacaklilar .ea-ad").forEach(function (el, i) {
        var kap = el.closest(".ek-al-kart");
        var al = function (c) { var e = kap ? $("." + c, kap) : null; return deger(e); };
        out.push({ rol: "Alacaklı " + (i + 2), ad: deger(el), tip: al("ea-tip"), kimlik: al("ea-kimlik"), mersis: al("ea-mersis"), iban: al("ea-iban") });
      });
      $$("#borcluListesi .br-ad").forEach(function (el, i) {
        var kap = el.closest("[data-i], .borclu-kart, .kart") || el.parentElement.parentElement;
        var al = function (c) { var e = kap ? $("." + c, kap) : null; return deger(e); };
        out.push({ rol: "Borçlu " + (i + 1), ad: deger(el), tip: al("br-tip"), kimlik: al("br-kimlik"), mersis: al("br-mersis"), iban: "" });
      });
    }
    return out;
  }
  function senetler(tur) {
    var out = [];
    if (!["bono", "cek", "adi"].includes(tur)) return out;
    if (MASAUSTU) {
      var al = function (a) { return deger($('[data-alan="senet.' + a + '"]')); };
      out.push({ tutar: al("tutar"), para: (al("para") || "TL").toUpperCase(), tanzim: al("tanzim"), vade: al("vade"), ibraz: al("ibraz_tarihi"), yer: al("tanzim_yeri"), odemeYeri: al("odeme_yeri") });
      $$("[data-ek-alan], .ekBono, .ek-bono").forEach(function () {});
    } else {
      var kartlar = $$("#evrakListesi .ev-tutar");
      if (!kartlar.length) kartlar = $$(".ev-tutar").filter(gorunur);
      var para = (deger($("#paraBirimi")) || "TL").toUpperCase();
      kartlar.forEach(function (el) {
        var kap = el.closest(".evrak-kart, .kart, [data-ev]") || el.parentElement.parentElement;
        var al = function (c) { var e = kap ? $("." + c, kap) : null; return deger(e); };
        out.push({ tutar: deger(el), para: para, tanzim: al("ev-tanzim"), vade: al("ev-vade"), ibraz: al("ev-ibraz"), yer: al("ev-yer"), odemeYeri: "" });
      });
    }
    return out;
  }
  function ilamBilgi(tur) {
    if (tur === "ilam") {
      return MASAUSTU ? { esas: deger($("#ilam_esas")), kararT: deger($("#ilam_karar_tarihi")), mahkeme: deger($("#ilam_mahkeme")) }
        : { esas: deger($("#m_ilam_esas")), kararT: deger($("#m_ilam_karar_tarih")), mahkeme: deger($("#m_ilam_mahkeme")) };
    }
    if (tur === "nafaka") {
      var e = MASAUSTU ? $("#naf_esas") : ($("#m_naf_esas") || $("#mn_esas"));
      var k = MASAUSTU ? $("#naf_karar_tarihi") : ($("#m_naf_karar_tarih") || $("#mn_karar_tarihi"));
      return { esas: deger(e), kararT: deger(k), nafaka: true };
    }
    return null;
  }

  // ---------------- XML okuma ----------------
  function xmlBilgi(xml) {
    if (!xml || xml.indexOf("<") < 0) return null;
    var doc;
    try { doc = new DOMParser().parseFromString(xml, "application/xml"); } catch (e) { return null; }
    if (!doc || doc.querySelector("parsererror")) return null;
    var d = doc.querySelector("dosya");
    if (!d) return null;
    var borclular = [];
    Array.prototype.forEach.call(d.querySelectorAll(":scope > taraf"), function (t) {
      var rol = t.querySelector("rolTur");
      var r = rol ? (rol.getAttribute("Rol") || "") : "";
      if (!/BOR/i.test(r)) return;
      var kisi = t.querySelector("kisiTumBilgileri"), kurum = t.querySelector("kurum");
      borclular.push({ kimlik: (kisi && kisi.getAttribute("tcKimlikNo")) || (kurum && kurum.getAttribute("vergiNo")) || "", ad: (t.querySelector("kisiKurumBilgileri") || {}).getAttribute ? t.querySelector("kisiKurumBilgileri").getAttribute("ad") || "" : "" });
    });
    var senetlerX = [];
    Array.prototype.forEach.call(d.querySelectorAll("senet"), function (s) {
      senetlerX.push({ tutar: s.getAttribute("belgeninTutari") || "", vade: s.getAttribute("vadeTarihi") || "", tanzim: s.getAttribute("tanzimTarihi") || "", para: (s.getAttribute("tutarTur") || "PRBRMTL").replace("PRBRM", ""), cek: false });
    });
    Array.prototype.forEach.call(d.querySelectorAll("cek"), function (s) {
      senetlerX.push({ tutar: s.getAttribute("tutar") || "", vade: s.getAttribute("ibrazTarihi") || s.getAttribute("kesideTarihi") || "", tanzim: s.getAttribute("kesideTarihi") || "", para: (s.getAttribute("tutarTur") || "PRBRMTL").replace("PRBRM", ""), cek: true, yer: s.getAttribute("kesideYeri") || "", odemeYeri: s.getAttribute("odemeYeri") || "" });
    });
    var ilamlar = [];
    Array.prototype.forEach.call(d.querySelectorAll("ilam"), function (s) {
      ilamlar.push({ yil: s.getAttribute("ilamDosyaNoYil") || "", sira: s.getAttribute("ilamDosyaSira") || "", tarih: s.getAttribute("ilamTarihi") || "", mahkeme: s.getAttribute("ilamiVerenMahkeme") || "" });
    });
    var kalemler = [];
    Array.prototype.forEach.call(d.querySelectorAll("alacakKalemi"), function (k) {
      var kap = k.parentElement;
      kalemler.push({ tutar: k.getAttribute("alacakKalemTutar"), para: (k.getAttribute("tutarTur") || "PRBRMTL").replace("PRBRM", ""), ad: k.getAttribute("alacakKalemAdi") || "", kap: kap ? kap.tagName : "", kapPara: kap && kap.getAttribute("tutarTur") ? kap.getAttribute("tutarTur").replace("PRBRM", "") : "" });
    });
    var ibanlar = [];
    Array.prototype.forEach.call(d.querySelectorAll("iban"), function (x) { var n = x.getAttribute("no") || x.textContent; if (n && n.trim()) ibanlar.push(n.trim()); });
    return { borclular: borclular, senetler: senetlerX, ilamlar: ilamlar, kalemler: kalemler, ibanlar: ibanlar, ilamli: ilamlar.length > 0 };
  }

  // ---------------- kontrol raporu ----------------
  function raporOlustur(xml, tur) {
    tur = tur || aktifTur();
    var sonuc = [];
    function ekle(seviye, metin) { if (!sonuc.some(function (x) { return x.metin === metin; })) sonuc.push({ seviye: seviye, metin: metin }); }
    var bugun = bugunT();
    var takipS = takipTarihi(tur), takip = tarihCoz(takipS);
    if (takipS && takip && takip.gecersiz) ekle("kirmizi", "Takip tarihi geçersiz: " + takipS);
    if (takip && takip.t > bugun) ekle("sari", "Takip tarihi (" + takipS + ") bugünden ileri bir tarih; kontrol ediniz.");
    var takipT = takip && takip.t != null ? takip.t : bugun;

    var tr = taraflar();
    tr.forEach(function (t) {
      if (!t.ad && !t.kimlik) { if (t.rol === "Alacaklı" || t.rol === "Borçlu 1") ekle("kirmizi", t.rol + " adı/unvanı boş."); return; }
      if (!t.ad) ekle("kirmizi", t.rol + " adı/unvanı boş.");
      var k = rakam(t.kimlik), tip = tarafTipi(t.tip, t.kimlik, t.mersis, t.ad);
      if (!k && !rakam(t.mersis)) ekle("sari", t.rol + " (" + (t.ad || "?") + ") için TC Kimlik / Vergi Kimlik No girilmemiş.");
      else if (k) {
        if (k.length === 11) { if (!tcGecerli(k)) ekle("kirmizi", t.rol + " TC Kimlik No geçersiz (kontrol basamağı tutmuyor): " + k); }
        else if (k.length === 10) { if (!vknGecerli(k)) ekle("kirmizi", t.rol + " Vergi Kimlik No geçersiz (kontrol basamağı tutmuyor): " + k); }
        else if (k.length === 16) { if (!/^\d{16}$/.test(k)) ekle("kirmizi", t.rol + " MERSİS No 16 haneli olmalı: " + t.kimlik); }
        else ekle("kirmizi", t.rol + " kimlik numarası " + k.length + " haneli; TC 11, VKN 10, MERSİS 16 hane olmalı: " + t.kimlik);
        if (tip === "kisi" && k.length === 10) ekle("sari", t.rol + " kişi olarak seçili ancak 10 haneli VKN girilmiş; kontrol ediniz.");
        if (tip === "kurum" && k.length === 11) ekle("sari", t.rol + " kurum olarak seçili ancak 11 haneli TC girilmiş; kontrol ediniz.");
      }
      if (t.mersis && !mersisGecerli(t.mersis)) ekle("kirmizi", t.rol + " MERSİS No 16 haneli rakam olmalı: " + t.mersis);
      if (t.iban && !ibanGecerli(t.iban)) ekle("kirmizi", t.rol + " IBAN geçersiz (TR + 24 rakam, mod-97 kontrolü): " + t.iban);
    });

    function tarihKontrol(ad, s, gelecekHata) {
      if (!s) return null;
      var d = tarihCoz(s);
      if (!d) { ekle("kirmizi", ad + " tarihi okunamadı (GG/AA/YYYY olmalı): " + s); return null; }
      if (d.gecersiz) { ekle("kirmizi", ad + " tarihi geçersiz: " + s); return null; }
      if (d.t > bugun) ekle(gelecekHata ? "kirmizi" : "sari", ad + " tarihi (" + s + ") bugünden ileri bir tarih.");
      return d.t;
    }
    var sn = senetler(tur);
    sn.forEach(function (s, i) {
      var onek = sn.length > 1 ? (i + 1) + ". " : "";
      var ad = tur === "cek" ? "çek" : (tur === "adi" ? "senet" : "bono");
      var tutar = sayiOku(s.tutar);
      if (s.tutar === "" || tutar === null) ekle("kirmizi", onek + ad + " tutarı boş.");
      else if (tutar <= 0) ekle("kirmizi", onek + ad + " tutarı sıfır veya negatif: " + s.tutar);
      var tz = tarihKontrol(onek + (tur === "cek" ? "Keşide" : "Tanzim"), s.tanzim, true);
      var vd = tarihKontrol(onek + "Vade", s.vade, false);
      if (s.ibraz) tarihKontrol(onek + "İbraz", s.ibraz, false);
      if (!s.tanzim && tur !== "cek") ekle("sari", onek + "Tanzim tarihi boş; kontrol ediniz.");
      if (!s.vade && tur !== "cek") ekle("sari", onek + "Vade tarihi boş; kontrol ediniz.");
      if (tz != null && vd != null && vd < tz) ekle("kirmizi", onek + "Vade tarihi (" + s.vade + ") tanzim tarihinden (" + s.tanzim + ") önce.");
      if (vd != null && takipT < vd && tur !== "cek") ekle("sari", onek + "Takip tarihi (" + tarihTr(takipT) + ") vade tarihinden (" + s.vade + ") önce; senet henüz muaccel olmayabilir, kontrol ediniz.");
    });
    var il = ilamBilgi(tur);
    if (il) {
      if (!il.esas) ekle("sari", "İlam esas numarası boş; kontrol ediniz.");
      if (il.kararT) tarihKontrol("İlam karar", il.kararT, true);
      else ekle("sari", "İlam karar tarihi boş; kontrol ediniz.");
    }

    var xb = xmlBilgi(xml);
    if (xb) {
      xb.ibanlar.forEach(function (n) { if (!ibanGecerli(n)) ekle("kirmizi", "XML içindeki IBAN geçersiz (mod-97 kontrolü): " + n); });
      xb.kalemler.forEach(function (k) {
        var t = sayiOku(k.tutar);
        if (t !== null && t < 0) ekle("kirmizi", "Negatif alacak kalemi: " + k.ad + " " + k.tutar);
        if ((k.kap === "senet" || k.kap === "cek") && k.kapPara && k.para !== k.kapPara)
          ekle("kirmizi", "Para birimi uyuşmazlığı: " + (k.ad || "kalem") + " " + k.para + ", senet " + k.kapPara + ".");
      });
      if (sn.length && xb.senetler.length) {
        var fp = sn[0].para;
        xb.senetler.forEach(function (s) { if (fp && s.para && s.para !== fp) ekle("kirmizi", "Para birimi uyuşmazlığı: formda " + fp + ", XML'de " + s.para + "."); });
      }
      xb.borclular.forEach(function (b) {
        var k = rakam(b.kimlik);
        if (k.length === 11 && !tcGecerli(k)) ekle("kirmizi", "XML'deki borçlu TC Kimlik No geçersiz: " + k);
        if (k.length === 10 && !vknGecerli(k)) ekle("kirmizi", "XML'deki borçlu Vergi Kimlik No geçersiz: " + k);
      });
    }
    return { tur: tur, takip: takipT, bulgular: sonuc, xml: xb, senetler: sn, ilam: il, taraflar: tr };
  }

  // ---------------- süre / zamanaşımı ----------------
  function sureUyarilari(r) {
    var out = [];
    var takip = r.takip;
    function degerlendir(ad, bitis, dayanak) {
      var kalan = Math.round((bitis - takip) / GUN);
      if (kalan < 0) out.push({ seviye: "kirmizi", metin: ad + " süresi " + tarihTr(bitis) + " tarihinde dolmuş görünüyor (" + dayanak + "). Kesilme, durma veya başka bir neden olup olmadığını kontrol ediniz." });
      else if (kalan <= 90) out.push({ seviye: "sari", metin: ad + " süresinin dolmasına " + kalan + " gün kalmış görünüyor (son gün " + tarihTr(bitis) + ", " + dayanak + "); kontrol ediniz." });
    }
    if ((r.tur === "bono" || r.tur === "cek") && root.UYAP_V140) {
      var rp = root.UYAP_V140.rapor();
      if (rp.tur === r.tur) {
        rp.satirlar.forEach(function (z) {
          var bt = z.bitis ? root.UYAP_V140.tarih(z.bitis) : null;
          if (bt) degerlendir((rp.satirlar.length > 1 ? (z.senet + 1) + ". senet — " : "") + (r.tur === "cek" ? "Çek" : "Bono") + " zamanaşımı — " + z.ad + " (" + z.sure + ")", bt.getTime(), z.dayanak);
        });
        rp.senetler.forEach(function (x) {
          var ib = x.ibraz;
          out.push({ seviye: x.gec ? "sari" : "bilgi", metin: (rp.senetler.length > 1 ? (x.index + 1) + ". " : "") + "Çek ibraz süresi (" + ib.ad + ", TTK m. 796)" + (ib.bitis ? ": son ibraz günü " + root.UYAP_V140.tr(ib.bitis) + "." : ".") + (ib.not ? " " + ib.not : "") + (x.gec ? " İbraz süresi geçmiş olabilir." : "") });
        });
      }
    } else if (r.tur === "bono" || r.tur === "cek") {
      r.senetler.forEach(function (s, i) {
        var onek = r.senetler.length > 1 ? (i + 1) + ". " : "";
        var baz = tarihCoz(r.tur === "cek" ? (s.vade || s.ibraz || s.tanzim) : s.vade);
        if (baz && baz.t != null) degerlendir(onek + (r.tur === "cek" ? "Çek" : "Bono") + " zamanaşımı (3 yıl)", yilEkle(baz.t, 3), "TTK m. 749");
        if (r.tur === "cek") {
          var kes = tarihCoz(s.tanzim), ibraz = tarihCoz(s.ibraz || s.vade);
          var yer = katla(s.yer), odeme = katla(s.odemeYeri);
          var sureAd, bitis = null;
          if (yer && odeme) {
            var yurtDisi = /\b(YURTDISI|YURT DISI|ALMANYA|FRANSA|INGILTERE|HOLLANDA|BELCIKA|AVUSTURYA|ISVICRE|ABD|AMERIKA|ITALYA|ISPANYA|RUSYA|CIN|JAPONYA|YUNANISTAN|BULGARISTAN|IRAN|IRAK|SURIYE|AZERBAYCAN|GURCISTAN|KKTC|KIBRIS|SUUDI|BAE|DUBAI|KATAR)\b/.test(yer + " " + odeme);
            if (yurtDisi) { sureAd = "farklı kıta / yurt dışı: 3 ay"; bitis = kes && kes.t != null ? ayEkle(kes.t, 3) : null; }
            else if (yer === odeme) { sureAd = "aynı yer: 10 gün"; bitis = kes && kes.t != null ? kes.t + 10 * GUN : null; }
            else { sureAd = "farklı yer: 1 ay"; bitis = kes && kes.t != null ? ayEkle(kes.t, 1) : null; }
            if (bitis != null && ibraz && ibraz.t != null && ibraz.t > bitis) out.push({ seviye: "sari", metin: onek + "Çek ibraz süresi (" + sureAd + ", TTK m. 796) keşide yerine göre " + tarihTr(bitis) + " tarihinde dolmuş olabilir; ibraz " + (s.ibraz || s.vade) + ". Kontrol ediniz." });
            else if (bitis != null) out.push({ seviye: "bilgi", metin: onek + "Çek ibraz süresi (" + sureAd + ", TTK m. 796): keşide " + s.tanzim + ", son ibraz günü " + tarihTr(bitis) + ". Kontrol ediniz." });
          } else {
            out.push({ seviye: "bilgi", metin: onek + "Çek ibraz süresi (TTK m. 796): keşide yerinden ödeme yeri aynı yerdeyse 10 gün, farklı yerdeyse 1 ay, farklı kıtadaysa 3 aydır. Keşide yeri ve ödeme yeri birlikte bulunmadığından süre kendiliğinden belirlenmedi; kontrol ediniz." });
          }
        }
      });
    }
    if (r.tur === "ilam" && r.ilam) {
      var kt = tarihCoz(r.ilam.kararT);
      if (kt && kt.t != null) degerlendir("İlam zamanaşımı (10 yıl)", yilEkle(kt.t, 10), "İİK m. 39");
    }
    return out;
  }

  // ---------------- mükerrer takip ----------------
  function belgeAnahtari(r) {
    var borclular = [];
    if (r.xml && r.xml.borclular.length) borclular = r.xml.borclular;
    else borclular = r.taraflar.filter(function (t) { return t.rol !== "Alacaklı"; }).map(function (t) { return { kimlik: t.kimlik || t.mersis, ad: t.ad }; });
    var senetlerK = [], ilamlar = [];
    if (r.xml) {
      r.xml.senetler.forEach(function (s) { senetlerK.push({ tutar: sayiOku(s.tutar), vade: (tarihCoz(s.vade) || {}).t || null }); });
      r.xml.ilamlar.forEach(function (i) { if (i.sira) ilamlar.push((i.yil || "") + "/" + String(Number(i.sira) || i.sira)); });
    }
    if (!senetlerK.length && ["bono", "cek", "adi"].includes(r.tur)) r.senetler.forEach(function (s) { senetlerK.push({ tutar: sayiOku(s.tutar), vade: (tarihCoz(s.tur === "cek" ? (s.vade || s.ibraz) : s.vade) || {}).t || null }); });
    if (!ilamlar.length && r.ilam && r.ilam.esas) { var m = String(r.ilam.esas).match(/(\d{4})\s*\/\s*(\d+)/); ilamlar.push(m ? m[1] + "/" + String(Number(m[2])) : katla(r.ilam.esas)); }
    return { borclular: borclular, senetler: senetlerK, ilamlar: ilamlar, tur: r.tur };
  }
  function kayitAnahtari(k) {
    var a = k.v136_anahtar;
    if (a && typeof a === "object") return a;
    var ilamlar = [];
    if (k.ilama_dayali && k.icra_esas_no) { var m = String(k.icra_esas_no).match(/(\d{4})\s*\/\s*(\d+)/); if (m) ilamlar.push(m[1] + "/" + String(Number(m[2]))); }
    return { borclular: (k.borclular || []).map(function (b) { return { kimlik: b.tc_vkn || "", ad: b.ad || "" }; }), senetler: [], ilamlar: ilamlar };
  }
  function ayniBorclu(a, b) {
    for (var i = 0; i < a.length; i++) for (var j = 0; j < b.length; j++) {
      var ka = rakam(a[i].kimlik), kb = rakam(b[j].kimlik);
      if (ka && kb) { if (ka === kb) return true; continue; }
      if (!ka && !kb && a[i].ad && b[j].ad && katla(a[i].ad) === katla(b[j].ad)) return true;
    }
    return false;
  }
  async function mukerrerBul(anahtar) {
    if (!root.UYAP_V129 || !root.UYAP_V129.arsivListele) return [];
    var liste = [];
    try { liste = await root.UYAP_V129.arsivListele(""); } catch (e) { return []; }
    var simdi = Date.now();
    return (liste || []).filter(function (k) {
      if (k.__v136yeni && simdi - k.__v136yeni < 15000) return false;
      if (k.id && yeniKayitlar[k.id] && simdi - yeniKayitlar[k.id] < 15000) return false;
      var a = kayitAnahtari(k);
      if (!ayniBorclu(anahtar.borclular, a.borclular || [])) return false;
      if (anahtar.ilamlar.length && (a.ilamlar || []).some(function (x) { return anahtar.ilamlar.indexOf(x) >= 0; })) return true;
      return anahtar.senetler.some(function (s) {
        return (a.senetler || []).some(function (t) { return s.tutar != null && t.tutar != null && Math.abs(s.tutar - t.tutar) < 0.005 && s.vade && t.vade && s.vade === t.vade; });
      });
    });
  }

  // ---------------- panel ----------------
  var sonAnahtar = null, sonXmlMetni = "";
  function panelKap(hedef) {
    var h = typeof hedef === "string" ? $(hedef) : hedef;
    if (!h) h = MASAUSTU ? ($("#onizlemeIcerik") || $("#sonuc")) : $("#sonucAlani");
    return h;
  }
  function panelCiz(kap, r, sure, mukerrer) {
    if (!kap) return;
    var eski = kap.querySelector(":scope > #v136KontrolPanel") || document.getElementById("v136KontrolPanel");
    if (eski) eski.remove();
    var p = document.createElement("div");
    p.id = "v136KontrolPanel";
    var kirmizi = r.bulgular.filter(function (x) { return x.seviye === "kirmizi"; }).length;
    var sari = r.bulgular.filter(function (x) { return x.seviye === "sari"; }).length + sure.filter(function (x) { return x.seviye !== "bilgi"; }).length + mukerrer.length;
    p.style.cssText = "margin:10px 0;padding:10px 12px;border-radius:10px;border:2px solid " + (kirmizi ? "#dc2626" : sari ? "#d97706" : "#16a34a") + ";background:#fff;font-size:13px;color:#1f2937";
    var h = '<div style="font-weight:800;font-size:14.5px;margin-bottom:6px">🔎 Yüklemeden Önce Kontrol Raporu</div>';
    if (!r.bulgular.length) h += '<div style="color:#166534;font-weight:600">✅ Kimlik, IBAN, tarih, tutar ve para birimi kontrollerinde sorun bulunmadı.</div>';
    r.bulgular.forEach(function (b) {
      h += '<div style="margin:4px 0;padding:6px 8px;border-radius:6px;' + (b.seviye === "kirmizi" ? "background:#fef2f2;border-left:4px solid #dc2626;color:#991b1b" : "background:#fffbeb;border-left:4px solid #d97706;color:#92400e") + '">' + (b.seviye === "kirmizi" ? "⛔ " : "⚠️ ") + esc(b.metin) + "</div>";
    });
    if (sure.length) {
      h += '<div style="font-weight:700;margin-top:8px">⏳ Zamanaşımı ve Süre Uyarısı</div>';
      sure.forEach(function (b) {
        h += '<div style="margin:4px 0;padding:6px 8px;border-radius:6px;' + (b.seviye === "kirmizi" ? "background:#fef2f2;border-left:4px solid #dc2626;color:#991b1b" : b.seviye === "sari" ? "background:#fffbeb;border-left:4px solid #d97706;color:#92400e" : "background:#eff6ff;border-left:4px solid #2563eb;color:#1e3a8a") + '">' + esc(b.metin) + "</div>";
      });
    }
    if (mukerrer.length) {
      h += '<div style="font-weight:700;margin-top:8px">📑 Mükerrer Takip Uyarısı</div>';
      mukerrer.forEach(function (k) {
        var bo = (k.borclular && k.borclular[0] && k.borclular[0].ad) || "";
        h += '<div style="margin:4px 0;padding:6px 8px;border-radius:6px;background:#fffbeb;border-left:4px solid #d97706;color:#92400e">⚠️ Arşivde aynı borçlu ve aynı senet/ilam ile kayıtlı bir takip var: ' + esc(bo) + " · " + esc(k.takip_turu || "") + " · " + esc(k.tarih || "") + ' <a href="#" data-v136-arsiv="' + esc(k.id) + '" style="font-weight:700;color:#1d4ed8">Arşiv kaydını aç</a></div>';
      });
    }
    h += '<div style="margin-top:6px;font-size:12px;color:#6b7280">Bu rapor yalnızca bilgilendirme amaçlıdır; XML oluşturmayı engellemez. Devam etmeden önce kontrol ediniz.</div>';
    p.innerHTML = h;
    kap.insertBefore(p, kap.firstChild);
    $$("[data-v136-arsiv]", p).forEach(function (a) { a.onclick = function (e) { e.preventDefault(); arsivAc(a.getAttribute("data-v136-arsiv")); }; });
  }
  function arsivAc(id) {
    var kapat = MASAUSTU ? $("#onizlemeKapatBtn") : $("#mobOnizlemeKapatBtn");
    if (kapat && gorunur(kapat)) kapat.click();
    var btn = document.getElementById("v129IhSekmeBtn");
    if (btn) btn.click();
    setTimeout(function () {
      var liste = document.getElementById("v129ArsivListe");
      if (!liste) return;
      var hedef = null;
      $$("#v129ArsivListe > div", document).forEach(function (row) {
        var b = row.querySelector(".v129DilAc");
        if (b && b.__v135arsiv && b.__v135arsiv.id === id) hedef = row;
      });
      if (!hedef) {
        var kayit = (arsivOnbellek || []).filter(function (k) { return k.id === id; })[0];
        var ara = document.getElementById("v129ArsivAra");
        if (kayit && ara) { ara.value = ((kayit.borclular || [])[0] || {}).ad || ""; ara.dispatchEvent(new Event("input", { bubbles: true })); }
        setTimeout(function () {
          $$("#v129ArsivListe > div", document).forEach(function (row) { var b = row.querySelector(".v129DilAc"); if (b && b.__v135arsiv && b.__v135arsiv.id === id) hedef = row; });
          if (hedef) { hedef.style.outline = "3px solid #d97706"; hedef.scrollIntoView({ behavior: "smooth", block: "center" }); }
          else liste.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 500);
        return;
      }
      hedef.style.outline = "3px solid #d97706";
      hedef.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 400);
  }
  var arsivOnbellek = [];

  async function raporGoster(xml, tur, hedef) {
    var r = raporOlustur(xml, tur === "senet" ? aktifTur() : tur);
    if (["bono", "cek", "adi", "ilam", "kira", "nafaka", "genel", "rehin"].indexOf(r.tur) < 0) r.tur = aktifTur();
    var sure = sureUyarilari(r);
    var anahtar = belgeAnahtari(r);
    sonAnahtar = anahtar; sonXmlMetni = xml || "";
    var kap = panelKap(hedef);
    panelCiz(kap, r, sure, []);
    var mukerrer = await mukerrerBul(anahtar);
    try { arsivOnbellek = await root.UYAP_V129.arsivListele(""); } catch (e) {}
    if (mukerrer.length) panelCiz(panelKap(hedef), r, sure, mukerrer);
    root.UYAP_V136.sonRapor = { rapor: r, sure: sure, mukerrer: mukerrer };
    return root.UYAP_V136.sonRapor;
  }

  var yeniKayitlar = {};
  function kancala() {
    if (root.TTOnizleme && !root.TTOnizleme.__v136) {
      var g = root.TTOnizleme.goster;
      root.TTOnizleme.goster = function (xml, tur, hedef) {
        try {
          var rr = raporOlustur(xml, tur === "senet" ? aktifTur() : tur);
          if (["bono", "cek", "adi", "ilam", "kira", "nafaka", "genel", "rehin"].indexOf(rr.tur) < 0) rr.tur = aktifTur();
          sonAnahtar = belgeAnahtari(rr);
        } catch (e) { console.warn("v136 anahtar", e); }
        var sonuc = g.apply(this, arguments);
        try { raporGoster(xml, tur, hedef); } catch (e) { console.warn("v136 rapor", e); }
        return sonuc;
      };
      root.TTOnizleme.__v136 = true;
    }
    if (root.UYAP_V129 && typeof root.UYAP_V129.arsivEkle === "function" && !root.UYAP_V129.__v136) {
      var ekle = root.UYAP_V129.arsivEkle;
      root.UYAP_V129.arsivEkle = function (k) {
        try {
          if (k && !k.v136_anahtar && sonAnahtar) {
            k = Object.assign({}, k, { v136_anahtar: sonAnahtar });
          }
          if (k) {
            Object.defineProperty(k, "__v136yeni", { value: Date.now(), enumerable: false, configurable: true });
            if (k.id) yeniKayitlar[k.id] = Date.now();
          }
        } catch (e) {}
        var sonuc = ekle.call(this, k);
        try {
          Promise.resolve(sonuc).then(function (kayit) {
            if (kayit && kayit.id) yeniKayitlar[kayit.id] = Date.now();
            else if (k && k.id) yeniKayitlar[k.id] = Date.now();
          }).catch(function () {});
        } catch (e) {}
        return sonuc;
      };
      root.UYAP_V129.__v136 = true;
    }
  }

  // ---------------- yedekleme ----------------
  var LS_SON_YEDEK = "uyap_v136_son_yedek";
  var TASLAK_ANAHTARLAR = ["uyap_v125_taslak_oto", "uyap_v125_taslak_oto_yoksayilan"];
  function anahtarMi(k) { return k !== "v136_anahtar" && /gemini|qwen|api_?key|anahtar|token/i.test(k); }
  function anahtarlariAyikla(o) {
    if (Array.isArray(o)) return o.map(anahtarlariAyikla);
    if (o && typeof o === "object") {
      var y = {};
      Object.keys(o).forEach(function (k) { if (!anahtarMi(k)) y[k] = anahtarlariAyikla(o[k]); });
      return y;
    }
    return o;
  }
  function yerelOku(k, vars) { try { var s = localStorage.getItem(k); return s ? JSON.parse(s) : vars; } catch (e) { return vars; } }
  async function yedekTopla() {
    var y = { bicim: "uyap-yedek", surum: "1.36.0", platform: MASAUSTU ? "masaustu" : "mobil", zaman: new Date().toISOString(), anahtarlar_dahil: false, arsiv: [], vekiller: null, taslaklar: {}, yerel: {} };
    try { y.arsiv = (root.UYAP_V129 && root.UYAP_V129.arsivListele) ? await root.UYAP_V129.arsivListele("") : yerelOku("uyap_v129_arsiv", []); } catch (e) { y.arsiv = yerelOku("uyap_v129_arsiv", []); }
    TASLAK_ANAHTARLAR.forEach(function (k) { var v = localStorage.getItem(k); if (v != null) y.taslaklar[k] = v; });
    if (MASAUSTU) {
      try { var j = await (await fetch("/api/v136/yedek-veri")).json(); if (j && j.ok) { y.vekiller = j.vekiller; if (Array.isArray(j.arsiv)) y.arsiv = j.arsiv; } } catch (e) {}
    } else {
      y.vekiller = anahtarlariAyikla(yerelOku("uyap_v135_ofis_v1", null));
      ["uyap_pwa_vekil_v1", "uyap_pwa_vekilsiz"].forEach(function (k) { var v = localStorage.getItem(k); if (v != null) y.yerel[k] = v; });
    }
    return anahtarlariAyikla(y);
  }
  function indir(ad, metin) {
    var blob = new Blob([metin], { type: "application/json" });
    var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = ad; document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }
  function yedekAdi() { var d = new Date(), p = function (n) { return String(n).padStart(2, "0"); }; return "uyap-yedek-" + d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + "-" + p(d.getHours()) + p(d.getMinutes()) + ".json"; }
  function durumYaz(m, hata) { var e = document.getElementById("v136YedekDurum"); if (e) { e.textContent = m; e.style.color = hata ? "#991b1b" : "#166534"; } }
  async function yedekAl(elle) {
    var y = await yedekTopla();
    if (MASAUSTU) {
      try {
        var j = await (await fetch("/api/v136/yedek", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(y) })).json();
        if (!j.ok) throw new Error(j.hata || "yedek yazılamadı");
        localStorage.setItem(LS_SON_YEDEK, new Date().toISOString());
        durumYaz("Yedek kaydedildi: yedekler/" + j.dosya + " (son " + j.adet + " yedek saklanır)");
        if (elle) yedekListesiCiz();
        return j;
      } catch (e) { durumYaz("Yedek alınamadı: " + e.message, true); return null; }
    }
    indir(yedekAdi(), JSON.stringify(y, null, 1));
    localStorage.setItem(LS_SON_YEDEK, new Date().toISOString());
    durumYaz("Yedek indirildi. Dosyayı güvenli bir yerde saklayın.");
    hatirlaticiGizle();
    return y;
  }

  function arsivBirlestir(mevcut, gelen) {
    var liste = (mevcut || []).slice(), eklenen = 0;
    function imza(k) {
      var b = (k.borclular || []).map(function (x) { return rakam(x.tc_vkn) || katla(x.ad); }).join("|");
      var a = k.v136_anahtar ? JSON.stringify([k.v136_anahtar.senetler, k.v136_anahtar.ilamlar]) : "";
      return [b, katla(k.takip_turu), String(k.toplam_alacak || ""), k.para_birimi || "", a, k.tarih || ""].join("#");
    }
    var idler = {}, imzalar = {};
    liste.forEach(function (k) { if (k && k.id) idler[k.id] = 1; imzalar[imza(k)] = 1; });
    (gelen || []).forEach(function (k) {
      if (!k || typeof k !== "object") return;
      if ((k.id && idler[k.id]) || imzalar[imza(k)]) return;
      liste.push(k); eklenen++;
      if (k.id) idler[k.id] = 1;
      imzalar[imza(k)] = 1;
    });
    return { liste: liste, eklenen: eklenen };
  }
  function vekilAyni(a, b) {
    if (a.id && b.id && a.id === b.id) return true;
    var ta = rakam(a.tc), tb = rakam(b.tc);
    if (ta && tb && ta === tb) return true;
    return katla(a.adsoyad || ((a.ad || "") + " " + (a.soyad || ""))) === katla(b.adsoyad || ((b.ad || "") + " " + (b.soyad || "")));
  }
  async function yedekGeriYukle(y) {
    if (!y || typeof y !== "object") throw new Error("Geçersiz yedek dosyası");
    if (y.bicim !== "uyap-yedek" && !Array.isArray(y.arsiv) && !y.vekiller && !y.taslaklar) throw new Error("Bu dosya bir UYAP yedeği değil.");
    var rapor = { arsiv: 0, vekil: 0, taslak: 0 };
    var gelenArsiv = Array.isArray(y.arsiv) ? y.arsiv : [];
    if (MASAUSTU) {
      var j = await (await fetch("/api/v136/geri-yukle", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ arsiv: gelenArsiv, vekiller: y.vekiller }) })).json();
      if (!j.ok) throw new Error(j.hata || "geri yüklenemedi");
      rapor.arsiv = j.arsiv_eklenen || 0; rapor.vekil = j.vekil_eklenen || 0;
      try {
        var yerel = yerelOku("uyap_v129_arsiv", []);
        var b = arsivBirlestir(yerel, gelenArsiv);
        localStorage.setItem("uyap_v129_arsiv", JSON.stringify(b.liste.slice(0, 300)));
      } catch (e) {}
    } else {
      var b2 = arsivBirlestir(yerelOku("uyap_v129_arsiv", []), gelenArsiv);
      localStorage.setItem("uyap_v129_arsiv", JSON.stringify(b2.liste.slice(0, 300)));
      rapor.arsiv = b2.eklenen;
      var gelenV = y.vekiller && Array.isArray(y.vekiller.vekiller) ? y.vekiller.vekiller : (Array.isArray(y.vekiller) ? y.vekiller : []);
      if (gelenV.length) {
        var ofis = yerelOku("uyap_v135_ofis_v1", null) || { vekiller: [] };
        if (!Array.isArray(ofis.vekiller)) ofis.vekiller = [];
        gelenV.forEach(function (v) {
          if (!v || typeof v !== "object") return;
          v = anahtarlariAyikla(v);
          if (ofis.vekiller.some(function (m) { return vekilAyni(m, v); })) return;
          if (!v.id) v.id = "vk_" + Math.random().toString(16).slice(2, 10);
          ofis.vekiller.push(v); rapor.vekil++;
        });
        if (!ofis.varsayilan_id && y.vekiller && y.vekiller.varsayilan_id && ofis.vekiller.some(function (v) { return v.id === y.vekiller.varsayilan_id; })) ofis.varsayilan_id = y.vekiller.varsayilan_id;
        localStorage.setItem("uyap_v135_ofis_v1", JSON.stringify(ofis));
      }
      Object.keys(y.yerel || {}).forEach(function (k) { if (["uyap_pwa_vekil_v1", "uyap_pwa_vekilsiz"].indexOf(k) >= 0 && localStorage.getItem(k) == null) localStorage.setItem(k, y.yerel[k]); });
    }
    var t = y.taslaklar || {};
    Object.keys(t).forEach(function (k) {
      if (TASLAK_ANAHTARLAR.indexOf(k) < 0 || typeof t[k] !== "string") return;
      if (localStorage.getItem(k) == null) { localStorage.setItem(k, t[k]); rapor.taslak++; }
    });
    try { if (root.UYAP_V135 && root.UYAP_V135.yenile) await root.UYAP_V135.yenile(); } catch (e) {}
    return rapor;
  }

  async function yedekListesiCiz() {
    var kap = document.getElementById("v136YedekListe");
    if (!kap || !MASAUSTU) return;
    try {
      var j = await (await fetch("/api/v136/yedekler")).json();
      var l = (j && j.yedekler) || [];
      kap.innerHTML = l.length ? l.map(function (x) { return '<div style="display:flex;gap:8px;align-items:center;margin:3px 0"><span>' + esc(x.dosya) + " · " + esc(x.zaman || "") + '</span><button type="button" class="btn-mini" data-v136-geri="' + esc(x.dosya) + '" style="cursor:pointer">Geri Yükle</button></div>'; }).join("") : '<div style="color:#6b7280">Henüz otomatik yedek yok.</div>';
      $$("[data-v136-geri]", kap).forEach(function (b) {
        b.onclick = async function () {
          if (!confirm("Bu yedek mevcut kayıtlarla birleştirilecek; mevcut kayıtlar silinmez. Devam edilsin mi?")) return;
          try {
            var r = await (await fetch("/api/v136/yedek-oku?dosya=" + encodeURIComponent(b.getAttribute("data-v136-geri")))).json();
            if (!r.ok) throw new Error(r.hata || "okunamadı");
            var s = await yedekGeriYukle(r.yedek);
            durumYaz("Geri yüklendi: " + s.arsiv + " arşiv kaydı, " + s.vekil + " vekil, " + s.taslak + " taslak eklendi.");
          } catch (e) { durumYaz("Geri yüklenemedi: " + e.message, true); }
        };
      });
    } catch (e) { kap.textContent = "Yedek listesi alınamadı."; }
  }

  function yedekPaneli() {
    if (document.getElementById("v136YedekPanel")) return;
    var hedef = document.querySelector("header");
    if (!hedef) return;
    var d = document.createElement("div");
    d.id = "v136YedekPanel";
    d.style.cssText = "margin:6px 0;padding:8px 10px;border:1px solid #c7d7ee;border-radius:8px;background:#f8fbff;font-size:13px";
    d.innerHTML = '<details><summary style="cursor:pointer;font-weight:700;color:#1e3a8a">💾 Yedekleme (arşiv, vekiller, taslaklar — API anahtarları hariç)</summary>'
      + '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px">'
      + '<button type="button" id="v136YedekAl" style="cursor:pointer;padding:5px 9px;border-radius:6px;border:1px solid #1e3a8a;background:#1e3a8a;color:#fff">' + (MASAUSTU ? "Şimdi Yedekle" : "Yedeği indir") + "</button>"
      + '<button type="button" id="v136YedekYukle" style="cursor:pointer;padding:5px 9px;border-radius:6px;border:1px solid #93b4dc;background:#eaf2fb">Yedekten Geri Yükle</button>'
      + '<input type="file" id="v136YedekDosya" accept=".json,application/json" style="display:none"></div>'
      + '<div id="v136YedekDurum" style="margin-top:5px"></div>'
      + (MASAUSTU ? '<div id="v136YedekListe" style="margin-top:5px"></div><div style="font-size:12px;color:#6b7280">Otomatik yedekler uygulama klasöründeki <b>yedekler/</b> klasörüne yazılır; son 10 yedek saklanır.</div>' : '<div style="font-size:12px;color:#6b7280">Yedek dosyası cihazınıza indirilir. Geri yükleme mevcut kayıtları silmeden birleştirir.</div>')
      + "</details>";
    var cubuk = document.getElementById("v125TaslakCubuk");
    if (cubuk && cubuk.parentNode) cubuk.parentNode.insertBefore(d, cubuk.nextSibling); else hedef.appendChild(d);
    $("#v136YedekAl").onclick = function () { yedekAl(true); };
    $("#v136YedekYukle").onclick = function () { $("#v136YedekDosya").click(); };
    $("#v136YedekDosya").onchange = function () {
      var f = this.files[0]; this.value = "";
      if (!f) return;
      f.text().then(function (s) { return yedekGeriYukle(JSON.parse(s)); }).then(function (r) {
        durumYaz("Geri yüklendi: " + r.arsiv + " arşiv kaydı, " + r.vekil + " vekil, " + r.taslak + " taslak eklendi. Mevcut kayıtlar korundu.");
        yedekListesiCiz();
      }).catch(function (e) { durumYaz("Yedek yüklenemedi: " + e.message, true); });
    };
    if (MASAUSTU) yedekListesiCiz();
  }

  async function masaustuOtomatikYedek() {
    if (!MASAUSTU) return;
    try {
      var y = await yedekTopla();
      var j = await (await fetch("/api/v136/yedek", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(Object.assign(y, { otomatik: true })) })).json();
      if (j && j.ok) { localStorage.setItem(LS_SON_YEDEK, new Date().toISOString()); yedekListesiCiz(); }
    } catch (e) {}
  }
  function hatirlaticiGizle() { var h = document.getElementById("v136YedekHatirlat"); if (h) h.remove(); }
  function mobilHatirlatici() {
    if (MASAUSTU || document.getElementById("v136YedekHatirlat")) return;
    var son = localStorage.getItem(LS_SON_YEDEK);
    var arsiv = yerelOku("uyap_v129_arsiv", []);
    if (!son) { if (!arsiv.length) { localStorage.setItem(LS_SON_YEDEK, new Date().toISOString()); return; } }
    else if (Date.now() - Date.parse(son) < 7 * GUN) return;
    var d = document.createElement("div");
    d.id = "v136YedekHatirlat";
    d.style.cssText = "position:fixed;left:10px;right:10px;bottom:10px;z-index:99980;background:#fff;border:2px solid #1e3a8a;border-radius:10px;padding:10px 12px;box-shadow:0 4px 16px rgba(0,0,0,.2);font-size:13px";
    d.innerHTML = '<div>💾 ' + (son ? "Son yedeklemenin üzerinden 7 günden fazla geçti." : "Arşiviniz henüz yedeklenmedi.") + ' Arşiv, vekiller ve taslaklar için yedek almanız önerilir.</div>'
      + '<div style="display:flex;gap:6px;margin-top:6px"><button type="button" id="v136HatirlatIndir" style="cursor:pointer;padding:5px 9px;border-radius:6px;border:1px solid #1e3a8a;background:#1e3a8a;color:#fff">Yedeği indir</button><button type="button" id="v136HatirlatSonra" style="cursor:pointer;padding:5px 9px;border-radius:6px">Daha sonra</button></div>';
    document.body.appendChild(d);
    $("#v136HatirlatIndir").onclick = function () { yedekAl(true); };
    $("#v136HatirlatSonra").onclick = function () { hatirlaticiGizle(); try { sessionStorage.setItem("uyap_v136_hatirlat_sonra", "1"); } catch (e) {} };
    try { if (sessionStorage.getItem("uyap_v136_hatirlat_sonra") === "1") hatirlaticiGizle(); } catch (e) {}
  }

  // ---------------- çevrimdışı ----------------
  var AI_RE = /generativelanguage\.googleapis\.com|openrouter\.ai|api\.openai\.com/i;
  var CEVRIMDISI_MESAJ = "Çevrimdışısınız: yapay zekâ ile belge okuma için internet gerekir. Belge okuma yapılamadı; bilgileri elle girebilir veya internet bağlantısı gelince tekrar deneyebilirsiniz. XML oluşturma çevrimdışı çalışmaya devam eder.";
  function cevrimdisiMi() { return typeof navigator !== "undefined" && navigator.onLine === false; }
  function aiUyariGoster() {
    var d = document.getElementById("v136CevrimdisiAi");
    if (!d) {
      d = document.createElement("div");
      d.id = "v136CevrimdisiAi";
      d.style.cssText = "position:fixed;top:10px;left:50%;transform:translateX(-50%);z-index:99995;max-width:520px;background:#fff7ed;border:2px solid #ea580c;color:#7c2d12;border-radius:10px;padding:10px 12px;font-size:13px;box-shadow:0 4px 16px rgba(0,0,0,.2)";
      document.body.appendChild(d);
    }
    d.innerHTML = "📴 " + esc(CEVRIMDISI_MESAJ) + ' <button type="button" style="cursor:pointer;margin-left:6px" onclick="this.parentNode.remove()">Kapat</button>';
  }
  function kurNotu() {
    var n = document.getElementById("v136KurNotu");
    if (!cevrimdisiMi()) { if (n) n.remove(); return; }
    var veri = yerelOku("uyap_pwa_tcmb_guncel_v1", null);
    var tarih = veri && veri.doviz && veri.doviz.bulten_tarihi ? veri.doviz.bulten_tarihi : "";
    if (!tarih && MASAUSTU && root.__v136MasaustuKur) tarih = root.__v136MasaustuKur;
    if (!n) {
      n = document.createElement("div");
      n.id = "v136KurNotu";
      n.style.cssText = "margin:6px 0;padding:6px 10px;border-radius:8px;background:#fffbeb;border:1px solid #d97706;color:#92400e;font-size:13px;font-weight:600";
      var h = document.querySelector("header");
      if (h && h.parentNode) h.parentNode.insertBefore(n, h.nextSibling); else document.body.insertBefore(n, document.body.firstChild);
    }
    n.textContent = "📴 Çevrimdışı – son bilinen kur" + (tarih ? " (" + tarih + ")" : "") + " ve faiz oranları kullanılıyor. XML oluşturma çevrimdışı çalışır; yapay zekâ ile belge okuma kapalıdır.";
  }
  function fetchSar() {
    if (!root.fetch || root.fetch.__v136) return;
    var of = root.fetch;
    var yeni = function (input, init) {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      if (AI_RE.test(url) && cevrimdisiMi()) {
        aiUyariGoster();
        return Promise.reject(new TypeError(CEVRIMDISI_MESAJ));
      }
      var p = of.apply(this, arguments);
      if (MASAUSTU && /\/api\/durum/.test(url)) {
        p.then(function (r) { try { r.clone().json().then(function (j) { var k = j && j.doviz_kurlari && (j.doviz_kurlari.EUR || j.doviz_kurlari.USD); if (k && k.tarih) { root.__v136MasaustuKur = k.tarih; try { localStorage.setItem("uyap_v136_masaustu_kur_tarih", k.tarih); } catch (e) {} kurNotu(); } }).catch(function () {}); } catch (e) {} }).catch(function () {});
      }
      if (AI_RE.test(url)) {
        return p.catch(function (e) { if (cevrimdisiMi()) aiUyariGoster(); throw e; });
      }
      return p;
    };
    yeni.__v136 = true;
    root.fetch = yeni;
  }
  try { root.__v136MasaustuKur = localStorage.getItem("uyap_v136_masaustu_kur_tarih") || ""; } catch (e) {}

  function baslat() {
    kancala();
    var n = 0, iv = setInterval(function () { kancala(); if (++n > 30) clearInterval(iv); }, 300);
    yedekPaneli();
    if (MASAUSTU) { setTimeout(masaustuOtomatikYedek, 4000); setInterval(masaustuOtomatikYedek, 10 * 60 * 1000); }
    else setTimeout(mobilHatirlatici, 2500);
    kurNotu();
    root.addEventListener("online", kurNotu);
    root.addEventListener("offline", kurNotu);
  }
  fetchSar();
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { setTimeout(baslat, 900); }); else setTimeout(baslat, 900);

  root.UYAP_V136 = { raporOlustur: raporOlustur, raporGoster: raporGoster, sureUyarilari: sureUyarilari, yedekTopla: yedekTopla, yedekGeriYukle: yedekGeriYukle, yedekAl: yedekAl,
    tcGecerli: tcGecerli, vknGecerli: vknGecerli, ibanGecerli: ibanGecerli, masaustu: MASAUSTU, sonRapor: null };
})(typeof window !== "undefined" ? window : globalThis);
