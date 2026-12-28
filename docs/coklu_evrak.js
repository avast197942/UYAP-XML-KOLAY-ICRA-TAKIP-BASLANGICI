/* v1.23.0 / Mobil PWA v23 — tek sayfada birden fazla bono/çek */
(function (root) {
  "use strict";
  var TTK676_KURALI = " TUTAR KURALI — TTK m. 676 / m. 778 / m. 784 (ÇOK ÖNEMLİ!): senetler dizisindeki HER bono/çek için İKİ ayrı alan döndür: \"tutar_rakam\" = tutar kutusunda RAKAMLA yazan tutar (ör. \"#1.750,00 TL#\" -> \"1750.00\"); \"tutar_yazi\" = \"Yukarıda yazılı yalnız ...\" satırında YAZIYLA yazan tutar, belgede gördüğün gibi AYNEN (ör. \"#Birmilyonyediyüzellibintürklirası#\"). Rakamla yazılı tutar ile yazıyla yazılı tutar arasında fark/çelişki varsa HER ZAMAN YAZIYLA YAZILI TUTAR esas alınır! Bu durumda \"tutar\" alanına yazıyla yazılı tutarın rakam karşılığını yaz ve \"tutar_not\" alanına Türkçe çelişki notu yaz (ör. \"TTK m. 676: Rakamla 1.750,00 TL yazsa da yazıyla 'Birmilyonyediyüzellibintürklirası' yazdığı için 1.750.000,00 TL esas alındı.\"). Yazıyla yazılan tutarı harf harf dikkatle oku: \"birmilyonyediyüzellibin\" = 1.750.000. Çelişki yoksa tutar = tutarın rakam karşılığı. Üst düzey tutar için de \"tutar_rakam\" ve \"tutar_yazi\" alanlarını ekle.";
  var KURAL = " ÖNEMLİ — TEK SAYFADA BİRDEN FAZLA BONO/ÇEK OLABİLİR! Her sayfayı yukarıdan aşağıya (üst, orta, alt) ve soldan sağa tara. Sayfadaki her ayrı bono veya çeki say. Bulduğun HER bono/çeki \"senetler\" dizisinde AYRI bir öğe olarak döndür; ilkini okuduktan sonra ASLA durma! Sıralı bonolar/çekler çoğu zaman aynı borçlu, aynı alacaklı, aynı tutar ve aynı tanzim tarihine sahiptir; yalnızca vade (ödeme günü) veya çek no / senet no farklıdır. Vadesi, keşide/tanzim tarihi, çek no veya senet no farklı olan her evrakı AYRI listele! Aynı bono/çekin ön ve arka yüzü ayrı evrak değildir. Her öğeye bulunduğu sayfanın numarasını \"sayfa\" olarak yaz (ilk görüntü/sayfa = 1). Yanıta şunu da ekle: \"sayfa_evrak_sayisi\":1,\"senetler\":[{\"sayfa\":1,\"tur\":\"bono|cek\",\"tutar\":\"\",\"para\":\"\",\"tanzim\":\"GG/AA/YYYY\",\"vade\":\"GG/AA/YYYY\",\"ibraz_tarihi\":\"\",\"cek_no\":\"\",\"senet_no\":\"\",\"banka_adi\":\"\",\"banka_sube_adi\":\"\",\"tanzim_yeri\":\"\"}]. Üst düzey tutar/tanzim/vade alanlarına senetler dizisinin ilk öğesini yaz." + TTK676_KURALI;

  var BANT_ISTEMI = "Sen bir Türk icra hukuku belge okuma asistanısın. Ekteki görseller AYNI sayfanın parçalarıdır (üst yarı / alt yarı; yatay sayfada ayrıca sol yarı / sağ yarı). Görsellerin sırası ve hangi parçaya ait olduğu aşağıda yazılıdır. ÖNEMLİ — TEK SAYFADA BİRDEN FAZLA BONO/ÇEK OLABİLİR! Her parçayı üst, orta, alt ve soldan sağa tara. Üstteki ve alttaki her ayrı bono/çeki eksiksiz oku ve senetler dizisinde ayrı ayrı döndür! İlkini okuduktan sonra ASLA durma. Sıralı bonolar/çekler çoğu zaman aynı borçlu, alacaklı, tutar ve tanzim tarihine sahiptir; yalnızca ödeme günü (vade) veya çek no / senet no farklıdır; bunları ayrı listele. Aynı bono iki parçada birden görünüyorsa onu yalnızca BİR kez yaz. Yarım kesilmiş ve hiçbir tutar/tarih okunamayan parçayı evrak olarak yazma. ASLA tahmin yapma. Yalnızca şu JSON ile yanıt ver: {\"senetler\":[{\"sayfa\":1,\"tur\":\"bono|cek\",\"tutar\":\"\",\"para\":\"\",\"tanzim\":\"GG/AA/YYYY\",\"vade\":\"GG/AA/YYYY\",\"ibraz_tarihi\":\"\",\"cek_no\":\"\",\"senet_no\":\"\",\"banka_adi\":\"\",\"banka_sube_adi\":\"\"}]}" + TTK676_KURALI;


  /* ---------------- Mobil PWA v24: TTK m. 676 — rakam ile yazı çelişirse YAZI esas alınır ---------------- */

  var YAZI_BIRIM = { sifir: 0, bir: 1, iki: 2, uc: 3, dort: 4, bes: 5, alti: 6, yedi: 7, sekiz: 8, dokuz: 9 };
  var YAZI_ONLUK = { on: 10, yirmi: 20, otuz: 30, kirk: 40, elli: 50, altmis: 60, yetmis: 70, seksen: 80, doksan: 90 };
  var YAZI_CARPAN = { yuz: 100, bin: 1000, milyon: 1e6, milyar: 1e9, trilyon: 1e12 };
  var YAZI_ATLA = { turk: 1, lirasi: 1, lira: 1, tl: 1, try: 1, yalniz: 1, ve: 1, bedel: 1, bedeli: 1, tutar: 1, tutari: 1, karsiligi: 1, tam: 1, olarak: 1, eur: 1, euro: 1, usd: 1, dolar: 1, gbp: 1, sterlin: 1, kr: 1, adedi: 1 };
  var YAZI_KELIMELER = Object.keys(YAZI_BIRIM).concat(Object.keys(YAZI_ONLUK), Object.keys(YAZI_CARPAN), Object.keys(YAZI_ATLA), ["kurus"]).sort(function (a, b) { return b.length - a.length; });

  function yaziSadelestir(s) {
    s = String(s || "").replace(/İ/g, "i").replace(/I/g, "ı").toLowerCase();
    var m = { "ı": "i", "ş": "s", "ğ": "g", "ü": "u", "ö": "o", "ç": "c", "â": "a", "î": "i", "û": "u" };
    return s.replace(/[ışğüöçâîû]/g, function (c) { return m[c] || c; });
  }
  function yaziParcala(metin) {
    var kelimeler = [], parcalar = metin.split(/[^a-z]+/);
    for (var p = 0; p < parcalar.length; p++) {
      var parca = parcalar[p], i = 0;
      while (i < parca.length) {
        var bulundu = false;
        for (var k = 0; k < YAZI_KELIMELER.length; k++) {
          var w = YAZI_KELIMELER[k];
          if (parca.substr(i, w.length) === w) { kelimeler.push(w); i += w.length; bulundu = true; break; }
        }
        if (!bulundu) return null;
      }
    }
    return kelimeler;
  }
  function yaziTamsayi(kelimeler) {
    var sonuc = 0, mevcut = 0, gorulen = false;
    kelimeler.forEach(function (k) {
      if (YAZI_ATLA[k]) return;
      gorulen = true;
      if (k in YAZI_BIRIM) mevcut += YAZI_BIRIM[k];
      else if (k in YAZI_ONLUK) mevcut += YAZI_ONLUK[k];
      else if (k === "yuz") mevcut = (mevcut || 1) * 100;
      else if (k === "bin") { sonuc += (mevcut || 1) * 1000; mevcut = 0; }
      else {
        var c = YAZI_CARPAN[k];
        if (sonuc < c) sonuc = ((sonuc + mevcut) || 1) * c;
        else sonuc = sonuc + (mevcut || 1) * c;
        mevcut = 0;
      }
    });
    return gorulen ? sonuc + mevcut : null;
  }
  function turkceYaziTutaraCevir(metin) {
    if (metin && typeof metin === "object") metin = metin.deger;
    if (metin === null || metin === undefined) return null;
    var ham = String(metin).trim();
    if (!ham) return null;
    if (/^[\d.,\s#*]+(tl|try|₺)?$/i.test(ham)) { var t0 = tutar(ham); return t0 ? parseFloat(t0) : null; }
    var s = yaziSadelestir(ham).replace(/[#*()\[\]{}"':;_\-\/]+/g, " ");
    var kurus = 0, ana = s, m = /kurus/.exec(s);
    if (m) ana = s.slice(0, m.index);
    var kel = yaziParcala(ana);
    if (kel === null) return null;
    if (m) {
      var sonLira = -1;
      kel.forEach(function (k, idx) { if (k === "lira" || k === "lirasi" || k === "tl") sonLira = idx; });
      var kurusKel = [];
      if (sonLira >= 0) { kurusKel = kel.slice(sonLira + 1); kel = kel.slice(0, sonLira + 1); }
      else if (!kel.some(function (k) { return !YAZI_ATLA[k]; })) { kurusKel = kel; kel = []; }
      if (kurusKel.length) {
        var kv = yaziTamsayi(kurusKel);
        if (kv !== null && kv >= 0 && kv < 100) kurus = kv;
      } else {
        var rk = /^\s*(\d{1,2})(?!\d)/.exec(s.slice(m.index + m[0].length));
        if (rk) kurus = parseInt(rk[1], 10);
      }
    }
    var tam = yaziTamsayi(kel);
    if (tam === null) { tam = 0; if (!kurus) return null; }
    if (tam <= 0 && !kurus) return null;
    return Math.round((tam + kurus / 100) * 100) / 100;
  }
  function trPara(x) {
    var p = (Math.round(Number(x) * 100) / 100).toFixed(2).split(".");
    return p[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".") + "," + p[1];
  }
  function sayiya(v) { var t = tutar(v); return t ? parseFloat(t) : null; }
  function ttk676Uygula(sn) {
    if (!sn || typeof sn !== "object") return sn;
    var yaziHam = sn.tutar_yazi;
    if (!duz(yaziHam) && sn.senet && typeof sn.senet === "object") {
      yaziHam = sn.senet.tutar_yazi;
      if (!sn.tutar_rakam) sn.tutar_rakam = sn.senet.tutar_rakam;
    }
    var yaziMetin = duz(yaziHam);
    if (!yaziMetin && /[A-Za-zÇĞİÖŞÜçğıöşü]/.test(duz(sn.tutar))) { yaziHam = duz(sn.tutar); yaziMetin = yaziHam; }
    if (!yaziMetin) return sn;
    var yazi = turkceYaziTutaraCevir(yaziHam);
    if (yazi === null || !(yazi > 0)) return sn;
    var rakam = sayiya(sn.tutar_rakam);
    var mevcut = sayiya(sn.tutar);
    var kars = mevcut !== null ? mevcut : rakam;
    if (kars !== null && Math.abs(yazi - kars) <= 0.01) return sn;
    var rakamG = rakam !== null ? rakam : mevcut;
    var temiz = yaziMetin.replace(/^[#*\s]+|[#*\s]+$/g, "");
    var notu = rakamG !== null
      ? ("TTK m. 676: Rakamla " + trPara(rakamG) + " TL yazsa da yazıyla '" + temiz + "' yazdığı için " + trPara(yazi) + " TL esas alındı.")
      : ("TTK m. 676: Tutar yazıyla '" + temiz + "' olarak yazdığı için " + trPara(yazi) + " TL esas alındı.");
    if (sn.tutar && typeof sn.tutar === "object") { sn.tutar = Object.assign({}, sn.tutar, { deger: yazi.toFixed(2), durum: "supheli", neden: notu }); }
    else sn.tutar = yazi.toFixed(2);
    sn.tutar_durum = "tereddutlu";
    sn.tutar_not = notu;
    return sn;
  }
  function ttk676Liste(liste) { (liste || []).forEach(function (x) { try { ttk676Uygula(x); } catch (e) { } }); return liste; }

  function duz(v) {
    if (v && typeof v === "object") v = v.deger;
    return (v === null || v === undefined) ? "" : String(v).trim();
  }
  function tarih(v) {
    var m = /^(\d{1,2})[.\/\-\s](\d{1,2})[.\/\-\s](\d{4})$/.exec(duz(v));
    if (!m) return "";
    return ("0" + m[1]).slice(-2) + "/" + ("0" + m[2]).slice(-2) + "/" + m[3];
  }
  function tutar(v) {
    if (v && typeof v === "object") v = v.deger;
    if (v === null || v === undefined || v === "") return "";
    if (typeof v === "number") return v > 0 ? v.toFixed(2) : "";
    var s = String(v).replace(/(tl|try|eur|usd|gbp|₺|€|\$|£)/gi, "").replace(/[\s#*]+/g, "");
    if (!s || !/^[\d.,]+$/.test(s)) return "";
    if (s.indexOf(",") >= 0 && s.indexOf(".") >= 0) {
      s = s.lastIndexOf(",") > s.lastIndexOf(".") ? s.replace(/\./g, "").replace(",", ".") : s.replace(/,/g, "");
    } else if (s.indexOf(",") >= 0) {
      var p = s.split(",");
      s = (p.length > 2 || p[p.length - 1].length === 3) ? s.replace(/,/g, "") : s.replace(",", ".");
    } else if (s.indexOf(".") >= 0) {
      var q = s.split(".");
      if (q.length > 2 || (q.length === 2 && q[1].length === 3)) s = s.replace(/\./g, "");
    }
    var f = parseFloat(s);
    return (isFinite(f) && f > 0) ? f.toFixed(2) : "";
  }
  function sayfaNo(sn) {
    var n = parseInt(duz(sn && sn.sayfa), 10);
    return (isFinite(n) && n >= 1) ? n : null;
  }
  function parca(sn) {
    sn = sn || {};
    return [duz(sn.tur).toLowerCase(), tarih(sn.vade) || tarih(sn.ibraz_tarihi), tarih(sn.tanzim), tutar(sn.tutar),
      duz(sn.cek_no).replace(/\s+/g, "").toUpperCase(), duz(sn.senet_no).replace(/\s+/g, "").toUpperCase()];
  }
  function hayalet(sn) { return !parca(sn).slice(1).some(function (x) { return !!x; }); }
  function celisir(a, b) {
    var pa = parca(a), pb = parca(b);
    for (var i = 1; i < pa.length; i++) if (pa[i] && pb[i] && pa[i] !== pb[i]) return true;
    return false;
  }
  function hamListe(ham) {
    if (!ham || typeof ham !== "object") return [];
    var ks = ["senetler", "evraklar"];
    for (var i = 0; i < ks.length; i++) {
      var l = ham[ks[i]];
      if (Array.isArray(l)) {
        var o = l.filter(function (x) { return x && typeof x === "object"; });
        if (o.length) return o;
      }
    }
    return [];
  }
  function ilkListe(parsed) {
    var l = hamListe(parsed);
    if (!l.length && parsed && typeof parsed === "object" && (parsed.tutar || parsed.vade || parsed.tanzim || (parsed.senet && typeof parsed.senet === "object"))) {
      var tek = (parsed.senet && typeof parsed.senet === "object") ? parsed.senet : parsed;
      l = [tek];
    }
    var g = l.filter(function (x) { return !hayalet(x); });
    return g.length ? g : l;
  }
  function tekillestir(liste) {
    liste = (liste || []).filter(function (x) { return x && typeof x === "object"; });
    var gercek = liste.filter(function (x) { return !hayalet(x); });
    if (!gercek.length) gercek = liste.slice(0, 1);
    var sonuc = [];
    gercek.forEach(function (sn) {
      var hedef = null, ps = parca(sn);
      for (var i = 0; i < sonuc.length; i++) {
        var pv = parca(sonuc[i]);
        if (pv.slice(1).join("|") === ps.slice(1).join("|") && (!pv[0] || !ps[0] || pv[0] === ps[0])) { hedef = sonuc[i]; break; }
      }
      if (!hedef) {
        var adaylar = sonuc.filter(function (v) {
          if (celisir(v, sn)) return false;
          var pv = parca(v);
          return !(ps[1] || ps[4] || ps[5]) || !(pv[1] || pv[4] || pv[5]);
        });
        if (adaylar.length === 1) hedef = adaylar[0];
      }
      if (!hedef) { sonuc.push(Object.assign({}, sn)); return; }
      Object.keys(sn).forEach(function (k) {
        if (k === "sayfa") { if (!hedef.sayfa && sn.sayfa) hedef.sayfa = sn.sayfa; return; }
        if (!duz(hedef[k]) && duz(sn[k])) hedef[k] = sn[k];
      });
    });
    return sonuc;
  }
  function sirala(liste) {
    function key(sn) {
      var p = parca(sn), t = p[1] || p[2];
      var m = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(t);
      return m ? (m[3] + m[2] + m[1]) : "99999999";
    }
    return liste.map(function (x, i) { return [x, i]; }).sort(function (a, b) {
      var ka = key(a[0]), kb = key(b[0]);
      return ka < kb ? -1 : ka > kb ? 1 : a[1] - b[1];
    }).map(function (x) { return x[0]; });
  }
  function kontrolSayfalari(ilk, n) {
    var say = {}, etiketsiz = false;
    ilk.forEach(function (x) {
      var sf = sayfaNo(x);
      if (!sf || sf > n) etiketsiz = true; else say[sf] = (say[sf] || 0) + 1;
    });
    var out = [], i;
    if (etiketsiz) {
      if (ilk.length < 2 || ilk.length <= n) for (i = 1; i <= n; i++) out.push(i);
    } else {
      for (i = 1; i <= n; i++) if ((say[i] || 0) < 2) out.push(i);
    }
    return out;
  }
  function rozet(adet, sayfa, tur) {
    if (adet <= 1) return "";
    var ad = tur === "cek" ? "çek" : (tur === "bono" ? "bono" : "evrak");
    return sayfa <= 1 ? ("📄 1 sayfada " + adet + " ayrı " + ad + " tespit edildi") : ("📄 " + sayfa + " sayfada " + adet + " ayrı " + ad + " tespit edildi");
  }

  function pdfMi(f) { return !!(f && (f.type === "application/pdf" || /\.pdf$/i.test(f.name || ""))); }

  function yukleGorsel(file) {
    return new Promise(function (res, rej) {
      var url = URL.createObjectURL(file);
      var im = new Image();
      im.onload = function () { res({ im: im, url: url }); };
      im.onerror = function () { URL.revokeObjectURL(url); rej(new Error("görüntü açılamadı")); };
      im.src = url;
    });
  }
  function kes(im, x0, y0, x1, y1) {
    var w = Math.max(1, Math.round(x1 - x0)), h = Math.max(1, Math.round(y1 - y0));
    var oran = Math.min(1, 1800 / Math.max(w, h));
    var cv = document.createElement("canvas");
    cv.width = Math.round(w * oran); cv.height = Math.round(h * oran);
    var ctx = cv.getContext("2d");
    ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, cv.width, cv.height);
    ctx.drawImage(im, x0, y0, w, h, 0, 0, cv.width, cv.height);
    var b64 = cv.toDataURL("image/jpeg", 0.9).split(",")[1] || "";
    cv.width = 0; cv.height = 0;
    return b64;
  }
  async function bantlar(file) {
    var g = await yukleGorsel(file);
    try {
      var im = g.im, w = im.naturalWidth, h = im.naturalHeight, out = [];
      out.push({ etiket: "ÜST yarısı", b64: kes(im, 0, 0, w, h * 0.55) });
      out.push({ etiket: "ALT yarısı", b64: kes(im, 0, h * 0.45, w, h) });
      if (w / Math.max(h, 1) >= 0.95) {
        out.push({ etiket: "SOL yarısı", b64: kes(im, 0, 0, w * 0.55, h) });
        out.push({ etiket: "SAĞ yarısı", b64: kes(im, w * 0.45, 0, w, h) });
      }
      if (h / Math.max(w, 1) >= 1.6) out.push({ etiket: "ORTA bölümü", b64: kes(im, 0, h * 0.30, w, h * 0.70) });
      return out;
    } finally { URL.revokeObjectURL(g.url); }
  }

  async function geminiCagir(key, istem, parcalar, modeller) {
    var sonHata = "";
    for (var i = 0; i < modeller.length; i++) {
      var m = modeller[i];
      try {
        var r = await fetch("https://generativelanguage.googleapis.com/v1beta/models/" + m + ":generateContent?key=" + encodeURIComponent(key), {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ contents: [{ role: "user", parts: [{ text: istem }].concat(parcalar) }], generationConfig: { temperature: 0, responseMimeType: "application/json" } })
        });
        if (r.ok) {
          var j = await r.json();
          var txt = (j.candidates && j.candidates[0] && j.candidates[0].content.parts.map(function (p) { return p.text || ""; }).join("")) || "";
          return JSON.parse(txt.replace(/^```json|```$/g, "").trim());
        }
        sonHata = m + " HTTP " + r.status;
      } catch (e) { sonHata = e.message; }
    }
    throw new Error(sonHata || "bant okunamadı");
  }

  /* files: yüklenen dosyalar (sıra = sayfa sırası; PDF sayfa sayısı bilinmediği için PDF 1 sayfa sayılır)
     parsed: ilk Gemini yanıtı. Dönüş: {liste, rozet, bant} */
  async function tamamla(files, parsed, key, modeller) {
    var liste = ilkListe(parsed);
    var gorseller = (files || []).filter(function (f) { return f && !pdfMi(f) && /^image\//i.test(f.type || "image/"); });
    var pdfVar = (files || []).some(pdfMi);
    var n = gorseller.length;
    var bantYapildi = false;
    if (n > 0 && key) {
      var kontrol = kontrolSayfalari(liste, n);
      if (pdfVar && liste.length >= 2) kontrol = [];
      if (kontrol.length) {
        var parcalar = [], aciklama = [];
        for (var c = 0; c < Math.min(kontrol.length, 12); c++) {
          var i = kontrol[c];
          try {
            var bl = await bantlar(gorseller[i - 1]);
            bl.forEach(function (b) {
              parcalar.push({ inline_data: { mime_type: "image/jpeg", data: b.b64 } });
              aciklama.push("Görsel " + parcalar.length + ": " + i + ". sayfanın " + b.etiket);
            });
          } catch (e) { /* görüntü bölünemezse ilk sonuç kalır */ }
        }
        if (parcalar.length) {
          try {
            var ham2 = await geminiCagir(key, BANT_ISTEMI + "\nGörsel sırası:\n" + aciklama.join("\n"), parcalar, modeller);
            bantYapildi = true;
            var ek = hamListe(ham2);
            if (!ek.length && ham2 && (ham2.tutar || ham2.vade)) ek = [ham2];
            if (kontrol.length === 1) ek.forEach(function (x) { x.sayfa = kontrol[0]; });
            liste = liste.concat(ek);
          } catch (e) { /* bant kontrolü başarısızsa ilk okuma kullanılır */ }
        }
      }
    }
    ttk676Liste(liste);
    liste = sirala(tekillestir(liste));
    ttk676Liste(liste);
    var sayfaSayisi = Math.max(1, (files || []).length);
    var tur = duz(liste[0] && liste[0].tur) || duz(parsed && parsed.tur);
    return { liste: liste, rozet: rozet(liste.length, sayfaSayisi, tur), bant: bantYapildi };
  }

  function rozetGoster(metin) {
    var el = document.getElementById("cokluEvrakRozet");
    if (!el) {
      var kap = document.getElementById("evrakListesi") || document.getElementById("evrakEkleBtn");
      if (!kap) return;
      el = document.createElement("div");
      el.id = "cokluEvrakRozet";
      el.style.cssText = "display:none;margin:8px 0;padding:10px 12px;border-radius:10px;background:#e8f6ec;border:2px solid #2e8b57;color:#1d5c38;font-weight:700";
      var hedef = kap.parentElement || kap;
      hedef.insertBefore(el, kap.nextSibling);
    }
    el.textContent = metin || "";
    el.style.display = metin ? "block" : "none";
  }

  root.UYAP_COKLU_EVRAK = { TTK676_KURALI: TTK676_KURALI, turkceYaziTutaraCevir: turkceYaziTutaraCevir, ttk676Uygula: ttk676Uygula, ttk676Liste: ttk676Liste, KURAL: KURAL, tamamla: tamamla, tekillestir: tekillestir, sirala: sirala, ilkListe: ilkListe, kontrolSayfalari: kontrolSayfalari, rozet: rozet, rozetGoster: rozetGoster, duz: duz };
})(typeof window !== "undefined" ? window : globalThis);
