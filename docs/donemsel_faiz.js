(function (root) {
  "use strict";
  // Dönemsel (kademeli) faiz motoru — Mobil PWA v16. Masaüstü uyap_donemsel_faiz.py ile birebir aynı algoritma.
  // Basit faiz: anapara × oran × gün / 365. Faize faiz işletilmez.
  var YASAL_SABIT = [[utc(2006, 1, 1), 9.0], [utc(2024, 6, 1), 24.0]];
  var YASAL_FORMUL = utc(2026, 7, 31);
  var TCMB_YEDEK = [
    ["01.01.1990", 40.0, 45.0], ["20.09.1990", 43.0, 48.25], ["23.11.1990", 45.0, 50.75], ["15.02.1991", 48.0, 54.5],
    ["27.01.1994", 56.0, 65.0], ["21.04.1994", 79.0, 98.0], ["12.07.1994", 70.0, 85.0], ["27.07.1994", 63.0, 75.0],
    ["01.10.1994", 55.0, 64.0], ["10.06.1995", 52.0, 60.0], ["01.08.1995", 50.0, 57.0], ["02.08.1997", 67.0, 80.0],
    ["30.12.1999", 60.0, 70.0], ["17.05.2002", 55.0, 64.0], ["14.06.2003", 50.0, 57.0], ["08.10.2003", 43.0, 48.0],
    ["15.06.2004", 38.0, 42.0], ["13.01.2005", 32.0, 35.0], ["25.05.2005", 28.0, 30.0], ["20.12.2005", 23.0, 25.0],
    ["20.12.2006", 27.0, 29.0], ["28.12.2007", 25.0, 27.0], ["09.04.2009", 19.0, 20.0], ["12.06.2009", 18.0, 19.0],
    ["22.12.2009", 15.0, 16.0], ["30.12.2010", 14.0, 15.0], ["29.12.2011", 17.0, 17.75], ["19.06.2012", 16.0, 16.5],
    ["20.12.2012", 13.5, 13.75], ["21.06.2013", 9.5, 11.0], ["27.12.2013", 10.25, 11.75], ["14.12.2014", 9.0, 10.5],
    ["31.12.2016", 8.75, 9.75], ["29.06.2018", 18.5, 19.5], ["11.10.2019", 17.25, 18.25], ["21.12.2019", 12.75, 13.75],
    ["13.06.2020", 9.0, 10.0], ["19.12.2020", 15.75, 16.75], ["31.12.2021", 14.75, 15.75], ["31.12.2022", 9.75, 10.75],
    ["24.06.2023", 15.75, 16.75], ["01.09.2023", 25.75, 26.75], ["28.09.2023", 30.75, 31.75], ["01.11.2023", 35.75, 36.75],
    ["01.12.2023", 40.75, 41.75], ["23.12.2023", 43.25, 44.25], ["01.04.2024", 50.75, 51.75], ["28.12.2024", 48.25, 49.25],
    ["08.03.2025", 43.25, 44.25], ["17.09.2025", 41.25, 42.25], ["20.12.2025", 38.75, 39.75], ["17.12.2026", 36.75, 37.75]
  ];
  var canliSatirlar = null;
  var mevduatOranlar = {"2021-01": 19.0, "2021-02": 18.2, "2021-03": 20.22, "2021-04": 20.5, "2021-05": 20.75, "2021-06": 20.5, "2021-07": 20.92, "2021-08": 20.1, "2021-09": 20.1, "2021-10": 20.0, "2021-11": 19.76, "2021-12": 25.5, "2022-01": 27.17, "2022-02": 25.5, "2022-03": 27.24, "2022-04": 26.05, "2022-05": 22.0, "2022-06": 30.0, "2022-07": 32.5, "2022-08": 31.0, "2022-09": 31.0, "2022-10": 28.0, "2022-11": 32.5, "2022-12": 32.5, "2023-01": 34.5, "2023-02": 34.5, "2023-03": 39.0, "2023-04": 39.0, "2023-05": 45.0, "2023-06": 48.0, "2023-07": 45.0, "2023-08": 49.0, "2023-09": 60.0, "2023-10": 60.0, "2023-11": 61.0, "2023-12": 66.0, "2024-01": 62.0, "2024-02": 62.0, "2024-03": 80.0, "2024-04": 75.0, "2024-05": 75.0, "2024-06": 58.0, "2024-07": 60.0, "2024-08": 58.0, "2024-09": 55.0, "2024-10": 54.0, "2024-11": 54.0, "2024-12": 55.0, "2025-01": 50.0, "2025-02": 45.0, "2025-03": 46.0, "2025-04": 52.0, "2025-05": 50.5, "2025-06": 49.22, "2025-07": 47.06, "2025-08": 50.0, "2025-09": 44.0, "2025-10": 44.25, "2025-11": 44.5, "2025-12": 42.0, "2026-01": 40.5, "2026-02": 40.5, "2026-03": 43.0, "2026-04": 44.5, "2026-05": 45.5, "2026-06": 45.25, "2026-07": 45.17, "2026-08": 43.0, "2026-09": 42.0, "2026-10": 43.5};

  function utc(y, m, d) { return Date.UTC(y, m - 1, d); }
  function gunFarki(a, b) { return Math.round((b - a) / 86400000); }
  function yuvarla(x) { return Math.round((Number(x || 0) + 1e-9) * 100) / 100; }
  function p2(n) { return String(n).padStart(2, "0"); }
  function tarihTr(t) { var d = new Date(t); return p2(d.getUTCDate()) + "/" + p2(d.getUTCMonth() + 1) + "/" + d.getUTCFullYear(); }
  function tarihCoz(s) {
    if (s === null || s === undefined || s === "") return null;
    if (typeof s === "number") return s;
    if (s instanceof Date) return utc(s.getFullYear(), s.getMonth() + 1, s.getDate());
    s = String(s).trim();
    var m = s.match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/);
    if (m) return utc(+m[3], +m[2], +m[1]);
    var iso = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})/);
    if (iso) return utc(+iso[1], +iso[2], +iso[3]);
    return null;
  }
  function yilEkle(t, n) {
    var d = new Date(t), y = d.getUTCFullYear() + n, m = d.getUTCMonth(), g = d.getUTCDate();
    var son = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    return Date.UTC(y, m, Math.min(g, son));
  }
  function tcmbSatirlari(satirlar) {
    var src = satirlar && satirlar.length ? satirlar : (canliSatirlar && canliSatirlar.length ? canliSatirlar : TCMB_YEDEK);
    var out = [];
    src.forEach(function (s) {
      var t, r, a;
      if (Array.isArray(s)) { t = tarihCoz(s[0]); r = Number(s[1]); a = Number(s[2]); }
      else { t = tarihCoz(s.tarih); r = Number(s.reeskont); a = Number(s.avans); }
      if (t !== null && isFinite(r) && isFinite(a)) out.push([t, r, a]);
    });
    out.sort(function (x, y) { return x[0] - y[0]; });
    return out;
  }
  function sonDeger(sat, sinir, idx) {
    var v = null;
    for (var i = 0; i < sat.length; i++) if (sat[i][0] <= sinir) v = sat[i][idx];
    return v;
  }
  function birlestir(tablo) {
    tablo = tablo.slice().sort(function (a, b) { return a[0] - b[0]; });
    var out = [];
    tablo.forEach(function (x) {
      if (out.length && out[out.length - 1][0] === x[0]) { out[out.length - 1] = [x[0], x[1]]; return; }
      if (out.length && Math.abs(out[out.length - 1][1] - x[1]) < 1e-9) return;
      out.push([x[0], x[1]]);
    });
    return out;
  }
  function ticariDonemTablosu(satirlar, sonYil) {
    var sat = tcmbSatirlari(satirlar);
    sonYil = sonYil || (new Date().getFullYear() + 1);
    var tablo = [];
    for (var Y = new Date(sat[0][0]).getUTCFullYear() + 1; Y <= sonYil + 1; Y++) {
      var onc = sonDeger(sat, utc(Y - 1, 12, 31), 2);
      if (onc === null) continue;
      tablo.push([utc(Y - 1, 12, 31), onc]);
      var haz = sonDeger(sat, utc(Y, 6, 30), 2);
      if (haz !== null && Math.abs(haz - onc) >= 5.0 - 1e-9) tablo.push([utc(Y, 6, 30), haz]);
    }
    return birlestir(tablo);
  }
  function yasalDonemTablosu(satirlar, sonYil) {
    var sat = tcmbSatirlari(satirlar);
    sonYil = sonYil || (new Date().getFullYear() + 1);
    var tablo = YASAL_SABIT.slice();
    var onc = sonDeger(sat, utc(2025, 12, 31), 1);
    tablo.push([YASAL_FORMUL, onc !== null ? yuvarla(onc * 0.8) : 31.0]);
    for (var Y = 2027; Y <= sonYil + 1; Y++) {
      onc = sonDeger(sat, utc(Y - 1, 12, 31), 1);
      if (onc === null) continue;
      tablo.push([utc(Y, 1, 1), yuvarla(onc * 0.8)]);
      var haz = sonDeger(sat, utc(Y, 6, 30), 1);
      if (haz !== null && Math.abs(haz - onc) >= 5.0 - 1e-9) tablo.push([utc(Y, 7, 1), yuvarla(haz * 0.8)]);
    }
    return birlestir(tablo);
  }
  function kademeli(anapara, bas, son, tablo, yontem) {
    if (!(anapara > 0) || bas === null || son === null || bas >= son || !tablo.length) {
      var ref = son !== null ? son : bas, so = tablo.length ? tablo[0][1] : 0;
      for (var q = 0; q < tablo.length; q++) if (ref !== null && tablo[q][0] <= ref) so = tablo[q][1];
      return { yontem: yontem, dokum: [], faiz: 0, son_oran: so, gun: 0 };
    }
    var dokum = [], d = bas, sonOran = tablo[tablo.length - 1][1];
    while (d < son) {
      var o = tablo[0][1];
      for (var i = 0; i < tablo.length; i++) if (tablo[i][0] <= d) o = tablo[i][1];
      sonOran = o;
      var d1 = son;
      for (var j = 0; j < tablo.length; j++) if (tablo[j][0] > d) { d1 = Math.min(son, tablo[j][0]); break; }
      var gun = gunFarki(d, d1);
      dokum.push({ bas: tarihTr(d), son: tarihTr(d1), gun: gun, oran: o, faiz: yuvarla(anapara * o / 100 * gun / 365) });
      d = d1;
    }
    var top = dokum.reduce(function (a, x) { return a + x.faiz; }, 0);
    return { yontem: yontem, dokum: dokum, faiz: yuvarla(top), son_oran: sonOran, gun: gunFarki(bas, son) };
  }
  function sabit(anapara, bas, son, oran, etiket) {
    etiket = etiket || "Sözleşmesel Sabit Faiz";
    if (!(anapara > 0) || bas === null || son === null || bas >= son) return { yontem: "sabit", etiket: etiket, dokum: [], faiz: 0, son_oran: oran, gun: 0 };
    var gun = gunFarki(bas, son), f = yuvarla(anapara * oran / 100 * gun / 365);
    return { yontem: "sabit", etiket: etiket, dokum: [{ bas: tarihTr(bas), son: tarihTr(son), gun: gun, oran: oran, faiz: f }], faiz: f, son_oran: oran, gun: gun };
  }
  function mt04Bul(oranlar, t) {
    var d = new Date(t), ay = d.getUTCFullYear() + "-" + p2(d.getUTCMonth() + 1);
    if (oranlar[ay] != null) return Number(oranlar[ay]);
    var aylar = Object.keys(oranlar).sort();
    var onc = aylar.filter(function (a) { return a <= ay; });
    return Number(oranlar[onc.length ? onc[onc.length - 1] : aylar[0]]);
  }
  function mevduatYillikDevre(anapara, bas, son, oranlar) {
    oranlar = oranlar || mevduatOranlar || {};
    if (!(anapara > 0) || bas === null || son === null || bas >= son || !Object.keys(oranlar).length)
      return { yontem: "yillik_devre", dokum: [], faiz: 0, son_oran: 0, gun: 0 };
    var dokum = [], k = 0, sonOran = 0;
    while (true) {
      var d0 = yilEkle(bas, k);
      if (d0 >= son) break;
      var d1 = Math.min(yilEkle(bas, k + 1), son);
      var o = mt04Bul(oranlar, d0);
      sonOran = o;
      var gun = gunFarki(d0, d1);
      dokum.push({ devre: k + 1, bas: tarihTr(d0), son: tarihTr(d1), gun: gun, oran: o, faiz: yuvarla(anapara * o / 100 * gun / 365) });
      k++;
    }
    return { yontem: "yillik_devre", dokum: dokum, faiz: yuvarla(dokum.reduce(function (a, x) { return a + x.faiz; }, 0)), son_oran: sonOran, gun: gunFarki(bas, son) };
  }
  function hesapla(anapara, faizTuru, bas, son, opt) {
    opt = opt || {};
    var ft = String(faizTuru || "yasal").trim().toLowerCase();
    var b = tarihCoz(bas), s = tarihCoz(son);
    if (opt.sabitOran && Number(opt.sabitOran) > 0) return sabit(anapara, b, s, Number(opt.sabitOran));
    if (ft === "yok" || ft === "none" || ft === "") return { yontem: "yok", dokum: [], faiz: 0, son_oran: 0, gun: 0 };
    if (ft === "mevduat") return mevduatYillikDevre(anapara, b, s, opt.mevduatOranlar);
    if (["ticari", "avans", "ticari_avans", "faizt00006", "faizt00005"].indexOf(ft) >= 0) return kademeli(anapara, b, s, ticariDonemTablosu(opt.satirlar), "kademeli_ticari");
    return kademeli(anapara, b, s, yasalDonemTablosu(opt.satirlar), "kademeli_yasal");
  }
  function oranTr(o) { var s = Number(o).toFixed(2); return "%" + s.replace(".", ","); }
  function tl(x) { return Number(x || 0).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function dokumMetni(dokum, tlGoster) {
    return (dokum || []).map(function (d) {
      var p = d.bas + "–" + d.son + ": " + oranTr(d.oran) + " (" + d.gun + " gün)";
      return tlGoster === false ? p : p + " = " + tl(d.faiz) + " TL";
    }).join(" · ");
  }
  function dokumSatirlari(dokum) {
    return (dokum || []).map(function (d) {
      return d.bas + " - " + d.son + " arası " + oranTr(d.oran) + " — işlemiş faiz: " + tl(d.faiz) + " TL (" + d.gun + " gün)";
    });
  }
  function donemAciklama(ad, d) { return ad + " İşlemiş Faizi (" + d.bas + " - " + d.son + " · " + oranTr(d.oran) + " · " + d.gun + " gün)"; }
  function isleyecekMetni(sonOran, sabitMi) { return sabitMi ? ("Sözleşmesel Sabit Faiz " + oranTr(sonOran)) : ("değişen oranlarda (güncel: " + oranTr(sonOran) + ")"); }
  function tcmbGuncelle(d) {
    if (d && d.faiz && Array.isArray(d.faiz.satirlar) && d.faiz.satirlar.length) canliSatirlar = d.faiz.satirlar;
    if (d && d.mevduat_faizi_mt04 && d.mevduat_faizi_mt04.oranlar) mevduatOranlar = d.mevduat_faizi_mt04.oranlar;
  }
  root.UYAP_DONEMSEL = {
    hesapla: hesapla, kademeli: kademeli, sabit: sabit, mevduatYillikDevre: mevduatYillikDevre,
    ticariDonemTablosu: ticariDonemTablosu, yasalDonemTablosu: yasalDonemTablosu,
    dokumMetni: dokumMetni, dokumSatirlari: dokumSatirlari, donemAciklama: donemAciklama, isleyecekMetni: isleyecekMetni,
    oranTr: oranTr, tarihCoz: tarihCoz, tarihTr: tarihTr, tcmbGuncelle: tcmbGuncelle, yuvarla: yuvarla
  };
  if (typeof module !== "undefined" && module.exports) module.exports = root.UYAP_DONEMSEL;
})(typeof window !== "undefined" ? window : globalThis);
