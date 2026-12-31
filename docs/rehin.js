/* Mobil PWA v20 — İpotek & Rehin Takibi (Örnek 6 / 8 / 9). Kodlar: 2026 exchange.dtd + KodluBilgilerData.xml */
(function (global) {
  "use strict";
  const $ = function (s) { return document.querySelector(s); };
  const esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  const escXml = function (s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); };
  const trSayi = function (n) { return Number(n || 0).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); };
  const sayiCoz = function (v) {
    if (v == null || v === "") return 0;
    if (typeof v === "number") return isFinite(v) ? v : 0;
    let s = String(v).trim().replace(/TL|₺/g, "");
    if (!s) return 0;
    if (s.includes(",") && s.includes(".")) s = s.lastIndexOf(",") > s.lastIndexOf(".") ? s.replace(/\./g, "").replace(",", ".") : s.replace(/,/g, "");
    else if (s.includes(",")) s = s.replace(",", ".");
    const n = parseFloat(s);
    return isFinite(n) ? n : 0;
  };
  const yuvarla = function (x) { return Math.round((Number(x || 0) + 1e-12) * 100) / 100; };
  function tarihTr(d) { return String(d.getDate()).padStart(2, "0") + "/" + String(d.getMonth() + 1).padStart(2, "0") + "/" + d.getFullYear(); }
  const MODLAR = {
    ipotek_ilamli: { ad: "İpoteğin Paraya Çevrilmesi - İlamlı (Örnek 6 / İİK m. 149-150/ı)", kisa: "İpotek İlamlı", tur: "ipotek", ilamli: true, takipTuru: "0", takipYolu: "3", takipSekli: "0", kalemKod: "7172", kalemAdi: "Asıl Alacak", a48: "Rehnin Paraya Çevrilmesi (İpoteğin Paraya Çevrilmesi - İlamlı, İcra Emri)" },
    ipotek_ilamsiz: { ad: "İpoteğin Paraya Çevrilmesi - İlamsız (Örnek 9 / İİK m. 148)", kisa: "İpotek İlamsız", tur: "ipotek", ilamli: false, takipTuru: "1", takipYolu: "2", takipSekli: "0", kalemKod: "1", kalemAdi: "Rehin Asıl Alacağı", a48: "Rehnin Paraya Çevrilmesi (İpoteğin Paraya Çevrilmesi - İlamsız, Ödeme Emri)" },
    tasinir_ilamsiz: { ad: "Taşınır Rehninin Paraya Çevrilmesi - İlamsız (Örnek 8 / İİK m. 145)", kisa: "Taşınır Rehni İlamsız", tur: "tasinir", ilamli: false, takipTuru: "1", takipYolu: "2", takipSekli: "1", kalemKod: "1", kalemAdi: "Rehin Asıl Alacağı", a48: "Rehnin Paraya Çevrilmesi (Taşınır Rehninin Paraya Çevrilmesi - İlamsız, Ödeme Emri)" },
    tasinir_ilamli: { ad: "Taşınır Rehninin Paraya Çevrilmesi - İlamlı (Örnek 6 / İİK m. 150/h)", kisa: "Taşınır Rehni İlamlı", tur: "tasinir", ilamli: true, takipTuru: "0", takipYolu: "3", takipSekli: "0", kalemKod: "7172", kalemAdi: "Asıl Alacak", a48: "Rehnin Paraya Çevrilmesi (Taşınır Rehninin Paraya Çevrilmesi - İlamlı, İcra Emri)" }
  };
  const ALANLAR = ["il", "ilce", "mahalle", "ada", "parsel", "bagimsiz_bolum", "tapu_mudurlugu", "ipotek_tarihi", "yevmiye_no", "ipotek_derecesi", "ipotek_turu", "ipotek_bedeli", "hesap_ozeti_tarihi",
    "rehin_turu", "plaka", "sasi_no", "motor_no", "tescil_no", "rehin_tarihi", "rehin_bedeli", "rehin_aciklama", "ucuncu_kisi_ad", "ucuncu_kisi_kimlik", "ucuncu_kisi_adres", "sonraki_rehin_hakki", "dayanak_aciklama"];
  const st = { mod: "ipotek_ilamsiz", kalemler: [{ aciklama: "Rehin/İpotek Asıl Alacağı", tutar: "", faiz_turu: "yasal", faiz_baslangic: "", secili: true }], bv: [] };
  function ic() { return (global.UYAP_EK && global.UYAP_EK._ic) || {}; }
  function val(a) { const el = $("#mr_" + a); return el ? String(el.value || "").trim() : ""; }
  function bilgi() {
    const o = { mod: st.mod };
    ALANLAR.forEach(function (a) { o[a] = val(a); });
    o.ucuncu_kisi_taraf = !!($("#mr_ucuncu_taraf") && $("#mr_ucuncu_taraf").checked);
    return o;
  }
  function konuMetni(mod, b) {
    const mb = MODLAR[mod] || MODLAR.ipotek_ilamsiz, p = [];
    let metin;
    if (mb.tur === "ipotek") {
      const yer = [b.il, b.ilce, b.mahalle].filter(Boolean).join(" ");
      if (yer) p.push(yer);
      if (b.ada) p.push("Ada: " + b.ada);
      if (b.parsel) p.push("Parsel: " + b.parsel);
      if (b.bagimsiz_bolum) p.push("Bağımsız Bölüm: " + b.bagimsiz_bolum);
      if (b.tapu_mudurlugu) p.push("Tapu Müdürlüğü: " + b.tapu_mudurlugu);
      const ip = [];
      if (b.ipotek_tarihi) ip.push("İpotek Tarihi: " + b.ipotek_tarihi);
      if (b.yevmiye_no) ip.push("Yevmiye No: " + b.yevmiye_no);
      if (b.ipotek_derecesi) ip.push("Derece/Sıra: " + b.ipotek_derecesi);
      if (b.ipotek_turu) ip.push("İpotek Türü: " + b.ipotek_turu);
      if (sayiCoz(b.ipotek_bedeli) > 0) ip.push("İpotek Bedeli: " + trSayi(sayiCoz(b.ipotek_bedeli)) + " TL");
      metin = (p.length ? "İpotekli Taşınmaz: " + p.join(", ") : "İpotekli Taşınmaz") + (ip.length ? "; " + ip.join(", ") : "");
    } else {
      if (b.plaka) p.push("Plaka: " + b.plaka);
      if (b.sasi_no) p.push("Şasi No: " + b.sasi_no);
      if (b.motor_no) p.push("Motor No: " + b.motor_no);
      if (b.tescil_no) p.push("Rehin Sicil/Tescil No: " + b.tescil_no);
      if (b.rehin_tarihi) p.push("Rehin Tarihi: " + b.rehin_tarihi);
      if (sayiCoz(b.rehin_bedeli) > 0) p.push("Rehin Bedeli: " + trSayi(sayiCoz(b.rehin_bedeli)) + " TL");
      if (b.rehin_aciklama) p.push(b.rehin_aciklama);
      metin = "Rehinli Taşınır (" + (b.rehin_turu || "Taşınır Rehni") + ")" + (p.length ? ": " + p.join(", ") : "");
    }
    if (b.ucuncu_kisi_ad) {
      metin += "; Üçüncü Kişi " + (mb.tur === "ipotek" ? "İpotek Veren/Malik" : "Rehin Veren/Malik") + ": " + b.ucuncu_kisi_ad;
      if (b.ucuncu_kisi_kimlik) metin += " (T.C./VKN: " + b.ucuncu_kisi_kimlik + ")";
    }
    if (b.sonraki_rehin_hakki) metin += "; Sonra gelen rehin hakkı sahibi: " + b.sonraki_rehin_hakki;
    return metin;
  }
  function hesapla() {
    const b = bilgi(), mb = MODLAR[st.mod], I = ic();
    const takip = ($("#takipTarihi") && $("#takipTarihi").value) || tarihTr(new Date());
    let anapara = 0, faiz = 0;
    const satirlar = st.kalemler.map(function (k, i) {
      const t = yuvarla(sayiCoz(k.tutar));
      const secili = k.secili !== false;
      const fd = (secili && t > 0 && I.mfKademeliFaizDetay) ? I.mfKademeliFaizDetay(k, t, k.faiz_baslangic, takip, k.faiz_turu || "yasal", k.ozel_oran) : { faiz: 0, dokum: [] };
      if (secili && t > 0) { anapara = yuvarla(anapara + t); faiz = yuvarla(faiz + (fd.faiz || 0)); }
      return { i: i, aciklama: k.aciklama || "Rehin/İpotek Asıl Alacağı", tutar: t, faiz: fd.faiz || 0, dokum: fd.dokum || [], bas: k.faiz_baslangic || "", ft: fd.ft || k.faiz_turu || "yasal", secili: secili };
    });
    const toplam = yuvarla(anapara + faiz);
    const kirmizi = [], sari = [];
    if (anapara <= 0) kirmizi.push("Geçerli tutara sahip en az bir alacak kalemi girilmelidir.");
    if (mb.tur === "ipotek") {
      if (!(b.ada && b.parsel)) sari.push("İpotekli taşınmazın ada ve parsel bilgisi eksik; tapu kaydından kontrol edin.");
      if (/limit|üst|ust/i.test(b.ipotek_turu || "")) {
        sari.push("Üst sınır (limit) ipoteğinde toplam talep ipotek limitini aşamaz; İİK m. 150/ı hesap özeti ihtarı varsa ekleyin.");
        const lim = sayiCoz(b.ipotek_bedeli);
        if (lim > 0 && toplam > lim) kirmizi.push("Toplam talep (" + trSayi(toplam) + " TL) üst sınır ipotek limitini (" + trSayi(lim) + " TL) aşıyor.");
      }
    } else if (!(b.plaka || b.sasi_no || b.tescil_no || b.rehin_aciklama)) {
      sari.push("Rehinli taşınırın plaka/şasi veya rehin tescil bilgisi girilmedi.");
    }
    if (b.ucuncu_kisi_ad && !b.ucuncu_kisi_taraf) sari.push("Üçüncü kişi malik var: İİK m. 146/149 gereği ona da ödeme/icra emri gönderilir; 'taraf olarak ekle' seçeneğini işaretleyin veya borçlulara ekleyin.");
    return { b: b, mb: mb, takip: takip, satirlar: satirlar, anapara: anapara, faiz: faiz, toplam: toplam, kirmizi: kirmizi, sari: sari, konu: konuMetni(st.mod, b) };
  }
  function bvGonder() {
    if (global.UYAP_KV) return global.UYAP_KV.etkin("rehin");
    const T = global.UYAP_TEBLIGAT;
    if (T && T.muhatabi("rehin") === "borclu") return [];
    return st.bv || [];
  }
  function xmlUret() {
    const h = hesapla(), mb = h.mb, b = h.b, I = ic();
    const aktif = h.satirlar.filter(function (k) { return k.secili && k.tutar > 0; });
    if (!aktif.length) throw new Error("En az bir alacak kalemi girin.");
    const t = I.ortakTaraflariAl ? I.ortakTaraflariAl() : { vekil: {}, alacakli: {}, borclular: [] };
    const borclular = (t.borclular || []).slice();
    if (b.ucuncu_kisi_taraf && b.ucuncu_kisi_ad && !borclular.some(function (x) { return String(x.ad || "").toLocaleUpperCase("tr-TR") === b.ucuncu_kisi_ad.toLocaleUpperCase("tr-TR"); })) {
      const kurum = /(LTD|A\.Ş|ANONİM|ŞİRKET|BANK)/i.test(b.ucuncu_kisi_ad) || String(b.ucuncu_kisi_kimlik || "").length === 10;
      borclular.push({ tip: kurum ? "kurum" : "kisi", ad: b.ucuncu_kisi_ad, kimlik: b.ucuncu_kisi_kimlik || "", adres: b.ucuncu_kisi_adres || "" });
    }
    if (!borclular.length || !String(borclular[0].ad || "").trim()) throw new Error("En az bir borçlu bilgisi girin.");
    const bv = bvGonder().filter(function (v) { return v && String(v.ad_soyad || v.ad || "").trim(); });
    const bvNot = bv.length ? " (Tebligat K. m. 11 gereğince borçlu vekili Av. " + bv.map(function (v) { return String(v.ad_soyad || v.ad).trim(); }).join(", ") + " adına tebligat çıkarılması talebiyle.)" : "";
    const dayanak = b.dayanak_aciklama || ((mb.tur === "ipotek" ? "İpotek akit tablosu" : "Taşınır rehin sözleşmesi") + ((b.ipotek_tarihi || b.rehin_tarihi) ? " - " + (b.ipotek_tarihi || b.rehin_tarihi) : ""));
    const talep = dayanak + " ile temin edilen toplam " + trSayi(h.anapara) + " TL asıl alacak ve " + trSayi(h.faiz) + " TL işlemiş faiz olmak üzere toplam " + trSayi(h.toplam)
      + " TL'nin takip tarihinden itibaren işleyecek faizi, icra giderleri ve vekâlet ücreti ile birlikte tahsili, ödenmediği takdirde " + (mb.tur === "ipotek" ? "ipotekli taşınmazın" : "rehinli taşınırın") + " paraya çevrilmesi talebidir." + bvNot;
    const tv = I.xmlVekilVeTaraflar(t.vekil || {}, t.alacakli || {}, borclular, bv);
    let xml = '<?xml version="1.0" encoding="UTF-8"?>\n<exchangeData>\n  <exchangeHeader versiyon="1.2"/>\n  <dosyalar>\n';
    xml += '    <dosya id="dosya_1" dosyaTipi="Genel İcra Dairesi" dosyaTuru="0" takipTuru="' + mb.takipTuru + '" takipYolu="' + mb.takipYolu + '" takipSekli="' + mb.takipSekli + '" BK84MaddeUygulansin="H" BSMV5Uygulansin="H" BSMV15Uygulansin="H" KKDFUygulansin="H"'
      + ' dosyaBelirleyicisi="' + escXml(((t.alacakli && t.alacakli.ad) || "") + " - " + (borclular[0].ad || "") + " (" + mb.kisa + ")").slice(0, 120) + '"'
      + ' alacaklininTalepEttigiHak="' + escXml(talep.slice(0, 1000)) + '" aciklama48e9="' + escXml(mb.a48) + '" rehinIpotek15Aciklama="' + escXml(h.konu.slice(0, 900)) + '">\n';
    xml += tv.xml;
    const belgeTar = b.ipotek_tarihi || b.rehin_tarihi || h.takip;
    const no = b.yevmiye_no || b.tescil_no;
    xml += '      <digerAlacak id="diger_1" digerAlacakAciklama="' + escXml((dayanak + " - " + h.konu).slice(0, 250)) + '" tarih="' + escXml(belgeTar) + '" tutar="' + h.anapara.toFixed(2) + '"' + (no ? ' alacakNo="' + escXml(no.slice(0, 60)) + '"' : "") + ' tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası">\n';
    aktif.forEach(function (k, idx) {
      const i = idx + 1;
      const fkod = (k.ft === "ticari" || k.ft === "avans") ? "FAIZT00006" : (k.ft === "mevduat" ? "FAIZT00011" : "FAIZT00002");
      const fad = fkod === "FAIZT00006" ? "Avans Faizi (Ticari)" : (fkod === "FAIZT00011" ? "En Yüksek Banka Mevduat Faizi" : "Adi Kanuni Faiz");
      xml += '        <alacakKalemi id="kalem_' + i + '" alacakKalemKod="' + mb.kalemKod + '" alacakKalemKodTuru="1" alacakKalemAdi="' + escXml(mb.kalemAdi) + '" alacakKalemKodAciklama="' + escXml(k.aciklama.slice(0, 120)) + '" alacakKalemTutar="' + k.tutar.toFixed(2) + '" alacakKalemIlkTutar="' + k.tutar.toFixed(2) + '" tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası" aciklama="' + escXml(k.aciklama.slice(0, 250)) + '">\n';
      if (k.bas && k.ft !== "yok") xml += '          <faiz id="faiz_' + i + '" baslangicTarihi="' + escXml(k.bas) + '" faizTipKod="' + fkod + '" faizTipKodAciklama="' + fad + '" faizSureTip="2"/>\n';
      xml += '          <ref id="' + tv.aId + '" to="taraf"/>\n';
      tv.bIds.forEach(function (bid) { xml += '          <ref id="' + bid + '" to="taraf"/>\n'; });
      xml += '        </alacakKalemi>\n';
      k.i = i;
      if (I.donemFaizXml) xml += I.donemFaizXml(k, k.aciklama, tv, "        ");
    });
    xml += '        <ref id="' + tv.aId + '" to="taraf"/>\n';
    tv.bIds.forEach(function (bid) { xml += '        <ref id="' + bid + '" to="taraf"/>\n'; });
    xml += '      </digerAlacak>\n    </dosya>\n  </dosyalar>\n</exchangeData>\n';
    if (global.UYAP_BVADRES && global.UYAP_BVADRES.temizle) xml = global.UYAP_BVADRES.temizle(xml);
    return { xml: xml, dosyaAdi: "UYAP_REHIN_" + st.mod.toUpperCase() + "_" + Date.now() + ".xml", uyarilar: h.sari.slice(), ozet: { toplamAlacak: h.toplam, para: "TL" } };
  }

  function bvCiz() {
    const kap = $("#mRehinBVWrap"); if (!kap) return;
    const lst = st.bv;
    let h = '<div style="display:flex;justify-content:space-between;align-items:center;margin:6px 0"><strong>Borçlu Vekili (Tebligat K. m.11)</strong>'
      + '<button type="button" class="btn-mini" id="mrBvEkle">+ Borçlu Vekili Ekle</button></div>';
    if (!lst.length) h += '<div class="kucuk">Borçlu vekili yok (varsa + Borçlu Vekili Ekle ile ekleyebilirsiniz).</div>';
    h += lst.map(function (v, i) {
      if (global.UYAP_UETS) { const p = global.UYAP_UETS.ayir(v.adres, v.uets); v.adres = p.adres; v.uets = p.uets; }
      return '<div class="mrBvSatir" style="border:1px solid var(--cizgi);border-radius:8px;padding:8px;margin-bottom:6px;background:#fff">'
        + '<div style="display:flex;gap:6px;margin-bottom:6px"><input type="text" data-rbv="ad_soyad" data-i="' + i + '" value="' + esc(v.ad_soyad || "") + '" placeholder="Av. Ad Soyad" style="flex:1">'
        + '<button type="button" class="btn-mini" data-rbv-sil="' + i + '">Sil</button></div>'
        + '<div class="alan" style="margin-top:6px"><label>TC / VKN (varsa)</label><input type="text" data-rbv="tc" data-i="' + i + '" maxlength="11" inputmode="numeric" value="' + esc(v.tc || "") + '"></div>'
        + '<div class="izgara2"><input type="text" data-rbv="baro_sicil" data-i="' + i + '" value="' + esc(v.baro_sicil || "") + '" placeholder="Baro/Sicil No">'
        + '<input type="text" data-rbv="adres" data-i="' + i + '" value="' + esc(v.adres || "") + '" placeholder="Adres"></div>'
        + '<div class="alan" style="margin-top:6px"><label>PTT UETS Adresi</label><input type="text" data-rbv="uets" data-i="' + i + '" maxlength="25" value="' + esc(v.uets || "") + '" placeholder="Örn: 16336-33266-65275"></div></div>';
    }).join("");
    kap.querySelectorAll(".mrBvBlok").forEach(function (e) { e.remove(); });
    const blok = document.createElement("div"); blok.className = "mrBvBlok"; blok.innerHTML = h;
    kap.appendChild(blok);
    blok.querySelector("#mrBvEkle").onclick = function () { st.bv.push({ ad_soyad: "", baro_sicil: "", adres: "", uets: "" }); bvCiz(); };
    blok.querySelectorAll("[data-rbv-sil]").forEach(function (b) { b.onclick = function () { st.bv.splice(+b.dataset.rbvSil, 1); bvCiz(); if (global.UYAP_TEBLIGAT) global.UYAP_TEBLIGAT.ciz("rehin"); }; });
    blok.querySelectorAll("[data-rbv]").forEach(function (inp) { inp.addEventListener("input", function () { const v = st.bv[+inp.dataset.i]; if (v) v[inp.dataset.rbv] = inp.value; if (inp.dataset.rbv === "ad_soyad" && global.UYAP_TEBLIGAT) global.UYAP_TEBLIGAT.ciz("rehin"); }); });
    if (global.UYAP_TEBLIGAT) { try { global.UYAP_TEBLIGAT.ciz("rehin"); } catch (e) {} }
    const gizle = global.UYAP_TEBLIGAT && global.UYAP_TEBLIGAT.muhatabi("rehin") === "borclu";
    blok.style.display = gizle ? "none" : "";
  }
  // ---------- UI ----------
  function alan(a, etiket, ekstra) {
    return '<div class="alan" id="f_mr_' + a + '"><label>' + etiket + '</label>' + (ekstra || '<input type="text" id="mr_' + a + '">') + "</div>";
  }
  function kur() {
    const host = $("#ekTakiplerHost");
    if (!host || $("#mobRehinKart")) return;
    const modBtn = function (m) { return '<button type="button" class="btn' + (st.mod === m ? " btn-ana" : "") + '" data-rehin-mod="' + m + '" style="text-align:left;font-size:12.5px">' + esc(MODLAR[m].ad) + "</button>"; };
    const d = document.createElement("div");
    d.className = "kart"; d.id = "mobRehinKart"; d.style.display = "none";
    d.innerHTML = '<h2>🏠 İpotek &amp; Rehin - Rehnin Paraya Çevrilmesi</h2>'
      + '<div class="yukle-kutu sekme-yukle-kutu" id="m_rehin_yukleKutu" data-sekme="rehin" style="margin:6px 0 10px">'
      + '<div class="yukle-baslik">📥 İpotek Akit Tablosu / Tapu / Hesap Özeti / Rehin Belgesi - Çoklu Yükleme (25 sayfaya kadar)</div>'
      + '<div class="yukle-ipucu" style="font-size:12px;margin:2px 0 6px;text-align:center">Birden fazla fotoğraf ve PDF birlikte eklenebilir; dosyalar listeye eklenir, sonra birlikte okunur.</div>'
      + '<div class="yukle-btnler">'
      + '<label class="yukle-btn" for="m_rehin_kamera"><span class="ikon">📷</span><span>Kamera ile Çek</span></label>'
      + '<label class="yukle-btn" for="m_rehin_foto"><span class="ikon">🖼️</span><span>Fotoğraf Ekle</span></label>'
      + '<label class="yukle-btn" for="m_rehin_pdf"><span class="ikon">📄</span><span>PDF Ekle</span></label></div>'
      + '<input type="file" id="m_rehin_kamera" accept="image/*" capture="environment" class="dosya-gizli" aria-label="Kamera ile Fotoğraf Çek">'
      + '<input type="file" id="m_rehin_foto" accept="image/*" multiple class="dosya-gizli" aria-label="Fotoğraf Ekle">'
      + '<input type="file" id="m_rehin_pdf" accept="application/pdf,.pdf" multiple class="dosya-gizli" aria-label="PDF Ekle">'
      + '<div class="kuyruk-wrap" id="m_rehin_kuyrukWrap" style="display:none"><div class="kuyruk-ust"><span id="m_rehin_kuyrukSayi">Eklenen Belgeler (0)</span>'
      + '<button type="button" class="kuyruk-temizle" id="m_rehin_kuyrukTemizle">Listeyi Temizle</button></div><div class="kuyruk-liste" id="m_rehin_kuyrukListe"></div>'
      + '<button type="button" class="btn btn-ana" id="m_rehin_kuyrukOkuBtn" style="width:100%">🔍 Eklenen Belgeleri Oku (0 dosya)</button></div></div>'
      + '<div id="mobRehinDurum" class="kucuk" style="font-size:12.5px;margin-bottom:6px">Belge yükleyin veya bilgileri elle girin. Okunamayan alanlar işaretlenir, tahmin yapılmaz.</div>'
      + '<div id="mobRehinEksik"></div>'
      + '<div style="display:grid;gap:6px;margin:6px 0" id="mrModlar">' + Object.keys(MODLAR).map(modBtn).join("") + "</div>"
      + '<div class="uyari-kutu bilgi" style="font-size:12.5px">⚖️ <b>İİK m. 45:</b> Rehinle temin edilmiş alacakta önce rehnin paraya çevrilmesi yoluyla takip yapılır. <b>Üst sınır (limit) ipoteği:</b> toplam talep ipotek limitini aşamaz; İİK m. 150/ı hesap özeti ihtarı varsa ekleyin.</div>'
      + '<div id="mobRehinUyari"></div>'
      + '<h3 style="font-size:14px;margin:8px 0 4px">Rehin / İpotek Konusu Bilgileri</h3>'
      + '<div class="izgara2" id="mrIpotek">' + alan("il", "İl") + alan("ilce", "İlçe") + alan("mahalle", "Mahalle / Köy") + alan("ada", "Ada") + alan("parsel", "Parsel") + alan("bagimsiz_bolum", "Bağımsız Bölüm")
      + alan("tapu_mudurlugu", "Tapu Müdürlüğü") + alan("ipotek_tarihi", "İpotek Tarihi", '<input type="text" id="mr_ipotek_tarihi" placeholder="GG/AA/YYYY">') + alan("yevmiye_no", "Yevmiye No") + alan("ipotek_derecesi", "İpotek Derecesi / Sırası")
      + alan("ipotek_turu", "İpotek Türü", '<select id="mr_ipotek_turu"><option value="">Seçiniz</option><option value="Anapara İpoteği">Anapara İpoteği</option><option value="Üst Sınır (Limit) İpoteği">Üst Sınır (Limit) İpoteği</option></select>')
      + alan("ipotek_bedeli", "İpotek Bedeli (TL)") + alan("hesap_ozeti_tarihi", "Hesap Özeti / İhtar Tarihi (İİK m. 150/ı)", '<input type="text" id="mr_hesap_ozeti_tarihi" placeholder="GG/AA/YYYY">') + "</div>"
      + '<div class="izgara2" id="mrTasinir" style="display:none">' + alan("rehin_turu", "Rehin Türü", '<select id="mr_rehin_turu"><option value="Araç Rehni">Araç Rehni</option><option value="Ticari İşletme Rehni">Ticari İşletme Rehni</option><option value="Diğer Menkul">Diğer Menkul</option></select>')
      + alan("plaka", "Plaka") + alan("sasi_no", "Şasi No") + alan("motor_no", "Motor No") + alan("tescil_no", "Rehin Sicil / Noter / TARES Tescil No") + alan("rehin_tarihi", "Rehin Tarihi", '<input type="text" id="mr_rehin_tarihi" placeholder="GG/AA/YYYY">')
      + alan("rehin_bedeli", "Rehin Bedeli (TL)") + alan("rehin_aciklama", "Rehinli Malın Açıklaması") + "</div>"
      + '<div class="izgara2">' + alan("ucuncu_kisi_ad", "Üçüncü Kişi İpotek/Rehin Veren (varsa)") + alan("ucuncu_kisi_kimlik", "Üçüncü Kişi T.C. / VKN") + alan("ucuncu_kisi_adres", "Üçüncü Kişi Adresi") + alan("sonraki_rehin_hakki", "Sonra Gelen Rehin Hakkı Sahibi (varsa)") + "</div>"
      + '<label style="display:block;font-size:12.5px;margin:4px 0"><input type="checkbox" id="mr_ucuncu_taraf"> Üçüncü kişi maliki borçlu olarak XML\'e taraf ekle (İİK m. 146/149)</label>'
      + alan("dayanak_aciklama", "Dayanak Açıklaması")
      + '<div class="kucuk" id="mrKonu" style="font-size:12px;margin:4px 0"></div>'
      + '<div style="display:flex;justify-content:space-between;align-items:center;margin:8px 0 4px"><strong>Alacak Kalemleri</strong><button type="button" class="btn-mini" id="mrKalemEkle">+ Alacak Kalemi Ekle</button></div>'
      + '<div id="mRehinKalemListe"></div><div id="mrOzet" style="font-weight:700;font-size:13px;margin-top:6px"></div>'
      + '<div id="mRehinBVWrap" style="margin-top:8px"></div>';
    host.appendChild(d);
    d.addEventListener("input", function () { cizUyari(); });
    d.addEventListener("change", function () { cizUyari(); });
    d.querySelectorAll("[data-rehin-mod]").forEach(function (b) { b.onclick = function () { modSec(b.dataset.rehinMod); }; });
    $("#mrKalemEkle").onclick = function () { st.kalemler.push({ aciklama: "Alacak " + (st.kalemler.length + 1), tutar: "", faiz_turu: "yasal", faiz_baslangic: "", secili: true }); kalemCiz(); };
    kalemCiz();
    modSec(st.mod);
  }
  function modSec(m) {
    if (!MODLAR[m]) return;
    st.mod = m;
    document.querySelectorAll("#mrModlar [data-rehin-mod]").forEach(function (b) { b.classList.toggle("btn-ana", b.dataset.rehinMod === m); });
    const ip = MODLAR[m].tur === "ipotek";
    if ($("#mrIpotek")) $("#mrIpotek").style.display = ip ? "" : "none";
    if ($("#mrTasinir")) $("#mrTasinir").style.display = ip ? "none" : "";
    cizUyari();
  }
  function kalemCiz() {
    const el = $("#mRehinKalemListe"); if (!el) return;
    el.innerHTML = st.kalemler.map(function (k, i) {
      return '<div style="border:1px solid var(--cizgi);border-radius:8px;padding:8px;margin-bottom:6px;background:#fff">'
        + '<div style="display:flex;gap:6px"><input type="checkbox" data-rk="' + i + '" data-f="secili" ' + (k.secili !== false ? "checked" : "") + '><input type="text" data-rk="' + i + '" data-f="aciklama" value="' + esc(k.aciklama || "") + '" style="flex:1" placeholder="Açıklama">'
        + '<button type="button" class="btn-mini" data-rk-sil="' + i + '">Sil</button></div>'
        + '<div class="izgara2" style="margin-top:6px"><input type="text" inputmode="decimal" data-rk="' + i + '" data-f="tutar" value="' + esc(k.tutar || "") + '" placeholder="Tutar (TL)">'
        + '<select data-rk="' + i + '" data-f="faiz_turu"><option value="yasal"' + (k.faiz_turu === "yasal" ? " selected" : "") + '>Yasal</option><option value="ticari"' + (k.faiz_turu === "ticari" ? " selected" : "") + '>Ticari Avans</option><option value="mevduat"' + (k.faiz_turu === "mevduat" ? " selected" : "") + '>Mevduat</option><option value="yok"' + (k.faiz_turu === "yok" ? " selected" : "") + '>Faizsiz</option></select></div>'
        + '<div class="alan" style="margin-top:6px"><label>Faiz Başlangıç</label><input type="text" data-rk="' + i + '" data-f="faiz_baslangic" value="' + esc(k.faiz_baslangic || "") + '" placeholder="GG/AA/YYYY"></div></div>';
    }).join("");
    el.querySelectorAll("[data-rk]").forEach(function (inp) {
      inp.addEventListener(inp.tagName === "SELECT" || inp.type === "checkbox" ? "change" : "input", function () {
        const k = st.kalemler[+inp.dataset.rk];
        k[inp.dataset.f] = inp.type === "checkbox" ? inp.checked : inp.value;
        cizUyari();
      });
    });
    el.querySelectorAll("[data-rk-sil]").forEach(function (b) { b.onclick = function () { st.kalemler.splice(+b.dataset.rkSil, 1); kalemCiz(); cizUyari(); }; });
    cizUyari();
  }
  function cizUyari() {
    if (!$("#mobRehinKart")) return;
    const h = hesapla();
    const u = $("#mobRehinUyari");
    if (u) u.innerHTML = h.kirmizi.map(function (m) { return '<div class="uyari-kutu kirmizi">🚨 ' + esc(m) + "</div>"; }).join("") + h.sari.map(function (m) { return '<div class="uyari-kutu sari">⚠️ ' + esc(m) + "</div>"; }).join("");
    if ($("#mrOzet")) $("#mrOzet").textContent = "Asıl Alacak: " + trSayi(h.anapara) + " TL · İşlemiş Faiz: " + trSayi(h.faiz) + " TL · Genel Toplam: " + trSayi(h.toplam) + " TL";
    if ($("#mrKonu")) $("#mrKonu").textContent = "Takip talebi 5 nolu alan (rehinIpotek15Aciklama): " + h.konu;
  }
  function sekmeDegisti(tur) {
    kur();
    const k = $("#mobRehinKart"); if (k) k.style.display = tur === "rehin" ? "block" : "none";
    if (tur === "rehin") {
      const evrakKart = $("#evrakListesi") ? $("#evrakListesi").closest(".kart") : null;
      if (evrakKart) evrakKart.style.display = "none";
      if ($("#paraKurSatir")) $("#paraKurSatir").style.display = "none";
      if (global.UYAP_TEBLIGAT) { try { global.UYAP_TEBLIGAT.ciz("rehin"); } catch (e) {} }
      bvCiz();
      cizUyari();
    }
  }
  async function belgeOku(files) {
    kur();
    const durumEl = $("#ocrDurum");
    if (durumEl) durumEl.innerHTML = '<div class="uyari-kutu bilgi">Belge okunuyor (Gemini)…</div>';
    try {
      const I = ic();
      const prompt = 'İpotek/rehin belgelerini (ipotek akit tablosu, tapu kaydı, ihtarname, hesap özeti, araç rehin sözleşmesi, taşınır rehin belgesi) oku ve SADECE JSON döndür: {"belge_turu":"","onerilen_mod":"ipotek_ilamli|ipotek_ilamsiz|tasinir_ilamsiz|tasinir_ilamli","alacakli":{"ad":"","tc_vkn":"","adres":"","uets":""},"borclu":{"ad":"","tc_vkn":"","adres":"","uets":""},"borclu_vekilleri":[{"ad_soyad":"","adres":"","uets":""}],"il":"","ilce":"","mahalle":"","ada":"","parsel":"","bagimsiz_bolum":"","tapu_mudurlugu":"","ipotek_tarihi":"","yevmiye_no":"","ipotek_derecesi":"","ipotek_turu":"","ipotek_bedeli":0,"rehin_turu":"","plaka":"","sasi_no":"","motor_no":"","tescil_no":"","rehin_tarihi":"","rehin_bedeli":0,"rehin_aciklama":"","ucuncu_kisi_ad":"","ucuncu_kisi_kimlik":"","sonraki_rehin_hakki":"","hesap_ozeti_tarihi":"","dayanak_aciklama":"","kalemler":[{"aciklama":"","tutar":0,"faiz_turu":"yasal","faiz_baslangic":""}],"okunamayan_alanlar":[],"tereddut_sorulari":[]}';
      const v = await I.geminiOku(files, prompt);
      if (v.onerilen_mod && MODLAR[v.onerilen_mod]) modSec(v.onerilen_mod);
      ALANLAR.forEach(function (a) { const el = $("#mr_" + a); if (el && v[a] !== undefined && v[a] !== null && String(v[a]).trim() !== "" && v[a] !== 0) el.value = v[a]; });
      if (Array.isArray(v.kalemler) && v.kalemler.length) { st.kalemler = v.kalemler.map(function (x) { return Object.assign({ secili: true }, x); }); kalemCiz(); }
      if (Array.isArray(v.borclu_vekilleri) && v.borclu_vekilleri.length) {
        st.bv = v.borclu_vekilleri.map(function (x) { return typeof x === "string" ? { ad_soyad: x } : Object.assign({ ad_soyad: "" }, x); });
        if (global.UYAP_TEBLIGAT) global.UYAP_TEBLIGAT.ocr("rehin", true);
      }
      const br = global.UYAP_BRIDGE;
      if (br && br.setIlkBorclu && v.borclu && v.borclu.ad) { try { const mevcut = br.borclularTopla ? br.borclularTopla() : []; if (!mevcut.length || !mevcut[0].ad) br.setIlkBorclu({ ad: v.borclu.ad, kimlik: v.borclu.tc_vkn || "", adres: v.borclu.adres || "", uets: v.borclu.uets || "" }); } catch (e) {} }
      if (v.alacakli && v.alacakli.ad && $("#al_ad") && !$("#al_ad").value.trim()) {
        $("#al_ad").value = v.alacakli.ad;
        if ($("#al_kimlik") && v.alacakli.tc_vkn) $("#al_kimlik").value = v.alacakli.tc_vkn;
        if ($("#al_adres") && v.alacakli.adres) $("#al_adres").value = v.alacakli.adres;
        if ($("#al_uets") && v.alacakli.uets) $("#al_uets").value = v.alacakli.uets;
      }
      const harita = {}; ALANLAR.forEach(function (a) { harita[a] = "f_mr_" + a; });
      if (I.okunamadiKutusuCiz) I.okunamadiKutusuCiz("mobRehinEksik", harita, v.okunamayan_alanlar, v.tereddut_sorulari);
      if (durumEl) durumEl.innerHTML = '<div class="uyari-kutu ok">Belge okundu (' + esc(v.belge_turu || "İpotek/Rehin") + '). Okunamayan alanları mutlaka kontrol edin.</div>';
      bvCiz();
      cizUyari();
    } catch (e) {
      if (durumEl) durumEl.innerHTML = '<div class="uyari-kutu kirmizi">Belge okunamadı: ' + esc(e.message) + "</div>";
    }
  }
  function mfKur() {
    const M = global.UYAP_MANUEL_FAIZ, I = ic();
    if (!M || !I.mfEkSatir || global.__mfRehin) return;
    global.__mfRehin = true;
    M.kaydet("rehin", {
      kapId: "mfPanelRehin", sonra: "#mRehinKalemListe",
      gorunur: function () { return !!(global.UYAP_BRIDGE && global.UYAP_BRIDGE.getTur() === "rehin"); },
      satirlar: function () { return st.kalemler.map(function (k) { return I.mfEkSatir(k, k.aciklama || "Alacak", I.mfMobTakip()); }); },
      degistir: function (i, alan, v) { I.mfEkDegistir(st.kalemler, i, alan, v, function () { kalemCiz(); }); }
    });
  }
  global.UYAP_REHIN = { v140Kalemler: function () { return st.kalemler || []; }, xmlUret: xmlUret, belgeOku: belgeOku, sekmeDegisti: sekmeDegisti, hesapla: hesapla, borcluVekilleri: function () { return st.bv; }, modAdi: function () { return MODLAR[st.mod].ad; }, kirmizi: function () { return hesapla().kirmizi; }, kur: kur };
  if (typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", function () { setTimeout(function () { kur(); mfKur(); }, 700); });
    setTimeout(function () { kur(); mfKur(); }, 1500);
  }
})(typeof window !== "undefined" ? window : globalThis);
