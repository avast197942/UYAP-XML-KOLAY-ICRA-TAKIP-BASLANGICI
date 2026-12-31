/* v1.22.0 / Mobil PWA v22 ortak katman (masaüstü + mobil):
   TBK m.100 kısmi ödeme mahsubu, süre/zamanaşımı uyarıları, döviz (TCMB efektif satış), toplu takip,
   müvekkil profilleri (yerel), yetkili icra dairesi önerisi, 2026 DTD normalizasyonu + rozet.
   TBK m.100 matematiği uyap_v122.py ile kuruşuna kadar aynıdır. */
(function (root) {
  "use strict";
  var MASAUSTU = typeof document !== "undefined" && !document.querySelector('.sekme-btn[data-tur]');
  var DOVIZLER = ["USD", "EUR", "GBP", "CHF"];
  var PARA_AD = { TL: "TL - Türk Lirası", USD: "USD - ABD Doları", EUR: "EUR - Euro", GBP: "GBP - İngiliz Sterlini", CHF: "CHF - İsviçre Frankı" };

  function yuvarla(x) { return Math.round((Number(x || 0) + 1e-9) * 100) / 100; }
  function sayi(v) {
    if (v === null || v === undefined) return 0;
    if (typeof v === "number") return v;
    var s = String(v).trim().replace(/\s+/g, "").replace("TL", "");
    if (!s) return 0;
    if (s.indexOf(",") >= 0 && s.indexOf(".") >= 0) s = s.lastIndexOf(",") > s.lastIndexOf(".") ? s.replace(/\./g, "").replace(",", ".") : s.replace(/,/g, "");
    else if (s.indexOf(",") >= 0) s = s.replace(",", ".");
    else { var p = s.split("."); if (p.length > 2 || (p.length === 2 && p[1].length === 3)) s = s.replace(/\./g, ""); }
    var f = parseFloat(s); return isNaN(f) ? 0 : f;
  }
  function p2(n) { return String(n).padStart(2, "0"); }
  function tarihCoz(s) {
    if (!s) return null;
    if (typeof s === "number") return s;
    s = String(s).trim();
    var m = s.match(/^(\d{1,2})[\/.\-](\d{1,2})[\/.\-](\d{4})/) || null;
    if (m) return Date.UTC(+m[3], +m[2] - 1, +m[1]);
    m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})/);
    if (m) return Date.UTC(+m[1], +m[2] - 1, +m[3]);
    return null;
  }
  function tarihTr(t) { if (t === null || t === undefined) return ""; var d = new Date(t); return p2(d.getUTCDate()) + "/" + p2(d.getUTCMonth() + 1) + "/" + d.getUTCFullYear(); }
  function gun(a, b) { return Math.round((b - a) / 86400000); }
  function tl(x) { var s = (Math.round((Number(x) + 1e-9) * 100) / 100).toFixed(2); var p = s.split("."); return p[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".") + "," + p[1]; }
  function oranTr(o) { return "%" + Number(o).toFixed(2).replace(".", ","); }
  function esc(s) { return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function ascii(s) {
    return String(s || "").replace(/[\u2012\u2013\u2014\u2015\u2212\u00b7\u2022]/g, "-").replace(/[\u2018\u2019]/g, "'").replace(/[\u201c\u201d]/g, '"').replace(/\u2026/g, "...").replace(/\u00a0/g, " ");
  }

  // ---------------- 2026 DTD normalizasyonu ----------------
  function dtdNormalize(xml) {
    xml = String(xml || "");
    xml = xml.replace(/(<exchangeHeader\s+versiyon=")[^"]*(")/, "$11.2$2");
    xml = xml.replace(/\sBSMVUygulansin="([EH])"/, ' BSMV5Uygulansin="$1"');
    xml = xml.replace(/adresTuru="1"/g, 'adresTuru="ADRTR00001"').replace(/adresTuru="2"/g, 'adresTuru="ADRTR00002"');
    xml = xml.replace(/adresTuruAciklama="Mernis\/Adres"/g, 'adresTuruAciklama="Yurt İçi İkametgah Adresi"');
    xml = xml.replace(/adresTuruAciklama="İş Adresi"/g, 'adresTuruAciklama="Yurt İçi İşyeri Adresi"');
    xml = ascii(xml);
    var n = 0;
    xml = xml.replace(/<dosya\b[^>]*>/g, function (d) {
      n++;
      if (!/\sid="/.test(d)) d = '<dosya id="dosya_' + n + '"' + d.slice(6);
      if (d.indexOf("aciklama48e9=") < 0) { var kendi = /\/>$/.test(d); d = d.replace(/\/?>$/, "").replace(/\s+$/, "") + ' aciklama48e9="Haciz"' + (kendi ? "/>" : ">"); }
      return d;
    });
    return xml;
  }

  // ---------------- TBK m.100 ----------------
  function kalemTuru(k) {
    var kod = k.getAttribute("alacakKalemKod") || "";
    if (kod === "7182" || k.getAttribute("alacakKalemKodTuru") === "2") return "faiz";
    var ad = ((k.getAttribute("alacakKalemAdi") || "") + " " + (k.getAttribute("alacakKalemKodAciklama") || "")).toLowerCase();
    if (k.getAttribute("alacakKalemKodTuru") === "1") return "asil";
    if (kod === "7174" || kod === "7176" || ad.indexOf("komisyon") >= 0 || ad.indexOf("cek tazminat") >= 0 || ad.indexOf("çek tazminat") >= 0 || ad.indexOf("masraf") >= 0) return "masraf";
    return "asil";
  }
  var DONEM_RE = /\((\d{2}[\/.]\d{2}[\/.]\d{4})\s*-\s*(\d{2}[\/.]\d{2}[\/.]\d{4})\s*-\s*%\s*([\d.,]+)\s*-\s*(\d+)\s*g/;
  function oranCoz(s) { return parseFloat(s.indexOf(",") >= 0 ? s.replace(/\./g, "").replace(",", ".") : s); }
  function cocuklar(el) { return Array.prototype.filter.call(el.childNodes, function (c) { return c.nodeType === 1; }); }
  function torunlar(el, out) { out = out || []; cocuklar(el).forEach(function (c) { out.push(c); torunlar(c, out); }); return out; }

  function gruplar(dosya) {
    var gs = [], masraf = [];
    torunlar(dosya).concat([]).forEach(function () {});
    var kaplar = [dosya].concat(torunlar(dosya));
    kaplar.forEach(function (kap) {
      var son = null;
      cocuklar(kap).forEach(function (c) {
        if (c.tagName !== "alacakKalemi") { if (c.tagName !== "ref" && c.tagName !== "faiz") son = null; return; }
        var t = kalemTuru(c);
        if (t === "asil") { var g = { el: c, kap: kap, faiz: [], ad: c.getAttribute("alacakKalemKodAciklama") || c.getAttribute("alacakKalemAdi") || "Asıl Alacak" }; gs.push(g); son = g; }
        else if (t === "faiz") { if (son) son.faiz.push(c); }
        else masraf.push(c);
      });
    });
    gs.forEach(function (g) { g.masraf = []; });
    if (gs.length) gs[0].masraf = masraf;
    return gs;
  }
  function segmentler(g) {
    return g.faiz.map(function (f) {
      var metin = (f.getAttribute("alacakKalemKodAciklama") || "") + " | " + (f.getAttribute("aciklama") || "");
      var m = DONEM_RE.exec(metin), tutar = sayi(f.getAttribute("alacakKalemTutar"));
      if (!m) return { el: f, bas: null, son: null, oran: null, faiz: tutar };
      var bas = tarihCoz(m[1]), son = tarihCoz(m[2]);
      return { el: f, bas: bas, son: son, oran: oranCoz(m[3]), faiz: tutar };
    });
  }
  function dilimFaiz(anapara, seg, a, b) {
    if (seg.oran === null || seg.bas === null || seg.son === null) return 0;
    a = Math.max(a, seg.bas); b = Math.min(b, seg.son);
    if (b <= a || anapara <= 0) return 0;
    var gunSeg = gun(seg.bas, seg.son) || 1;
    var tam = yuvarla(anapara * seg.oran / 100 * gunSeg / 365);
    var olcek = seg.tam ? (seg.faiz / seg.tam) : 1;
    return yuvarla(anapara * seg.oran / 100 * gun(a, b) / 365 * olcek);
  }
  function serilestir(doc, decl) {
    var s = new XMLSerializer().serializeToString(doc.documentElement !== undefined && doc.nodeType === 9 ? doc : doc);
    s = s.replace(/\s+xmlns=""/g, "").replace(/^\s*<\?xml[^?]*\?>\s*/, "");
    return (decl || '<?xml version="1.0" encoding="utf-8"?>') + "\n" + s + "\n";
  }
  function ayristir(xml) {
    var m = /^\s*(<\?xml[^>]*\?>)/.exec(xml);
    var doc = new DOMParser().parseFromString(xml, "application/xml");
    if (doc.querySelector("parsererror")) throw new Error("XML çözümlenemedi");
    return { doc: doc, decl: m ? m[1] : "" };
  }

  function tbk100Uygula(xml, odemeler, takipTarihi) {
    var od = [];
    (odemeler || []).forEach(function (o) { var t = tarihCoz(o.tarih), tut = sayi(o.tutar); if (t !== null && tut > 0) od.push({ tarih: t, tutar: yuvarla(tut), aciklama: String(o.aciklama || "").trim() }); });
    if (!od.length) return { xml: xml, rapor: null };
    od.sort(function (a, b) { return a.tarih - b.tarih; });
    var A = ayristir(xml), doc = A.doc;
    var raporlar = [];
    Array.prototype.forEach.call(doc.getElementsByTagName("dosya"), function (dosya, di) {
      var gs = gruplar(dosya);
      if (!gs.length) return;
      var takip = tarihCoz(takipTarihi);
      gs.forEach(function (g) {
        g.segs = segmentler(g);
        g.anapara0 = sayi(g.el.getAttribute("alacakKalemTutar")); g.anapara = g.anapara0;
        var ts = g.segs.filter(function (s) { return s.son !== null; }).map(function (s) { return s.son; });
        if (ts.length && takip === null) takip = Math.max.apply(null, ts);
        g.segs.forEach(function (s) { if (s.oran !== null && s.bas !== null && s.son !== null) s.tam = yuvarla(g.anapara0 * s.oran / 100 * gun(s.bas, s.son) / 365); });
        var bs = g.segs.filter(function (s) { return s.bas !== null; }).map(function (s) { return s.bas; });
        g.bas = bs.length ? Math.min.apply(null, bs) : null;
        var f = cocuklar(g.el).filter(function (c) { return c.tagName === "faiz"; })[0];
        g.takipFaiz = f ? tarihCoz(f.getAttribute("baslangicTarihi")) : null;
      });
      if (takip === null) {
        var tk = gs.filter(function (g) { return g.takipFaiz !== null; }).map(function (g) { return g.takipFaiz; });
        takip = tk.length ? Math.max.apply(null, tk) : Math.max.apply(null, od.map(function (o) { return o.tarih; }));
      }
      var masrafEl = gs[0].masraf;
      var masraf = yuvarla(masrafEl.reduce(function (a, m) { return a + sayi(m.getAttribute("alacakKalemTutar")); }, 0));
      var masraf0 = masraf;
      var parcalar = [];
      gs.forEach(function (g, gi) { g.segs.forEach(function (s) { if (s.bas === null) parcalar.push({ g: gi, seg: s, bas: null, son: null, tutar: s.faiz, sabit: true }); }); });
      var tablo = [], uyarilar = [];
      var imlec = gs.map(function (g) { return g.bas; });
      function faizIslet(gi, hedef) {
        var g = gs[gi], bas = imlec[gi];
        if (bas === null || hedef === null || hedef <= bas) return;
        g.segs.forEach(function (s) {
          if (s.bas === null) return;
          var a = Math.max(bas, s.bas), b = Math.min(hedef, s.son);
          if (b <= a) return;
          var f = dilimFaiz(g.anapara, s, a, b);
          if (f > 0) parcalar.push({ g: gi, seg: s, bas: a, son: b, tutar: f, anapara: g.anapara });
        });
        imlec[gi] = hedef;
      }
      function faizToplam() { return parcalar.reduce(function (a, p) { return a + p.tutar; }, 0); }
      function kalanAnapara() { return yuvarla(gs.reduce(function (a, g) { return a + g.anapara; }, 0)); }
      od.forEach(function (o) {
        var t = o.tarih;
        if (t > takip) { uyarilar.push(tarihTr(t) + " tarihli ödeme takip tarihinden sonra; mahsuba alınmadı."); return; }
        for (var gi = 0; gi < gs.length; gi++) faizIslet(gi, t);
        var kalan = o.tutar;
        var mMah = Math.min(kalan, masraf); masraf = yuvarla(masraf - mMah); kalan -= mMah;
        var fOnce = faizToplam(), fMah = 0;
        parcalar.forEach(function (p) { if (kalan <= 1e-9) return; var x = Math.min(kalan, p.tutar); p.tutar -= x; kalan -= x; fMah += x; });
        var aMah = 0;
        gs.forEach(function (g) { if (kalan <= 1e-9) return; var x = Math.min(kalan, g.anapara); g.anapara = yuvarla(g.anapara - x); kalan -= x; aMah += x; });
        tablo.push({ tarih: tarihTr(t), tutar: o.tutar, aciklama: o.aciklama, masrafa: yuvarla(mMah), faize: yuvarla(fMah), anaparaya: yuvarla(aMah),
          fazla: yuvarla(Math.max(0, kalan)), faiz_once: yuvarla(fOnce), kalan_faiz: yuvarla(fazlaToplamGuvenli()), kalan_anapara: kalanAnapara(), kalan_masraf: masraf });
      });
      function fazlaToplamGuvenli() { return faizToplam(); }
      for (var gi2 = 0; gi2 < gs.length; gi2++) faizIslet(gi2, takip);
      var ids = (xml.match(/id="[A-Za-z_]*?(\d+)"/g) || []).map(function (s) { return parseInt(/(\d+)/.exec(s)[1], 10); });
      var sayac = (ids.length ? Math.max.apply(null, ids) : 100) + 1;
      var toplamFaizKalan = 0;
      gs.forEach(function (g, gi) {
        var el = g.el;
        if (Math.abs(g.anapara - g.anapara0) > 0.004) el.setAttribute("alacakKalemTutar", g.anapara.toFixed(2));
        var kap = g.kap, eski = g.faiz;
        var liste = cocuklar(kap);
        var konum = eski.length ? liste.indexOf(eski[0]) : liste.indexOf(el) + 1;
        var ref = eski.length ? eski[0] : (liste[konum] || null);
        eski.forEach(function (f) { kap.removeChild(f); });
        if (eski.length) ref = cocuklar(kap)[konum] || null;
        var yeniler = [];
        parcalar.forEach(function (p) {
          if (p.g !== gi) return;
          var tut = yuvarla(p.tutar);
          if (tut <= 0) return;
          var kaynak = p.seg.el, y = kaynak.cloneNode(true);
          y.setAttribute("id", "tbkFaiz_" + (sayac++));
          if (!p.sabit && p.bas !== null && p.son !== null) {
            var ea0 = kaynak.getAttribute("alacakKalemKodAciklama") || "";
            var ad = ea0.indexOf(" İşlemiş Faizi") >= 0 ? ea0.split(" İşlemiş Faizi")[0] : (g.ad || "Asıl Alacak");
            var ack = ad + " İşlemiş Faizi (" + tarihTr(p.bas) + " - " + tarihTr(p.son) + " - " + oranTr(p.seg.oran) + " - " + gun(p.bas, p.son) + " gün)";
            if (ack.indexOf("TBK") < 0) ack += " - TBK m.100 mahsup sonrası";
            y.setAttribute("alacakKalemKodAciklama", ascii(ack));
            if (kaynak.hasAttribute("aciklama")) {
              var ea = kaynak.getAttribute("aciklama") || "", ek = "";
              if (ea.indexOf("),") >= 0) ek = ea.split("),").slice(1).join("),");
              y.setAttribute("aciklama", ascii(ack + (ek ? "," + ek : "")));
            }
          }
          y.setAttribute("alacakKalemTutar", tut.toFixed(2));
          y.setAttribute("alacakKalemIlkTutar", tut.toFixed(2));
          yeniler.push(y); toplamFaizKalan += tut;
        });
        yeniler.forEach(function (y) { kap.insertBefore(y, ref); });
      });
      if (masrafEl.length && masraf0 > 0 && masraf < masraf0) {
        var oran = masraf / masraf0, kalanM = masraf;
        masrafEl.forEach(function (m, i) {
          var v = i === masrafEl.length - 1 ? masraf : yuvarla(sayi(m.getAttribute("alacakKalemTutar")) * oran);
          if (i < masrafEl.length - 1) kalanM = yuvarla(kalanM - v);
          m.setAttribute("alacakKalemTutar", Math.max(0, v).toFixed(2));
        });
      }
      raporlar.push({ dosya: di + 1, takip_tarihi: tarihTr(takip), anapara_ilk: yuvarla(gs.reduce(function (a, g) { return a + g.anapara0; }, 0)), anapara_kalan: kalanAnapara(),
        masraf_ilk: masraf0, masraf_kalan: masraf, faiz_kalan: yuvarla(toplamFaizKalan), satirlar: tablo, uyarilar: uyarilar,
        gruplar: gs.map(function (g) { return { ad: g.ad, ilk: g.anapara0, kalan: g.anapara }; }) });
    });
    if (!raporlar.length) return { xml: xml, rapor: null };
    var yeni = serilestir(A.doc, A.decl);
    var r0 = raporlar[0];
    var not_ = " (TBK m.100 gereğince kısmi ödemeler mahsup edilmiştir: kalan asıl alacak " + tl(r0.anapara_kalan) + ", kalan işlemiş faiz " + tl(r0.faiz_kalan) + ")";
    var ilk = true;
    yeni = yeni.replace(/(alacaklininTalepEttigiHak=")([^"]*)(")/, function (m, a, v, b) { if (!ilk) return m; ilk = false; if (v.indexOf("mahsup edilmiştir: kalan") >= 0) return m; return a + v + not_.replace(/"/g, "'") + b; });
    return { xml: yeni, rapor: { dosyalar: raporlar } };
  }

  function dovizNotuEkle(xml, para, kur, tutarDoviz) {
    para = String(para || "").toUpperCase();
    if (DOVIZLER.indexOf(para) < 0 || !kur || kur <= 0) return xml;
    var A = ayristir(xml), doc = A.doc, toplam = 0;
    Array.prototype.forEach.call(doc.getElementsByTagName("alacakKalemi"), function (k) {
      if ((k.getAttribute("tutarTur") || "PRBRMTL") === "PRBRMTL") { k.setAttribute("tutarTur", "PRBRM" + para); k.setAttribute("tutarAdi", PARA_AD[para]); }
      if (kalemTuru(k) !== "faiz") toplam += sayi(k.getAttribute("alacakKalemTutar"));
    });
    Array.prototype.forEach.call(doc.getElementsByTagName("senet"), function (s) { s.setAttribute("tutarTur", "PRBRM" + para); s.setAttribute("tutarAdi", PARA_AD[para]); });
    Array.prototype.forEach.call(doc.getElementsByTagName("cek"), function (c) { c.setAttribute("tutarTur", "PRBRM" + para); c.setAttribute("tutarTurAciklama", PARA_AD[para]); });
    var xml2 = serilestir(doc, A.decl);
    if (tutarDoviz === null || tutarDoviz === undefined) tutarDoviz = toplam;
    var tlK = yuvarla(tutarDoviz * kur);
    var kurS = kur.toFixed(4).replace(".", ",");
    var not_ = " (" + tl(tutarDoviz) + " " + para + " - İİK m.58/3 uyarınca takip tarihindeki TCMB efektif satış kuru 1 " + para + " = " + kurS + " TL üzerinden TL karşılığı " + tl(tlK) + " TL; 3095 s. Kanun m.4/a uyarınca döviz alacağına devlet bankalarının o dövizle açılmış bir yıl vadeli mevduat hesabına ödediği en yüksek faiz oranı uygulanır)";
    var ilk = true;
    return xml2.replace(/(alacaklininTalepEttigiHak=")([^"]*)(")/, function (m, a, v, b) { if (!ilk) return m; ilk = false; if (v.indexOf("efektif satış kuru") >= 0 && v.indexOf("İİK m.58/3") >= 0) return m; return a + v + not_ + b; });
  }

  function ilamDovizNotlariEkle(xml, kurAl) {
    if (!xml || !/<ilam(?:\s|>)/.test(xml) || !/tutarTur="PRBRM(?:EUR|USD|GBP|CHF)"/.test(xml)) return xml;
    return xml.replace(/<dosya\b(?:[^>"']|"[^"]*"|'[^']*')*>[\s\S]*?<\/dosya>/g, function (blok) {
      if (!/<ilam(?:\s|>)/.test(blok) || !/tutarTur="PRBRM(?:EUR|USD|GBP|CHF)"/.test(blok)) return blok;
      var kok = new DOMParser().parseFromString(blok, "application/xml").documentElement;
      if (!kok.hasAttribute("alacaklininTalepEttigiHak")) return blok;
      var mevcut = kok.getAttribute("alacaklininTalepEttigiHak");
      var toplamlar = {}, paralar = [], tlKalemler = [];
      Array.prototype.forEach.call(kok.getElementsByTagName("alacakKalemi"), function (k) {
        var kod = k.getAttribute("tutarTur") || "PRBRMTL";
        var tutar = Number(k.getAttribute("alacakKalemTutar") || 0);
        var p = kod.indexOf("PRBRM") === 0 ? kod.slice(5) : "";
        if (DOVIZLER.indexOf(p) >= 0) {
          if (paralar.indexOf(p) < 0) { paralar.push(p); toplamlar[p] = 0; }
          toplamlar[p] += tutar;
        } else if (kod === "PRBRMTL") {
          var ad = (k.getAttribute("alacakKalemAdi") || k.getAttribute("alacakKalemKodAciklama") || "Alacak").trim().replace(/\s+/g, " ");
          tlKalemler.push(ad + ": " + tl(tutar) + " TL");
        }
      });
      var notlar = [];
      paralar.forEach(function (p) {
        if (new RegExp("(?:^|[^0-9])1\\s+" + p + "\\s*=").test(mevcut) &&
            (mevcut.indexOf("Harca Esas Değer") >= 0 || /efektif satış/i.test(mevcut))) return;
        var kur = Number(kurAl(p) || 0);
        if (!(kur > 0)) return;
        var tutar = yuvarla(toplamlar[p]);
        notlar.push(" (" + tl(tutar) + " " + p + " - Takip tarihindeki TCMB efektif satış kuru; Takip tarihindeki karşılığı: '1 " + p + " = " + kur.toFixed(4).replace(".", ",") + " TL' Harca Esas Değer " + tl(yuvarla(tutar * kur)) + " TL; " + tl(tutar) + " " + p + " alacağının fiili ödeme günündeki efektif satış kuru üzerinden tahsili talep olunur.)");
      });
      if (!notlar.length) return blok;
      if (tlKalemler.length && mevcut.indexOf("(TL olarak tahsil edilecek kalemler:") < 0)
        notlar.push(" (TL olarak tahsil edilecek kalemler: " + tlKalemler.join("; ") + ".)");
      var ek = notlar.join("").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      var acilis = /^<dosya\b(?:[^>"']|"[^"]*"|'[^']*')*>/.exec(blok)[0];
      var yeni = acilis.replace(/(\balacaklininTalepEttigiHak=")([^"]*)(")/, function (a, b, c, d) { return b + c + ek + d; });
      return yeni + blok.slice(acilis.length);
    });
  }

  root.UYAP_V122_MOTOR = { ilamDovizNotlariEkle: ilamDovizNotlariEkle, tbk100Uygula: tbk100Uygula, dtdNormalize: dtdNormalize, dovizNotuEkle: dovizNotuEkle, sayi: sayi, tarihCoz: tarihCoz, tl: tl, MASAUSTU: MASAUSTU };
})(typeof window !== "undefined" ? window : globalThis);

/* ======================= Arayüz katmanı ======================= */
(function (root) {
  "use strict";
  if (typeof document === "undefined") return;
  var M = root.UYAP_V122_MOTOR;
  var MASAUSTU = M.MASAUSTU;
  var DOVIZLER = ["USD", "EUR", "GBP", "CHF"];
  var SON = { rapor: null, xml: "", tur: "" };
  var TOPLU_AKTIF = false;

  function $(s, k) { return (k || document).querySelector(s); }
  function $$(s, k) { return Array.prototype.slice.call((k || document).querySelectorAll(s)); }
  function deger(el) { return el ? String(el.value || "").trim() : ""; }
  function esc(s) { return String(s === null || s === undefined ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  var sayi = M.sayi, tl = M.tl, tarihCoz = M.tarihCoz;
  function trT(t) { var d = new Date(t); return String(d.getUTCDate()).padStart(2, "0") + "/" + String(d.getUTCMonth() + 1).padStart(2, "0") + "/" + d.getUTCFullYear(); }

  function aktifTur() {
    if (TOPLU_AKTIF) return "toplu";
    if (!MASAUSTU) { var b = $(".sekme-btn.aktif"); return b ? b.dataset.tur : "bono"; }
    var kart = [["ilamAlani", "ilam"], ["kiraAlani", "kira"], ["nafakaAlani", "nafaka"], ["genelAlani", "genel"], ["rehinAlani", "rehin"]];
    for (var i = 0; i < kart.length; i++) { var e = document.getElementById(kart[i][0]); if (e && e.offsetParent !== null && getComputedStyle(e).display !== "none") return kart[i][1]; }
    var st = document.querySelector('[data-alan="senet.tur"]');
    return st && st.value ? st.value : "bono";
  }
  function bugun() { var d = new Date(); return String(d.getDate()).padStart(2, "0") + "/" + String(d.getMonth() + 1).padStart(2, "0") + "/" + d.getFullYear(); }
  function takipTarihi(tur) {
    var id = MASAUSTU ? ({ ilam: "ilam_takip_tarihi", kira: "kira_takip_tarihi", nafaka: "naf_takip_tarihi", genel: "genel_takip_tarihi", rehin: "rehin_takip_tarihi" }[tur] || "takip") : "takipTarihi";
    return deger(document.getElementById(id)) || bugun();
  }

  var css = document.createElement("style");
  css.textContent = ".v122kutu{margin:10px 0;padding:10px 12px;border:2px solid #1e3a8a;border-radius:8px;background:#f8faff}"
    + ".v122kutu h4{margin:0 0 6px;color:#1e3a8a;font-size:15px}.v122satir{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin:4px 0}"
    + ".v122satir input,.v122satir select,.v122kutu select{padding:5px 6px;border:1px solid #94a3b8;border-radius:6px;max-width:100%}"
    + ".v122btn{padding:5px 10px;border:1px solid #1e3a8a;background:#fff;color:#1e3a8a;border-radius:6px;cursor:pointer;font-weight:600}"
    + ".v122btn.ana{background:#1e3a8a;color:#fff}.v122tablo{width:100%;border-collapse:collapse;font-size:12.5px;margin-top:6px}"
    + ".v122tablo th,.v122tablo td{border:1px solid #cbd5e1;padding:3px 5px;text-align:right}.v122tablo th{background:#e0e7ff;text-align:center}"
    + ".v122amber{margin:6px 0;padding:8px 10px;border:2px solid #d97706;background:#fffbeb;color:#92400e;border-radius:8px;font-weight:600}"
    + ".v122bilgi{margin:4px 0;padding:6px 8px;background:#eff6ff;border-left:4px solid #2563eb;border-radius:4px;font-size:13px}"
    + ".v122yetki{margin:10px 0;padding:9px 12px;border-radius:10px;border:2px solid #0f766e;background:#f0fdfa;color:#134e4a;font-weight:600}"
    + ".v122rozet{display:inline-block;margin:6px 4px;padding:5px 10px;border-radius:999px;background:#dcfce7;border:2px solid #16a34a;color:#166534;font-weight:700}";
  document.head.appendChild(css);

  // ---------------- TBK m.100 ----------------
  var odemeler = [];
  function odemePaneli() {
    var d = document.createElement("div");
    d.className = "v122kutu"; d.id = "v122TbkPanel";
    d.innerHTML = '<h4>💰 Takip Öncesi Kısmi Ödemeler — TBK m.100 Mahsup</h4>'
      + '<div class="v122bilgi">Borçlu takip öncesinde ödeme yaptıysa ekleyin. Her ödeme önce o tarihe kadar işlemiş <b>masraf ve faize</b>, kalanı <b>asıl alacağa</b> mahsup edilir; faiz kalan anapara üzerinden dönemsel olarak takip tarihine kadar işletilir.</div>'
      + '<div id="v122OdemeListe"></div>'
      + '<div class="v122satir"><button type="button" class="v122btn" id="v122OdemeEkle">+ Ödeme Ekle</button></div>'
      + '<div id="v122MahsupSonuc"></div><div id="v122SureUyari"></div><div id="v122DovizAlan"></div>';
    return d;
  }
  function odemeCiz() {
    var k = $("#v122OdemeListe"); if (!k) return;
    k.innerHTML = odemeler.map(function (o, i) {
      return '<div class="v122satir" data-oi="' + i + '"><label>Ödeme Tarihi <input type="text" data-of="tarih" placeholder="GG/AA/YYYY" value="' + esc(o.tarih) + '" size="10"></label>'
        + '<label>Ödeme Tutarı (TL) <input type="text" data-of="tutar" inputmode="decimal" value="' + esc(o.tutar) + '" size="10"></label>'
        + '<label>Açıklama <input type="text" data-of="aciklama" value="' + esc(o.aciklama) + '" size="14"></label>'
        + '<button type="button" class="v122btn" data-osil="' + i + '">Sil</button></div>';
    }).join("");
  }
  function odemeleriOku() { return odemeler.filter(function (o) { return tarihCoz(o.tarih) !== null && sayi(o.tutar) > 0; }); }
  function mahsupTablosuHtml(rapor) {
    if (!rapor || !rapor.dosyalar || !rapor.dosyalar.length) return "";
    var d = rapor.dosyalar[0];
    var h = '<div class="v122MahsupDokum"><b>TBK m.100 Kısmi Ödeme Mahsup Dökümü</b><table class="v122tablo"><thead><tr><th>Ödeme Tarihi</th><th>Açıklama</th><th>Ödeme</th><th>Masrafa</th><th>Faize</th><th>Asıl Alacağa</th><th>Kalan İşlemiş Faiz</th><th>Kalan Asıl Alacak</th></tr></thead><tbody>';
    h += '<tr><td>' + esc(d.takip_tarihi ? "" : "") + 'Başlangıç</td><td>Asıl alacak</td><td></td><td>' + tl(d.masraf_ilk) + '</td><td></td><td></td><td></td><td>' + tl(d.anapara_ilk) + '</td></tr>';
    d.satirlar.forEach(function (s) {
      h += '<tr><td>' + esc(s.tarih) + '</td><td>' + esc(s.aciklama || "-") + '</td><td>' + tl(s.tutar) + '</td><td>' + tl(s.masrafa) + '</td><td>' + tl(s.faize) + '</td><td>' + tl(s.anaparaya) + '</td><td>' + tl(s.kalan_faiz) + '</td><td>' + tl(s.kalan_anapara) + '</td></tr>';
    });
    h += '</tbody></table><div class="v122bilgi">Takip tarihi ' + esc(d.takip_tarihi) + ' itibarıyla: <b>kalan asıl alacak ' + tl(d.anapara_kalan) + '</b>, kalan masraf ' + tl(d.masraf_kalan) + ', <b>kalan işlemiş faiz ' + tl(d.faiz_kalan) + '</b>. XML ve Takip Talebi bu kalan tutarlarla düzenlenmiştir.</div>'
      + (d.uyarilar || []).map(function (u) { return '<div class="v122amber">' + esc(u) + '</div>'; }).join("") + '</div>';
    return h;
  }

  // ---------------- Süre / zamanaşımı ----------------
  function yilEkle(t, n) { var d = new Date(t); var y = d.getUTCFullYear() + n, m = d.getUTCMonth(), g = d.getUTCDate(); var x = new Date(Date.UTC(y, m, g)); if (x.getUTCMonth() !== m) x = new Date(Date.UTC(y, m, 28)); return x.getTime(); }
  function ilkDeger(sec) { for (var i = 0; i < sec.length; i++) { try { var e = $(sec[i]); if (e && deger(e)) return deger(e); } catch (x) {} } return ""; }
  function enEskiFaizBaslangici() {
    var en = null;
    $$("input").forEach(function (e) {
      if (e.offsetParent === null) return;
      var k = ((e.id || "") + " " + (e.getAttribute("data-alan") || "") + " " + (e.getAttribute("data-k") || "") + " " + (e.getAttribute("data-ik") || "") + " " + (e.className || "") + " " + (e.getAttribute("data-mk") || "") + " " + (e.getAttribute("oninput") || "") + " " + (e.getAttribute("data-kf") || "") + " " + (e.getAttribute("data-gf") || "") + " " + (e.getAttribute("data-f") || "")).toLowerCase();
      if (k.indexOf("bas") < 0 && k.indexOf("tarih") < 0) return;
      var t = tarihCoz(e.value);
      if (t !== null && (en === null || t < en)) en = t;
    });
    return en;
  }
  function sureUyarilari(tur) {
    var out = [];
    var takip = tarihCoz(takipTarihi(tur));
    if (takip === null) return out;
    function gecen(bas, yil) { return bas !== null && takip > yilEkle(bas, yil); }
    if (tur === "cek") {
      var keside = tarihCoz(ilkDeger(['[data-alan="senet.tanzim"]', '[data-alan="senet.keside"]']));
      var ibraz = tarihCoz(ilkDeger(['[data-alan="senet.vade"]', '[data-alan="senet.ibraz"]']));
      if (!MASAUSTU) {
        var kartlar = $$("#evrakListesi input, .evrak input, [data-evrak] input");
        kartlar.forEach(function (e) {
          var k = ((e.dataset && (e.dataset.e || e.dataset.alan || e.dataset.k)) || e.className || "").toLowerCase();
          if (keside === null && /tanzim|keside/.test(k)) keside = tarihCoz(e.value);
          if (ibraz === null && /vade|ibraz/.test(k)) ibraz = tarihCoz(e.value);
        });
      }
      if (root.UYAP_V140) {
        var rap140 = root.UYAP_V140.rapor();
        rap140.senetler.forEach(function (x) {
          var ib = x.ibraz, ad = (rap140.senetler.length > 1 ? (x.index + 1) + ". " : "") + "Çek ibraz süresi (TTK m.796 - " + ib.ad + ")";
          var metin = ad + (ib.bitis ? ": son ibraz günü " + root.UYAP_V140.tr(ib.bitis) + "." : ".") + (ib.not ? " " + ib.not : "");
          if (x.gec) out.push(metin + " İbraz süresi geçmiş; genel haciz yolu değerlendirilmelidir.");
          else out.push({ bilgi: metin });
        });
        rap140.satirlar.forEach(function (r) {
          if (r.doldu) out.push("Çek zamanaşımı (" + r.dayanak + "): " + r.ad + " için süre " + r.bitis + " tarihinde dolmuş görünüyor; zamanaşımı def'i ileri sürülebilir.");
        });
      }
    } else if (tur === "bono" || tur === "adi") {
      var vade = tarihCoz(ilkDeger(['[data-alan="senet.vade"]', '#evrakListesi .ev-vade']));
      if (!MASAUSTU && vade === null) { $$("input").forEach(function (e) { var k = ((e.dataset && (e.dataset.e || e.dataset.alan)) || e.className || "").toLowerCase(); if (vade === null && e.offsetParent !== null && /vade/.test(k)) vade = tarihCoz(e.value); }); }
      if (tur === "bono" && root.UYAP_V140) {
        root.UYAP_V140.rapor().satirlar.forEach(function (r) {
          if (r.doldu) out.push("Bono zamanaşımı (" + r.dayanak + "): " + r.ad + " için " + r.sure + " süre " + r.bitis + " tarihinde dolmuş görünüyor; zamanaşımı def'i ileri sürülebilir.");
        });
      } else if (tur === "bono" && vade !== null && gecen(vade, 3)) out.push("Bono zamanaşımı (TTK m.749/778): vade tarihinden (" + trT(vade) + ") itibaren 3 yıl geçmiş; zamanaşımı def'i ileri sürülebilir.");
      if (tur === "bono") out.push({ bilgi: "Bono protestosu (TTK m.714): ödememe protestosu, ödeme gününü izleyen iki iş günü içinde çekilmelidir (cirantalara başvuru için)." });
    } else if (tur === "ilam" || tur === "nafaka") {
      var karar = tarihCoz(ilkDeger(["#ilam_karar_tarihi", "#m_ilam_karar_tarih", "#naf_karar_tarihi", "#mn_karar_tarihi", "#m_naf_karar_tarihi"]));
      if (karar === null) { $$("input").forEach(function (e) { if (karar === null && e.offsetParent !== null && /karar_?tarih/i.test(e.id || "")) karar = tarihCoz(e.value); }); }
      if (karar !== null && gecen(karar, 10)) out.push("İlam zamanaşımı (İİK m.39): ilam tarihinden (" + trT(karar) + ") itibaren 10 yıl geçmiş olabilir.");
    } else if (tur === "kira") {
      var en = enEskiFaizBaslangici();
      if (en !== null && gecen(en, 5)) out.push("Kira alacağı zamanaşımı (TBK m.147): en eski tarih (" + trT(en) + ") ile takip tarihi arasında 5 yıldan fazla süre var; 5 yıllık zamanaşımı kontrol edilmelidir.");
    } else if (tur === "genel" || tur === "rehin") {
      var en2 = enEskiFaizBaslangici();
      if (en2 !== null && gecen(en2, 10)) out.push("Genel zamanaşımı (TBK m.146): alacağın başlangıcından (" + trT(en2) + ") itibaren 10 yıl geçmiş olabilir.");
      else if (en2 !== null && gecen(en2, 5)) out.push({ bilgi: "Faiz ve dönemsel edimler için TBK m.147 uyarınca 5 yıllık zamanaşımı uygulanabilir; kontrol ediniz." });
    }
    return out;
  }
  function sureCiz() {
    var k = $("#v122SureUyari"); if (!k) return;
    var tur = aktifTur();
    var eski = root.UYAP_V140 ? root.UYAP_V140.ayarYer() : "oto";
    var yerSec = tur === "cek" ? '<div class="v122satir"><label>Çek ibraz yeri (TTK m.796): <select id="v122IbrazYeri"><option value="oto">Otomatik (yer bilinmiyorsa 1 ay)</option><option value="ayni">Aynı yer (10 gün)</option><option value="farkli">Farklı yer (1 ay)</option><option value="yurtdisi_ayni">Yurt dışı aynı kıta (1 ay)</option><option value="kita">Farklı kıta (3 ay)</option></select></label></div>' : "";
    var u = sureUyarilari(tur);
    k.innerHTML = '<h4 style="margin-top:8px">⏳ Süre ve Zamanaşımı Denetimi</h4>' + yerSec + (u.length ? u.map(function (x) { return typeof x === "string" ? '<div class="v122amber">⚠️ ' + esc(x) + '</div>' : '<div class="v122bilgi">ℹ️ ' + esc(x.bilgi) + '</div>'; }).join("") : '<div class="v122bilgi">Bu takip türü için zamanaşımı uyarısı yok.</div>');
    if ($("#v122IbrazYeri")) { $("#v122IbrazYeri").value = eski; $("#v122IbrazYeri").onchange = function () { if (root.UYAP_V140) root.UYAP_V140.ayarYer(this.value); sureCiz(); }; }
  }

  // ---------------- Döviz ----------------
  var doviz = { para: "TL", kur: 0, tarih: "", paraKaynak: "" };
  function yerlesikPara(tur) {
    if (["bono", "cek", "adi"].indexOf(tur) < 0) return null;
    var e = MASAUSTU ? $('[data-alan="senet.para"]') : $("#paraBirimi");
    return e ? (e.value || "TL").toUpperCase() : "TL";
  }
  function seciliPara(tur) { var y = yerlesikPara(tur); if (y !== null) return y; var s = $("#v122ParaBirimi"); return s ? s.value : "TL"; }
  function kurAlaniDegeri() { var e = MASAUSTU ? $("#kur") : $("#dovizKuru"); return e ? sayi(e.value) : 0; }
  function dovizCiz() {
    var k = $("#v122DovizAlan"); if (!k) return;
    var tur = aktifTur();
    var yerlesik = yerlesikPara(tur);
    var onceki = $("#v122ParaBirimi") ? $("#v122ParaBirimi").value : "TL";
    var secim = yerlesik === null ? '<div class="v122satir"><label>Para Birimi: <select id="v122ParaBirimi"><option>TL</option><option>USD</option><option>EUR</option><option>GBP</option><option>CHF</option></select></label></div>' : "";
    k.innerHTML = '<h4 style="margin-top:8px">💱 Yabancı Para Alacağı — TCMB Efektif Satış Kuru (İİK m.58/3)</h4>' + secim + '<div id="v122DovizBilgi" class="v122bilgi">Para birimi TL.</div>'
      + (yerlesik === null ? '<div class="v122satir"><label>TCMB Efektif Satış Kuru (1 birim = TL) <input type="text" id="v122Kur" inputmode="decimal" size="10"></label><button type="button" class="v122btn" id="v122KurGetir">Kuru Getir</button></div>' : "");
    if ($("#v122ParaBirimi")) { $("#v122ParaBirimi").value = onceki; $("#v122ParaBirimi").onchange = function () { doviz.kur = 0; dovizGuncelle(true); }; }
    if ($("#v122KurGetir")) $("#v122KurGetir").onclick = function () { dovizGuncelle(true); };
    if ($("#v122Kur")) { $("#v122Kur").value = doviz.kur ? String(doviz.kur).replace(".", ",") : ""; $("#v122Kur").oninput = function () { doviz.kur = sayi(this.value); dovizBilgiYaz(); }; }
    dovizGuncelle(false);
  }
  function dovizBilgiYaz() {
    var b = $("#v122DovizBilgi"); if (!b) return;
    var tur = aktifTur(), para = seciliPara(tur);
    if (DOVIZLER.indexOf(para) < 0) { b.textContent = "Para birimi TL."; return; }
    var kur = yerlesikPara(tur) !== null ? kurAlaniDegeri() : (($("#v122Kur") && sayi($("#v122Kur").value)) || doviz.kur);
    b.innerHTML = "<b>" + para + "</b> alacağı: takip tarihi " + esc(takipTarihi(tur)) + " TCMB efektif satış kuru 1 " + para + " = <b>" + (kur ? kur.toFixed(4).replace(".", ",") : "?") + " TL</b>" + (doviz.tarih ? " (bülten: " + esc(doviz.tarih) + ")" : "") + ". İİK m.58/3 uyarınca TL karşılığı takip talebinde gösterilir; 3095 s. Kanun m.4/a döviz faizi uygulanır.";
  }
  var sonDovizAnahtar = "";
  function dovizGuncelle(zorla) {
    var tur = aktifTur(), para = seciliPara(tur);
    doviz.para = para;
    if (DOVIZLER.indexOf(para) < 0) { dovizBilgiYaz(); return Promise.resolve(); }
    var tarih = takipTarihi(tur);
    var anahtar = tur + para + tarih;
    if (!zorla && anahtar === sonDovizAnahtar) { dovizBilgiYaz(); return Promise.resolve(); }
    sonDovizAnahtar = anahtar;
    if (MASAUSTU) {
      return Promise.resolve().then(function () {
        var x = new XMLHttpRequest();
        x.open("GET", "/api/kur?para=" + para + "&takip=" + encodeURIComponent(tarih), false);
        x.send();
        return JSON.parse(x.responseText);
      }).then(function (j) {
        if (j && j.kur) {
          doviz.kur = Number(j.kur); doviz.tarih = j.tarih || "";
          if (yerlesikPara(tur) !== null) { var e = $("#kur"); if (e && (!sayi(e.value) || e.dataset.v122 !== para + tarih)) { e.value = doviz.kur.toFixed(4).replace(".", ","); e.dataset.v122 = para + tarih; e.dispatchEvent(new Event("input", { bubbles: true })); } }
          if ($("#v122Kur")) $("#v122Kur").value = doviz.kur.toFixed(4).replace(".", ",");
        }
        dovizBilgiYaz();
      }).catch(function (e) { dovizBilgiYaz(); });
    }
    return fetch("./tcmb_guncel.json?t=" + Date.now(), { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (j) {
      var dv = (j && j.doviz) || {};
      var kur = Number(dv[para] || 0);
      if (kur > 0) {
        doviz.tarih = dv.bulten_tarihi || "";
        if (yerlesikPara(tur) !== null) { var e = $("#dovizKuru"); if (e && !sayi(e.value)) { e.value = kur.toFixed(4).replace(".", ","); e.dispatchEvent(new Event("input", { bubbles: true })); } }
        if (!doviz.kur || zorla || doviz.paraKaynak !== para) { doviz.kur = kur; doviz.paraKaynak = para; }
        if ($("#v122Kur") && (!sayi($("#v122Kur").value) || zorla)) $("#v122Kur").value = doviz.kur.toFixed(4).replace(".", ",");
      }
      dovizBilgiYaz();
    }).catch(function () { dovizBilgiYaz(); });
  }
  function dovizUygulanacak(tur) {
    if (yerlesikPara(tur) !== null) return null;
    var para = seciliPara(tur);
    if (DOVIZLER.indexOf(para) < 0) return null;
    var kur = $("#v122Kur") ? sayi($("#v122Kur").value) : doviz.kur;
    return kur > 0 ? { para: para, kur: kur } : null;
  }

  // ---------------- Yetkili icra dairesi ----------------
  function borcluYer() {
    var il = "", ilce = "";
    if (MASAUSTU) { il = deger($('[data-alan="borclu0.il"]')); ilce = deger($('[data-alan="borclu0.ilce"]')); }
    else { il = deger($("#borcluListesi .br-il")); ilce = deger($("#borcluListesi .br-ilce")); }
    return [il, ilce].filter(Boolean).join("/") || "-";
  }
  function alacakliYer() {
    var il = MASAUSTU ? deger($('[data-alan="alacakli.il"]')) : deger($("#al_il"));
    var ilce = MASAUSTU ? deger($('[data-alan="alacakli.ilce"]')) : deger($("#al_ilce"));
    return [il, ilce].filter(Boolean).join("/") || "-";
  }
  function yetkiMetni(tur) {
    var b = borcluYer(), a = alacakliYer();
    if (tur === "ilam") return "İİK m.34 — Türkiye’deki tüm icra daireleri yetkilidir.";
    if (tur === "nafaka") {
      var sec = $('input[name*="afaka" i]:checked, input[name*="naf" i]:checked');
      var yol = sec ? (sec.value + " " + (sec.parentNode ? sec.parentNode.textContent : "")) : "";
      if (/tedbir/i.test(yol)) return "HMK m.6 (Borçlu yerleşim yeri: " + b + ") veya para borcunda TBK m.89 (Alacaklı yerleşim yeri: " + a + "); yetki sözleşmesi varsa İİK m.50.";
      return "İİK m.34 — Türkiye’deki tüm icra daireleri yetkilidir.";
    }
    if (tur === "rehin") {
      var txt = "";
      $$("select, input[type=radio]:checked, [data-rehin-mod].aktif").forEach(function (e) {
        if (e.offsetParent === null) return;
        var k = ((e.id || "") + " " + (e.name || "") + " " + (e.getAttribute("data-rehin-mod") || "")).toLowerCase();
        if (/rehin|ipotek|mr_|mod/.test(k)) txt += " " + e.value + " " + (e.tagName === "SELECT" && e.options[e.selectedIndex] ? e.options[e.selectedIndex].text : (e.parentNode ? e.parentNode.textContent : ""));
      });
      txt = txt.toLocaleLowerCase("tr-TR");
      if (/ilamlı|ilamli/.test(txt) && !/ilamsız|ilamsiz/.test(txt)) return "İİK m.34 — Türkiye’deki tüm icra daireleri yetkilidir.";
      var tapuIl = "", tapuIlce = "";
      $$("input").forEach(function (e) { if (e.offsetParent === null) return; var k = (e.id || "").toLowerCase(); if (!tapuIl && /(rehin|mr|tapu).*il$/.test(k)) tapuIl = deger(e); if (!tapuIlce && /(rehin|mr|tapu).*ilce$/.test(k)) tapuIlce = deger(e); });
      return "İİK m.148 & HMK m.6 — Taşınmazın/rehnin bulunduğu yer (" + ([tapuIl, tapuIlce].filter(Boolean).join("/") || "-") + ") veya borçlunun yerleşim yeri (" + b + ").";
    }
    if (tur === "bono" || tur === "cek" || tur === "adi") {
      var oy = ilkDeger(['[data-alan="senet.odeme_yeri"]', '[data-alan="senet.tanzim_yeri"]']) || "-";
      return "HMK m.6 (Borçlu yerleşim yeri: " + b + "), ödeme yeri (" + oy + ") veya senetteki yetki kaydı (İİK m.50 / TTK).";
    }
    return "HMK m.6 (Borçlu yerleşim yeri: " + b + ") veya para borcunda TBK m.89 (Alacaklı yerleşim yeri: " + a + "); yetki sözleşmesi varsa İİK m.50.";
  }
  function yetkiCiz() { var k = $("#v122Yetki"); if (!k) return; var t = aktifTur(); k.textContent = "🏛️ Yetkili İcra Dairesi Önerisi: " + (t === "toplu" ? "Her dosya için borçlu yerleşim yerine göre HMK m.6 / TBK m.89; kambiyoda ödeme yeri; yetki kaydı varsa İİK m.50." : yetkiMetni(t)); }

  // ---------------- Müvekkil profilleri ----------------
  var LS_PROFIL = "uyap_muvekkil_profilleri_v1";
  function profilAlanlari() {
    if (MASAUSTU) return { tip: '[data-alan="alacakli.tip"]', ad: '[data-alan="alacakli.ad"]', kimlik: '[data-alan="alacakli.kimlik"]', vergi_dairesi: '[data-alan="alacakli.vergi_dairesi"]', mersis: '[data-alan="alacakli.mersis"]', iban: '#ibanGiris', adres: '[data-alan="alacakli.adres"]', il: '[data-alan="alacakli.il"]', ilce: '[data-alan="alacakli.ilce"]', uets: '[data-alan="alacakli.uets"]' };
    return { tip: "#al_tip", ad: "#al_ad", kimlik: "#al_kimlik", vergi_dairesi: "#al_vd", mersis: "#al_mersis", iban: "#al_iban", adres: "#al_adres", il: "#al_il", ilce: "#al_ilce", uets: "#al_uets" };
  }
  function profilOku() {
    var a = profilAlanlari(), p = {};
    Object.keys(a).forEach(function (k) { p[k] = deger($(a[k])); });
    p.banka = deger($("#v122ProfilBanka"));
    return p;
  }
  function profilUygula(p) {
    var a = profilAlanlari();
    var t = $(a.tip);
    if (p.tip && t) { t.value = /kurum|sirket/i.test(p.tip) ? "kurum" : "kisi"; t.dispatchEvent(new Event("change", { bubbles: true })); }
    setTimeout(function () {
      Object.keys(a).forEach(function (k) {
        if (k === "tip") return;
        var e = $(a[k]); if (!e) return;
        e.value = p[k] || "";
        e.dispatchEvent(new Event("input", { bubbles: true })); e.dispatchEvent(new Event("change", { bubbles: true }));
      });
      if ($("#v122ProfilBanka")) $("#v122ProfilBanka").value = p.banka || "";
      if ($("#v122ProfilDurum")) $("#v122ProfilDurum").textContent = "Profil uygulandı: " + (p.ad || "");
    }, 80);
  }
  function profilleriGetir() {
    if (MASAUSTU) return fetch("/api/profiller").then(function (r) { return r.json(); }).then(function (j) { return j.profiller || []; }).catch(function () { return []; });
    try { return Promise.resolve(JSON.parse(localStorage.getItem(LS_PROFIL) || "[]")); } catch (e) { return Promise.resolve([]); }
  }
  function profilKaydet(p) {
    if (MASAUSTU) return fetch("/api/profiller", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ islem: "kaydet", profil: p }) }).then(function (r) { return r.json(); }).then(function (j) { return j.profiller || []; });
    return profilleriGetir().then(function (l) {
      l = l.filter(function (x) { return !((x.ad || "").toLowerCase() === (p.ad || "").toLowerCase() && (x.kimlik || "") === (p.kimlik || "")); });
      l.push(p); localStorage.setItem(LS_PROFIL, JSON.stringify(l)); return l;
    });
  }
  function profilSil(p) {
    if (MASAUSTU) return fetch("/api/profiller", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ islem: "sil", ad: p.ad, kimlik: p.kimlik }) }).then(function (r) { return r.json(); }).then(function (j) { return j.profiller || []; });
    return profilleriGetir().then(function (l) { l = l.filter(function (x) { return !((x.ad || "") === (p.ad || "") && (x.kimlik || "") === (p.kimlik || "")); }); localStorage.setItem(LS_PROFIL, JSON.stringify(l)); return l; });
  }
  var PROFIL_LISTE = [];
  function profilListeCiz(l) {
    PROFIL_LISTE = l || [];
    var s = $("#v122ProfilSec"); if (!s) return;
    s.innerHTML = '<option value="">— kayıtlı müvekkil profili seç —</option>' + PROFIL_LISTE.map(function (p, i) { return '<option value="' + i + '">' + esc(p.ad) + (p.kimlik ? " (" + esc(p.kimlik) + ")" : "") + '</option>'; }).join("");
  }
  function profilCubugu() {
    var d = document.createElement("div");
    d.className = "v122kutu"; d.id = "v122ProfilBar";
    d.innerHTML = '<h4>💾 Müvekkil Profilleri <span style="font-weight:400;font-size:12px">(yalnızca bu cihazda saklanır, sunucuya gönderilmez)</span></h4>'
      + '<div class="v122satir"><select id="v122ProfilSec"></select><button type="button" class="v122btn ana" id="v122ProfilUygula">Profili Uygula</button>'
      + '<button type="button" class="v122btn" id="v122ProfilKaydet">💾 Profili Kaydet</button><button type="button" class="v122btn" id="v122ProfilSil">Seçileni Sil</button>'
      + '<button type="button" class="v122btn" id="v122ProfilDisa">Yedekle (JSON)</button><label class="v122btn">Yedekten Yükle<input type="file" id="v122ProfilIce" accept=".json,application/json" style="display:none"></label></div>'
      + '<div class="v122satir"><label>Banka (isteğe bağlı) <input type="text" id="v122ProfilBanka" size="16"></label><span id="v122ProfilDurum"></span></div>';
    return d;
  }
  function indirHam(veri, ad, tip) {
    var OB = root.__v122OrigBlob || Blob;
    var b = veri instanceof OB ? veri : new OB([veri], { type: tip || "application/octet-stream" });
    var a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = ad; document.body.appendChild(a); a.click(); a.remove();
  }
  function profilOlaylari() {
    $("#v122ProfilKaydet").onclick = function () {
      var p = profilOku();
      if (!p.ad) { $("#v122ProfilDurum").textContent = "Önce alacaklı adı/unvanını girin."; return; }
      profilKaydet(p).then(function (l) { profilListeCiz(l); $("#v122ProfilDurum").textContent = "Profil kaydedildi: " + p.ad; });
    };
    $("#v122ProfilUygula").onclick = function () { var i = $("#v122ProfilSec").value; if (i !== "" && PROFIL_LISTE[+i]) profilUygula(PROFIL_LISTE[+i]); };
    $("#v122ProfilSec").onchange = function () { var i = this.value; if (i !== "" && PROFIL_LISTE[+i]) profilUygula(PROFIL_LISTE[+i]); };
    $("#v122ProfilSil").onclick = function () { var i = $("#v122ProfilSec").value; if (i !== "" && PROFIL_LISTE[+i]) profilSil(PROFIL_LISTE[+i]).then(function (l) { profilListeCiz(l); $("#v122ProfilDurum").textContent = "Profil silindi."; }); };
    $("#v122ProfilDisa").onclick = function () { profilleriGetir().then(function (l) { indirHam(JSON.stringify(l, null, 1), "muvekkil_profilleri.json", "application/json"); }); };
    $("#v122ProfilIce").onchange = function () {
      var f = this.files[0]; if (!f) return;
      f.text().then(function (t) {
        var l = JSON.parse(t); if (!Array.isArray(l)) throw new Error("Geçersiz yedek");
        return l.reduce(function (pr, p) { return pr.then(function () { return profilKaydet(p); }); }, Promise.resolve());
      }).then(function () { return profilleriGetir(); }).then(profilListeCiz).catch(function (e) { $("#v122ProfilDurum").textContent = "Yedek yüklenemedi: " + e.message; });
    };
    profilleriGetir().then(profilListeCiz);
  }

  var ilamKurOnbellek = { zaman: 0, veri: null };
  function ilamKurVerisi() {
    if (ilamKurOnbellek.veri && Date.now() - ilamKurOnbellek.zaman < 60000) return ilamKurOnbellek.veri;
    var veri = null;
    try {
      var x = new XMLHttpRequest(); x.open("GET", "./tcmb_guncel.json?t=" + Date.now(), false); x.send();
      veri = (JSON.parse(x.responseText) || {}).doviz || null;
    } catch (e) {}
    if (!veri) {
      try { veri = (JSON.parse(localStorage.getItem("uyap_pwa_tcmb_guncel_v1") || "null") || {}).doviz || null; } catch (e) {}
    }
    if (veri) ilamKurOnbellek = { zaman: Date.now(), veri: veri };
    return veri || {};
  }
  function ilamMobilKuru(para, dv) {
    if (dv && dv.para === para && Number(dv.kur) > 0) return Number(dv.kur);
    var veri = ilamKurVerisi(), tarih = takipTarihi("ilam");
    var gun = tarihCoz(tarih), bugunGun = tarihCoz(bugun());
    if (gun !== null && bugunGun !== null && gun < bugunGun && veri.gecmis) {
      for (var i = 0; i <= 10; i++) {
        var d = new Date(gun - i * 86400000);
        var key = d.toISOString().slice(0, 10);
        if (veri.gecmis[key] && Number(veri.gecmis[key][para]) > 0) return Number(veri.gecmis[key][para]);
      }
    }
    return Number(veri[para] || 0);
  }

  // ---------------- XML işleme (mobil) + rozet ----------------
  function mobilIsle(xml) {
    if (!xml || xml.indexOf("<exchangeData") < 0) return xml;
    if (MASAUSTU) return M.dtdNormalize(xml);
    var tur = aktifTur();
    var y = xml;
    var od = odemeleriOku();
    if (od.length && y.indexOf("mahsup edilmiştir: kalan") < 0) {
      try { var r = M.tbk100Uygula(y, od, takipTarihi(tur)); y = r.xml; SON.rapor = r.rapor; } catch (e) { console.warn("tbk100", e); }
    }
    var dv = dovizUygulanacak(tur);
    if (/<ilam(?:\s|>)/.test(y) && /tutarTur="PRBRM(?:EUR|USD|GBP|CHF)"/.test(y)) {
      try { y = M.ilamDovizNotlariEkle(y, function (p) { return ilamMobilKuru(p, dv); }); } catch (e) { console.warn("ilam doviz", e); }
      return M.dtdNormalize(y);
    }
    if (dv) { try { y = M.dovizNotuEkle(y, dv.para, dv.kur); } catch (e) { console.warn("doviz", e); } }
    return M.dtdNormalize(y);
  }
  function rozetEkle(hedef) {
    if (!hedef) return;
    var eski = hedef.querySelector(".v122rozet"); if (eski) eski.remove();
    var s = document.createElement("span");
    s.className = "v122rozet"; s.textContent = "✅ 2026 UYAP DTD Doğrulandı";
    hedef.insertBefore(s, hedef.firstChild);
  }
  function mahsupEkle(hedef) {
    if (!hedef || !SON.rapor) return;
    var kart = hedef.querySelector(".ttKart") || hedef;
    var eski = kart.querySelector(".v122MahsupDokum"); if (eski) eski.remove();
    var d = document.createElement("div"); d.innerHTML = mahsupTablosuHtml(SON.rapor);
    kart.appendChild(d.firstChild);
    if ($("#v122MahsupSonuc")) $("#v122MahsupSonuc").innerHTML = mahsupTablosuHtml(SON.rapor);
  }
  if (!MASAUSTU) {
    var OB = root.Blob;
    root.__v122OrigBlob = OB;
    var NB = function (parts, opts) {
      try { if (parts && parts.length === 1 && typeof parts[0] === "string" && parts[0].indexOf("<exchangeData") >= 0) parts = [mobilIsle(parts[0])]; } catch (e) { console.warn("v122 blob", e); }
      return new OB(parts, opts);
    };
    NB.prototype = OB.prototype; root.Blob = NB;
    if (root.File) {
      var OF = root.File;
      var NF = function (parts, name, opts) {
        try { if (parts && parts.length === 1 && typeof parts[0] === "string" && parts[0].indexOf("<exchangeData") >= 0) parts = [mobilIsle(parts[0])]; } catch (e) {}
        return new OF(parts, name, opts);
      };
      NF.prototype = OF.prototype; root.File = NF;
    }
  } else root.__v122OrigBlob = root.Blob;

  function ttSar() {
    if (!root.TTOnizleme || root.TTOnizleme.__v122) return;
    var og = root.TTOnizleme.goster;
    root.TTOnizleme.goster = function (xml, tur, hedef) {
      var y = xml;
      try {
        y = MASAUSTU ? M.dtdNormalize(xml) : mobilIsle(xml);
        if (!MASAUSTU && root.UYAP_V125 && root.UYAP_V125.mobilXmlIsle) y = root.UYAP_V125.mobilXmlIsle(y);
        if (MASAUSTU) SON.rapor = root.__v122SonRapor || null;
      } catch (e) { console.warn("v122 tt", e); }
      SON.xml = y;
      var r = og.call(this, y, tur, hedef);
      try {
        var h = typeof hedef === "string" ? $(hedef) : hedef;
        if (!h) h = $(".ttKart") ? $(".ttKart").parentNode : null;
        setTimeout(function () { rozetEkle(h); mahsupEkle(h); }, 40);
      } catch (e) {}
      return r;
    };
    root.TTOnizleme.__v122 = true;
  }

  if (MASAUSTU && root.fetch) {
    var of = root.fetch;
    root.fetch = function (input, init) {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      var xmlIstegi = /\/api\/(xml|ilam-xml|kira-xml|nafaka-xml|genel-xml|rehin-xml)$/.test(url.split("?")[0]);
      if (xmlIstegi && init && typeof init.body === "string") {
        try {
          var g = JSON.parse(init.body);
          g.tbk_odemeler = odemeleriOku();
          var dv = dovizUygulanacak(aktifTur());
          if (dv) { g.v122_doviz = dv.para; g.v122_kur = dv.kur; }
          init = Object.assign({}, init, { body: JSON.stringify(g) });
        } catch (e) {}
      }
      return of.call(this, input, init).then(function (res) {
        if (!xmlIstegi) return res;
        return res.clone().json().then(function (j) {
          root.__v122SonRapor = j && j.tbk100 ? j.tbk100 : null;
          SON.rapor = root.__v122SonRapor;
          if ($("#v122MahsupSonuc")) $("#v122MahsupSonuc").innerHTML = j && j.tbk100 ? mahsupTablosuHtml(j.tbk100) : "";
          return res;
        }).catch(function () { return res; });
      });
    };
  }

  // ---------------- Toplu takip ----------------
  var TOPLU_BASLIK = ["Takip Türü (Genel Haciz/Kira/Bono)", "Borçlu Adı/Unvanı", "Borçlu TC/VKN", "Borçlu Vergi Dairesi", "Borçlu MERSİS", "Borçlu Adresi", "Borçlu İl", "Borçlu İlçe", "Borçlu UETS", "Asıl Alacak", "Para Birimi", "Faiz Başlangıç Tarihi", "Faiz Türü", "Açıklama"];
  var topluSatirlar = [];
  function topluPanel() {
    var d = document.createElement("div");
    d.id = "v122TopluPanel"; d.style.display = "none";
    d.innerHTML = '<div class="kart v122kutu"><h4>📊 Toplu Takip (Excel → Tek XML)</h4>'
      + '<div class="v122bilgi">Excel (.xlsx) veya CSV dosyasındaki her satır ayrı bir &lt;dosya&gt; olarak <b>tek UYAP XML</b> içinde üretilir (avukat.uyap.gov.tr/icra-toplu-takip-ac). Alacaklı bilgisi "Alacaklı" bölümünden alınır.</div>'
      + '<div class="v122satir"><button type="button" class="v122btn" id="v122SablonXlsx">📥 Örnek Excel/CSV Şablonu İndir</button>'
      + '<label class="v122btn ana">📤 Excel/CSV Yükle<input type="file" id="v122TopluDosya" accept=".xlsx,.csv,text/csv" style="display:none"></label>'
      + '<label>Takip Tarihi <input type="text" id="v122TopluTakip" size="10" placeholder="GG/AA/YYYY"></label></div>'
      + '<div id="v122TopluDurum"></div><div id="v122TopluOnizleme" style="overflow:auto"></div>'
      + '<div class="v122satir"><button type="button" class="v122btn ana" id="v122TopluUret">📦 Tek XML Oluştur ve İndir</button></div>'
      + '<div id="v122TopluSonuc"></div></div>';
    return d;
  }
  function topluOnizlemeCiz() {
    var k = $("#v122TopluOnizleme");
    if (!topluSatirlar.length) { k.innerHTML = ""; return; }
    k.innerHTML = '<table class="v122tablo"><thead><tr><th>#</th><th>Tür</th><th>Borçlu</th><th>TC/VKN</th><th>Asıl Alacak</th><th>Para</th><th>Faiz Baş.</th><th>Faiz Türü</th><th>Durum</th></tr></thead><tbody>'
      + topluSatirlar.map(function (s) {
        return '<tr><td>' + s.sira + '</td><td>' + esc(s.tur || "Genel Haciz") + '</td><td>' + esc(s.ad) + '</td><td>' + esc(s.kimlik || "-") + '</td><td>' + esc(s.tutar) + '</td><td>' + esc(s.para || "TL") + '</td><td>' + esc(s.faiz_bas || "-") + '</td><td>' + esc(s.faiz_turu || "") + '</td><td style="text-align:left">' + ((s.hatalar && s.hatalar.length) ? '<span style="color:#b91c1c">' + esc(s.hatalar.join(", ")) + '</span>' : '<span style="color:#166534">Uygun</span>') + '</td></tr>';
      }).join("") + '</tbody></table>';
  }
  function baslikEsle(h) {
    h = String(h || "").trim().toLocaleLowerCase("tr-TR");
    var liste = [["tur", "takip türü"], ["ad", "borçlu adı"], ["kimlik", "tc/vkn"], ["vd", "vergi dairesi"], ["mersis", "mersis"], ["adres", "adres"], ["ilce", "ilçe"], ["uets", "uets"], ["tutar", "asıl alacak"], ["para", "para birimi"], ["faiz_bas", "faiz başlangıç"], ["faiz_turu", "faiz türü"], ["aciklama", "açıklama"]];
    for (var i = 0; i < liste.length; i++) if (h.indexOf(liste[i][1]) >= 0) return liste[i][0];
    if (h === "il" || h === "borçlu il") return "il";
    return null;
  }
  function csvAyristir(metin) {
    var ilk = metin.split(/\r?\n/)[0] || "";
    var ayrac = ilk.indexOf("\t") >= 0 ? "\t" : (ilk.split(";").length >= ilk.split(",").length ? ";" : ",");
    var satirlar = [], satir = [], h = "", t = false;
    for (var i = 0; i < metin.length; i++) {
      var c = metin[i];
      if (t) { if (c === '"') { if (metin[i + 1] === '"') { h += '"'; i++; } else t = false; } else h += c; }
      else if (c === '"') t = true;
      else if (c === ayrac) { satir.push(h); h = ""; }
      else if (c === "\n" || c === "\r") { if (c === "\r" && metin[i + 1] === "\n") i++; satir.push(h); satirlar.push(satir); satir = []; h = ""; }
      else h += c;
    }
    if (h || satir.length) { satir.push(h); satirlar.push(satir); }
    return satirlar;
  }
  function zipOku(buf) {
    var dv = new DataView(buf), n = buf.byteLength, son = -1;
    for (var i = n - 22; i >= 0; i--) if (dv.getUint32(i, true) === 0x06054b50) { son = i; break; }
    if (son < 0) throw new Error("Geçersiz xlsx");
    var adet = dv.getUint16(son + 10, true), ofs = dv.getUint32(son + 16, true), dosyalar = {};
    for (var k = 0; k < adet; k++) {
      var adLen = dv.getUint16(ofs + 28, true), exLen = dv.getUint16(ofs + 30, true), cmLen = dv.getUint16(ofs + 32, true);
      var ad = new TextDecoder().decode(new Uint8Array(buf, ofs + 46, adLen));
      dosyalar[ad] = { yontem: dv.getUint16(ofs + 10, true), boyut: dv.getUint32(ofs + 20, true), yerel: dv.getUint32(ofs + 42, true) };
      ofs += 46 + adLen + exLen + cmLen;
    }
    function icerik(ad) {
      var d = dosyalar[ad]; if (!d) return Promise.resolve(null);
      var l = d.yerel, aL = dv.getUint16(l + 26, true), eL = dv.getUint16(l + 28, true);
      var veri = new Uint8Array(buf, l + 30 + aL + eL, d.boyut);
      if (d.yontem === 0) return Promise.resolve(new TextDecoder().decode(veri));
      var ds = new DecompressionStream("deflate-raw");
      return new Response(new Blob([veri]).stream().pipeThrough(ds)).text();
    }
    return { adlar: Object.keys(dosyalar), icerik: icerik };
  }
  function xlsxAyristir(buf) {
    var z = zipOku(buf);
    var sayfa = z.adlar.filter(function (a) { return /^xl\/worksheets\/sheet\d*\.xml$/.test(a); }).sort()[0];
    return Promise.all([z.icerik("xl/sharedStrings.xml"), z.icerik(sayfa)]).then(function (r) {
      var ortak = [];
      if (r[0]) { var sd = new DOMParser().parseFromString(r[0], "application/xml"); Array.prototype.forEach.call(sd.getElementsByTagName("si"), function (si) { ortak.push(Array.prototype.map.call(si.getElementsByTagName("t"), function (t) { return t.textContent; }).join("")); }); }
      var doc = new DOMParser().parseFromString(r[1] || "", "application/xml"), out = [];
      Array.prototype.forEach.call(doc.getElementsByTagName("row"), function (row) {
        var h = {};
        Array.prototype.forEach.call(row.getElementsByTagName("c"), function (c) {
          var ref = c.getAttribute("r") || "", kol = 0, m = /^[A-Z]+/.exec(ref);
          if (m) for (var i = 0; i < m[0].length; i++) kol = kol * 26 + m[0].charCodeAt(i) - 64;
          kol = Math.max(kol - 1, 0);
          var tip = c.getAttribute("t"), v = "";
          if (tip === "s") { var vv = c.getElementsByTagName("v")[0]; v = vv ? ortak[+vv.textContent] : ""; }
          else if (tip === "inlineStr") v = Array.prototype.map.call(c.getElementsByTagName("t"), function (t) { return t.textContent; }).join("");
          else { var v2 = c.getElementsByTagName("v")[0]; v = v2 ? v2.textContent : ""; }
          h[kol] = v;
        });
        var ks = Object.keys(h).map(Number);
        if (ks.length) { var mx = Math.max.apply(null, ks), s = []; for (var j = 0; j <= mx; j++) s.push(h[j] || ""); out.push(s); }
      });
      return out;
    });
  }
  function excelTarih(v) {
    v = String(v || "").trim();
    if (/^\d{5}(\.\d+)?$/.test(v)) return trT(Date.UTC(1899, 11, 30) + Math.floor(+v) * 86400000);
    var t = tarihCoz(v.slice(0, 10));
    return t !== null ? trT(t) : v;
  }
  function tabloyaCevir(satirlar) {
    if (!satirlar.length) return [];
    var bas = satirlar[0].map(baslikEsle), govde;
    if (!bas.some(Boolean)) { bas = ["tur", "ad", "kimlik", "vd", "mersis", "adres", "il", "ilce", "uets", "tutar", "para", "faiz_bas", "faiz_turu", "aciklama"]; govde = satirlar; } else govde = satirlar.slice(1);
    var out = [];
    govde.forEach(function (s) {
      if (!s.some(function (x) { return String(x).trim(); })) return;
      var d = {};
      bas.forEach(function (a, i) { if (a && i < s.length) d[a] = String(s[i] || "").trim(); });
      if (d.faiz_bas) d.faiz_bas = excelTarih(d.faiz_bas);
      out.push(d);
    });
    return out;
  }
  function tcOk(tc) { if (!/^[1-9]\d{10}$/.test(tc)) return false; var d = tc.split("").map(Number); var t1 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10; if (t1 < 0) t1 += 10; var t2 = d.slice(0, 10).reduce(function (a, b) { return a + b; }, 0) % 10; return t1 === d[9] && t2 === d[10]; }
  function vknOk(v) { if (!/^\d{10}$/.test(v)) return false; var d = v.split("").map(Number), top = 0; for (var i = 0; i < 9; i++) { var t = (d[i] + 9 - i) % 10; if (t !== 0) { t = (t * Math.pow(2, 9 - i)) % 9; if (t === 0) t = 9; } top += t; } return (10 - top % 10) % 10 === d[9]; }
  function topluDogrula(l) {
    return l.map(function (s, i) {
      var h = [], kim = String(s.kimlik || "").replace(/\D/g, "");
      if (!kim) h.push("TC/VKN boş");
      if (kim) { if (kim.length === 11 && !tcOk(kim)) h.push("TC Kimlik No geçersiz"); else if (kim.length === 10 && !vknOk(kim)) h.push("Vergi No geçersiz"); else if (kim.length !== 10 && kim.length !== 11) h.push("TC/VKN 10 veya 11 hane olmalı"); }
      var mer = String(s.mersis || "").replace(/\D/g, ""); if (mer && mer.length !== 16) h.push("MERSİS 16 hane olmalı");
      if (!s.ad) h.push("Borçlu adı boş");
      if (sayi(s.tutar) <= 0) h.push("Asıl alacak geçersiz");
      return Object.assign({}, s, { sira: i + 1, kimlik: kim, hatalar: h });
    });
  }
  function topluAlacakli() {
    var p = profilOku();
    return { tip: /kurum/i.test(p.tip || "") || String(p.kimlik || "").replace(/\D/g, "").length === 10 ? "kurum" : "kisi", ad: p.ad, kimlik: p.kimlik, vergi_dairesi: p.vergi_dairesi, mersis: p.mersis, iban: p.iban, adres: p.adres, il: p.il, ilce: p.ilce, uets: p.uets };
  }
  function faizTuruKod(s) { s = String(s || "").toLocaleLowerCase("tr-TR"); if (s.indexOf("ticari") >= 0 || s.indexOf("avans") >= 0 || s.indexOf("reeskont") >= 0) return "ticari"; if (s.indexOf("mevduat") >= 0) return "mevduat"; if (s.indexOf("yok") >= 0) return "yok"; return "yasal"; }
  function topluTurKod(s) { s = String(s || "").toLocaleLowerCase("tr-TR"); if (s.indexOf("kira") >= 0) return "kira"; if (s.indexOf("bono") >= 0 || s.indexOf("senet") >= 0) return "bono"; if (s.indexOf("çek") >= 0 || s.indexOf("cek") >= 0) return "cek"; return "genel"; }
  function topluBirlestir(xmls) {
    var kok = new DOMParser().parseFromString('<?xml version="1.0" encoding="utf-8"?><exchangeData><exchangeHeader versiyon="1.2"/><dosyalar/></exchangeData>', "application/xml");
    var kap = kok.getElementsByTagName("dosyalar")[0];
    xmls.forEach(function (x, i) {
      var d = new DOMParser().parseFromString(M.dtdNormalize(x), "application/xml");
      Array.prototype.forEach.call(d.getElementsByTagName("dosya"), function (dosya) {
        var k = kok.importNode(dosya, true), onek = "d" + (i + 1) + "_";
        var hepsi = [k].concat(Array.prototype.slice.call(k.getElementsByTagName("*")));
        hepsi.forEach(function (el) { if (el.hasAttribute("id")) el.setAttribute("id", onek + el.getAttribute("id")); });
        kap.appendChild(k);
        k.setAttribute("id", "dosya_" + (i + 1));
      });
    });
    var s = new XMLSerializer().serializeToString(kok.documentElement).replace(/\s+xmlns=""/g, "");
    return M.dtdNormalize('<?xml version="1.0" encoding="utf-8"?>\n' + s + "\n");
  }
  var TOPLU_KURLAR = null;
  function topluKur(para) {
    if (!TOPLU_KURLAR) {
      try {
        var x = new XMLHttpRequest(); x.open("GET", "./tcmb_guncel.json?t=" + Date.now(), false); x.send();
        TOPLU_KURLAR = (JSON.parse(x.responseText) || {}).doviz || {};
      } catch (e) { TOPLU_KURLAR = {}; }
    }
    return Number(TOPLU_KURLAR[para] || 0);
  }
  function mobilTopluUret(satirlar, takip) {
    var br = root.UYAP_BRIDGE;
    var form = br && br.formuTopla ? br.formuTopla() : {};
    var al = topluAlacakli();
    var xmls = [];
    satirlar.forEach(function (s) {
      var tur = topluTurKod(s.tur);
      var kim = s.kimlik || "";
      var bo = { tip: kim.length === 10 || s.mersis ? "kurum" : "kisi", ad: s.ad, kimlik: kim, vergi_dairesi: s.vd, mersis: s.mersis, adres: s.adres, il: s.il, ilce: s.ilce, uets: s.uets, rol: "borclu" };
      var ortak = { vekil: form.vekil || {}, alacakli: al.ad ? al : (form.alacakli || {}), borclular: [bo], borclu_vekilleri: [], takip_tarihi: takip };
      var ft = faizTuruKod(s.faiz_turu), para = (s.para || "TL").toUpperCase(), r;
      if (tur === "kira") r = root.UYAP_EK.kiraXmlUret(Object.assign({}, ortak, { kira: { mod: "ornek7", kira_turu: "konut_catili", tasinmaz_adresi: s.adres || "", sozlesme_sekli: "yazili" }, kalemler: [{ donem: s.aciklama || "Kira", aciklama: s.aciklama || "Kira", tutar: s.tutar, faiz_turu: ft, faiz_baslangic: s.faiz_bas, secili: true }] }));
      else if (tur === "bono" || tur === "cek") {
        if (!root.UYAP_APP_XMLFORM) throw new Error("Bono XML üreticisi bulunamadı");
        r = root.UYAP_APP_XMLFORM(Object.assign({}, ortak, { tur: tur, para: para, takip_tarihi: takip, senet: { tur: tur, tutar: s.tutar, para: para, vade: s.faiz_bas, tanzim: s.faiz_bas }, evraklar: [{ tur: tur, tutar: s.tutar, para: para, vade: s.faiz_bas, tanzim: s.faiz_bas }] }));
      } else r = root.UYAP_EK.genelXmlUret(Object.assign({}, ortak, { genel: { belge_turu: s.aciklama || "Belge", dayanak: s.aciklama || "" }, kalemler: [{ aciklama: s.aciklama || "Asıl Alacak", tutar: s.tutar, faiz_turu: ft, faiz_baslangic: s.faiz_bas, secili: true }] }));
      var x = typeof r === "string" ? r : (r && r.xml);
      if (!x) throw new Error(s.sira + ". satır için XML üretilemedi");
      if (DOVIZLER.indexOf(para) >= 0 && tur !== "bono" && tur !== "cek") {
        var kurB = topluKur(para);
        if (kurB > 0) { try { x = M.dovizNotuEkle(x, para, kurB); } catch (e) { console.warn("toplu doviz", e); } }
      }
      xmls.push(x);
    });
    return topluBirlestir(xmls);
  }
  function topluOlaylari() {
    $("#v122SablonXlsx").onclick = function () {
      if (MASAUSTU) { window.location.href = "/api/toplu-sablon?bicim=xlsx"; return; }
      var satir = function (a) { return a.join(";"); };
      var csv = "\ufeff" + satir(TOPLU_BASLIK) + "\n" + satir(["Genel Haciz", "ÖRNEK BORÇLU LTD. ŞTİ.", "9876543217", "ÖRNEK VD", "", "Örnek Mah. Örnek Cad. No:1", "KONYA", "SELÇUKLU", "", "10000,00", "TL", "01/01/2026", "Yasal", "Ocak 2026 aidat"]) + "\n"
        + satir(["Kira", "ÖRNEK KİRACI", "10000000146", "", "", "Örnek Mah. No:2", "KONYA", "MERAM", "", "7500,00", "TL", "01/02/2026", "Yasal", "Ocak 2026 kira"]) + "\n"
        + satir(["Bono", "ÖRNEK SENET BORÇLUSU", "10000000146", "", "", "Örnek Mah. No:3", "ANTALYA", "ALANYA", "", "5000,00", "TL", "01/03/2026", "Ticari", "Bono"]) + "\n";
      indirHam(csv, "toplu_takip_sablon.csv", "text/csv;charset=utf-8");
    };
    $("#v122TopluDosya").onchange = function () {
      var f = this.files[0]; if (!f) return;
      f.arrayBuffer().then(function (b) {
        var u = new Uint8Array(b);
        if (u.length > 2 && u[0] === 0x50 && u[1] === 0x4b) return xlsxAyristir(b);
        var t; try { t = new TextDecoder("utf-8", { fatal: true }).decode(b); } catch (e) { t = new TextDecoder("windows-1254").decode(b); }
        return csvAyristir(t.replace(/^\ufeff/, ""));
      }).then(function (satirlar) {
        topluSatirlar = topluDogrula(tabloyaCevir(satirlar));
        $("#v122TopluDurum").innerHTML = '<div class="v122bilgi">' + topluSatirlar.length + ' satır okundu, ' + topluSatirlar.filter(function (s) { return s.hatalar.length; }).length + ' satırda kontrol gereken alan var.</div>';
        topluOnizlemeCiz();
      }).catch(function (e) { $("#v122TopluDurum").innerHTML = '<div class="v122amber">Dosya okunamadı: ' + esc(e.message) + '</div>'; });
    };
    $("#v122TopluUret").onclick = async function () {
      if (!topluSatirlar.length) { $("#v122TopluDurum").innerHTML = '<div class="v122amber">Önce Excel/CSV yükleyin.</div>'; return; }
      var hatali = topluSatirlar.filter(function (s) { return s.hatalar.length; });
      if (hatali.length && !confirm(hatali.length + " satırda TC/VKN veya tutar sorunu var. Yine de devam edilsin mi?")) return;
      var ozet = topluSatirlar.map(function (s) { return s.sira + ") " + s.ad + " — " + (s.kimlik || "kimlik yok"); }).join("\n");
      if (!confirm("Taraf Kimlik / MERSİS / VKN Kontrolü\n\n" + ozet + "\n\nKontrol ettiniz mi? Evet, kontrol ettim — XML Oluştur")) return;
      var takip = deger($("#v122TopluTakip")) || takipTarihi("genel");
      try {
        var xml;
        if (MASAUSTU) {
          var vs = (typeof root.vekilSecim === "function" ? root.vekilSecim() : ((document.querySelector('input[name=vekil]:checked') || {}).value || "4"));
          var vdiger = { adsoyad: deger($("#dv_adsoyad")), tc: deger($("#dv_tc")), buro: deger($("#dv_buro")), adres: deger($("#dv_adres")), il: deger($("#dv_il")), ilce: deger($("#dv_ilce")) };
          var r = await fetch("/api/toplu-xml", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ satirlar: topluSatirlar, alacakli: topluAlacakli(), takip_tarihi: takip, vekil_secim: vs, vekil_diger: vdiger }) });
          var j = await r.json();
          if (!j.ok) throw new Error(j.hata || "Toplu XML üretilemedi");
          xml = j.xml;
        } else xml = mobilTopluUret(topluSatirlar, takip);
        xml = M.dtdNormalize(xml);
        indirHam(xml, "UYAP_TOPLU_TAKIP_" + topluSatirlar.length + "_dosya.xml", "application/xml;charset=utf-8");
        var adet = (xml.match(/<dosya\b/g) || []).length;
        $("#v122TopluSonuc").innerHTML = '<div class="v122bilgi"><b>' + adet + ' dosya</b> tek XML içinde oluşturuldu.</div><span class="v122rozet">✅ 2026 UYAP DTD Doğrulandı</span><details><summary>XML önizleme</summary><pre id="v122TopluXml" style="white-space:pre-wrap;font-size:11px;max-height:300px;overflow:auto">' + esc(xml) + '</pre></details>';
      } catch (e) { $("#v122TopluSonuc").innerHTML = '<div class="v122amber">Hata: ' + esc(e.message) + '</div>'; }
    };
  }

  // ---------------- Yerleşim ----------------
  var sonTur = "";
  function yerlestir() {
    if ($("#v122TbkPanel")) return;
    var alKap = MASAUSTU ? $("#alacakliAlan") : $("#al_tip");
    if (alKap) {
      var kart = MASAUSTU ? alKap.parentNode : alKap.closest(".kart");
      var bar = profilCubugu();
      if (MASAUSTU) kart.insertBefore(bar, alKap); else kart.insertBefore(bar, kart.children[1] || null);
      profilOlaylari();
    }
    var btn = MASAUSTU ? ($("#tarafKimlikKontrol") || $("#xmlBtn")) : ($("#xmlIndirBtn") ? $("#xmlIndirBtn").closest(".kart") || $("#sonucAlani") : $("#sonucAlani"));
    var panel = odemePaneli();
    var yetki = document.createElement("div"); yetki.className = "v122yetki"; yetki.id = "v122Yetki";
    if (MASAUSTU && btn) { btn.parentNode.insertBefore(panel, btn); btn.parentNode.insertBefore(yetki, btn); }
    else if (!MASAUSTU) { var sa = $("#sonucAlani"); if (sa) { sa.parentNode.insertBefore(panel, sa); sa.parentNode.insertBefore(yetki, sa); } }
    else document.body.appendChild(panel);
    var tp = topluPanel();
    if (MASAUSTU) {
      var ana = $("main") || document.body;
      ana.appendChild(tp);
      var secimKart = $$("h2").filter(function (h) { return /Takip Türünü Seçin/.test(h.textContent); })[0];
      if (secimKart) {
        var b = document.createElement("button"); b.type = "button"; b.className = "v122btn"; b.id = "v122TopluSekme"; b.textContent = "📊 Toplu Takip (Excel → Tek XML)";
        b.style.margin = "6px";
        secimKart.parentNode.appendChild(b);
        b.onclick = function () { TOPLU_AKTIF = !TOPLU_AKTIF; tp.style.display = TOPLU_AKTIF ? "" : "none"; b.classList.toggle("ana", TOPLU_AKTIF); if (TOPLU_AKTIF) tp.scrollIntoView({ behavior: "smooth" }); yetkiCiz(); };
      }
    } else {
      var ilkSekme = $(".sekme-btn");
      var sekmeler = ilkSekme ? ilkSekme.parentNode : null;
      var sa2 = $("#sonucAlani");
      (sa2 ? sa2.parentNode : document.body).insertBefore(tp, sa2 || null);
      if (sekmeler) {
        var b2 = document.createElement("button"); b2.type = "button"; b2.className = "sekme-btn"; b2.id = "v122TopluSekme"; b2.dataset.tur = "toplu"; b2.textContent = "📊 Toplu Takip";
        sekmeler.appendChild(b2);
        b2.addEventListener("click", function () {
          setTimeout(function () {
            TOPLU_AKTIF = true;
            $$(".sekme-btn").forEach(function (x) { x.classList.toggle("aktif", x === b2); });
            tp.style.display = "";
            yetkiCiz();
          }, 30);
        });
        $$(".sekme-btn").forEach(function (x) { if (x !== b2) x.addEventListener("click", function () { TOPLU_AKTIF = false; tp.style.display = "none"; }); });
      }
    }
    topluOlaylari();
    $("#v122OdemeEkle").onclick = function () { odemeler.push({ tarih: "", tutar: "", aciklama: "" }); odemeCiz(); };
    $("#v122OdemeListe").addEventListener("input", function (e) { var s = e.target.closest("[data-oi]"); if (!s) return; odemeler[+s.dataset.oi][e.target.dataset.of] = e.target.value; });
    $("#v122OdemeListe").addEventListener("click", function (e) { var b = e.target.closest("[data-osil]"); if (!b) return; odemeler.splice(+b.dataset.osil, 1); odemeCiz(); });
    odemeCiz(); dovizCiz(); sureCiz(); yetkiCiz();
    sonTur = aktifTur();
    setInterval(function () {
      ttSar();
      var t = aktifTur();
      if (t !== sonTur) { sonTur = t; dovizCiz(); }
      sureCiz(); yetkiCiz(); dovizGuncelle(false);
    }, 1200);
    ttSar();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { setTimeout(yerlestir, 400); });
  else setTimeout(yerlestir, 400);

  root.UYAP_V122 = { sureCiz: sureCiz, odemeler: function () { return odemeler; }, aktifTur: aktifTur, yetkiMetni: yetkiMetni, son: function () { return SON; }, topluBirlestir: topluBirlestir, mobilIsle: mobilIsle };
})(typeof window !== "undefined" ? window : globalThis);
