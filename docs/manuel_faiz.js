(function (root) {
  "use strict";
  // v1.17.0 / Mobil PWA v17 — "✍️ Manuel İşlemiş Faiz" sekmesi (6 takip türü, masaüstü + mobil ortak arayüz).
  // Satır verisi ve durum değişiklikleri her takip türünün kendi bağdaştırıcısından (adaptor) gelir.
  var adaptorler = {};
  var aktifSekme = {};
  var zamanlayici = null;
  var odak = null; // {key, tur, i, alan, pos}

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function tl(x) { return Number(x || 0).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function sayi(v) {
    if (v === null || v === undefined) return NaN;
    var s = String(v).trim().replace(/\s/g, "");
    if (!s) return NaN;
    if (s.indexOf(",") >= 0) s = s.replace(/\./g, "").replace(",", ".");
    var n = Number(s);
    return isFinite(n) ? n : NaN;
  }
  function tarihGecerli(s) {
    var m = String(s || "").trim().match(/^(\d{1,2})[\/.\-](\d{1,2})[\/.\-](\d{4})$/);
    if (!m) return false;
    var d = new Date(+m[3], +m[2] - 1, +m[1]);
    return d.getFullYear() === +m[3] && d.getMonth() === +m[2] - 1 && d.getDate() === +m[1];
  }
  function tarihNorm(s) {
    var m = String(s || "").trim().match(/^(\d{1,2})[\/.\-](\d{1,2})[\/.\-](\d{4})$/);
    if (!m) return String(s || "").trim();
    return String(+m[1]).padStart(2, "0") + "/" + String(+m[2]).padStart(2, "0") + "/" + m[3];
  }
  function isoYap(s) { var n = tarihNorm(s); if (!tarihGecerli(n)) return ""; var p = n.split("/"); return p[2] + "-" + p[1] + "-" + p[0]; }
  function isoCoz(s) { var m = String(s || "").match(/^(\d{4})-(\d{2})-(\d{2})$/); return m ? (m[3] + "/" + m[2] + "/" + m[1]) : ""; }

  // Dönem dökümünü elle girilen TL tutara oranla (dönem satırları korunur, toplam = elle girilen tutar)
  function dokumOlcekle(dokum, hedef) {
    dokum = (dokum || []).map(function (d) { return Object.assign({}, d); });
    hedef = Math.round((Number(hedef) || 0) * 100) / 100;
    var top = dokum.reduce(function (a, d) { return a + (Number(d.faiz) || 0); }, 0);
    if (!(hedef > 0)) return [];
    if (!(top > 0)) return dokum;
    var yeniTop = 0, sonIdx = -1;
    dokum.forEach(function (d, i) { d.faiz = Math.round((Number(d.faiz) || 0) * hedef / top * 100) / 100; yeniTop += d.faiz; if (d.faiz > 0) sonIdx = i; });
    if (sonIdx >= 0) dokum[sonIdx].faiz = Math.round((dokum[sonIdx].faiz + hedef - yeniTop) * 100) / 100;
    return dokum.filter(function (d) { return d.faiz > 0; });
  }

  var SECENEKLER = [["", "Otomatik (belgedeki faiz türü)"], ["ticari", "Dönemsel Ticari Avans"], ["yasal", "Dönemsel Yasal"], ["mevduat", "Dönemsel Mevduat"], ["sabit", "Manuel Sabit Oran (%)"], ["yok", "Faizsiz"]];

  function stilKur() {
    if (document.getElementById("mfStil")) return;
    var st = document.createElement("style");
    st.id = "mfStil";
    st.textContent = [
      ".mfPanel{margin-top:12px;border:1px solid #c9dcf0;border-radius:10px;background:#f3f8fd;padding:8px 10px}",
      ".mfSekmeler{display:flex;gap:6px;flex-wrap:wrap}",
      ".mfSekme{border:1px solid #b7d0ea;background:#e8f1fb;color:#1f4e79;border-radius:8px;padding:6px 12px;font-weight:600;cursor:pointer;font-size:13px}",
      ".mfSekme.aktif{background:#4a86c5;color:#fff;border-color:#4a86c5}",
      ".mfOtoNot{margin-top:6px;font-size:12px;color:#3d5a78}",
      ".mfGovde{margin-top:8px}",
      ".mfSatir{background:#fff;border:1px solid #d6e4f3;border-radius:8px;padding:8px;margin-bottom:8px}",
      ".mfSatir.mfOkunamadiSatir{border-color:#e0a100;background:#fffaf0}",
      ".mfBas{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;font-weight:700;color:#1f4e79;margin-bottom:6px}",
      ".mfAlanlar{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end}",
      ".mfAlan{display:flex;flex-direction:column;gap:3px;font-size:12px;color:#33475b}",
      ".mfAlan input,.mfAlan select{padding:5px 7px;border:1px solid #b7d0ea;border-radius:6px;font-size:13px;background:#fff}",
      ".mfTarihKutu{display:flex;gap:4px;align-items:center}",
      ".mfTarihKutu input[type=text]{width:120px}",
      ".mfTarihKutu input[type=date]{width:38px;padding:3px}",
      ".mfOkunamadiGiris{border-color:#d97706 !important;background:#fff7e6 !important}",
      ".mfRozet{display:inline-block;background:#fde8c8;color:#9a3412;border:1px solid #f0b35a;border-radius:999px;padding:2px 8px;font-size:12px;font-weight:700}",
      ".mfDokum{margin-top:6px;font-size:12.5px;color:#243b53}",
      ".mfDokum ul{margin:3px 0 3px 16px;padding:0}",
      ".mfToplam{margin-top:4px;font-weight:700;color:#1f4e79;font-size:13px}",
      ".mfBilgi{font-size:12px;color:#52677d;margin-top:4px}"
    ].join("\n");
    document.head.appendChild(st);
  }

  function kapBul(a, olustur) {
    var kap = document.getElementById(a.kapId);
    if (kap) return kap;
    if (!olustur) return null;
    var sonra = typeof a.sonra === "function" ? a.sonra() : document.querySelector(a.sonra);
    if (!sonra) return null;
    kap = document.createElement("div");
    kap.id = a.kapId;
    if (a.ic === "son") sonra.appendChild(kap);
    else if (sonra.parentNode) sonra.parentNode.insertBefore(kap, sonra.nextSibling);
    return kap;
  }

  function dokumHtml(s) {
    var sonuc = dokumHtmlTemel(s);
    if (s.ilamKalemi && ["EUR","USD","GBP","CHF"].indexOf(s.para)>=0) return sonuc.replace(/ TL/g," "+s.para);
    return sonuc;
  }
  function dokumHtmlTemel(s) {
    var D = root.UYAP_DONEMSEL;
    var dk = (s.dokum || []).filter(function (d) { return Number(d.faiz) > 0; });
    if (s.okunamadi) return '<div class="mfDokum">⚠️ Faiz başlangıç tarihi <b>Okunamadı</b> — tarih girilene kadar işlemiş faiz hesaplanmaz (0,00 TL). Tarih uydurulmaz.</div>';
    if (s.secim === "yok") return '<div class="mfDokum">Faizsiz seçildi — işlemiş faiz 0,00 TL.</div>';
    if (!dk.length) return '<div class="mfDokum">İşlemiş faiz dönemi yok (0,00 TL).</div>';
    return '<div class="mfDokum"><b>Dönem dönem 7182 Geçmiş Gün Faizi satırları:</b><ul>' + dk.map(function (d) {
      return "<li>" + esc(d.bas) + " - " + esc(d.son) + " · <b>" + (D ? D.oranTr(d.oran) : ("%" + d.oran)) + "</b> · " + d.gun + " gün = <b>" + tl(d.faiz) + " TL</b></li>";
    }).join("") + "</ul>İşlemiş faiz: <b>" + tl(s.faiz) + " TL</b>" + (s.elleTutar ? " <i>(elle girilen Manuel İşlemiş Faiz)</i>" : "") + "</div>";
  }

  function satirHtml(key, s, i) {
    var ok = !!s.okunamadi;
    var secim = s.secim || "";
    var h = '<div class="mfSatir' + (ok ? " mfOkunamadiSatir" : "") + '" data-mf-satir="' + i + '">';
    h += '<div class="mfBas"><span>' + (i + 1) + ". " + esc(s.ad || "Kalem") + '</span><span>' + tl(s.tutar) + " " + esc(s.para || "TL") + (ok ? ' <span class="mfRozet">⚠️ Okunamadı — tarih girin</span>' : "") + "</span></div>";
    h += '<div class="mfAlanlar">';
    h += '<label class="mfAlan">Faiz Başlangıç Tarihi<div class="mfTarihKutu"><input type="text" inputmode="numeric" data-mf-alan="bas" data-mf-i="' + i + '" value="' + esc(s.basGoster || "") + '" placeholder="' + (ok ? "Okunamadı (GG/AA/YYYY)" : "GG/AA/YYYY") + '" class="' + (ok ? "mfOkunamadiGiris" : "") + '"><input type="date" data-mf-alan="basiso" data-mf-i="' + i + '" value="' + esc(isoYap(s.basGoster)) + '" title="Takvimden seç"></div>';
    if (s.basNot) h += '<span style="font-size:11px;color:#52677d">' + esc(s.basNot) + "</span>";
    h += "</label>";
    h += '<label class="mfAlan">Faiz Türü / Manuel Seçim<select data-mf-alan="secim" data-mf-i="' + i + '">' + SECENEKLER.map(function (o) {
      var et = o[1];
      if (o[0] === "" && s.otoEtiket) et = "Otomatik (" + s.otoEtiket + ")";
      return '<option value="' + o[0] + '"' + (secim === o[0] ? " selected" : "") + ">" + esc(et) + "</option>";
    }).join("") + "</select></label>";
    if (secim === "sabit") h += '<label class="mfAlan">Sabit Oran (%)<input type="text" inputmode="decimal" data-mf-alan="oran" data-mf-i="' + i + '" value="' + esc(s.oran || "") + '" placeholder="Örn. 24" style="width:80px"></label>';
    h += '<label class="mfAlan">Manuel İşlemiş Faiz (' + esc(s.ilamKalemi && ["EUR","USD","GBP","CHF"].indexOf(s.para)>=0 ? s.para : "TL") + ') <span style="font-size:11px">(isteğe bağlı)</span><input type="text" inputmode="decimal" data-mf-alan="tutar" data-mf-i="' + i + '" value="' + esc(s.elleTutarGiris || "") + '" placeholder="Hesaplanan kullanılsın" style="width:140px"></label>';
    h += "</div>";
    h += '<div class="mfDokumKap" data-mf-dokum="' + i + '">' + dokumHtml(s) + "</div>";
    h += "</div>";
    return h;
  }

  function mfToplamMetni(key, satirlar, topAna, topFaiz) {
    if (key === "ilam" && satirlar.some(function(s){return ["EUR","USD","GBP","CHF"].indexOf(s.para)>=0;})) {
      var g={};
      satirlar.forEach(function(s){if(s.secili===false)return;var p=s.para||"TL";if(!g[p])g[p]={ana:0,faiz:0};g[p].ana+=Number(s.tutar)||0;g[p].faiz+=Number(s.faiz)||0;});
      return Object.keys(g).map(function(p){return "Asıl Alacak "+tl(g[p].ana)+" "+p+" + İşlemiş Faiz "+tl(g[p].faiz)+" "+p+" = Genel Toplam "+tl(g[p].ana+g[p].faiz)+" "+p;}).join(" · ");
    }
    return "Asıl Alacak " + tl(topAna) + " + İşlemiş Faiz " + tl(topFaiz) + " = Genel Toplam " + tl(topAna + topFaiz) + " TL";
  }
  function ciz(key, tam) {
    var a = adaptorler[key]; if (!a) return;
    var gorunur = a.gorunur ? !!a.gorunur() : true;
    var kap = kapBul(a, gorunur);
    if (!kap) return;
    kap.style.display = gorunur ? "" : "none";
    if (!gorunur) return;
    stilKur();
    var sekme = aktifSekme[key] || "oto";
    var satirlar = [];
    try { satirlar = a.satirlar() || []; } catch (e) { satirlar = []; }
    var okSayi = satirlar.filter(function (s) { return s.okunamadi; }).length;
    var h = '<div class="mfPanel" data-mf-key="' + key + '"><div class="mfSekmeler">'
      + '<button type="button" class="mfSekme' + (sekme === "oto" ? " aktif" : "") + '" data-mf-sekme="oto">Otomatik (Dönemsel)</button>'
      + '<button type="button" class="mfSekme' + (sekme === "manuel" ? " aktif" : "") + '" data-mf-sekme="manuel">✍️ Manuel İşlemiş Faiz' + (okSayi ? ' <span class="mfRozet">⚠️ ' + okSayi + " Okunamadı</span>" : "") + "</button></div>";
    if (sekme === "oto") {
      h += '<div class="mfOtoNot">İşlemiş faiz, belgeden okunan faiz başlangıç tarihine göre dönem dönem (yıl yıl / oran değiştikçe) hesaplanır. Tarihi veya faiz türünü elle değiştirmek için <b>✍️ Manuel İşlemiş Faiz</b> sekmesini açın.</div>';
    } else {
      h += '<div class="mfGovde"><div class="mfBilgi">Her satırın faiz başlangıç tarihini görebilir, gerekirse GG/AA/YYYY olarak yazabilir veya takvimden seçebilirsiniz. Okunamayan tarihler <b>⚠️ Okunamadı</b> olarak işaretlenir; kendiliğinden doldurulmaz.</div>';
      if (!satirlar.length) h += '<div class="mfBilgi">Henüz kalem / evrak yok.</div>';
      satirlar.forEach(function (s, i) { h += satirHtml(key, s, i); });
      var topAna = 0, topFaiz = 0;
      satirlar.forEach(function (s) { if (s.secili === false) return; topAna += Number(s.tutar) || 0; topFaiz += Number(s.faiz) || 0; });
      h += '<div class="mfToplam" data-mf-toplam>' + mfToplamMetni(key, satirlar, topAna, topFaiz) + '</div></div>';
    }
    h += "</div>";
    // Odak korunarak yeniden çizim
    var ae = document.activeElement;
    var odakBilgi = null;
    if (ae && kap.contains(ae) && ae.dataset && ae.dataset.mfAlan) odakBilgi = { i: ae.dataset.mfI, alan: ae.dataset.mfAlan, pos: ae.selectionStart };
    kap.innerHTML = h;
    if (odakBilgi && tam !== "sekme") {
      var y = kap.querySelector('[data-mf-alan="' + odakBilgi.alan + '"][data-mf-i="' + odakBilgi.i + '"]');
      if (y) { try { y.focus(); if (y.setSelectionRange && odakBilgi.pos != null && y.type === "text") y.setSelectionRange(odakBilgi.pos, odakBilgi.pos); } catch (e) {} }
    }
  }

  function guncelleHesapGorunumu(key) {
    // Yapı değişmeden yalnızca döküm ve rozetleri tazele (odak kaybolmasın)
    var a = adaptorler[key]; if (!a) return;
    var kap = document.getElementById(a.kapId);
    if (!kap || (aktifSekme[key] || "oto") !== "manuel") { ciz(key); return; }
    var satirlar = [];
    try { satirlar = a.satirlar() || []; } catch (e) { return; }
    var mevcut = kap.querySelectorAll("[data-mf-satir]").length;
    if (mevcut !== satirlar.length) { ciz(key); return; }
    var yeniden = false;
    satirlar.forEach(function (s, i) {
      var sat = kap.querySelector('[data-mf-satir="' + i + '"]'); if (!sat) { yeniden = true; return; }
      var ok = !!s.okunamadi;
      sat.classList.toggle("mfOkunamadiSatir", ok);
      var baslik = sat.querySelector(".mfBas span:last-child");
      if (baslik) baslik.innerHTML = tl(s.tutar) + " " + esc(s.para || "TL") + (ok ? ' <span class="mfRozet">⚠️ Okunamadı — tarih girin</span>' : "");
      var inp = sat.querySelector('[data-mf-alan="bas"]');
      if (inp) {
        inp.classList.toggle("mfOkunamadiGiris", ok);
        inp.placeholder = ok ? "Okunamadı (GG/AA/YYYY)" : "GG/AA/YYYY";
        if (document.activeElement !== inp && inp.value !== (s.basGoster || "")) inp.value = s.basGoster || "";
      }
      var dk = sat.querySelector("[data-mf-dokum]"); if (dk) dk.innerHTML = dokumHtml(s);
      var oranVar = !!sat.querySelector('[data-mf-alan="oran"]');
      if (((s.secim || "") === "sabit") !== oranVar) yeniden = true;
    });
    var topAna = 0, topFaiz = 0;
    satirlar.forEach(function (s) { if (s.secili === false) return; topAna += Number(s.tutar) || 0; topFaiz += Number(s.faiz) || 0; });
    var t = kap.querySelector("[data-mf-toplam]");
    if (t) t.textContent = mfToplamMetni(key, satirlar, topAna, topFaiz);
    var okSayi = satirlar.filter(function (s) { return s.okunamadi; }).length;
    var btn = kap.querySelector('[data-mf-sekme="manuel"]');
    if (btn) btn.innerHTML = "✍️ Manuel İşlemiş Faiz" + (okSayi ? ' <span class="mfRozet">⚠️ ' + okSayi + " Okunamadı</span>" : "");
    if (yeniden) ciz(key);
  }

  function hepsi() { Object.keys(adaptorler).forEach(function (k) { try { guncelleHesapGorunumu(k); } catch (e) {} }); }
  function planla() { clearTimeout(zamanlayici); zamanlayici = setTimeout(hepsi, 260); }

  function olayBagla() {
    if (root.__mfOlay) return; root.__mfOlay = true;
    document.addEventListener("click", function (ev) {
      var b = ev.target.closest ? ev.target.closest("[data-mf-sekme]") : null;
      if (!b) return;
      var p = b.closest("[data-mf-key]"); if (!p) return;
      aktifSekme[p.dataset.mfKey] = b.dataset.mfSekme;
      ciz(p.dataset.mfKey, "sekme");
    });
    function degis(ev, kesin) {
      var el = ev.target; if (!el || !el.dataset || !el.dataset.mfAlan) return;
      var p = el.closest("[data-mf-key]"); if (!p) return;
      var key = p.dataset.mfKey, a = adaptorler[key]; if (!a) return;
      var i = +el.dataset.mfI, alan = el.dataset.mfAlan, v = el.value;
      if (alan === "basiso") { v = isoCoz(v); alan = "bas"; if (!v) return; }
      if (alan === "bas" && !kesin && v.trim() && !tarihGecerli(v)) { // yazarken yarım tarih: sadece rozet beklesin
        a.degistir(i, "bas", v);
        planla();
        return;
      }
      if (el.tagName === "SELECT" && ev.type === "input") return;
      if (el.tagName !== "SELECT" && ev.type === "change" && alan !== "bas") return;
      a.degistir(i, alan, alan === "bas" && kesin ? tarihNorm(v) : v);
      if (el.tagName === "SELECT" || alan === "bas" && kesin) setTimeout(function () { ciz(key); }, 300);
      else planla();
      setTimeout(hepsi, 700);
    }
    document.addEventListener("input", function (ev) { degis(ev, false); });
    document.addEventListener("change", function (ev) { degis(ev, true); });
    // Ana formdaki değişiklikler (okuma, kalem ekleme vb.) paneli tazelesin
    document.addEventListener("input", function (ev) { if (!(ev.target.dataset && ev.target.dataset.mfAlan)) planla(); }, true);
    document.addEventListener("change", function (ev) { if (!(ev.target.dataset && ev.target.dataset.mfAlan)) planla(); }, true);
    document.addEventListener("click", function (ev) { if (!(ev.target.closest && ev.target.closest(".mfPanel"))) planla(); }, true);
  }

  root.UYAP_MANUEL_FAIZ = {
    kaydet: function (key, adaptor) { adaptorler[key] = adaptor; olayBagla(); setTimeout(function () { ciz(key); }, 50); },
    yenile: planla,
    ciz: ciz,
    sekme: function (key, s) { if (s) aktifSekme[key] = s; return aktifSekme[key] || "oto"; },
    tarihGecerli: tarihGecerli, tarihNorm: tarihNorm, sayi: sayi, dokumOlcekle: dokumOlcekle, tl: tl
  };
})(typeof window !== "undefined" ? window : globalThis);
