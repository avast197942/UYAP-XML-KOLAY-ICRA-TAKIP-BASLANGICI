/* UYAP XML v1.29.0 / Mobil PWA v29 — İlam Taraf, %20 Tazminat & Ödeme Emri, UDF, Maskeleme, Yapay Zekâsız Mod, Yerel Arşiv & İhtiyati Haciz */
(function () {
  "use strict";

  var MASAUSTU = (function () { try { return !document.querySelector('meta[name="theme-color"]') && !document.getElementById("mobOnizlemeModal") && (location.hostname === "127.0.0.1" || location.hostname === "localhost"); } catch (e) { return false; } })();
  var ARSIV_KEY = "uyap_v129_arsiv";
  var YZ_KEY = "uyap_yapay_zekasiz";
  var MAHKEMELER = [
    "Asliye Ticaret Mahkemesi",
    "Asliye Hukuk Mahkemesi",
    "Tüketici Mahkemesi",
    "Sulh Hukuk Mahkemesi",
    "İş Mahkemesi",
    "Diğer"
  ];

  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function trFold(s) {
    return String(s || "")
      .replace(/[İIı]/g, "i").replace(/[Şş]/g, "s").replace(/[Ğğ]/g, "g")
      .replace(/[Üü]/g, "u").replace(/[Öö]/g, "o").replace(/[Çç]/g, "c")
      .toLowerCase();
  }

  function trTutar(s) {
    if (typeof s === "number") return isFinite(s) ? s : 0;
    var t = String(s || "").replace(/TL|₺|\s/gi, "").replace(/[^0-9.,\-]/g, "");
    if (!t) return 0;
    if (t.indexOf(",") >= 0 && t.indexOf(".") >= 0) {
      t = t.lastIndexOf(",") > t.lastIndexOf(".") ? t.replace(/\./g, "").replace(",", ".") : t.replace(/,/g, "");
    } else if (t.indexOf(",") >= 0) {
      var p = t.split(",");
      t = p[p.length - 1].length === 2 ? p.slice(0, -1).join("") + "." + p[p.length - 1] : t.replace(/,/g, "");
    } else if ((t.match(/\./g) || []).length > 1) {
      t = t.replace(/\./g, "");
    }
    var n = parseFloat(t);
    return isFinite(n) ? n : 0;
  }

  function paraFmt(n) {
    return (Math.round((Number(n) || 0) * 100) / 100).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function tcGecerli(tc) {
    if (!/^[1-9]\d{10}$/.test(tc)) return false;
    var d = tc.split("").map(Number);
    var d10 = (((d[0] + d[2] + d[4] + d[6] + d[8]) * 7) - (d[1] + d[3] + d[5] + d[7])) % 10;
    if (d10 < 0) d10 += 10;
    var d11 = (d[0] + d[1] + d[2] + d[3] + d[4] + d[5] + d[6] + d[7] + d[8] + d[9]) % 10;
    return d[9] === d10 && d[10] === d11;
  }

  /* ==========================================================================
     1. SAF JS UDF / ZIP OKUYUCU (CDN yok, çevrimdışı çalışır, belgeyi değiştirmez)
     ========================================================================== */
  async function inflateRaw(bytes) {
    if (typeof DecompressionStream === "undefined") {
      throw new Error("Tarayıcı DecompressionStream desteklemiyor");
    }
    var ds = new DecompressionStream("deflate-raw");
    var w = ds.writable.getWriter();
    w.write(bytes);
    w.close();
    var out = await new Response(ds.readable).arrayBuffer();
    return new Uint8Array(out);
  }

  async function udfOku(arrayBuffer) {
    var u8 = new Uint8Array(arrayBuffer);
    var dv = new DataView(u8.buffer, u8.byteOffset, u8.byteLength);
    // Find EOCD signature 0x06054b50
    var eocd = -1;
    for (var i = u8.length - 22; i >= Math.max(0, u8.length - 65558); i--) {
      if (dv.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
    }
    if (eocd < 0) return { ok: false, metin: "", imzali: false, hata: "Geçersiz UDF/ZIP arşivi" };
    var cdSize = dv.getUint32(eocd + 12, true);
    var cdOffset = dv.getUint32(eocd + 16, true);
    var pos = cdOffset;
    var imzali = false;
    var contentEntry = null;
    var dec = new TextDecoder("utf-8");

    while (pos < cdOffset + cdSize && pos + 46 <= u8.length) {
      if (dv.getUint32(pos, true) !== 0x02014b50) break;
      var method = dv.getUint16(pos + 10, true);
      var compSize = dv.getUint32(pos + 20, true);
      var nameLen = dv.getUint16(pos + 28, true);
      var extraLen = dv.getUint16(pos + 30, true);
      var commLen = dv.getUint16(pos + 32, true);
      var lfhOffset = dv.getUint32(pos + 42, true);
      var name = dec.decode(u8.subarray(pos + 46, pos + 46 + nameLen));
      if (/\.sgn$/i.test(name)) imzali = true;
      if (/content\.xml$/i.test(name)) {
        contentEntry = { method: method, compSize: compSize, lfhOffset: lfhOffset };
      }
      pos += 46 + nameLen + extraLen + commLen;
    }

    if (!contentEntry) return { ok: false, metin: "", imzali: imzali, hata: "UDF içinde content.xml bulunamadı" };
    var lfh = contentEntry.lfhOffset;
    if (dv.getUint32(lfh, true) !== 0x04034b50) return { ok: false, metin: "", imzali: imzali, hata: "Bozuk UDF başlığı" };
    var lNameLen = dv.getUint16(lfh + 26, true);
    var lExtraLen = dv.getUint16(lfh + 28, true);
    var dataStart = lfh + 30 + lNameLen + lExtraLen;
    var compBytes = u8.subarray(dataStart, dataStart + contentEntry.compSize);
    var rawBytes = contentEntry.method === 0 ? compBytes : await inflateRaw(compBytes);
    var xmlText = dec.decode(rawBytes);

    var metin = "";
    var m = xmlText.match(/<content[^>]*>\s*<!\[CDATA\[([\s\S]*?)\]\]>\s*<\/content>/i);
    if (m) {
      metin = m[1];
    } else {
      var m2 = xmlText.match(/<content[^>]*>([\s\S]*?)<\/content>/i);
      metin = m2 ? m2[1].replace(/<[^>]+>/g, " ") : xmlText.replace(/<[^>]+>/g, " ");
    }
    metin = metin.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, "").replace(/\r\n/g, "\n").trim();
    return { ok: !!metin, metin: metin, imzali: imzali, hata: metin ? "" : "UDF metni boş" };
  }

  /* ==========================================================================
     2. MASKELEME & GERİ YERLEŞTİRME (TC, VKN, MERSİS, IBAN, TEL, ADRES)
     ========================================================================== */
  var TOKEN_RE = /\[(?:TC|VKN|MERSIS|IBAN|TEL|ADRES)_\d+\]/g;

  function maskele(metin) {
    if (!metin) return { maskeli: "", harita: {} };
    var harita = {}, ters = {}, sayac = { IBAN: 0, MERSIS: 0, TC: 0, VKN: 0, TEL: 0, ADRES: 0 };
    function tokAl(tur, deg) {
      var t = String(deg || "").trim();
      if (!t) return deg;
      var k = tur + ":" + t;
      if (ters[k]) return ters[k];
      sayac[tur]++;
      var tok = "[" + tur + "_" + sayac[tur] + "]";
      harita[tok] = t;
      ters[k] = tok;
      return tok;
    }
    var out = String(metin);
    out = out.replace(/\bTR\d{2}(?:[\s\-]?\d{4}){5}[\s\-]?\d{2}\b/gi, function (m) {
      return /^TR\d{24}$/i.test(m.replace(/[\s\-]/g, "")) ? tokAl("IBAN", m) : m;
    });
    out = out.replace(/(^|[^\d])(\d{16})(?!\d)/g, function (_, p, m) { return p + tokAl("MERSIS", m); });
    out = out.replace(/(?:\+90|0)\s*\(?\s*[2-5]\d{2}\s*\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b/g, function (m) {
      var d = m.replace(/\D/g, "");
      return d.length >= 10 && d.length <= 13 ? tokAl("TEL", m) : m;
    });
    out = out.replace(/(^|[^\d])(\d{11})(?!\d)/g, function (_, p, m) {
      return tcGecerli(m) ? p + tokAl("TC", m) : p + m;
    });
    out = out.replace(/((?:T\.?\s*C\.?\s*(?:Kimlik)?\s*(?:No|Numarası)?|TCKN)\s*[:\-]?\s*)(\d{11})\b/gi, function (_, e, m) {
      return e + tokAl("TC", m);
    });
    out = out.replace(/((?:V\.?\s*K\.?\s*N\.?|Vergi\s*(?:Kimlik)?\s*(?:No|Numarası)?)\s*[:\-]?\s*)(\d{10})\b/gi, function (_, e, m) {
      return e + tokAl("VKN", m);
    });
    out = out.replace(/(^|[^\d])(\d{10})(?!\d)/g, function (_, p, m) { return p + tokAl("VKN", m); });
    out = out.replace(/((?:Tebligat\s+|İkametg[aâ]h\s+|İş\s+|Yerleşim\s+Yeri\s+)?Adres(?:i)?\s*[:\-]\s*)([^\n]{6,220})/gi, function (all, e, v) {
      var tv = v.trim();
      if (tv.length < 6 || /^\[[A-Z]+_\d+\]$/.test(tv)) return all;
      return e + tokAl("ADRES", tv);
    });
    return { maskeli: out, harita: harita };
  }

  function maskeCoz(veri, harita) {
    var cozulmeyen = [];
    function walk(obj, yol) {
      if (typeof obj === "string") {
        var s = obj;
        Object.keys(harita || {}).forEach(function (tok) {
          if (s.indexOf(tok) >= 0) s = s.split(tok).join(harita[tok]);
        });
        var kalan = s.match(TOKEN_RE);
        if (kalan && kalan.length) cozulmeyen.push(yol || kalan.join(","));
        return s;
      }
      if (Array.isArray(obj)) return obj.map(function (v, i) { return walk(v, yol + "[" + i + "]"); });
      if (obj && typeof obj === "object") {
        var r = {};
        Object.keys(obj).forEach(function (k) { r[k] = walk(obj[k], yol ? yol + "." + k : k); });
        return r;
      }
      return obj;
    }
    return { veri: walk(veri, ""), cozulmeyen: cozulmeyen };
  }

  /* ==========================================================================
     3. YEREL-ÖNCELİKLİ ÇIKARIM & AVUKAT EŞLEŞTİRME (Mobil + Masaüstü ortak)
     ========================================================================== */
  function avukatNorm(ad) {
    return trFold(ad)
      .replace(/\b(stj\.?|stajyer|av\.?|avukat|sayin|sn\.?|dr\.?|prof\.?)\b/g, " ")
      .replace(/[^a-z0-9\s]/g, " ")
      .replace(/\s+/g, " ").trim();
  }

  function lev(a, b) {
    if (a === b) return 0;
    if (Math.abs(a.length - b.length) > 3) return 4;
    var prev = [];
    for (var j = 0; j <= b.length; j++) prev[j] = j;
    for (var i = 1; i <= a.length; i++) {
      var curr = [i];
      for (var k = 1; k <= b.length; k++) {
        curr[k] = Math.min(curr[k - 1] + 1, prev[k] + 1, prev[k - 1] + (a[i - 1] === b[k - 1] ? 0 : 1));
      }
      prev = curr;
    }
    return prev[b.length];
  }

  function avukatEslesir(a, b) {
    var n1 = avukatNorm(a), n2 = avukatNorm(b);
    if (!n1 || !n2) return false;
    if (n1 === n2) return true;
    var t1 = n1.split(" ").filter(function (x) { return x.length >= 2; });
    var t2 = n2.split(" ").filter(function (x) { return x.length >= 2; });
    if (t1.length >= 2 && t2.length >= 2) {
      var kisa = t1.length <= t2.length ? t1 : t2;
      var uzun = t1.length <= t2.length ? t2 : t1;
      if (kisa.every(function (x) { return uzun.indexOf(x) >= 0; })) return true;
    }
    return n1.length >= 6 && n2.length >= 6 && lev(n1, n2) <= 2;
  }

  function yerelOdemeEmriCikar(metin) {
    var sup = [];
    if (!metin) return { ok: false, icra_dairesi: "", dosya_no: "", alacakli: { ad: "", tc_vkn: "" }, alacakli_vekili: "", borclu: { ad: "", tc_vkn: "" }, borclu_vekili: "", asil_alacak: 0, toplam_alacak: 0, tarih: "", supheli_alanlar: ["icra_dairesi", "dosya_no", "asil_alacak"] };
    var mIcra = metin.match(/([A-ZÇĞİÖŞÜa-zçğıöşü0-9.\-\s]{2,55}?\bİcra\s+(?:Müdürlüğü|Dairesi))/i);
    var icra = mIcra ? mIcra[1].replace(/\s+/g, " ").replace(/^T\.?\s*C\.?\s*/i, "").trim() : "";
    if (!icra) sup.push("icra_dairesi");
    var mNo = metin.match(/(?:Dosya\s*No|Esas\s*No|Takip\s*No)\s*[:\-]?\s*(\d{4}\s*\/\s*\d+\s*E?\.?)/i) || metin.match(/\b(\d{4}\s*\/\s*\d+)\s*(?:E\.|Esas|sayılı)/i);
    var dno = mNo ? mNo[1].replace(/\s+/g, "").replace(/\.$/, "") : "";
    if (dno && !/E$/i.test(dno)) dno += " E."; else if (dno) dno = dno.slice(0, -1) + " E.";
    if (!dno) sup.push("dosya_no");
    var mAl = metin.match(/(?:^|\n)\s*ALACAKLI(?:LAR)?\s*[:\-]\s*([^\n]+)/i);
    var mBo = metin.match(/(?:^|\n)\s*BOR[ÇC]LU(?:LAR)?\s*[:\-]\s*([^\n]+)/i);
    var mAlV = metin.match(/ALACAKLI(?:LAR)?\s*[:\-][\s\S]{0,220}?\n\s*VEK[İI]L[İI]?\s*[:\-]\s*([^\n]+)/i);
    var mBoV = metin.match(/BOR[ÇC]LU(?:LAR)?\s*[:\-][\s\S]{0,220}?\n\s*VEK[İI]L[İI]?\s*[:\-]\s*([^\n]+)/i);
    var mAsil = metin.match(/(?:As[ıi]l\s*Alacak|Ana\s*Para|Anapara)[^\n\d]{0,40}(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)/i);
    var asil = mAsil ? trTutar(mAsil[1]) : 0;
    if (asil <= 0) sup.push("asil_alacak");
    var temizAd = function (m) { return m ? m[1].split(/\s*(?:\(|T\.?\s*C\.?|TCKN|VKN|Vergi|MERS[İI]S|Adres)/i)[0].trim() : ""; };
    var temizVk = function (m) { return m ? m[1].split(/\s*(?:\(|Baro|Sicil|UETS|Adres)/i)[0].replace(/^(?:Av\.?|Avukat)\s+/i, "").trim() : ""; };
    return {
      ok: true,
      icra_dairesi: icra,
      dosya_no: dno,
      alacakli: { ad: temizAd(mAl), tc_vkn: "" },
      alacakli_vekili: temizVk(mAlV),
      borclu: { ad: temizAd(mBo), tc_vkn: "" },
      borclu_vekili: temizVk(mBoV),
      asil_alacak: asil,
      toplam_alacak: 0,
      tarih: "",
      supheli_alanlar: sup,
      kaynak: "yerel"
    };
  }

  function icraDosyaNorm(dairesi, no) {
    var d = trFold(dairesi).replace(/\b(icra|mudurlugu|dairesi|mud\.?|dair\.?|sayili|dosyasi|esas|e\.?)\b/g, " ").replace(/[^a-z0-9\s]/g, " ").replace(/\s+/g, " ").trim();
    var m = String(no || "").replace(/\s+/g, "").match(/(\d{4})\/(\d+)/);
    return { d: d, n: m ? m[1] + "/" + m[2] : String(no || "").trim() };
  }

  /* ==========================================================================
     4. YAPAY ZEKÂSIZ MOD & FETCH MASKELİ KORUMA
     ========================================================================== */
  function yapayZekasizMi() {
    try { return localStorage.getItem(YZ_KEY) === "1"; } catch (e) { return false; }
  }

  function yapayZekasizAyarla(acik) {
    try { localStorage.setItem(YZ_KEY, acik ? "1" : "0"); } catch (e) {}
    if (MASAUSTU) {
      origFetch("/api/v129/yapay-zekasiz", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ yapay_zekasiz: !!acik })
      }).catch(function () {});
    }
    yzUiGuncelle();
  }

  var origFetch = window.fetch.bind(window);
  window.__v130OrigFetch = origFetch;
  window.fetch = async function (input, init) {
    var url = typeof input === "string" ? input : (input && input.url ? input.url : "");
    var isGemini = /generativelanguage\.googleapis\.com/i.test(url);
    if (isGemini) {
      if (yapayZekasizMi()) {
        return new Response(JSON.stringify({
          error: { message: "Yapay Zekâsız Mod açık: Google Gemini'ye hiçbir veri gönderilmedi." }
        }), { status: 403, headers: { "Content-Type": "application/json" } });
      }
      // Yerel maskeleme; bu aşama başarısız olursa belge dışarı gönderilmez.
      var koruma = null;
      try {
        if (init && typeof init.body === "string") {
          var bodyObj = JSON.parse(init.body);
          if (bodyObj && Array.isArray(bodyObj.contents)) {
            koruma = await window.UYAP_V130.protectRequest(bodyObj, maskele, MASAUSTU);
            init = Object.assign({}, init, { body: JSON.stringify(bodyObj) });
          }
        }
      } catch (e) {
        return new Response(JSON.stringify({error:{message:"Belge yerelde maskelenemedi; yapay zekâya gönderilmedi. " + (e && e.message ? e.message : "")}}),
          {status:422,headers:{"Content-Type":"application/json"}});
      }
      if (koruma && koruma.gorsel) {
        var u = document.getElementById("v129GorselMaskeUyari");
        if (u) u.style.display = "block";
      }
      var resp = await origFetch(input, init);
      if (koruma && resp.ok && (koruma.aktif || Object.keys(koruma.harita).length > 0)) {
        var txt = await resp.clone().text();
        var restored;
        if (koruma.legacy) {
          try { restored = maskeCoz(txt, koruma.harita).veri; }
          catch (e) { return resp; }
        } else restored = window.UYAP_V130.restoreResponse(txt, koruma.harita);
        var headers = new Headers(resp.headers);
        headers.delete("content-length"); headers.delete("content-encoding");
        return new Response(restored, {status:resp.status,statusText:resp.statusText,headers:headers});
      }
      return resp;
    }
    var localResp = await origFetch(input, init);
    try {
      var path = new URL(url, location.href);
      if (MASAUSTU && path.origin === location.origin && init && String(init.method || "").toUpperCase() === "POST" &&
          /ocr|oku|gemini|belge|ilam|bono|takipler|qwen/i.test(path.pathname) &&
          /json/i.test(localResp.headers.get("content-type") || "")) {
        localResp.clone().json().then(function(d) { window.UYAP_V130.scan(d); }).catch(function() {});
      }
    } catch (e) {}
    return localResp;
  };


  /* ==========================================================================
     5. YEREL TAKİP ARŞİVİ (Masaüstü JSON + Mobil localStorage)
     ========================================================================== */
  function yerelArsivOku() {
    try {
      var a = JSON.parse(localStorage.getItem(ARSIV_KEY) || "[]");
      return Array.isArray(a) ? a : [];
    } catch (e) { return []; }
  }

  function yerelArsivYaz(arr) {
    try { localStorage.setItem(ARSIV_KEY, JSON.stringify((arr || []).slice(0, 300))); } catch (e) {}
  }

  async function arsivListele(sorgu) {
    if (MASAUSTU) {
      try {
        var r = await origFetch("/api/v129/arsiv?q=" + encodeURIComponent(sorgu || ""));
        var d = await r.json();
        if (d && d.ok && Array.isArray(d.kayitlar)) return d.kayitlar;
      } catch (e) {}
    }
    var list = yerelArsivOku();
    if (!sorgu || !sorgu.trim()) return list;
    var q = trFold(sorgu.trim());
    var qr = sorgu.replace(/\D/g, "");
    return list.filter(function (k) {
      var b = trFold(JSON.stringify(k));
      return b.indexOf(q) >= 0 || (qr.length >= 4 && JSON.stringify(k).replace(/\D/g, "").indexOf(qr) >= 0);
    });
  }

  async function arsivEkle(kayit) {
    var k = Object.assign({
      id: "ar_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6),
      tarih: new Date().toLocaleDateString("tr-TR") + " " + new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" }),
      takip_turu: "",
      alacakli: {},
      alacakli_vekili: "",
      borclular: [],
      borclu_vekili: "",
      toplam_alacak: 0,
      para_birimi: "TL",
      dayanak: "",
      icra_dairesi: "",
      icra_esas_no: "",
      ilama_dayali: false,
      ihtiyati_haciz_talebi: false
    }, kayit || {});
    var list = yerelArsivOku().filter(function (x) { return x.id !== k.id; });
    list.unshift(k);
    yerelArsivYaz(list);
    if (MASAUSTU) {
      try {
        await origFetch("/api/v129/arsiv", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(k) });
      } catch (e) {}
    }
    return k;
  }

  async function arsivSil(id) {
    yerelArsivYaz(yerelArsivOku().filter(function (x) { return x.id !== id; }));
    if (MASAUSTU) {
      try { await origFetch("/api/v129/arsiv-sil", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: id }) }); } catch (e) {}
    }
  }

  async function arsivTemizle() {
    yerelArsivYaz([]);
    if (MASAUSTU) {
      try { await origFetch("/api/v129/arsiv-sil", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ temizle: true }) }); } catch (e) {}
    }
  }

  /* ==========================================================================
     6. İHTİYATİ HACİZ TALEP DİLEKÇESİ (Word + PDF — Masaüstü & Mobil)
     ========================================================================== */
  function dilekceHtmlUret(v) {
    var sehir = (v.mahkeme_sehir || "").trim().toUpperCase();
    var no = (v.mahkeme_no || "").trim();
    var tur = v.mahkeme_turu === "Diğer" ? (v.mahkeme_diger || "Görevli Mahkeme") : (v.mahkeme_turu || "Asliye Ticaret Mahkemesi");
    var baslik = (sehir ? sehir + " " : "") + (no ? no + ". " : "NÖBETÇİ ") + tur.toUpperCase() + " HÂKİMLİĞİ'NE";
    var takipNo = ((v.icra_dairesi || "") + " " + (v.icra_esas_no || "")).trim();
    var al = v.alacakli || {};
    var alAd = al.ad || "—";
    var alDet = [al.tc || al.vkn || al.mersis || al.tc_vkn, al.adres].filter(Boolean).join(" · ");
    var borclular = (v.borclular && v.borclular.length) ? v.borclular : [{ ad: "—" }];
    var toplam = paraFmt(v.toplam_alacak || 0) + " " + (v.para_birimi || "TL");
    var dayanak = v.dayanak || v.takip_turu || "İcra takip dayanağı belge";
    var ilamMi = !!v.ilama_dayali || /ilam/i.test(v.takip_turu || "");
    var teminat = ilamMi
      ? "Alacağımız mahkeme ilamına dayandığından, 2004 sayılı İcra ve İflas Kanunu'nun 259/2. maddesi uyarınca ihtiyati haciz kararı verilebilmesi için teminat aranmaz."
      : "Alacağımızın niteliği ve dosyaya sunulan deliller göz önünde bulundurularak İİK m. 259 uyarınca takdir edilecek en düşük oranda teminat mukabilinde (veya mahkemenizce uygun görülmesi hâlinde teminatsız olarak) ihtiyati haciz kararı verilmesini talep ederiz.";

    var boHtml = borclular.map(function (b, i) {
      var et = borclular.length > 1 ? "KARŞI TARAF (BORÇLU " + (i + 1) + ")" : "KARŞI TARAF (BORÇLU)";
      var det = [b.tc || b.vkn || b.mersis || b.tc_vkn, b.adres].filter(Boolean).join(" · ");
      return '<p><b>' + et + ':</b> <span style="font-size:14pt;font-weight:800;color:#0f2a52">' + esc(b.ad || "—") + '</span>' + (det ? ' (' + esc(det) + ')' : '') + '</p>';
    }).join("");

    return '<div style="font-family:Calibri,Arial,sans-serif;font-size:11pt;line-height:1.55;color:#111">'
      + '<h2 style="text-align:center;color:#0f2a52;font-size:14pt;margin-bottom:4px">' + esc(baslik) + '</h2>'
      + '<p style="text-align:right;margin-top:0">' + new Date().toLocaleDateString("tr-TR") + '</p>'
      + '<p><b>İHTİYATİ HACİZ TALEP EDEN (ALACAKLI):</b> <span style="font-size:14pt;font-weight:800;color:#0f2a52">' + esc(alAd) + '</span>' + (alDet ? ' (' + esc(alDet) + ')' : '') + '</p>'
      + (v.alacakli_vekili ? '<p><b>VEKİLİ:</b> <span style="font-size:14pt;font-weight:800;color:#0f2a52">Av. ' + esc(v.alacakli_vekili) + '</span></p>' : '')
      + boHtml
      + (v.borclu_vekili ? '<p><b>BORÇLU VEKİLİ:</b> <span style="font-size:14pt;font-weight:800;color:#0f2a52">Av. ' + esc(v.borclu_vekili) + '</span></p>' : '')
      + '<p><b>KONU:</b> İİK m. 257 vd. uyarınca İhtiyati Haciz Talebimizden ibarettir. (Takip No: <b>' + esc(takipNo || "—") + '</b>)</p>'
      + '<p><b>AÇIKLAMALAR:</b></p>'
      + '<p>1. Müvekkil alacaklı <b>' + esc(alAd) + '</b> tarafından, karşı taraf borçlu(lar) aleyhine <b>' + esc(takipNo || "[İCRA TAKİP NO]") + '</b> sayılı dosya ile ' + esc(dayanak) + ' uyarınca <b>' + esc(toplam) + '</b> tutarlı alacak için icra takibi başlatılmıştır.</p>'
      + '<p>2. Borçlunun muaccel borcu ödemekten kaçındığı, malvarlığını kaçırma veya üçüncü kişilere devretme ihtimalinin bulunduğu nazara alındığında, alacağın tahsili tehlikeye girmektedir. 2004 sayılı İİK m. 257 vd. uyarınca ihtiyati haciz koşulları oluşmuştur.</p>'
      + '<p>3. ' + esc(teminat) + '</p>'
      + (v.gerekce ? '<p>4. <b>Olaya Özgü Ek Açıklama:</b> ' + esc(v.gerekce) + '</p>' : '')
      + '<p><b>HUKUKİ NEDENLER:</b> 2004 sayılı İİK m. 257, 258, 259, 261 ve ilgili mevzuat, HMK.</p>'
      + '<p><b>DELİLLER:</b> ' + esc(takipNo || "İcra takip") + ' dosyası, ' + esc(dayanak) + ', banka/tapu/trafik kayıtları ve her türlü yasal delil.</p>'
      + '<p><b>SONUÇ VE İSTEM:</b> Yukarıda arz ve izah edilen nedenlerle; ' + esc(takipNo || "[İCRA TAKİP NO]") + ' sayılı takip konusu ' + esc(toplam) + ' alacak ile işlemiş ve işleyecek faiz, vekâlet ücreti ve takip giderlerini karşılayacak miktarda borçlu(lar)ın taşınır ve taşınmaz malları ile üçüncü kişilerdeki hak ve alacakları (banka hesapları dâhil) üzerine İİK m. 257 vd. uyarınca <b>İHTİYATİ HACİZ KONULMASINA</b>, yargılama giderleri ile vekâlet ücretinin karşı tarafa yükletilmesine karar verilmesini saygıyla arz ve talep ederiz.</p>'
      + '<p style="text-align:right;margin-top:18px"><b>Alacaklı Vekili</b><br/><span style="font-size:13pt;font-weight:800;color:#0f2a52">' + esc(v.alacakli_vekili ? "Av. " + v.alacakli_vekili : alAd) + '</span></p>'
      + '<p style="font-size:9pt;color:#555;border-top:1px solid #ccc;padding-top:6px;margin-top:14px"><i>HATIRLATMA (İİK m. 261): İhtiyati haciz kararının verildiği tarihten itibaren 10 gün içinde icra dairesinden infazı istenmelidir; aksi hâlde karar kendiliğinden kalkar. Dilekçe gerekçesini olaya özgü olarak kontrol ediniz.</i></p>'
      + '</div>';
  }

  async function dilekceIndir(veri, fmt) {
    if (!((veri.icra_dairesi || "").trim() || (veri.icra_esas_no || "").trim())) {
      alert("Lütfen icra takip numarasını giriniz (İcra Dairesi ve Esas No).");
      return;
    }
    if (MASAUSTU) {
      var r = await origFetch("/api/v129/ihtiyati-haciz-belge", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.assign({}, veri, { format: fmt }))
      });
      if (!r.ok) { alert("Belge oluşturulamadı."); return; }
      var blob = await r.blob();
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = fmt === "pdf" ? "Ihtiyati_Haciz_Talep_Dilekcesi.pdf" : "Ihtiyati_Haciz_Talep_Dilekcesi.docx";
      a.click();
      return;
    }
    var html = dilekceHtmlUret(veri);
    if (fmt === "docx" || fmt === "doc") {
      var docStr = '<html xmlns:o="urn:schemas-microsoft-com:office:office" xmlns:w="urn:schemas-microsoft-com:office:word"><head><meta charset="utf-8"></head><body>' + html + '</body></html>';
      var b = new Blob(["\ufeff" + docStr], { type: "application/msword" });
      var a2 = document.createElement("a");
      a2.href = URL.createObjectURL(b);
      a2.download = "Ihtiyati_Haciz_Talep_Dilekcesi.doc";
      a2.click();
    } else {
      var w = window.open("", "_blank");
      if (w) {
        w.document.write('<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>İhtiyati Haciz Talep Dilekçesi</title></head><body>' + html + '<script>window.onload=function(){window.print();}<\/script></body></html>');
        w.document.close();
      }
    }
  }

  /* ==========================================================================
     7. UI ENTEGRASYONU (Masaüstü & Mobil Ortak)
     ========================================================================== */
  function maskeNotuYerlestir() {
    if (document.getElementById("v129MaskeNotu")) return;
    var span = document.createElement("span");
    span.id = "v129MaskeNotu";
    span.title = "🛡️ Maskeleme aktif: UDF ve metinli PDF'lerde isimler, TC, VKN, MERSİS, IBAN, telefon ve adres; fotoğraf ve taranmış belgeler maskelenmeden görüntü olarak gönderilir.";
    span.style.cssText = "display:inline-block;font-size:11.5px;font-weight:700;padding:3px 8px;border-radius:8px;line-height:1.3;max-width:100%";
    var rozet = document.getElementById("geminiRozet");
    if (rozet && rozet.parentNode) {
      span.style.marginLeft = "6px";
      rozet.parentNode.insertBefore(span, rozet.nextSibling);
    } else {
      var hdr = document.querySelector("header");
      if (hdr) {
        span.style.display = "block";
        span.style.width = "100%";
        span.style.marginTop = "6px";
        hdr.style.flexWrap = "wrap";
        hdr.appendChild(span);
      }
    }
  }

  function yzUiGuncelle() {
    var acik = yapayZekasizMi();
    var btn = document.getElementById("v129YzToggleBtn");
    if (btn) {
      btn.textContent = acik ? "🔒 Yapay Zekâsız Mod: AÇIK" : "🛡️ Yapay Zekâ: AÇIK (Maskeli)";
      btn.style.background = acik ? "#991b1b" : "#1e3a8a";
      btn.style.color = "#fff";
    }
    var ban = document.getElementById("v129YzBanner");
    if (ban) ban.style.display = acik ? "block" : "none";
    maskeNotuYerlestir();
    var not = document.getElementById("v129MaskeNotu");
    if (not) {
      if (acik) {
        not.textContent = "🔒 Yapay Zekâsız Mod: hiçbir belge dışarı gönderilmez";
        not.removeAttribute("aria-label");
        not.title = not.textContent;
        not.style.background = "#fef2f2";
        not.style.color = "#991b1b";
        not.style.border = "1px solid #dc2626";
      } else {
        not.textContent = "🛡️ Maskeleme aktif (UDF / metinli PDF): isimler, kimlik, iletişim ve adres";
        not.title = "🛡️ Maskeleme aktif: UDF ve metinli PDF'lerde isimler, TC, VKN, MERSİS, IBAN, telefon ve adres; fotoğraf ve taranmış belgeler maskelenmeden görüntü olarak gönderilir.";
        not.setAttribute("aria-label", "🛡️ Maskeleme aktif: UDF ve metinli PDF'lerde isimler, TC, VKN, MERSİS, IBAN, telefon ve adres; fotoğraf ve taranmış belgeler maskelenmeden görüntü olarak gönderilir.");
        not.style.background = "#ecfdf5";
        not.style.color = "#065f46";
        not.style.border = "1px solid #10b981";
      }
    }
  }

  function ustCubukEkle() {
    if (document.getElementById("v129YzBar")) return;
    var bar = document.createElement("div");
    bar.id = "v129YzBar";
    bar.style.cssText = "max-width:1100px;margin:8px auto 4px;padding:8px 12px;background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;font-size:13px";
    bar.innerHTML =
      '<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">'
      + '<button type="button" id="v129YzToggleBtn" style="border:none;border-radius:8px;padding:6px 12px;font-weight:700;cursor:pointer;font-size:12.5px">🛡️ Yapay Zekâ: AÇIK (Maskeli)</button>'
      + '<span style="color:#334155">UDF ve metinli PDF: isimler, TC/VKN/MERSİS/IBAN, telefon ve adres yapay zekâya gitmeden maskelenir.</span>'
      + '</div>'
      + '<div id="v129YzBanner" style="display:none;width:100%;padding:7px 10px;background:#fef2f2;border:1.5px solid #dc2626;border-radius:8px;color:#991b1b;font-weight:700">'
      + '🔒 Yapay Zekâsız Mod AÇIK: Hiçbir belge Google Gemini\'ye gönderilmez; yalnızca yerel okuma (UDF/metinli PDF) ve manuel giriş kullanılır.</div>'
      + '<div id="v129GorselMaskeUyari" style="display:none;width:100%;padding:6px 10px;background:#fffbeb;border:1px solid #d97706;border-radius:8px;color:#92400e;font-size:12px">'
      + '⚠️ Bilgi: Fotoğraf/taranmış görüntü dosyaları piksel olarak gönderildiğinden görüntü içi otomatik maskelenemez; tam gizlilik için UYAP .udf dosyası yükleyin veya Yapay Zekâsız Modu açın.</div>';

    var hedef = document.querySelector("header") || document.querySelector(".ust") || document.body.firstElementChild;
    if (hedef && hedef.parentNode) hedef.parentNode.insertBefore(bar, hedef.nextSibling);
    else document.body.insertBefore(bar, document.body.firstChild);

    document.getElementById("v129YzToggleBtn").addEventListener("click", function () {
      yapayZekasizAyarla(!yapayZekasizMi());
    });
    yzUiGuncelle();
  }

  function udfAcceptGenislet() {
    document.querySelectorAll('input[type="file"]').forEach(function (inp) {
      var acc = inp.getAttribute("accept") || "";
      if (acc && acc.toLowerCase().indexOf(".udf") < 0) {
        inp.setAttribute("accept", acc + ",.udf");
      }
    });
  }

  /* ---- İlam Paneli: Otomatik Taraf Tespiti + İtirazın İptali %20 Tazminat & Ödeme Emri ---- */
  var sonIlamVerisi = null;
  var sonOdemeEmri = null;

  function ilamV129PanelEkle() {
    var ilamAlani = document.getElementById("ilamAlani") || document.getElementById("ilamKart") || document.getElementById("ilamBolum");
    if (!ilamAlani || document.getElementById("v129IlamPanel")) return;
    var p = document.createElement("div");
    p.id = "v129IlamPanel";
    p.style.cssText = "margin:12px 0;padding:12px 14px;background:#f8fafc;border:1.5px solid #93c5fd;border-radius:10px";
    p.innerHTML =
      '<div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px">'
      + '<div><span id="v129TarafRozet" style="display:inline-block;padding:4px 10px;border-radius:999px;background:#dbeafe;color:#1e3a8a;font-weight:800;font-size:13px">Müvekkiliniz: İlam yüklenince otomatik tespit edilir</span></div>'
      + '<div style="display:flex;gap:6px">'
      + '<button type="button" id="v129BtnDavaci" style="padding:5px 12px;border-radius:8px;border:1.5px solid #1d4ed8;background:#fff;color:#1d4ed8;font-weight:700;cursor:pointer">Davacı</button>'
      + '<button type="button" id="v129BtnDavali" style="padding:5px 12px;border-radius:8px;border:1.5px solid #1d4ed8;background:#fff;color:#1d4ed8;font-weight:700;cursor:pointer">Davalı</button>'
      + '</div></div>'
      + '<div id="v129TarafUyari" style="display:none;padding:8px 10px;background:#fef3c7;border:1.5px solid #d97706;border-radius:8px;color:#92400e;font-weight:700;font-size:13px;margin-bottom:8px"></div>'
      + '<div id="v129KalemYokUyari" style="display:none;padding:8px 10px;background:#fee2e2;border:1.5px solid #dc2626;border-radius:8px;color:#991b1b;font-weight:700;font-size:13px;margin-bottom:8px"></div>'
      + '<details id="v129ItirazKutu" style="margin-top:8px;padding:10px 12px;background:#fff;border:1.5px solid #f59e0b;border-radius:8px">'
      + '<summary style="font-weight:800;color:#92400e;cursor:pointer;font-size:13.5px">⚖️ İtirazın İptali %20 Tazminat & Ödeme Emri Yükle (UDF / PDF / Fotoğraf)</summary>'
      + '<div id="v129OeUyari" style="margin:8px 0;padding:8px 10px;background:#fffbeb;border-left:4px solid #d97706;font-weight:700;color:#92400e;font-size:13px">'
      + 'Lütfen ödeme emrini yükleyin; tazminatın hesaplanacağı asıl alacak ödeme emrinden alınacak.</div>'
      + '<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px">'
      + '<input type="file" id="v129OeDosya" accept=".udf,.pdf,image/*" style="font-size:13px"/>'
      + '<button type="button" id="v129OeOkuBtn" style="padding:6px 12px;border-radius:8px;border:none;background:#1e3a8a;color:#fff;font-weight:700;cursor:pointer">Ödeme Emrini Oku</button>'
      + '</div>'
      + '<div id="v129OeSonuc" style="display:none;padding:10px;background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;font-size:13px"></div>'
      + '</details>';

    var ilk = ilamAlani.querySelector(".sekmeYukleKutu") || ilamAlani.firstElementChild;
    if (ilk && ilk.nextSibling) ilamAlani.insertBefore(p, ilk.nextSibling);
    else ilamAlani.appendChild(p);

    document.getElementById("v129BtnDavaci").addEventListener("click", function () { ilamTarafUygula("davaci"); });
    document.getElementById("v129BtnDavali").addEventListener("click", function () { ilamTarafUygula("davali"); });
    document.getElementById("v129OeOkuBtn").addEventListener("click", odemeEmriYukleVeOku);
  }

  function mobilIlamTarafBelirle(d) {
    if (MASAUSTU || !d) return;
    var v = {};
    try { v = JSON.parse(localStorage.getItem("uyap_pwa_vekil_v1") || "null") || {}; } catch(e) {}
    var ad = v.adsoyad || ((v.ad || "") + " " + (v.soyad || ""));
    function esles(liste) {
      if (!liste) return [];
      if (!Array.isArray(liste)) liste = [liste];
      return liste.filter(function(x) {
        var n = typeof x === "string" ? x : (x && (x.ad_soyad || x.ad || x.isim)) || "";
        return ad && avukatEslesir(ad,n);
      });
    }
    var dav = esles(d.davaci_vekilleri || d.davaci_vekili).length > 0;
    var dal = esles(d.davali_vekilleri || d.davali_vekili).length > 0;
    if (dav !== dal) {
      d.muvekkil_taraf = dav ? "davaci" : "davali";
      d.tespit_durumu = "otomatik";
    } else if (dav && dal) {
      d.muvekkil_taraf = "";
      d.tespit_durumu = "iki_tarafta";
      d.taraf_uyari = "Kayıtlı avukat her iki tarafta da görülüyor; tarafı seçin.";
    } else if (typeof d.muvekkil_taraf === "string" && ["davaci","davali"].indexOf(d.muvekkil_taraf) >= 0) {
      d.tespit_durumu = d.tespit_durumu || "otomatik";
    }
  }


  /* ==================== v1.32.0: İlamdan doğrudan itirazın iptali tazminatı ==================== */
  var P132 = {"para": "(?<![\\d.,])(\\d{1,3}(?:\\.\\d{3})+(?:,\\d{1,2})?|\\d+(?:,\\d{1,2})?|\\d+\\.\\d{1,2})\\s*(?:tl\\b|₺|turk lirasi)", "asil": "(?:asil\\s+alac\\w*|asil\\s+borc\\w*|ana\\s*para\\w*)", "cikis": "(?:takip\\s+cikis\\w*|takibin\\s+cikis\\w*|toplam\\s+takip\\w*|takip\\s+toplam\\w*|toplam\\s+alac\\w*|takip\\s+tutar\\w*|takip\\s+miktar\\w*|takibe\\s+konu\\s+toplam\\w*)", "iptal": "(?:iptal\\s+edilen(?:\\s+(?:kis\\w*|tutar\\w*|miktar\\w*|alac\\w*))?|kabul\\s+edilen(?:\\s+(?:kis\\w*|tutar\\w*|miktar\\w*|alac\\w*))?)", "taz": "(?:inkar|kotu\\s*niyet)\\w*\\s+tazminat\\w*", "oran": "(?:%|\\byuzde\\s*)\\s*(\\d{1,2}(?:[.,]\\d+)?)", "suphe": "(?:[\\d.,]*[?…]+[\\d.,?…]*|\\b[x*]{2,}\\b|\\[\\s*okunamadi\\s*\\])\\s*(?:tl\\b|₺)", "prefix_tail": "(?:\\s+(?:tutari|miktari|bedeli|toplami|olan|ise|olarak|de|da|toplam))*\\s*[:=\\-]?\\s*\\(?\\s*(?:toplam\\s*)?$"};
  var NUM132 = ["takip_asil_alacak","takip_cikisi","iptal_edilen_tutar","tazminat_tutar"];
  function f132(s) { return trFold(s == null ? "" : String(s)).replace(/â/g,"a").replace(/î/g,"i").replace(/û/g,"u"); }
  function rx132(p, flags) { return new RegExp(p, flags || ""); }
  function has132(p, s) { return rx132(p).test(s || ""); }
  function rep132(s, p, v) { return String(s).replace(rx132(p,"g"),v); }
  function all132(p, s) { return Array.from(String(s).matchAll(rx132(p,"g"))); }
  function rnd132(n) { return Math.round((Number(n)+Number.EPSILON)*100+0.00000001)/100; }
  function n132(v) {
    if(v==null||typeof v==="boolean")return 0;
    if(typeof v==="number")return isFinite(v)?Math.max(0,v):0;
    var t=String(v).trim();
    if(!t||/\[[A-Z_]+(?:_\d+)?\]|\?/.test(t))return 0;
    t=t.replace(/TL|₺|\s/g,"").replace(/[^0-9.,\-]/g,"");
    if(!t)return 0;
    if(t.indexOf(",")>=0&&t.indexOf(".")>=0)t=t.lastIndexOf(",")>t.lastIndexOf(".")?t.replace(/\./g,"").replace(",","."):t.replace(/,/g,"");
    else if(t.indexOf(",")>=0){var a=t.split(",");t=a[a.length-1].length===2?a.join(""):t.replace(/,/g,"");}
    else if((t.match(/\./g)||[]).length>1)t=t.replace(/\./g,"");
    else if(t.indexOf(".")>=0&&t.split(".")[1].length===3)t=t.replace(".","");
    var n=parseFloat(t);return isFinite(n)?Math.max(0,n):0;
  }
  function doubtful132(v) {
    if(v==null||typeof v==="boolean")return false;
    if(typeof v==="number")return v<0;
    var t=String(v).trim();return !!t&&!/^[\d.,\s%]+(?:TL|tl|₺)?$/.test(t);
  }
  function uniq132(a){return Array.from(new Set(a)).sort();}
  function clone132(a){return JSON.parse(JSON.stringify(a));}

  function split132(text) {
    var t=String(text||"").replace(/\r/g,"").replace(/(?<=[,;:])[ \t]+(?=\d{1,2}\s*[-)]\s)/g,"\n");
    var blocks=[],out=[];
    t.split("\n").forEach(function(line){
      line=line.trim();if(!line)return;
      var yeni=/^(?:\d{1,2}\s*[-)]\s|\d{1,2}\.\s+[A-ZÇĞİÖŞÜ(]|[a-zçğıöşü]\)\s|[-•]\s)/.test(line);
      var baslik=/^[A-ZÇĞİÖŞÜ ]{2,30}\s*:/.test(line)||/^[Hh]\s*[Üü]\s*[Kk]\s*[Üü]\s*[Mm]$/.test(line);
      if(blocks.length&&!yeni&&!baslik&&!/[,;:.!?]$/.test(blocks[blocks.length-1]))blocks[blocks.length-1]+=" "+line;
      else blocks.push(line);
    });
    blocks.forEach(function(b){
      var merged=[];
      b.split(/(?<=[.!?;])\s+(?=[A-ZÇĞİÖŞÜ\[])/).forEach(function(p){
        if(merged.length&&/(?:\b\d+\.|\b[A-ZÇĞİÖŞÜ]\.|\b(?:Ltd|Şti|Sti|Av|Md)\.)$/i.test(merged[merged.length-1]))merged[merged.length-1]+=" "+p;
        else merged.push(p);
      });
      merged.forEach(function(p){
        var cur="";
        p.split(/(?<=,)\s+/).forEach(function(a){
          cur=cur?(cur+" "+a).trim():a;
          if(/(?:iptaline|devamina|verilmesine|reddine|tahsiline|odenmesine|alinmasina|kabulune|edildi)\s*,$/.test(f132(cur))){out.push(cur);cur="";}
        });
        if(cur)out.push(cur);
      });
    });
    return out;
  }
  function side132(c){
    if(/davacidan\s+alinarak\s+davaliya|davali\s+lehine|davaliya\s+(?:verilmesine|odenmesine|odeme)/.test(c))return "davali";
    if(/davalidan\s+alinarak\s+davaciya|davaci\s+lehine|davaciya\s+(?:verilmesine|odenmesine|odeme)/.test(c))return "davaci";
    return "";
  }
  function hukumIndex132(bs){
    var h=-1;
    bs.forEach(function(b,i){if(/^h\s*u\s*k\s*u\s*m\b/.test(f132(b))&&b.length<40)h=i;});
    if(h<0)bs.forEach(function(b,i){if(/\bh\s*u\s*k\s*u\s*m\s*:/.test(f132(b)))h=i;});
    return h;
  }

  function v132Cikar(text){
    if(!text)return {};
    var f=f132(text);
    if(!/itirazin\s+iptali|itirazin[\s\S]{0,60}iptaline|takibin\s+devamina|icra\s+inkar\s+tazminat|kotu\s*niyet\s+tazminat/.test(f))return {};
    var bs=split132(text),hi=hukumIndex132(bs),hf=f132((hi>=0?bs.slice(hi):bs).join("\n"));
    var kismi=/kismen\s+kabul|davanin\s+kismen/.test(hf);
    var ret=/davasinin\s+reddine|davanin\s+reddine/.test(hf)&&!kismi&&!/kabulune/.test(hf);
    var aday={},sup=[],oran=0,turu="",lehineTaz="",red=false,matTur="",other=[];
    NUM132.forEach(function(k){aday[k]=[];});
    function add(k,v,p){if(v>0)aday[k].push([p,v]);}
    function label(x){
      if(has132("^(?:"+P132.iptal+")",x))return "iptal_edilen_tutar";
      if(has132("^(?:"+P132.cikis+")",x))return "takip_cikisi";
      if(has132("^(?:"+P132.asil+")",x))return "takip_asil_alacak";
      return "";
    }
    bs.forEach(function(b,i){
      var c=f132(b),h=hi<0||i>=hi,ms=all132(P132.para,c);
      if(has132(P132.suphe,c)&&/alac|takip|tazminat|itiraz|kabul edilen/.test(c))
        sup.push(has132(P132.taz,c)?"tazminat_tutar":has132(P132.cikis,c)?"takip_cikisi":h&&/iptal|devamina|kabul edilen/.test(c)?"iptal_edilen_tutar":"takip_asil_alacak");
      var side=side132(c);
      function ctx(j){
        var m=ms[j],end=m.index+m[0].length;
        var before=c.slice(j?ms[j-1].index+ms[j-1][0].length:0,m.index);
        var after=c.slice(end,j+1<ms.length?ms[j+1].index:c.length);
        return {before:before,after:after,ek:after.replace(/^\s*['’][a-z]+/,"").trim(),v:n132(m[1])};
      }
      if(has132(P132.taz,c)&&h){
        if(/tazminat\w*.{0,70}(?:reddine|reddedilmesine|yer olmadigina|yer olmadigi)|(?:inkar|kotu\s*niyet).{0,100}(?:reddine)/.test(c)){red=true;return;}
        var tur=/kotu\s*niyet/.test(c)?"kotu_niyet":"icra_inkar";
        if(hi<0&&/talep et|istemis|dava dilekces/.test(c)&&!/verilmesine|tahsiline|odenmesine|hukmedilmesine/.test(c))return;
        var first=!turu;
        if(first){turu=tur;lehineTaz=side||(tur==="kotu_niyet"?"davali":"davaci");}
        var rm=rx132(P132.oran).exec(c),rate=rm?parseFloat(rm[1].replace(",",".")):0;
        if(first&&rate)oran=rate;
        if(first){if(has132(P132.cikis,c))matTur="takip_cikisi";else if(has132(P132.asil,c))matTur="asil_alacak";}
        var second=0;
        ms.forEach(function(m,j){
          var x=ctx(j),et=label(x.ek),tip;
          var explicitAfter=/^(?:(?:tutarinda|miktarinda|bedelli)\s+)?(?:icra\s*)?(?:inkar|kotu\s*niyet|tazminat)/.test(x.ek);
          var explicitBefore=/tazminat\w*\s*(?:olarak|:|=|tutari|miktari)?\s*[:=]?\s*$/.test(x.before)||/(?:%|yuzde).{0,45}(?:olan|karsiligi|tekabul eden|esdegeri)\s*$/.test(x.before);
          if(explicitAfter||explicitBefore)tip="tazminat_tutar";
          else if(has132(P132.oran,x.after))tip="matrah";
          else if(et||/^(?:uzerinden|uzerine|kismi|kisim|tutari|tutar|miktar|alacag|yonunden)/.test(x.ek))tip="matrah";
          else if(!rate)tip="tazminat_tutar";
          else if(/(?:%|yuzde).{0,45}(?:hesaplanan|hesaplanacak)\s*$/.test(x.before))tip="tazminat_tutar";
          else tip="matrah";
          if(!first){if(tip==="tazminat_tutar")second=x.v;return;}
          if(tip==="tazminat_tutar")add(tip,x.v,100);
          else if(et==="takip_asil_alacak"||et==="takip_cikisi"){
            if(kismi&&tur==="icra_inkar")add("iptal_edilen_tutar",x.v,95);else add(et,x.v,90);
          }else add("iptal_edilen_tutar",x.v,95);
        });
        if(!first){
          var amount=second||(rate&&ms.length?rnd132(n132(ms[0][1])*rate/100):0);
          if(amount)other.push({tur_kodu:tur==="kotu_niyet"?"9227":"9472",ad:tur==="kotu_niyet"?"Kötü Niyet Tazminatı":"İcra İnkâr Tazminatı",tutar:amount,taraf:side||(tur==="kotu_niyet"?"davali":"davaci"),aciklama:b.slice(0,240)});
        }
        return;
      }
      ms.forEach(function(m,j){
        var x=ctx(j),et=label(x.ek),v=x.v;
        if(!et){var em=/^(?:lik|luk|nin|nun|in|un)\s+(.+)/.exec(x.ek);if(em)et=label(em[1]);}
        if(!et){
          var pm=rx132("("+[P132.iptal,P132.cikis,P132.asil].join("|")+")"+P132.prefix_tail).exec(x.before);
          if(pm)et=label(pm[1]);
        }
        if(/^(?:islemis\s+)?(?:faiz|vekalet|yargilama|harc|masraf|manevi|maddi)/.test(x.ek))return;
        if(/(?:islemis\s+)?(?:faiz|veka\w*\s+ucreti|yargilama\s+gider\w*|harc\w*)\s*[:=]?\s*$/.test(x.before))return;
        if(h&&/reddine|reddedilen/.test(c)&&!/iptaline|devamina/.test(c)){
          if((et==="takip_asil_alacak"||et==="takip_cikisi")&&!/reddedilen|fazlaya/.test(c))add(et,v,40);
          return;
        }
        if(h&&!ret&&/iptaline|devamina|kabulune|kabul\s+edilen/.test(c)){
          if((et==="takip_asil_alacak"||et==="takip_cikisi")&&!kismi)add(et,v,70);
          else add("iptal_edilen_tutar",v,et==="iptal_edilen_tutar"||kismi?90:80);
          return;
        }
        if(et){if(et==="iptal_edilen_tutar"&&!h)return;add(et,v,!h?60:50);return;}
        if(!h||hi<0){
          if(/icra\s+takib|takip\s+basla|takibe\s+gec|takip\s+yap|ilamsiz\s+takip|takip\s+taleb|takibe\s+konu/.test(c)){
            if(!/vekalet|yargilama|harc|tazminat/.test(x.before.slice(-35)+x.after.slice(0,25))){
              var total=/toplam\s*$/.test(x.before)||/^toplam/.test(x.ek);
              add(total?"takip_cikisi":"takip_asil_alacak",v,30);
            }
          }
        }
      });
    });
    var out={};
    NUM132.forEach(function(k){
      var vals=aday[k];out[k]=0;
      if(vals.length){
        var best=Math.max.apply(null,vals.map(function(v){return v[0];}));
        var chosen=vals.filter(function(v){return v[0]===best;});
        out[k]=chosen[0][1];
        if(chosen.some(function(v){return Math.abs(v[1]-out[k])>.01;}))sup.push(k);
      }
    });
    var icra="",dosya="";
    var stop="davaci davacinin davalinin davali alacakli alacaklinin borclu borclunun muvekkil muvekkilin muvekkilim ve ile ayrica tarafindan mahkeme mahkemenin ilgili dayanak dava davanin icra dairesi mudurlugu t.c. tc bu soz konusu konu uyarinca davaci, hakkinda aleyhine lehine dosya dosyasi".split(" ");
    var offices=all132("\\bicra\\s+(?:mudurlug\\w*|daires\\w*|mud\\.)(?:['’][a-z]+)?",f);
    for(var oi=0;oi<offices.length;oi++){
      var o=offices[oi],oe=o.index+o[0].length,ls=o.index?text.lastIndexOf("\n",o.index-1)+1:0;
      var toks=Array.from(text.slice(ls,o.index).matchAll(/\S+/g)),idx=toks.length-1;
      if(idx<0)continue;
      var si=idx+1;
      if(/^\d{1,2}\.?$/.test(toks[idx][0])){si=idx;idx--;}
      if(idx<0)continue;
      var tok=toks[idx][0],ft=f132(tok);
      if(!/^[A-Za-zÇĞİÖŞÜçğıöşü]+$/.test(tok)||stop.indexOf(ft)>=0)continue;
      si=idx;
      if(idx>0&&"istanbul ankara izmir konya bursa antalya adana mersin kocaeli diyarbakir".split(" ").indexOf(f132(toks[idx-1][0]))>=0&&ft!=="merkez")si=idx-1;
      var cand=text.slice(ls+toks[si].index,oe);
      cand=cand.replace(/['’](?:nin|nın|nun|nün|in|ın|un|ün)$/i,"").replace(/(Müdürlüğü|Dairesi)n[ıiuü]n$/i,"$1").replace(/(MÜDÜRLÜĞÜ|DAİRESİ)N[İI]N$/,"$1");
      var dn=/^[\s:,]*(?:(?:dosya|esas)\s*(?:no|numarasi)?\s*[:.]?\s*)?(\d{4}\s*\/\s*\d+)/.exec(f.slice(oe,oe+100));
      if(dn){icra=cand.replace(/\s+/g," ").trim();dosya=dn[1].replace(/\s+/g,"")+" E.";break;}
      if(!icra)icra=cand.replace(/\s+/g," ").trim();
    }
    if(icra&&!dosya){
      var dm=/^\s*(?:icra\s+)?(?:dosya|takip)\s*(?:no|numarasi)\s*[:.]?\s*(\d{4}\s*\/\s*\d+)/m.exec(f);
      if(dm)dosya=dm[1].replace(/\s+/g,"")+" E.";
    }
    Object.assign(out,{itirazin_iptali_mi:true,takip_icra_dairesi:icra,takip_dosya_no:dosya,tazminat_matrah_turu:matTur,tazminat_reddedildi:!!(red&&!turu),itiraz_supheli_alanlar:uniq132(sup),_v132_diger_tazminatlar:other});
    if(turu){Object.assign(out,{tazminat_turu:turu,tazminat_lehine:lehineTaz,tazminat_orani:oran||20});if(oran)out._v132_oran_acik=true;}
    else if(red)Object.assign(out,{tazminat_turu:"",tazminat_lehine:""});

    function field(p){var m=rx132(p).exec(text);return m?m[1].trim():"";}
    function lineField(names){
      var lines=String(text).split(/\r?\n/),result="";
      lines.forEach(function(line){
        var m=/^\s*([^:：]{2,35})\s*[:：]\s*(.*)$/.exec(line);
        if(m&&!result&&names.indexOf(f132(m[1]).replace(/\s+/g," ").trim())>=0)result=m[2].trim();
      });
      return result;
    }
    function numberField(names){return (lineField(names).match(/\d{4}\s*\/\s*\d+/)||[""])[0].replace(/\s+/g,"");}
    function dateField(names){return (lineField(names).match(/\d{2}[./]\d{2}[./]\d{4}/)||[""])[0].replace(/\./g,"/");}
    out.karar_tarihi=dateField(["karar tarihi"]);out.dava_tarihi=dateField(["dava tarihi"]);
    out.mahkeme=(String(text).match(/[^\n]*MAHKEMES[İI][^\n]*/)||[""])[0].trim();
    out.esas_no=numberField(["esas no"]);out.karar_no=numberField(["karar no"]);
    out.dava_turu="İtirazın İptali";out.hukum_sonucu=kismi?"kismen_kabul":ret?"ret":"tam_kabul";
    out.davaci={};out.davali={};out.davaci_vekilleri=[];out.davali_vekilleri=[];
    var current="";
    String(text).split(/\r?\n/).forEach(function(line){
      var m=/^\s*([^:：]{2,35})\s*[:：]\s*(.*)$/.exec(line);if(!m)return;
      var key=f132(m[1]).trim(),val=m[2].trim();
      if(/^(davaci|davacilar|davali|davalilar)$/.test(key)){
        current=key.indexOf("davali")===0?"davali":"davaci";
        out[current]={ad:val.replace(/\s*\((?:t\.?c\.?|vkn|mersis).*$/i,"").trim(),tip:/a\.ş|ltd|şti|şirket/i.test(val.toLocaleLowerCase("tr-TR"))?"kurum":"kisi",kimlik:"",adres:""};
      }else{
        var named=/^(davaci|davali)\s+(?:vekili|vekilleri)$/.exec(key);
        var who=named?named[1]:/^(vekili|vekil|vekilleri|avukat|avukati)$/.test(key)?current:"";
        if(who)out[who+"_vekilleri"].push({ad_soyad:val.replace(/^Av\.?\s*/i,"")});
      }
    });
    out.kalemler=[];
    (hi>=0?bs.slice(hi+1):bs).forEach(function(b){
      var c=f132(b),side=side132(c);
      if(!side&&/davali\s+kendisini\s+vekille/.test(c))side="davali";
      if(!side||has132(P132.taz,c)||/reddine|yer olmadigina|hazineye/.test(c))return;
      var mm=all132(P132.para,c);if(!mm.length)return;
      var kod="",ad="";
      if(/vekalet\s+ucret/.test(c)){kod="7188";ad=side==="davali"?"Karşı Vekalet Ücreti":"Mahkeme Vekalet Ücreti";}
      else if(/yargilama\s+gider/.test(c)){kod="8709";ad="Yargılama Gideri";}
      else if(/manevi/.test(c)){kod="12032";ad="Manevi Tazminat";}
      else if(/maddi/.test(c)){kod="12800";ad="Maddi Tazminat";}
      else if(/tazminat/.test(c)){kod="10496";ad="Diğer Tazminat";}
      else if(/harc/.test(c)&&/verilmesine|odenmesine/.test(c)){kod="8732";ad="Harç";}
      if(kod)out.kalemler.push({tur_kodu:kod,ad:ad,tutar:n132(mm[0][1]),taraf:side,lehine:side,aleyhine:side==="davali"?"davaci":"davali",brut_mu:false,faiz_turu:"yasal",faiz_baslangic:out.karar_tarihi,aciklama:b.slice(0,240)});
    });
    return out;
  }


  function code132(k){
    var kod=String(k.tur_kodu||k.kod||"7172").trim(),ad=f132(k.ad);
    if(kod==="7172"){
      if(ad.indexOf("vekalet")>=0)return "7188";
      if(/yargilama gider|yargi gider/.test(ad))return "8709";
      if(ad.indexOf("inkar tazminat")>=0)return "9472";
      if(/kotu\s*niyet/.test(ad))return "9227";
      if(ad.indexOf("manevi tazminat")>=0)return "12032";
      if(ad.indexOf("maddi tazminat")>=0)return "12800";
      if(ad.trim()==="harc")return "8732";
    }
    return kod;
  }
  function normCase132(d,n){return icraDosyaNorm(String(d||"").replace(/^\s*\d{1,2}\s*[-)]\s*/,""),n);}
  function baseExists132(d){return !!(d&&NUM132.some(function(k){return n132(d[k])>0;}));}
  function itemSide132(k){return String(k.lehine||k.taraf||"davaci");}

  function v132Hesapla(ilam,odeme,taraf){
    ilam=ilam||{};var oe=odeme||{},oeVar=Object.keys(oe).length>0;
    taraf=taraf||ilam.muvekkil_taraf||"";
    var lh=ilam.tazminat_lehine||(ilam.hukum_sonucu==="ret"?"davali":"davaci");
    var tur=ilam.tazminat_turu||(lh==="davali"?"kotu_niyet":"icra_inkar"),oran=n132(ilam.tazminat_orani)||20;
    var a=normCase132(ilam.takip_icra_dairesi,ilam.takip_dosya_no),b=normCase132(oe.icra_dairesi,oe.dosya_no);
    var res={ok:true,uygulanabilir:true,dosya_no_uyusmazlik:false,dosya_no_uyari:"",tutar_uyusmazlik:false,tutar_uyari:"",asil_alacak_eklenmedi_uyari:"Asıl alacak mevcut icra dosyasında takibin devamıyla tahsil edileceğinden yeni takibe eklenmedi (tahsilde tekerrür koruması)."};
    if(oeVar){
      if(!a.n||!b.n){res.dosya_no_uyusmazlik=true;res.dosya_no_uyari="İlamdaki veya ödeme emrindeki icra dosya numarası okunamadı! Lütfen aynı dosya olduğunu doğrulayıp onaylayın.";}
      else if(a.n!==b.n||(a.d&&b.d&&a.d.indexOf(b.d)<0&&b.d.indexOf(a.d)<0)){
        res.dosya_no_uyusmazlik=true;res.dosya_no_uyari="DİKKAT — DOSYA NUMARASI UYUŞMAZLIĞI! İlam: "+(ilam.takip_icra_dairesi||"")+" "+(ilam.takip_dosya_no||"")+" ≠ Ödeme Emri: "+(oe.icra_dairesi||"")+" "+(oe.dosya_no||"")+". Devam etmeden önce kontrol edin.";
      }
    }
    if(ilam.tazminat_reddedildi||(taraf&&lh&&taraf!==lh)){
      res.uygulanabilir=false;res.kalem=null;
      res.neden=ilam.tazminat_reddedildi?"İlamda tazminat talebi reddedilmiştir; tazminat kalemi eklenmedi.":"Tazminat müvekkiliniz lehine değil, karşı taraf lehine hükmedilmiştir.";
      return res;
    }
    var oa=n132(oe.asil_alacak),ot=n132(oe.toplam_alacak),ip=n132(ilam.iptal_edilen_tutar),tz=n132(ilam.tazminat_tutar),ia=n132(ilam.takip_asil_alacak),ic=n132(ilam.takip_cikisi);
    var im=(ilam.tazminat_matrah_turu==="asil_alacak"&&ia)?ia:(ilam.tazminat_matrah_turu==="takip_cikisi"&&ic)?ic:(ic||ia);
    var matrah=0,tutar=0,kaynak="",sup=(oe.supheli_alanlar||[]).slice();
    function warn(s){res.tutar_uyusmazlik=true;res.tutar_uyari=s;}
    if(tz>0){
      kaynak="ilam_acik_tazminat";tutar=rnd132(tz);matrah=rnd132(ip||im||oa);
      if(oa>0&&Math.abs(tutar-rnd132(oa*oran/100))>1)warn("İlamdaki açık tazminat tutarı ("+paraFmt(tutar)+" TL) esas alındı; ödeme emrindeki asıl alacağın %"+oran+"'si ("+paraFmt(oa*oran/100)+" TL) ile farklıdır. Lütfen doğrulayın.");
    }else if(ip>0){
      kaynak="ilam_iptal_edilen";matrah=rnd132(ip);
      if(oa>0&&Math.abs(matrah-oa)>1)warn("İlamda itirazın iptal edildiği tutar ("+paraFmt(matrah)+" TL) esas alındı; ödeme emrindeki asıl alacak ("+paraFmt(oa)+" TL) ile farklıdır (kısmen kabul). Lütfen doğrulayın.");
    }else if(im>0){
      kaynak=ic&&im===ic&&!(ilam.tazminat_matrah_turu==="asil_alacak"&&ia)?"ilam_takip_cikisi":"ilam_asil_alacak";matrah=rnd132(im);
    }else if(oa>0){
      kaynak="odeme_emri";matrah=rnd132(oa);
      if(ilam.hukum_sonucu==="kismen_kabul")warn("Kısmen kabul kararında tazminat yalnızca itirazın iptal edildiği kısım üzerinden hesaplanmalıdır. Lütfen matrahı doğrulayın.");
    }else sup.push("asil_alacak");
    if(!tz)tutar=rnd132(matrah*oran/100);
    if(oeVar&&(ia||ic)){
      var diffs=[];
      if(ia&&oa&&Math.abs(ia-oa)>1)diffs.push("İlamdaki asıl alacak ("+paraFmt(ia)+" TL), ödeme emrindeki asıl alacaktan ("+paraFmt(oa)+" TL) farklıdır.");
      if(ic&&ot&&Math.abs(ic-ot)>1)diffs.push("İlamdaki takip çıkışı ("+paraFmt(ic)+" TL), ödeme emrindeki toplam alacaktan ("+paraFmt(ot)+" TL) farklıdır.");
      if(ic&&!ia&&!ot&&oa&&Math.abs(ic-oa)>1)diffs.push("İlamdaki takip çıkışı ("+paraFmt(ic)+" TL), ödeme emrindeki asıl alacaktan ("+paraFmt(oa)+" TL) farklıdır.");
      if(diffs.length)warn(diffs.join(" ")+" İlam esas alındı. Lütfen doğrulayın.");
    }
    var fromIlam=kaynak&&kaynak!=="odeme_emri";
    var icra=fromIlam?(ilam.takip_icra_dairesi||oe.icra_dairesi||"İcra Müdürlüğü"):(oe.icra_dairesi||ilam.takip_icra_dairesi||"İcra Müdürlüğü");
    var dno=fromIlam?(ilam.takip_dosya_no||oe.dosya_no||"—/— E."):(oe.dosya_no||ilam.takip_dosya_no||"—/— E.");
    var kotu=tur==="kotu_niyet",kod=kotu?"9227":"9472";
    var ac=icra+" "+dno+" sayılı dosyada "+(kotu?"itirazın iptali davasının reddine":"itirazın iptali ve takibin devamına")+" ilişkin ilam uyarınca %"+oran+(kotu?" kötü niyet tazminatı (İİK m. 67/3, matrah: ":" icra inkâr tazminatı (İİK m. 67/2, matrah: ")+paraFmt(matrah)+" TL)";
    return Object.assign(res,{tazminat_turu:tur,tazminat_lehine:lh,oran:oran,matrah:matrah,matrah_kaynak:kaynak,tazminat_tutar:tutar,supheli_alanlar:uniq132(sup.concat(ilam.itiraz_supheli_alanlar||[])),
      kalem:{kod:kod,tur_kodu:kod,ad:kotu?"Kötü Niyet Tazminatı":"İcra İnkâr Tazminatı",tutar:tutar,brut_mu:false,faiz_turu:"yasal",faiz_baslangic:ilam.karar_tarihi||"",faiz_donem_notu:"",taraf:lh,lehine:lh,aleyhine:lh==="davali"?"davaci":"davali",aciklama:ac,v132_tazminat:true}});
  }

  function v132Uygula(d,local){
    if(!d)return d;
    local=local||{};
    if(local.itirazin_iptali_mi)d.itirazin_iptali_mi=true;
    if(!d.itirazin_iptali_mi)return d;
    var sup=(d.itiraz_supheli_alanlar||[]).slice();
    NUM132.concat(["tazminat_orani"]).forEach(function(k){if(doubtful132(d[k]))sup.push(k);});
    if(local.itirazin_iptali_mi){
      NUM132.forEach(function(k){
        var lv=n132(local[k]),av=n132(d[k]);
        if(lv>0){if(av>0&&Math.abs(av-lv)>.01)sup.push(k);d[k]=lv;}
        else if(k==="tazminat_tutar"&&av>0&&NUM132.slice(0,3).some(function(x){return n132(local[x])>0&&Math.abs(n132(local[x])-av)<.01;})){d[k]=0;sup.push(k);}
      });
      ["takip_icra_dairesi","takip_dosya_no","tazminat_matrah_turu"].forEach(function(k){
        if(local[k]){
          if(k==="takip_dosya_no"&&d[k]&&normCase132("",d[k]).n!==normCase132("",local[k]).n)sup.push(k);
          d[k]=local[k];
        }
      });
      if(local.tazminat_turu){d.tazminat_turu=local.tazminat_turu;d.tazminat_lehine=local.tazminat_lehine||d.tazminat_lehine;}
      if(local._v132_oran_acik)d.tazminat_orani=local.tazminat_orani;
      if(local.tazminat_reddedildi)d.tazminat_reddedildi=true;
      ["mahkeme","esas_no","karar_no","karar_tarihi","dava_tarihi","hukum_sonucu"].forEach(function(k){if(!d[k]&&local[k])d[k]=local[k];});
      ["davaci","davali"].forEach(function(k){
        if(!d[k]||(typeof d[k]==="object"&&!Array.isArray(d[k])&&!String(d[k].ad||"").trim()))d[k]=local[k]||{};
        if(!d[k+"_vekilleri"]||!d[k+"_vekilleri"].length)d[k+"_vekilleri"]=local[k+"_vekilleri"]||[];
      });
      sup=sup.concat(local.itiraz_supheli_alanlar||[]);
    }
    var expected=d.tazminat_lehine||(d.hukum_sonucu==="ret"?"davali":"davaci"),clean=[];
    (Array.isArray(d.kalemler)?d.kalemler:[]).forEach(function(raw){
      if(!raw||typeof raw!=="object")return;
      var k=Object.assign({},raw),kod=code132(k);k.tur_kodu=kod;
      if(k.lehine&&["davaci","davali","hazine"].indexOf(k.lehine)>=0)k.taraf=k.lehine;
      if(kod==="7172")return;
      if(kod==="9472"||kod==="9227"){
        if(k.v132_ikinci){clean.push(k);return;}
        var side=itemSide132(k),v=n132(k.tutar);
        if(side===expected&&!n132(d.tazminat_tutar)&&!d.v132_kalemler_hazir){
          if(v>0&&!NUM132.slice(0,3).some(function(x){return n132(d[x])>0&&Math.abs(n132(d[x])-v)<.01;})&&!local.tazminat_turu)d.tazminat_tutar=v;
        }else if(side!==expected&&v>0){k.v132_ikinci=true;clean.push(k);}
        return;
      }
      clean.push(k);
    });
    (local.kalemler||[]).concat(local._v132_diger_tazminatlar||[]).forEach(function(raw){
      var l=Object.assign({},raw),kod=code132(l);if(kod==="7172")return;
      var side=itemSide132(l);
      if(kod==="9472"||kod==="9227"){if(side===expected)return;l.v132_ikinci=true;}
      var exists=clean.some(function(k){return String(k.tur_kodu)===kod&&itemSide132(k)===side&&(Math.abs(n132(k.tutar)-n132(l.tutar))<.01||kod==="7188"||kod==="8709");});
      if(!exists)clean.push(Object.assign({brut_mu:false,faiz_turu:"yasal",faiz_baslangic:d.karar_tarihi||"",faiz_donem_notu:""},l,{tur_kodu:kod,taraf:side,lehine:side,aleyhine:side==="davali"?"davaci":"davali"}));
    });
    d.itiraz_supheli_alanlar=uniq132(sup);
    var labels={takip_asil_alacak:"İlamdaki asıl alacak",takip_cikisi:"İlamdaki takip çıkışı",iptal_edilen_tutar:"İtirazın iptal edildiği tutar",tazminat_tutar:"Açık tazminat tutarı",tazminat_orani:"Tazminat oranı",takip_dosya_no:"İcra dosya numarası"};
    var warns=Array.isArray(d.okunamayan_alanlar)?d.okunamayan_alanlar.slice():[];
    d.itiraz_supheli_alanlar.forEach(function(k){var w="Okunamadı / Doğrula: "+(labels[k]||k);if(warns.indexOf(w)<0)warns.push(w);});
    d.okunamayan_alanlar=warns;
    var calc=v132Hesapla(Object.assign({},d,{muvekkil_taraf:""}),{},"");
    if(calc.uygulanabilir&&calc.tazminat_tutar>0)clean.unshift(calc.kalem);
    d.kalemler=clean;d.v132_kalemler_hazir=true;
    d.odeme_emri_gerekli=!baseExists132(d)&&!d.tazminat_reddedildi;
    return d;
  }


  var kopru132=null;
  var okuSira132=0;
  async function dosyaMetni132(files){
    var list=Array.isArray(files)?files:(files?[files]:[]),texts=[];
    for(var i=0;i<list.length;i++){
      var file=list[i];if(!file)continue;
      try{
        if(/\.udf$/i.test(file.name||"")){
          var u=await udfOku(await file.arrayBuffer());if(u.ok)texts.push(u.metin);
        }else if(file.type==="application/pdf"||/\.pdf$/i.test(file.name||"")){
          if(window.UYAP_V130&&window.UYAP_V130.pdfDosyaMetni){
            var t=await window.UYAP_V130.pdfDosyaMetni(file);if(t)texts.push(t);
          }
        }
      }catch(e){/* Fotoğraf ve taranmış belgeler mevcut yapay zekâ akışında okunur. */}
    }
    return texts.join("\n");
  }

  function yeniIlam132(d){
    kart133Durum="";
    okuSira132++;
    sonOdemeEmri=null;
    ["v129OeSonuc","v129TazUyari"].forEach(function(id){var e=document.getElementById(id);if(e){e.innerHTML="";if(id==="v129OeSonuc")e.style.display="none";}});
    var inp=document.getElementById("v129OeDosya");if(inp)inp.value="";
    if(d)sonIlamVerisi=d;
  }


  var kart133Durum="";
  function kart133(d,box){
    var panel=document.getElementById("v129IlamPanel");
    var card=document.getElementById("v133Karsilastirma");
    if(!card){
      card=document.createElement("div");
      card.id="v133Karsilastirma";
      card.setAttribute("role","region");
      card.setAttribute("aria-label","İsteğe bağlı ödeme emri karşılaştırması");
      card.style.cssText="margin:8px 0;padding:10px 12px;background:#eff6ff;border:1px solid #93c5fd;border-radius:8px;color:#1e3a8a;font-size:13px;line-height:1.5";
      card.innerHTML='<div id="v133KarsilastirmaMetin" style="font-weight:700;margin-bottom:8px"></div>'
        +'<div style="display:flex;flex-wrap:wrap;gap:8px">'
        +'<button type="button" id="v133Evet" style="padding:7px 12px;border:1px solid #1d4ed8;border-radius:8px;background:#1d4ed8;color:#fff;font-weight:700;cursor:pointer">Evet, yükle</button>'
        +'<button type="button" id="v133Hayir" style="padding:7px 12px;border:1px solid #1d4ed8;border-radius:8px;background:#fff;color:#1d4ed8;font-weight:700;cursor:pointer">Hayır, ilamdakiyle devam et</button></div>';
      if(panel)panel.insertBefore(card,box);else box.parentNode.insertBefore(card,box);
      document.getElementById("v133Evet").addEventListener("click",function(){
        kart133Durum="yes";
        card.style.display="none";
        box.open=true;
        var input=document.getElementById("v129OeDosya");
        if(input){
          input.scrollIntoView({behavior:"smooth",block:"center"});
          input.focus({preventScroll:true});
          input.click();
        }
      });
      document.getElementById("v133Hayir").addEventListener("click",function(){
        kart133Durum="no";
        card.style.display="none";
      });
      var input=document.getElementById("v129OeDosya");
      if(input)input.addEventListener("change",function(){
        if(kart133Durum==="yes" && input.files && input.files.length)odemeEmriYukleVeOku();
      });
    }
    var show=!!(d.itirazin_iptali_mi && !d.tazminat_reddedildi && baseExists132(d) && !sonOdemeEmri && !kart133Durum);
    card.style.display=show?"block":"none";
    if(show){
      var c=v132Hesapla(Object.assign({},d,{muvekkil_taraf:""}),{},"");
      var tutar=n132(c.matrah)||n132(d.takip_asil_alacak)||n132(d.takip_cikisi)||n132(d.iptal_edilen_tutar);
      var text=tutar>0
        ?"Asıl alacak / takip çıkışı ilamdan alındı ("+paraFmt(tutar)+" TL). Karşılaştırma için ödeme emrini yüklemek ister misiniz?"
        :"Tazminat tutarı ilamdan alındı ("+paraFmt(n132(d.tazminat_tutar))+" TL). Karşılaştırma için ödeme emrini yüklemek ister misiniz?";
      document.getElementById("v133KarsilastirmaMetin").textContent=text;
    }
  }

  function panel132(d){
    var box=document.getElementById("v129ItirazKutu");if(!box||!d)return;
    var info=document.getElementById("v132IlamOzet");
    if(!info){
      info=document.createElement("div");info.id="v132IlamOzet";
      info.style.cssText="margin:8px 0;font-size:13px;line-height:1.5;color:#0f172a";
      box.insertBefore(info,box.children[1]||null);
    }
    var warning=document.getElementById("v129OeUyari");
    var label=document.getElementById("v132OeEtiket");
    if(!label){
      label=document.createElement("label");label.id="v132OeEtiket";label.htmlFor="v129OeDosya";
      label.style.cssText="display:block;font-weight:700;font-size:13px;margin-bottom:6px";
      var inp=document.getElementById("v129OeDosya");inp.parentNode.parentNode.insertBefore(label,inp.parentNode);
    }
    var summary=box.querySelector("summary");
    kart133(d,box);
    if(!d.itirazin_iptali_mi){info.innerHTML="";info.style.display="none";box.open=false;return;}
    info.style.display="block";
    var calc=v132Hesapla(d,{},d.muvekkil_taraf||"");
    var required=!baseExists132(d)&&!d.tazminat_reddedildi;
    var fallback=false;
    if(required&&sonOdemeEmri&&n132(sonOdemeEmri.asil_alacak)>0)fallback=true;
    if(warning)warning.style.display=required&&!fallback?"block":"none";
    label.textContent=required?"Ödeme emri (UDF / PDF / Fotoğraf)":"İsteğe bağlı: ödeme emri ile karşılaştır";
    if(summary)summary.textContent=required?"⚖️ İtirazın İptali Tazminatı & Ödeme Emri Yükle (UDF / PDF / Fotoğraf)":"⚖️ İtirazın İptali Tazminatı";
    box.style.borderColor=required?"#f59e0b":"#16a34a";
    box.open=true;
    var html="";
    if(d.takip_icra_dairesi||d.takip_dosya_no)html+="<div><b>İcra dosyası:</b> "+esc((d.takip_icra_dairesi||"")+" "+(d.takip_dosya_no||""))+"</div>";
    [["takip_asil_alacak","İlamdaki asıl alacak"],["takip_cikisi","İlamdaki takip çıkışı"],["iptal_edilen_tutar","İtirazın iptal edildiği / tazminata esas tutar"],["tazminat_tutar","İlamdaki açık tazminat"]].forEach(function(x){
      if(n132(d[x[0]])>0)html+="<div>"+esc(x[1])+": <b>"+paraFmt(n132(d[x[0]]))+" TL</b></div>";
    });
    if(fallback)calc=v132Hesapla(d,sonOdemeEmri,d.muvekkil_taraf||"");
    if(calc.kalem&&calc.kalem.tutar>0){
      html+='<div id="v132TazSonuc" style="margin-top:6px;padding:8px;background:#ecfdf5;border:1px solid #16a34a;border-radius:8px;color:#14532d;font-weight:700">✅ '+esc(calc.kalem.ad)+' (UYAP Kod: '+esc(calc.kalem.kod)+'): '+paraFmt(calc.kalem.tutar)+' TL'
        +'<div style="font-weight:400">'+esc(calc.matrah_kaynak==="ilam_acik_tazminat"?"İlamda yazılı TL tutarı aynen kullanıldı.":calc.matrah_kaynak==="odeme_emri"?"Ödeme emrindeki asıl alacaktan hesaplandı.":"İlamdaki tutarlardan hesaplandı; ödeme emri gerekli değildir.")+'</div></div>';
    }else if(calc.neden)html+='<div style="margin-top:6px;color:#92400e">'+esc(calc.neden)+'</div>';
    var labels={takip_asil_alacak:"İlamdaki asıl alacak",takip_cikisi:"İlamdaki takip çıkışı",iptal_edilen_tutar:"İtirazın iptal edildiği tutar",tazminat_tutar:"Açık tazminat tutarı",tazminat_orani:"Tazminat oranı",takip_dosya_no:"İcra dosya numarası"};
    if((d.itiraz_supheli_alanlar||[]).length)html+='<div style="margin-top:6px;padding:6px;background:#fce7f3;color:#9d174d;border-radius:6px;font-weight:700">'+d.itiraz_supheli_alanlar.map(function(k){return "Okunamadı / Doğrula: "+esc(labels[k]||k);}).join("<br>")+'</div>';
    html+='<div style="margin-top:5px;color:#7c2d12">Asıl alacak yeni takibe eklenmedi (tahsilde tekerrür koruması).</div>';
    info.innerHTML=html;
  }

  function caprazTutar132(d,oe,res){
    // Karşı taraf lehine tazminatta da yüklenen ödeme emrini karşılaştır.
    if(!d||!oe||!res||res.uygulanabilir!==false)return res;
    var full=v132Hesapla(Object.assign({},d,{muvekkil_taraf:"",tazminat_reddedildi:false}),oe,"");
    res.tutar_uyusmazlik=!!full.tutar_uyusmazlik;res.tutar_uyari=full.tutar_uyari||"";
    return res;
  }

  function kalem132Uygula(d,hesap){
    if(!d||!d.itirazin_iptali_mi||baseExists132(d)||!hesap)return;
    var k=hesap.kalem;
    if(!k||!(n132(k.tutar)>0))return;
    var item=Object.assign({},k,{tur_kodu:String(k.tur_kodu||k.kod),brut_mu:false,v132_tazminat:true});
    if(kopru132&&kopru132.tazminatYaz)kopru132.tazminatYaz(item);
  }
  function listeTaz132(list,item){
    var out=(list||[]).filter(function(k){return !k.v132_tazminat;});
    out.unshift(Object.assign({},item));return out;
  }


  function ilamTarafGoster(sonuc) {
    sonIlamVerisi = sonuc || sonIlamVerisi;
    if (!sonIlamVerisi) return;
    var rozet = document.getElementById("v129TarafRozet");
    var uy = document.getElementById("v129TarafUyari");
    var ky = document.getElementById("v129KalemYokUyari");
    var itKutu = document.getElementById("v129ItirazKutu");
    var mt = sonIlamVerisi.muvekkil_taraf || "";
    var td = sonIlamVerisi.tespit_durumu || "";
    if (rozet) {
      if (mt === "davali") rozet.textContent = "Müvekkiliniz: Davalı (" + (td === "otomatik" ? "otomatik tespit" : "manuel seçim") + ")";
      else if (mt === "davaci") rozet.textContent = "Müvekkiliniz: Davacı (" + (td === "otomatik" ? "otomatik tespit" : "manuel seçim") + ")";
      else rozet.textContent = "Müvekkiliniz: Seçim Bekleniyor";
    }
    var bd1 = document.getElementById("v129BtnDavaci");
    var bd2 = document.getElementById("v129BtnDavali");
    if (bd1 && bd2) {
      bd1.style.background = mt === "davaci" ? "#1d4ed8" : "#fff";
      bd1.style.color = mt === "davaci" ? "#fff" : "#1d4ed8";
      bd2.style.background = mt === "davali" ? "#1d4ed8" : "#fff";
      bd2.style.color = mt === "davali" ? "#fff" : "#1d4ed8";
    }
    if (uy) {
      if (sonIlamVerisi.taraf_uyari) { uy.textContent = "⚠️ " + sonIlamVerisi.taraf_uyari; uy.style.display = "block"; }
      else uy.style.display = "none";
    }
    if (ky) {
      if (sonIlamVerisi.uyari_kalem_yok) { ky.textContent = "⚠️ " + sonIlamVerisi.uyari_kalem_yok; ky.style.display = "block"; }
      else ky.style.display = "none";
    }
    if (itKutu && sonIlamVerisi.itirazin_iptali_mi) {
      itKutu.open = true;
    }
    if (!itKutu) { ilamV129PanelEkle(); }
    panel132(sonIlamVerisi);
  }

  async function ilamTarafUygula(taraf) {
    if (!sonIlamVerisi) return;
    if (MASAUSTU) {
      try {
        var r = await origFetch("/api/v129/ilam-taraf-sec", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ilam: sonIlamVerisi, manuel_taraf: taraf })
        });
        var d = await r.json();
        if (d && d.ok) {
          sonIlamVerisi = d;
          ilamTarafGoster(d);
          if (typeof window.ilamSonucIsle === "function") window.ilamSonucIsle(d);
          else if (d.itirazin_iptali_mi && typeof window.ilamTarafSec === "function") window.ilamTarafSec(taraf);
          if (d.itirazin_iptali_mi && sonOdemeEmri) { var b132=document.getElementById("v129TazHesapBtn"); if(b132)b132.click(); }
          return;
        }
      } catch (e) {}
    }
    sonIlamVerisi.muvekkil_taraf = taraf;
    sonIlamVerisi.tespit_durumu = "manuel";
    sonIlamVerisi.taraf_uyari = "";
    ilamTarafGoster(sonIlamVerisi);
    if (typeof window.tarafSec === "function") window.tarafSec(taraf);
    else if (sonIlamVerisi.itirazin_iptali_mi && kopru132 && kopru132.tarafSec) kopru132.tarafSec(taraf);
    if (sonIlamVerisi.itirazin_iptali_mi && sonOdemeEmri) { var b132=document.getElementById("v129TazHesapBtn"); if(b132)b132.click(); }
  }

  async function odemeEmriYukleVeOku() {
    var inp = document.getElementById("v129OeDosya");
    var file = inp && inp.files && inp.files[0];
    if (!file) { alert("Lütfen bir Ödeme Emri dosyası (.udf, .pdf veya fotoğraf) seçin."); return; }
    var oe = null;
    if (MASAUSTU) {
      // Sunucu ham belge ve X-Dosya-Adi başlığını bekler; dosya değiştirilmeden gönderilir.
      var r = await origFetch("/api/v129/odeme-emri-oku", {
        method: "POST",
        headers: { "Content-Type": "application/octet-stream", "X-Dosya-Adi": encodeURIComponent(file.name), "X-Yapay-Zekasiz": yapayZekasizMi() ? "1" : "0" },
        body: file
      });
      oe = await r.json();
    } else if (/\.udf$/i.test(file.name)) {
      var ab = await file.arrayBuffer();
      var u = await udfOku(ab);
      oe = yerelOdemeEmriCikar(u.metin || "");
      oe.udf_mi = true;
      oe.imzali_udf = u.imzali;
    } else if (file.type === "application/pdf" || /\.pdf$/i.test(file.name) || /^image\//.test(file.type || "")) {
      var yerelPdf = await dosyaMetni132([file]);
      if (yerelPdf) {
        oe = yerelOdemeEmriCikar(yerelPdf);
        var toplamPdf = /toplam\s+alac[a-z]*\s*[:\-]?\s*([\d.,]+)/.exec(f132(yerelPdf));
        if (toplamPdf) oe.toplam_alacak=n132(toplamPdf[1].replace(/[.,]$/,""));
      } else if (kopru132 && kopru132.odemeEmriOku && !yapayZekasizMi()) {
        try { oe=await kopru132.odemeEmriOku(file); }
        catch(e) { oe=yerelOdemeEmriCikar("");oe.uyari="Okunamadı / Doğrula: "+e.message; }
      } else {
        oe=yerelOdemeEmriCikar("");
      }
    } else {
      var txt = await file.text().catch(function () { return ""; });
      oe = yerelOdemeEmriCikar(txt);
    }
    if (oe && !MASAUSTU && /\.udf$/i.test(file.name)) {
      var toplamUdf=await dosyaMetni132([file]);
      var tm=/toplam\s+alac[a-z]*\s*[:\-]?\s*([\d.,]+)/.exec(f132(toplamUdf));
      if(tm)oe.toplam_alacak=n132(tm[1].replace(/[.,]$/,""));
    }
    if(!oe)oe=yerelOdemeEmriCikar("");
    sonOdemeEmri = oe;
    odemeEmriCiz(oe);
    if(sonIlamVerisi && sonIlamVerisi.itirazin_iptali_mi){
      var hesapBtn=document.getElementById("v129TazHesapBtn");
      if(hesapBtn)hesapBtn.click();
    }
  }

  function odemeEmriCiz(oe) {
    var box = document.getElementById("v129OeSonuc");
    if (!box || !oe) return;
    box.style.display = "block";
    var sup = oe.supheli_alanlar || [];
    var pembe = function (alan) { return sup.indexOf(alan) >= 0 ? "background:#fce7f3;border:1.5px solid #db2777" : "border:1px solid #cbd5e1"; };
    var dogrula = function (alan) {
      return sup.indexOf(alan) >= 0
        ? ' <span style="color:#be185d;font-weight:700;font-size:11.5px">Okunamadı / Doğrula</span> <button type="button" onclick="this.parentNode.querySelector(\'input\').style.background=\'#ecfdf5\';this.remove()" style="font-size:11px;padding:2px 6px;border-radius:6px;border:1px solid #16a34a;background:#dcfce7;color:#166534;cursor:pointer">✓ Doğrudur</button>'
        : "";
    };
    box.innerHTML =
      '<div style="margin-bottom:8px;padding:8px 10px;background:#eef2ff;border-radius:8px">'
      + '<div><b>Alacaklı:</b> <span style="font-size:16px;font-weight:800;color:#0f2a52">' + esc((oe.alacakli && oe.alacakli.ad) || "—") + '</span></div>'
      + (oe.alacakli_vekili ? '<div><b>Alacaklı Vekili:</b> <span style="font-size:15.5px;font-weight:800;color:#0f2a52">Av. ' + esc(oe.alacakli_vekili) + '</span></div>' : '')
      + '<div><b>Borçlu:</b> <span style="font-size:16px;font-weight:800;color:#0f2a52">' + esc((oe.borclu && oe.borclu.ad) || "—") + '</span></div>'
      + (oe.borclu_vekili ? '<div><b>Borçlu Vekili:</b> <span style="font-size:15.5px;font-weight:800;color:#0f2a52">Av. ' + esc(oe.borclu_vekili) + '</span></div>' : '')
      + '</div>'
      + '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;margin-bottom:8px">'
      + '<div><label style="font-weight:700;display:block">İcra Dairesi</label><input id="v129OeIcra" value="' + esc(oe.icra_dairesi || "") + '" style="width:100%;padding:5px;border-radius:6px;' + pembe("icra_dairesi") + '"/>' + dogrula("icra_dairesi") + '</div>'
      + '<div><label style="font-weight:700;display:block">İcra Dosya No</label><input id="v129OeDosyaNo" value="' + esc(oe.dosya_no || "") + '" style="width:100%;padding:5px;border-radius:6px;' + pembe("dosya_no") + '"/>' + dogrula("dosya_no") + '</div>'
      + '<div><label style="font-weight:700;display:block">Ödeme Emri Asıl Alacak (TL)</label><input id="v129OeAsil" value="' + esc(oe.asil_alacak || "") + '" style="width:100%;padding:5px;border-radius:6px;' + pembe("asil_alacak") + '"/>' + dogrula("asil_alacak") + '</div>'
      + '</div>'
      + '<div id="v129TazUyari" style="margin-bottom:8px"></div>'
      + '<button type="button" id="v129TazHesapBtn" style="padding:7px 14px;border-radius:8px;border:none;background:#0f766e;color:#fff;font-weight:700;cursor:pointer">%20 Tazminatı Hesapla</button>';

    document.getElementById("v129TazHesapBtn").addEventListener("click", async function () {
      var guncelOe = Object.assign({}, oe, {
        icra_dairesi: (document.getElementById("v129OeIcra") || {}).value || "",
        dosya_no: (document.getElementById("v129OeDosyaNo") || {}).value || "",
        asil_alacak: trTutar((document.getElementById("v129OeAsil") || {}).value || 0)
      });
      var sonuc = null;
      if (MASAUSTU) {
        var r = await origFetch("/api/v129/tazminat-hesapla", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ilam: sonIlamVerisi || {}, odeme_emri: guncelOe, muvekkil_taraf: (sonIlamVerisi && sonIlamVerisi.muvekkil_taraf) || "" })
        });
        sonuc = await r.json();
      } else {
        sonuc = v132Hesapla(sonIlamVerisi || {}, guncelOe, (sonIlamVerisi && sonIlamVerisi.muvekkil_taraf) || "");
      }
      sonOdemeEmri = guncelOe;
      if (sonuc && sonIlamVerisi && sonIlamVerisi.itirazin_iptali_mi) {
        sonuc = caprazTutar132(sonIlamVerisi, guncelOe, sonuc);
        kalem132Uygula(sonIlamVerisi, sonuc);
        panel132(sonIlamVerisi);
      }
      var uBox = document.getElementById("v129TazUyari");
      if (!uBox || !sonuc) return;
      var html = "";
      if (sonuc.dosya_no_uyusmazlik) {
        html += '<div style="padding:8px 10px;background:#fee2e2;border:2px solid #dc2626;border-radius:8px;color:#991b1b;font-weight:800;margin-bottom:6px">🚨 ' + esc(sonuc.dosya_no_uyari)
          + '<br/><label style="font-weight:700;margin-top:4px;display:inline-block"><input type="checkbox" id="v129DosyaOnay"/> Farkı kontrol ettim, kendi sorumluluğumda onaylıyorum</label></div>';
      }
      if (sonuc.tutar_uyusmazlik) {
        html += '<div style="padding:7px 10px;background:#fef3c7;border:1.5px solid #d97706;border-radius:8px;color:#92400e;font-weight:700;margin-bottom:6px">⚠️ ' + esc(sonuc.tutar_uyari) + '</div>';
      }
      if (sonuc.kalem) {
        html += '<div style="padding:8px 10px;background:#ecfdf5;border:1.5px solid #16a34a;border-radius:8px;color:#14532d;font-weight:700">'
          + '✅ Hesaplanan ' + esc(sonuc.kalem.ad) + ' (UYAP Kod: ' + esc(sonuc.kalem.kod) + '): <b>' + paraFmt(sonuc.kalem.tutar) + ' TL</b><br/>'
          + '<small>' + esc(sonuc.kalem.aciklama) + '</small><br/>'
          + '<small style="color:#7c2d12">ℹ️ ' + esc(sonuc.asil_alacak_eklenmedi_uyari || "") + '</small></div>';
      } else if (sonuc.neden) {
        html += '<div style="padding:8px 10px;background:#fef2f2;border:1px solid #dc2626;border-radius:8px;color:#991b1b">' + esc(sonuc.neden) + '</div>';
      }
      uBox.innerHTML = html;
    });
  }

  /* ---- XML Öncesi İhtiyati Haciz Adımı ---- */
  var ihtiyatiHacizSecimi = false;

  function xmlOncesiIhtiyatiHacizEkle() {
    setTimeout(function () {
      var modal = document.getElementById(MASAUSTU ? "onizlemeModal" : "mobOnizlemeModal");
      if (!modal || modal.style.display === "none") return;
      var icerik = document.getElementById(MASAUSTU ? "onizlemeIcerik" : "mobOnizlemeIcerik") || modal;
      if (document.getElementById("v129IhSoru")) return;
      var div = document.createElement("div");
      div.id = "v129IhSoru";
      div.style.cssText = "margin:10px 0;padding:10px 12px;background:#f0f9ff;border:1.5px solid #0284c7;border-radius:8px;font-size:13.5px";
      div.innerHTML =
        '<div style="font-weight:800;color:#0c4a6e;margin-bottom:6px">⚖️ İhtiyati haciz talebiniz var mı?</div>'
        + '<label style="margin-right:16px;font-weight:700;cursor:pointer"><input type="radio" name="v129IhRad" value="hayir" checked/> Hayır</label>'
        + '<label style="font-weight:700;cursor:pointer"><input type="radio" name="v129IhRad" value="evet"/> Evet (Yerel arşive "İhtiyati Haciz" işaretiyle kaydedilir)</label>'
        + '<div style="font-size:12px;color:#475569;margin-top:4px">Not: XML oluşturulduğunda takibin kısa özeti yalnızca bu cihazdaki yerel arşive kaydedilir; "İhtiyati Haciz Talep Edilebilecekler" sekmesinden dilekçesini hazırlayabilirsiniz.</div>';
      icerik.appendChild(div);
      div.querySelectorAll('input[name="v129IhRad"]').forEach(function (r) {
        r.addEventListener("change", function () { ihtiyatiHacizSecimi = r.value === "evet"; });
      });
    }, 280);
  }

  /* ---- Yeni Sekme: İhtiyati Haciz Talep Edilebilecekler ---- */
  function ihtiyatiHacizSekmesiEkle() {
    if (document.getElementById("v129IhSekmeBtn")) return;
    var sekmeKap = document.querySelector(".sekmeGrid") || document.querySelector(".sekmeler") || document.querySelector("#sekmeKart .grid") || document.querySelector(".tur-secici");
    if (!sekmeKap) {
      var anyTab = document.querySelector('[data-tur="ilam"], #sekmeIlam, button[onclick*="ilam"]');
      if (anyTab) sekmeKap = anyTab.parentNode;
    }
    var btn = document.createElement("button");
    btn.type = "button";
    btn.id = "v129IhSekmeBtn";
    btn.className = (sekmeKap && sekmeKap.firstElementChild) ? sekmeKap.firstElementChild.className.replace(/\baktif\b|\bsecili\b/g, "") : "btn";
    btn.style.cssText = "border:2px solid #0284c7;background:#e0f2fe;color:#0c4a6e;font-weight:800;border-radius:10px;padding:8px 12px;cursor:pointer";
    btn.textContent = "⚖️ İhtiyati Haciz Talep Edilebilecekler";
    if (sekmeKap) sekmeKap.appendChild(btn);
    else {
      var bar = document.getElementById("v129YzBar");
      if (bar) bar.appendChild(btn);
    }

    var panel = document.createElement("section");
    panel.id = "v129IhPanel";
    panel.style.cssText = "display:none;max-width:1100px;margin:12px auto;padding:16px;background:#fff;border:2px solid #0284c7;border-radius:12px;box-shadow:0 4px 12px rgba(2,132,199,.1)";
    panel.innerHTML =
      '<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px">'
      + '<h3 style="margin:0;color:#0c4a6e">⚖️ İhtiyati Haciz Talep Edilebilecekler (Yerel Arşiv)</h3>'
      + '<div style="display:flex;gap:8px">'
      + '<button type="button" id="v129ArsivTemizleBtn" style="padding:6px 12px;border-radius:8px;border:1px solid #dc2626;background:#fef2f2;color:#991b1b;font-weight:700;cursor:pointer">🗑️ Arşivi Sil</button>'
      + '<button type="button" id="v129IhKapatBtn" style="padding:6px 12px;border-radius:8px;border:1px solid #64748b;background:#f1f5f9;color:#1e293b;font-weight:700;cursor:pointer">Kapat</button>'
      + '</div></div>'
      + '<div style="font-size:12.5px;color:#475569;margin-bottom:10px">Kayıtlar yalnızca sizin cihazınızda saklanır, hiçbir sunucuya gönderilmez. Ad, soyad, unvan, TC, VKN veya MERSİS ile arayabilirsiniz.</div>'
      + '<input type="search" id="v129ArsivAra" placeholder="İsim, unvan, TC, VKN veya MERSİS ile ara..." style="width:100%;padding:9px 12px;border:1.5px solid #94a3b8;border-radius:8px;font-size:14px;margin-bottom:12px"/>'
      + '<div id="v129ArsivListe" style="display:grid;gap:8px;margin-bottom:14px"></div>'
      + '<div id="v129DilekceForm" style="display:none;padding:14px;background:#f8fafc;border:1.5px solid #0284c7;border-radius:10px"></div>';

    var ref = document.getElementById("sorumlulukReddi") || document.body.lastElementChild;
    if (ref && ref.parentNode) ref.parentNode.insertBefore(panel, ref);
    else document.body.appendChild(panel);

    btn.addEventListener("click", function () {
      panel.style.display = panel.style.display === "none" ? "block" : "none";
      if (panel.style.display === "block") { arsivListesiniCiz(""); panel.scrollIntoView({ behavior: "smooth" }); }
    });
    document.getElementById("v129IhKapatBtn").addEventListener("click", function () { panel.style.display = "none"; });
    document.getElementById("v129ArsivAra").addEventListener("input", function (e) { arsivListesiniCiz(e.target.value); });
    document.getElementById("v129ArsivTemizleBtn").addEventListener("click", async function () {
      if (!confirm("Yerel arşivdeki tüm kayıtlar silinsin mi?")) return;
      await arsivTemizle();
      arsivListesiniCiz("");
    });
  }

  async function arsivListesiniCiz(sorgu) {
    var kap = document.getElementById("v129ArsivListe");
    if (!kap) return;
    var liste = await arsivListele(sorgu);
    if (!liste.length) {
      kap.innerHTML = '<div style="padding:12px;background:#f1f5f9;border-radius:8px;color:#475569;text-align:center">Henüz arşiv kaydı yok (veya aramayla eşleşen kayıt bulunamadı). XML oluşturduğunuz takipler otomatik olarak buraya eklenir.</div>';
      return;
    }
    kap.innerHTML = "";
    liste.forEach(function (k) {
      var row = document.createElement("div");
      row.style.cssText = "padding:10px 12px;background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px";
      var boAd = (k.borclular && k.borclular[0] && k.borclular[0].ad) || "—";
      row.innerHTML =
        '<div>'
        + '<div style="font-size:14px"><b style="color:#0f2a52">' + esc((k.alacakli && k.alacakli.ad) || "—") + '</b> → <b style="color:#7f1d1d">' + esc(boAd) + '</b>'
        + (k.ihtiyati_haciz_talebi ? ' <span style="background:#fef3c7;color:#92400e;padding:2px 6px;border-radius:6px;font-size:11.5px;font-weight:800">İhtiyati Haciz İşaretli</span>' : '') + '</div>'
        + '<div style="font-size:12.5px;color:#475569">' + esc(k.takip_turu || "Takip") + ' · ' + paraFmt(k.toplam_alacak) + ' ' + esc(k.para_birimi || "TL") + ' · ' + esc(k.tarih || "") + '</div>'
        + '</div>'
        + '<div style="display:flex;gap:6px">'
        + '<button type="button" class="v129DilAc" style="padding:6px 10px;border-radius:8px;border:none;background:#0284c7;color:#fff;font-weight:700;cursor:pointer">📝 İhtiyati Haciz Dilekçesi Hazırla</button>'
        + '<button type="button" class="v129KaySil" style="padding:6px 10px;border-radius:8px;border:1px solid #dc2626;background:#fff;color:#dc2626;font-weight:700;cursor:pointer">Sil</button>'
        + '</div>';
      row.querySelector(".v129DilAc").addEventListener("click", function () { dilekceFormAc(k); });
      row.querySelector(".v129DilAc").__v135arsiv = k;
      row.querySelector(".v129KaySil").addEventListener("click", async function () {
        await arsivSil(k.id);
        arsivListesiniCiz((document.getElementById("v129ArsivAra") || {}).value || "");
      });
      kap.appendChild(row);
    });
    arsivDugmeBildir();
  }

  // v1.35.1: arşiv çizilince vekil geri yükleme düğmelerini ekle
  function arsivDugmeBildir() { try { document.dispatchEvent(new Event("v135ArsivCizildi")); } catch (e) {} }

  function dilekceFormAc(k) {
    var f = document.getElementById("v129DilekceForm");
    if (!f) return;
    f.style.display = "block";
    var opts = MAHKEMELER.map(function (m) { return '<option value="' + esc(m) + '">' + esc(m) + '</option>'; }).join("");
    f.innerHTML =
      '<h4 style="margin:0 0 10px;color:#0f2a52">📝 İhtiyati Haciz Talep Dilekçesi</h4>'
      + '<div style="padding:8px 10px;background:#fffbeb;border-left:4px solid #d97706;color:#92400e;font-weight:700;font-size:13px;margin-bottom:10px">'
      + 'Lütfen icra takip numarasını giriniz (İcra Dairesi ve Esas No zorunludur).</div>'
      + '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px;margin-bottom:10px">'
      + '<div><label style="font-weight:700;display:block">Mahkeme Türü</label><select id="v129MahTur" style="width:100%;padding:6px;border-radius:6px;border:1px solid #94a3b8">' + opts + '</select></div>'
      + '<div id="v129MahDigerKap" style="display:none"><label style="font-weight:700;display:block">Diğer Mahkeme Adı</label><input id="v129MahDiger" style="width:100%;padding:6px;border-radius:6px;border:1px solid #94a3b8"/></div>'
      + '<div><label style="font-weight:700;display:block">İl / İlçe (Örn: KONYA)</label><input id="v129MahSehir" placeholder="KONYA" style="width:100%;padding:6px;border-radius:6px;border:1px solid #94a3b8"/></div>'
      + '<div><label style="font-weight:700;display:block">Mahkeme No (boş = NÖBETÇİ)</label><input id="v129MahNo" placeholder="Nöbetçi" style="width:100%;padding:6px;border-radius:6px;border:1px solid #94a3b8"/></div>'
      + '<div><label style="font-weight:700;display:block">İcra Dairesi *</label><input id="v129IhIcra" value="' + esc(k.icra_dairesi || "") + '" placeholder="Konya 3. İcra Müdürlüğü" style="width:100%;padding:6px;border-radius:6px;border:1.5px solid #dc2626"/></div>'
      + '<div><label style="font-weight:700;display:block">İcra Esas No *</label><input id="v129IhEsas" value="' + esc(k.icra_esas_no || "") + '" placeholder="2026/1234 E." style="width:100%;padding:6px;border-radius:6px;border:1.5px solid #dc2626"/></div>'
      + '</div>'
      + '<div style="margin-bottom:10px"><label style="font-weight:700;display:block">Olaya Özgü Ek Gerekçe (İsteğe bağlı — dilekçeyi göndermeden kontrol edin)</label>'
      + '<textarea id="v129IhGerekce" rows="2" style="width:100%;padding:6px;border-radius:6px;border:1px solid #94a3b8" placeholder="Örn: Borçlunun malvarlığını devretme girişimi, protestolu senetler, karşılıksız çekler..."></textarea></div>'
      + '<div style="font-size:12px;color:#475569;margin-bottom:10px">ℹ️ ' + (k.ilama_dayali ? 'İlama dayalı alacakta <b>İİK m. 259/2</b> gereği teminat aranmaz.' : 'İlama dayanmayan alacaklarda <b>İİK m. 259</b> gereği teminat takdiri mahkemeye aittir.')
      + ' · Karar tarihinden itibaren <b>10 gün içinde</b> icra dairesinden infaz istenmelidir (<b>İİK m. 261</b>).</div>'
      + '<div style="display:flex;gap:8px;flex-wrap:wrap">'
      + '<button type="button" id="v129IndirWord" style="padding:8px 14px;border-radius:8px;border:none;background:#1d4ed8;color:#fff;font-weight:700;cursor:pointer">📄 Word İndir (.docx)</button>'
      + '<button type="button" id="v129IndirPdf" style="padding:8px 14px;border-radius:8px;border:none;background:#b91c1c;color:#fff;font-weight:700;cursor:pointer">📕 PDF İndir</button>'
      + '</div>';

    var sel = document.getElementById("v129MahTur");
    sel.addEventListener("change", function () {
      document.getElementById("v129MahDigerKap").style.display = sel.value === "Diğer" ? "block" : "none";
    });
    function topla() {
      return Object.assign({}, k, {
        mahkeme_turu: sel.value,
        mahkeme_diger: (document.getElementById("v129MahDiger") || {}).value || "",
        mahkeme_sehir: (document.getElementById("v129MahSehir") || {}).value || "",
        mahkeme_no: (document.getElementById("v129MahNo") || {}).value || "",
        icra_dairesi: (document.getElementById("v129IhIcra") || {}).value || "",
        icra_esas_no: (document.getElementById("v129IhEsas") || {}).value || "",
        gerekce: (document.getElementById("v129IhGerekce") || {}).value || ""
      });
    }
    document.getElementById("v129IndirWord").addEventListener("click", function () { dilekceIndir(topla(), "docx"); });
    document.getElementById("v129IndirPdf").addEventListener("click", function () { dilekceIndir(topla(), "pdf"); });
    f.scrollIntoView({ behavior: "smooth" });
  }

  /* ---- Global dinleyiciler & başlatma ---- */
  document.addEventListener("click", function (e) {
    var t = e.target && e.target.closest ? e.target.closest("button") : null;
    if (!t) return;
    var txt = (t.textContent || "") + " " + (t.id || "");
    if (/Önizle|xmlIndirBtn|xmlBtn|XmlBtn|onizleme/i.test(txt)) xmlOncesiIhtiyatiHacizEkle();
  }, true);

  function baslat() {
    ustCubukEkle();
    udfAcceptGenislet();
    ilamV129PanelEkle();
    ihtiyatiHacizSekmesiEkle();
    // Masaüstü açılışta sunucudaki yapay_zekasiz durumunu eşitle
    if (MASAUSTU) {
      origFetch("/api/ayarlar").then(function (r) { return r.json(); }).then(function (d) {
        if (d && typeof d.yapay_zekasiz === "boolean") {
          try { localStorage.setItem(YZ_KEY, d.yapay_zekasiz ? "1" : "0"); } catch (e) {}
          yzUiGuncelle();
        }
      }).catch(function () {});
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () { setTimeout(baslat, 60); });
  } else {
    setTimeout(baslat, 60);
  }

  window.UYAP_V129 = {
    udfOku: udfOku,
    maskele: maskele,
    maskeCoz: maskeCoz,
    avukatNorm: avukatNorm,
    avukatEslesir: avukatEslesir,
    yerelOdemeEmriCikar: yerelOdemeEmriCikar,
    yapayZekasizMi: yapayZekasizMi,
    yapayZekasizAyarla: yapayZekasizAyarla,
    arsivListele: arsivListele,
    arsivEkle: arsivEkle,
    arsivSil: arsivSil,
    arsivTemizle: arsivTemizle,
    ilamTarafGoster: ilamTarafGoster,
    v132Cikar: v132Cikar,
    v132Hesapla: v132Hesapla,
    v132Uygula: v132Uygula,
    v132DosyaMetni: dosyaMetni132,
    v132YeniIlam: yeniIlam132,
    v132Kaydet: function (k) { kopru132 = k; },
    v132OncekiIlam: function () { return !!(sonIlamVerisi && sonIlamVerisi.itirazin_iptali_mi); },
    v132ListeTaz: listeTaz132,
    mobilIlamTarafBelirle: mobilIlamTarafBelirle,
    dilekceHtmlUret: dilekceHtmlUret,
    ihtiyatiHacizSecimi: function () { return ihtiyatiHacizSecimi; }
  };
})();
