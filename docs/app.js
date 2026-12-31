/* UYAP-XML Kolay İcra Takip Başlangıcı — %100 İstemci Taraflı Mobil Web / PWA Motoru
 * Copyright (c) 2026 Av. Mehmet ÜNVER. Her hakkı saklıdır.
 * Tüm hesaplamalar, doğrulamalar ve XML üretimi yalnızca cihazınızda çalışır.
 */
(function (root) {
  "use strict";

  const PARA_BIRIMLERI = {
    TL:  { kod: "PRBRMTL",  adi: "TL - Türk Lirası" },
    EUR: { kod: "PRBRMEUR", adi: "EUR - Euro" },
    USD: { kod: "PRBRMUSD", adi: "USD - ABD Doları" },
    GBP: { kod: "PRBRMGBP", adi: "GBP - İngiliz Sterlini" },
    CHF: { kod: "PRBRMCHF", adi: "CHF - İsviçre Frankı" }
  };

  const ALACAK_KODLARI = {
    bono: { kod: "7168", aciklama: "Bono",      kod_turu: "1" },
    cek:  { kod: "7168", aciklama: "Çek",       kod_turu: "1" },
    adi:  { kod: "7174", aciklama: "Adi Senet", kod_turu: "0" }
  };

  const BANKA_CEK_SORUMLULUK_2026 = 16350.0;
  const VARSAYILAN_CEK_TAZMINATI_ORANI = 0.10;
  const VARSAYILAN_KOMISYON_ORANI = 0.003;
  const VARSAYILAN_MEVDUAT_FAIZ = { EUR: 3.75, USD: 4.50, GBP: 4.25 };

  const IL_PLAKA = {
    "ADANA":1,"ADIYAMAN":2,"AFYONKARAHİSAR":3,"AFYON":3,"AĞRI":4,"AMASYA":5,"ANKARA":6,"ANTALYA":7,"ARTVİN":8,
    "AYDIN":9,"BALIKESİR":10,"BİLECİK":11,"BİNGÖL":12,"BİTLİS":13,"BOLU":14,"BURDUR":15,"BURSA":16,"ÇANAKKALE":17,
    "ÇANKIRI":18,"ÇORUM":19,"DENİZLİ":20,"DİYARBAKIR":21,"EDİRNE":22,"ELAZIĞ":23,"ERZİNCAN":24,"ERZURUM":25,
    "ESKİŞEHİR":26,"GAZİANTEP":27,"GİRESUN":28,"GÜMÜŞHANE":29,"HAKKARİ":30,"HATAY":31,"ISPARTA":32,"MERSİN":33,
    "İÇEL":33,"İSTANBUL":34,"İZMİR":35,"KARS":36,"KASTAMONU":37,"KAYSERİ":38,"KIRKLARELİ":39,"KIRŞEHİR":40,
    "KOCAELİ":41,"KONYA":42,"KÜTAHYA":43,"MALATYA":44,"MANİSA":45,"KAHRAMANMARAŞ":46,"MARDİN":47,"MUĞLA":48,
    "MUŞ":49,"NEVŞEHİR":50,"NİĞDE":51,"ORDU":52,"RİZE":53,"SAKARYA":54,"SAMSUN":55,"SİİRT":56,"SİNOP":57,
    "SİVAS":58,"TEKİRDAĞ":59,"TOKAT":60,"TRABZON":61,"TUNCELİ":62,"ŞANLIURFA":63,"UŞAK":64,"VAN":65,"YOZGAT":66,
    "ZONGULDAK":67,"AKSARAY":68,"BAYBURT":69,"KARAMAN":70,"KIRIKKALE":71,"BATMAN":72,"ŞIRNAK":73,"BARTIN":74,
    "ARDAHAN":75,"IĞDIR":76,"YALOVA":77,"KARABÜK":78,"KİLİS":79,"OSMANİYE":80,"DÜZCE":81
  };

  function trUpper(s) { return String(s || "").trim().replace(/i/g, "İ").replace(/ı/g, "I").toUpperCase(); }
  function trLower(s) { return String(s || "").trim().replace(/İ/g, "i").replace(/I/g, "ı").toLowerCase(); }
  function ilKoduBul(il) { const k = IL_PLAKA[trUpper(il)]; return k ? String(k) : ""; }
  function round2(n) { return Math.round((Number(n) + Number.EPSILON) * 100) / 100; }

  function trSayi(x, basamak) {
    const d = basamak === undefined ? 2 : basamak;
    const parts = Number(x || 0).toFixed(d).split(".");
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return d > 0 ? parts[0] + "," + parts[1] : parts[0];
  }

  function parseSayi(v) {
    if (v === null || v === undefined) return NaN;
    if (typeof v === "number") return isFinite(v) ? v : NaN;
    let s = String(v).trim().replace(/\s+/g, "").replace(/[₺€$£]/g, "");
    if (!s) return NaN;
    const hasComma = s.includes(","), hasDot = s.includes(".");
    if (hasComma && hasDot) {
      s = s.lastIndexOf(",") > s.lastIndexOf(".") ? s.replace(/\./g, "").replace(",", ".") : s.replace(/,/g, "");
    } else if (hasComma) {
      s = s.replace(",", ".");
    } else if (hasDot && /^\d{1,3}(\.\d{3})+$/.test(s)) {
      s = s.replace(/\./g, "");
    }
    const n = Number(s);
    return isFinite(n) ? n : NaN;
  }

  function bugunStr() {
    const d = new Date();
    return String(d.getDate()).padStart(2, "0") + "/" + String(d.getMonth() + 1).padStart(2, "0") + "/" + d.getFullYear();
  }

  function tarihNormalize(s) {
    const raw = String(s || "").trim();
    if (!raw) return "";
    let m = raw.match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/);
    if (m) {
      const d = Number(m[1]), mo = Number(m[2]), y = Number(m[3]);
      if (d >= 1 && d <= 31 && mo >= 1 && mo <= 12 && y >= 1990 && y <= 2100) {
        const dt = new Date(Date.UTC(y, mo - 1, d));
        if (dt.getUTCFullYear() === y && dt.getUTCMonth() === mo - 1 && dt.getUTCDate() === d) {
          return String(d).padStart(2, "0") + "/" + String(mo).padStart(2, "0") + "/" + y;
        }
      }
    }
    m = raw.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
    if (m) {
      const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
      const dt = new Date(Date.UTC(y, mo - 1, d));
      if (dt.getUTCFullYear() === y && dt.getUTCMonth() === mo - 1 && dt.getUTCDate() === d) {
        return String(d).padStart(2, "0") + "/" + String(mo).padStart(2, "0") + "/" + y;
      }
    }
    return "";
  }

  function parseDateUTC(ddmmyyyy) {
    const norm = tarihNormalize(ddmmyyyy);
    if (!norm) return null;
    const p = norm.split("/");
    return Date.UTC(Number(p[2]), Number(p[1]) - 1, Number(p[0]));
  }

  function addDays(ddmmyyyy, days) {
    const ms = parseDateUTC(ddmmyyyy);
    if (ms === null) return "";
    const dt = new Date(ms + days * 86400000);
    return String(dt.getUTCDate()).padStart(2, "0") + "/" + String(dt.getUTCMonth() + 1).padStart(2, "0") + "/" + dt.getUTCFullYear();
  }

  function daysBetween(startDDMMYYYY, endDDMMYYYY) {
    const d1 = parseDateUTC(startDDMMYYYY), d2 = parseDateUTC(endDDMMYYYY);
    if (d1 === null || d2 === null) return 0;
    return Math.max(0, Math.round((d2 - d1) / 86400000));
  }

  function tcGecerli(tc) {
    const s = String(tc || "").replace(/\D/g, "");
    if (!/^[1-9]\d{10}$/.test(s)) return false;
    const d = s.split("").map(Number);
    const tek = d[0] + d[2] + d[4] + d[6] + d[8];
    const cift = d[1] + d[3] + d[5] + d[7];
    const h10 = ((tek * 7 - cift) % 10 + 10) % 10;
    const h11 = d.slice(0, 10).reduce((a, b) => a + b, 0) % 10;
    return d[9] === h10 && d[10] === h11;
  }

  function vknGecerli(v) {
    const s = String(v || "").replace(/\D/g, "");
    if (!/^\d{10}$/.test(s)) return false;
    const d = s.split("").map(Number);
    let toplam = 0;
    for (let i = 0; i < 9; i++) {
      const tmp = (d[i] + 10 - (i + 1)) % 10;
      toplam += tmp === 9 ? 9 : (tmp * Math.pow(2, 10 - (i + 1))) % 9;
    }
    return ((10 - (toplam % 10)) % 10) === d[9];
  }

  function mersisGecerli(m) { return /^\d{16}$/.test(String(m || "").replace(/\D/g, "")); }
  function ibanNormalize(v) { return String(v || "").replace(/\s+/g, "").toUpperCase(); }

  function ibanGecerli(v) {
    const s = ibanNormalize(v);
    if (!/^TR\d{24}$/.test(s)) return false;
    const rearranged = s.slice(4) + s.slice(0, 4);
    let numeric = "";
    for (let i = 0; i < rearranged.length; i++) {
      const ch = rearranged[i];
      numeric += (ch >= "A" && ch <= "Z") ? String(ch.charCodeAt(0) - 55) : ch;
    }
    let rem = 0;
    for (let i = 0; i < numeric.length; i++) rem = (rem * 10 + Number(numeric[i])) % 97;
    return rem === 1;
  }

  function mersisTamAcilim(unvan) {
    let s = " " + trUpper(unvan).replace(/\s+/g, " ") + " ";
    const kurallar = [
      [/(?<=[\s,;/])LTD\.?\s*ŞTİ\.?(?=[\s,;/])/g, "LİMİTED ŞİRKETİ"],
      [/(?<=[\s,;/])LTD\.?\s*STI\.?(?=[\s,;/])/g, "LİMİTED ŞİRKETİ"],
      [/(?<=[\s,;/])LİMİTED\s+ŞTİ\.?(?=[\s,;/])/g, "LİMİTED ŞİRKETİ"],
      [/(?<=[\s,;/])A\.?\s*Ş\.?(?=[\s,;/])/g, "ANONİM ŞİRKETİ"],
      [/(?<=[\s,;/])SAN\.?\s*VE\s*TİC\.?(?=[\s,;/])/g, "SANAYİ VE TİCARET"],
      [/(?<=[\s,;/])SAN\.?\s*TİC\.?(?=[\s,;/])/g, "SANAYİ TİCARET"],
      [/(?<=[\s,;/])SAN\.?(?=[\s,;/])/g, "SANAYİ"],
      [/(?<=[\s,;/])TİC\.?(?=[\s,;/])/g, "TİCARET"],
      [/(?<=[\s,;/])İNŞ\.?(?=[\s,;/])/g, "İNŞAAT"],
      [/(?<=[\s,;/])TUR\.?(?=[\s,;/])/g, "TURİZM"],
      [/(?<=[\s,;/])MÜH\.?(?=[\s,;/])/g, "MÜHENDİSLİK"],
      [/(?<=[\s,;/])PAZ\.?(?=[\s,;/])/g, "PAZARLAMA"],
      [/(?<=[\s,;/])TAŞ\.?(?=[\s,;/])/g, "TAŞIMACILIK"],
      [/(?<=[\s,;/])NAK\.?(?=[\s,;/])/g, "NAKLİYAT"],
      [/(?<=[\s,;/])OTO\.?(?=[\s,;/])/g, "OTOMOTİV"],
      [/(?<=[\s,;/])TEK\.?(?=[\s,;/])/g, "TEKNOLOJİ"],
      [/(?<=[\s,;/])MOB\.?(?=[\s,;/])/g, "MOBİLYA"],
      [/(?<=[\s,;/])İTH\.?(?=[\s,;/])/g, "İTHALAT"],
      [/(?<=[\s,;/])İHR\.?(?=[\s,;/])/g, "İHRACAT"]
    ];
    for (const [re, rep] of kurallar) s = s.replace(re, rep);
    return s.replace(/\s+/g, " ").trim();
  }

  function kurumKisaltmaVarMi(unvan) {
    const s = " " + trUpper(unvan) + " ";
    return /(?<=[\s,;/])(LTD\.?|ŞTİ\.?|STI\.?|A\.?\s*Ş\.?|SAN\.|TİC\.|İNŞ\.|TUR\.|PAZ\.|MÜH\.)(?=[\s,;/])/.test(s);
  }

  // TCMB güncel verileri (her açılışta ./tcmb_guncel.json üzerinden kontrol edilir)
  const LS_TCMB = "uyap_pwa_tcmb_guncel_v1";
  let tcmbGuncel = null;
  let tcmbKontrolEtiketi = "";
  function tcmbTarih(s) { const p = String(s || "").split("."); return p.length === 3 ? new Date(+p[2], +p[1] - 1, +p[0]) : null; }
  function tcmbSonSatir(satirlar, sinir) { let son = null; for (const x of satirlar) { if (x.t <= sinir) son = x; } return son; }
  // 3095 s.K. kuralları (Python sürümüyle aynı): ticari = önceki yıl sonu avans; kanuni = önceki yıl sonu reeskont × %80;
  // 1 Temmuz sonrası 30 Haziran oranı yılbaşından 5 puan veya daha fazla farklıysa o oran.
  function tcmbFaizHesapla(takipTarihi) {
    try {
      const satirlar = ((tcmbGuncel && tcmbGuncel.faiz && tcmbGuncel.faiz.satirlar) || [])
        .map(function (x) { return { t: tcmbTarih(x.tarih), reeskont: Number(x.reeskont), avans: Number(x.avans), tarih: x.tarih }; })
        .filter(function (x) { return x.t && isFinite(x.reeskont) && isFinite(x.avans); })
        .sort(function (a, b) { return a.t - b.t; });
      if (satirlar.length < 2) return null;
      const norm = tarihNormalize(takipTarihi) || bugunStr();
      const pp = norm.split("/"); const Y = Number(pp[2]);
      const hedef = new Date(Y, +pp[1] - 1, +pp[0]);
      const onceki = tcmbSonSatir(satirlar, new Date(Y - 1, 11, 31));
      if (!onceki) return null;
      let ticari = onceki.avans, reeskont = onceki.reeskont;
      if (hedef >= new Date(Y, 6, 1)) {
        const haz = tcmbSonSatir(satirlar, new Date(Y, 5, 30));
        if (haz) {
          if (Math.abs(haz.avans - onceki.avans) >= 5.0) ticari = haz.avans;
          if (Math.abs(haz.reeskont - onceki.reeskont) >= 5.0) reeskont = haz.reeskont;
        }
      }
      return { ticari: Math.round(ticari * 100) / 100, kanuni: Math.round(reeskont * 0.8 * 100) / 100 };
    } catch (e) { return null; }
  }
  function tcmbUygula(d, cevrimdisi) {
    if (!d || typeof d !== "object") return;
    tcmbGuncel = d;
    const c = d.cek_banka_sorumluluk;
    if (c && Number(c.tutar) > 0) {
      state.cekBankaLimiti = Number(c.tutar);
      try { localStorage.setItem(LS_CEK_LIMIT, String(c.tutar)); } catch (e) {}
    }
    let zaman = "";
    try { if (d.guncelleme_tarihi) { const t = new Date(d.guncelleme_tarihi); zaman = t.toLocaleString("tr-TR", { timeZone: "Europe/Istanbul", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }); } } catch (e) {}
    tcmbKontrolEtiketi = (cevrimdisi ? "Çevrimdışı — son kayıtlı TCMB verisi" : "TCMB kontrol edildi") + (zaman ? " (" + zaman + ")" : "");
    try {
      const kurEl = $("#dovizKuru");
      if (kurEl && state.para !== "TL" && d.doviz && Number(d.doviz[state.para]) > 0 && (!kurEl.value || kurEl.dataset.tcmb === "1")) {
        kurEl.value = String(d.doviz[state.para]).replace(".", ","); kurEl.dataset.tcmb = "1";
      }
    } catch (e) {}
    try { renderEvraklar(); guncelleCanliOzet(); if (root.UYAP_DONEMSEL) root.UYAP_DONEMSEL.tcmbGuncelle(d); if (root.UYAP_ILAM) root.UYAP_ILAM.tcmbGuncelle(d); } catch (e) {}
  }
  async function tcmbHerAcilistaKontrol() {
    try { const k = JSON.parse(localStorage.getItem(LS_TCMB) || "null"); if (k) tcmbUygula(k, true); } catch (e) {}
    try {
      const r = await fetch("./tcmb_guncel.json?t=" + Date.now(), { cache: "no-store" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const d = await r.json();
      try { localStorage.setItem(LS_TCMB, JSON.stringify(d)); } catch (e) {}
      tcmbUygula(d, false);
    } catch (e) { /* çevrimdışı: localStorage / gömülü yedek değer kalır */ }
  }

  function varsayilanFaiz(tur, para, takipTarihi) {
    const p = (para || "TL").toUpperCase();
    if (tur !== "adi" && p !== "TL") {
      return { oran: VARSAYILAN_MEVDUAT_FAIZ[p] || 3.75, kaynak: "3095 s.K. m. 4/a — Kamu Bankaları Azami Mevduat Faizi (" + p + ")" };
    }
    const norm = tarihNormalize(takipTarihi) || bugunStr();
    const yil = Number(norm.split("/")[2]);
    const canli = tcmbFaizHesapla(takipTarihi);
    if (tur === "adi") {
      return { oran: canli ? canli.kanuni : (yil >= 2027 ? 29.40 : 31.00), kaynak: "3095 s.K. m. 1, 2/1 Kanuni/Temerrüt Faizi (" + yil + ")" + (canli ? " — TCMB tablosu" : "") };
    }
    if (canli) return { oran: canli.ticari, kaynak: "3095 s.K. m. 2/2 Ticari Temerrüt — TCMB Avans Faizi (TCMB tablosu)" };
    return {
      oran: yil >= 2027 ? 37.75 : 39.75,
      kaynak: "3095 s.K. m. 2/2 Ticari Temerrüt — TCMB Avans Faizi (" + (yil >= 2027 ? "17.12.2026 RG 33463" : "20.12.2025 RG 33113") + ")"
    };
  }

  function adresIlceIlTemizle(adres, ilce, il) {
    let a = String(adres || "").trim();
    if (!a) return "";
    const parcalar = [];
    if (ilce) parcalar.push(trLower(ilce));
    if (il) parcalar.push(trLower(il));
    if (!parcalar.length) return a;
    let degisti = true;
    while (degisti && a) {
      degisti = false;
      for (const p of parcalar) {
        const esc = p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        const re = new RegExp("(?:[\\s,;/\\-]+)" + esc + "[\\s.,;/-]*$", "i");
        const m = trLower(a).match(re);
        if (m) { a = a.slice(0, m.index).trim().replace(/[,;/-]+$/, "").trim(); degisti = true; }
      }
    }
    return a;
  }

  function xmlEsc(v) {
    return String(v === null || v === undefined ? "" : v)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&apos;");
  }

  function attrsStr(obj) {
    return Object.entries(obj).map(function (kv) { return kv[0] + '="' + xmlEsc(kv[1]) + '"'; }).join(" ");
  }

  // Mobil v16: dönemsel faiz — TL bono/çek ticari (3095 m.2/2) dönemleri; elle girilen oran sabit kalır
  function mobilDonemselFaiz(anapara, tur, para, faizBas, takipTarihi, oran, mf) {
    const D = root.UYAP_DONEMSEL;
    const manuel = !!($("#faizOrani") && $("#faizOrani").dataset.manuel === "1");
    let sabitMi = manuel || String(para || "TL").toUpperCase() !== "TL" || tur === "adi";
    // Mobil v17: Manuel İşlemiş Faiz sekmesi — satır bazında faiz türü / sabit oran / elle TL tutar
    const secim = (mf && mf.faiz_secim) || "";
    const mOran = mf ? parseSayi(mf.manuel_oran) : NaN;
    let r;
    if (!faizBas) return { faiz: 0, dokum: [], son_oran: oran, sabit: sabitMi };
    if (secim === "yok") r = { faiz: 0, dokum: [], son_oran: 0 };
    else if (!D) r = { faiz: round2(anapara * (oran / 100) * daysBetween(faizBas, takipTarihi) / 365), dokum: [] , son_oran: oran };
    else if (secim === "sabit" && mOran > 0) { sabitMi = true; oran = mOran; r = D.hesapla(anapara, "ticari", faizBas, takipTarihi, { sabitOran: mOran }); }
    else if (["ticari", "yasal", "mevduat"].indexOf(secim) >= 0) { sabitMi = false; r = D.hesapla(anapara, secim, faizBas, takipTarihi, {}); }
    else r = D.hesapla(anapara, tur === "adi" ? "yasal" : "ticari", faizBas, takipTarihi, sabitMi ? { sabitOran: oran } : {});
    if (!sabitMi && r.son_oran) oran = r.son_oran;
    let dokum = r.dokum || [], faiz = r.faiz;
    const mt = mf && String(mf.manuel_islemis_faiz == null ? "" : mf.manuel_islemis_faiz).trim() !== "" ? parseSayi(mf.manuel_islemis_faiz) : NaN;
    if (isFinite(mt) && mt >= 0 && secim !== "yok") {
      dokum = dokum.length && root.UYAP_MANUEL_FAIZ ? root.UYAP_MANUEL_FAIZ.dokumOlcekle(dokum, mt) : (mt > 0 ? [{ bas: faizBas, son: takipTarihi, gun: daysBetween(faizBas, takipTarihi), oran: oran, faiz: mt }] : []);
      faiz = round2(mt);
    }
    return { faiz: faiz, dokum: dokum, son_oran: oran, sabit: sabitMi };
  }
  // Mobil v17: evrak bazında etkin faiz başlangıcı (elle girildiyse o; boş/geçersizse "" = Okunamadı)
  function mfEvrakBas(g, tur, varsayilan) {
    if (!g || !g.faiz_bas_elle) return varsayilan || "";
    return tarihNormalize(g.faiz_baslangic) || "";
  }
  function mobilDonemSatirlari(sn, takipTarihi, paraBilgi, tarafIdleri, yeniId) {
    const D = root.UYAP_DONEMSEL;
    const out = [];
    let dk = (sn.faiz_dokum || []).filter(function (d) { return Number(d.faiz) > 0; });
    if (!dk.length && sn.islemis_faiz > 0) dk = [{ bas: sn.faiz_bas, son: takipTarihi, gun: sn.gun, oran: sn.faiz_orani, faiz: sn.islemis_faiz }];
    const ad = sn.tur === "cek" ? "Çek" : (sn.tur === "bono" ? "Bono" : "Alacak");
    dk.forEach(function (d) {
      let ack = D ? D.donemAciklama(ad, d) : (ad + " İşlemiş Faizi (" + d.bas + " - " + d.son + ")");
      if (sn.faiz_sabit && sn.para === "TL") ack += " · Sözleşmesel Sabit Faiz";
      out.push("        <alacakKalemi " + attrsStr({
        id: yeniId("alacakKalem"), alacakKalemAdi: "Geçmiş Gün Faizi", alacakKalemKodTuru: "2", alacakKalemKod: "7182",
        alacakKalemKodAciklama: ack, aciklama: ack,
        alacakKalemTutar: Number(d.faiz).toFixed(2), alacakKalemIlkTutar: Number(d.faiz).toFixed(2),
        tutarTur: paraBilgi.kod, tutarAdi: paraBilgi.adi, dovizKurCevrimi: "0"
      }) + ">");
      (tarafIdleri || []).forEach(function (tid) { out.push('          <ref id="' + tid + '" to="taraf"/>'); });
      out.push("        </alacakKalemi>");
    });
    return out;
  }

  function xmlUret(form) {
    const uyarilar = [];
    const v = form.vekil || {};
    const vAdSoyad = String(v.adsoyad || ((v.ad || "") + " " + (v.soyad || ""))).trim();
    const vTc = vAdSoyad ? String(v.tc || "").replace(/\D/g, "") : "";
    if (vAdSoyad && (!vTc || !tcGecerli(vTc))) throw new Error("Alacaklı Vekili (Kendi Bilgileriniz) TC Kimlik Numarası geçersiz (11 haneli geçerli TC girin) veya Vekilsiz / Asil Takip seçin.");
    const vp = vAdSoyad.split(/\s+/);
    const vIl = trUpper(v.il || "ANTALYA");
    const vIlce = trUpper(v.ilce || "");
    const vekil = {
      ad: trUpper(vp[0]), soyad: trUpper(vp.slice(1).join(" ")), tc: vTc,
      buro: trUpper(v.buro || vAdSoyad), adres: String(v.adres || "").trim(),
      il: vIl, ilce: vIlce, il_kodu: v.il_kodu || ilKoduBul(vIl),
      ilce_kodu: v.ilce_kodu || (vIl === "ANTALYA" && vIlce === "ALANYA" ? "3" : "")
    };

    const tur = form.tur || "bono";
    if (!["bono", "cek", "adi"].includes(tur)) throw new Error("Evrak türü geçersiz.");
    const para = (form.para || "TL").toUpperCase();
    if (!PARA_BIRIMLERI[para]) throw new Error("Para birimi geçersiz.");
    const paraBilgi = PARA_BIRIMLERI[para];
    const takipTarihi = tarihNormalize(form.takip_tarihi) || bugunStr();

    function hazirlaTaraf(t, etiket) {
      const tip = t.tip === "kurum" ? "kurum" : "kisi";
      const ad = trUpper(t.ad);
      if (!ad) throw new Error(etiket + " ad / ünvan zorunludur.");
      const kimlik = String(t.kimlik || "").replace(/\D/g, "");
      if (tip === "kisi") {
        if (!kimlik || !tcGecerli(kimlik)) throw new Error(etiket + " TC Kimlik Numarası geçersiz: " + (t.kimlik || "(boş)"));
      } else {
        if (!kimlik || !vknGecerli(kimlik)) throw new Error(etiket + " Vergi Kimlik Numarası (VKN) geçersiz: " + (t.kimlik || "(boş)"));
      }
      const mersis = String(t.mersis || "").replace(/\D/g, "");
      if (tip === "kurum" && mersis && !mersisGecerli(mersis)) throw new Error(etiket + " MERSİS numarası 16 haneli olmalıdır.");
      if (tip === "kurum" && mersis && mersis.startsWith("0") && mersis.slice(1, 11) !== kimlik) {
        throw new Error(etiket + " (" + ad + "): VKN (" + kimlik + ") ile MERSİS içindeki VKN (" + mersis.slice(1, 11) + ") uyuşmuyor.");
      }
      if (tip === "kurum" && kurumKisaltmaVarMi(ad)) {
        uyarilar.push(etiket + " ünvanında kısaltma var ('" + ad + "'). UYAP 'Kurum bulunamadı' hatası vermemesi için MERSİS tam açılımını kullanın.");
      }
      const iban = ibanNormalize(t.iban || "");
      if (iban && !ibanGecerli(iban)) throw new Error(etiket + " IBAN geçersiz (TR ile başlayan 26 haneli geçerli IBAN girin).");
      const il = trUpper(t.il || ""), ilce = trUpper(t.ilce || "");
      return {
        tip: tip, ad: ad, kimlik: kimlik, adres: String(t.adres || "").trim(),
        il: il, ilce: ilce, il_kodu: t.il_kodu || ilKoduBul(il),
        ilce_kodu: t.ilce_kodu || (il === "ANTALYA" && ilce === "ALANYA" ? "3" : ""),
        vergi_dairesi: trUpper(t.vergi_dairesi || ""), mersis: mersis,
        uets: String(t.uets || "").trim(), posta_kodu: String(t.posta_kodu || "").trim(),
        cinsiyet: t.cinsiyet || "E", iban: iban, borclu_rolu: (t.borclu_rolu || "").toLowerCase()
      };
    }

    const alacakli = hazirlaTaraf(form.alacakli || {}, "Alacaklı");
    const borcluList = Array.isArray(form.borclular) ? form.borclular : [];
    if (!borcluList.length) throw new Error("En az bir borçlu girilmelidir.");
    const borclular = borcluList.map(function (b, idx) { return hazirlaTaraf(b, "Borçlu " + (idx + 1)); });

    const kimlikMap = {};
    [["Alacaklı", alacakli]].concat(borclular.map(function (b, i) { return ["Borçlu " + (i + 1), b]; })).forEach(function (pair) {
      if (kimlikMap[pair[1].kimlik]) throw new Error(kimlikMap[pair[1].kimlik] + " ile " + pair[0] + " aynı TC/VKN numarasını taşıyor (" + pair[1].kimlik + ").");
      kimlikMap[pair[1].kimlik] = pair[0];
    });

    const rawEvraklar = Array.isArray(form.evraklar) ? form.evraklar : [];
    if (!rawEvraklar.length) throw new Error("En az bir " + (tur === "cek" ? "çek" : "senet") + " girilmelidir.");

    const faizVars = varsayilanFaiz(tur, para, takipTarihi).oran;
    const senetler = rawEvraklar.map(function (g, i) {
      const etk = rawEvraklar.length === 1 ? "" : (i + 1) + ". " + (tur === "cek" ? "çek" : "bono") + ": ";
      const tutar = parseSayi(g.tutar);
      if (!isFinite(tutar) || tutar <= 0) throw new Error(etk + "Tutar sıfırdan büyük olmalıdır.");

      let odemeTutari = 0;
      const odemeTuru = g.odeme_turu || "hayir";
      if (tur === "cek") {
        if (g.karsiliksiz_kalan !== undefined && g.karsiliksiz_kalan !== "" && g.karsiliksiz_kalan !== null && odemeTuru !== "hayir") {
          const kalan = parseSayi(g.karsiliksiz_kalan);
          if (!isFinite(kalan) || kalan <= 0) throw new Error(etk + "Karşılıksız kalan miktar sıfırdan büyük olmalıdır.");
          if (kalan > tutar + 0.004) throw new Error(etk + "Karşılıksız kalan miktar çek tutarından büyük olamaz.");
          odemeTutari = round2(tutar - kalan);
        } else if (odemeTuru !== "hayir") {
          const od = parseSayi(g.odeme_tutari || 0);
          if (!isFinite(od) || od < 0) throw new Error(etk + "Ödenen tutar geçersiz.");
          if (od >= tutar) throw new Error(etk + "Ödenen tutar çek tutarına eşit veya büyük olamaz.");
          odemeTutari = round2(od);
        }
      } else {
        const od = parseSayi(g.odeme_tutari || 0);
        if (isFinite(od) && od > 0) {
          if (od >= tutar) throw new Error(etk + "Kısmi ödeme tutarı senet tutarından küçük olmalıdır.");
          odemeTutari = round2(od);
        }
      }

      const asilTutar = round2(Math.max(0, tutar - odemeTutari));
      const tanzim = tarihNormalize(g.tanzim);
      const vade = tarihNormalize(g.vade);
      const ibraz = tarihNormalize(g.ibraz_tarihi || g.vade || g.tanzim); // v25: ibraz yoksa keşide tarihi

      if (tur === "cek") {
        if (!ibraz) throw new Error(etk + "İbraz (karşılıksız) tarihi zorunludur (GG/AA/YYYY).");
        if (tanzim && parseDateUTC(ibraz) < parseDateUTC(tanzim)) {
          uyarilar.push(etk + "İbraz tarihi (" + ibraz + ") düzenleme tarihinden (" + tanzim + ") önce! 5941 s. Çek K. Geçici m. 3/5 uyarınca 31.12.2028'e kadar düzenleme tarihinden önce ibraz geçersizdir.");
        }
      } else if (tur === "bono") {
        if (!vade) throw new Error(etk + "Vade tarihi zorunludur (GG/AA/YYYY).");
      }

      const faizOrani = isFinite(parseSayi(g.faiz_orani)) ? parseSayi(g.faiz_orani) : faizVars;
      let faizBas, gun, islemisFaiz, komisyonTutari, cekTazminati;
      if (tur === "cek") {
        faizBas = mfEvrakBas(g, tur, ibraz);
        gun = faizBas ? daysBetween(faizBas, takipTarihi) : 0;
        const dfC = mobilDonemselFaiz(asilTutar, tur, para, faizBas, takipTarihi, faizOrani, g);
        islemisFaiz = dfC.faiz;
        var dfCek = dfC;
        const tazOran = g.cek_tazminati_aktif === false ? 0 : (isFinite(parseSayi(g.cek_tazminati_orani)) ? parseSayi(g.cek_tazminati_orani) / 100 : VARSAYILAN_CEK_TAZMINATI_ORANI);
        const komOran = g.komisyon_aktif === false ? 0 : (isFinite(parseSayi(g.komisyon_orani)) ? parseSayi(g.komisyon_orani) / 100 : VARSAYILAN_KOMISYON_ORANI);
        cekTazminati = round2(asilTutar * tazOran);
        komisyonTutari = round2(asilTutar * komOran);
      } else {
        faizBas = mfEvrakBas(g, tur, tur === "bono" ? (vade ? addDays(vade, 1) : "") : takipTarihi);
        gun = faizBas ? daysBetween(faizBas, takipTarihi) : 0;
        const dfB = mobilDonemselFaiz(asilTutar, tur, para, faizBas, takipTarihi, faizOrani, g);
        islemisFaiz = dfB.faiz;
        var dfBono = dfB;
        const komOran = g.komisyon_aktif === false ? 0 : (isFinite(parseSayi(g.komisyon_orani)) ? parseSayi(g.komisyon_orani) / 100 : (tur === "bono" ? VARSAYILAN_KOMISYON_ORANI : 0));
        komisyonTutari = round2(asilTutar * komOran);
        cekTazminati = 0;
      }

      return {
        tur: tur, para: para, tutar: round2(tutar), odeme_tutari: odemeTutari, odeme_turu: odemeTuru,
        asil_tutar: asilTutar, tanzim: tanzim || "", vade: vade || "", ibraz_tarihi: ibraz || "",
        tanzim_yeri: trUpper(g.tanzim_yeri || ""), odeme_yeri: trUpper(g.odeme_yeri || g.tanzim_yeri || ""),
        cek_no: String(g.cek_no || "").trim(), seri_kodu: String(g.seri_kodu || "").trim(), serh_tarihi: String(g.serh_tarihi || g.ibraz_tarihi || "").trim(), serh_turu: String(g.serh_turu || "").trim(), banka_adi: trUpper(g.banka_adi || ""),
        banka_sube_adi: trUpper(g.banka_sube_adi || ""), banka_sube_kod: String(g.banka_sube_kod || "").trim(),
        hesap_no: String(g.hesap_no || "").trim(), faiz_orani: (tur === "cek" ? (typeof dfCek !== "undefined" ? dfCek.son_oran : faizOrani) : (typeof dfBono !== "undefined" ? dfBono.son_oran : faizOrani)), faiz_dokum: (tur === "cek" ? (typeof dfCek !== "undefined" ? dfCek.dokum : []) : (typeof dfBono !== "undefined" ? dfBono.dokum : [])), faiz_sabit: (tur === "cek" ? (typeof dfCek !== "undefined" && dfCek.sabit) : (typeof dfBono !== "undefined" && dfBono.sabit)), faiz_bas: faizBas, gun: gun,
        islemis_faiz: islemisFaiz, komisyon_tutari: komisyonTutari, cek_tazminati_tutari: cekTazminati,
        cek_tazminati_ciranta_haric: g.cek_tazminati_ciranta_haric !== false
      };
    });

    const cirantaVar = borclular.some(function (b) { return b.borclu_rolu === "ciranta"; });
    if (tur === "cek" && cirantaVar && senetler.some(function (sn) { return sn.cek_tazminati_tutari > 0; })) {
      uyarilar.push("Yargıtay 12. HD (E. 2022/8302, K. 2023/1095) gereği %10 çek tazminatından yalnızca keşideci sorumludur; XML'de Çek Tazminatı (7176) cirantalara bağlanmadı.");
    }

    const toplamAsil = round2(senetler.reduce(function (a, s) { return a + s.asil_tutar; }, 0));
    const toplamFaiz = round2(senetler.reduce(function (a, s) { return a + s.islemis_faiz; }, 0));
    const toplamTazminat = round2(senetler.reduce(function (a, s) { return a + s.cek_tazminati_tutari; }, 0));
    const toplamKomisyon = round2(senetler.reduce(function (a, s) { return a + s.komisyon_tutari; }, 0));
    const toplamAlacak = round2(toplamAsil + toplamFaiz + toplamTazminat + toplamKomisyon);

    let doviz = null;
    if (para !== "TL") {
      const kur = parseSayi(form.kur);
      if (!isFinite(kur) || kur <= 0) throw new Error(para + " takibi için geçerli TCMB döviz kuru girilmelidir.");
      doviz = { kur: kur, harca_esas_deger_tl: round2(toplamAlacak * kur) };
    }

    const kismiParcalar = [];
    const coklu = senetler.length > 1;
    senetler.forEach(function (sn, idx) {
      if (sn.tur !== "cek" || sn.odeme_tutari <= 0) return;
      const onek = (coklu && sn.cek_no) ? (idx + 1) + ". çek (" + sn.cek_no + "): " : (coklu ? (idx + 1) + ". çek: " : "");
      const dusum = sn.odeme_turu === "yasal" ? "banka yasal sorumluluk bedeli" : "kısmi ödeme";
      kismiParcalar.push(onek + "Çek bedeli " + trSayi(sn.tutar) + " " + sn.para + " olup " + trSayi(sn.odeme_tutari) + " " + sn.para + " " + dusum + " düşülerek " + trSayi(sn.asil_tutar) + " " + sn.para + " karşılıksız kalan kısım talep edilmiştir.");
    });
    const kismiNotu = (kismiParcalar.length ? " " + kismiParcalar.join(" ") : "") + (function(){ const ad={karsiliksiz:"Karşılıksız (para yetersizliği)",hesap_kapali:"Hesap kapalı",imza_farkli:"İmza farklı",diger:"Diğer"}; const ps=[]; const cekler=senetler.filter(function(x){return x.tur==="cek";}); senetler.forEach(function(sn,idx){ if(sn.tur!=="cek") return; const tarih=String(sn.serh_tarihi||"").trim(); const tur=String(sn.serh_turu||"").trim(); if(!tarih && !tur) return; let p=(cekler.length>1?(idx+1)+". çek: ":"")+"Karşılıksızdır şerhi"; if(tarih) p+=" tarihi: "+tarih; if(tur) p+=(tarih?"; ":": ")+"Şerh türü: "+(ad[tur]||tur); ps.push(p+"."); }); return ps.length?" "+ps.join(" "):""; })();
    const ilk = senetler[0];
    const kalemAd = ALACAK_KODLARI[tur].aciklama;
    let talepMetni;
    if (para === "TL" || !doviz) {
      talepMetni = "Tutarındaki toplam alacağın tahsilde tekerrür olmamak şartıyla, takip tarihinden itibaren Asıl alacağa (" + kalemAd + ") - YILLIK (%" + trSayi(ilk.faiz_orani) + ") oranında ve değişen oranlarda işleyecek " + (tur === "adi" ? "Yasal Faiz" : "Reeskont - Avans Faizi") + ", icra gideri ve vekalet ücreti ile birlikte tahsili talebidir. (Fazlaya dair ve faiz oranlarındaki artıştan doğan talep hakkımız saklıdır) TBK. 100.mad. gereğince kısmi ödemeler öncelikle varsa işlemiş faiz, masraf ve ferilere mahsup edilecektir." + kismiNotu;
    } else {
      talepMetni = "Tutarındaki toplam alacağın (Takip tarihindeki karşılığı: '1 " + para + " = " + trSayi(doviz.kur, 4) + " TL' Harca Esas Değer " + trSayi(doviz.harca_esas_deger_tl) + " TL) tahsilde tekerrür olmamak şartıyla, takip tarihinden itibaren Asıl alacağa (" + kalemAd + ") - YILLIK (%" + trSayi(ilk.faiz_orani) + ") oranında ve değişen oranlarda işleyecek 1 Yıla Kadar Vadeli Kamu Bankalarınca Fiilen Uygulanan Azami Mevduat Faiz Oranları (" + para + ") - fiili ödeme günündeki EFEKTİF SATIŞ kuru üzerinden - icra gideri ve vekalet ücreti ile birlikte tahsili talebidir. (Fazlaya dair ve faiz oranlarındaki artıştan doğan talep hakkımız saklıdır) TBK. 100.mad. gereğince kısmi ödemeler öncelikle varsa işlemiş faiz, masraf ve ferilere mahsup edilecektir." + kismiNotu;
    }

    let idSayac = 0;
    const yeniId = function (p) { return p + "_" + (++idSayac); };
    const takipYolu = tur === "adi" ? "0" : "3";
    const mahiyet = "1407"; // v27: adi senet de Genel Haciz (Diğer - Örnek 7) mahiyeti 1407
    const aciklama48 = tur === "adi" ? "GENEL HACİZ YOLU" : "KAMBİYO SENETLERİNE ÖZGÜ HACİZ";

    const lines = ['<?xml version="1.0" encoding="utf-8"?>', "<exchangeData>", '  <exchangeHeader versiyon="1.1"/>', "  <dosyalar>"];
    const dosyaAttrs = { dosyaTuru: "0", takipTuru: "1", takipYolu: takipYolu, takipSekli: "0", BK84MaddeUygulansin: "E" };
    if (tur === "cek") { dosyaAttrs.BSMV5Uygulansin = "H"; dosyaAttrs.BSMV15Uygulansin = "H"; }
    else { dosyaAttrs.BSMVUygulansin = "H"; }
    dosyaAttrs.KKDFUygulansin = "H";
    dosyaAttrs.dosyaTipi = "Genel İcra Dairesi";
    dosyaAttrs.dosyaBelirleyicisi = borclular[0].ad;
    dosyaAttrs.alacaklininTalepEttigiHak = talepMetni;
    dosyaAttrs.mahiyetKodu = mahiyet;
    dosyaAttrs.aciklama48e9 = aciklama48;
    lines.push("    <dosya " + attrsStr(dosyaAttrs) + ">");

    if (vAdSoyad) {
    lines.push('      <VekilKisi id="VekilKisi_1">');
    lines.push("        <vekil " + attrsStr({ kurumAvukatiMi: "H", avukatlikBuroAdi: vekil.buro, borcluVekiliMi: "H", vekilTipi: "S", sigortaliMi: "H", vergiNo: vekil.tc }) + "/>");
    lines.push("        <kisiTumBilgileri " + attrsStr({ id: "kisiTumBilgileri_1", tcKimlikNo: vekil.tc, adi: vekil.ad, soyadi: vekil.soyad, cinsiyeti: "E" }) + "/>");
    lines.push("        <adres " + attrsStr({ id: "adres_1", adres: vekil.adres, adresTuruAciklama: "Yurt İçi İkametgah Adresi", adresTuru: "ADRTR00001", ilKodu: vekil.il_kodu, il: vekil.il, ilce: vekil.ilce, ilceKodu: vekil.ilce_kodu }) + "/>");
    lines.push("      </VekilKisi>");
    }

    function emitTaraf(t, rol, rolId, vekilRef) {
      const tid = yeniId("taraf");
      lines.push('      <taraf id="' + tid + '">');
      lines.push("        <kisiKurumBilgileri " + attrsStr({ id: yeniId("KisiKurumBilgileri"), ad: t.ad }) + ">");
      if (t.tip === "kisi") {
        const p = t.ad.split(/\s+/);
        lines.push("          <kisiTumBilgileri " + attrsStr({ id: yeniId("kisiTumBilgileri"), tcKimlikNo: t.kimlik, adi: p[0] || t.ad, soyadi: p.slice(1).join(" "), cinsiyeti: t.cinsiyet || "E" }) + "/>");
        const adrObj = { id: yeniId("adres"), adres: (root.UYAP_UETS ? root.UYAP_UETS.birlestir(adresIlceIlTemizle(t.adres, t.ilce, t.il), t.uets) : adresIlceIlTemizle(t.adres, t.ilce, t.il)), adresTuruAciklama: "Yurt İçi İkametgah Adresi", adresTuru: "ADRTR00001", ilKodu: t.il_kodu, il: t.il, ilce: t.ilce, ilceKodu: t.ilce_kodu };
        if (t.posta_kodu) adrObj.postaKodu = t.posta_kodu;
        lines.push("          <adres " + attrsStr(adrObj) + "/>");
      } else {
        const kObj = { kurumAdi: t.ad, vergiNo: t.kimlik, vergiDairesi: t.vergi_dairesi || "ALANYA", kamuOzel: "O", harcDurumu: "1" };
        if (t.mersis) kObj.mersisNo = t.mersis;
        lines.push("          <kurum " + attrsStr(kObj) + "/>");
        let adrText = adresIlceIlTemizle(t.adres, t.ilce, t.il);
        adrText = root.UYAP_UETS ? root.UYAP_UETS.birlestir(adrText, t.uets) : adrText;
        const adrObj = { id: yeniId("adres"), adres: adrText, adresTuruAciklama: "Yurt İçi İşyeri Adresi", adresTuru: "ADRTR00002", ilKodu: t.il_kodu, il: t.il, ilce: t.ilce, ilceKodu: t.ilce_kodu };
        if (t.posta_kodu) adrObj.postaKodu = t.posta_kodu;
        lines.push("          <adres " + attrsStr(adrObj) + "/>");
      }
      lines.push("        </kisiKurumBilgileri>");
      if (rol === "ALACAKLI" || t.iban) lines.push('        <iban no="' + xmlEsc(t.iban || "") + '"/>');
      lines.push("        <rolTur " + attrsStr({ Rol: rol, rolID: rolId }) + "/>");
      if (vekilRef) lines.push('        <ref id="VekilKisi_1" to="VekilKisi"/>');
      lines.push("      </taraf>");
      return tid;
    }

    const alacakliId = emitTaraf(alacakli, "ALACAKLI", "21", !!vAdSoyad);
    const tarafIdleri = [alacakliId];
    const borcluRolMap = {};
    borclular.forEach(function (b) {
      const bid = emitTaraf(b, "BORÇLU", "22", false);
      tarafIdleri.push(bid);
      borcluRolMap[bid] = b.borclu_rolu;
    });
    const emitRefs = function (ids) { ids.forEach(function (tid) { lines.push('          <ref id="' + tid + '" to="taraf"/>'); }); };

    senetler.forEach(function (sn) {
      if (sn.tur === "cek") {
        lines.push("      <cek " + attrsStr({
          id: yeniId("cek"), islemlerBasladimi: "E", kocanNo: sn.hesap_no, seriNo: (sn.seri_kodu && String(sn.cek_no||"").toUpperCase().split(/\s+/).indexOf(String(sn.seri_kodu).toUpperCase())<0 ? (sn.seri_kodu + " " + (sn.cek_no||"")).trim() : sn.cek_no),
          kesideTarihi: sn.tanzim, kesideYeri: sn.tanzim_yeri, tutar: sn.tutar.toFixed(2),
          tutarTur: paraBilgi.kod, tutarTurAciklama: paraBilgi.adi, odemeYeri: sn.odeme_yeri,
          ibrazTarihi: sn.ibraz_tarihi, bankaID: "", bankaSubeKod: sn.banka_sube_kod,
          bankaAdi: sn.banka_adi, bankaSubeAdi: sn.banka_sube_adi, bankaSubeIl: "", bankaSubeIlce: "", bankaSubeAdres: ""
        }) + ">");
        lines.push("        <alacakKalemi " + attrsStr({
          id: yeniId("alacakKalem"), alacakKalemAdi: "Asıl Alacak", alacakKalemKodTuru: "1", alacakKalemKod: "7168",
          alacakKalemKodAciklama: "Çek", alacakKalemTutar: sn.asil_tutar.toFixed(2), alacakKalemIlkTutar: sn.tutar.toFixed(2),
          tutarTur: paraBilgi.kod, tutarAdi: paraBilgi.adi, dovizKurCevrimi: "0"
        }) + ">");
        lines.push("          <faiz " + attrsStr({ id: yeniId("faiz"), baslangicTarihi: takipTarihi, faizOran: sn.faiz_orani.toFixed(2), faizTipKod: "FAIZT00003", faizTipKodAciklama: "Diğer", faizSureTip: "2" }) + "/>");
        emitRefs(tarafIdleri);
        lines.push("        </alacakKalemi>");
        if (sn.islemis_faiz > 0) {
          mobilDonemSatirlari(sn, takipTarihi, paraBilgi, tarafIdleri, yeniId).forEach(function (ln) { lines.push(ln); });
        }
        if (sn.cek_tazminati_tutari > 0) {
          lines.push("        <alacakKalemi " + attrsStr({
            id: yeniId("alacakKalem"), alacakKalemAdi: "Çek Tazminatı", alacakKalemKodTuru: "0", alacakKalemKod: "7176",
            alacakKalemKodAciklama: "Çek Tazminatı", alacakKalemTutar: sn.cek_tazminati_tutari.toFixed(2),
            alacakKalemIlkTutar: sn.cek_tazminati_tutari.toFixed(2), tutarTur: paraBilgi.kod, tutarAdi: paraBilgi.adi, dovizKurCevrimi: "0"
          }) + ">");
          let tazTaraflar = tarafIdleri;
          if (sn.cek_tazminati_ciranta_haric) {
            const kesideciler = tarafIdleri.filter(function (tid) { return tid !== alacakliId && borcluRolMap[tid] !== "ciranta"; });
            tazTaraflar = [alacakliId].concat(kesideciler.length ? kesideciler : tarafIdleri.filter(function (tid) { return tid !== alacakliId; }));
          }
          emitRefs(tazTaraflar);
          lines.push("        </alacakKalemi>");
        }
        if (sn.komisyon_tutari > 0) {
          lines.push("        <alacakKalemi " + attrsStr({
            id: yeniId("alacakKalem"), alacakKalemAdi: "Komisyon", alacakKalemKodTuru: "0", alacakKalemKod: "7174",
            alacakKalemKodAciklama: "Komisyon", alacakKalemTutar: sn.komisyon_tutari.toFixed(2),
            alacakKalemIlkTutar: sn.komisyon_tutari.toFixed(2), tutarTur: paraBilgi.kod, tutarAdi: paraBilgi.adi, dovizKurCevrimi: "0"
          }) + ">");
          emitRefs(tarafIdleri);
          lines.push("        </alacakKalemi>");
        }
        lines.push("      </cek>");
      } else {
        const kb = ALACAK_KODLARI[sn.tur] || ALACAK_KODLARI.adi;
        lines.push("      <senet " + attrsStr({
          id: yeniId("senet"), islemlerBasladimi: "E", tutarTur: paraBilgi.kod, tutarAdi: paraBilgi.adi,
          belgeninTutari: sn.tutar.toFixed(2), tanzimTarihi: sn.tanzim, vadeTarihi: sn.vade,
          olmasiGrknPulDegeri: "", uzerindekiPulunDegeri: "", tanzimYeri: sn.tanzim_yeri
        }) + ">");
        lines.push("        <alacakKalemi " + attrsStr({
          id: yeniId("alacakKalem"), alacakKalemAdi: "Asıl Alacak", alacakKalemKodTuru: kb.kod_turu, alacakKalemKod: kb.kod,
          alacakKalemKodAciklama: kb.aciklama, alacakKalemTutar: sn.asil_tutar.toFixed(2), alacakKalemIlkTutar: sn.tutar.toFixed(2),
          tutarTur: paraBilgi.kod, tutarAdi: paraBilgi.adi, dovizKurCevrimi: "0"
        }) + ">");
        lines.push("          <faiz " + attrsStr({ id: yeniId("faiz"), baslangicTarihi: takipTarihi, faizOran: sn.faiz_orani.toFixed(2), faizTipKod: "FAIZT00003", faizTipKodAciklama: "Diğer", faizSureTip: "2" }) + "/>");
        emitRefs(tarafIdleri);
        lines.push("        </alacakKalemi>");
        if (sn.islemis_faiz > 0) {
          mobilDonemSatirlari(sn, takipTarihi, paraBilgi, tarafIdleri, yeniId).forEach(function (ln) { lines.push(ln); });
        }
        if (sn.komisyon_tutari > 0) {
          lines.push("        <alacakKalemi " + attrsStr({
            id: yeniId("alacakKalem"), alacakKalemAdi: "Komisyon", alacakKalemKodTuru: "0", alacakKalemKod: "7174",
            alacakKalemKodAciklama: "Komisyon", alacakKalemTutar: sn.komisyon_tutari.toFixed(2),
            alacakKalemIlkTutar: sn.komisyon_tutari.toFixed(2), tutarTur: paraBilgi.kod, tutarAdi: paraBilgi.adi, dovizKurCevrimi: "0"
          }) + ">");
          emitRefs(tarafIdleri);
          lines.push("        </alacakKalemi>");
        }
        lines.push("      </senet>");
      }
    });

    lines.push("    </dosya>", "  </dosyalar>", "</exchangeData>");
    const now = new Date();
    const ts = now.getFullYear() + String(now.getMonth() + 1).padStart(2, "0") + String(now.getDate()).padStart(2, "0") + "_" +
      String(now.getHours()).padStart(2, "0") + String(now.getMinutes()).padStart(2, "0") + String(now.getSeconds()).padStart(2, "0");
    const dosyaAdi = "UYAP_" + (tur === "cek" ? "CEK" : (tur === "bono" ? "BONO" : "ADI")) + "_" + ts + ".xml";
    return {
      ok: true, xml: lines.join("\n") + "\n", dosyaAdi: dosyaAdi, uyarilar: uyarilar,
      ozet: { tur: tur, para: para, takipTarihi: takipTarihi, evrakSayisi: senetler.length, toplamAsil: toplamAsil, toplamFaiz: toplamFaiz, toplamTazminat: toplamTazminat, toplamKomisyon: toplamKomisyon, toplamAlacak: toplamAlacak, doviz: doviz, senetler: senetler }
    };
  }

  const UyapEngine = {
    PARA_BIRIMLERI: PARA_BIRIMLERI, ALACAK_KODLARI: ALACAK_KODLARI, BANKA_CEK_SORUMLULUK_2026: BANKA_CEK_SORUMLULUK_2026,
    trUpper: trUpper, trLower: trLower, ilKoduBul: ilKoduBul, round2: round2, trSayi: trSayi, parseSayi: parseSayi,
    bugunStr: bugunStr, tarihNormalize: tarihNormalize, parseDateUTC: parseDateUTC, addDays: addDays, daysBetween: daysBetween,
    tcGecerli: tcGecerli, vknGecerli: vknGecerli, mersisGecerli: mersisGecerli, ibanNormalize: ibanNormalize, ibanGecerli: ibanGecerli,
    mersisTamAcilim: mersisTamAcilim, kurumKisaltmaVarMi: kurumKisaltmaVarMi, varsayilanFaiz: varsayilanFaiz, adresIlceIlTemizle: adresIlceIlTemizle,
    xmlUret: xmlUret
  };
  UyapEngine.gorselKucult = gorselKucult;
  if (typeof module !== "undefined" && module.exports) module.exports = UyapEngine;
  root.UyapEngine = UyapEngine;

  if (typeof document === "undefined") return;

  const LS_VEKIL = "uyap_pwa_vekil_v1";
  const LS_IBANLAR = "uyap_pwa_ibanlar_v1";
  const LS_GEMINI = "uyap_pwa_gemini_key_v1";
  const LS_CEK_LIMIT = "uyap_pwa_cek_limit_v1";
  const $ = function (s, p) { return (p || document).querySelector(s); };
  const $$ = function (s, p) { return Array.from((p || document).querySelectorAll(s)); };
  const escHtml = function (s) { return String(s || "").replace(/[&<>"]/g, function (c) { return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]; }); };

  const state = {
    tur: "bono", para: "TL", alacakliSifat: "lehdar", baskaCiranta: false,
    cekBankaLimiti: Number(localStorage.getItem(LS_CEK_LIMIT)) || BANKA_CEK_SORUMLULUK_2026,
    evraklar: [], borclular: []
  };

  function loadVekil() { try { return JSON.parse(localStorage.getItem(LS_VEKIL) || "null") || {}; } catch (e) { return {}; } }
  function saveVekil(v) { localStorage.setItem(LS_VEKIL, JSON.stringify(v)); try { localStorage.setItem("uyap_pwa_vekilsiz", "0"); } catch (e) {} }
  function etkinAlacakliVekili() {
    try { if (localStorage.getItem("uyap_pwa_vekilsiz") === "1") return {}; } catch (e) {}
    return loadVekil();
  }
  function loadIbanlar() { try { return JSON.parse(localStorage.getItem(LS_IBANLAR) || "[]"); } catch (e) { return []; } }
  function saveIbanlar(arr) { localStorage.setItem(LS_IBANLAR, JSON.stringify(arr)); }

  function yeniEvrak() {
    return { id: "ev_" + Math.random().toString(36).slice(2, 8), tutar: "", tanzim: "", vade: "", ibraz_tarihi: "", tanzim_yeri: "", odeme_yeri: "", cek_no: "", banka_adi: "", banka_sube_adi: "", banka_sube_kod: "", hesap_no: "", odeme_turu: "hayir", odeme_tutari: "", karsiliksiz_kalan: "", komisyon_aktif: true, cek_tazminati_aktif: true };
  }
  function yeniBorclu(rol) {
    return { id: "br_" + Math.random().toString(36).slice(2, 8), tip: "kisi", borclu_rolu: rol || "kesideci", ad: "", kimlik: "", mersis: "", vergi_dairesi: "", adres: "", il: "", ilce: "", uets: "" };
  }

  function renderVekilRozet() {
    const v = loadVekil();
    const el = $("#vekilOzet");
    if (v.adsoyad && tcGecerli(v.tc)) el.innerHTML = '<span class="rozet ok">Vekil: Av. ' + escHtml(v.adsoyad) + "</span>";
    else el.innerHTML = '<span class="rozet uyari">Alacaklı Vekili kayıtlı değil — Vekilsiz / Asil Takip kullanılabilir</span>';
  }

  function renderIbanSecici() {
    const sel = $("#al_iban_kayitli");
    if (!sel) return;
    const liste = loadIbanlar();
    sel.innerHTML = '<option value="">Kayıtlı IBAN seç (opsiyonel)...</option>' +
      liste.map(function (x) { return '<option value="' + escHtml(x.iban) + '">' + escHtml(x.ad + " — " + x.iban) + "</option>"; }).join("");
  }

  function evFaizGoster() {
    const fo = $("#faizOrani");
    let v = fo ? String(fo.value || "").trim() : "";
    if (!v) { try { const fv = varsayilanFaiz(state.tur, state.para, ($("#takipTarihi") || {}).value || ""); v = fv && isFinite(fv.oran) ? trSayi(fv.oran) : ""; } catch (e) { } }
    if (!v && state.para === "TL") v = "39,75";
    const n = parseSayi(v);
    return isFinite(n) ? trSayi(n) : v;
  }
  function evKomisyonGoster(ev) {
    if (ev.komisyon_aktif === false || state.tur === "adi") return "0,00";
    const t = parseSayi(ev.tutar);
    if (!isFinite(t) || t <= 0) return "";
    let matrah = t;
    if (state.tur === "cek") { const o = parseSayi(ev.odeme_tutari); if (isFinite(o) && o > 0) matrah = Math.max(0, t - o); }
    return trSayi(round2(matrah * 0.003));
  }
  function renderEvraklar() {
    const wrap = $("#evrakListesi");
    wrap.innerHTML = "";
    const isCek = state.tur === "cek", isTL = state.para === "TL";
    state.evraklar.forEach(function (ev, idx) {
      if (state.tur === "cek" && ev && !ev.seri_kodu && ev.cek_no) {
        const m = String(ev.cek_no).trim().match(/^([A-Za-zÇĞİÖŞÜçğıöşü]{1,6})\s*[-\/]?\s*(\d{3,})$/);
        if (m) { ev.seri_kodu = m[1].toLocaleUpperCase("tr-TR"); ev.cek_no = m[2]; }
      }
      if (state.tur === "cek" && ev && !ev.serh_tarihi && ev.ibraz_tarihi) ev.serh_tarihi = ev.ibraz_tarihi;
      const card = document.createElement("div");
      card.className = "alt-kart";
      const baslik = (state.evraklar.length > 1 ? (idx + 1) + ". " : "") + (isCek ? "Çek Bilgileri" : (state.tur === "bono" ? "Bono Bilgileri" : "Adi Senet Bilgileri"));
      let cekBankaHtml = "";
      if (isCek) {
        cekBankaHtml = '<div class="cek-limit-kutu"><div class="cek-limit-baslik"><strong>Banka Yasal Bedeli &amp; Karşılıksız Kalan Miktar</strong><span class="mini-etiket">' + ((tcmbGuncel && tcmbGuncel.cek_banka_sorumluluk && tcmbGuncel.cek_banka_sorumluluk.yil) || "") + ' TCMB Limiti: ' + trSayi(state.cekBankaLimiti) + ' TL' + (tcmbKontrolEtiketi ? ' · ' + escHtml(tcmbKontrolEtiketi) : "") + '</span></div>' +
          '<div class="secenek-satir">' +
          '<label class="hap ' + (ev.odeme_turu === "hayir" ? "aktif" : "") + '"><input type="radio" name="od_' + ev.id + '" value="hayir" ' + (ev.odeme_turu === "hayir" ? "checked" : "") + '> Hayır (Ödeme yapılmadı)</label>' +
          '<label class="hap ' + (ev.odeme_turu === "yasal" ? "aktif" : "") + '"><input type="radio" name="od_' + ev.id + '" value="yasal" ' + (ev.odeme_turu === "yasal" ? "checked" : "") + '> Evet — Yasal Bedel Alındı (' + trSayi(state.cekBankaLimiti) + ' TL)</label>' +
          '<label class="hap ' + (ev.odeme_turu === "kismi" ? "aktif" : "") + '"><input type="radio" name="od_' + ev.id + '" value="kismi" ' + (ev.odeme_turu === "kismi" ? "checked" : "") + '> Kısmi Ödeme / Farklı Tutar</label></div>' +
          (ev.odeme_turu === "yasal" && !isTL ? '<div class="uyari-kutu sari">Döviz (' + state.para + ') çekte TL limiti otomatik düşülmez; ödenen tutarı ' + state.para + ' cinsinden elle girin.</div>' : "") +
          (ev.odeme_turu !== "hayir" ? '<div class="izgara2" style="margin-top:8px"><div class="alan"><label>Ödenen Tutar (' + state.para + ')</label><input type="text" inputmode="decimal" class="ev-odenen" value="' + escHtml(ev.odeme_tutari) + '" placeholder="Örn: 16350,00"></div><div class="alan"><label>Karşılıksız Kalan Miktar (' + state.para + ')</label><input type="text" inputmode="decimal" class="ev-kalan" value="' + escHtml(ev.karsiliksiz_kalan) + '" placeholder="Otomatik hesaplanır"></div></div>' : "") +
          "</div>";
      }
      const fieldsHtml = isCek
        ? '<div class="alan"><label>İbraz Tarihi *</label><input type="text" inputmode="numeric" class="ev-ibraz" value="' + escHtml(ev.ibraz_tarihi) + '" placeholder="GG/AA/YYYY"></div>' +
          '<div class="alan"><label>Çek Numarası *</label><input type="text" class="ev-cekno" value="' + escHtml(ev.cek_no) + '" placeholder="Örn: 1234567"></div>' +
          '<div class="alan"><label>Seri Kodu *</label><input type="text" class="ev-seri" value="' + escHtml(ev.seri_kodu || "") + '" placeholder="Örn: AB"></div>' +
          '<div class="alan"><label>Düzenleyen Banka *</label><input type="text" class="ev-banka" value="' + escHtml(ev.banka_adi) + '" placeholder="Örn: ZİRAAT BANKASI"></div>' +
          '<div class="alan"><label>Şube *</label><input type="text" class="ev-sube" value="' + escHtml(ev.banka_sube_adi) + '" placeholder="Örn: ALANYA ŞUBESİ"></div>' +
          '<div class="alan"><label>Karşılıksızdır Şerhi Tarihi *</label><input type="text" inputmode="numeric" class="ev-serh" value="' + escHtml(ev.serh_tarihi || ev.ibraz_tarihi || "") + '" placeholder="GG/AA/YYYY"></div>' +
          '<div class="alan"><label>Şerh Türü</label><select class="ev-serh-turu"><option value="">— seçin —</option><option value="karsiliksiz"' + (ev.serh_turu==="karsiliksiz"?" selected":"") + '>Karşılıksız (para yetersizliği)</option><option value="hesap_kapali"' + (ev.serh_turu==="hesap_kapali"?" selected":"") + '>Hesap kapalı</option><option value="imza_farkli"' + (ev.serh_turu==="imza_farkli"?" selected":"") + '>İmza farklı</option><option value="diger"' + (ev.serh_turu==="diger"?" selected":"") + '>Diğer</option></select></div>'
        : '<div class="alan"><label>Vade Tarihi ' + (state.tur === "bono" ? "*" : "") + '</label><input type="text" inputmode="numeric" class="ev-vade" value="' + escHtml(ev.vade) + '" placeholder="GG/AA/YYYY"></div>' +
          '<div class="alan"><label>Tanzim Yeri</label><input type="text" class="ev-yer" value="' + escHtml(ev.tanzim_yeri) + '" placeholder="Örn: ALANYA"></div>';
      const extra137 = isCek ? [["tanzim_yeri","ev-tanzim-yeri137","Tanzim Yeri"],["odeme_yeri","ev-odeme-yeri137","Ödeme Yeri"],["hesap_no","ev-hesap137","Hesap / Koçan No"],["banka_sube_kod","ev-subekod137","Şube Kodu"]].map(function (x) { return '<div class="alan"><label>' + x[2] + '</label><input type="text" class="' + x[1] + '" value="' + escHtml(ev[x[0]] || "") + '"></div>'; }).join("") : "";
      card.innerHTML = '<div class="alt-baslik"><span>' + baslik + "</span>" + (state.evraklar.length > 1 ? '<button type="button" class="btn-mini kirmizi ev-sil">Sil</button>' : "") + "</div>" +
        '<div class="izgara2"><div class="alan"><label>Tutar (' + state.para + ') *</label><input type="text" inputmode="decimal" class="ev-tutar" value="' + escHtml(ev.tutar) + '" placeholder="Örn: 150000,00"></div>' +
        '<div class="alan"><label>' + (isCek ? "Düzenleme (Keşide) Tarihi" : "Tanzim Tarihi") + '</label><input type="text" inputmode="numeric" class="ev-tanzim" value="' + escHtml(ev.tanzim) + '" placeholder="GG/AA/YYYY"></div>' + fieldsHtml + extra137 + "</div>" +
        '<div class="izgara2 ev-ek-bilgi" style="margin-top:6px"><div class="alan"><label>Faiz Oranı (%)</label><input type="text" class="ev-faiz" readonly value="' + escHtml(evFaizGoster()) + '"></div>' +
        (isCek ? '' : '<div class="alan"><label>Kısmi Ödeme</label><input type="text" class="ev-kismi" readonly value="' + escHtml(ev.kismi_odeme || "0") + '"></div>') +
        '<div class="alan"><label>Komisyon (%0,3)</label><input type="text" class="ev-komisyon" readonly value="' + escHtml(evKomisyonGoster(ev)) + '"></div></div>' +
        (ev.tutar_not ? '<div class="uyari-kutu sari ev-tutar-not" style="margin-top:6px">⚠️ ' + escHtml(ev.tutar_not) + ' <button type="button" class="btn-mini ev-tutar-onay">✓ Doğrudur</button></div>' : '') +
        cekBankaHtml;
      const bind = function (sel, key) {
        const el = $(sel, card);
        if (!el) return;
        el.addEventListener("input", function () {
          ev[key] = el.value;
          if (key === "tutar" && isCek && ev.odeme_turu === "yasal" && isTL) {
            const t = parseSayi(ev.tutar);
            if (isFinite(t) && t > 0) {
              const od = Math.min(t, state.cekBankaLimiti);
              ev.odeme_tutari = trSayi(od); ev.karsiliksiz_kalan = trSayi(Math.max(0, round2(t - od)));
              const eo = $(".ev-odenen", card), ek = $(".ev-kalan", card);
              if (eo) eo.value = ev.odeme_tutari; if (ek) ek.value = ev.karsiliksiz_kalan;
            }
          }
          guncelleCanliOzet();
        });
      };
      const onayBtn = $(".ev-tutar-onay", card);
      if (onayBtn) onayBtn.addEventListener("click", function () { ev.tutar_not = ""; renderEvraklar(); });
      bind(".ev-tutar", "tutar"); bind(".ev-tanzim", "tanzim"); bind(".ev-vade", "vade");
      bind(".ev-ibraz", "ibraz_tarihi"); bind(".ev-cekno", "cek_no"); bind(".ev-seri", "seri_kodu"); bind(".ev-serh", "serh_tarihi"); bind(".ev-serh-turu", "serh_turu"); bind(".ev-banka", "banka_adi");
      bind(".ev-sube", "banka_sube_adi"); bind(".ev-yer", "tanzim_yeri");
      if (isCek) {
        bind(".ev-tanzim-yeri137", "tanzim_yeri"); bind(".ev-odeme-yeri137", "odeme_yeri");
        bind(".ev-hesap137", "hesap_no"); bind(".ev-subekod137", "banka_sube_kod");
        const ib137 = $(".ev-ibraz", card), sh137 = $(".ev-serh", card), no137 = $(".ev-cekno", card);
        if (!ev.serh_tarihi && ev.ibraz_tarihi) ev.serh_tarihi = ev.ibraz_tarihi;
        if (sh137 && ev.serh_tarihi && ev.ibraz_tarihi && ev.serh_tarihi !== ev.ibraz_tarihi && ev.serh_elle === undefined) ev.serh_elle = true;
        if (sh137) sh137.addEventListener("input", function () { ev.serh_elle = true; });
        if (ib137) ib137.addEventListener("input", function () { if (!ev.serh_elle) { ev.serh_tarihi = ib137.value; if (sh137) sh137.value = ib137.value; } });
        if (no137) no137.addEventListener("change", function () {
          if (root.UYAP_V137 && !ev.seri_kodu) {
            const x = root.UYAP_V137.seriAyir(ev.cek_no, "");
            if (x.seri_kodu) { ev.cek_no = x.cek_no; ev.seri_kodu = x.seri_kodu; no137.value = x.cek_no; const se = $(".ev-seri", card); if (se) se.value = x.seri_kodu; }
          }
        });
      }
      if (isCek) {
        $$('input[name="od_' + ev.id + '"]', card).forEach(function (rad) {
          rad.addEventListener("change", function () {
            ev.odeme_turu = rad.value;
            const t = parseSayi(ev.tutar);
            if (ev.odeme_turu === "hayir") { ev.odeme_tutari = ""; ev.karsiliksiz_kalan = ""; }
            else if (ev.odeme_turu === "yasal" && isTL) {
              const od = isFinite(t) && t > 0 ? Math.min(t, state.cekBankaLimiti) : state.cekBankaLimiti;
              ev.odeme_tutari = trSayi(od); ev.karsiliksiz_kalan = isFinite(t) && t > 0 ? trSayi(Math.max(0, round2(t - od))) : "";
            }
            renderEvraklar(); guncelleCanliOzet();
          });
        });
        const eo = $(".ev-odenen", card), ek = $(".ev-kalan", card);
        if (eo && ek) {
          eo.addEventListener("input", function () {
            ev.odeme_tutari = eo.value;
            const t = parseSayi(ev.tutar), o = parseSayi(eo.value);
            if (isFinite(t) && isFinite(o)) { ev.karsiliksiz_kalan = trSayi(Math.max(0, round2(t - o))); ek.value = ev.karsiliksiz_kalan; }
            guncelleCanliOzet();
          });
          ek.addEventListener("input", function () {
            ev.karsiliksiz_kalan = ek.value;
            const t = parseSayi(ev.tutar), k = parseSayi(ek.value);
            if (isFinite(t) && isFinite(k)) { ev.odeme_tutari = trSayi(Math.max(0, round2(t - k))); eo.value = ev.odeme_tutari; }
            guncelleCanliOzet();
          });
        }
      }
      const silBtn = $(".ev-sil", card);
      if (silBtn) silBtn.addEventListener("click", function () { state.evraklar = state.evraklar.filter(function (x) { return x.id !== ev.id; }); renderEvraklar(); guncelleCanliOzet(); });
      wrap.appendChild(card);
    });
  }

  // ==================== Mobil v18: PTT UETS Adresi ====================
  function uetsAyirNesne(o) {
    if (!o || !root.UYAP_UETS) return o;
    const p = root.UYAP_UETS.ayir(o.adres, o.uets);
    o.adres = p.adres; o.uets = p.uets;
    return o;
  }
  function uetsAlacakliKutuDoldur(kaynak) {
    const u = $("#al_uets"), a = $("#al_adres");
    if (!u || !a || !root.UYAP_UETS) return;
    const kod = kaynak ? root.UYAP_UETS.kodBul(typeof kaynak === "object" ? kaynak.deger : kaynak) : "";
    const p = root.UYAP_UETS.ayir(a.value, kod || u.value);
    a.value = p.adres; if (p.uets) u.value = p.uets;
  }
  document.addEventListener("change", function (ev) {
    const el = ev.target; if (!el || !root.UYAP_UETS) return;
    if ((el.id === "al_adres" || (el.classList && el.classList.contains("br-adres"))) && /\d{5}\s*-\s*\d{5}\s*-\s*\d{5}/.test(el.value)) {
      const kart = el.closest(".alt-kart");
      const u = el.id === "al_adres" ? $("#al_uets") : (kart ? kart.querySelector(".br-uets") : null);
      const p = root.UYAP_UETS.ayir(el.value, u ? u.value : "");
      el.value = p.adres;
      if (u && p.uets) { u.value = p.uets; u.dispatchEvent(new Event("input", { bubbles: true })); }
    }
  });

  function renderBorclular() {
    const wrap = $("#borcluListesi");
    wrap.innerHTML = "";
    state.borclular.forEach(uetsAyirNesne);
    const cirantaVar = state.borclular.some(function (b) { return b.borclu_rolu === "ciranta"; });
    $("#cirantaTazminatUyari").style.display = (state.tur === "cek" && cirantaVar) ? "block" : "none";
    state.borclular.forEach(function (b, idx) {
      const card = document.createElement("div");
      card.className = "alt-kart";
      const isKurum = b.tip === "kurum";
      card.innerHTML = '<div class="alt-baslik"><span>Borçlu ' + (idx + 1) + " (" + (b.borclu_rolu === "ciranta" ? "Ciranta" : "Keşideci / Düzenleyen") + ")</span>" +
        (state.borclular.length > 1 ? '<button type="button" class="btn-mini kirmizi br-sil">Sil</button>' : "") + "</div>" +
        '<div class="izgara2"><div class="alan"><label>Borçlu Türü</label><select class="br-tip"><option value="kisi" ' + (!isKurum ? "selected" : "") + '>Gerçek Kişi (TC)</option><option value="kurum" ' + (isKurum ? "selected" : "") + '>Şirket / Kurum (VKN + MERSİS)</option></select></div>' +
        '<div class="alan"><label>Borçlu Sıfatı</label><select class="br-rol"><option value="kesideci" ' + (b.borclu_rolu !== "ciranta" ? "selected" : "") + '>Keşideci / Asıl Borçlu</option><option value="ciranta" ' + (b.borclu_rolu === "ciranta" ? "selected" : "") + '>Ciranta (Lehdar / Diğer)</option></select></div></div>' +
        '<div class="alan" style="margin-top:8px"><label>' + (isKurum ? "Tam MERSİS Ünvanı *" : "Ad Soyad *") + '</label><div class="satir-btn"><input type="text" class="br-ad" value="' + escHtml(b.ad) + '" placeholder="' + (isKurum ? "ÖRN: X İNŞAAT TİCARET LİMİTED ŞİRKETİ" : "Ad Soyad") + '">' + (isKurum ? '<button type="button" class="btn-mini br-acilim">Tam Açılım</button>' : "") + "</div></div>" +
        '<div class="izgara2" style="margin-top:8px"><div class="alan"><label>' + (isKurum ? "VKN (10 Hane) *" : "TC Kimlik (11 Hane) *") + '</label><input type="text" inputmode="numeric" class="br-kimlik" value="' + escHtml(b.kimlik) + '" maxlength="' + (isKurum ? 10 : 11) + '"></div>' +
        (isKurum ? '<div class="alan"><label>MERSİS No (16 Hane)</label><input type="text" inputmode="numeric" class="br-mersis" value="' + escHtml(b.mersis) + '" maxlength="16"></div><div class="alan"><label>Vergi Dairesi</label><input type="text" class="br-vd" value="' + escHtml(b.vergi_dairesi) + '"></div>' : "") +
        '<div class="alan"><label>İl</label><input type="text" class="br-il" value="' + escHtml(b.il) + '" placeholder="Örn: ANTALYA"></div><div class="alan"><label>İlçe</label><input type="text" class="br-ilce" value="' + escHtml(b.ilce) + '" placeholder="Örn: ALANYA"></div></div>' +
        '<div class="alan" style="margin-top:8px"><label>Adres</label><input type="text" class="br-adres" value="' + escHtml(b.adres) + '" placeholder="Mahalle, Cadde, No..."></div>' +
        '<div class="alan" style="margin-top:8px"><label>PTT UETS Adresi</label><input type="text" class="br-uets" maxlength="25" value="' + escHtml(b.uets || "") + '" placeholder="Örn: 25999-92965-34901"></div>';
      $(".br-tip", card).addEventListener("change", function (e) { b.tip = e.target.value; renderBorclular(); });
      $(".br-rol", card).addEventListener("change", function (e) { b.borclu_rolu = e.target.value; renderBorclular(); guncelleCanliOzet(); });
      const bindB = function (sel, k) { const el = $(sel, card); if (el) el.addEventListener("input", function () { b[k] = el.value; }); };
      bindB(".br-ad", "ad"); bindB(".br-kimlik", "kimlik"); bindB(".br-mersis", "mersis"); bindB(".br-vd", "vergi_dairesi"); bindB(".br-il", "il"); bindB(".br-ilce", "ilce"); bindB(".br-adres", "adres"); bindB(".br-uets", "uets");
      const acBtn = $(".br-acilim", card);
      if (acBtn) acBtn.addEventListener("click", function () { b.ad = mersisTamAcilim(b.ad); $(".br-ad", card).value = b.ad; });
      const silBtn = $(".br-sil", card);
      if (silBtn) silBtn.addEventListener("click", function () { state.borclular = state.borclular.filter(function (x) { return x.id !== b.id; }); renderBorclular(); guncelleCanliOzet(); });
      wrap.appendChild(card);
    });
  }

  function guncelleCanliOzet() {
    const takip = tarihNormalize($("#takipTarihi").value) || bugunStr();
    const fv = varsayilanFaiz(state.tur, state.para, takip);
    if (!$("#faizOrani").dataset.manuel) $("#faizOrani").value = fv.oran.toFixed(2);
    $("#faizBilgi").textContent = fv.kaynak;
    $("#kurAlani").style.display = state.para === "TL" ? "none" : "block";
    const faizOrani = parseSayi($("#faizOrani").value) || fv.oran;
    let tAsil = 0, tFaiz = 0, tTaz = 0, tKom = 0;
    state.evraklar.forEach(function (ev) {
      const tutar = parseSayi(ev.tutar);
      if (!isFinite(tutar) || tutar <= 0) return;
      let odeme = 0;
      if (state.tur === "cek" && ev.odeme_turu !== "hayir") {
        const kalan = parseSayi(ev.karsiliksiz_kalan), od = parseSayi(ev.odeme_tutari);
        if (isFinite(kalan) && kalan > 0 && kalan <= tutar) odeme = round2(tutar - kalan);
        else if (isFinite(od) && od > 0 && od < tutar) odeme = round2(od);
      }
      const asil = round2(Math.max(0, tutar - odeme));
      tAsil += asil;
      if (state.tur === "cek") {
        const ibraz = mfEvrakBas(ev, state.tur, tarihNormalize(ev.ibraz_tarihi || ev.tanzim)); // v25
        tFaiz += ibraz ? mobilDonemselFaiz(asil, state.tur, state.para, ibraz, takip, faizOrani, ev).faiz : 0;
        tTaz += round2(asil * VARSAYILAN_CEK_TAZMINATI_ORANI);
        tKom += round2(asil * VARSAYILAN_KOMISYON_ORANI);
      } else {
        const vade = tarihNormalize(ev.vade);
        const vb = state.tur === "bono" ? mfEvrakBas(ev, state.tur, vade ? addDays(vade, 1) : "") : takip;
        tFaiz += vb ? mobilDonemselFaiz(asil, state.tur, state.para, vb, takip, faizOrani, ev).faiz : 0;
        if (state.tur === "bono") tKom += round2(asil * VARSAYILAN_KOMISYON_ORANI);
      }
    });
    const toplam = round2(tAsil + tFaiz + tTaz + tKom), p = state.para;
    let html = '<div class="ozet-satir"><span>Asıl Alacak</span><strong>' + trSayi(tAsil) + " " + p + "</strong></div>" +
      '<div class="ozet-satir"><span>İşlemiş Faiz</span><strong>' + trSayi(tFaiz) + " " + p + "</strong></div>";
    if (state.tur === "cek") html += '<div class="ozet-satir"><span>%10 Çek Tazminatı (Keşideci)</span><strong>' + trSayi(tTaz) + " " + p + "</strong></div>";
    if (state.tur !== "adi") html += '<div class="ozet-satir"><span>%0,3 Komisyon</span><strong>' + trSayi(tKom) + " " + p + "</strong></div>";
    html += '<div class="ozet-satir toplam"><span>Toplam Talep</span><strong>' + trSayi(toplam) + " " + p + "</strong></div>";
    if (p !== "TL") {
      const kur = parseSayi($("#dovizKuru").value);
      if (isFinite(kur) && kur > 0) html += '<div class="ozet-satir"><span>Harca Esas Değer (TL)</span><strong>' + trSayi(round2(toplam * kur)) + " TL</strong></div>";
    }
    $("#canliOzet").innerHTML = html;
  }

  function formuTopla() {
    const faizOrani = parseSayi($("#faizOrani").value);
    return {
      vekil: etkinAlacakliVekili(), tur: state.tur, para: state.para,
      takip_tarihi: $("#takipTarihi").value, kur: $("#dovizKuru").value,
      alacakli: {
        tip: $("#al_tip").value, ad: $("#al_ad").value, kimlik: $("#al_kimlik").value,
        mersis: $("#al_mersis").value, vergi_dairesi: $("#al_vd").value,
        adres: $("#al_adres").value, uets: ($("#al_uets") || {}).value || "", il: $("#al_il").value, ilce: $("#al_ilce").value, iban: $("#al_iban").value
      },
      borclular: state.borclular,
      evraklar: state.evraklar.map(function (ev) { return Object.assign({}, ev, { faiz_orani: faizOrani }); })
    };
  }

  function dosyaBase64(blob) {
    return new Promise(function (res, rej) {
      const fr = new FileReader();
      fr.onload = function () { res(String(fr.result).split(",")[1]); };
      fr.onerror = rej;
      fr.readAsDataURL(blob);
    });
  }

  // 4 GB RAM'li telefonlar için: 13 MP kamera fotoğrafını Gemini'ye göndermeden önce
  // en uzun kenarı 1600 px olacak şekilde küçültüp JPEG (0.82) olarak yeniden kodlar.
  // PDF dosyalarına dokunulmaz. Nesne URL'leri bellek için hemen serbest bırakılır.
  const OCR_MAX_KENAR = 1600, OCR_JPEG_KALITE = 0.82;
  async function gorselKucult(file) {
    const tur = String(file.type || "");
    if (!/^image\//i.test(tur)) return { b64: await dosyaBase64(file), mime: tur || "application/pdf", kucultuldu: false };
    let url = null, bmp = null, kaynak = null;
    try {
      url = URL.createObjectURL(file);
      if (typeof createImageBitmap === "function") {
        try { bmp = await createImageBitmap(file, { imageOrientation: "from-image" }); } catch (e) { bmp = null; }
      }
      if (bmp) kaynak = bmp;
      else {
        kaynak = await new Promise(function (res, rej) {
          const im = new Image();
          im.onload = function () { res(im); };
          im.onerror = function () { rej(new Error("Görüntü açılamadı")); };
          im.src = url;
        });
      }
      const w0 = kaynak.width || kaynak.naturalWidth, h0 = kaynak.height || kaynak.naturalHeight;
      if (!w0 || !h0) throw new Error("Görüntü boyutu okunamadı");
      const oran = Math.min(1, OCR_MAX_KENAR / Math.max(w0, h0));
      const w = Math.max(1, Math.round(w0 * oran)), h = Math.max(1, Math.round(h0 * oran));
      const cv = document.createElement("canvas");
      cv.width = w; cv.height = h;
      const ctx = cv.getContext("2d");
      ctx.fillStyle = "#ffffff"; ctx.fillRect(0, 0, w, h);
      ctx.drawImage(kaynak, 0, 0, w, h);
      const blob = await new Promise(function (res) { cv.toBlob(res, "image/jpeg", OCR_JPEG_KALITE); });
      cv.width = 0; cv.height = 0;
      if (!blob) throw new Error("JPEG dönüşümü başarısız");
      return { b64: await dosyaBase64(blob), mime: "image/jpeg", kucultuldu: true, genislik: w, yukseklik: h };
    } catch (e) {
      return { b64: await dosyaBase64(file), mime: tur || "image/jpeg", kucultuldu: false };
    } finally {
      if (bmp && bmp.close) { try { bmp.close(); } catch (e) {} }
      if (kaynak && kaynak.tagName === "IMG") kaynak.src = "";
      if (url) URL.revokeObjectURL(url);
    }
  }


  const belgeKuyruk = [];
  const vekKuyruk = [];
  let sonVekaletnameMuvekkil = null;

  function dosyaBoyutYaz(b) {
    if (!b || b < 1024) return (b || 0) + " B";
    if (b < 1024 * 1024) return (b / 1024).toFixed(0) + " KB";
    return (b / (1024 * 1024)).toFixed(1) + " MB";
  }

  function pdfDosyaMi(f) {
    return !!(f && (f.type === "application/pdf" || /.pdf$/i.test(f.name || "")));
  }

  function dosyaBase64Raw(file) {
    return new Promise(function (resolve, reject) {
      const fr = new FileReader();
      fr.onload = function () { resolve(String(fr.result || "").split(",")[1] || ""); };
      fr.onerror = reject;
      fr.readAsDataURL(file);
    });
  }

  async function dosyalarGeminiParcalari(files) {
    const liste = Array.isArray(files) ? files : (files ? [files] : []);
    const parcalar = [];
    for (let i = 0; i < liste.length; i++) {
      const f = liste[i];
      if (!f) continue;
      if (pdfDosyaMi(f)) {
        const b64 = await dosyaBase64Raw(f);
        parcalar.push({ inline_data: { mime_type: "application/pdf", data: b64 } });
      } else {
        const hazir = await gorselKucult(f);
        parcalar.push({ inline_data: { mime_type: hazir.mime, data: hazir.b64 } });
      }
    }
    return parcalar;
  }

  function kuyrukCiz(kuyruk, wrapSel, listeSel, sayiSel, btnSel, baslikOn, btnOn) {
    const wrap = $(wrapSel), liste = $(listeSel), sayi = $(sayiSel), btn = $(btnSel);
    if (!wrap || !liste) return;
    if (!kuyruk.length) { wrap.style.display = "none"; liste.innerHTML = ""; return; }
    wrap.style.display = "block";
    if (sayi) sayi.textContent = baslikOn + " (" + kuyruk.length + ")";
    if (btn) btn.textContent = btnOn + " (" + kuyruk.length + " dosya)";
    liste.innerHTML = "";
    kuyruk.forEach(function (oge, idx) {
      const kart = document.createElement("div");
      kart.className = "kuyruk-oge";
      if (oge.pdf) {
        kart.innerHTML = '<div class="kuyruk-pdf">PDF</div>';
      } else {
        const img = document.createElement("img");
        img.className = "kuyruk-oniz";
        img.src = oge.url || "";
        img.alt = oge.file.name || "Fotoğraf";
        kart.appendChild(img);
      }
      const meta = document.createElement("div");
      meta.className = "kuyruk-meta";
      meta.innerHTML = '<div class="kuyruk-ad">' + xmlEsc(oge.file.name || ("Belge " + (idx + 1))) + '</div><div class="kuyruk-boyut">' + dosyaBoyutYaz(oge.file.size) + '</div>';
      kart.appendChild(meta);
      const sil = document.createElement("button");
      sil.type = "button";
      sil.className = "kuyruk-sil";
      sil.title = "Kaldır";
      sil.textContent = "✕";
      sil.addEventListener("click", function () {
        if (oge.url) { try { URL.revokeObjectURL(oge.url); } catch (e) {} }
        kuyruk.splice(idx, 1);
        kuyrukCiz(kuyruk, wrapSel, listeSel, sayiSel, btnSel, baslikOn, btnOn);
      });
      kart.appendChild(sil);
      liste.appendChild(kart);
    });
  }

  const BOS_DOSYA_MESAJ_MOBIL = "Seçilen dosya 0 bayt (boş). Dosya indirme yarıda kesilmiş veya bozuk olabilir; PDF'yi yeniden indirip deneyin.";
  async function dosyalariBellegeAlMobil(fileList) {
    const out = [];
    for (const f of Array.from(fileList || [])) {
      if (!f) continue;
      let buf;
      try { buf = await f.arrayBuffer(); } catch (e) { buf = new ArrayBuffer(0); }
      out.push(new File([buf], f.name || "belge", { type: f.type || "", lastModified: f.lastModified || Date.now() }));
    }
    const bos = out.filter(function (f) { return !f.size; });
    if (bos.length) alert(BOS_DOSYA_MESAJ_MOBIL + (bos[0].name ? "\n(" + bos[0].name + ")" : ""));
    return out.filter(function (f) { return f.size > 0; });
  }
  function kuyrugaEkle(kuyruk, fileList, redrawFn) {
    if (!fileList || !fileList.length) return;
    for (let i = 0; i < fileList.length; i++) {
      const f = fileList[i];
      if (!f) continue;
      if (kuyruk.length >= 25) { alert("Listeye en fazla 25 dosya/sayfa eklenebilir."); break; }
      const pdf = pdfDosyaMi(f);
      let url = "";
      if (!pdf) { try { url = URL.createObjectURL(f); } catch (e) {} }
      kuyruk.push({ file: f, pdf: pdf, url: url });
    }
    redrawFn();
  }

  function kuyrukTemizle(kuyruk, redrawFn) {
    kuyruk.forEach(function (o) { if (o.url) { try { URL.revokeObjectURL(o.url); } catch (e) {} } });
    kuyruk.length = 0;
    redrawFn();
  }

  function belgeKuyrukCiz() {
    kuyrukCiz(belgeKuyruk, "#belgeKuyrukWrap", "#belgeKuyrukListe", "#belgeKuyrukSayi", "#belgeKuyrukOkuBtn", "Eklenen Belgeler", "🔍 Eklenen Belgeleri Oku");
  }
  function vekKuyrukCiz() {
    kuyrukCiz(vekKuyruk, "#vekKuyrukWrap", "#vekKuyrukListe", "#vekKuyrukSayi", "#vekKuyrukOkuBtn", "Eklenen Vekaletname", "📜 Vekaletnameden Müvekkil Bilgilerini Oku");
  }

  function muvekkilAlanlaraUygula(m, sadeceBossa) {
    if (!m) return;
    const doluAd = ($("#al_ad").value || "").trim();
    const doluKim = ($("#al_kimlik").value || "").trim();
    if (sadeceBossa && (doluAd || doluKim)) return;
    if (m.tip === "kisi" || m.tip === "kurum") {
      $("#al_tip").value = m.tip;
      $("#al_tip").dispatchEvent(new Event("change"));
    }
    if (m.ad) $("#al_ad").value = m.ad;
    if (m.kimlik) $("#al_kimlik").value = m.kimlik;
    if (m.mersis) $("#al_mersis").value = m.mersis;
    if (m.adres) $("#al_adres").value = m.adres;
    uetsAlacakliKutuDoldur(m.uets);
    if (m.il) $("#al_il").value = m.il;
    if (m.ilce) $("#al_ilce").value = m.ilce;
    guncelleCanliOzet();
  }

  async function vekaletnameBelgeOku(files) {
    const durumEl = $("#vekDurum");
    const rozet = $("#vekaletRozet");
    const key = (localStorage.getItem(LS_GEMINI) || "").trim();
    if (!key) {
      durumEl.innerHTML = '<div class="uyari-kutu sari">Vekaletname okumak için <strong>Ayarlar / Vekil</strong> bölümünden ücretsiz Google Gemini API anahtarınızı ekleyin.</div>';
      return;
    }
    if (!files || !files.length) return;
    durumEl.innerHTML = '<div class="uyari-kutu bilgi">Vekaletname okunuyor (' + files.length + ' dosya · doğrudan cihazınızdan Gemini API)...</div>';
    try {
      const parcalar = await dosyalarGeminiParcalari(files);
      const prompt = 'Sen bir Türk noter vekaletnamesi okuma asistanısın. Ekteki tüm sayfalar/görüntüler aynı vekaletnameye aittir. GÖREV: YALNIZCA VEKİL EDEN (müvekkil / alacaklı) bilgilerini çıkar. ASLA avukat (vekil), noter, noter çalışanı veya tanık bilgilerini alma. ASLA tahmin yapma, eksik veya silik TC/VKN/adres üretme; emin olmadığın alanları null bırak ve "okunamayan_alanlar" dizisine yaz. Şirket ise tip "kurum", kimlik 10 haneli VKN (temsilcinin şahsi TC sini şirketin VKN si yazma!). Gerçek kişi ise tip "kisi", kimlik 11 haneli TC. Yalnızca şu JSON şemasında yanıt ver: {"tip":"kisi|kurum","ad":null,"kimlik":null,"mersis":null,"adres":null,"uets":null,"il":null,"ilce":null,"noter_ozet":null,"okunamayan_alanlar":[]}. PTT UETS: vekil edenin 15 haneli UETS adresi (XXXXX-XXXXX-XXXXX) yazıyorsa uets alanına yaz, adres alanına yazma.';
      const modelleri = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest", "gemini-3-flash-preview"];
      let parsed = null, sonHata = "";
      for (let i = 0; i < modelleri.length; i++) {
        const m = modelleri[i];
        const r = await fetch("https://generativelanguage.googleapis.com/v1beta/models/" + m + ":generateContent?key=" + encodeURIComponent(key), {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ contents: [{ role: "user", parts: [{ text: prompt }].concat(parcalar) }], generationConfig: { temperature: 0, responseMimeType: "application/json" } })
        });
        if (r.ok) {
          const j = await r.json();
          const txt = (j.candidates && j.candidates[0] && j.candidates[0].content.parts.map(function (p) { return p.text || ""; }).join("")) || "";
          parsed = JSON.parse(txt.replace(/^\s*```(?:json)?\s*|\s*```\s*$/g, "").trim());
          break;
        }
        sonHata = m + " HTTP " + r.status;
      }
      if (!parsed) throw new Error(sonHata || "Gemini yanıt vermedi");
      const okunamayan = Array.isArray(parsed.okunamayan_alanlar) ? parsed.okunamayan_alanlar.slice() : [];
      let kimlik = String(parsed.kimlik || "").replace(/\D/g, "");
      if (parsed.tip === "kurum") {
        if (kimlik && kimlik.length !== 10) { kimlik = ""; if (okunamayan.indexOf("kimlik (VKN)") < 0) okunamayan.push("kimlik (VKN)"); }
      } else {
        if (kimlik && !tcGecerli(kimlik)) { kimlik = ""; if (okunamayan.indexOf("kimlik (TC)") < 0) okunamayan.push("kimlik (TC)"); }
      }
      const muv = {
        tip: parsed.tip === "kurum" ? "kurum" : "kisi",
        ad: (parsed.ad || "").trim(),
        kimlik: kimlik,
        mersis: String(parsed.mersis || "").replace(/\D/g, "").slice(0, 16),
        adres: (parsed.adres || "").trim(),
        il: (parsed.il || "").trim().toLocaleUpperCase("tr-TR"),
        ilce: (parsed.ilce || "").trim().toLocaleUpperCase("tr-TR"),
        noter_ozet: (parsed.noter_ozet || "").trim()
      };
      if (!muv.ad && okunamayan.indexOf("ad") < 0) okunamayan.push("ad");
      if (!muv.kimlik && okunamayan.indexOf("kimlik") < 0 && okunamayan.indexOf("kimlik (TC)") < 0 && okunamayan.indexOf("kimlik (VKN)") < 0) okunamayan.push("kimlik");
      if (!muv.adres && okunamayan.indexOf("adres") < 0) okunamayan.push("adres");
      sonVekaletnameMuvekkil = muv;
      muvekkilAlanlaraUygula(muv, false);
      if (rozet) { rozet.textContent = "✓ Müvekkil Dolduruldu"; rozet.classList.add("ok"); }
      let html = '<div class="uyari-kutu ok"><strong>✅ Müvekkil (Alacaklı) bilgileri dolduruldu:</strong> '
        + xmlEsc(muv.ad || "—") + (muv.kimlik ? " · " + xmlEsc(muv.kimlik) : "")
        + (muv.noter_ozet ? '<div class="kucuk" style="margin-top:4px;color:#1f5e3b">📜 ' + xmlEsc(muv.noter_ozet) + '</div>' : "")
        + '</div>';
      if (okunamayan.length) {
        html += '<div class="uyari-kutu sari"><strong>⚠️ Okunamadı — elle doldurun:</strong> ' + xmlEsc(okunamayan.join(", ")) + '</div>';
      }
      durumEl.innerHTML = html;
    } catch (e) {
      durumEl.innerHTML = '<div class="uyari-kutu kirmizi">Vekaletname okunamadı: ' + xmlEsc(e.message || String(e)) + '</div>';
    }
  }

  async function geminiBelgeOku(files) {
    const liste = Array.isArray(files) ? files : (files ? [files] : []);
    if (!liste.length) return;
    const key = (localStorage.getItem(LS_GEMINI) || "").trim();
    const durumEl = $("#ocrDurum");
    const yz137 = localStorage.getItem("uyap_yapay_zekasiz") === "1";
    let yerel137 = null, yerelMetin137 = "";
    if (root.UYAP_V137 && root.UYAP_V137.dosyalardanOku) {
      try {
        const ys = [];
        for (const f of liste) {
          let tx = "";
          if (/\.pdf$/i.test(f.name || "") || f.type === "application/pdf") {
            if (root.UYAP_V130 && root.UYAP_V130.pdfDosyaMetni) tx = await root.UYAP_V130.pdfDosyaMetni(f);
          } else if (/\.txt$/i.test(f.name || "") || f.type === "text/plain") tx = await f.text();
          yerelMetin137 += (tx ? tx + "\n" : "");
          const y = root.UYAP_V137.cekMetinCikar(tx);
          if (y.tur === "cek") ys.push(y);
        }
        if (ys.length && liste.length === 1) yerel137 = ys[0];
        else if (ys.length && ys.length === liste.length) { yerel137 = Object.assign({}, ys[0]); yerel137._liste = ys; }
      } catch (e137) { console.warn("Yerel çek okuma", e137); }
    }
    const tam137 = !!(yerel137 && root.UYAP_V137.tamMi(yerel137));
    const sadeceYerel137 = !!yerel137 && (tam137 || yz137 || !key);
    if (!key && !sadeceYerel137 && !yz137) {
      durumEl.innerHTML = '<div class="uyari-kutu sari">Otomatik okuma için Ayarlar düğmesinden kendi ücretsiz Google Gemini API anahtarınızı ekleyin (yalnızca cihazınızda saklanır). Anahtar olmadan tüm alanları çevrimdışı elle doldurabilirsiniz.</div>';
      return;
    }
    if (yz137 && !sadeceYerel137) {
      durumEl.innerHTML = '<div class="uyari-kutu sari">Yapay Zekâsız Mod açık. Belgede yerel olarak okunabilen yeterli bilgi bulunamadı; alanları elle doldurabilirsiniz.</div>';
      return;
    }
    durumEl.innerHTML = '<div class="uyari-kutu bilgi">Belgeler okunuyor (' + liste.length + ' dosya)</div>';
    try {
      let parcalar = [], parsed = null, sonHata = "";
      const modelleri = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest", "gemini-3-flash-preview"];
      if (sadeceYerel137) parsed = Object.assign({}, yerel137);
      else {
      parcalar = await dosyalarGeminiParcalari(liste);
      const prompt = 'Çek ise ayrıca seri_kodu, çek numarası, ibraz tarihi, karşılıksızdır şerhi tarihi (serh_tarihi), şerh türü (karsiliksiz, hesap_kapali, imza_farkli, diger), kısmi ödenen tutar, banka, şube, hesap no, tanzim yeri ve ödeme yeri alanlarını da döndür. ' + 'Sen bir Türk icra hukuku belge okuma asistanısın. Ekteki tüm görüntü/PDF sayfalarını birlikte oku (bono ön-arka, çek, protesto, ek belge olabilir). ASLA tahmin yapma, okunamayan alanları boş string bırak. Yalnızca şu JSON şemasında yanıt ver: {"tur":"bono|cek|vekaletname","para":"TL|EUR|USD|GBP|CHF","tutar":"","seri_kodu":"","serh_tarihi":"GG/AA/YYYY","serh_turu":"karsiliksiz|hesap_kapali|imza_farkli|diger","odeme_yeri":"","kismi_odenen":"","tanzim":"GG/AA/YYYY","vade":"GG/AA/YYYY","ibraz_tarihi":"GG/AA/YYYY","cek_no":"","banka_adi":"","banka_sube_adi":"","tanzim_yeri":"","alacakli":{"tip":"kisi|kurum","ad":"","kimlik":"","mersis":"","adres":"","uets":"","il":"","ilce":""},"borclu":{"tip":"kisi|kurum","ad":"","kimlik":"","mersis":"","adres":"","uets":"","il":"","ilce":""}}. PTT UETS: tarafların 15 haneli UETS adresi (XXXXX-XXXXX-XXXXX; köşeli parantez içinde veya UETS: / PTT UETS: yanında) yazıyorsa ilgili uets alanına yaz, adres alanına yazma.' + ((root.UYAP_COKLU_EVRAK && root.UYAP_COKLU_EVRAK.KURAL) || '');
      for (let i = 0; i < modelleri.length; i++) {
        const m = modelleri[i];
        const r = await fetch("https://generativelanguage.googleapis.com/v1beta/models/" + m + ":generateContent?key=" + encodeURIComponent(key), {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ contents: [{ role: "user", parts: [{ text: prompt }].concat(parcalar) }], generationConfig: { temperature: 0, responseMimeType: "application/json" } })
        });
        if (r.ok) {
          const j = await r.json();
          const txt = (j.candidates && j.candidates[0] && j.candidates[0].content.parts.map(function (p) { return p.text || ""; }).join("")) || "";
          parsed = JSON.parse(txt.replace(/^```json|```$/g, "").trim());
          break;
        }
        sonHata = m + " HTTP " + r.status;
      }
      if (!parsed && yerel137) parsed = Object.assign({}, yerel137);
      if (!parsed) throw new Error(sonHata || "Yanıt alınamadı");
      }
      if (yerel137 && parsed.tur !== "bono") {
        parsed.tur = "cek";
        Object.keys(yerel137).forEach(function (k) {
          if (k === "_liste" || k === "alacakli" || k === "borclu" || k === "kismi_odenen") return;
          if (yerel137[k] && (!parsed[k] || k === "cek_no" || k === "seri_kodu")) {
            // Otomatik yerel değer açıkça ayrıldığında önceliklidir.
            parsed[k] = yerel137[k];
          }
        });
      }
      if (parsed.tur === "bono" || parsed.tur === "cek") {
        state.tur = parsed.tur;
        $$(".sekme-btn").forEach(function (b) { b.classList.toggle("aktif", b.dataset.tur === state.tur); });
      }
      if (parsed.para && PARA_BIRIMLERI[parsed.para]) { state.para = parsed.para; $("#paraBirimi").value = state.para; }
      let cokluSonuc = null;
      if (yerel137 && yerel137._liste && yerel137._liste.length > 1) {
        cokluSonuc = { liste: yerel137._liste.map(function (x) { return Object.assign({}, x); }), rozet: yerel137._liste.length + " çek" };
      } else if (root.UYAP_COKLU_EVRAK && !sadeceYerel137 && !yz137) {
        try { cokluSonuc = await root.UYAP_COKLU_EVRAK.tamamla(liste, parsed, key, modelleri); } catch (eCoklu) { cokluSonuc = null; }
      }
      // v24: TTK m. 676 — yazıyla tutar rakamdan farklıysa YAZI esas alınır (deterministik güvenlik ağı)
      try {
        if (root.UYAP_COKLU_EVRAK && root.UYAP_COKLU_EVRAK.ttk676Uygula) {
          root.UYAP_COKLU_EVRAK.ttk676Uygula(parsed);
          if (cokluSonuc && cokluSonuc.liste) root.UYAP_COKLU_EVRAK.ttk676Liste(cokluSonuc.liste);
        }
      } catch (eTtk) { }
      const tutarBicim = function (v) { const n = parseSayi(v); return (isFinite(n) && n > 0 && /^\d+(\.\d+)?$/.test(String(v).trim())) ? trSayi(n) : v; };
      if (cokluSonuc && cokluSonuc.liste && cokluSonuc.liste.length) {
        const ilkC = cokluSonuc.liste[0];
        ["tutar","tanzim","vade","ibraz_tarihi","cek_no","seri_kodu","serh_tarihi","serh_turu","banka_adi","banka_sube_adi","banka_sube_kod","hesap_no","odeme_yeri","tanzim_yeri"].forEach(function (k) { const v = root.UYAP_COKLU_EVRAK.duz(ilkC[k]); if (v) parsed[k] = v; });
        if (!parsed.tur && root.UYAP_COKLU_EVRAK.duz(ilkC.tur)) parsed.tur = root.UYAP_COKLU_EVRAK.duz(ilkC.tur);
        if ((parsed.tur === "bono" || parsed.tur === "cek") && state.tur !== parsed.tur) {
          state.tur = parsed.tur;
          $$(".sekme-btn").forEach(function (b) { b.classList.toggle("aktif", b.dataset.tur === state.tur); });
        }
      }
      const ev0 = state.evraklar[0];
      ["tutar","tanzim","vade","ibraz_tarihi","cek_no","seri_kodu","serh_tarihi","serh_turu","banka_adi","banka_sube_adi","banka_sube_kod","hesap_no","odeme_yeri","tanzim_yeri"].forEach(function (k) { if (parsed[k]) ev0[k] = typeof parsed[k] === "object" ? (parsed[k].deger || "") : parsed[k]; });
      if (state.tur === "cek") {
        delete ev0.serh_elle;
        if (parsed.serh_tarihi && parsed.ibraz_tarihi && parsed.serh_tarihi !== parsed.ibraz_tarihi) ev0.serh_elle = true;
        if (!parsed.serh_tarihi && parsed.ibraz_tarihi) ev0.serh_tarihi = parsed.ibraz_tarihi;
        const kismi = (yerel137 && yerel137.kismi_odenen) || parsed.kismi_odenen;
        if (kismi) { ev0.odeme_turu = "kismi"; ev0.odeme_tutari = tutarBicim(kismi); ev0.karsiliksiz_kalan = ""; }
        if (yerel137) {
          ["alacakli","borclu"].forEach(function (kk) {
            if (yerel137[kk]) {
              parsed[kk] = parsed[kk] || {};
              Object.keys(yerel137[kk]).forEach(function (f) { if (!parsed[kk][f]) parsed[kk][f] = yerel137[kk][f]; });
            }
          });
        }
      }
      ev0.tutar = tutarBicim(ev0.tutar);
      ev0.tutar_not = (cokluSonuc && cokluSonuc.liste && cokluSonuc.liste[0] && cokluSonuc.liste[0].tutar_not) || parsed.tutar_not || "";
      if (cokluSonuc && cokluSonuc.liste && cokluSonuc.liste.length > 1) {
        const yeniListe = [ev0];
        for (let ci = 1; ci < cokluSonuc.liste.length; ci++) {
          const c = cokluSonuc.liste[ci] || {};
          const ev = yeniEvrak();
          ["tutar","tanzim","vade","ibraz_tarihi","cek_no","seri_kodu","serh_tarihi","serh_turu","banka_adi","banka_sube_adi","banka_sube_kod","hesap_no","odeme_yeri","tanzim_yeri"].forEach(function (k) { const v = root.UYAP_COKLU_EVRAK.duz(c[k]); if (v) ev[k] = v; });
          ev.tutar = tutarBicim(ev.tutar);
          ev.tutar_not = c.tutar_not || "";
          if (!ev.vade && ev.ibraz_tarihi && state.tur !== "cek") ev.vade = ev.ibraz_tarihi;
          yeniListe.push(ev);
        }
        state.evraklar = yeniListe;
      }
      if (parsed.alacakli && parsed.alacakli.ad) {
        $("#al_tip").value = parsed.alacakli.tip === "kurum" ? "kurum" : "kisi";
        $("#al_tip").dispatchEvent(new Event("change"));
        $("#al_ad").value = parsed.alacakli.ad || ""; $("#al_kimlik").value = parsed.alacakli.kimlik || "";
        $("#al_mersis").value = parsed.alacakli.mersis || ""; $("#al_adres").value = parsed.alacakli.adres || ""; uetsAlacakliKutuDoldur(parsed.alacakli.uets);
        $("#al_il").value = parsed.alacakli.il || ""; $("#al_ilce").value = parsed.alacakli.ilce || "";
      }
      if (parsed.borclu && parsed.borclu.ad) {
        const b0 = state.borclular[0];
        b0.tip = parsed.borclu.tip === "kurum" ? "kurum" : "kisi";
        ["ad","kimlik","mersis","adres","il","ilce","uets"].forEach(function (k) { if (parsed.borclu[k]) b0[k] = parsed.borclu[k]; }); uetsAyirNesne(b0);
      }
      if (root.UYAP_ILAM) root.UYAP_ILAM.sekmeDegisti(state.tur); if (root.UYAP_EK) root.UYAP_EK.sekmeDegisti(state.tur); if (root.UYAP_REHIN) root.UYAP_REHIN.sekmeDegisti(state.tur); renderEvraklar(); renderBorclular(); guncelleCanliOzet();
      durumEl.innerHTML = '<div class="uyari-kutu ok">Belge okundu. Okunamayan veya tereddütlü alanları mutlaka kontrol edin.</div>';
      if (root.UYAP_COKLU_EVRAK) root.UYAP_COKLU_EVRAK.rozetGoster(cokluSonuc && cokluSonuc.liste && cokluSonuc.liste.length > 1 ? cokluSonuc.rozet : '');
    } catch (err) {
      durumEl.innerHTML = '<div class="uyari-kutu kirmizi">Belge okunamadı: ' + escHtml(err.message) + "</div>";
    }
  }

  function xmlDosyasiIndir(res) {
    const blob = new Blob([res.xml], { type: "application/xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a"); a.href = url; a.download = res.dosyaAdi; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
  }

  function xmlSonucIsle(paylas) {
    if ((state.tur === "bono" || state.tur === "cek") && root.UYAP_V140 && root.UYAP_V140.rapor().doldu && !root.UYAP_V140.arsivKarari(state.tur)) {
      root.UYAP_V140.kontrol().then(function (ok) { if (ok) xmlSonucIsle(paylas); });
      return;
    }
    const sonucEl = $("#sonucAlani"); sonucEl.innerHTML = "";
    let res;
    try {
      res = (state.tur === "ilam" && root.UYAP_ILAM) ? root.UYAP_ILAM.xmlUret() : (state.tur === "rehin" && root.UYAP_REHIN) ? root.UYAP_REHIN.xmlUret() : ((state.tur === "kira" || state.tur === "nafaka" || state.tur === "genel") && root.UYAP_EK) ? root.UYAP_EK.xmlUret(state.tur) : xmlUret(formuTopla());
    } catch (err) {
      sonucEl.innerHTML = '<div class="uyari-kutu kirmizi"><strong>Düzeltilmesi Gereken Hata:</strong> ' + escHtml(err.message) + "</div>";
      sonucEl.scrollIntoView({ behavior: "smooth", block: "center" });
      return;
    }
    // v19: borçlu vekilini borçlunun adres satırına yaz (UYAP takip talebinde borçlu adı/VKN altında görünsün) + '?' karakter temizliği
    try {
      if (res && res.xml && root.UYAP_V125 && root.UYAP_V125.mobilXmlIsle) {
        res.xml = root.UYAP_V125.mobilXmlIsle(res.xml);
      }
      if (res && res.xml && root.UYAP_BVADRES) {
        const tur0 = state.tur;
        let bvl = [];
        if (["ilam", "kira", "nafaka", "genel", "rehin"].indexOf(tur0) >= 0 && (!root.UYAP_TEBLIGAT || root.UYAP_TEBLIGAT.muhatabi(tur0) !== "borclu")) {
          if (tur0 === "ilam") { const il = root.UYAP_ILAM && root.UYAP_ILAM.onizlemeVerisi ? root.UYAP_ILAM.onizlemeVerisi() : null; bvl = il ? (il.borclu_vekilleri || []) : []; }
          else if (tur0 === "rehin" && root.UYAP_REHIN) bvl = root.UYAP_REHIN.borcluVekilleri() || [];
          else if (root.UYAP_EK && root.UYAP_EK.borcluVekilleri) bvl = root.UYAP_EK.borcluVekilleri(tur0) || [];
          bvl = bvl.filter(function (v) { return v && String(v.ad_soyad || v.ad || "").trim(); });
        }
        if (bvl.length) res.xml = root.UYAP_BVADRES.ekle(res.xml, bvl);
        res.xml = root.UYAP_BVADRES.temizle(res.xml);
      }
    } catch (e) { console.warn("bv adres", e); }
    if (res && res.xml && root.UYAP_V140 && ["genel","kira","nafaka","rehin"].indexOf(state.tur) >= 0) {
      res.xml = root.UYAP_V140.mobilXml(res.xml, state.tur);
      root.UYAP_V140.ozet(res, state.tur);
    }
    const uyarilar = res.uyarilar.length ? res.uyarilar.map(function (u) { return '<div class="uyari-kutu sari">' + escHtml(u) + "</div>"; }).join("") : "";
    const ozet = " Toplam Talep: " + (res.ozet.toplamMetni ? escHtml(res.ozet.toplamMetni) : trSayi(res.ozet.toplamAlacak) + " " + res.ozet.para);
    if (!paylas) {
      xmlDosyasiIndir(res);
      sonucEl.innerHTML = '<div class="uyari-kutu ok"><strong>' + escHtml(res.dosyaAdi) + " indirildi!</strong>" + ozet + "</div>" + uyarilar;
      if (window.TTOnizleme) TTOnizleme.goster(res.xml, state.tur, sonucEl);
      return;
    }
    let dosya = null, paylasilabilir = false;
    try {
      dosya = new File([res.xml], res.dosyaAdi, { type: "application/xml" });
      paylasilabilir = !!(navigator.share && navigator.canShare && navigator.canShare({ files: [dosya] }));
    } catch (e) { paylasilabilir = false; }
    if (!paylasilabilir) {
      xmlDosyasiIndir(res);
      sonucEl.innerHTML = '<div class="uyari-kutu ok"><strong>' + escHtml(res.dosyaAdi) + " indirildi!</strong>" + ozet + "</div>" +
        '<div class="uyari-kutu bilgi">Bu tarayıcı dosya paylaşımını desteklemediği için XML indirildi. İndirilenler klasöründen WhatsApp veya Drive ile gönderebilirsiniz.</div>' + uyarilar;
      if (window.TTOnizleme) TTOnizleme.goster(res.xml, state.tur, sonucEl);
      return;
    }
    // navigator.share kullanıcı dokunuşu içinde çağrılmalıdır.
    navigator.share({ files: [dosya], title: res.dosyaAdi }).then(function () {
      sonucEl.innerHTML = '<div class="uyari-kutu ok"><strong>' + escHtml(res.dosyaAdi) + " paylaşıldı.</strong>" + ozet + "</div>" + uyarilar;
      if (window.TTOnizleme) TTOnizleme.goster(res.xml, state.tur, sonucEl);
    }).catch(function (err) {
      if (err && err.name === "AbortError") {
        sonucEl.innerHTML = '<div class="uyari-kutu bilgi">Paylaşım iptal edildi. ' + escHtml(res.dosyaAdi) + " hazır; isterseniz tekrar paylaşabilir veya indirebilirsiniz.</div>" + uyarilar;
      if (window.TTOnizleme) TTOnizleme.goster(res.xml, state.tur, sonucEl);
        return;
      }
      xmlDosyasiIndir(res);
      sonucEl.innerHTML = '<div class="uyari-kutu ok"><strong>' + escHtml(res.dosyaAdi) + " indirildi!</strong>" + ozet + "</div>" + uyarilar;
      if (window.TTOnizleme) TTOnizleme.goster(res.xml, state.tur, sonucEl);
    });
  }

  // Android Chrome tek tıkla kurulum
  let deferredPrompt = null;
  function kuruluMu() {
    return (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) || navigator.standalone === true;
  }
  function uygulamaIciTarayiciMi() {
    const ua = navigator.userAgent || "";
    return /WhatsApp|FBAN|FBAV|FB_IAB|Instagram|Line\/|Twitter|Grok|Telegram|; wv\)/i.test(ua);
  }
  function kurulumArayuzuHazirla() {
    const btn = $("#telefonaKurBtn"), ipucu = $("#kurIpucu");
    if (!btn || !ipucu) return;
    window.addEventListener("beforeinstallprompt", function (e) {
      e.preventDefault();
      deferredPrompt = e;
      if (!kuruluMu()) { btn.hidden = false; if (!uygulamaIciTarayiciMi()) ipucu.hidden = true; }
    });
    window.addEventListener("appinstalled", function () {
      deferredPrompt = null;
      btn.hidden = true;
      ipucu.hidden = true;
    });
    btn.addEventListener("click", async function () {
      if (!deferredPrompt) return;
      const p = deferredPrompt;
      deferredPrompt = null;
      try { p.prompt(); await p.userChoice; } catch (e) {}
      btn.hidden = true;
    });
    if (kuruluMu()) { btn.hidden = true; return; }
    if (uygulamaIciTarayiciMi()) {
      ipucu.innerHTML = "Uygulama olarak kurmak için sağ üstten <strong>Chrome'da Aç</strong> → <strong>Telefona Kur</strong> seçeneğini kullanın.";
      ipucu.hidden = false;
    } else if (/Android/i.test(navigator.userAgent || "")) {
      ipucu.innerHTML = "📲 Telefona kurmak için: Chrome menüsü (⋮) → <strong>Ana ekrana ekle</strong> / <strong>Uygulamayı yükle</strong>. Üstte <strong>Telefona Kur</strong> düğmesi çıkarsa ona dokunmanız yeterlidir.";
      ipucu.hidden = false;
    }
  }

  function pwaGuncellemeBanneri(nw) {
    if (document.getElementById("pwaGuncelleBanner")) return;
    const b = document.createElement("div");
    b.id = "pwaGuncelleBanner";
    b.style.cssText = "position:sticky;top:0;z-index:99;background:#fff4d1;border-bottom:1px solid #e0b040;padding:10px 14px;font-size:15px;color:#5a4300;text-align:center";
    b.innerHTML = '<b>Yeni sürüm hazır</b> <button type="button" id="pwaYenileBtn" style="margin-left:8px;padding:6px 12px;font-weight:600">Şimdi Yenile</button>';
    document.body.insertBefore(b, document.body.firstChild);
    document.getElementById("pwaYenileBtn").addEventListener("click", function () {
      let yenilendi = false;
      navigator.serviceWorker.addEventListener("controllerchange", function () { if (!yenilendi) { yenilendi = true; location.reload(); } });
      try { nw.postMessage({ tip: "SKIP_WAITING" }); } catch (e) {}
      setTimeout(function () { if (!yenilendi) { yenilendi = true; location.reload(); } }, 1500);
    });
  }

  function initApp() {
    state.evraklar = [yeniEvrak()];
    state.borclular = [yeniBorclu("kesideci")];
    $("#takipTarihi").value = bugunStr();
    renderVekilRozet(); renderIbanSecici(); renderEvraklar(); renderBorclular(); guncelleCanliOzet();

    $$(".sekme-btn[data-tur]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        if (!btn.dataset.tur) return;
        state.tur = btn.dataset.tur;
        $$(".sekme-btn[data-tur]").forEach(function (b) { b.classList.toggle("aktif", b === btn); });
        const ekleBtn = $("#evrakEkleBtn");
        if (ekleBtn) ekleBtn.textContent = state.tur === "cek" ? "+ Ek Çek Ekle" : "+ Ek Bono / Senet Ekle";
        const fo = $("#faizOrani"); if (fo) fo.dataset.manuel = "";
        try { if (root.UYAP_ILAM) root.UYAP_ILAM.sekmeDegisti(state.tur); } catch (e) { console.warn("ilam sekme", e); }
        try { if (root.UYAP_EK) root.UYAP_EK.sekmeDegisti(state.tur); } catch (e) { console.warn("ek sekme", e); }
        try { if (root.UYAP_REHIN) root.UYAP_REHIN.sekmeDegisti(state.tur); } catch (e) { console.warn("rehin sekme", e); }
        if (sonVekaletnameMuvekkil) muvekkilAlanlaraUygula(sonVekaletnameMuvekkil, true);
        renderEvraklar(); renderBorclular(); guncelleCanliOzet();
      });
    });
    $("#paraBirimi").addEventListener("change", function (e) { state.para = e.target.value; $("#faizOrani").dataset.manuel = ""; renderEvraklar(); guncelleCanliOzet(); });
    $("#takipTarihi").addEventListener("input", guncelleCanliOzet);
    $("#faizOrani").addEventListener("input", function () { $("#faizOrani").dataset.manuel = "1"; guncelleCanliOzet(); });
    $("#dovizKuru").addEventListener("input", function () { $("#dovizKuru").dataset.tcmb = ""; guncelleCanliOzet(); });
    $("#paraBirimi").addEventListener("change", function () { const k = $("#dovizKuru"); if (tcmbGuncel && tcmbGuncel.doviz && state.para !== "TL" && Number(tcmbGuncel.doviz[state.para]) > 0 && (!k.value || k.dataset.tcmb === "1")) { k.value = String(tcmbGuncel.doviz[state.para]).replace(".", ","); k.dataset.tcmb = "1"; } });
    $("#evrakEkleBtn").addEventListener("click", function () { state.evraklar.push(yeniEvrak()); renderEvraklar(); guncelleCanliOzet(); });
    $("#borcluEkleBtn").addEventListener("click", function () { state.borclular.push(yeniBorclu("kesideci")); renderBorclular(); guncelleCanliOzet(); });
    $("#al_tip").addEventListener("change", function () {
      const k = $("#al_tip").value === "kurum";
      $$(".al-kurum-alan").forEach(function (el) { el.style.display = k ? "block" : "none"; });
      $("#al_kimlik_lbl").textContent = k ? "VKN (10 Hane) *" : "TC Kimlik (11 Hane) *";
      $("#al_ad_lbl").textContent = k ? "Tam MERSİS Ünvanı *" : "Ad Soyad *";
    });
    $("#al_acilim_btn").addEventListener("click", function () { $("#al_ad").value = mersisTamAcilim($("#al_ad").value); });
    $("#al_iban_kayitli").addEventListener("change", function (e) { if (e.target.value) $("#al_iban").value = e.target.value; });
    $("#al_iban_kaydet").addEventListener("click", function () {
      const ib = ibanNormalize($("#al_iban").value);
      if (!ibanGecerli(ib)) { alert("Geçerli bir TR IBAN girin (26 hane)."); return; }
      const ad = $("#al_ad").value.trim() || "Alacaklı";
      const liste = loadIbanlar().filter(function (x) { return x.iban !== ib; });
      liste.unshift({ ad: ad, iban: ib }); saveIbanlar(liste.slice(0, 30)); renderIbanSecici(); alert("IBAN cihazınıza kaydedildi.");
    });
    $$('input[name="al_sifat"]').forEach(function (r) {
      r.addEventListener("change", function () {
        state.alacakliSifat = r.value;
        if (state.alacakliSifat === "hamil" && !state.borclular.some(function (b) { return b.borclu_rolu === "ciranta"; })) {
          state.borclular.push(yeniBorclu("ciranta")); renderBorclular(); guncelleCanliOzet();
        }
      });
    });
    $("#baskaCirantaChk").addEventListener("change", function (e) {
      state.baskaCiranta = e.target.checked;
      $("#baskaCirantaUyari").style.display = state.baskaCiranta ? "block" : "none";
      if (state.baskaCiranta && !state.borclular.some(function (b) { return b.borclu_rolu === "ciranta"; })) {
        state.borclular.push(yeniBorclu("ciranta")); renderBorclular(); guncelleCanliOzet();
      }
    });
    ["#belgeKamera", "#belgeFoto", "#belgePdf"].forEach(function (sel) {
      const inp = $(sel);
      if (inp) inp.addEventListener("change", function (e) {
        const el = e.target;
        dosyalariBellegeAlMobil(el.files).then(function (k) { el.value = ""; if (k.length) kuyrugaEkle(belgeKuyruk, k, belgeKuyrukCiz); });
      });
    });
    if ($("#belgeKuyrukTemizle")) $("#belgeKuyrukTemizle").addEventListener("click", function () { kuyrukTemizle(belgeKuyruk, belgeKuyrukCiz); });
    function belgeKuyrugunuOkuMobil() {
      if (!belgeKuyruk.length) { alert("Önce sayfa/belge ekleyin."); return; }
      const files = belgeKuyruk.map(function (o) { return o.file; });
      if (state.tur === "ilam" && root.UYAP_ILAM) { root.UYAP_ILAM.belgeOku(files); }
      else if (state.tur === "rehin" && root.UYAP_REHIN) { root.UYAP_REHIN.belgeOku(files); }
      else if ((state.tur === "kira" || state.tur === "nafaka" || state.tur === "genel") && root.UYAP_EK) { root.UYAP_EK.belgeOku(state.tur, files); }
      else { geminiBelgeOku(files); }
    }
    if ($("#belgeSayfaEkleBtn")) $("#belgeSayfaEkleBtn").addEventListener("click", function () { const i = $("#belgePdf"); if (i) i.click(); });
    if ($("#belgeYenidenOkuBtn")) $("#belgeYenidenOkuBtn").addEventListener("click", belgeKuyrugunuOkuMobil);
    const kutu = $("#belgeYukleKutu");
    if (kutu) {
      ["dragenter", "dragover"].forEach(function (t) { kutu.addEventListener(t, function (ev) { ev.preventDefault(); kutu.classList.add("uzerinde"); }); });
      kutu.addEventListener("dragleave", function () { kutu.classList.remove("uzerinde"); });
      kutu.addEventListener("drop", function (ev) {
        ev.preventDefault(); kutu.classList.remove("uzerinde");
        const fs = Array.from((ev.dataTransfer && ev.dataTransfer.files) || []);
        if (fs.length) dosyalariBellegeAlMobil(fs).then(function (k) { if (k.length) kuyrugaEkle(belgeKuyruk, k, belgeKuyrukCiz); });
      });
    }
    if ($("#belgeKuyrukOkuBtn")) $("#belgeKuyrukOkuBtn").addEventListener("click", function () {
      if (!belgeKuyruk.length) return;
      const files = belgeKuyruk.map(function (o) { return o.file; });
      if (state.tur === "ilam" && root.UYAP_ILAM) { root.UYAP_ILAM.belgeOku(files); }
      else if (state.tur === "rehin" && root.UYAP_REHIN) { root.UYAP_REHIN.belgeOku(files); }
      else if ((state.tur === "kira" || state.tur === "nafaka" || state.tur === "genel") && root.UYAP_EK) { root.UYAP_EK.belgeOku(state.tur, files); }
      else { geminiBelgeOku(files); }
    });
    ["#vekKamera", "#vekFoto", "#vekPdf"].forEach(function (sel) {
      const inp = $(sel);
      if (inp) inp.addEventListener("change", function (e) {
        const el = e.target;
        dosyalariBellegeAlMobil(el.files).then(function (k) { el.value = ""; if (k.length) kuyrugaEkle(vekKuyruk, k, vekKuyrukCiz); });
      });
    });
    if ($("#vekKuyrukTemizle")) $("#vekKuyrukTemizle").addEventListener("click", function () { kuyrukTemizle(vekKuyruk, vekKuyrukCiz); });
    if ($("#vekKuyrukOkuBtn")) $("#vekKuyrukOkuBtn").addEventListener("click", function () {
      if (!vekKuyruk.length) return;
      vekaletnameBelgeOku(vekKuyruk.map(function (o) { return o.file; }));
    });
    const modal = $("#ayarlarModal");
    $("#ayarlarAcBtn").addEventListener("click", function () {
      const v = loadVekil();
      $("#vk_adsoyad").value = v.adsoyad || ""; $("#vk_tc").value = v.tc || ""; $("#vk_buro").value = v.buro || "";
      $("#vk_adres").value = v.adres || ""; $("#vk_il").value = v.il || ""; $("#vk_ilce").value = v.ilce || "";
      $("#ay_cek_limit").value = String(state.cekBankaLimiti); $("#ay_gemini").value = localStorage.getItem(LS_GEMINI) || "";
      modal.style.display = "flex";
    });
    $("#ayarlarKapatBtn").addEventListener("click", function () { modal.style.display = "none"; });
    $("#ayarlarKaydetBtn").addEventListener("click", function () {
      const tc = $("#vk_tc").value.replace(/\D/g, "");
      if (tc && !tcGecerli(tc)) { alert("Vekil TC Kimlik Numarası geçersiz."); return; }
      saveVekil({ adsoyad: $("#vk_adsoyad").value.trim(), tc: tc, buro: $("#vk_buro").value.trim(), adres: $("#vk_adres").value.trim(), il: $("#vk_il").value.trim(), ilce: $("#vk_ilce").value.trim() });
      const lim = parseSayi($("#ay_cek_limit").value);
      if (isFinite(lim) && lim > 0) { state.cekBankaLimiti = lim; localStorage.setItem(LS_CEK_LIMIT, String(lim)); }
      localStorage.setItem(LS_GEMINI, $("#ay_gemini").value.trim());
      if(window.kurulumRehberGuncelle) window.kurulumRehberGuncelle();
      renderVekilRozet(); renderEvraklar(); guncelleCanliOzet(); modal.style.display = "none";
    });
    $("#xmlIndirBtn").addEventListener("click", function () { if (root.UYAP_EK && root.UYAP_EK.onizlemeAc) root.UYAP_EK.onizlemeAc(state.tur, false, function () { xmlSonucIsle(false); }); else xmlSonucIsle(false); });
    var ttBtn = $("#ttOnizleBtn"); if (ttBtn) ttBtn.addEventListener("click", function () { if (root.UYAP_EK && root.UYAP_EK.onizlemeAc) root.UYAP_EK.onizlemeAc(state.tur, false, function () { xmlSonucIsle(false); }); else xmlSonucIsle(false); });
    $("#xmlPaylasBtn").addEventListener("click", function () { if (root.UYAP_EK && root.UYAP_EK.onizlemeAc) root.UYAP_EK.onizlemeAc(state.tur, true, function () { xmlSonucIsle(true); }); else xmlSonucIsle(true); });
    kurulumArayuzuHazirla();
    sekmeKutulariBaglaMobil();
    tcmbHerAcilistaKontrol();
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("./sw.js").then(function (reg) {
        // Her açılışta yeni sürüm var mı diye denetle
        try { reg.update().catch(function () {}); } catch (e) {}
        document.addEventListener("visibilitychange", function () { if (!document.hidden) { try { reg.update().catch(function () {}); } catch (e) {} } });
        reg.addEventListener("updatefound", function () {
          const nw = reg.installing;
          if (!nw) return;
          nw.addEventListener("statechange", function () {
            if (nw.state === "installed" && navigator.serviceWorker.controller) pwaGuncellemeBanneri(nw);
          });
        });
      }).catch(function () {});
    }
  }

  // ---------- Mobil PWA v12: İlam / Kira / Nafaka / Genel Haciz kartlarında çoklu dosya + kamera + toplu sürükle-bırak ----------
  const sekmeKuyruklariMobil = { ilam: [], kira: [], nafaka: [], genel: [], rehin: [] };
  function sekmeKuyrukCizMobil(tur) {
    kuyrukCiz(sekmeKuyruklariMobil[tur], "#m_" + tur + "_kuyrukWrap", "#m_" + tur + "_kuyrukListe", "#m_" + tur + "_kuyrukSayi", "#m_" + tur + "_kuyrukOkuBtn", "Eklenen Belgeler", "🔍 Eklenen Belgeleri Oku");
  }
  function sekmeKutulariBaglaMobil() {
    ["ilam", "kira", "nafaka", "genel", "rehin"].forEach(function (tur) {
      const kutu = $("#m_" + tur + "_yukleKutu");
      if (!kutu || kutu.dataset.bagli) return;
      kutu.dataset.bagli = "1";
      ["kamera", "foto", "pdf"].forEach(function (tip) {
        const inp = $("#m_" + tur + "_" + tip);
        if (inp) inp.addEventListener("change", function (e) {
          const el = e.target;
          dosyalariBellegeAlMobil(el.files).then(function (k) { el.value = ""; if (k.length) kuyrugaEkle(sekmeKuyruklariMobil[tur], k, function () { sekmeKuyrukCizMobil(tur); }); });
        });
      });
      const temizle = $("#m_" + tur + "_kuyrukTemizle");
      if (temizle) temizle.addEventListener("click", function () { kuyrukTemizle(sekmeKuyruklariMobil[tur], function () { sekmeKuyrukCizMobil(tur); }); });
      const oku = $("#m_" + tur + "_kuyrukOkuBtn");
      if (oku) oku.addEventListener("click", function () {
        const k = sekmeKuyruklariMobil[tur];
        if (!k.length) { alert("Önce belge/sayfa ekleyin."); return; }
        const files = k.map(function (o) { return o.file; });
        if (tur === "ilam" && root.UYAP_ILAM) root.UYAP_ILAM.belgeOku(files);
        else if (tur === "rehin" && root.UYAP_REHIN) root.UYAP_REHIN.belgeOku(files);
        else if (root.UYAP_EK) root.UYAP_EK.belgeOku(tur, files);
      });
      ["dragenter", "dragover"].forEach(function (t) { kutu.addEventListener(t, function (ev) { ev.preventDefault(); ev.stopPropagation(); kutu.classList.add("uzerinde"); }); });
      kutu.addEventListener("dragleave", function () { kutu.classList.remove("uzerinde"); });
      kutu.addEventListener("drop", function (ev) {
        ev.preventDefault(); ev.stopPropagation(); kutu.classList.remove("uzerinde");
        const fs = Array.from((ev.dataTransfer && ev.dataTransfer.files) || []);
        if (fs.length) dosyalariBellegeAlMobil(fs).then(function (k) { if (k.length) kuyrugaEkle(sekmeKuyruklariMobil[tur], k, function () { sekmeKuyrukCizMobil(tur); }); });
      });
    });
  }

  root.UYAP_BRIDGE_SEKME_KUTU = sekmeKutulariBaglaMobil;
  root.UYAP_APP_XML = function () { return xmlUret(formuTopla()); };
  root.UYAP_APP_XMLFORM = function (f) { return xmlUret(f); };
  root.UYAP_BRIDGE = {
    v140: {
      state: state,
      yenile: function () { renderEvraklar(); renderBorclular(); guncelleCanliOzet(); },
      tutarBicimle: trSayi,
      sayi: parseSayi,
      yeniEvrak: yeniEvrak,
      yeniBorclu: yeniBorclu,
      belgeOku: geminiBelgeOku
    },
    getTur: function () { return state.tur; },
    formuTopla: formuTopla,
    loadVekil: loadVekil,
    alacakliTopla: function () { return { tip: $("#al_tip").value, ad: $("#al_ad").value.trim(), kimlik: $("#al_kimlik").value.trim(), adres: $("#al_adres").value.trim(), uets: (($("#al_uets") || {}).value || "").trim(), il: $("#al_il").value.trim(), ilce: $("#al_ilce").value.trim(), iban: $("#al_iban").value.trim() }; },
    borclularTopla: function () { return state.borclular.map(function (b) { return { tip: b.tip || "kisi", ad: (b.ad || "").trim(), kimlik: (b.kimlik || "").trim(), adres: (b.adres || "").trim(), uets: (b.uets || "").trim(), mersis: (b.mersis || "").trim(), il: (b.il || "").trim(), ilce: (b.ilce || "").trim() }; }); },
    dosyalarGeminiParcalari: dosyalarGeminiParcalari,
    getSonVekaletnameMuvekkil: function () { return sonVekaletnameMuvekkil; },
    setIlkBorclu: function (bo) { if (!state.borclular.length) state.borclular.push(yeniBorclu("borclu")); Object.assign(state.borclular[0], { tip: bo.tip || "kisi", ad: bo.ad || "", kimlik: bo.kimlik || "", adres: bo.adres || "", il: bo.il || "", ilce: bo.ilce || "", mersis: bo.mersis || "", uets: bo.uets || "" }); renderBorclular(); }
  };

  // ==================== Mobil v17: ✍️ Manuel İşlemiş Faiz sekmesi (Bono / Çek) ====================
  function mfMobTur() { return state.tur || "bono"; }
  function mfMobVarsayilanBas(ev, tur) {
    if (tur === "cek") return tarihNormalize(ev.ibraz_tarihi || ev.vade || ev.tanzim) || ""; // v25
    if (tur === "bono") { const v = tarihNormalize(ev.vade); return v ? addDays(v, 1) : ""; }
    return tarihNormalize($("#takipTarihi").value) || bugunStr();
  }
  function mfMobKur() {
    const M = root.UYAP_MANUEL_FAIZ; if (!M || root.__mfMobSenet) return; root.__mfMobSenet = true;
    M.kaydet("senet", {
      kapId: "mfPanelSenet", sonra: "#canliOzet",
      gorunur: function () { const k = $("#evrakKart"); return ["bono", "cek", "adi"].indexOf(mfMobTur()) >= 0 && k && k.style.display !== "none"; },
      satirlar: function () {
        const tur = mfMobTur(), takip = tarihNormalize($("#takipTarihi").value) || bugunStr();
        const fv = varsayilanFaiz(tur, state.para, takip);
        const oran = parseSayi($("#faizOrani").value) || fv.oran;
        const ad = tur === "cek" ? "Çek" : (tur === "adi" ? "Senet" : "Bono");
        return state.evraklar.map(function (ev, i) {
          const tutar = parseSayi(ev.tutar) || 0;
          let odeme = 0;
          if (tur === "cek" && ev.odeme_turu !== "hayir") {
            const kalan = parseSayi(ev.karsiliksiz_kalan), od = parseSayi(ev.odeme_tutari);
            if (isFinite(kalan) && kalan > 0 && kalan <= tutar) odeme = round2(tutar - kalan);
            else if (isFinite(od) && od > 0 && od < tutar) odeme = round2(od);
          }
          const asil = round2(Math.max(0, tutar - odeme));
          const vars = mfMobVarsayilanBas(ev, tur);
          const etkin = mfEvrakBas(ev, tur, vars);
          const r = etkin ? mobilDonemselFaiz(asil, tur, state.para, etkin, takip, oran, ev) : { faiz: 0, dokum: [] };
          const elleTutar = String(ev.manuel_islemis_faiz == null ? "" : ev.manuel_islemis_faiz);
          return { ad: ad + " " + (i + 1), tutar: asil, para: state.para || "TL",
            basGoster: ev.faiz_bas_elle ? (ev.faiz_baslangic || "") : etkin,
            okunamadi: !etkin && ev.faiz_secim !== "yok",
            basNot: tur === "cek" ? "Varsayılan: ibraz tarihi" : (tur === "bono" ? "Varsayılan: vade + 1 gün" : ""),
            secim: ev.faiz_secim || "", oran: ev.manuel_oran || "", elleTutarGiris: elleTutar,
            elleTutar: elleTutar.trim() !== "", dokum: r.dokum || [], faiz: r.faiz || 0,
            otoEtiket: tur === "adi" ? "Dönemsel Yasal" : (($("#faizOrani").dataset.manuel === "1") ? "Sözleşmesel Sabit Faiz" : "Dönemsel Ticari Avans") };
        });
      },
      degistir: function (i, alan, v) {
        const ev = state.evraklar[i]; if (!ev) return;
        if (alan === "bas") { ev.faiz_bas_elle = true; ev.faiz_baslangic = v; }
        else if (alan === "secim") ev.faiz_secim = v;
        else if (alan === "oran") ev.manuel_oran = v;
        else if (alan === "tutar") ev.manuel_islemis_faiz = v;
        guncelleCanliOzet();
      }
    });
    setInterval(function () { M.yenile(); }, 1200);
  }
  if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", function () { setTimeout(mfMobKur, 400); });
  document.addEventListener("DOMContentLoaded", initApp);
})(typeof window !== "undefined" ? window : globalThis);
