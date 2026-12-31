(function (root) {
  "use strict";
  var MASAUSTU = !!document.querySelector('[data-alan="senet.tur"]');
  var SERH = { karsiliksiz: "Karşılıksız (para yetersizliği)", hesap_kapali: "Hesap kapalı", imza_farkli: "İmza farklı", diger: "Diğer" };
  var yerelSon = null;

  function seriAyir(cekNo, seri) {
    var no = String(cekNo || "").trim();
    var s = String(seri || "").trim();
    if (s || !no) return { cek_no: no, seri_kodu: s };
    var m = no.match(/^([A-Za-zÇĞİÖŞÜçğıöşü]{1,6})\s*[-\/]?\s*(\d{3,})$/);
    if (m) return { cek_no: m[2], seri_kodu: m[1].toLocaleUpperCase("tr-TR") };
    return { cek_no: no, seri_kodu: "" };
  }
  function duz(a) {
    if (a && typeof a === "object") return a.deger == null ? "" : String(a.deger).trim();
    return a == null ? "" : String(a).trim();
  }
  function tek(t, desen) {
    var re = new RegExp(desen, "gi"), m, out = [];
    while ((m = re.exec(t))) { out.push(m[1].trim()); if (!re.global) break; }
    return out.length === 1 ? out[0] : "";
  }
  function tarihDuz(s) { return String(s || "").replace(/[.\-]/g, "/"); }
  function serhTuruBul(t) {
    if (/hesap\s+kapal[ıi]/i.test(t)) return "hesap_kapali";
    if (/imza\s*(uyuşmazl[ıi][ğg][ıi]|farkl[ıi]|benzemiyor)|imzalar\s+farkl[ıi]/i.test(t)) return "imza_farkli";
    if (/karş[ıi]l[ıi][ğg][ıi]\s+yoktur|karş[ıi]l[ıi]ks[ıi]zd[ıi]r|karş[ıi]l[ıi]ks[ıi]z/i.test(t)) return "karsiliksiz";
    return "";
  }
  function cekMetinCikar(metin) {
    var t = String(metin || ""), out = {}, up = t.toLocaleUpperCase("tr-TR");
    if (t.replace(/\s/g, "").length < 8) return out;
    if (!/\bÇEK\b|\bCEK\b|KEŞİDE|KESIDE|MUHATAP|KARŞILIKSIZ|KARSILIKSIZ/.test(up)) return out;
    var tarih = "(\\d{1,2}[./\\-]\\d{1,2}[./\\-]\\d{4})";
    var tutar = tek(t, "(?:ÇEK\\s+BEDEL[İI]|TUTAR|BEDEL)\\s*[:\\-]?\\s*#?\\s*([\\d]{1,3}(?:\\.\\d{3})+(?:,\\d{2})?|\\d+(?:,\\d{2})?)");
    if (tutar) out.tutar = tutar;
    var paralar = [[/\bCHF\b|FRANK/, "CHF"], [/\bGBP\b|STERL/, "GBP"], [/\bUSD\b|DOLAR/, "USD"], [/\bEUR\b|EURO/, "EUR"], [/\bTL\b|TRY|TÜRK LİRASI|₺/, "TL"]];
    for (var i = 0; i < paralar.length; i++) if (paralar[i][0].test(up)) { out.para = paralar[i][1]; break; }
    var tz = tek(t, "(?:TANZ[İI]M|KEŞ[İI]DE|KESIDE|DÜZENLEME)\\s*(?:TAR[İI]H[İI])?\\s*[:\\-]?\\s*" + tarih);
    if (tz) out.tanzim = tarihDuz(tz);
    var ib = tek(t, "İBRAZ\\s*(?:TAR[İI]H[İI])?\\s*[:\\-]?\\s*" + tarih) || tek(t, "IBRAZ\\s*(?:TAR[İI]H[İI])?\\s*[:\\-]?\\s*" + tarih);
    if (ib) { out.ibraz_tarihi = tarihDuz(ib); out.vade = out.ibraz_tarihi; }
    var sh = tek(t, "(?:KARŞILIKSIZDIR\\s+ŞERH[İIiı]|ŞERH[İIiı]?\\s+TAR[İIiı]H[İIiı])\\s*[:\\-]?\\s*" + tarih);
    if (sh) out.serh_tarihi = tarihDuz(sh);
    else if (out.ibraz_tarihi) out.serh_tarihi = out.ibraz_tarihi;
    var yer = tek(t, "(?:TANZ[İI]M|KEŞ[İI]DE|KESIDE)\\s+YER[İI]\\s*[:\\-]?\\s*([^\\n\\d]{2,40})");
    if (yer) out.tanzim_yeri = yer;
    var oy = tek(t, "ÖDEME\\s+YER[İI]\\s*[:\\-]?\\s*([^\\n\\d]{2,40})");
    if (oy) out.odeme_yeri = oy;
    var seri = tek(t, "SER[İI]\\s*KODU\\s*[:\\-]?\\s*([A-Za-zÇĞİÖŞÜçğıöşü0-9]{1,8})");
    var no = tek(t, "(?:ÇEK\\s*(?:NO|NUMARASI)|CEK\\s*(?:NO|NUMARASI))\\s*[:\\-]?\\s*([A-Za-zÇĞİÖŞÜçğıöşü]{0,6}\\s*\\d{3,})");
    if (no) { var ay = seriAyir(no, seri); out.cek_no = ay.cek_no; if (ay.seri_kodu) seri = ay.seri_kodu; }
    if (seri) out.seri_kodu = seri.toLocaleUpperCase("tr-TR");
    var banka = tek(t, "(?:DÜZENLEYEN\\s+BANKA|MUHATAP\\s+BANKA|BANKA(?:\\s+ADI)?)\\s*[:\\-]?\\s*([^\\n]{3,60})");
    if (banka) out.banka_adi = banka;
    var sube = tek(t, "ŞUBE(?:\\s+ADI)?\\s*[:\\-]\\s*([^\\n]{2,40})");
    if (sube) out.banka_sube_adi = sube;
    var kod = tek(t, "ŞUBE\\s+KODU\\s*[:\\-]?\\s*(\\d{2,6})");
    if (kod) out.banka_sube_kod = kod;
    var hesap = tek(t, "(?:HESAP|KOÇAN|KOCAN)\\s*(?:NO|NUMARASI)\\s*[:\\-]?\\s*([A-Za-z0-9\\-]{3,30})");
    if (hesap) out.hesap_no = hesap;
    var st = serhTuruBul(t);
    if (st) out.serh_turu = st;
    var kismi = tek(t, "(?:KISM[İI]\\s+ÖDENEN|ÖDENEN\\s+TUTAR|KISM[İI]\\s+ÖDEME)\\s*[:\\-]?\\s*([\\d]{1,3}(?:\\.\\d{3})+(?:,\\d{2})?|\\d+(?:,\\d{2})?)");
    if (kismi) out.kismi_odenen = kismi;
    out.tur = "cek";
    return out;
  }

  function alan(yol) { return document.querySelector('[data-alan="' + yol + '"]'); }
  function setVal(el, v) {
    if (!el || v == null || v === "") return;
    el.value = v;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }
  function cekMi() {
    if (MASAUSTU) { var t = alan("senet.tur"); return t && t.value === "cek"; }
    var b = document.querySelector(".sekme-btn.aktif");
    return !!(b && b.dataset.tur === "cek") || !!document.querySelector(".ev-ibraz");
  }

  function masaustuMigrasyon() {
    if (!MASAUSTU) return;
    var no = alan("senet.cek_no"), seri = alan("senet.seri_kodu");
    if (no && seri && !String(seri.value || "").trim()) {
      var a = seriAyir(no.value, "");
      if (a.seri_kodu) { no.value = a.cek_no; seri.value = a.seri_kodu; }
    }
  }
  var serhElle = false;
  function serhEsitle() {
    if (!MASAUSTU || serhElle) return;
    var ib = alan("senet.vade"), sh = alan("senet.serh_tarihi");
    if (!cekMi() || !ib || !sh) return;
    if (!String(sh.value || "").trim() || sh.dataset.v137oto === "1") {
      sh.value = ib.value || "";
      sh.dataset.v137oto = "1";
    }
  }
  function imzaNotu() {
    var sel = MASAUSTU ? alan("senet.serh_turu") : document.querySelector(".ev-serh-turu");
    var not = document.getElementById("v137ImzaNotu");
    if (!not && sel) {
      not = document.createElement("div");
      not.id = "v137ImzaNotu";
      not.style.cssText = "display:none;color:#92400e;background:#fffbeb;border-left:4px solid #d97706;padding:6px 8px;margin-top:4px";
      not.textContent = "İmza farklılığı bir karşılıksızlık şerhi değildir. %10 çek tazminatı ve karşılıksız çek kuralları ayrıca kontrol edilmelidir.";
      sel.parentNode.appendChild(not);
    }
    if (not && sel) not.style.display = sel.value === "imza_farkli" ? "block" : "none";
  }

  function mobilKartlariHazirla() {
    if (MASAUSTU) return;
    document.querySelectorAll("#evrakListesi .alt-kart").forEach(function (kart, idx) {
      if (!kart.querySelector(".ev-ibraz") && !kart.querySelector(".ev-cekno")) return;
      var ibLbl = kart.querySelector(".ev-ibraz");
      if (ibLbl && ibLbl.previousElementSibling) ibLbl.previousElementSibling.textContent = "İbraz Tarihi *";
      var no = kart.querySelector(".ev-cekno");
      if (no && no.previousElementSibling) no.previousElementSibling.textContent = "Çek Numarası *";
      var banka = kart.querySelector(".ev-banka");
      if (banka && banka.previousElementSibling) banka.previousElementSibling.textContent = "Düzenleyen Banka *";
      var sube = kart.querySelector(".ev-sube");
      if (sube && sube.previousElementSibling) sube.previousElementSibling.textContent = "Şube *";
      if (!kart.querySelector(".ev-seri")) {
        var seri = document.createElement("div");
        seri.className = "alan";
        seri.innerHTML = '<label>Seri Kodu *</label><input type="text" class="ev-seri" placeholder="Örn: AB">';
        if (no && no.parentNode) no.parentNode.insertAdjacentElement("afterend", seri);
        else kart.appendChild(seri);
      }
      if (!kart.querySelector(".ev-serh")) {
        var kutu = document.createElement("div");
        kutu.className = "izgara2 v137Serh";
        kutu.style.marginTop = "6px";
        kutu.innerHTML = '<div class="alan"><label>Karşılıksızdır Şerhi Tarihi *</label><input type="text" inputmode="numeric" class="ev-serh" placeholder="GG/AA/YYYY"></div>'
          + '<div class="alan"><label>Şerh Türü</label><select class="ev-serh-turu"><option value="">— seçin —</option><option value="karsiliksiz">Karşılıksız (para yetersizliği)</option><option value="hesap_kapali">Hesap kapalı</option><option value="imza_farkli">İmza farklı</option><option value="diger">Diğer</option></select></div>';
        kart.appendChild(kutu);
      }
      var ev = mobilEvrak(idx);
      if (!ev) return;
      var ay = seriAyir(ev.cek_no, ev.seri_kodu);
      if (ay.seri_kodu && !ev.seri_kodu) { ev.cek_no = ay.cek_no; ev.seri_kodu = ay.seri_kodu; if (no) no.value = ay.cek_no; }
      var seriEl = kart.querySelector(".ev-seri");
      if (seriEl && document.activeElement !== seriEl) seriEl.value = ev.seri_kodu || "";
      var ib = kart.querySelector(".ev-ibraz");
      if (!ev.serh_tarihi && ib && ib.value) ev.serh_tarihi = ib.value;
      if (!ev.serh_tarihi && ev.ibraz_tarihi) ev.serh_tarihi = ev.ibraz_tarihi;
      var sh = kart.querySelector(".ev-serh");
      if (sh && document.activeElement !== sh) sh.value = ev.serh_tarihi || "";
      var st = kart.querySelector(".ev-serh-turu");
      if (st && document.activeElement !== st) st.value = ev.serh_turu || "";
      if (seriEl) seriEl.oninput = function () { ev.seri_kodu = seriEl.value; };
      if (sh) sh.oninput = function () { ev.serh_tarihi = sh.value; ev.serh_elle = true; };
      if (st) st.onchange = function () { ev.serh_turu = st.value; imzaNotuMobil(kart, st.value); };
      if (ib) ib.addEventListener("input", function () { if (!ev.serh_elle) { ev.serh_tarihi = ib.value; if (sh) sh.value = ib.value; } });
      imzaNotuMobil(kart, ev.serh_turu || "");
    });
  }
  function imzaNotuMobil(kart, v) {
    var n = kart.querySelector(".v137ImzaNotu");
    if (!n) {
      n = document.createElement("div");
      n.className = "v137ImzaNotu";
      n.style.cssText = "display:none;color:#92400e;background:#fffbeb;border-left:4px solid #d97706;padding:6px 8px;margin-top:4px;font-size:13px";
      n.textContent = "İmza farklılığı bir karşılıksızlık şerhi değildir. %10 çek tazminatı ve karşılıksız çek kuralları ayrıca kontrol edilmelidir.";
      kart.appendChild(n);
    }
    n.style.display = v === "imza_farkli" ? "block" : "none";
  }
  function mobilEvrak(idx) {
    try {
      if (root.state && root.state.evraklar) return root.state.evraklar[idx];
    } catch (e) {}
    return null;
  }

  function yerelUygulaMasaustu(y) {
    if (!y || !y.tur) return;
    var map = { cek_no: "senet.cek_no", seri_kodu: "senet.seri_kodu", banka_adi: "senet.banka_adi", banka_sube_adi: "senet.banka_sube_adi", banka_sube_kod: "senet.banka_sube_kod", hesap_no: "senet.hesap_no", tanzim_yeri: "senet.tanzim_yeri", odeme_yeri: "senet.odeme_yeri", tanzim: "senet.tanzim", serh_tarihi: "senet.serh_tarihi", serh_turu: "senet.serh_turu", tutar: "senet.tutar", para: "senet.para" };
    Object.keys(map).forEach(function (k) {
      var el = alan(map[k]);
      if (!el || !y[k]) return;
      if (!String(el.value || "").trim() || k === "cek_no" || k === "seri_kodu") setVal(el, y[k]);
    });
    if (y.ibraz_tarihi) { var v = alan("senet.vade"); if (v && !String(v.value || "").trim()) setVal(v, y.ibraz_tarihi); }
    if (y.kismi_odenen) { var od = document.getElementById("odeme"); if (od && (!od.value || od.value === "0")) setVal(od, y.kismi_odenen); }
    masaustuMigrasyon();
    serhEsitle();
  }

  async function pdfMetni(file) {
    if (!file) return "";
    var ad = (file.name || "").toLowerCase();
    if (ad.endsWith(".pdf") && root.pdfjsLib) {
      var buf = await file.arrayBuffer();
      var doc = await root.pdfjsLib.getDocument({ data: buf }).promise;
      var out = [];
      for (var i = 1; i <= doc.numPages; i++) {
        var tc = await (await doc.getPage(i)).getTextContent();
        out.push(tc.items.map(function (it) { return it.str; }).join(" "));
      }
      return out.join("\n");
    }
    return "";
  }

  function dosyaKancasi() {
    document.addEventListener("change", function (e) {
      var f = e.target && e.target.files && e.target.files[0];
      if (!f) return;
      pdfMetni(f).then(function (metin) {
        var y = cekMetinCikar(metin);
        if (y.tur) yerelSon = y;
        setTimeout(function () { if (yerelSon && MASAUSTU) yerelUygulaMasaustu(yerelSon); if (yerelSon && !MASAUSTU) yerelUygulaMobil(yerelSon); }, 800);
        setTimeout(function () { if (yerelSon && MASAUSTU) yerelUygulaMasaustu(yerelSon); if (yerelSon && !MASAUSTU) yerelUygulaMobil(yerelSon); }, 2500);
      }).catch(function () {});
    }, true);
  }
  function yerelUygulaMobil(y) {
    var kartlar = document.querySelectorAll("#evrakListesi .alt-kart");
    if (!kartlar.length) return;
    var kart = kartlar[0];
    var ev = mobilEvrak(0) || {};
    function koy(sel, key, hedef) {
      if (!y[key]) return;
      var el = kart.querySelector(sel);
      if (el && (!String(el.value || "").trim() || key === "cek_no" || key === "seri_kodu")) {
        el.value = y[key];
        el.dispatchEvent(new Event("input", { bubbles: true }));
      }
      if (hedef) ev[hedef] = y[key];
    }
    koy(".ev-cekno", "cek_no", "cek_no");
    koy(".ev-seri", "seri_kodu", "seri_kodu");
    koy(".ev-banka", "banka_adi", "banka_adi");
    koy(".ev-sube", "banka_sube_adi", "banka_sube_adi");
    koy(".ev-ibraz", "ibraz_tarihi", "ibraz_tarihi");
    koy(".ev-tanzim", "tanzim", "tanzim");
    koy(".ev-yer", "tanzim_yeri", "tanzim_yeri");
    koy(".ev-tutar", "tutar", "tutar");
    koy(".ev-serh", "serh_tarihi", "serh_tarihi");
    if (y.serh_turu) { ev.serh_turu = y.serh_turu; var st = kart.querySelector(".ev-serh-turu"); if (st) st.value = y.serh_turu; }
    if (y.kismi_odenen) { ev.odeme_tutari = y.kismi_odenen; }
    mobilKartlariHazirla();
  }

  function raporEkle() {
    if (!root.UYAP_V136 || root.UYAP_V136.__v137) return;
    var eski = root.UYAP_V136.raporOlustur;
    root.UYAP_V136.raporOlustur = function () {
      var r = eski.apply(this, arguments);
      try {
        if (!r || r.tur !== "cek") return r;
        var eksik = [];
        if (MASAUSTU) {
          [["senet.vade", "İbraz Tarihi"], ["senet.cek_no", "Çek Numarası"], ["senet.seri_kodu", "Seri Kodu"], ["senet.banka_adi", "Düzenleyen Banka"], ["senet.banka_sube_adi", "Şube"], ["senet.serh_tarihi", "Karşılıksızdır Şerhi Tarihi"]].forEach(function (x) {
            var el = alan(x[0]);
            if (!el || !String(el.value || "").trim()) eksik.push(x[1]);
          });
        } else {
          document.querySelectorAll("#evrakListesi .alt-kart").forEach(function (kart, i) {
            if (!kart.querySelector(".ev-ibraz")) return;
            [[".ev-ibraz", "İbraz Tarihi"], [".ev-cekno", "Çek Numarası"], [".ev-seri", "Seri Kodu"], [".ev-banka", "Düzenleyen Banka"], [".ev-sube", "Şube"], [".ev-serh", "Karşılıksızdır Şerhi Tarihi"]].forEach(function (x) {
              var el = kart.querySelector(x[0]);
              if (!el || !String(el.value || "").trim()) eksik.push((i ? (i + 1) + ". çek: " : "") + x[1]);
            });
          });
        }
        eksik.forEach(function (ad) { r.bulgular.push({ seviye: "kirmizi", metin: ad + " boş veya Okunamadı — elle girin." }); });
        var turSel = MASAUSTU ? alan("senet.serh_turu") : document.querySelector(".ev-serh-turu");
        if (turSel && turSel.value === "imza_farkli") r.bulgular.push({ seviye: "sari", metin: "Şerh türü İmza farklı: bu bir karşılıksızlık şerhi değildir. %10 çek tazminatı ve karşılıksız çek kuralları kontrol edilmelidir." });
      } catch (e) {}
      return r;
    };
    root.UYAP_V136.__v137 = true;
  }

  function baslat() {
    if (MASAUSTU) {
      var ib = alan("senet.vade"), sh = alan("senet.serh_tarihi"), st = alan("senet.serh_turu");
      if (sh) sh.addEventListener("input", function () { serhElle = true; sh.dataset.v137oto = "0"; });
      if (ib) ib.addEventListener("input", serhEsitle);
      if (st) st.addEventListener("change", imzaNotu);
      masaustuMigrasyon();
      serhEsitle();
      imzaNotu();
      var no = alan("senet.cek_no");
      if (no) no.addEventListener("change", masaustuMigrasyon);
    } else {
      mobilKartlariHazirla();
      new MutationObserver(function () { mobilKartlariHazirla(); }).observe(document.body, { childList: true, subtree: true });
    }
    raporEkle();
    dosyaKancasi();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { setTimeout(baslat, 700); });
  else setTimeout(baslat, 700);
  setInterval(function () { raporEkle(); if (!MASAUSTU) mobilKartlariHazirla(); else { masaustuMigrasyon(); } }, 1500);

  root.UYAP_V137 = { seriAyir: seriAyir, cekMetinCikar: cekMetinCikar, serhTuruBul: serhTuruBul };
})(window);
