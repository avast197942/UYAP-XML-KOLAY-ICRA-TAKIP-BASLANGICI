/* v1.25.0 / Mobil PWA v25 ortak katman (masaüstü + mobil)
 * 1) Evrak - Takip Yolu Uyuşmazlığı Uyarısı ve Onay Penceresi (tüm takip yolları)
 * 2) Banka Alacaklı / GKS & Hesap Kat paneli + %5 BSMV (KodluBilgilerData.xml: 7177 ilamsız / 7178 ilamlı)
 * 3) Mobil bono/çek faiz başlangıcı masaüstü ile eşit (bono: vade+1, çek: ibraz, yoksa keşide)
 * 4) Çek ibraz süresi (TTK m. 796) ve bono ciranta/avalist protesto (TTK m. 714) uyarıları
 * 5) Ek Borçlu / Kefil / Ciranta / Avalist + "Tahsilde tekerrür olmamak kaydıyla"
 * 6) Taslak Kaydet / Taslak Yükle + otomatik yerel kayıt
 * 7) XML öncesi "UYAP'a Eklenecek Belgeler" kontrol listesi
 */
(function (root) {
  "use strict";
  if (root.UYAP_V125) return;
  var MASAUSTU = location.protocol !== "file:" && !!document.getElementById("ustSekmeler") || !!document.querySelector("[data-evrak]");
  var $ = function (s, k) { return (k || document).querySelector(s); };
  var $$ = function (s, k) { return Array.prototype.slice.call((k || document).querySelectorAll(s)); };

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function kucuk(s) { return String(s == null ? "" : s).replace(/İ/g, "i").replace(/I/g, "ı").toLowerCase(); }
  function duz(s) { return kucuk(s).replace(/ı/g, "i").replace(/ş/g, "s").replace(/ğ/g, "g").replace(/ü/g, "u").replace(/ö/g, "o").replace(/ç/g, "c").replace(/â/g, "a"); }
  function alan(v) { return v && typeof v === "object" ? (v.deger == null ? "" : String(v.deger)) : String(v == null ? "" : v); }
  function metinTopla(v, d) {
    d = d || 0; if (d > 6 || v == null) return "";
    if (Array.isArray(v)) return v.map(function (x) { return metinTopla(x, d + 1); }).join(" ");
    if (typeof v === "object") return Object.keys(v).map(function (k) { return metinTopla(v[k], d + 1); }).join(" ");
    return typeof v === "string" || typeof v === "number" ? String(v) : "";
  }
  function sayi(v) {
    if (v == null) return 0; if (typeof v === "number") return isFinite(v) ? v : 0;
    var s = String(v).trim().replace(/\s/g, ""); if (!s) return 0;
    if (s.indexOf(",") >= 0) s = s.replace(/\./g, "").replace(",", ".");
    var n = parseFloat(s); return isFinite(n) ? n : 0;
  }
  function tl(v) { return Number(v || 0).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function tarih(s) {
    s = String(s || "").trim(); var m = s.match(/^(\d{1,2})[\/.\-](\d{1,2})[\/.\-](\d{4})$/);
    if (m) return new Date(Date.UTC(+m[3], +m[2] - 1, +m[1]));
    m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/); if (m) return new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    return null;
  }

  var EVRAK_TURLERI = ["bono", "cek", "ilam", "ipotek_rehin", "kira_sozlesmesi", "nafaka_karari", "banka_kredi_ihtarname", "genel_alacak", "bilinmiyor"];
  var EVRAK_ADI = { bono: "Kambiyo Senedi (Bono)", cek: "Kambiyo Senedi (Çek)", ilam: "Mahkeme İlamı / Kararı", ipotek_rehin: "İpotek / Rehin Belgesi",
    kira_sozlesmesi: "Kira Sözleşmesi / Tahliye Taahhüdü", nafaka_karari: "Nafaka Kararı", banka_kredi_ihtarname: "Banka Kredi Sözleşmesi / Hesap Kat İhtarnamesi",
    genel_alacak: "Genel Alacak Belgesi (sözleşme / fatura / cari hesap)", bilinmiyor: "Belirsiz Evrak" };
  var MOD_ADI = { bono: "Kambiyo Senetlerine Mahsus Haciz Yolu - Bono (Örnek 10)", cek: "Kambiyo Senetlerine Mahsus Haciz Yolu - Çek (Örnek 10)",
    adi: "Genel Haciz Yolu - Adi Senet (Örnek 7)", ilam: "İlamlı İcra (Örnek 4-5)", kira: "Kira / Tahliye (Örnek 13 / 7 / 14)", nafaka: "Nafaka / Çocuk Teslimi",
    genel: "Genel Haciz Yolu (Örnek 7)", rehin: "İpotek & Rehin (Örnek 6 / 8 / 9)" };
  var ONERILEN = { bono: "bono", cek: "cek", ilam: "ilam", ipotek_rehin: "rehin", kira_sozlesmesi: "kira", nafaka_karari: "nafaka", banka_kredi_ihtarname: "genel", genel_alacak: "genel" };
  var UYUMLU = { bono: ["bono", "cek"], cek: ["bono", "cek"], ilam: ["ilam"], ipotek_rehin: ["rehin"], kira_sozlesmesi: ["kira"], nafaka_karari: ["nafaka", "ilam"],
    banka_kredi_ihtarname: ["genel", "rehin"], genel_alacak: ["genel", "adi"], bilinmiyor: ["bono", "cek", "adi", "ilam", "kira", "nafaka", "genel", "rehin"] };

  function tespitEvrakTuru(veri, kaynak) {
    if (veri && typeof veri === "object") {
      var m = duz(alan(veri.tespit_edilen_evrak_turu));
      if (EVRAK_TURLERI.indexOf(m) >= 0 && m !== "bilinmiyor") return m;
    }
    var metin = duz(metinTopla(veri)), ep = duz(kaynak || "");
    function var_() { for (var i = 0; i < arguments.length; i++) if (metin.indexOf(arguments[i]) >= 0) return true; return false; }
    var st = "";
    if (veri && typeof veri === "object") {
      if (veri.senet && typeof veri.senet === "object") st = duz(alan(veri.senet.tur));
      if (!st && Array.isArray(veri.senetler) && veri.senetler.length && typeof veri.senetler[0] === "object") st = duz(alan(veri.senetler[0].tur));
    }
    if (st === "cek" || (var_("cek no", "kesideci", "karsiliksiz", "cek hamili") && !var_("bono", "emre muharrer") && st !== "bono")) { if (st !== "bono") return "cek"; }
    if (st === "bono" || var_("bono", "emre muharrer senet", "emre yazili senet")) return "bono";
    if (var_("ipotek akit", "ipotek belgesi", "resmi senet", "ipotek derecesi", "tasinmaz rehni", "rehin sozlesmesi", "ticari isletme rehni", "tasinir rehni", "ipotekli")) return "ipotek_rehin";
    if (var_("genel kredi sozlesmesi", "hesap kat", "hesabin kat", "kredi sozlesmesi", "150/i", "banka ve sigorta muamele", "bsmv", "kredi karti sozlesmesi", "nakdi kredi")) return "banka_kredi_ihtarname";
    if (var_("nafaka")) return "nafaka_karari";
    if (var_("kira sozlesmesi", "tahliye taahhu", "kiraci", "kiralayan", "tahliye")) return "kira_sozlesmesi";
    if (ep.indexOf("ilam") >= 0) return "ilam";
    if (ep.indexOf("kira") >= 0) return "kira_sozlesmesi";
    if (ep.indexOf("nafaka") >= 0) return "nafaka_karari";
    if (ep.indexOf("rehin") >= 0) return "ipotek_rehin";
    if (var_("fatura", "cari hesap", "sozlesme", "dekont", "makbuz")) return "genel_alacak";
    if (ep.indexOf("senet") >= 0 || ep.indexOf("/api/oku") >= 0) return st === "adi" ? "genel_alacak" : "bono";
    return "bilinmiyor";
  }

  function uyumsuzluk(evrak, mod) {
    if (EVRAK_TURLERI.indexOf(evrak) < 0) evrak = "bilinmiyor";
    if (!MOD_ADI[mod]) mod = "genel";
    var uyumlu = UYUMLU[evrak].indexOf(mod) >= 0, onerilen = ONERILEN[evrak] || "";
    var s = { uyumsuz: !uyumlu, evrak: evrak, evrak_adi: EVRAK_ADI[evrak], mod: mod, mod_adi: MOD_ADI[mod], onerilen_mod: onerilen, onerilen_mod_adi: MOD_ADI[onerilen] || "", mesaj: "" };
    if (!uyumlu) {
      var normalde = MOD_ADI[onerilen] || "";
      if (evrak === "bono" || evrak === "cek") normalde = "Kambiyo Senetlerine Mahsus Haciz Yolu (Örnek 10)";
      s.mesaj = "Yüklenen evrak " + EVRAK_ADI[evrak] + " olarak tespit edildi. Normalde " + normalde + " uygulanır; yine de " + MOD_ADI[mod] + " ile devam etmek istiyor musunuz?";
    }
    return s;
  }

  function aktifMod() {
    if (MASAUSTU) {
      var b = $("[data-evrak].aktif"); if (b) return b.getAttribute("data-evrak");
      try { if (typeof durum !== "undefined" && durum.aktifSekme) return durum.aktifSekme; } catch (e) {}
      return "bono";
    }
    var m = $(".sekme-btn.aktif[data-tur]"); if (m) return m.getAttribute("data-tur");
    try { if (root.UYAP_BRIDGE && root.UYAP_BRIDGE.getTur) return root.UYAP_BRIDGE.getTur(); } catch (e) {}
    return "bono";
  }
  function sekmeyeGec(mod) {
    if (MASAUSTU) {
      if (typeof root.ustSekmeSec === "function") root.ustSekmeSec(mod);
      else { var b = $('[data-evrak="' + mod + '"]'); if (b) b.click(); }
    } else {
      var m = $('.sekme-btn[data-tur="' + mod + '"]'); if (m) m.click();
    }
    setTimeout(function () { panelleriYerlestir(); uyarilariYenile(); }, 300);
  }

  // ---------------- 1) uyuşmazlık penceresi ----------------
  var sonOcr = null, sonUyariAnahtar = "", bekleyenGecis = null;
  function uyusmazlikModal(s) {
    var m = document.getElementById("v125UyusmazlikModal");
    if (!m) { m = document.createElement("div"); m.id = "v125UyusmazlikModal"; document.body.appendChild(m); }
    m.style.cssText = "position:fixed;inset:0;background:rgba(0,0,0,.5);z-index:100000;display:flex;align-items:center;justify-content:center;padding:12px";
    var oneriAd = (s.evrak === "bono" || s.evrak === "cek") ? "Kambiyo - " + (s.evrak === "cek" ? "Çek" : "Bono") : (s.onerilen_mod_adi || "");
    m.innerHTML = '<div role="dialog" aria-modal="true" style="background:#fff;border-radius:12px;max-width:640px;width:100%;padding:18px 20px;box-shadow:0 10px 34px rgba(0,0,0,.35);border-top:6px solid #d97706">'
      + '<h3 style="margin:0 0 10px;color:#92400e">⚠️ Evrak – Takip Yolu Uyuşmazlığı Uyarısı</h3>'
      + '<div style="font-size:13px;margin-bottom:8px"><b>Tespit edilen evrak:</b> ' + esc(s.evrak_adi) + '<br><b>Seçili takip yolu:</b> ' + esc(s.mod_adi) + '</div>'
      + '<p id="v125UyusmazlikMetin" style="font-size:14.5px;line-height:1.5">' + esc(s.mesaj) + '</p>'
      + '<p class="kucuk" style="color:#555">Yanlış takip yolu seçimi, takibin iptali veya sürenin kaçırılması riskini doğurabilir. Lütfen takip yolunu kontrol ediniz.</p>'
      + '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">'
      + (s.onerilen_mod ? '<button type="button" id="v125DogruYolaGec" style="flex:1;background:#1d4ed8;color:#fff;border:0;border-radius:8px;padding:10px;font-weight:700;cursor:pointer">➡️ Doğru Takip Yoluna Geç (' + esc(oneriAd) + ')</button>' : "")
      + '<button type="button" id="v125BuYollaDevam" style="flex:1;background:#f3f4f6;border:1px solid #9ca3af;border-radius:8px;padding:10px;font-weight:600;cursor:pointer">Bu Yolla Devam Et (Onaylıyorum)</button>'
      + '</div></div>';
    var gec = document.getElementById("v125DogruYolaGec");
    if (gec) gec.onclick = function () {
      m.style.display = "none";
      var hedef = s.onerilen_mod;
      sekmeyeGec(hedef);
      setTimeout(function () { ocrVerisiniAktar(sonOcr, hedef); }, 500);
    };
    document.getElementById("v125BuYollaDevam").onclick = function () { m.style.display = "none"; };
  }

  function degerYaz(el, v) {
    if (!el || v == null || String(v).trim() === "") return false;
    if (String(el.value || "").trim() !== "") return false;
    el.value = String(v).trim();
    el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }
  function ocrVerisiniAktar(ocr, hedef) {
    if (!ocr) return;
    var t = ocr.veri || {};
    var tutar = alan((t.senet && t.senet.tutar) || t.tutar || (t.kalemler && t.kalemler[0] && t.kalemler[0].tutar));
    var vade = alan((t.senet && t.senet.vade) || t.vade), tanzim = alan((t.senet && t.senet.tanzim) || t.tanzim);
    try {
      if (!MASAUSTU) {
        if (hedef === "bono" || hedef === "cek") {
          var kart = $("#evrakKart");
          if (kart) {
            degerYaz($(".ev-tutar", kart), tutar); degerYaz($(".ev-vade", kart), vade); degerYaz($(".ev-tanzim", kart), tanzim);
            degerYaz($(".ev-ibraz", kart), alan((t.senet && t.senet.ibraz_tarihi) || t.ibraz_tarihi));
          }
        } else if (hedef === "genel") {
          degerYaz($("#mg_tar"), tanzim || vade || alan(t.belge_tarihi));
          var kl = $("#mobGenelKart input");
          if (tutar && kl) { /* kalem tutarı kullanıcı tarafından kontrol edilir */ }
        }
      } else {
        if (hedef === "bono" || hedef === "cek") {
          var g = function (a) { return document.querySelector('[data-alan="' + a + '"]'); };
          degerYaz(g("senet.tutar"), tutar); degerYaz(g("senet.vade"), hedef === "cek" ? (alan((t.senet && t.senet.ibraz_tarihi) || t.ibraz_tarihi) || vade) : vade); degerYaz(g("senet.tanzim"), tanzim);
        }
      }
    } catch (e) { console.warn("v125 aktarım", e); }
    bilgiSeridi("OCR ile okunan bilgiler " + (MOD_ADI[hedef] || hedef) + " sekmesine aktarıldı; lütfen alanları kontrol edin.");
  }
  function bilgiSeridi(msg) {
    var s = document.getElementById("v125BilgiSerit");
    if (!s) { s = document.createElement("div"); s.id = "v125BilgiSerit"; s.style.cssText = "position:fixed;bottom:14px;left:50%;transform:translateX(-50%);background:#1e3a8a;color:#fff;padding:9px 14px;border-radius:8px;z-index:100001;font-size:13px;max-width:92vw;box-shadow:0 4px 14px rgba(0,0,0,.3)"; document.body.appendChild(s); }
    s.textContent = msg; s.style.display = "block";
    clearTimeout(s.__t); s.__t = setTimeout(function () { s.style.display = "none"; }, 6000);
  }

  function ocrSonucuIsle(veri, kaynak) {
    if (!veri || typeof veri !== "object") return;
    if (veri.ok === false) return;
    var tur = tespitEvrakTuru(veri, kaynak);
    if (tur === "bilinmiyor") return;
    sonOcr = { veri: veri, tur: tur, kaynak: kaynak };
    var mod = aktifMod();
    if (tur === "banka_kredi_ihtarname" && (mod === "genel" || mod === "rehin")) { bankaOcrUygula(veri, mod); }
    var s = uyumsuzluk(tur, mod);
    if (!s.uyumsuz) return;
    var anahtar = tur + "|" + mod + "|" + metinTopla(veri).length;
    if (anahtar === sonUyariAnahtar) return;
    sonUyariAnahtar = anahtar;
    setTimeout(function () { sonUyariAnahtar = ""; }, 4000);
    uyusmazlikModal(s);
  }

  function kaynakAdi(url, init) {
    url = String(url || "");
    if (/\/api\/(oku|ilam-oku|kira-oku|nafaka-oku|genel-oku|rehin-oku)/.test(url)) return url.match(/\/api\/[a-z\-]+/)[0];
    if (/generativelanguage|openrouter|googleapis/.test(url)) {
      var govde = ""; try { govde = typeof init.body === "string" ? init.body : ""; } catch (e) {}
      var g = duz(govde);
      if (g.indexOf("vekaletname") >= 0 && g.indexOf("muvekkil") >= 0 && g.indexOf("senet") < 0) return "vekaletname";
      if (g.indexOf("ipotek") >= 0 || g.indexOf("rehin") >= 0) return "rehin";
      if (g.indexOf("kira") >= 0) return "kira";
      if (g.indexOf("nafaka") >= 0) return "nafaka";
      if (g.indexOf("ilam") >= 0 || g.indexOf("mahkeme") >= 0) return "ilam";
      if (g.indexOf("onerilen_sekme") >= 0) return "genel";
      return "senet";
    }
    return "";
  }
  function geminiMetniCoz(j) {
    try {
      var t = j.candidates && j.candidates[0] && j.candidates[0].content && j.candidates[0].content.parts && j.candidates[0].content.parts.map(function (p) { return p.text || ""; }).join("");
      if (!t && j.choices && j.choices[0]) t = j.choices[0].message && j.choices[0].message.content;
      if (!t) return null;
      t = String(t).replace(/^\s*\`\`\`(json)?/i, "").replace(/\`\`\`\s*$/, "");
      var a = t.indexOf("{"), b = t.lastIndexOf("}");
      if (a < 0 || b < a) return null;
      return JSON.parse(t.slice(a, b + 1));
    } catch (e) { return null; }
  }
  (function fetchSar() {
    if (!root.fetch || root.__v125Fetch) return; root.__v125Fetch = true;
    var OF = root.fetch;
    root.fetch = function (input, init) {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      init = init || {};
      // masaüstü: XML isteğine v125 alanlarını ekle
      try {
        if (MASAUSTU && /\/api\/(xml|ilam-xml|kira-xml|nafaka-xml|genel-xml|rehin-xml)$/.test(url.split("?")[0]) && typeof init.body === "string") {
          var f = JSON.parse(init.body);
          f.v125_ek_borclular = ekBorclularGecerli();
          f.v125_banka = bankaDurumu(url);
          init = Object.assign({}, init, { body: JSON.stringify(f) });
        }
      } catch (e) {}
      var p = OF.call(this, input, init);
      var kaynak = kaynakAdi(url, init);
      if (!kaynak || kaynak === "vekaletname") return p;
      return p.then(function (resp) {
        try {
          resp.clone().json().then(function (j) {
            var veri = /\/api\//.test(kaynak) ? j : geminiMetniCoz(j);
            if (veri) setTimeout(function () { ocrSonucuIsle(veri, kaynak); }, 700);
          }).catch(function () {});
        } catch (e) {}
        return resp;
      });
    };
  })();

  // ---------------- 5) ek borçlular ----------------
  var ekBorclular = [];
  var SIFATLAR = ["Müşterek Borçlu", "Müteselsil Kefil", "Ciranta", "Avalist"];
  function ekBorclularGecerli() { return ekBorclular.filter(function (b) { return String(b.ad || "").trim(); }); }
  function ekBorcluPaneliHtml() {
    var h = '<div class="v125EkBorcluPanel" style="border:1px solid #bfd3ea;background:#f5f9fe;border-radius:10px;padding:10px 12px;margin:10px 0">'
      + '<div style="font-weight:700;color:#1e3a8a;margin-bottom:6px">👥 Ek Borçlu / Müteselsil Kefil / Ciranta / Avalist</div>';
    ekBorclular.forEach(function (b, i) {
      h += '<div class="v125EkSatir" data-i="' + i + '" style="border:1px solid #d6e2f0;background:#fff;border-radius:8px;padding:8px;margin-bottom:6px;display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:6px">'
        + '<label>Sıfat<select data-k="sifat">' + SIFATLAR.map(function (s) { return '<option' + (b.sifat === s ? " selected" : "") + '>' + s + '</option>'; }).join("") + '</select></label>'
        + '<label>Ad / Unvan<input data-k="ad" value="' + esc(b.ad) + '"></label>'
        + '<label>T.C. / VKN<input data-k="kimlik" value="' + esc(b.kimlik) + '" inputmode="numeric"></label>'
        + '<label>Adres<input data-k="adres" value="' + esc(b.adres) + '"></label>'
        + '<label>PTT UETS (isteğe bağlı)<input data-k="uets" value="' + esc(b.uets) + '" placeholder="00000-00000-00000"></label>'
        + (b.sifat === "Müteselsil Kefil" ? '<label>Kefalet Limiti (TL)<input data-k="kefalet_limiti" value="' + esc(b.kefalet_limiti) + '"></label><label>Kefalet Tarihi<input data-k="kefalet_tarihi" value="' + esc(b.kefalet_tarihi) + '" placeholder="GG/AA/YYYY"></label>' : "")
        + '<div style="align-self:end"><button type="button" data-sil="' + i + '" style="cursor:pointer">🗑️ Sil</button></div></div>';
    });
    var kefilEksik = ekBorclular.some(function (b) { return b.sifat === "Müteselsil Kefil" && String(b.ad || "").trim() && (!String(b.kefalet_limiti || "").trim() || !String(b.kefalet_tarihi || "").trim()); });
    h += '<button type="button" class="v125EkEkle" style="cursor:pointer;background:#e0ecfa;border:1px solid #93b4dc;border-radius:8px;padding:7px 10px;font-weight:600">➕ Ek Borçlu / Kefil / Ciranta / Avalist Ekle</button>';
    if (ekBorclularGecerli().length) h += '<div style="margin-top:6px;font-size:12.5px;color:#1e3a8a">Her ek borçlu XML\'e ayrı &lt;taraf&gt; (Borçlu) olarak yazılır; takip açıklamasına "Tahsilde tekerrür olmamak kaydıyla" şerhi eklenir.</div>';
    if (kefilEksik) h += '<div style="margin-top:6px;padding:6px 8px;background:#fff7e6;border:1px solid #e0b040;border-radius:6px;font-size:12.5px">⚠️ TBK m. 583: Kefalet sözleşmesi yazılı olmalı; kefilin sorumlu olacağı azamî miktar (kefalet limiti) ile kefalet tarihi kefilin el yazısıyla belirtilmelidir. Eksik alanları kontrol edin.</div>';
    h += '<div class="v125ProtestoUyari"></div></div>';
    return h;
  }
  function ekBorcluPanelleriCiz() {
    $$(".v125EkBorcluPanel").forEach(function (p) { var tmp = document.createElement("div"); tmp.innerHTML = ekBorcluPaneliHtml(); p.replaceWith(tmp.firstChild); });
    baglaEkBorclu();
    uyarilariYenile();
  }
  function baglaEkBorclu() {
    $$(".v125EkBorcluPanel").forEach(function (p) {
      var ekle = $(".v125EkEkle", p);
      if (ekle) ekle.onclick = function () { ekBorclular.push({ sifat: "Müşterek Borçlu", ad: "", kimlik: "", adres: "", uets: "", kefalet_limiti: "", kefalet_tarihi: "" }); ekBorcluPanelleriCiz(); otoKaydet(); };
      $$("[data-sil]", p).forEach(function (b) { b.onclick = function () { ekBorclular.splice(+b.getAttribute("data-sil"), 1); ekBorcluPanelleriCiz(); otoKaydet(); }; });
      $$("[data-k]", p).forEach(function (el) {
        el.onchange = el.oninput = function () {
          var i = +el.closest(".v125EkSatir").getAttribute("data-i");
          if (!ekBorclular[i]) return;
          ekBorclular[i][el.getAttribute("data-k")] = el.value;
          if (el.getAttribute("data-k") === "sifat") ekBorcluPanelleriCiz(); else uyarilariYenile();
          otoKaydet();
        };
      });
    });
  }

  // ---------------- 2) banka paneli ----------------
  var banka = { genel: { aktif: false, islemis_faiz: "", bsmv: "", bsmv_elle: false, faiz_orani: "", noter_tarih: "", noter_yevmiye: "" },
                rehin: { aktif: false, islemis_faiz: "", bsmv: "", bsmv_elle: false, faiz_orani: "", noter_tarih: "", noter_yevmiye: "" } };
  function bankaPaneliHtml(mod) {
    var b = banka[mod];
    var bsmv = b.bsmv_elle ? b.bsmv : (sayi(b.islemis_faiz) > 0 ? tl(Math.round(sayi(b.islemis_faiz) * 5) / 100) : b.bsmv);
    return '<div class="v125BankaPanel" data-mod="' + mod + '" style="border:1px solid #bfd3ea;background:#f5f9fe;border-radius:10px;padding:10px 12px;margin:10px 0">'
      + '<label style="font-weight:700;color:#1e3a8a;cursor:pointer"><input type="checkbox" class="v125BankaAktif"' + (b.aktif ? " checked" : "") + '> 🏦 Banka Alacaklı / GKS &amp; Hesap Kat</label>'
      + (b.aktif ? '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:6px;margin-top:8px">'
        + '<label>İşlemiş Temerrüt Faizi (TL)<input data-b="islemis_faiz" value="' + esc(b.islemis_faiz) + '" placeholder="Boşsa XML\'deki işlemiş faiz esas alınır"></label>'
        + '<label>%5 BSMV (TL)<input data-b="bsmv" value="' + esc(bsmv) + '"></label>'
        + '<label>Sözleşme Akdi / Temerrüt Faiz Oranı (%)<input data-b="faiz_orani" value="' + esc(b.faiz_orani) + '"></label>'
        + '<label>Noter Hesap Kat İhtarname Tarihi<input data-b="noter_tarih" value="' + esc(b.noter_tarih) + '" placeholder="GG/AA/YYYY"></label>'
        + '<label>Noter Yevmiye No<input data-b="noter_yevmiye" value="' + esc(b.noter_yevmiye) + '"></label></div>'
        + '<div style="margin-top:6px;padding:6px 8px;background:#eef6ff;border:1px solid #93b4dc;border-radius:6px;font-size:12.5px">ℹ️ %5 BSMV, işlemiş temerrüt faizi üzerinden hesaplanır ve XML\'e ayrı alacak kalemi (BSMV) olarak yazılır. Müteselsil kefilleri aşağıdaki "Ek Borçlu / Kefil" bölümünden sıfatı "Müteselsil Kefil" seçerek ekleyin (TBK m. 583).</div>'
        + (mod === "rehin" ? '<div style="margin-top:6px;padding:6px 8px;background:#fff7e6;border:1px solid #e0b040;border-radius:6px;font-size:12.5px">⚠️ İİK m. 150/ı: İpotek, bir cari hesap veya işleyecek kredi limiti sözleşmesi için verilmişse noter aracılığıyla hesap kat / hesap özeti tebliğ edilmeden ipoteğin paraya çevrilmesi yoluyla takip yapılamaz; noter tasdikli hesap özeti ve tebliğ şerhi eklenmelidir.</div>' : '<div style="margin-top:6px;padding:6px 8px;background:#fff7e6;border:1px solid #e0b040;border-radius:6px;font-size:12.5px">⚠️ Banka alacağında noter tasdikli hesap kat ihtarnamesi ve tebliğ şerhi takibin dayanağıdır; ihtarnamedeki kat tarihi ve tutarları kontrol edin.</div>')
        : "")
      + '</div>';
  }
  function bankaPanelleriCiz() {
    $$(".v125BankaPanel").forEach(function (p) { var tmp = document.createElement("div"); tmp.innerHTML = bankaPaneliHtml(p.getAttribute("data-mod")); p.replaceWith(tmp.firstChild); });
    baglaBanka();
  }
  function baglaBanka() {
    $$(".v125BankaPanel").forEach(function (p) {
      var mod = p.getAttribute("data-mod"), b = banka[mod];
      var cb = $(".v125BankaAktif", p); if (cb) cb.onchange = function () { b.aktif = cb.checked; bankaPanelleriCiz(); otoKaydet(); };
      $$("[data-b]", p).forEach(function (el) {
        el.oninput = function () {
          var k = el.getAttribute("data-b");
          if (k === "bsmv") { b.bsmv = el.value; b.bsmv_elle = String(el.value).trim() !== ""; }
          else { b[k] = el.value; if (k === "islemis_faiz" && !b.bsmv_elle) { var bi = $('[data-b="bsmv"]', p); if (bi) bi.value = sayi(el.value) > 0 ? tl(Math.round(sayi(el.value) * 5) / 100) : ""; } }
          otoKaydet();
        };
      });
    });
  }
  function bankaDurumu(url) {
    var mod = /rehin-xml/.test(url || "") ? "rehin" : (/genel-xml/.test(url || "") ? "genel" : "");
    if (!mod) return { aktif: false };
    var b = banka[mod];
    return { aktif: !!b.aktif, islemis_faiz: b.islemis_faiz, bsmv: b.bsmv_elle ? b.bsmv : "", faiz_orani: b.faiz_orani, noter_tarih: b.noter_tarih, noter_yevmiye: b.noter_yevmiye,
      kefiller: ekBorclularGecerli().filter(function (x) { return x.sifat === "Müteselsil Kefil"; }) };
  }
  function ilkSayi(v, anahtarlar) {
    var bulunan = 0;
    (function gez(o, d) {
      if (bulunan || !o || d > 5) return;
      if (Array.isArray(o)) { o.forEach(function (x) { gez(x, d + 1); }); return; }
      if (typeof o === "object") {
        Object.keys(o).forEach(function (k) {
          if (!bulunan && anahtarlar.some(function (a) { return duz(k).indexOf(a) >= 0; })) { var n = sayi(alan(o[k])); if (n > 0) bulunan = n; }
          gez(o[k], d + 1);
        });
      }
    })(v, 0);
    return bulunan;
  }
  function bankaOcrUygula(veri, mod) {
    var b = banka[mod]; if (!b) return;
    b.aktif = true;
    var f = ilkSayi(veri, ["islemis_faiz", "islemis_temerrut", "temerrut_faizi"]); if (f > 0 && !b.islemis_faiz) b.islemis_faiz = tl(f);
    var bs = ilkSayi(veri, ["bsmv"]); if (bs > 0) { b.bsmv = tl(bs); b.bsmv_elle = true; }
    var fo = ilkSayi(veri, ["temerrut_faiz_oran", "akdi_faiz", "faiz_oran"]); if (fo > 0 && !b.faiz_orani) b.faiz_orani = String(fo).replace(".", ",");
    bankaPanelleriCiz();
    bilgiSeridi("Banka kredi sözleşmesi / hesap kat ihtarnamesi tespit edildi: Banka Alacaklı paneli açıldı.");
  }

  // ---------------- 4) çek / bono uyarıları ----------------
  function cekIbrazUyarisi(keside, ibraz, kesideYeri, odemeYeri) {
    var ib = tarih(ibraz);
    if (!ib) return { seviye: "amber", mesaj: "Çekte bankaya ibraz tarihi girilmedi (TTK m. 796: aynı yerde 10 gün, farklı yerde 1 ay içinde ibraz şarttır)." };
    var ke = tarih(keside); if (!ke) return { seviye: "", mesaj: "" };
    var gun = Math.round((ib - ke) / 86400000);
    var ky = duz(kesideYeri).trim(), oy = duz(odemeYeri).trim();
    var sinir = (ky && oy && ky === oy) ? 10 : 30;
    if (gun > sinir) return { seviye: "kirmizi", mesaj: "TTK m. 796 ibraz süresi aşılmış olabilir (keşide ile ibraz arası " + gun + " gün; sınır " + sinir + " gün) — süresinde ibraz edilmeyen çekle kambiyo takibi (Örnek 10) yapılamaz, Genel Haciz (Örnek 7) değerlendirin." };
    return { seviye: "", mesaj: "" };
  }
  function mevcutCirantaVar() {
    try {
      if (MASAUSTU && typeof borcluVeri !== "undefined") return borcluVeri.some(function (b) { var r = duz((b && (b.rol || b.cirantaEtiket)) || ""); return r.indexOf("ciranta") >= 0 || r.indexOf("aval") >= 0; });
      if (!MASAUSTU && root.UYAP_BRIDGE && root.UYAP_BRIDGE.borclularTopla) return false;
    } catch (e) {}
    return false;
  }
  function cekListesi() {
    var L = [];
    if (MASAUSTU) {
      var g = function (a) { var e = document.querySelector('[data-alan="' + a + '"]'); return e ? e.value : ""; };
      L.push({ keside: g("senet.tanzim"), ibraz: g("senet.vade"), ky: g("senet.tanzim_yeri"), oy: g("senet.odeme_yeri") });
      try { if (typeof ekBonolar !== "undefined") ekBonolar.forEach(function (b) { L.push({ keside: b.tanzim, ibraz: b.vade || b.ibraz_tarihi, ky: b.tanzim_yeri, oy: b.odeme_yeri }); }); } catch (e) {}
    } else {
      $$("#evrakKart .ev-tanzim").forEach(function (t, i) {
        var kart = t.closest(".evrak-kart, .kart, div[data-ev]") || t.parentElement.parentElement.parentElement;
        var ib = kart ? $(".ev-ibraz", kart) : null, yer = kart ? $(".ev-yer", kart) : null;
        L.push({ keside: t.value, ibraz: ib ? ib.value : "", ky: yer ? yer.value : "", oy: "" });
      });
    }
    return L;
  }
  function uyarilariYenile() {
    var mod = aktifMod();
    var kutu = document.getElementById("v125KambiyoUyari");
    if (kutu) {
      var hs = [];
      if (mod === "cek") cekListesi().forEach(function (c, i) { var u = cekIbrazUyarisi(c.keside, c.ibraz, c.ky, c.oy); if (u.mesaj) hs.push({ u: u, ad: "Çek " + (i + 1) }); });
      if (mod === "bono") {
        var varMi = mevcutCirantaVar() || ekBorclularGecerli().some(function (b) { return b.sifat === "Ciranta" || b.sifat === "Avalist"; });
        if (varMi) hs.push({ u: { seviye: "amber", mesaj: "Cirantaya başvuru için vadeden itibaren 2 iş günü içinde ödememe protestosu (TTK m. 714) gereklidir; asıl borçlu (düzenleyen) ve onun lehine avalist için protesto aranmaz." }, ad: "Bono" });
      }
      kutu.innerHTML = hs.map(function (x) { var k = x.u.seviye === "kirmizi"; return '<div style="margin-top:6px;padding:7px 9px;border-radius:6px;font-size:12.5px;background:' + (k ? "#fdecea" : "#fff7e6") + ';border:1px solid ' + (k ? "#b42318" : "#e0b040") + ';color:' + (k ? "#b42318" : "#7a5200") + '">' + (k ? "🚨 " : "⚠️ ") + '<b>' + esc(x.ad) + ':</b> ' + esc(x.u.mesaj) + '</div>'; }).join("");
      kutu.style.display = hs.length ? "block" : "none";
    }
  }

  // ---------------- panellerin yerleşimi ----------------
  function gorunur(el) { return el && el.offsetParent !== null; }
  function hedefKap(mod) {
    var adaylar = [];
    if (MASAUSTU) {
      adaylar = { bono: ["#sec2Kart", "#sonuc"], cek: ["#sec2Kart"], adi: ["#sec2Kart"], ilam: ["#ilamXmlBtn"], kira: ["#ekXmlBtn"], nafaka: ["#ekXmlBtn"], genel: ["#ekXmlBtn"], rehin: ["#ekXmlBtn"] }[mod] || [];
    } else {
      adaylar = { bono: ["#evrakKart"], cek: ["#evrakKart"], adi: ["#evrakKart"], ilam: ["#ilamKart"], kira: ["#mobKiraKart"], nafaka: ["#mobNafakaKart"], genel: ["#mobGenelKart"], rehin: ["#mobRehinKart", "#rehinKart"] }[mod] || [];
    }
    for (var i = 0; i < adaylar.length; i++) { var e = $(adaylar[i]); if (e) return e; }
    return null;
  }
  function panelleriYerlestir() {
    var mod = aktifMod();
    var kap = hedefKap(mod);
    if (!kap) return;
    var yer = kap.parentElement;
    var id = "v125Kap_" + mod;
    var k = document.getElementById(id);
    if (!k) {
      k = document.createElement("div"); k.id = id; k.className = "v125Kap";
      var h = "";
      if (mod === "genel" || mod === "rehin") h += bankaPaneliHtml(mod);
      h += ekBorcluPaneliHtml();
      if (mod === "bono" || mod === "cek") h += '<div id="v125KambiyoUyari" style="display:none"></div>';
      k.innerHTML = h;
      if (kap.nextSibling) yer.insertBefore(k, kap.nextSibling); else yer.appendChild(k);
      // kambiyo uyarı kutusu tekil id taşır; diğer modlarda eski kutuyu kaldır
      $$("#v125KambiyoUyari").forEach(function (u, i) { if (!k.contains(u)) u.removeAttribute("id"); });
      baglaEkBorclu(); baglaBanka();
    }
    $$(".v125Kap").forEach(function (x) { x.style.display = x === k ? "" : "none"; });
    uyarilariYenile();
  }

  // ---------------- 7) ek belge kontrol listesi ----------------
  var BELGELER = {
    bono: ["Vekaletname + baro pulu / harç", "Bono aslı (icra dairesine / kasaya teslim)", "Varsa ödememe protestosu"],
    cek: ["Vekaletname + baro pulu / harç", "Çek aslı (arkalı-önlü, karşılıksız / ibraz şerhli)"],
    adi: ["Vekaletname + baro pulu / harç", "Adi senet aslı veya onaylı örneği"],
    ilam: ["Vekaletname", "Gerekçeli mahkeme kararı", "Kesinleşme şerhi (kesinleşmeye tabi ise)", "Varsa ıslah / hesap raporu"],
    genel: ["Vekaletname", "Sözleşme / fatura / ihtarname"],
    kira: ["Vekaletname", "Yazılı kira sözleşmesi (Örnek 14 ise tahliye taahhütnamesi aslı)", "Varsa ihtarname"],
    nafaka: ["Vekaletname", "Nafaka kararı / ara kararı"],
    rehin: ["Vekaletname", "İpotek akit tablosu / resmi senedi", "Güncel tapu kaydı", "İİK m. 150/ı kapsamında ise noter tasdikli hesap özeti ve tebliğ şerhi"]
  };
  function belgeListesiHtml(mod) {
    var l = (BELGELER[mod] || BELGELER.genel).slice();
    if ((mod === "genel" || mod === "rehin") && banka[mod] && banka[mod].aktif) l = l.concat(["Genel Kredi Sözleşmesi (GKS)", "Noter tasdikli hesap kat ihtarnamesi + tebliğ şerhi", "Varsa kefalet belgesi"]);
    if (ekBorclularGecerli().some(function (b) { return b.sifat === "Müteselsil Kefil"; }) && mod !== "genel" && mod !== "rehin") l.push("Varsa kefalet belgesi");
    return '<div id="v125BelgeListesi" style="margin:10px 0;padding:8px 10px;background:#f5f9fe;border:1px solid #bfd3ea;border-radius:8px;font-size:13px"><div style="font-weight:700;color:#1e3a8a">📎 UYAP\'a Eklenecek Belgeler</div><ul style="margin:4px 0 0;padding-left:18px">'
      + l.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + '</ul><div class="kucuk" style="color:#555">Kontrol listesidir; XML içeriğini değiştirmez.</div></div>';
  }
  function belgeListesiEkle() {
    setTimeout(function () {
      var modal = document.getElementById(MASAUSTU ? "onizlemeModal" : "mobOnizlemeModal");
      if (!modal || modal.style.display === "none") return;
      var icerik = document.getElementById(MASAUSTU ? "onizlemeIcerik" : "mobOnizlemeIcerik") || modal;
      var eski = document.getElementById("v125BelgeListesi"); if (eski) eski.remove();
      var tmp = document.createElement("div"); tmp.innerHTML = belgeListesiHtml(aktifMod());
      icerik.appendChild(tmp.firstChild);
    }, 250);
  }
  document.addEventListener("click", function (e) {
    var t = e.target && e.target.closest ? e.target.closest("button") : null; if (!t) return;
    var txt = (t.textContent || "") + " " + (t.id || "");
    if (/Önizle|xmlIndirBtn|xmlBtn|XmlBtn|onizleme/i.test(txt)) belgeListesiEkle();
    setTimeout(panelleriYerlestir, 200);
  }, true);

  // Kimlik teyit penceresine de liste ekle (kimlik teyidi gerekmediğinde önizleme penceresindeki liste görünür)
  (function kimlikSar() {
    var n = 0;
    var iv = setInterval(function () {
      n++;
      if (typeof root.kimlikTeyitModal === "function" && !root.kimlikTeyitModal.__v125) {
        var o = root.kimlikTeyitModal;
        var y = function () { var p = o.apply(this, arguments); setTimeout(kimlikListe, 30); return p; };
        y.__v125 = true; root.kimlikTeyitModal = y;
      }
      if (n > 40) clearInterval(iv);
    }, 250);
  })();
  function kimlikListe() {
    var m = document.getElementById("kimlikTeyitModal"); if (!m || m.style.display === "none") return;
    if (m.querySelector("#v125BelgeListesiKimlik")) return;
    var eski = m.querySelector("#v125BelgeListesiKimlik"); if (eski) eski.remove();
    var kart = m.firstElementChild; if (!kart) return;
    var tmp = document.createElement("div"); tmp.innerHTML = belgeListesiHtml(aktifMod()).replace('id="v125BelgeListesi"', 'id="v125BelgeListesiKimlik"');
    var btnSatir = kart.querySelector("#kimlikTeyitEvet"); btnSatir = btnSatir ? btnSatir.parentElement : null;
    if (btnSatir) kart.insertBefore(tmp.firstChild, btnSatir); else kart.appendChild(tmp.firstChild);
  }

  // Mobil: kimlik teyit penceresi modül içinde kapalı olduğundan DOM gözlemcisi ile liste eklenir
  (function kimlikGozlem() {
    if (typeof MutationObserver === "undefined") return;
    var go = function () { try { kimlikListe(); } catch (e) {} };
    var mo = new MutationObserver(go);
    var basla = function () { if (document.body) mo.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["style"] }); };
    if (document.body) basla(); else document.addEventListener("DOMContentLoaded", basla);
  })();

  // ---------------- 6) taslak ----------------
  var LS = "uyap_v125_taslak_oto";
  function kontrolAnahtari(el, i) {
    if (el.id) return "id:" + el.id;
    if (el.getAttribute("data-alan")) return "alan:" + el.getAttribute("data-alan") + ":" + $$('[data-alan="' + el.getAttribute("data-alan") + '"]').indexOf(el);
    var cls = (el.className || "").toString().split(/\s+/).filter(Boolean)[0];
    if (cls) return "cls:" + cls + ":" + $$("." + cls).indexOf(el);
    if (el.name) return "name:" + el.name + ":" + $$('[name="' + el.name + '"]').indexOf(el);
    return "idx:" + i;
  }
  function taslakAl() {
    var alanlar = [];
    $$("input, select, textarea").forEach(function (el, i) {
      if (el.type === "password" || el.type === "file" || el.closest(".v125EkBorcluPanel, .v125BankaPanel") || el.id === "v125TaslakDosya") return;
      if (/gemini|qwen|apikey|api_key/i.test(el.id || "")) return;
      alanlar.push({ k: kontrolAnahtari(el, i), v: el.value, c: !!el.checked, t: el.type });
    });
    return { bicim: "uyap-taslak", surum: "1.25.0", platform: MASAUSTU ? "masaustu" : "mobil", zaman: new Date().toISOString(), mod: aktifMod(),
      alanlar: alanlar, ek_borclular: ekBorclular, banka: banka };
  }
  function taslakUygula(t) {
    if (!t || t.bicim !== "uyap-taslak") throw new Error("Geçersiz taslak dosyası");
    if (t.mod) sekmeyeGec(t.mod);
    setTimeout(function () {
      var harita = {};
      $$("input, select, textarea").forEach(function (el, i) { harita[kontrolAnahtari(el, i)] = el; });
      (t.alanlar || []).forEach(function (a) {
        var el = harita[a.k]; if (!el || el.type === "password" || el.type === "file") return;
        if (el.type === "checkbox" || el.type === "radio") { if (el.checked !== a.c) { el.checked = a.c; el.dispatchEvent(new Event("change", { bubbles: true })); } }
        else if (el.value !== a.v) { el.value = a.v; el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("change", { bubbles: true })); }
      });
      ekBorclular = Array.isArray(t.ek_borclular) ? t.ek_borclular : [];
      if (t.banka && t.banka.genel) banka = t.banka;
      panelleriYerlestir(); ekBorcluPanelleriCiz(); bankaPanelleriCiz();
      bilgiSeridi("Taslak yüklendi. Lütfen alanları kontrol edin.");
    }, 600);
  }
  function taslakKaydet() {
    var d = new Date(), p = function (n) { return String(n).padStart(2, "0"); };
    var ad = "uyap-taslak-" + d.getFullYear() + p(d.getMonth() + 1) + p(d.getDate()) + "-" + p(d.getHours()) + p(d.getMinutes()) + ".json";
    var blob = new Blob([JSON.stringify(taslakAl(), null, 1)], { type: "application/json" });
    var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = ad; document.body.appendChild(a); a.click(); a.remove();
    try { localStorage.removeItem(LS + "_bekliyor"); } catch (e) {}
  }
  var otoZaman = null;
  function otoKaydet() {
    clearTimeout(otoZaman);
    otoZaman = setTimeout(function () { try { localStorage.setItem(LS, JSON.stringify(taslakAl())); } catch (e) {} }, 800);
  }
  function taslakCubugu() {
    if (document.getElementById("v125TaslakCubuk")) return;
    var hedef = document.querySelector("header"); if (!hedef) return;
    var d = document.createElement("div"); d.id = "v125TaslakCubuk"; d.style.cssText = "display:flex;gap:6px;align-items:center;flex-wrap:wrap";
    d.innerHTML = '<button type="button" id="v125TaslakKaydet" class="btn-mini" style="cursor:pointer;padding:5px 9px;border-radius:6px;border:1px solid #93b4dc;background:#eaf2fb">💾 Taslak Kaydet</button>'
      + '<button type="button" id="v125TaslakYukle" class="btn-mini" style="cursor:pointer;padding:5px 9px;border-radius:6px;border:1px solid #93b4dc;background:#eaf2fb">📂 Taslak Yükle</button>'
      + '<input type="file" id="v125TaslakDosya" accept=".json,application/json" style="display:none">';
    hedef.appendChild(d);
    $("#v125TaslakKaydet").onclick = taslakKaydet;
    $("#v125TaslakYukle").onclick = function () { $("#v125TaslakDosya").click(); };
    $("#v125TaslakDosya").onchange = function () {
      var f = this.files[0]; if (!f) return;
      f.text().then(function (s) { taslakUygula(JSON.parse(s)); }).catch(function (e) { alert("Taslak yüklenemedi: " + e.message); });
      this.value = "";
    };
  }
  function taslakGeriYuklemeSor() {
    var s = null; try { s = localStorage.getItem(LS); } catch (e) {}
    if (!s) return;
    var t; try { t = JSON.parse(s); } catch (e) { return; }
    if (!t || !t.zaman) return;
    var dolu = (t.alanlar || []).some(function (a) { return a.v && String(a.v).trim() && !/^\d{2}\/\d{2}\/\d{4}$/.test(a.v) && a.t !== "checkbox" && a.t !== "radio" && a.t !== "select-one"; });
    if (!dolu && !(t.ek_borclular || []).length) return;
    var b = document.createElement("div"); b.id = "v125TaslakSor";
    b.style.cssText = "position:fixed;bottom:12px;right:12px;background:#fff;border:1px solid #93b4dc;border-radius:10px;padding:10px 12px;z-index:99990;box-shadow:0 4px 16px rgba(0,0,0,.2);font-size:13px;max-width:320px";
    b.innerHTML = '<div>💾 Kaydedilmemiş bir taslak bulundu (' + esc(new Date(t.zaman).toLocaleString("tr-TR")) + '). Kaldığınız yerden devam etmek ister misiniz?</div>'
      + '<div style="display:flex;gap:6px;margin-top:6px"><button type="button" id="v125TaslakDevam" style="cursor:pointer">Devam Et</button><button type="button" id="v125TaslakYoksay" style="cursor:pointer">Yoksay</button></div>';
    document.body.appendChild(b);
    $("#v125TaslakDevam").onclick = function () { b.remove(); taslakUygula(t); };
    $("#v125TaslakYoksay").onclick = function () { b.remove(); try { localStorage.removeItem(LS); } catch (e) {} };
  }

  // ---------------- mobil XML son işlem (ek borçlu + BSMV) ----------------
  var KURUM = /(LİMİTED|LIMITED|LTD|A\.?\s?Ş\.?|ANONİM|ŞTİ|ŞİRKET|KOOPERATİF|BANKASI|HOLDİNG|SİGORTA|BELEDİYE)/i;
  function enBuyukId(doc) { var en = 0; $$("*", doc).forEach(function (e) { var m = (e.getAttribute("id") || "").match(/_(\d+)$/); if (m && m[1].length < 6) en = Math.max(en, +m[1]); }); return en; }
  function mobilXmlIsle(xml) {
    if (!xml || xml.indexOf("<exchangeData") < 0) return xml;
    var mod = aktifMod();
    var doc = new DOMParser().parseFromString(xml, "application/xml");
    if (doc.querySelector("parsererror")) return xml;
    var sayac = enBuyukId(doc);
    var yeni = function (o) { return o + "_" + (++sayac); };
    var degisti = false;
    var ek = ekBorclularGecerli();
    $$("dosya", doc).forEach(function (dosya) {
      var bankaMod = (mod === "genel" || mod === "rehin") ? mod : "";
      if (bankaMod && banka[bankaMod].aktif) {
        var b = banka[bankaMod];
        var kap = null; ["digerAlacak", "senet", "cek", "ilam"].forEach(function (tg) { var l = dosya.getElementsByTagName(tg); if (l.length) kap = l[l.length - 1]; });
        if (kap) {
          var kalemler = Array.prototype.slice.call(kap.getElementsByTagName("alacakKalemi"));
          var zaten = kalemler.some(function (k) { return k.getAttribute("alacakKalemKod") === "7177" || k.getAttribute("alacakKalemKod") === "7178"; });
          var faiz = sayi(b.islemis_faiz);
          if (!faiz) kalemler.forEach(function (k) { if (["7182", "10753", "11009", "11266"].indexOf(k.getAttribute("alacakKalemKod")) >= 0) faiz += sayi(k.getAttribute("alacakKalemTutar")); });
          faiz = Math.round(faiz * 100) / 100;
          var bsmv = b.bsmv_elle ? sayi(b.bsmv) : Math.round(faiz * 5) / 100;
          if (!zaten && bsmv > 0) {
            var ilamli = dosya.getAttribute("takipTuru") === "0";
            var orn = kalemler[kalemler.length - 1];
            var el = doc.createElement("alacakKalemi");
            el.setAttribute("id", yeni("kalem")); el.setAttribute("alacakKalemKod", ilamli ? "7178" : "7177"); el.setAttribute("alacakKalemKodTuru", "0");
            el.setAttribute("alacakKalemAdi", "BSMV"); el.setAttribute("alacakKalemKodAciklama", "BSMV");
            el.setAttribute("alacakKalemTutar", bsmv.toFixed(2)); el.setAttribute("alacakKalemIlkTutar", bsmv.toFixed(2));
            el.setAttribute("tutarTur", (orn && orn.getAttribute("tutarTur")) || "PRBRMTL"); el.setAttribute("tutarAdi", (orn && orn.getAttribute("tutarAdi")) || "TL - Türk Lirası");
            el.setAttribute("aciklama", "%5 BSMV (işlemiş temerrüt faizi " + tl(faiz) + " TL üzerinden)");
            if (orn) Array.prototype.forEach.call(orn.children, function (c) { if (c.tagName === "ref") el.appendChild(c.cloneNode(true)); });
            if (orn && orn.parentNode === kap) kap.insertBefore(el, orn.nextSibling); else kap.appendChild(el);
            degisti = true;
            var notlar = [];
            if (b.noter_tarih || b.noter_yevmiye) notlar.push("Noter tasdikli hesap kat ihtarnamesi" + (b.noter_tarih ? " " + b.noter_tarih + " tarihli" : "") + (b.noter_yevmiye ? " (Yevmiye No: " + b.noter_yevmiye + ")" : ""));
            ek.filter(function (x) { return x.sifat === "Müteselsil Kefil"; }).forEach(function (kf) {
              notlar.push("Müteselsil kefil " + kf.ad + (kf.kefalet_limiti ? ", kefalet limiti " + tl(sayi(kf.kefalet_limiti)) + " TL" : "") + (kf.kefalet_tarihi ? ", kefalet tarihi " + kf.kefalet_tarihi : "") + " (TBK m. 583)");
            });
            if (notlar.length) { var hak0 = dosya.getAttribute("alacaklininTalepEttigiHak") || ""; var ekn = notlar.join("; "); if (hak0.indexOf(ekn) < 0) dosya.setAttribute("alacaklininTalepEttigiHak", (hak0.trim() + " " + ekn + ".").trim()); }
          }
        }
      }
      if (!ek.length) return;
      var taraflar = Array.prototype.filter.call(dosya.children, function (c) { return c.tagName === "taraf"; });
      var borclular = taraflar.filter(function (t) { var r = t.getElementsByTagName("rolTur")[0]; return r && /BOR/.test((r.getAttribute("Rol") || "").toUpperCase().replace("Ç", "C")); });
      if (!borclular.length) return;
      var sablon = borclular[borclular.length - 1];
      var borcluIdler = borclular.map(function (t) { return t.getAttribute("id"); });
      var sonTaraf = taraflar[taraflar.length - 1];
      var yeniIdler = [];
      ek.forEach(function (b) {
        var ad = String(b.ad).trim(), kimlik = String(b.kimlik || "").replace(/\s/g, "");
        var kurum = kimlik.length === 10 || KURUM.test(ad);
        var t = doc.createElement("taraf"); t.setAttribute("id", yeni("taraf"));
        var kk = doc.createElement("kisiKurumBilgileri"); kk.setAttribute("id", yeni("KisiKurumBilgileri")); kk.setAttribute("ad", ad);
        if (kurum) { var kr = doc.createElement("kurum"); kr.setAttribute("kurumAdi", ad); kr.setAttribute("vergiNo", kimlik); kr.setAttribute("kamuOzel", "O"); kr.setAttribute("harcDurumu", "1"); kk.appendChild(kr); }
        else {
          var p = ad.split(/\s+/), soyad = p.length > 1 ? p[p.length - 1] : "", adi = p.length > 1 ? p.slice(0, -1).join(" ") : ad;
          var kt = doc.createElement("kisiTumBilgileri"); kt.setAttribute("id", yeni("kisiTumBilgileri")); kt.setAttribute("tcKimlikNo", kimlik); kt.setAttribute("adi", adi); kt.setAttribute("soyadi", soyad); kt.setAttribute("cinsiyeti", "E"); kk.appendChild(kt);
        }
        var sab = sablon.getElementsByTagName("adres")[0];
        var adr = doc.createElement("adres");
        var adres = String(b.adres || "").trim(); if (b.uets && adres.indexOf(b.uets) < 0) adres = (adres ? adres + " · " : "") + "PTT UETS Adresi: " + b.uets;
        adr.setAttribute("id", yeni("adres")); adr.setAttribute("adres", adres);
        adr.setAttribute("adresTuruAciklama", kurum ? "Yurt İçi İşyeri Adresi" : "Yurt İçi İkametgah Adresi"); adr.setAttribute("adresTuru", kurum ? "ADRTR00002" : "ADRTR00001");
        adr.setAttribute("ilKodu", (sab && sab.getAttribute("ilKodu")) || ""); adr.setAttribute("il", (sab && sab.getAttribute("il")) || ""); adr.setAttribute("ilce", ""); adr.setAttribute("ilceKodu", "");
        kk.appendChild(adr); t.appendChild(kk);
        var rt = doc.createElement("rolTur"); rt.setAttribute("Rol", "BORÇLU"); rt.setAttribute("rolID", "22"); t.appendChild(rt);
        dosya.insertBefore(t, sonTaraf.nextSibling); sonTaraf = t;
        yeniIdler.push(t.getAttribute("id"));
      });
      $$("alacakKalemi, senet, cek, digerAlacak, kontrat", doc).forEach(function (kap) {
        if (!dosya.contains(kap)) return;
        var refs = Array.prototype.filter.call(kap.children, function (c) { return c.tagName === "ref" && c.getAttribute("to") === "taraf"; });
        if (!refs.some(function (r) { return borcluIdler.indexOf(r.getAttribute("id")) >= 0; })) return;
        var son = refs[refs.length - 1];
        yeniIdler.forEach(function (nid) {
          if (refs.some(function (r) { return r.getAttribute("id") === nid; })) return;
          var r = doc.createElement("ref"); r.setAttribute("id", nid); r.setAttribute("to", "taraf");
          kap.insertBefore(r, son.nextSibling); son = r;
        });
      });
      var hak = dosya.getAttribute("alacaklininTalepEttigiHak") || "";
      if (kucuk(hak).indexOf("tekerrür") < 0) dosya.setAttribute("alacaklininTalepEttigiHak", (hak.trim() + " Tahsilde tekerrür olmamak kaydıyla.").trim());
      degisti = true;
    });
    if (!degisti) return xml;
    var decl = (xml.match(/^\s*(<\?xml[^>]*\?>)/) || [])[1] || '<?xml version="1.0" encoding="UTF-8"?>';
    var s = new XMLSerializer().serializeToString(doc.documentElement).replace(/\s+xmlns=""/g, "");
    s = s.replace(/></g, ">\n<");
    if (root.UYAP_V122 && root.UYAP_V122.dtdNormalize) { try { return root.UYAP_V122.dtdNormalize(decl + "\n" + s + "\n"); } catch (e) {} }
    return decl + "\n" + s + "\n";
  }
  if (!MASAUSTU) {
    var OB = root.Blob;
    var NB = function (parts, opts) {
      try { if (parts && parts.length === 1 && typeof parts[0] === "string" && parts[0].indexOf("<exchangeData") >= 0) parts = [mobilXmlIsle(parts[0])]; } catch (e) { console.warn("v125 blob", e); }
      return new OB(parts, opts);
    };
    NB.prototype = OB.prototype; root.Blob = NB;
    if (root.File) {
      var OFL = root.File;
      var NF = function (parts, name, opts) {
        try { if (parts && parts.length === 1 && typeof parts[0] === "string" && parts[0].indexOf("<exchangeData") >= 0) parts = [mobilXmlIsle(parts[0])]; } catch (e) {}
        return new OFL(parts, name, opts);
      };
      NF.prototype = OFL.prototype; root.File = NF;
    }
  }

  // ---------------- başlangıç ----------------
  function baslat() {
    taslakCubugu();
    panelleriYerlestir();
    taslakGeriYuklemeSor();
    document.addEventListener("input", function () { otoKaydet(); setTimeout(uyarilariYenile, 50); }, true);
    document.addEventListener("change", function () { otoKaydet(); setTimeout(function () { panelleriYerlestir(); uyarilariYenile(); }, 100); }, true);
    setInterval(panelleriYerlestir, 1500);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { setTimeout(baslat, 500); }); else setTimeout(baslat, 500);

  root.UYAP_V125 = { tespitEvrakTuru: tespitEvrakTuru, uyumsuzluk: uyumsuzluk, ocrSonucuIsle: ocrSonucuIsle, uyusmazlikModal: uyusmazlikModal,
    cekIbrazUyarisi: cekIbrazUyarisi, taslakAl: taslakAl, taslakUygula: taslakUygula, mobilXmlIsle: mobilXmlIsle, aktifMod: aktifMod,
    ekBorclular: function () { return ekBorclular; }, ekle: function (b) { ekBorclular.push(Object.assign({ sifat: "Müşterek Borçlu", ad: "", kimlik: "", adres: "", uets: "", kefalet_limiti: "", kefalet_tarihi: "" }, b || {})); panelleriYerlestir(); ekBorcluPanelleriCiz(); },
    banka: function () { return banka; }, belgeListesiHtml: belgeListesiHtml, masaustu: MASAUSTU };
})(typeof window !== "undefined" ? window : globalThis);
