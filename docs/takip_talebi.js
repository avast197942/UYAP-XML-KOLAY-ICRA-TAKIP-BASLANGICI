/* Takip Talebi Şablon Önizlemesi + Gemini XML / Örnek Şablonu Kontrolü (Masaüstü v1.8.0 & Mobil PWA v10) */
(function (root) {
  "use strict";
  var ORTAM = root.TT_ORTAM === "masaustu" ? "masaustu" : "mobil";
  var LS_GEMINI = "uyap_pwa_gemini_key_v1";
  var MODELLER = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest", "gemini-3-flash-preview"];
  var son = null; // {xml, tur, veri}
  var sayac = 0;

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function tl(n) { n = Number(n) || 0; return n.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function attr(el, a) { return el ? (el.getAttribute(a) || "") : ""; }
  function ilk(el, sel) { return el ? el.querySelector(sel) : null; }

  var ORNEKLER = {
    "10": "Örnek No: 10 (Kambiyo Senetlerine Mahsus Haciz Yoluyla Takip Talebi)",
    "7": "Örnek No: 7 (İlamsız Takipte Ödeme Emri — Genel Haciz Yoluyla Takip Talebi)",
    "4-5": "Örnek No: 4-5 (İlamlı İcra Takip Talebi)",
    "13": "Örnek No: 13 (Adi Kira ve Hasılat Kiraları İçin Takip Talebi — Haciz ve Tahliye)",
    "14": "Örnek No: 14 (Yazılı Sözleşme İle Kiralanan Taşınmazların Tahliyesi İçin Takip Talebi)",
    "6": "Örnek No: 6 (Rehnin / İpoteğin Paraya Çevrilmesi Yolu İle İlamlı Takipte İcra Emri)",
    "9": "Örnek No: 9 (İpoteğin Paraya Çevrilmesi Yolu İle Takipte Ödeme Emri)",
    "8": "Örnek No: 8 (Taşınır Rehninin Paraya Çevrilmesi Yolu İle Takipte Ödeme Emri)"
  };
  var YOLLAR = {
    "10": "Kambiyo senetlerine mahsus haciz yolu (İİK m.167 vd.)",
    "7": "İlamsız icra — genel haciz yolu (İİK m.42 vd.)",
    "4-5": "İlamlı icra — ilamların icrası (İİK m.32 vd.)",
    "13": "Adi kira / hasılat kirası — haciz ve tahliye (İİK m.269 vd.)",
    "14": "Yazılı tahliye taahhüdüne dayalı tahliye (İİK m.272 vd.)",
    "6": "Rehnin paraya çevrilmesi yolu ile ilamlı takip (İİK m.149, 150/h)",
    "9": "İpoteğin paraya çevrilmesi yolu ile ilamsız takip (İİK m.148 vd.)",
    "8": "Taşınır rehninin paraya çevrilmesi yolu ile ilamsız takip (İİK m.145 vd.)"
  };

  function ornekBelirle(d) {
    var tt = attr(d, "takipTuru"), ty = attr(d, "takipYolu"), ts = attr(d, "takipSekli");
    if (tt === "0" && ty === "3") return "6";
    if (tt === "0") return "4-5";
    if (ty === "2") return ts === "1" ? "8" : "9";
    if (ty === "3") return "10";
    if (ty === "4") return ts === "1" ? "13" : "14";
    if (ty === "0") return "7";
    return "?";
  }

  function tarafBilgi(t) {
    var kk = ilk(t, "kisiKurumBilgileri");
    var kisi = kk ? ilk(kk, "kisiTumBilgileri") : null;
    var kurum = kk ? ilk(kk, "kurum") : null;
    var adr = kk ? kk.querySelector("adres") : null;
    var kimlik = attr(kisi, "tcKimlikNo") || attr(kurum, "vergiNo") || "";
    var adres = [attr(adr, "adres"), attr(adr, "ilce"), attr(adr, "il")].filter(Boolean).join(" ");
    return { ad: attr(kk, "ad") || [attr(kisi, "adi"), attr(kisi, "soyadi")].filter(Boolean).join(" "), kimlik: kimlik, kurum: !!kurum, adres: adres, iban: attr(ilk(t, "iban"), "no") };
  }

  function cozumle(xml, tur) {
    var doc = new DOMParser().parseFromString(xml, "application/xml");
    if (doc.querySelector("parsererror")) throw new Error("XML çözümlenemedi");
    var d = doc.querySelector("dosya");
    if (!d) throw new Error("XML içinde <dosya> yok");
    var v = { tur: tur || "", kodlar: { takipTuru: attr(d, "takipTuru"), takipYolu: attr(d, "takipYolu"), takipSekli: attr(d, "takipSekli"), mahiyetKodu: attr(d, "mahiyetKodu") },
      talep: attr(d, "alacaklininTalepEttigiHak"), aciklama48: attr(d, "aciklama48e9"), belirleyici: attr(d, "dosyaBelirleyicisi"), rehinKonu: attr(d, "rehinIpotek15Aciklama") };
    v.ornek = ornekBelirle(d);
    v.ornekBaslik = ORNEKLER[v.ornek] || "Örnek belirlenemedi";
    var vekiller = [], bvekiller = [];
    Array.prototype.forEach.call(d.children, function (c) {
      if (c.tagName !== "VekilKisi") return;
      var vk = ilk(c, "vekil"), k = ilk(c, "kisiTumBilgileri"), a = ilk(c, "adres");
      var o = { ad: [attr(k, "adi"), attr(k, "soyadi")].filter(Boolean).join(" "), tc: attr(k, "tcKimlikNo"), buro: attr(vk, "avukatlikBuroAdi"), adres: [attr(a, "adres"), attr(a, "ilce"), attr(a, "il")].filter(Boolean).join(" ") };
      if (attr(vk, "borcluVekiliMi") === "E") bvekiller.push(o); else vekiller.push(o);
    });
    v.vekiller = vekiller; v.borcluVekilleri = bvekiller;
    v.alacaklilar = []; v.borclular = []; v.digerTaraflar = [];
    Array.prototype.forEach.call(d.querySelectorAll(":scope > taraf"), function (t) {
      var rol = (attr(ilk(t, "rolTur"), "Rol") || "").toLocaleUpperCase("tr-TR");
      var b = tarafBilgi(t);
      if (rol.indexOf("ALACAKLI") >= 0) v.alacaklilar.push(b);
      else if (rol.indexOf("BOR") === 0) v.borclular.push(b);
      else { b.rol = rol; v.digerTaraflar.push(b); }
    });
    v.kalemler = [];
    Array.prototype.forEach.call(d.querySelectorAll("alacakKalemi"), function (k) {
      var f = ilk(k, "faiz");
      v.kalemler.push({ ad: attr(k, "alacakKalemAdi"), aciklama: attr(k, "alacakKalemKodAciklama"), kod: attr(k, "alacakKalemKod"), kodTuru: attr(k, "alacakKalemKodTuru"),
        tutar: parseFloat(attr(k, "alacakKalemTutar")) || 0, para: attr(k, "tutarAdi") || "TL",
        faizOran: attr(f, "faizOran"), faizTip: attr(f, "faizTipKodAciklama"), faizBaslangic: attr(f, "baslangicTarihi") });
    });
    v.toplam = v.kalemler.reduce(function (s, k) { return s + k.tutar; }, 0);
    if (d.querySelector("ilam")) {
      var paraKodlari132 = {PRBRMTL:"TL",PRBRMEUR:"EUR",PRBRMUSD:"USD",PRBRMGBP:"GBP",PRBRMCHF:"CHF"};
      var xmlKalem132 = d.querySelectorAll("alacakKalemi");
      var grup132 = {}, varDoviz132 = false;
      Array.prototype.forEach.call(xmlKalem132, function (k, i) {
        var p = paraKodlari132[attr(k,"tutarTur")] || (attr(k,"tutarAdi") || "TL").split(" ")[0];
        if (["EUR","USD","GBP","CHF"].indexOf(p)>=0) varDoviz132 = true;
        if (!grup132[p]) grup132[p] = {ana:0,faiz:0,toplam:0};
        var miktar = parseFloat(attr(k,"alacakKalemTutar")) || 0;
        grup132[p][attr(k,"alacakKalemKod")==="7182" ? "faiz" : "ana"] += miktar;
        grup132[p].toplam += miktar;
        v.kalemler[i].para = attr(k,"tutarAdi") || p;
      });
      if (varDoviz132) {
        v.paraGruplari = grup132;
        var anahtar132 = Object.keys(grup132);
        var yaz132 = function(alan){return anahtar132.map(function(p){return tl(grup132[p][alan])+" "+p;}).join(" + ");};
        v.paraToplamlari = {ana:yaz132("ana"),faiz:yaz132("faiz"),toplam:yaz132("toplam")};
      }
    }
    var dayanak = [], senet = ilk(d, "senet"), cekEl = ilk(d, "cek"), ilam = ilk(d, "ilam"), kontrat = ilk(d, "kontrat"), diger = ilk(d, "digerAlacak");
    v.dayanakTuru = "";
    if (cekEl) {
      v.dayanakTuru = "cek";
      dayanak.push("Çek" + (attr(cekEl, "seriNo") ? " Seri No: " + attr(cekEl, "seriNo") : "") + " · Keşide: " + (attr(cekEl, "kesideTarihi") || "—") + " · İbraz: " + (attr(cekEl, "ibrazTarihi") || "—")
        + " · Çek tutarı: " + tl(attr(cekEl, "tutar")) + " " + (attr(cekEl, "tutarTurAciklama") || "TL").split(" ")[0] + (attr(cekEl, "bankaAdi") ? " · Banka: " + attr(cekEl, "bankaAdi") : ""));
    }
    if (senet) {
      var acik = v.kalemler.map(function (k) { return k.aciklama; }).join(" ");
      var cek = tur === "cek" || /çek/i.test(acik);
      v.dayanakTuru = cek ? "cek" : "bono";
      dayanak.push((cek ? "Çek" : (tur === "adi" ? "Adi Senet" : "Bono")) + " · Tanzim: " + (attr(senet, "tanzimTarihi") || "—") + " · Vade: " + (attr(senet, "vadeTarihi") || "—")
        + " · Senet tutarı: " + tl(attr(senet, "belgeninTutari")) + " " + (attr(senet, "tutarAdi") || "TL").split(" ")[0]);
    }
    if (ilam) {
      v.dayanakTuru = "ilam";
      dayanak.push("İlam: " + (attr(ilam, "ilamiVerenMahkeme") || "—") + " · " + attr(ilam, "ilamDosyaNoYil") + "/" + attr(ilam, "ilamDosyaSira") + " E. · "
        + attr(ilam, "ilamKararNoYil") + "/" + attr(ilam, "ilamKararSira") + " K. · İlam tarihi: " + (attr(ilam, "ilamTarihi") || "—")
        + (attr(ilam, "ilamAciklama") ? " · " + attr(ilam, "ilamAciklama") : ""));
    }
    if (kontrat) {
      v.dayanakTuru = "kira";
      var tas = ilk(d, "kontratKefil > adres");
      dayanak.push("Kira sözleşmesi: " + (attr(kontrat, "aciklama") || "—") + (attr(tas, "adres") ? " · Kiralanan: " + attr(tas, "adres") : ""));
    }
    if (diger) {
      v.dayanakTuru = v.dayanakTuru || "diger";
      dayanak.push((attr(diger, "digerAlacakAciklama") || "Dayanak belge") + (attr(diger, "alacakNo") ? " No: " + attr(diger, "alacakNo") : "") + " · Tarih: " + (attr(diger, "tarih") || "—") + " · Tutar: " + tl(attr(diger, "tutar")) + " TL");
    }
    if (!dayanak.length && v.talep) dayanak.push(v.talep);
    v.dayanak = dayanak;
    if (v.ornek === "4-5" && /nafaka/i.test(v.belirleyici + v.aciklama48 + v.talep)) v.altTur = "Nafaka İlamı";
    if (v.ornek === "7" && (v.kodlar.mahiyetKodu === "9009" || /nafaka/i.test(v.belirleyici + v.aciklama48))) v.altTur = "Nafaka Ara Karar (İlamsız)";
    if (v.ornek === "7" && /kira/i.test(v.belirleyici)) v.altTur = "Kira Alacağı — Sadece Haciz";
    if (v.ornek === "7" && tur === "adi") v.altTur = "Adi Senet";
    if (v.ornek === "10") v.altTur = v.dayanakTuru === "cek" ? "Çek" : "Bono";
    return v;
  }

  function tarafSatir(b, i, etiket) {
    return "<div><b>" + etiket + (i != null ? " " + (i + 1) : "") + ":</b> <span class=\"ttIsim\" style=\"font-weight:800;font-size:1.16em;color:#0f2a52\">" + esc(b.ad || "—") + "</span>" + " · " + (b.kurum ? "VKN" : "T.C.") + ": " + esc(b.kimlik || "—") + "<br><span class=\"ttAdres\">Adres: " + esc(b.adres || "—") + "</span></div>";
  }

  function bentler(v) {
    var al = v.alacaklilar.map(function (b, i) { return tarafSatir(b, v.alacaklilar.length > 1 ? i : null, "Alacaklı"); }).join("");
    al += v.vekiller.map(function (w) { return "<div><b>Vekili:</b> <span class=\"ttIsim\" style=\"font-weight:800;font-size:1.14em;color:#0f2a52\">Av. " + esc(w.ad || "—") + "</span>" + (w.tc ? " · T.C.: " + esc(w.tc) : "") + (w.buro ? " · " + esc(w.buro) : "") + "<br><span class=\"ttAdres\">Adres: " + esc(w.adres || "—") + "</span></div>"; }).join("");
    var boEtiket = (v.kodlar && v.kodlar.mahiyetKodu === "4045") ? "Borçlu (Davalı)" : "Borçlu";
    var bo = v.borclular.map(function (b, i) { return tarafSatir(b, v.borclular.length > 1 ? i : null, boEtiket); }).join("");
    bo += v.borcluVekilleri.map(function (w) { return "<div><b>Borçlu Vekili (Tebligat K. m. 11 — Tebligat Vekile Çıkar):</b> <span class=\"ttIsim\" style=\"font-weight:800;font-size:1.14em;color:#0f2a52\">Av. " + esc(w.ad || "—") + "</span>" + (w.adres ? "<br><span class=\"ttAdres\">Adres: " + esc(w.adres) + "</span>" : "") + "</div>"; }).join("");
    bo += v.digerTaraflar.map(function (b) { return tarafSatir(b, null, b.rol || "Diğer Taraf"); }).join("");
    bo += v.borcluVekilleri.length
      ? "<div style=\"margin-top:4px;padding:4px 8px;background:#e8eefc;border-left:4px solid #1e3a8a\"><b>Tebligat Muhatabı: Borçlu Vekili Av. " + v.borcluVekilleri.map(function (w) { return esc(String(w.ad || "—").replace(/^Av\.?\s*/i, "")); }).join(", Av. ") + " (Tebligat K. m. 11)</b></div>"
      : "<div style=\"margin-top:4px;padding:4px 8px;background:#f7f5f0;border-left:4px solid #888\"><b>Tebligat Muhatabı: Doğrudan Borçlu</b></div>";
    var kal = v.kalemler.length ? "<table class=\"ttKalem\"><thead><tr><th>Alacak Kalemi</th><th>Kod</th><th>Tutar</th><th>Faiz / Başlangıç</th></tr></thead><tbody>"
      + v.kalemler.map(function (k) { return "<tr><td>" + esc(k.ad) + (function () {
        var ac = k.aciklama || "";
        if (ac.indexOf("(netten hesaplanmıştır)") >= 0) {
          var kalan = ac.split("(netten hesaplanmıştır)").join("").trim();
          return (kalan && kalan !== k.ad ? " <small>(" + esc(kalan) + ")</small>" : "") + " <b>(netten hesaplanmıştır)</b>";
        }
        return ac && ac !== k.ad ? " <small>(" + esc(ac) + ")</small>" : "";
      })() + "</td><td>" + esc(k.kod) + "</td><td class=\"ttSag\">" + tl(k.tutar) + " " + esc((k.para || "TL").split(" ")[0]) + "</td><td>" + esc([k.faizTip, k.faizOran ? "%" + k.faizOran : "", k.faizBaslangic].filter(Boolean).join(" · ") || "—") + "</td></tr>"; }).join("")
      + (v.paraToplamlari ? ('</tbody><tfoot>' + Object.keys(v.paraGruplari).map(function(p){var g=v.paraGruplari[p];return '<tr data-para="'+esc(p)+'"><td colspan="2"><b>'+esc(p)+' toplamı</b> · Anapara: '+tl(g.ana)+' '+esc(p)+' · İşlemiş Faiz: '+tl(g.faiz)+' '+esc(p)+'</td><td class="ttSag"><b>'+tl(g.toplam)+' '+esc(p)+'</b></td><td></td></tr>';}).join('')) : ("</tbody><tfoot><tr><td colspan=\"2\"><b>Kalemler Toplamı (Anapara + İşlemiş Faiz)</b></td><td class=\"ttSag\"><b>" + tl(v.toplam) + "</b></td><td></td></tr>" + (function () { var fz = v.kalemler.filter(function (k) { return k.kod === "7182"; }).reduce(function (s, k) { return s + k.tutar; }, 0); return "<tr><td colspan=\"2\">Anapara: " + tl(v.toplam - fz) + " TL · İşlemiş Faiz: " + tl(fz) + " TL</td><td class=\"ttSag\"><b>Genel Toplam: " + tl(v.toplam) + " TL</b></td><td></td></tr>"; })()))
      + "</tfoot></table>"
      : "<div>Para alacağı kalemi bulunmamaktadır" + (v.ornek === "14" ? " (yalnızca tahliye talebi)." : ".") + "</div>";
    var ibanlar = v.alacaklilar.map(function (b) { return b.iban; }).filter(Boolean);
    var kod = "takipTuru=" + v.kodlar.takipTuru + ", takipYolu=" + v.kodlar.takipYolu + ", takipSekli=" + v.kodlar.takipSekli + (v.kodlar.mahiyetKodu ? ", mahiyetKodu=" + v.kodlar.mahiyetKodu : "");
    return [
      ["1", "Alacaklının ve varsa kanuni temsilcisinin ve vekilinin adı, soyadı, T.C./vergi kimlik numarası ve adresi", al || "—"],
      ["2", "Borçlunun ve varsa kanuni temsilcisinin adı, soyadı, T.C./vergi kimlik numarası ve adresi", bo || "—"],
      ["3", "Alacağın veya istenen teminatın Türk parasıyla tutarı ve faizli alacaklarda faizin miktarı ile işlemeye başladığı gün", kal],
      ["4", "Senet, senet yoksa borcun sebebi", v.dayanak.map(esc).join("<br>") || "—"],
      ["5", "Rehin / ipotek konusu ve takip yollarından hangisinin seçildiği", (v.rehinKonu ? "<div style='margin-bottom:4px;padding:4px 8px;background:#eef6ff;border-left:4px solid #1e3a8a'><b>Rehin / İpotek Konusu:</b> " + esc(v.rehinKonu) + "</div>" : "") + "<b>" + esc(v.ornekBaslik) + "</b><br>" + esc(YOLLAR[v.ornek] || "") + (v.altTur ? " · " + esc(v.altTur) : "")],
      ["6", "Alacaklının tahsilatta kullanılacak banka hesap numarası (IBAN)", ibanlar.length ? ibanlar.map(esc).join("<br>") : "XML'de IBAN belirtilmemiş"],
      ["7", "Alacaklının talep ettiği hak", esc(v.talep || "—")],
      ["8", "Takip şekline ilişkin açıklama (48/9)", esc(v.aciklama48 || "—")],
      ["9", "UYAP XML teknik kodları", "<code>" + esc(kod) + "</code>"]
    ];
  }

  function kartHtml(v) {
    var rows = bentler(v).map(function (r) { return "<tr><td class=\"ttNo\">" + r[0] + "</td><td class=\"ttBent\">" + r[1] + "</td><td class=\"ttIcerik\">" + r[2] + "</td></tr>"; }).join("");
    return "<div class=\"ttKart\" id=\"ttKart\">"
      + "<div class=\"ttUst\"><div><div class=\"ttKucukBaslik\">İCRA TAKİP TALEBİ — RESMÎ ŞABLON ÖNİZLEMESİ</div><div class=\"ttOrnek\">" + esc(v.ornekBaslik) + "</div></div>"
      + "<div class=\"ttDugmeler\"><button type=\"button\" class=\"ttBtn\" onclick=\"TTOnizleme.yazdir()\">🖨️ Yazdır / PDF</button>"
      + "<button type=\"button\" class=\"ttBtn\" onclick=\"TTOnizleme.wordIndir()\">📄 Word İndir</button>"
      + "<button type=\"button\" class=\"ttBtn\" onclick=\"TTOnizleme.pdfIndir()\">📕 PDF İndir</button>"
      + "<button type=\"button\" class=\"ttBtn\" onclick=\"TTOnizleme.tekrarKontrol()\">🤖 Gemini ile Tekrar Kontrol Et</button></div></div>"
      + "<div class=\"ttKodlar\">UYAP: takipTuru=" + esc(v.kodlar.takipTuru) + " · takipYolu=" + esc(v.kodlar.takipYolu) + " · takipSekli=" + esc(v.kodlar.takipSekli) + (v.kodlar.mahiyetKodu ? " · mahiyetKodu=" + esc(v.kodlar.mahiyetKodu) : "") + "</div>"
      + "<div class=\"ttTabloSar\"><table class=\"ttTablo\"><tbody>" + rows + "</tbody></table></div>"
      + "<div class=\"ttNot\">Bu önizleme, oluşturulan UYAP XML içeriğinden üretilmiştir. UYAP'a yüklemeden önce bilgileri kontrol ediniz.</div>"
      + "<div class=\"ttGemini\" id=\"ttGemini\"></div></div>";
  }

  var CSS = ".ttKart{margin:14px 0;background:#f2f6fb;border:1.5px solid #d6e4f2;border-radius:12px;padding:14px;color:#1f2d3d;font-size:13.5px}"
    + ".ttUst{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:flex-start;border-bottom:2px solid #2c5d8f;padding-bottom:8px}"
    + ".ttKucukBaslik{font-size:11.5px;letter-spacing:.06em;color:#2c5d8f;font-weight:700}.ttOrnek{font-size:16px;font-weight:800;color:#224b75;margin-top:2px}"
    + ".ttDugmeler{display:flex;gap:6px;flex-wrap:wrap}.ttBtn{background:#fff;border:1.5px solid #2c5d8f;color:#2c5d8f;border-radius:8px;padding:7px 11px;font:inherit;font-weight:600;cursor:pointer}"
    + ".ttKodlar{font-size:12px;color:#4a6278;margin:6px 0}.ttTabloSar{overflow-x:auto}.ttTablo{width:100%;border-collapse:collapse;background:#fff}"
    + ".ttTablo td{border:1px solid #d6e4f2;padding:7px 8px;vertical-align:top}.ttNo{width:26px;text-align:center;font-weight:800;color:#2c5d8f;background:#eaf2fb}"
    + ".ttBent{width:30%;font-weight:600;color:#224b75;background:#f7fbff}.ttAdres{color:#4a6278}"
    + ".ttKalem{width:100%;border-collapse:collapse;font-size:12.5px}.ttKalem th{background:#eaf2fb;color:#1f4973;text-align:left}.ttKalem th,.ttKalem td{border:1px solid #d6e4f2;padding:4px 6px}.ttSag{text-align:right;white-space:nowrap}"
    + ".ttNot{font-size:11.5px;color:#5b7186;margin-top:6px}.ttGemini{margin-top:10px}"
    + ".ttBan{border-radius:10px;padding:12px 14px;font-size:13.5px;border:2px solid}.ttBan b.ttBas{display:block;font-size:15px;margin-bottom:4px}.ttBan ul{margin:6px 0 0 18px;padding:0}"
    + ".ttBekle{background:#eaf2fb;border-color:#9fc0e0;color:#224b75}.ttOk{background:#e6f4ec;border-color:#1f7a4d;color:#14532d}.ttKotu{background:#fdecea;border-color:#b42318;color:#7a1610}"
    + ".ttBilgi{background:#fff7e6;border-color:#e0a526;color:#7a4b00}"
    + ".ttSpin{display:inline-block;width:13px;height:13px;border:2px solid #9fc0e0;border-top-color:#2c5d8f;border-radius:50%;animation:ttDon .8s linear infinite;vertical-align:-2px;margin-right:6px}@keyframes ttDon{to{transform:rotate(360deg)}}"
    + "@media (max-width:600px){.ttOrnek{font-size:14.5px}.ttKart{padding:10px}.ttTablo,.ttTablo>tbody,.ttTablo>tbody>tr,.ttTablo>tbody>tr>td{display:block;width:auto!important}.ttTablo>tbody>tr{border:1px solid #d6e4f2;margin-bottom:6px;background:#fff}.ttTablo>tbody>tr>td{border:none}.ttNo{text-align:left;padding-bottom:0!important}.ttBent{padding-top:2px!important;padding-bottom:4px!important}.ttKalem{font-size:11.5px}.ttKalem th,.ttKalem td{padding:3px 4px}.ttSag{white-space:normal}}"
    + "@media print{body *{visibility:hidden}.ttKart,.ttKart *{visibility:visible}.ttKart{position:absolute;left:0;top:0;width:100%}.ttDugmeler,.ttGemini{display:none!important}}";

  function cssEkle() { if (document.getElementById("ttStil")) return; var s = document.createElement("style"); s.id = "ttStil"; s.textContent = CSS; document.head.appendChild(s); }

  function hedefKap(hedef) {
    if (hedef && typeof hedef !== "string") return hedef;
    return document.querySelector(hedef || (ORTAM === "mobil" ? "#sonucAlani" : "#sonuc"));
  }

  function goster(xml, tur, hedef) {
    try {
      cssEkle();
      var kap = hedefKap(hedef);
      if (!kap || !xml) return null;
      var v = cozumle(xml, tur);
      son = { xml: xml, tur: tur || "", veri: v };
      try {
        if (window.UYAP_V129 && v && v.alacaklilar && v.alacaklilar.length) {
          window.UYAP_V129.arsivEkle({
            takip_turu: tur || v.ornek || "",
            alacakli: { ad: v.alacaklilar[0].ad || "", tc_vkn: v.alacaklilar[0].kimlik || "", adres: v.alacaklilar[0].adres || "" },
            alacaklilar: v.alacaklilar.map(function (a) { return { ad: a.ad || "", tc_vkn: a.kimlik || "", adres: a.adres || "" }; }),
            alacakli_vekili: (v.vekiller && v.vekiller[0] && v.vekiller[0].ad) || "",
            borclular: (v.borclular || []).map(function (b) { return { ad: b.ad || "", tc_vkn: b.kimlik || "", adres: b.adres || "" }; }),
            borclu_vekili: (v.borcluVekilleri && v.borcluVekilleri[0] && v.borcluVekilleri[0].ad) || "",
            toplam_alacak: v.paraToplamlari ? v.paraGruplari[Object.keys(v.paraGruplari)[0]].toplam : (v.toplam || 0),
            para_birimi: v.paraToplamlari ? Object.keys(v.paraGruplari)[0] : "TL",
            para_toplamlari: v.paraToplamlari ? v.paraToplamlari.toplam : "",
            dayanak: (function () {
              var dd = new DOMParser().parseFromString(xml, "application/xml");
              var cc = dd.getElementsByTagName("cek"), bb = dd.getElementsByTagName("bono");
              if (cc.length && window.UYAP_V137) return window.UYAP_V137.mevcutCekler(xml).map(function(c){return (c.seri_kodu?c.seri_kodu+" ":"")+c.cek_no;}).join(", ");
              return "";
            })(),
            cekler: (new DOMParser().parseFromString(xml, "application/xml")).getElementsByTagName("cek").length && window.UYAP_V137 ? window.UYAP_V137.mevcutCekler(xml) : [],
            zamanasimi_karari: window.UYAP_V140 ? window.UYAP_V140.arsivKarari(String(tur || "")) : null,
            ilama_dayali: /ilam/i.test(String(tur || "")),
            kalemler: Array.prototype.map.call((new DOMParser().parseFromString(xml, "application/xml")).getElementsByTagName("alacakKalemi"), function (a) {
              return { kod: a.getAttribute("alacakKalemKod") || "", kod_turu: a.getAttribute("alacakKalemKodTuru") || "", ad: a.getAttribute("alacakKalemAdi") || "", tutar: a.getAttribute("alacakKalemTutar") || "", para: a.getAttribute("tutarAdi") || "", aciklama: a.getAttribute("alacakKalemKodAciklama") || "" };
            }),
            ihtiyati_haciz_talebi: window.UYAP_V129.ihtiyatiHacizSecimi()
          });
        }
      } catch (_e) {}
      kap.style.display = "block";
      var eski = kap.querySelector(".ttKart"); if (eski) eski.remove();
      kap.insertAdjacentHTML("beforeend", kartHtml(v));
      kontrol(++sayac);
      return v;
    } catch (e) { try { console.warn("Takip talebi önizleme:", e.message); } catch (_) {} return null; }
  }

  function banner(html) { var g = document.getElementById("ttGemini"); if (g) g.innerHTML = html; }
  function liste(a) { return (a && a.length) ? "<ul>" + a.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>" : ""; }

  function istem(v, xml) {
    var xmlMetin = xml.length <= 30000 ? xml : xml.slice(0, 30000) + "\n<!-- (XML 30 KB üzeri; kısaltıldı) -->";
    var ozet = {
      secilen_ornek: "Örnek " + v.ornek, resmi_baslik: v.ornekBaslik, alt_tur: v.altTur || "", aktif_sekme: v.tur, uyap_kodlari: v.kodlar,
      alacaklilar: v.alacaklilar, vekiller: v.vekiller, borclular: v.borclular, borclu_vekilleri: v.borcluVekilleri,
      alacak_kalemleri: v.kalemler, kalemler_toplami: v.paraToplamlari ? v.paraToplamlari.toplam : v.toplam, dayanak: v.dayanak, talep_metni: v.talep, aciklama48e9: v.aciklama48
    };
    return "Sen Türk icra hukuku (İİK) ve UYAP XML konusunda uzman bir denetçisin. Aşağıda bir icra takibinin 'Takip Talebi Önizlemesi' (yapılandırılmış) ve oluşturulan UYAP XML verilmiştir.\n"
      + "GÖREV 1 — TAKİP TALEBİ ŞABLONU / ÖRNEK NUMARASI KONTROLÜ (EN ÖNEMLİ): Seçilen Örnek şablonunun dayanak belgeye ve alacağa hukuken uygun olup olmadığını denetle; yanlış takip talebi şablonuyla UYAP'a gitmesini önle.\n"
      + "Kurallar: Bono/Çek (kambiyo senedi) => Örnek 10 (takipTuru=1, takipYolu=3, takipSekli=0). Adi senet, fatura, sözleşme, genel alacak, kira alacağı sadece haciz, tedbir nafakası ara kararı (ilamsız) => Örnek 7 (takipTuru=1, takipYolu=0, takipSekli=0). Mahkeme ilamı, nafaka ilamı => Örnek 4-5 ilamlı icra (takipTuru=0, takipYolu=1, takipSekli=0). Kira temerrüdü nedeniyle haciz VE tahliye => Örnek 13 (takipTuru=1, takipYolu=4, takipSekli=1). Yazılı tahliye taahhüdüne dayalı sadece tahliye => Örnek 14 (takipTuru=1, takipYolu=4, takipSekli=0).\n"
      + "Örnekler: Bono/Çek Örnek 7 olarak gönderilmişse; ilam ilamsız Örnek 7 olarak gönderilmişse; haciz+tahliye istenen kira Örnek 13 yerine başka şablonla gönderilmişse; önizlemedeki seçilen Örnek ile XML kodlarının gösterdiği Örnek farklıysa => ornek_uyumlu=false ve onay=false.\n"
      + "GÖREV 2 — UYAP XML TEKNİK KOD VE TUTAR UYUMU: takipTuru, takipYolu, takipSekli, alacakKalemKod, taraf rolleri (alacaklı/borçlu/vekil), tutarlar, para birimi ve faiz türü önizleme ile uyumlu mu?\n"
      + "GÖREV 3 — EKSİK / KRİTİK ALAN: Zorunlu alan eksiklerini bildir (TC/VKN, ilamda mahkeme/esas/karar, vade, tutar vb.). Küçük/önemsiz eksikler tek başına onayı engellemesin; bunları uyarilar listesine yaz.\n"
      + "Not: Test/örnek kimlik numaraları sorun değildir. Yalnızca JSON döndür, şu şemada:\n"
      + '{"onay": true, "secilen_ornek": "Örnek 10", "onerilen_ornek": "Örnek 10", "ornek_uyumlu": true, "ozet": "...", "uyarilar": ["..."], "kontroller": ["..."]}\n\n'
      + "TAKİP TALEBİ ÖNİZLEMESİ:\n" + JSON.stringify(ozet, null, 1) + "\n\nUYAP XML:\n" + xmlMetin;
  }

  function jsonCoz(txt) {
    txt = String(txt || "").trim();
    var cit = String.fromCharCode(96).repeat(3);
    if (txt.indexOf(cit) === 0) txt = txt.slice(3).replace(/^json\s*/i, "");
    if (txt.lastIndexOf(cit) === txt.length - 3) txt = txt.slice(0, -3);
    try { return JSON.parse(txt.trim()); } catch (e) {
      var a = txt.indexOf("{"), b = txt.lastIndexOf("}");
      if (a >= 0 && b > a) return JSON.parse(txt.slice(a, b + 1));
      throw e;
    }
  }

  function dogrula(j) {
    j = j || {};
    var b = function (x) { return x === true || x === "true"; };
    return { onay: b(j.onay), ornek_uyumlu: b(j.ornek_uyumlu), secilen_ornek: String(j.secilen_ornek || ""), onerilen_ornek: String(j.onerilen_ornek || ""),
      ozet: String(j.ozet || ""), uyarilar: Array.isArray(j.uyarilar) ? j.uyarilar.map(String) : [], kontroller: Array.isArray(j.kontroller) ? j.kontroller.map(String) : [] };
  }

  async function geminiDogrudan(v, xml) {
    var key = ""; try { key = (localStorage.getItem(LS_GEMINI) || "").trim(); } catch (e) {}
    if (!key) return { ok: true, anahtar_yok: true };
    var govde = { contents: [{ role: "user", parts: [{ text: istem(v, xml) }] }], generationConfig: { temperature: 0, responseMimeType: "application/json" } };
    var sonHata = "";
    for (var i = 0; i < MODELLER.length; i++) {
      var m = MODELLER[i];
      try {
        var r = await fetch("https://generativelanguage.googleapis.com/v1beta/models/" + m + ":generateContent", { method: "POST", headers: { "Content-Type": "application/json", "x-goog-api-key": key }, body: JSON.stringify(govde) });
        if (r.status === 200) {
          var j = await r.json();
          var txt = ((((j.candidates || [])[0] || {}).content || {}).parts || []).map(function (p) { return p.text || ""; }).join("");
          var s = dogrula(jsonCoz(txt)); s.ok = true; s.model = m; return s;
        }
        sonHata = "HTTP " + r.status;
        if (r.status === 400 || r.status === 401 || r.status === 403) break;
      } catch (e) { sonHata = "bağlantı hatası"; }
    }
    return { ok: false, hata: "Gemini yanıt vermedi (" + sonHata + ")" };
  }

  async function geminiMasaustu(v, xml) {
    var r = await fetch("/api/xml-gemini-kontrol", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ xml: xml, tur: v.tur, onizleme: v, istem: istem(v, xml) }) });
    return await r.json();
  }

  function sonucCiz(s, v) {
    var orn = "Örnek " + v.ornek;
    if (s && s.anahtar_yok) {
      banner('<div class="ttBan ttBilgi">ℹ️ Yapay zekâ (Gemini) XML kontrolü için Ayarlar\'dan Gemini API anahtarı ekleyebilirsiniz. XML indirmeye hazırdır.</div>'); return;
    }
    if (!s || s.ok === false) {
      banner('<div class="ttBan ttBilgi">ℹ️ Yapay zekâ (Gemini) kontrolü şu an yapılamadı: ' + esc((s && s.hata) || "bilinmeyen hata") + '. XML indirmeye hazırdır. <button type="button" class="ttBtn" onclick="TTOnizleme.tekrarKontrol()">🤖 Tekrar Dene</button></div>'); return;
    }
    if (s.onay && s.ornek_uyumlu) {
      banner('<div class="ttBan ttOk" id="ttGeminiSonuc" data-durum="onay"><b class="ttBas">✅ XML ve Takip Talebi (' + esc(orn) + ') Kontrol Edilmiştir (Yapay Zekâ)</b>'
        + (s.ozet ? "<div>" + esc(s.ozet) + "</div>" : "") + liste(s.kontroller)
        + (s.uyarilar.length ? '<div style="margin-top:6px"><b>Notlar:</b>' + liste(s.uyarilar) + "</div>" : "")
        + (s.model ? '<div style="font-size:11px;margin-top:4px;opacity:.75">Model: ' + esc(s.model) + "</div>" : "") + "</div>");
    } else {
      banner('<div class="ttBan ttKotu" id="ttGeminiSonuc" data-durum="uyari"><b class="ttBas">⚠️ Yanlış Takip Talebi Şablonu / XML Uyumsuzluğu Uyarısı (Yapay Zekâ)</b>'
        + "<div><b>Seçilen:</b> " + esc(s.secilen_ornek || orn) + " &nbsp;·&nbsp; <b>Önerilen:</b> " + esc(s.onerilen_ornek || "—") + " &nbsp;·&nbsp; <b>Örnek uyumu:</b> " + (s.ornek_uyumlu ? "Uyumlu" : "UYUMSUZ") + "</div>"
        + (s.ozet ? "<div>" + esc(s.ozet) + "</div>" : "") + liste(s.uyarilar) + liste(s.kontroller) + "</div>");
    }
  }

  async function kontrol(no) {
    if (!son) return;
    var benim = no || ++sayac;
    banner('<div class="ttBan ttBekle"><span class="ttSpin"></span>⏳ Takip Talebi şablonu ve XML, Yapay Zekâ (Gemini) ile kontrol ediliyor...</div>');
    var s;
    try { s = ORTAM === "masaustu" ? await geminiMasaustu(son.veri, son.xml) : await geminiDogrudan(son.veri, son.xml); }
    catch (e) { s = { ok: false, hata: e.message }; }
    if (benim !== sayac) return;
    sonucCiz(s, son.veri);
    root.TTOnizleme.sonGemini = s;
  }


  // ==================== v1.18.0 / Mobil v18: Takip Talebi şablonunu Word / PDF olarak indir ====================
  function ttDosyaAdi(uzanti) {
    var v = (son && son.veri) || {};
    var no = String(v.ornek || "X").replace(/[^0-9A-Za-z\-]/g, "");
    var d = new Date();
    var t = String(d.getDate()).padStart(2, "0") + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + d.getFullYear();
    return "Takip_Talebi_Ornek_" + no + "_" + t + "." + uzanti;
  }
  function ttIndirBlob(blob, ad) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url; a.download = ad; a.style.display = "none";
    document.body.appendChild(a); a.click();
    setTimeout(function () { try { document.body.removeChild(a); } catch (e) {} URL.revokeObjectURL(url); }, 4000);
  }
  function ttBelgeGovde() {
    var k = document.getElementById("ttKart"); if (!k) return "";
    var c = k.cloneNode(true);
    [".ttDugmeler", ".ttGemini"].forEach(function (s) { var e = c.querySelector(s); if (e) e.remove(); });
    return c.outerHTML;
  }
  var TT_BELGE_CSS = "body{font-family:'Times New Roman',Times,serif;font-size:11pt;color:#000}"
    + "h1{font-size:14pt;text-align:center;margin:0 0 4pt}h2{font-size:12pt;text-align:center;margin:0 0 8pt}"
    + "table{border-collapse:collapse;width:100%}td,th{border:1px solid #000;padding:4pt 5pt;vertical-align:top;font-size:10.5pt}"
    + ".ttNo{width:24pt;text-align:center;font-weight:bold}.ttBent{width:30%;font-weight:bold}.ttSag{text-align:right}"
    + ".ttKodlar,.ttNot,.ttKucukBaslik{font-size:9pt;color:#333}.ttOrnek{font-size:12pt;font-weight:bold;text-align:center}"
    + ".ttTabloSar{margin-top:6pt}.ttKalem th{background:#eeeeee}";
  function wordIndir() {
    var govde = ttBelgeGovde(); if (!govde) return;
    var html = "<html xmlns:o='urn:schemas-microsoft-com:office:office' xmlns:w='urn:schemas-microsoft-com:office:word' xmlns='http://www.w3.org/TR/REC-html40'>"
      + "<head><meta charset='utf-8'><title>Takip Talebi</title>"
      + "<!--[if gte mso 9]><xml><w:WordDocument><w:View>Print</w:View><w:Zoom>100</w:Zoom></w:WordDocument></xml><![endif]-->"
      + "<style>@page { size: A4; margin: 1.8cm 1.6cm 1.8cm 1.6cm; } " + TT_BELGE_CSS + "</style></head><body>" + govde + "</body></html>";
    ttIndirBlob(new Blob(["\ufeff", html], { type: "application/msword;charset=utf-8" }), ttDosyaAdi("doc"));
  }

  // Mobil: gerçek PDF — şablon görüntüsü tarayıcıda çizilir (Türkçe karakterler doğru), JPEG olarak PDF'e gömülür. Başarısızsa A4 yazdır/PDF penceresi.
  function ttMobilPdfUret() {
    var k = document.getElementById("ttKart"); if (!k) return Promise.reject(new Error("kart yok"));
    var c = k.cloneNode(true);
    [".ttDugmeler", ".ttGemini"].forEach(function (s) { var e = c.querySelector(s); if (e) e.remove(); });
    var genislik = 794;
    c.style.width = genislik + "px"; c.style.margin = "0"; c.style.boxShadow = "none"; c.style.background = "#fff";
    var kap = document.createElement("div");
    kap.setAttribute("xmlns", "http://www.w3.org/1999/xhtml");
    kap.style.cssText = "width:" + genislik + "px;padding:28px;background:#fff;color:#000;font-family:Arial,Helvetica,sans-serif;box-sizing:border-box";
    var st = document.createElement("style"); st.textContent = CSS.replace(/@media print\{[\s\S]*$/, "");
    kap.appendChild(st); kap.appendChild(c);
    var olc = document.createElement("div"); olc.style.cssText = "position:absolute;left:-10000px;top:0"; olc.appendChild(kap.cloneNode(true));
    document.body.appendChild(olc);
    var yukseklik = Math.ceil(olc.firstChild.getBoundingClientRect().height) + 4;
    document.body.removeChild(olc);
    var xml = new XMLSerializer().serializeToString(kap);
    var svg = "<svg xmlns='http://www.w3.org/2000/svg' width='" + (genislik + 56) + "' height='" + yukseklik + "'>"
      + "<foreignObject width='100%' height='100%'>" + xml + "</foreignObject></svg>";
    return new Promise(function (resolve, reject) {
      var img = new Image();
      img.onload = function () {
        try {
          var olcek = 2;
          var cv = document.createElement("canvas");
          cv.width = (genislik + 56) * olcek; cv.height = yukseklik * olcek;
          var ctx = cv.getContext("2d");
          ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, cv.width, cv.height);
          ctx.drawImage(img, 0, 0, cv.width, cv.height);
          resolve(ttJpegPdf(cv, olcek));
        } catch (e) { reject(e); }
      };
      img.onerror = function () { reject(new Error("svg")); };
      img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg);
    });
  }
  function ttJpegPdf(cv, olcek) {
    // A4: 595.28 x 841.89 pt; görüntü sayfalara bölünür
    var sayfaG = 595.28, sayfaY = 841.89;
    var pxPerPt = cv.width / sayfaG;
    var dilimY = Math.floor(sayfaY * pxPerPt);
    var sayfalar = [];
    for (var y = 0; y < cv.height; y += dilimY) {
      var h = Math.min(dilimY, cv.height - y);
      var p = document.createElement("canvas"); p.width = cv.width; p.height = dilimY;
      var pc = p.getContext("2d"); pc.fillStyle = "#fff"; pc.fillRect(0, 0, p.width, p.height);
      pc.drawImage(cv, 0, y, cv.width, h, 0, 0, cv.width, h);
      var b64 = p.toDataURL("image/jpeg", 0.92).split(",")[1];
      var bin = atob(b64); var arr = new Uint8Array(bin.length);
      for (var i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
      sayfalar.push(arr);
    }
    var parcalar = []; var uzunluk = 0; var ofs = [];
    function yaz(x) { var u = typeof x === "string" ? new TextEncoder().encode(x) : x; parcalar.push(u); uzunluk += u.length; }
    function nesne(n, icerik, akis) {
      ofs[n] = uzunluk; yaz(n + " 0 obj\n"); yaz(icerik);
      if (akis) { yaz("\nstream\n"); yaz(akis); yaz("\nendstream"); }
      yaz("\nendobj\n");
    }
    yaz("%PDF-1.4\n%\xe2\xe3\xcf\xd3\n");
    var n = sayfalar.length;
    var kids = []; for (var s = 0; s < n; s++) kids.push((3 + s * 3) + " 0 R");
    nesne(1, "<< /Type /Catalog /Pages 2 0 R >>");
    nesne(2, "<< /Type /Pages /Kids [" + kids.join(" ") + "] /Count " + n + " >>");
    sayfalar.forEach(function (jpg, s) {
      var pid = 3 + s * 3, cid = pid + 1, iid = pid + 2;
      nesne(pid, "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 " + sayfaG + " " + sayfaY + "] /Resources << /XObject << /Im0 " + iid + " 0 R >> >> /Contents " + cid + " 0 R >>");
      var ic = "q " + sayfaG + " 0 0 " + sayfaY + " 0 0 cm /Im0 Do Q";
      nesne(cid, "<< /Length " + ic.length + " >>", ic);
      nesne(iid, "<< /Type /XObject /Subtype /Image /Width " + cv.width + " /Height " + dilimY + " /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length " + jpg.length + " >>", jpg);
    });
    var xref = uzunluk; var toplam = 2 + n * 3;
    var x = "xref\n0 " + (toplam + 1) + "\n0000000000 65535 f \n";
    for (var q = 1; q <= toplam; q++) x += String(ofs[q]).padStart(10, "0") + " 00000 n \n";
    x += "trailer\n<< /Size " + (toplam + 1) + " /Root 1 0 R >>\nstartxref\n" + xref + "\n%%EOF\n";
    yaz(x);
    return new Blob(parcalar, { type: "application/pdf" });
  }

  function pdfYazdirPenceresi() {
    var govde = ttBelgeGovde(); if (!govde) return;
    var w = window.open("", "_blank");
    if (!w) { window.print(); return; }
    w.document.write("<!doctype html><html lang='tr'><head><meta charset='utf-8'><title>" + ttDosyaAdi("pdf").replace(/\.pdf$/, "") + "</title><style>@page{size:A4;margin:1.6cm}" + TT_BELGE_CSS + "</style></head><body>" + govde + "<p style='font-size:9pt;color:#555'>PDF olarak kaydetmek için yazdırma ekranında hedef olarak <b>PDF olarak kaydet</b> seçiniz.</p></body></html>");
    w.document.close();
    setTimeout(function () { try { w.focus(); w.print(); } catch (e) {} }, 400);
  }
  function pdfIndir() {
    var govde = ttBelgeGovde(); if (!govde) return;
    if (ORTAM === "masaustu") {
      fetch("/api/takip-talebi-pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ html: govde, css: TT_BELGE_CSS, ad: ttDosyaAdi("pdf") }) })
        .then(function (r) { if (!r.ok) throw new Error("PDF " + r.status); return r.blob(); })
        .then(function (b) { ttIndirBlob(b, ttDosyaAdi("pdf")); })
        .catch(function () { pdfYazdirPenceresi(); });
      return;
    }
    ttMobilPdfUret().then(function (b) { ttIndirBlob(b, ttDosyaAdi("pdf")); }).catch(function () { pdfYazdirPenceresi(); });
  }

  function yazdir() {
    var k = document.getElementById("ttKart"); if (!k) return;
    var w = window.open("", "_blank");
    if (!w) { window.print(); return; }
    w.document.write("<!doctype html><html lang=\"tr\"><head><meta charset=\"utf-8\"><title>Takip Talebi Önizlemesi</title><style>" + CSS.replace(/@media print\{[\s\S]*$/, "") + "body{font-family:Arial,sans-serif;padding:16px}.ttDugmeler,.ttGemini{display:none}</style></head><body>" + k.outerHTML + "</body></html>");
    w.document.close();
    setTimeout(function () { try { w.focus(); w.print(); } catch (e) {} }, 300);
  }

  root.TTOnizleme = { goster: goster, cozumle: cozumle, tekrarKontrol: function () { kontrol(); }, yazdir: yazdir, wordIndir: wordIndir, pdfIndir: pdfIndir, istem: istem, sonGemini: null, ortam: ORTAM };
})(typeof window !== "undefined" ? window : globalThis);
