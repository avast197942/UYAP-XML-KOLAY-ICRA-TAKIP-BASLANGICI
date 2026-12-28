/* v1.23.0 / Mobil PWA v23 — tek sayfada birden fazla bono/çek */
(function (root) {
  "use strict";
  var KURAL = " ÖNEMLİ — TEK SAYFADA BİRDEN FAZLA BONO/ÇEK OLABİLİR! Her sayfayı yukarıdan aşağıya (üst, orta, alt) ve soldan sağa tara. Sayfadaki her ayrı bono veya çeki say. Bulduğun HER bono/çeki \"senetler\" dizisinde AYRI bir öğe olarak döndür; ilkini okuduktan sonra ASLA durma! Sıralı bonolar/çekler çoğu zaman aynı borçlu, aynı alacaklı, aynı tutar ve aynı tanzim tarihine sahiptir; yalnızca vade (ödeme günü) veya çek no / senet no farklıdır. Vadesi, keşide/tanzim tarihi, çek no veya senet no farklı olan her evrakı AYRI listele! Aynı bono/çekin ön ve arka yüzü ayrı evrak değildir. Her öğeye bulunduğu sayfanın numarasını \"sayfa\" olarak yaz (ilk görüntü/sayfa = 1). Yanıta şunu da ekle: \"sayfa_evrak_sayisi\":1,\"senetler\":[{\"sayfa\":1,\"tur\":\"bono|cek\",\"tutar\":\"\",\"para\":\"\",\"tanzim\":\"GG/AA/YYYY\",\"vade\":\"GG/AA/YYYY\",\"ibraz_tarihi\":\"\",\"cek_no\":\"\",\"senet_no\":\"\",\"banka_adi\":\"\",\"banka_sube_adi\":\"\",\"tanzim_yeri\":\"\"}]. Üst düzey tutar/tanzim/vade alanlarına senetler dizisinin ilk öğesini yaz.";

  var BANT_ISTEMI = "Sen bir Türk icra hukuku belge okuma asistanısın. Ekteki görseller AYNI sayfanın parçalarıdır (üst yarı / alt yarı; yatay sayfada ayrıca sol yarı / sağ yarı). Görsellerin sırası ve hangi parçaya ait olduğu aşağıda yazılıdır. ÖNEMLİ — TEK SAYFADA BİRDEN FAZLA BONO/ÇEK OLABİLİR! Her parçayı üst, orta, alt ve soldan sağa tara. Üstteki ve alttaki her ayrı bono/çeki eksiksiz oku ve senetler dizisinde ayrı ayrı döndür! İlkini okuduktan sonra ASLA durma. Sıralı bonolar/çekler çoğu zaman aynı borçlu, alacaklı, tutar ve tanzim tarihine sahiptir; yalnızca ödeme günü (vade) veya çek no / senet no farklıdır; bunları ayrı listele. Aynı bono iki parçada birden görünüyorsa onu yalnızca BİR kez yaz. Yarım kesilmiş ve hiçbir tutar/tarih okunamayan parçayı evrak olarak yazma. ASLA tahmin yapma. Yalnızca şu JSON ile yanıt ver: {\"senetler\":[{\"sayfa\":1,\"tur\":\"bono|cek\",\"tutar\":\"\",\"para\":\"\",\"tanzim\":\"GG/AA/YYYY\",\"vade\":\"GG/AA/YYYY\",\"ibraz_tarihi\":\"\",\"cek_no\":\"\",\"senet_no\":\"\",\"banka_adi\":\"\",\"banka_sube_adi\":\"\"}]}";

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
    liste = sirala(tekillestir(liste));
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

  root.UYAP_COKLU_EVRAK = { KURAL: KURAL, tamamla: tamamla, tekillestir: tekillestir, sirala: sirala, ilkListe: ilkListe, kontrolSayfalari: kontrolSayfalari, rozet: rozet, rozetGoster: rozetGoster, duz: duz };
})(typeof window !== "undefined" ? window : globalThis);
