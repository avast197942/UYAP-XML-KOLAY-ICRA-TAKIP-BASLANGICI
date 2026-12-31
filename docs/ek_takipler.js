/* UYAP Ek Takipler (Kira Örnek 7/13/14, Nafaka & Çocuk Teslimi ADM, Genel Haciz Örnek 7)
 * + Global Takip Talebi Önizleme & Kontrol + Bono/Çek Standardı Okunamayan Alan Uyarısı
 * %100 Cihazda (Client-Side) Çalışır.
 */
(function (global) {
  "use strict";

  const $ = function (s) { return document.querySelector(s); };
  const esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  const escXml = function (s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); };
  const trSayi = function (n) { return Number(n || 0).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); };
  const sayiCoz = function (v) {
    if (v == null || v === "") return 0;
    if (typeof v === "number") return isFinite(v) ? v : 0;
    let s = String(v).trim().replace(/TL|₺|\s/g, "");
    if (!s) return 0;
    if (s.includes(",") && s.includes(".")) s = s.lastIndexOf(",") > s.lastIndexOf(".") ? s.split(".").join("").replace(",", ".") : s.replace(/,/g, "");
    else if (s.includes(",")) s = s.replace(",", ".");
    const n = parseFloat(s);
    return isFinite(n) ? n : 0;
  };
  const yuvarla = function (x) { return Math.round((Number(x || 0) + 1e-12) * 100) / 100; };

  function tarihCoz(s) {
    if (!s) return null;
    const m = String(s).trim().match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/);
    if (!m) return null;
    const d = new Date(parseInt(m[3], 10), parseInt(m[2], 10) - 1, parseInt(m[1], 10));
    return isNaN(d.getTime()) ? null : d;
  }
  function tarihTr(d) {
    if (!d) return "";
    return String(d.getDate()).padStart(2, "0") + "/" + String(d.getMonth() + 1).padStart(2, "0") + "/" + d.getFullYear();
  }
  function ayEkle(d, ay) {
    const dt = new Date(d.getFullYear(), d.getMonth() + ay, 1);
    const maxG = new Date(dt.getFullYear(), dt.getMonth() + 1, 0).getDate();
    dt.setDate(Math.min(d.getDate(), maxG));
    return dt;
  }
  function gunFarki(d1, d2) { return Math.round((d2.getTime() - d1.getTime()) / 86400000); }

  const YASAL_TABLO = [
    [new Date(2006, 0, 1), 9.0],
    [new Date(2024, 5, 1), 24.0],
    [new Date(2026, 6, 31), 31.0],
    [new Date(2027, 0, 1), 29.4],
  ];
  const AVANS_TABLO = [
    [new Date(2024, 0, 1), 44.25],
    [new Date(2025, 0, 1), 49.25],
    [new Date(2026, 0, 1), 43.25],
  ];

  function kademeliFaizDetay(anapara, basStr, sonStr, tur, ozel) {
    const D = global.UYAP_DONEMSEL;
    if (!D) return { faiz: 0, dokum: [], son_oran: 0 };
    const ft = String(tur || "yasal").toLowerCase();
    if (anapara <= 0 || ft === "yok") return { faiz: 0, dokum: [], son_oran: 0 };
    return D.hesapla(anapara, ft, basStr, sonStr, (ozel && Number(ozel) > 0) ? { sabitOran: Number(ozel) } : {});
  }
  // Mobil v17: Manuel İşlemiş Faiz sekmesi — satır bazında faiz türü, sabit oran, elle TL tutar
  function mfKademeliFaizDetay(k, anapara, basStr, sonStr, tur, ozel) {
    const M = global.UYAP_MANUEL_FAIZ, D = global.UYAP_DONEMSEL;
    const secim = (k && k.faiz_secim) || "";
    let ft = tur, oz = ozel;
    const mo = k ? sayiCoz(k.manuel_oran) : NaN;
    if (secim === "sabit" && mo > 0) oz = mo;
    else if (["ticari", "yasal", "mevduat", "yok"].indexOf(secim) >= 0) { ft = secim; oz = null; }
    const fd = kademeliFaizDetay(anapara, basStr, sonStr, ft, oz);
    const mtStr = k ? String(k.manuel_islemis_faiz == null ? "" : k.manuel_islemis_faiz).trim() : "";
    if (mtStr !== "" && ft !== "yok" && basStr && tarihCoz(basStr)) {
      const hedef = yuvarla(Math.max(0, sayiCoz(mtStr) || 0));
      let dk = fd.dokum || [];
      if (dk.length && M) dk = M.dokumOlcekle(dk, hedef);
      else if (hedef > 0) dk = [{ bas: basStr, son: sonStr, gun: 0, oran: fd.son_oran || 0, faiz: hedef }];
      else dk = [];
      return Object.assign({}, fd, { faiz: hedef, dokum: dk, ft: ft });
    }
    return Object.assign({}, fd, { ft: ft });
  }
  function donemFaizXml(k, ad, tv, indent) {
    const D = global.UYAP_DONEMSEL;
    let x = "";
    (k.dokum || []).forEach(function (d, di) {
      if (!(Number(d.faiz) > 0)) return;
      const ack = D ? D.donemAciklama(ad, d) : (ad + " İşlemiş Faizi (" + d.bas + " - " + d.son + ")");
      x += indent + '<alacakKalemi id="kalem_faiz_' + k.i + '_' + (di + 1) + '" alacakKalemKod="7182" alacakKalemKodTuru="2" alacakKalemAdi="Geçmiş Gün Faizi" alacakKalemKodAciklama="' + escXml(ack) + '" alacakKalemTutar="' + Number(d.faiz).toFixed(2) + '" alacakKalemIlkTutar="' + Number(d.faiz).toFixed(2) + '" tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası" aciklama="' + escXml(ack) + '">\n';
      x += indent + '  <ref id="' + tv.aId + '" to="taraf"/>\n';
      tv.bIds.forEach(function (bid) { x += indent + '  <ref id="' + bid + '" to="taraf"/>\n'; });
      x += indent + '</alacakKalemi>\n';
    });
    return x;
  }
  function dokumOnizlemeHtml(dokum) {
    const D = global.UYAP_DONEMSEL;
    if (!D || !dokum || !dokum.length) return "";
    return '<ul style="margin:3px 0 3px 14px;padding:0;font-size:11.5px">' + dokum.map(function (d) { return '<li>' + esc(d.bas) + ' - ' + esc(d.son) + ' arası <b>' + D.oranTr(d.oran) + '</b> — işlemiş faiz: <b>' + trSayi(d.faiz) + ' TL</b> (' + d.gun + ' gün)</li>'; }).join("") + '</ul>';
  }
  function kademeliFaiz(anapara, basStr, sonStr, tur) {
    if (anapara <= 0 || tur === "yok") return 0;
    const bas = tarihCoz(basStr), son = tarihCoz(sonStr) || new Date();
    if (!bas || bas >= son) return 0;
    const tablo = (tur === "ticari" || tur === "avans") ? AVANS_TABLO : YASAL_TABLO;
    let d = new Date(bas.getTime()), top = 0;
    while (d < son) {
      let oran = tablo[0][1];
      for (let i = 0; i < tablo.length; i++) if (tablo[i][0] <= d) oran = tablo[i][1];
      let sonraki = son;
      for (let i = 0; i < tablo.length; i++) if (tablo[i][0] > d) { sonraki = tablo[i][0] < son ? tablo[i][0] : son; break; }
      const gun = Math.max(0, gunFarki(d, sonraki));
      top += yuvarla(anapara * oran / 100 * gun / 365);
      d = sonraki;
    }
    return yuvarla(top);
  }

  const st = {
    kiraMod: "ornek13",
    kiraKalemler: [{ donem: "Ekim 2026 Kira Bedeli", tutar: "", faiz_turu: "yasal", faiz_baslangic: "", secili: true }],
    kiraBV: [],
    nafakaYol: "ilam",
    nafakaKalemler: [],
    nafakaBV: [],
    genelKalemler: [{ aciklama: "Asıl Alacak", tutar: "", faiz_turu: "yasal", faiz_baslangic: "", secili: true }],
    genelBV: [],
    onizlemePaylas: false,
  };

  function kiraUyarilar(kb, kalemler, takipStr) {
    const mod = kb.mod || "ornek13";
    const tDt = tarihCoz(takipStr) || new Date();
    const basDt = tarihCoz(kb.kira_baslangic), tahDt = tarihCoz(kb.tahliye_tarihi), taaDt = tarihCoz(kb.taahhut_tarihi);
    const kirmizi = [], sari = [], bilgi = [], eksik = [];
    if (!kb.tasinmaz_adresi) eksik.push("Kiralanan taşınmazın açık adresi girilmemiş.");
    if (mod === "ornek14") {
      if (!tahDt) eksik.push("Taahhüt edilen tahliye tarihi nedir?");
      if (!taaDt) eksik.push("Taahhüt düzenleme tarihi nedir?");
      if (tahDt) {
        const sonGun = ayEkle(tahDt, 1);
        if (tDt > sonGun) kirmizi.push("1 AYLIK HAK DÜŞÜRÜCÜ SÜRE GEÇMİŞ! (TBK m.352/1, İİK m.272 — Son gün: " + tarihTr(sonGun) + ")");
        else if (tDt < tahDt) kirmizi.push("TAHLİYE TARİHİ HENÜZ GELMEDİ! (" + tarihTr(tahDt) + ")");
        else {
          const kalan = gunFarki(tDt, sonGun);
          if (kalan <= 7) sari.push("1 aylık hak düşürücü sürenin dolmasına " + kalan + " gün kaldı (Son gün: " + tarihTr(sonGun) + ").");
          else bilgi.push("1 aylık hak düşürücü süre içinde (Son gün: " + tarihTr(sonGun) + ").");
        }
      }
      if (taaDt && basDt && taaDt <= basDt) kirmizi.push("GEÇERSİZ TAAHHÜT RİSKİ! Taahhüt düzenleme tarihi kira başlangıç/teslim tarihinden sonra olmalıdır.");
      sari.push("Aile konutu (TMK m.194) ve tüm kiracıların imzasını kontrol edin.");
    } else {
      const top = (kalemler || []).filter(function (k) { return k.secili !== false; }).reduce(function (a, k) { return a + sayiCoz(k.tutar); }, 0);
      if (top <= 0) { kirmizi.push("En az bir ödenmeyen kira alacağı tutarı girilmelidir."); eksik.push("Ödenmeyen kira ayları ve tutarları nedir?"); }
      if (mod === "ornek13") bilgi.push("Örnek 13 (Haciz ve Tahliye — İİK m.269): 7 gün itiraz, " + (kb.kira_turu === "adi_10" ? "10" : kb.kira_turu === "hasilat_60" ? "60" : "30") + " gün ödeme süresi.");
      else bilgi.push("Örnek 7 (Sadece Haciz — mahiyetKodu=1407): Yalnızca kira alacağı tahsili, tahliye istenmez.");
      if (kb.sozlesme_sekli === "sozlu" && mod === "ornek13") sari.push("Sözlü kira sözleşmesinde inkâr hâlinde icra mahkemesinde tahliye istenemeyebilir.");
    }
    return { kirmizi: kirmizi, sari: sari, bilgi: bilgi, eksik: eksik };
  }

  // v19: borçlu vekili, UYAP'ın içe aktardığı alacaklı vekili (Sinerji) biçimiyle aynı yazılır
  function bvVekilKisiXml(v, i) {
    let tam = String(v.ad_soyad || v.ad || "").trim();
    tam = tam.replace(/^(av\.?|avukat)\s+/i, "").trim() || tam;
    const p = tam.split(/\s+/), ad = p.slice(0, -1).join(" ") || p[0] || "VEKİL", soy = p.length > 1 ? p[p.length - 1] : "";
    const kimlik = String(v.tc || v.tc_kimlik || v.kimlik || v.vergi_no || "").replace(/\D/g, "");
    const U = global.UYAP_UETS;
    const ay = U && U.ayir ? U.ayir(v.adres, v.uets) : { adres: v.adres || "", uets: v.uets || "" };
    const bva = U ? U.birlestir(v.adres, v.uets) : (v.adres || "");
    const sadeceUets = !!(ay && ay.uets && !String(ay.adres || "").trim());
    let x = '      <VekilKisi id="VekilKisi_B' + i + '">\n';
    x += '        <vekil kurumAvukatiMi="H" avukatlikBuroAdi="' + escXml(tam || "VEKİL") + '" borcluVekiliMi="E" vekilTipi="S" sigortaliMi="H"' + (kimlik ? ' vergiNo="' + escXml(kimlik) + '"' : "") + (v.baro_sicil ? ' baroNo="' + escXml(v.baro_sicil) + '"' : "") + '/>\n';
    x += '        <kisiTumBilgileri id="kisi_vkB' + i + '"' + (kimlik.length === 11 ? ' tcKimlikNo="' + escXml(kimlik) + '"' : "") + ' adi="' + escXml(ad) + '"' + (soy ? ' soyadi="' + escXml(soy) + '"' : "") + '/>\n';
    x += '        <adres id="adres_vkB' + i + '" adres="' + escXml(String(bva || "").slice(0, 250)) + '" ' + (sadeceUets ? 'adresTuru="ADRTR00013" adresTuruAciklama="Elektronik Tebligat Adresi"' : 'adresTuru="ADRTR00002" adresTuruAciklama="Yurt İçi İşyeri Adresi"') + ' ilKodu="" il="" ilce="" ilceKodu=""/>\n';
    x += '      </VekilKisi>\n';
    return x;
  }

  function xmlVekilVeTaraflar(vekil, alacakli, borclular, bvList) {
    let x = "";
    vekil = vekil || {};
    const kvAlacakliAd = String(vekil.adsoyad || ((vekil.ad || "") + " " + (vekil.soyad || ""))).trim();
    const vp = String(kvAlacakliAd || "AVUKAT").trim().split(/\s+/);
    const vad = vp.slice(0, -1).join(" ") || vp[0] || "AVUKAT";
    const vsoy = vp.length > 1 ? vp[vp.length - 1] : "";
    if (kvAlacakliAd) {
    x += '      <VekilKisi id="VekilKisi_1">\n';
    x += '        <vekil id="vekil_1" adi="' + escXml(vad) + '"' + (vsoy ? ' soyadi="' + escXml(vsoy) + '"' : "") + ' vekilTipi="B" kurumAvukatiMi="H" sigortaliMi="H" borcluVekiliMi="H"/>\n';
    x += '        <kisiTumBilgileri id="kisi_vk1" adi="' + escXml(vad) + '"' + (vsoy ? ' soyadi="' + escXml(vsoy) + '"' : "") + (vekil.tc ? ' tcKimlikNo="' + escXml(vekil.tc) + '"' : "") + '/>\n';
    x += '      </VekilKisi>\n';
    }

    const bvIds = [];
    (bvList || []).filter(function (v) { return v && (v.ad_soyad || v.ad); }).forEach(function (v, idx) {
      const i = idx + 1, vid = "VekilKisi_B" + i;
      bvIds.push(vid);
      x += bvVekilKisiXml(v, i);
    });

    function tarafXml(t, tid, rolId, rolAd, refs) {
      const ad = String(t.ad || "TARAF").trim();
      const tip = t.tip === "kurum" || t.tip === "tuzel" ? "kurum" : "kisi";
      let s = '      <taraf id="' + tid + '">\n';
      s += '        <kisiKurumBilgileri id="kkb_' + tid + '" ad="' + escXml(ad) + '">\n';
      if (tip === "kurum") {
        s += '          <kurum id="kurum_' + tid + '" kurumAdi="' + escXml(ad) + '"' + (t.kimlik ? ' vergiNo="' + escXml(t.kimlik) + '"' : "") + '/>\n';
      } else {
        const p = ad.split(/\s+/);
        const ka = p.slice(0, -1).join(" ") || p[0], ks = p.length > 1 ? p[p.length - 1] : "";
        s += '          <kisiTumBilgileri id="kisi_' + tid + '" adi="' + escXml(ka) + '"' + (ks ? ' soyadi="' + escXml(ks) + '"' : "") + (t.kimlik ? ' tcKimlikNo="' + escXml(t.kimlik) + '"' : "") + '/>\n';
      }
      (function () { const ta = global.UYAP_UETS ? global.UYAP_UETS.birlestir(t.adres, t.uets) : (t.adres || ""); if (ta) s += '          <adres id="adr_' + tid + '" adresTuru="ADRTR00001" adresTuruAciklama="Yurt İçi İkametgah Adresi" adres="' + escXml(ta.slice(0, 250)) + '"/>\n'; })();
      s += '        </kisiKurumBilgileri>\n';
      s += '        <rolTur rolID="' + rolId + '" Rol="' + rolAd + '"/>\n';
      refs.forEach(function (rid) { s += '        <ref id="' + rid + '" to="VekilKisi"/>\n'; });
      s += '      </taraf>\n';
      return s;
    }

    x += tarafXml(alacakli, "taraf_1", "21", "ALACAKLI", kvAlacakliAd ? ["VekilKisi_1"] : []);
    const bIds = [];
    (borclular || []).forEach(function (b, idx) {
      const tid = "taraf_" + (idx + 2);
      bIds.push(tid);
      x += tarafXml(b, tid, "22", "BORÇLU", bvIds);
    });
    return { xml: x, aId: "taraf_1", bIds: bIds };
  }

  function kiraXmlUret(form) {
    const kb = form.kira, kalemler = form.kalemler || [], takip = form.takip_tarihi || tarihTr(new Date());
    const mod = kb.mod || "ornek13";
    const gun = kb.kira_turu === "adi_10" ? "10" : kb.kira_turu === "hasilat_60" ? "60" : "30";
    let anapara = 0, faiz = 0;
    const aktifK = mod === "ornek14" ? [] : kalemler.filter(function (k) { return k.secili !== false && sayiCoz(k.tutar) > 0; }).map(function (k, kx) {
      const t = yuvarla(sayiCoz(k.tutar));
      const fd = mfKademeliFaizDetay(k, t, k.faiz_baslangic, takip, k.faiz_turu || "yasal");
      const f = fd.faiz;
      anapara = yuvarla(anapara + t); faiz = yuvarla(faiz + f);
      return { i: kx + 1, donem: k.donem || "Kira Alacağı", tutar: t, faiz: f, dokum: fd.dokum || [], son_oran: fd.son_oran, bas: k.faiz_baslangic || "", ft: fd.ft || k.faiz_turu || "yasal" };
    });
    const top = yuvarla(anapara + faiz);
    const tYolu = mod === "ornek7" ? "0" : "4";
    const tSekli = mod === "ornek13" ? "1" : "0";
    const mah = mod === "ornek7" ? ' mahiyetKodu="1407"' : "";
    const acik48 = mod === "ornek14" ? "Tahliye" : mod === "ornek13" ? "Haciz ve Tahliye (kira borcu " + gun + " gün içinde ödenmezse akdin feshi ve tahliye talep edilecektir)" : "Haciz";
    const sozEkle = kb.kira_sozlesmesi_ekle !== false;
    const talep = mod === "ornek14"
      ? ((kb.taahhut_tarihi || "") + " tarihli yazılı tahliye taahhüdü uyarınca " + (kb.tahliye_tarihi || "") + " tarihinde tahliye taahhüt edilen taşınmazın İİK m.272 gereğince tahliyesi talebidir." + (sozEkle ? " Kira sözleşmesi eklenmiştir." : " Yalnızca yazılı tahliye taahhüdü sunulmuştur."))
      : ((kb.kira_baslangic || "") + " tarihli kira sözleşmesine göre toplam " + trSayi(top) + " TL kira alacağının tahsili" + (mod === "ornek13" ? " ve " + gun + " günde ödenmezse tahliyesi talebidir." : " talebidir (sadece haciz)."));

    const tv = xmlVekilVeTaraflar(form.vekil, form.alacakli, form.borclular, form.borclu_vekilleri);
    let xml = '<?xml version="1.0" encoding="UTF-8"?>\n<exchangeData>\n  <exchangeHeader versiyon="1.2"/>\n  <dosyalar>\n';
    xml += '    <dosya id="dosya_1" dosyaTipi="Genel İcra Dairesi" dosyaTuru="0" takipTuru="1" takipYolu="' + tYolu + '" takipSekli="' + tSekli + '"' + mah + ' BK84MaddeUygulansin="H" BSMV5Uygulansin="H" BSMV15Uygulansin="H" KKDFUygulansin="H" dosyaBelirleyicisi="' + escXml((form.alacakli.ad || "") + " - Kira (" + mod.toUpperCase() + ")") + '" alacaklininTalepEttigiHak="' + escXml(talep) + '" aciklama48e9="' + escXml(acik48) + '">\n';
    xml += tv.xml;
    const sb = (mod === "ornek14" || kb.sozlesme_sekli !== "sozlu") ? "B" : "S";
    xml += '      <kontratKefil id="kk_1">\n        <kontrat id="kontrat_1" sozlesmeSozluBelgeli="' + sb + '" tutarTur="PRBRMTL" tutarTurAciklama="TL - Türk Lirası"' + (sayiCoz(kb.aylik_kira) > 0 ? ' belgeninTutari="' + yuvarla(sayiCoz(kb.aylik_kira)).toFixed(2) + '"' : "") + (kb.kira_baslangic ? ' hazirlanisTarihi="' + escXml(kb.kira_baslangic) + '" gecerlilikBaslangicTarihi="' + escXml(kb.kira_baslangic) + '"' : (kb.taahhut_tarihi ? ' hazirlanisTarihi="' + escXml(kb.taahhut_tarihi) + '"' : "")) + (kb.tasinmaz_adresi ? ' adresAciklama="' + escXml(kb.tasinmaz_adresi.slice(0, 250)) + '"' : "") + ' aciklama="' + escXml(talep.slice(0, 400)) + '">\n';
    aktifK.forEach(function (k, idx) {
      const i = idx + 1;
      xml += '          <alacakKalemi id="kalem_' + i + '" alacakKalemKod="6913" alacakKalemKodTuru="1" alacakKalemAdi="Kira Alacağı" alacakKalemKodAciklama="' + escXml(k.donem) + '" alacakKalemTutar="' + k.tutar.toFixed(2) + '" alacakKalemIlkTutar="' + k.tutar.toFixed(2) + '" tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası" aciklama="' + escXml(k.donem) + '">\n';
      if (k.bas && k.ft !== "yok") xml += '            <faiz id="faiz_' + i + '" baslangicTarihi="' + escXml(k.bas) + '" faizTipKod="FAIZT00002" faizTipKodAciklama="Adi Kanuni Faiz" faizSureTip="2"/>\n';
      xml += '            <ref id="' + tv.aId + '" to="taraf"/>\n';
      tv.bIds.forEach(function (bid) { xml += '            <ref id="' + bid + '" to="taraf"/>\n'; });
      xml += '          </alacakKalemi>\n';
      k.i = i; xml += donemFaizXml(k, k.donem || "Kira Alacağı", tv, '          ');
    });
    xml += '          <ref id="' + tv.aId + '" to="taraf"/>\n';
    tv.bIds.forEach(function (bid) { xml += '          <ref id="' + bid + '" to="taraf"/>\n'; });
    xml += '        </kontrat>\n';
    if (kb.tasinmaz_adresi) xml += '        <adres id="adr_tasinmaz" adresTuru="ADRTR00001" adresTuruAciklama="Yurt İçi İkametgah Adresi" adres="' + escXml(kb.tasinmaz_adresi.slice(0, 250)) + '"/>\n';
    xml += '      </kontratKefil>\n    </dosya>\n  </dosyalar>\n</exchangeData>\n';
    return { xml: xml, dosyaAdi: "UYAP_KIRA_" + mod.toUpperCase() + "_" + Date.now() + ".xml", uyarilar: [], ozet: { toplamAlacak: top, para: "TL" } };
  }

  function nafakaXmlUret(form) {
    const nb = form.nafaka, takip = form.takip_tarihi || tarihTr(new Date());
    const yol = nb.yol || "ilam", aylik = yuvarla(sayiCoz(nb.aylik_nafaka));
    let kalemler = (form.kalemler || []).slice();
    if (!kalemler.length && aylik > 0 && tarihCoz(nb.baslangic_tarihi)) {
      let cur = tarihCoz(nb.baslangic_tarihi), son = tarihCoz(takip) || new Date(), c = 0;
      while (cur <= son && c < 120) {
        kalemler.push({ aciklama: (cur.getMonth() + 1) + "/" + cur.getFullYear() + " Birikmiş Nafaka", tutar: aylik, faiz_turu: "yasal", faiz_baslangic: tarihTr(cur), secili: true });
        cur = ayEkle(cur, 1); c++;
      }
    }
    let anapara = 0, faiz = 0;
    const aktifK = kalemler.filter(function (k) { return k.secili !== false && sayiCoz(k.tutar) > 0; }).map(function (k) {
      const t = yuvarla(sayiCoz(k.tutar)), fd = mfKademeliFaizDetay(k, t, k.faiz_baslangic, takip, k.faiz_turu || "yasal"), f = fd.faiz;
      anapara = yuvarla(anapara + t); faiz = yuvarla(faiz + f);
      return { aciklama: k.aciklama || "Birikmiş Nafaka", tutar: t, faiz: f, dokum: fd.dokum || [], son_oran: fd.son_oran, bas: k.faiz_baslangic || "" };
    });
    const top = yuvarla(anapara + faiz);
    const talep = (nb.mahkeme || "AİLE MAHKEMESİ") + " " + (nb.esas_no || "") + " E. kararı gereğince birikmiş " + trSayi(top) + " TL nafaka" + (nb.isleyecek_talep && aylik > 0 ? " ile her ay işleyecek aylık " + trSayi(aylik) + " TL nafakanın tahsili talebidir." : " alacağının tahsili talebidir.");
    const tv = xmlVekilVeTaraflar(form.vekil, form.alacakli, form.borclular, form.borclu_vekilleri);

    let xml = '<?xml version="1.0" encoding="UTF-8"?>\n<exchangeData>\n  <exchangeHeader versiyon="1.2"/>\n  <dosyalar>\n';
    if (yol === "ara_karar") {
      xml += '    <dosya id="dosya_1" dosyaTipi="Genel İcra Dairesi" dosyaTuru="0" takipTuru="1" takipYolu="0" takipSekli="0" mahiyetKodu="9009" BK84MaddeUygulansin="H" BSMV5Uygulansin="H" BSMV15Uygulansin="H" KKDFUygulansin="H" dosyaBelirleyicisi="' + escXml((nb.mahkeme || "") + " Tedbir Nafakası") + '" alacaklininTalepEttigiHak="' + escXml(talep) + '" aciklama48e9="Haciz (Tedbir Nafakası)">\n';
      xml += tv.xml;
      xml += '      <digerAlacak id="diger_1" digerAlacakAciklama="' + escXml((nb.mahkeme || "") + " " + (nb.esas_no || "") + " E. Ara Karar") + '" tarih="' + escXml(nb.karar_tarihi || takip) + '" tutar="' + (anapara || aylik).toFixed(2) + '" tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası">\n';
      aktifK.forEach(function (k, idx) {
        const i = idx + 1;
        xml += '        <alacakKalemi id="kalem_' + i + '" alacakKalemKod="7168" alacakKalemKodTuru="1" alacakKalemAdi="Asıl Alacak" alacakKalemKodAciklama="' + escXml(k.aciklama) + '" alacakKalemTutar="' + k.tutar.toFixed(2) + '" alacakKalemIlkTutar="' + k.tutar.toFixed(2) + '" tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası" aciklama="' + escXml(k.aciklama) + '">\n';
        if (k.bas) xml += '          <faiz id="faiz_' + i + '" baslangicTarihi="' + escXml(k.bas) + '" faizTipKod="FAIZT00002" faizTipKodAciklama="Adi Kanuni Faiz" faizSureTip="2"/>\n';
        xml += '          <ref id="' + tv.aId + '" to="taraf"/>\n';
        tv.bIds.forEach(function (bid) { xml += '          <ref id="' + bid + '" to="taraf"/>\n'; });
        xml += '        </alacakKalemi>\n';
        k.i = i; xml += donemFaizXml(k, k.aciklama || "Birikmiş Nafaka", tv, '        ');
      });
      xml += '        <ref id="' + tv.aId + '" to="taraf"/>\n';
      tv.bIds.forEach(function (bid) { xml += '        <ref id="' + bid + '" to="taraf"/>\n'; });
      xml += '      </digerAlacak>\n';
    } else {
      const ep = String(nb.esas_no || "").split("/"), kp = String(nb.karar_no || "").split("/");
      xml += '    <dosya id="dosya_1" dosyaTipi="Genel İcra Dairesi" dosyaTuru="0" takipTuru="0" takipYolu="1" takipSekli="0" mahiyetKodu="1045" BK84MaddeUygulansin="H" BSMV5Uygulansin="H" BSMV15Uygulansin="H" KKDFUygulansin="H" dosyaBelirleyicisi="' + escXml((nb.mahkeme || "") + " Nafaka İlamı") + '" alacaklininTalepEttigiHak="' + escXml(talep) + '" aciklama48e9="İlamlı Nafaka">\n';
      xml += tv.xml;
      xml += '      <ilam id="ilam_1" ilamiVerenMahkeme="' + escXml(nb.mahkeme || "AİLE MAHKEMESİ") + '"' + (nb.karar_tarihi ? ' ilamTarihi="' + escXml(nb.karar_tarihi) + '"' : "") + (ep[0] ? ' ilamDosyaNoYil="' + escXml(ep[0]) + '"' : "") + (ep[1] ? ' ilamDosyaSira="' + escXml(ep[1]) + '"' : "") + (kp[0] ? ' ilamKararNoYil="' + escXml(kp[0]) + '"' : "") + (kp[1] ? ' ilamKararSira="' + escXml(kp[1]) + '"' : "") + ' ilamAciklama="Nafaka İlamı">\n';
      aktifK.forEach(function (k, idx) {
        const i = idx + 1;
        xml += '        <alacakKalemi id="kalem_' + i + '" alacakKalemKod="7172" alacakKalemKodTuru="1" alacakKalemAdi="Asıl Alacak" alacakKalemKodAciklama="' + escXml(k.aciklama) + '" alacakKalemTutar="' + k.tutar.toFixed(2) + '" alacakKalemIlkTutar="' + k.tutar.toFixed(2) + '" tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası" aciklama="' + escXml(k.aciklama) + '">\n';
        if (k.bas) xml += '          <faiz id="faiz_' + i + '" baslangicTarihi="' + escXml(k.bas) + '" faizTipKod="FAIZT00002" faizTipKodAciklama="Adi Kanuni Faiz" faizSureTip="2"/>\n';
        xml += '          <ref id="' + tv.aId + '" to="taraf"/>\n';
        tv.bIds.forEach(function (bid) { xml += '          <ref id="' + bid + '" to="taraf"/>\n'; });
        xml += '        </alacakKalemi>\n';
        k.i = i; xml += donemFaizXml(k, k.aciklama || "Birikmiş Nafaka", tv, '        ');
      });
      xml += '      </ilam>\n';
    }
    xml += '    </dosya>\n  </dosyalar>\n</exchangeData>\n';
    return { xml: xml, dosyaAdi: "UYAP_NAFAKA_" + (yol === "ara_karar" ? "ORNEK7" : "ILAM") + "_" + Date.now() + ".xml", uyarilar: [], ozet: { toplamAlacak: top, para: "TL" } };
  }

  function genelXmlUret(form) {
    const gb = form.genel, takip = form.takip_tarihi || tarihTr(new Date());
    let anapara = 0, faiz = 0;
    const aktifK = (form.kalemler || []).filter(function (k) { return k.secili !== false && sayiCoz(k.tutar) > 0; }).map(function (k) {
      const t = yuvarla(sayiCoz(k.tutar)), fd = mfKademeliFaizDetay(k, t, k.faiz_baslangic, takip, k.faiz_turu || "yasal", k.ozel_oran), f = fd.faiz;
      anapara = yuvarla(anapara + t); faiz = yuvarla(faiz + f);
      return { aciklama: k.aciklama || "Asıl Alacak", tutar: t, para_birimi: (["EUR","USD","GBP","CHF"].indexOf(k.para_birimi)>=0 ? k.para_birimi : "TL"), faiz: f, dokum: fd.dokum || [], son_oran: fd.son_oran, bas: k.faiz_baslangic || "", ft: fd.ft || k.faiz_turu || "yasal" };
    });
    if (!aktifK.length) throw new Error("En az bir alacak kalemi girin.");
    const top = yuvarla(anapara + faiz);
    const dayanak = gb.dayanak_aciklama || gb.belge_turu || "Fatura / Sözleşme";
    const talep = dayanak + " gereğince toplam " + trSayi(anapara) + " TL asıl alacak ve " + trSayi(faiz) + " TL işlemiş faiz olmak üzere toplam " + trSayi(top) + " TL'nin tahsili talebidir.";
    const tv = xmlVekilVeTaraflar(form.vekil, form.alacakli, form.borclular, form.borclu_vekilleri);

    let xml = '<?xml version="1.0" encoding="UTF-8"?>\n<exchangeData>\n  <exchangeHeader versiyon="1.2"/>\n  <dosyalar>\n';
    xml += '    <dosya id="dosya_1" dosyaTipi="Genel İcra Dairesi" dosyaTuru="0" takipTuru="1" takipYolu="0" takipSekli="0" mahiyetKodu="1407" BK84MaddeUygulansin="H" BSMV5Uygulansin="H" BSMV15Uygulansin="H" KKDFUygulansin="H" dosyaBelirleyicisi="' + escXml((form.alacakli.ad || "") + " - Örnek 7 Genel Haciz") + '" alacaklininTalepEttigiHak="' + escXml(talep) + '" aciklama48e9="Haciz">\n';
    xml += tv.xml;
    xml += '      <digerAlacak id="diger_1" digerAlacakAciklama="' + escXml(dayanak.slice(0, 250)) + '" tarih="' + escXml(gb.belge_tarihi || takip) + '" tutar="' + anapara.toFixed(2) + '"' + (gb.belge_no ? ' alacakNo="' + escXml(gb.belge_no) + '"' : "") + ' tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası">\n';
    aktifK.forEach(function (k, idx) {
      const i = idx + 1;
      const fkod = (k.ft === "ticari" || k.ft === "avans") ? "FAIZT00006" : "FAIZT00002";
      const fad = fkod === "FAIZT00006" ? "Avans Faizi (Ticari)" : "Adi Kanuni Faiz";
      xml += '        <alacakKalemi id="kalem_' + i + '" alacakKalemKod="7168" alacakKalemKodTuru="1" alacakKalemAdi="Asıl Alacak" alacakKalemKodAciklama="' + escXml(k.aciklama) + '" alacakKalemTutar="' + k.tutar.toFixed(2) + '" alacakKalemIlkTutar="' + k.tutar.toFixed(2) + '" ' + (({EUR:'tutarTur="PRBRMEUR" tutarAdi="EUR - Euro" dovizKurCevrimi="0"',USD:'tutarTur="PRBRMUSD" tutarAdi="USD - ABD Doları" dovizKurCevrimi="0"',GBP:'tutarTur="PRBRMGBP" tutarAdi="GBP - İngiliz Sterlini" dovizKurCevrimi="0"',CHF:'tutarTur="PRBRMCHF" tutarAdi="CHF - İsviçre Frankı" dovizKurCevrimi="0"'})[k.para_birimi] || 'tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası"') + ' aciklama="' + escXml(k.aciklama) + '">\n';
      if (k.bas && k.ft !== "yok") xml += '          <faiz id="faiz_' + i + '" baslangicTarihi="' + escXml(k.bas) + '" faizTipKod="' + fkod + '" faizTipKodAciklama="' + fad + '" faizSureTip="2"/>\n';
      xml += '          <ref id="' + tv.aId + '" to="taraf"/>\n';
      tv.bIds.forEach(function (bid) { xml += '          <ref id="' + bid + '" to="taraf"/>\n'; });
      xml += '        </alacakKalemi>\n';
      k.i = i; xml += donemFaizXml(k, k.aciklama || "Asıl Alacak", tv, '          ');
    });
    xml += '        <ref id="' + tv.aId + '" to="taraf"/>\n';
    tv.bIds.forEach(function (bid) { xml += '        <ref id="' + bid + '" to="taraf"/>\n'; });
    xml += '      </digerAlacak>\n    </dosya>\n  </dosyalar>\n</exchangeData>\n';
    return { xml: xml, dosyaAdi: "UYAP_GENEL_ORNEK7_" + Date.now() + ".xml", uyarilar: [], ozet: { toplamAlacak: top, para: "TL" } };
  }

  // ==================== UI & GEMINI + QWEN OCR (TARAYICI) ====================
  const NO_GUESS_MOBILE = " KESİN KURAL: Okunamayan, silik veya tereddütlü HİÇBİR değeri tahmin etme/yorumlama; boş bırak, okunamayan_alanlar ([{alan,etiket,neden}]) ve tereddut_sorulari ([soru]) dizilerine yaz!";

  function dosyaBase64(file) {
    return new Promise(function (resolve, reject) {
      const r = new FileReader();
      r.onload = function () { resolve(String(r.result).split(",")[1] || ""); };
      r.onerror = reject;
      r.readAsDataURL(file);
    });
  }

  async function geminiOku(fileOrFiles, prompt) {
    const key = (localStorage.getItem("uyap_pwa_gemini_key_v1") || localStorage.getItem("uyap_gemini_key") || "").trim();
    if (!key) throw new Error("Gemini API anahtarı ayarlı değil (Ayarlar / Vekil bölümünden ücretsiz anahtar girin).");
    const liste = Array.isArray(fileOrFiles) ? fileOrFiles : (fileOrFiles ? [fileOrFiles] : []);
    let parcalar = [];
    if (global.UYAP_BRIDGE && global.UYAP_BRIDGE.dosyalarGeminiParcalari) {
      parcalar = await global.UYAP_BRIDGE.dosyalarGeminiParcalari(liste);
    } else {
      for (let i = 0; i < liste.length; i++) {
        const f = liste[i];
        parcalar.push({ inline_data: { mime_type: f.type || "application/pdf", data: await dosyaBase64(f) } });
      }
    }
    // Mobil PWA v13: canlı doğrulanmış model listesi; biri kota/404 verirse sıradaki denenir.
    const modellerEk = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest", "gemini-3-flash-preview"];
    let resp = null, sonKodEk = "";
    for (let mi = 0; mi < modellerEk.length; mi++) {
      try {
        resp = await fetch("https://generativelanguage.googleapis.com/v1beta/models/" + modellerEk[mi] + ":generateContent?key=" + encodeURIComponent(key), {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ contents: [{ parts: [{ text: prompt + NO_GUESS_MOBILE }].concat(parcalar) }], generationConfig: { temperature: 0.1 } })
        });
      } catch (fe) { resp = null; sonKodEk = "bağlantı hatası"; continue; }
      if (resp.ok) break;
      sonKodEk = "HTTP " + resp.status;
      resp = null;
    }
    if (!resp) throw new Error("Gemini yanıt vermedi (" + (sonKodEk || "bilinmeyen") + (sonKodEk === "HTTP 429" ? " / kota veya yoğunluk" : "") + ")");
    const d = await resp.json();
    const txt = (((d.candidates || [])[0] || {}).content || {}).parts ? d.candidates[0].content.parts.map(function (p) { return p.text || ""; }).join("") : "";
    const m = txt.match(/\{[\s\S]*\}/);
    if (!m) throw new Error("Gemini JSON çözülemedi");
    return JSON.parse(m[0]);
  }


  // ==================== Mobil v18: uyarı rozetlerinin yanına ✓ Doğrudur onay düğmesi ====================
  function mobRozetDogrudurEkle(kap) {
    if (!kap) return;
    const lbl = kap.querySelector("label"); const rz = lbl && lbl.querySelector(".okunamadi-rozet");
    if (!rz) return;
    const inp = kap.querySelector("input,select,textarea");
    const dolu = !!(inp && String(inp.value || "").trim());
    if (dolu) rz.textContent = "⚠️ Tereddütlü — kontrol edin";
    if (dolu && !lbl.querySelector(".onayla")) { const b = document.createElement("button"); b.type = "button"; b.className = "onayla"; b.textContent = "✓ Doğrudur"; b.onclick = function () { mobOnayla(b); }; lbl.appendChild(b); }
  }
  function mobOnayla(btn) {
    const kap = btn.closest(".alan-okunamadi") || btn.closest(".alan") || btn.parentElement;
    kap.classList.remove("alan-okunamadi"); kap.classList.add("alan-onaylandi");
    const rz = kap.querySelector(".okunamadi-rozet"); if (rz) { rz.className = "okunamadi-rozet onaylandi-rozet"; rz.textContent = "✓ Onaylandı"; }
    btn.remove();
  }
  document.addEventListener("input", function (ev) { const kap = ev.target && ev.target.closest ? ev.target.closest(".alan-okunamadi") : null; if (kap) mobRozetDogrudurEkle(kap); });

  function okunamadiKutusuCiz(kutuId, alanMap, okList, sorular) {
    Object.values(alanMap).forEach(function (id) {
      const el = document.getElementById(id);
      if (el) { el.classList.remove("alan-okunamadi"); const old = el.querySelector(".okunamadi-rozet"); if (old) old.remove(); }
    });
    (okList || []).forEach(function (it) {
      const k = typeof it === "string" ? it : (it.alan || "");
      const el = document.getElementById(alanMap[k]);
      if (el) {
        el.classList.add("alan-okunamadi");
        const lb = el.querySelector("label");
        if (lb && !lb.querySelector(".okunamadi-rozet")) { const s = document.createElement("span"); s.className = "okunamadi-rozet"; s.textContent = "⚠️ Okunamadı"; lb.appendChild(s); }
        el.classList.remove("alan-onaylandi"); const eskiBtn = lb && lb.querySelector(".onayla"); if (eskiBtn) eskiBtn.remove();
        mobRozetDogrudurEkle(el);
      }
    });
    const kutu = document.getElementById(kutuId);
    if (!kutu) return;
    const sList = (sorular || []).filter(Boolean);
    if (!(okList && okList.length) && !sList.length) { kutu.style.display = "none"; return; }
    kutu.innerHTML = "<strong>❓ Okunamayan / Tereddütlü Alanlar — Lütfen Kontrol Edip Elle Doldurun:</strong><ul style='margin:6px 0 0 18px'>"
      + (okList || []).map(function (x) { return "<li><b>" + esc(typeof x === "string" ? x : (x.etiket || x.alan)) + "</b>: " + esc(typeof x === "string" ? "Okunamadı" : (x.neden || "Okunamadı")) + "</li>"; }).join("")
      + sList.map(function (q) { return "<li>" + esc(q) + "</li>"; }).join("") + "</ul>";
    kutu.style.display = "block";
  }

  function ortakTaraflariAl() {
    const br = global.UYAP_BRIDGE;
    const form = br && br.formuTopla ? br.formuTopla() : { vekil: {}, alacakli: {}, borclular: [] };
    return { vekil: form.vekil || {}, alacakli: form.alacakli || { ad: "" }, borclular: form.borclular || [] };
  }

  function mobPanelleriKur() {
    const host = $("#ekTakiplerHost");
    if (!host || host.dataset.ready) return;
    host.dataset.ready = "1";
    host.innerHTML = ''
      + '<div class="kart" id="mobKiraKart" style="display:none">'
      + '  <h2>🏠 Kira &amp; Tahliye (Örnek 7 / 13 / 14)</h2>'
      + '    <div class="yukle-kutu sekme-yukle-kutu" id="m_kira_yukleKutu" data-sekme="kira" style="margin:6px 0 10px">\n'
      + '      <div class="yukle-baslik">📥 Sözleşme / Taahhüt — Çoklu Yükleme (25 sayfaya kadar)</div>\n'
      + '      <div class="yukle-ipucu" style="font-size:12px;margin:2px 0 6px;text-align:center">Birden fazla fotoğraf ve PDF birlikte eklenebilir; dosyalar listeye eklenir, sonra birlikte okunur.</div>\n'
      + '      <div class="yukle-btnler">\n'
      + '        <label class="yukle-btn" for="m_kira_kamera"><span class="ikon">📷</span><span>Kamera ile Çek</span></label>\n'
      + '        <label class="yukle-btn" for="m_kira_foto"><span class="ikon">🖼️</span><span>Fotoğraf Ekle</span></label>\n'
      + '        <label class="yukle-btn" for="m_kira_pdf"><span class="ikon">📄</span><span>PDF Ekle</span></label>\n'
      + '      </div>\n'
      + '      <input type="file" id="m_kira_kamera" accept="image/*" capture="environment" class="dosya-gizli" aria-label="Kamera ile Fotoğraf Çek">\n'
      + '      <input type="file" id="m_kira_foto" accept="image/*" multiple class="dosya-gizli" aria-label="Fotoğraf Ekle">\n'
      + '      <input type="file" id="m_kira_pdf" accept="application/pdf,.pdf" multiple class="dosya-gizli" aria-label="PDF Ekle">\n'
      + '      <div class="kuyruk-wrap" id="m_kira_kuyrukWrap" style="display:none">\n'
      + '        <div class="kuyruk-ust">\n'
      + '          <span id="m_kira_kuyrukSayi">Eklenen Belgeler (0)</span>\n'
      + '          <button type="button" class="kuyruk-temizle" id="m_kira_kuyrukTemizle">Listeyi Temizle</button>\n'
      + '        </div>\n'
      + '        <div class="kuyruk-liste" id="m_kira_kuyrukListe"></div>\n'
      + '        <button type="button" class="btn btn-ana" id="m_kira_kuyrukOkuBtn" style="width:100%">🔍 Eklenen Belgeleri Oku (0 dosya)</button>\n'
      + '      </div>\n'
      + '    </div>\n'
      + '  <div id="mobKiraEksik" class="uyari-kutu sari" style="display:none"></div>'
      + '  <div style="background:#eef6ff;border:1px solid #2563eb;border-radius:8px;padding:8px;margin-bottom:8px"><strong>❓ Tahliye de istiyor musunuz?</strong>'
      + '    <div class="sekmeler" style="margin-top:6px">'
      + '      <button type="button" class="sekme-btn aktif" id="mKira13">Evet → Örnek 13</button>'
      + '      <button type="button" class="sekme-btn" id="mKira7">Hayır → Örnek 7</button>'
      + '      <button type="button" class="sekme-btn" id="mKira14">Tahliye Taahhüdü (14)</button>'
      + '    </div>'
      + '  </div>'
      + '  <div id="mKiraSozEkleKutu" style="display:none;margin-bottom:8px;padding:8px;background:#fff8e6;border:1px solid #d97706;border-radius:8px">'
      + '    <strong>📎 Örnek 14 — Kira Sözleşmesi Eklensin mi?</strong><br>'
      + '    <label style="margin-right:10px"><input type="radio" name="mKiraSozEkle" value="evet" checked> Evet (ekle)</label>'
      + '    <label><input type="radio" name="mKiraSozEkle" value="hayir"> Hayır (sadece taahhüt)</label>'
      + '  </div>'
      + '  <div id="mKiraUyarilar"></div>'
      + '  <div class="izgara2">'
      + '    <div class="alan"><label>Kira Türü</label><select id="mk_turu"><option value="konut_catili">Konut/Çatılı (30 gün)</option><option value="adi_10">Adi Kira (10 gün)</option><option value="hasilat_60">Hasılat (60 gün)</option></select></div>'
      + '    <div class="alan"><label>Sözleşme Şekli</label><select id="mk_sekil"><option value="yazili">Yazılı</option><option value="sozlu">Sözlü</option></select></div>'
      + '    <div class="alan" id="mf_kira_bas"><label>Kira Başlangıç</label><input id="mk_bas" placeholder="GG/AA/YYYY"></div>'
      + '    <div class="alan" id="mf_aylik"><label>Aylık Kira (TL)</label><input id="mk_aylik" inputmode="decimal"></div>'
      + '    <div class="alan m14" id="mf_taahhut" style="display:none"><label>Taahhüt Tarihi</label><input id="mk_taahhut" placeholder="GG/AA/YYYY"></div>'
      + '    <div class="alan m14" id="mf_tahliye" style="display:none"><label>Tahliye Tarihi</label><input id="mk_tahliye" placeholder="GG/AA/YYYY"></div>'
      + '  </div>'
      + '  <div class="alan" id="mf_adres" style="margin-top:6px"><label>Kiralanan Taşınmaz Adresi</label><input id="mk_adres"></div>'
      + '  <div id="mKiraKalemWrap" style="margin-top:8px"><div style="display:flex;justify-content:space-between;align-items:center"><strong>Ödenmeyen Kira Ayları</strong><button type="button" class="btn-mini" id="mKiraKalemEkleBtn">+ Ay Ekle</button></div><div id="mKiraKalemListe" style="margin-top:6px"></div></div>'
      + '<div id="mKiraBVWrap" style="margin-top:8px"></div>'
      + '</div>'

      + '<div class="kart" id="mobNafakaKart" style="display:none">'
      + '  <h2>👨‍👩‍👧 Nafaka &amp; Çocuk Teslimi (ADM)</h2>'
      + '    <div class="yukle-kutu sekme-yukle-kutu" id="m_nafaka_yukleKutu" data-sekme="nafaka" style="margin:6px 0 10px">\n'
      + '      <div class="yukle-baslik">📥 Karar / Ara Karar — Çoklu Yükleme (25 sayfaya kadar)</div>\n'
      + '      <div class="yukle-ipucu" style="font-size:12px;margin:2px 0 6px;text-align:center">Birden fazla fotoğraf ve PDF birlikte eklenebilir; dosyalar listeye eklenir, sonra birlikte okunur.</div>\n'
      + '      <div class="yukle-btnler">\n'
      + '        <label class="yukle-btn" for="m_nafaka_kamera"><span class="ikon">📷</span><span>Kamera ile Çek</span></label>\n'
      + '        <label class="yukle-btn" for="m_nafaka_foto"><span class="ikon">🖼️</span><span>Fotoğraf Ekle</span></label>\n'
      + '        <label class="yukle-btn" for="m_nafaka_pdf"><span class="ikon">📄</span><span>PDF Ekle</span></label>\n'
      + '      </div>\n'
      + '      <input type="file" id="m_nafaka_kamera" accept="image/*" capture="environment" class="dosya-gizli" aria-label="Kamera ile Fotoğraf Çek">\n'
      + '      <input type="file" id="m_nafaka_foto" accept="image/*" multiple class="dosya-gizli" aria-label="Fotoğraf Ekle">\n'
      + '      <input type="file" id="m_nafaka_pdf" accept="application/pdf,.pdf" multiple class="dosya-gizli" aria-label="PDF Ekle">\n'
      + '      <div class="kuyruk-wrap" id="m_nafaka_kuyrukWrap" style="display:none">\n'
      + '        <div class="kuyruk-ust">\n'
      + '          <span id="m_nafaka_kuyrukSayi">Eklenen Belgeler (0)</span>\n'
      + '          <button type="button" class="kuyruk-temizle" id="m_nafaka_kuyrukTemizle">Listeyi Temizle</button>\n'
      + '        </div>\n'
      + '        <div class="kuyruk-liste" id="m_nafaka_kuyrukListe"></div>\n'
      + '        <button type="button" class="btn btn-ana" id="m_nafaka_kuyrukOkuBtn" style="width:100%">🔍 Eklenen Belgeleri Oku (0 dosya)</button>\n'
      + '      </div>\n'
      + '    </div>\n'
      + '  <div id="mobNafakaEksik" class="uyari-kutu sari" style="display:none"></div>'
      + '  <div class="sekmeler" style="margin-bottom:8px">'
      + '    <button type="button" class="sekme-btn aktif" id="mNafIlam">İlamlı (Örnek 4-5)</button>'
      + '    <button type="button" class="sekme-btn" id="mNafAra">Ara Karar (Örnek 7)</button>'
      + '    <button type="button" class="sekme-btn" id="mNafCocuk">🚸 Çocuk Teslimi (ADM)</button>'
      + '  </div>'
      + '  <div id="mCocukWrap" style="display:none">'
      + '    <div class="uyari-kutu kirmizi"><strong>⚠️ Çocuk Teslimi ve Kişisel İlişki İcra Dairesinden (UYAP XML ile) Yapılmaz!</strong><br>7343 s.K. ve 5395 s.K. m.41/A gereğince işlemler <b>Adli Destek ve Mağdur Hizmetleri Müdürlüğü (ADM)</b> üzerinden harçsız yürütülür.</div>'
      + '    <div class="izgara2"><div class="alan"><label>Adliye (ADM)</label><input id="ma_adliye" placeholder="ALANYA"></div><div class="alan"><label>Mahkeme</label><input id="ma_mahkeme"></div><div class="alan"><label>Esas / Karar</label><input id="ma_esas"></div><div class="alan"><label>Çocuk(lar)</label><input id="ma_cocuk"></div></div>'
      + '    <button type="button" class="btn btn-ana" id="mAdmOzetBtn" style="margin-top:8px;width:100%">📋 ADM Başvuru Özeti Oluştur</button>'
      + '    <pre id="mAdmCikti" style="display:none;white-space:pre-wrap;background:#f8fafc;padding:10px;border-radius:8px;margin-top:8px;font-size:12px"></pre>'
      + '  </div>'
      + '  <div id="mNafWrap">'
      + '    <div class="izgara2">'
      + '      <div class="alan" id="mf_nmah"><label>Mahkeme</label><input id="mn_mahkeme"></div>'
      + '      <div class="alan" id="mf_nesas"><label>Esas No</label><input id="mn_esas"></div>'
      + '      <div class="alan"><label>Karar No</label><input id="mn_karar"></div>'
      + '      <div class="alan"><label>Karar Tarihi</label><input id="mn_ktar" placeholder="GG/AA/YYYY"></div>'
      + '      <div class="alan" id="mf_naylik"><label>Aylık Nafaka (TL)</label><input id="mn_aylik" inputmode="decimal"></div>'
      + '      <div class="alan" id="mf_nbas"><label>Başlangıç Tarihi</label><input id="mn_bas" placeholder="GG/AA/YYYY"></div>'
      + '    </div>'
      + '    <label style="display:block;margin-top:8px;font-size:13px"><input type="checkbox" id="mn_isleyecek" checked> İşleyecek aylık nafaka talep edilsin</label>'
      + '  </div>'
      + '<div id="mNafakaBVWrap" style="margin-top:8px"></div>'
      + '</div>'

      + '<div class="kart" id="mobGenelKart" style="display:none">'
      + '  <h2>📄 Genel Haciz (Örnek 7 · Kod 1407)</h2>'
      + '    <div class="yukle-kutu sekme-yukle-kutu" id="m_genel_yukleKutu" data-sekme="genel" style="margin:6px 0 10px">\n'
      + '      <div class="yukle-baslik">📥 Sözleşme / Fatura / Dekont — Çoklu Yükleme (25 sayfaya kadar)</div>\n'
      + '      <div class="yukle-ipucu" style="font-size:12px;margin:2px 0 6px;text-align:center">Birden fazla fotoğraf ve PDF birlikte eklenebilir; dosyalar listeye eklenir, sonra birlikte okunur.</div>\n'
      + '      <div class="yukle-btnler">\n'
      + '        <label class="yukle-btn" for="m_genel_kamera"><span class="ikon">📷</span><span>Kamera ile Çek</span></label>\n'
      + '        <label class="yukle-btn" for="m_genel_foto"><span class="ikon">🖼️</span><span>Fotoğraf Ekle</span></label>\n'
      + '        <label class="yukle-btn" for="m_genel_pdf"><span class="ikon">📄</span><span>PDF Ekle</span></label>\n'
      + '      </div>\n'
      + '      <input type="file" id="m_genel_kamera" accept="image/*" capture="environment" class="dosya-gizli" aria-label="Kamera ile Fotoğraf Çek">\n'
      + '      <input type="file" id="m_genel_foto" accept="image/*" multiple class="dosya-gizli" aria-label="Fotoğraf Ekle">\n'
      + '      <input type="file" id="m_genel_pdf" accept="application/pdf,.pdf" multiple class="dosya-gizli" aria-label="PDF Ekle">\n'
      + '      <div class="kuyruk-wrap" id="m_genel_kuyrukWrap" style="display:none">\n'
      + '        <div class="kuyruk-ust">\n'
      + '          <span id="m_genel_kuyrukSayi">Eklenen Belgeler (0)</span>\n'
      + '          <button type="button" class="kuyruk-temizle" id="m_genel_kuyrukTemizle">Listeyi Temizle</button>\n'
      + '        </div>\n'
      + '        <div class="kuyruk-liste" id="m_genel_kuyrukListe"></div>\n'
      + '        <button type="button" class="btn btn-ana" id="m_genel_kuyrukOkuBtn" style="width:100%">🔍 Eklenen Belgeleri Oku (0 dosya)</button>\n'
      + '      </div>\n'
      + '    </div>\n'
      + '  <div id="mobGenelOneri" class="uyari-kutu bilgi" style="display:none"></div>'
      + '  <div id="mobGenelEksik" class="uyari-kutu sari" style="display:none"></div>'
      + '  <div class="izgara2">'
      + '    <div class="alan"><label>Belge Türü</label><select id="mg_tur"><option>Fatura</option><option>Sözleşme</option><option>Banka Dekontu</option><option>Makbuz</option><option>Cari Hesap</option></select></div>'
      + '    <div class="alan" id="mf_gtar"><label>Belge Tarihi</label><input id="mg_tar" placeholder="GG/AA/YYYY"></div>'
      + '    <div class="alan"><label>Belge / Fatura No</label><input id="mg_no"></div>'
      + '    <div class="alan" id="mf_gday"><label>Dayanak Açıklaması</label><input id="mg_dayanak"></div>'
      + '  </div>'
      + '  <div style="margin-top:8px"><div style="display:flex;justify-content:space-between;align-items:center"><strong>Alacak Kalemleri (Kod: 7168)</strong><button type="button" class="btn-mini" id="mGenelKalemEkleBtn">+ Kalem Ekle</button></div><div id="mGenelKalemListe" style="margin-top:6px"></div></div>'
      + '<div id="mGenelBVWrap" style="margin-top:8px"></div>'
      + '</div>';

    function kiraMod(m) {
      st.kiraMod = m;
      $("#mKira13").classList.toggle("aktif", m === "ornek13");
      $("#mKira7").classList.toggle("aktif", m === "ornek7");
      $("#mKira14").classList.toggle("aktif", m === "ornek14");
      document.querySelectorAll(".m14").forEach(function (e) { e.style.display = m === "ornek14" ? "" : "none"; });
      $("#mKiraSozEkleKutu").style.display = m === "ornek14" ? "block" : "none";
      $("#mKiraKalemWrap").style.display = m === "ornek14" ? "none" : "block";
      kiraUyariCiz();
    }
    $("#mKira13").onclick = function () { kiraMod("ornek13"); };
    $("#mKira7").onclick = function () { kiraMod("ornek7"); };
    $("#mKira14").onclick = function () { kiraMod("ornek14"); };
    $("#mKiraKalemEkleBtn").onclick = function () { st.kiraKalemler.push({ donem: "Kira " + (st.kiraKalemler.length + 1), tutar: $("#mk_aylik").value || "", faiz_turu: "yasal", faiz_baslangic: "", secili: true }); renderKiraKalem(); };

    function nafYol(y) {
      st.nafakaYol = y;
      $("#mNafIlam").classList.toggle("aktif", y === "ilam");
      $("#mNafAra").classList.toggle("aktif", y === "ara_karar");
      $("#mNafCocuk").classList.toggle("aktif", y === "cocuk_teslimi");
      $("#mCocukWrap").style.display = y === "cocuk_teslimi" ? "block" : "none";
      $("#mNafWrap").style.display = y === "cocuk_teslimi" ? "none" : "block";
    }
    $("#mNafIlam").onclick = function () { nafYol("ilam"); };
    $("#mNafAra").onclick = function () { nafYol("ara_karar"); };
    $("#mNafCocuk").onclick = function () { nafYol("cocuk_teslimi"); };
    $("#mAdmOzetBtn").onclick = function () {
      const t = "T.C. " + ($("#ma_adliye").value || "YEREL ADLİYE").toUpperCase() + " ADLİ DESTEK VE MAĞDUR HİZMETLERİ MÜDÜRLÜĞÜNE (ADM)\n\n"
        + "7343 s.K. ve 5395 s.K. m.41/A uyarınca Çocuk Teslimi / Kişisel İlişki talebidir.\n"
        + "Mahkeme: " + ($("#ma_mahkeme").value || "—") + "\nEsas/Karar: " + ($("#ma_esas").value || "—") + "\nÇocuk(lar): " + ($("#ma_cocuk").value || "—");
      $("#mAdmCikti").textContent = t; $("#mAdmCikti").style.display = "block";
    };
    $("#mGenelKalemEkleBtn").onclick = function () { st.genelKalemler.push({ aciklama: "Alacak " + (st.genelKalemler.length + 1), tutar: "", faiz_turu: "yasal", faiz_baslangic: "", secili: true }); renderGenelKalem(); };

    renderKiraKalem(); renderGenelKalem();
  }

  function kiraUyariCiz() {
    const el = $("#mKiraUyarilar"); if (!el) return;
    const u = kiraUyarilar({
      mod: st.kiraMod, kira_turu: $("#mk_turu").value, sozlesme_sekli: $("#mk_sekil").value,
      kira_baslangic: $("#mk_bas").value, aylik_kira: $("#mk_aylik").value,
      taahhut_tarihi: $("#mk_taahhut").value, tahliye_tarihi: $("#mk_tahliye").value, tasinmaz_adresi: $("#mk_adres").value
    }, st.kiraKalemler, $("#takipTarihi") ? $("#takipTarihi").value : "");
    el.innerHTML = u.kirmizi.map(function (m) { return '<div class="uyari-kutu kirmizi">🚨 ' + esc(m) + '</div>'; }).join("")
      + u.sari.map(function (m) { return '<div class="uyari-kutu sari">⚠️ ' + esc(m) + '</div>'; }).join("")
      + u.bilgi.map(function (m) { return '<div class="uyari-kutu bilgi">ℹ️ ' + esc(m) + '</div>'; }).join("");
  }

  function renderKiraKalem() {
    const el = $("#mKiraKalemListe"); if (!el) return;
    el.innerHTML = st.kiraKalemler.map(function (k, i) {
      return '<div style="display:flex;gap:6px;margin-bottom:6px;flex-wrap:wrap">'
        + '<input value="' + esc(k.donem) + '" data-ki="' + i + '" data-kf="donem" style="flex:1;min-width:120px" placeholder="Dönem">'
        + '<input value="' + esc(k.tutar) + '" data-ki="' + i + '" data-kf="tutar" style="width:90px" placeholder="Tutar">'
        + '<input value="' + esc(k.faiz_baslangic) + '" data-ki="' + i + '" data-kf="faiz_baslangic" style="width:105px" placeholder="GG/AA/YYYY">'
        + '</div>';
    }).join("");
    el.querySelectorAll("input").forEach(function (inp) {
      inp.addEventListener("input", function () { st.kiraKalemler[+inp.dataset.ki][inp.dataset.kf] = inp.value; kiraUyariCiz(); });
    });
  }

  function renderGenelKalem() {
    const el = $("#mGenelKalemListe"); if (!el) return;
    el.innerHTML = st.genelKalemler.map(function (k, i) {
      return '<div style="display:flex;gap:6px;margin-bottom:6px;flex-wrap:wrap">'
        + '<input value="' + esc(k.aciklama) + '" data-gi="' + i + '" data-gf="aciklama" style="flex:1;min-width:120px" placeholder="Açıklama">'
        + '<input value="' + esc(k.tutar) + '" data-gi="' + i + '" data-gf="tutar" style="width:90px" placeholder="Tutar">'
        + '<select data-gi="' + i + '" data-gf="para_birimi">' + ["TL","EUR","USD","GBP","CHF"].map(function (pb) { return '<option value="' + pb + '"' + ((k.para_birimi || "TL") === pb ? " selected" : "") + '>' + pb + '</option>'; }).join("") + '</select>'
        + '<input value="' + esc(k.faiz_baslangic) + '" data-gi="' + i + '" data-gf="faiz_baslangic" style="width:105px" placeholder="GG/AA/YYYY">'
        + '</div>';
    }).join("");
    el.querySelectorAll("input,select").forEach(function (inp) {
      inp.addEventListener("input", function () { st.genelKalemler[+inp.dataset.gi][inp.dataset.gf] = inp.value; });
      inp.addEventListener("change", function () { st.genelKalemler[+inp.dataset.gi][inp.dataset.gf] = inp.value; });
    });
  }

  function sekmeDegisti(tur) {
    mobPanelleriKur();
    try { mobBVHepsi(); } catch (e) {}  // v18: paneller geç kurulduğu için Borçlu Vekili alanı her sekme değişiminde çizilir
    try { if (global.UYAP_BRIDGE_SEKME_KUTU) global.UYAP_BRIDGE_SEKME_KUTU(); } catch (e) {}
    const isEk = tur === "kira" || tur === "nafaka" || tur === "genel";
    if ($("#mobKiraKart")) $("#mobKiraKart").style.display = tur === "kira" ? "block" : "none";
    if ($("#mobNafakaKart")) $("#mobNafakaKart").style.display = tur === "nafaka" ? "block" : "none";
    if ($("#mobGenelKart")) $("#mobGenelKart").style.display = tur === "genel" ? "block" : "none";
    const evrakKart = $("#evrakListesi") ? $("#evrakListesi").closest(".kart") : null;
    if (evrakKart && tur !== "ilam") evrakKart.style.display = isEk ? "none" : "block";
    if ($("#paraKurSatir") && tur !== "ilam") $("#paraKurSatir").style.display = isEk ? "none" : "";
    if (tur === "kira") kiraUyariCiz();
  }

  async function belgeOku(tur, file) {
    const durumEl = $("#ocrDurum");
    if (durumEl) durumEl.innerHTML = '<div class="uyari-kutu bilgi">Belge okunuyor (Gemini)…</div>';
    try {
      const prompt = tur === "kira"
        ? 'Kira sözleşmesi / yazılı tahliye taahhüdünü oku ve SADECE JSON döndür: {"onerilen_mod":"ornek13|ornek7|ornek14","kira_turu":"konut_catili|adi_10|hasilat_60","sozlesme_sekli":"yazili|sozlu","kira_baslangic":"","aylik_kira":0,"taahhut_tarihi":"","tahliye_tarihi":"","tasinmaz_adresi":"","okunamayan_alanlar":[],"tereddut_sorulari":[]}'
        : tur === "nafaka"
        ? 'Nafaka / çocuk teslimi kararını oku ve SADECE JSON döndür: {"onerilen_yol":"ilam|ara_karar|cocuk_teslimi","mahkeme":"","esas_no":"","karar_no":"","karar_tarihi":"","aylik_nafaka":0,"baslangic_tarihi":"","cocuklar":"","okunamayan_alanlar":[],"tereddut_sorulari":[]}'
        : 'Sözleşme/fatura/dekont/makbuzu oku ve SADECE JSON döndür: {"belge_turu":"Fatura","onerilen_sekme":"genel|bono|cek|ilam|kira|nafaka","oneri_nedeni":"","belge_tarihi":"","belge_no":"","dayanak_aciklama":"","kalemler":[{"aciklama":"","tutar":0,"faiz_turu":"yasal","faiz_baslangic":""}],"okunamayan_alanlar":[],"tereddut_sorulari":[]}' + ' PTT UETS: belgede tarafların veya vekillerin 15 haneli UETS adresi (XXXXX-XXXXX-XXXXX) yazıyorsa ayrıca "alacakli_uets", "borclu_uets", "borclu_vekili_uets" alanlarıyla döndür.' + ' PTT UETS: belgede tarafların veya vekillerin 15 haneli UETS adresi (XXXXX-XXXXX-XXXXX) yazıyorsa ayrıca "alacakli_uets", "borclu_uets", "borclu_vekili_uets" alanlarıyla döndür.' + ' PTT UETS: belgede tarafların veya vekillerin 15 haneli UETS adresi (XXXXX-XXXXX-XXXXX) yazıyorsa ayrıca "alacakli_uets", "borclu_uets", "borclu_vekili_uets" alanlarıyla döndür.';
      const v = await geminiOku(file, prompt);
      try { mobUetsOkuUygula(tur, v || {}); } catch (e) {}
      if (tur === "kira") {
        if (v.kira_baslangic) $("#mk_bas").value = v.kira_baslangic;
        if (v.aylik_kira) $("#mk_aylik").value = v.aylik_kira;
        if (v.taahhut_tarihi) $("#mk_taahhut").value = v.taahhut_tarihi;
        if (v.tahliye_tarihi) $("#mk_tahliye").value = v.tahliye_tarihi;
        if (v.tasinmaz_adresi) $("#mk_adres").value = v.tasinmaz_adresi;
        okunamadiKutusuCiz("mobKiraEksik", { kira_baslangic: "mf_kira_bas", aylik_kira: "mf_aylik", taahhut_tarihi: "mf_taahhut", tahliye_tarihi: "mf_tahliye", tasinmaz_adresi: "mf_adres" }, v.okunamayan_alanlar, v.tereddut_sorulari);
        kiraUyariCiz();
      } else if (tur === "nafaka") {
        if (v.mahkeme) { $("#mn_mahkeme").value = v.mahkeme; $("#ma_mahkeme").value = v.mahkeme; }
        if (v.esas_no) { $("#mn_esas").value = v.esas_no; $("#ma_esas").value = v.esas_no; }
        if (v.karar_no) $("#mn_karar").value = v.karar_no;
        if (v.karar_tarihi) $("#mn_ktar").value = v.karar_tarihi;
        if (v.aylik_nafaka) $("#mn_aylik").value = v.aylik_nafaka;
        if (v.baslangic_tarihi) $("#mn_bas").value = v.baslangic_tarihi;
        if (v.cocuklar) $("#ma_cocuk").value = v.cocuklar;
        okunamadiKutusuCiz("mobNafakaEksik", { mahkeme: "mf_nmah", esas_no: "mf_nesas", aylik_nafaka: "mf_naylik", baslangic_tarihi: "mf_nbas" }, v.okunamayan_alanlar, v.tereddut_sorulari);
      } else {
        if (v.belge_tarihi) $("#mg_tar").value = v.belge_tarihi;
        if (v.belge_no) $("#mg_no").value = v.belge_no;
        if (v.dayanak_aciklama) $("#mg_dayanak").value = v.dayanak_aciklama;
        if (Array.isArray(v.kalemler) && v.kalemler.length) { st.genelKalemler = v.kalemler.map(function (x) { return Object.assign({ secili: true }, x); }); renderGenelKalem(); }
        if (v.onerilen_sekme && v.onerilen_sekme !== "genel") { $("#mobGenelOneri").style.display = "block"; $("#mobGenelOneri").innerHTML = "💡 Önerilen sekme: <b>" + esc(v.onerilen_sekme.toUpperCase()) + "</b> (" + esc(v.oneri_nedeni || "") + ")"; }
        okunamadiKutusuCiz("mobGenelEksik", { belge_tarihi: "mf_gtar", dayanak_aciklama: "mf_gday" }, v.okunamayan_alanlar, v.tereddut_sorulari);
      }
      let oneriHtml = "";
      try {
        if (global.UYAP_ILAM && global.UYAP_ILAM.belgeTuruSekmeOnerisi) {
          const ipucu = tur === "genel" && v.onerilen_sekme && v.onerilen_sekme !== "genel" ? String(v.onerilen_sekme) + " " + (v.oneri_nedeni || "") : [v.belge_turu, v.ozet_notlar, v.oneri_nedeni].filter(Boolean).join(" ");
          if (tur === "genel" && v.onerilen_sekme && v.onerilen_sekme !== "genel") {
            const ad = { bono: "Bono", cek: "Çek", ilam: "⚖️ İlam", kira: "🏠 Kira & Tahliye", nafaka: "👨‍👩‍👧 Nafaka / ADM" }[v.onerilen_sekme];
            if (ad) oneriHtml = '<div class="uyari-kutu sari" style="margin-top:6px">💡 Belge başka bir sekmeye uygun görünüyor: <strong>' + esc(ad) + '</strong> sekmesine geçip orada yükleyebilirsiniz.</div>';
          } else {
            oneriHtml = global.UYAP_ILAM.belgeTuruSekmeOnerisi(ipucu, tur);
          }
        }
      } catch (oe) {}
      if (durumEl) durumEl.innerHTML = '<div class="uyari-kutu ok">Belge okundu. Okunamayan alanları mutlaka kontrol edin.</div>' + oneriHtml;
    } catch (e) {
      if (durumEl) durumEl.innerHTML = '<div class="uyari-kutu kirmizi">Belge okunamadı: ' + esc(e.message) + '</div>';
    }
  }

  function aktifEkXmlUret(tur) {
    const t = ortakTaraflariAl();
    const takip = ($("#takipTarihi") && $("#takipTarihi").value) || tarihTr(new Date());
    if (tur === "kira") {
      const se = document.querySelector('input[name="mKiraSozEkle"]:checked');
      return kiraXmlUret({
        vekil: t.vekil, alacakli: t.alacakli, borclular: t.borclular, borclu_vekilleri: tebligatBvGonder("kira", st.kiraBV), takip_tarihi: takip,
        kira: {
          mod: st.kiraMod, kira_turu: $("#mk_turu").value, sozlesme_sekli: $("#mk_sekil").value,
          kira_baslangic: $("#mk_bas").value, aylik_kira: $("#mk_aylik").value,
          taahhut_tarihi: $("#mk_taahhut").value, tahliye_tarihi: $("#mk_tahliye").value,
          tasinmaz_adresi: $("#mk_adres").value, kira_sozlesmesi_ekle: se ? se.value === "evet" : true
        },
        kalemler: st.kiraKalemler
      });
    }
    if (tur === "nafaka") {
      if (st.nafakaYol === "cocuk_teslimi") throw new Error("Çocuk teslimi için UYAP XML üretilmez; ADM Başvuru Özeti oluşturun.");
      return nafakaXmlUret({
        vekil: t.vekil, alacakli: t.alacakli, borclular: t.borclular, borclu_vekilleri: tebligatBvGonder("nafaka", st.nafakaBV), takip_tarihi: takip,
        nafaka: {
          yol: st.nafakaYol, mahkeme: $("#mn_mahkeme").value, esas_no: $("#mn_esas").value, karar_no: $("#mn_karar").value,
          karar_tarihi: $("#mn_ktar").value, aylik_nafaka: $("#mn_aylik").value, baslangic_tarihi: $("#mn_bas").value,
          isleyecek_talep: $("#mn_isleyecek").checked
        },
        kalemler: st.nafakaKalemler
      });
    }
    return genelXmlUret({
      vekil: t.vekil, alacakli: t.alacakli, borclular: t.borclular, borclu_vekilleri: tebligatBvGonder("genel", st.genelBV), takip_tarihi: takip,
      genel: { belge_turu: $("#mg_tur").value, belge_tarihi: $("#mg_tar").value, belge_no: $("#mg_no").value, dayanak_aciklama: $("#mg_dayanak").value },
      kalemler: st.genelKalemler
    });
  }


  function mobUetsGoster(o) { o = o || {}; return global.UYAP_UETS ? global.UYAP_UETS.birlestir(o.adres, o.uets) : String(o.adres || ""); }
  function mobEkBVOnizleme(tur) {
    if (global.UYAP_KV) return global.UYAP_KV.onizleme(tur);
    if (tur === "ilam" || tur === "bono" || tur === "cek") return "";
    const bv = tebligatMuhatabi(tur) === "borclu" ? [] : (st[tur + "BV"] || []).filter(function (v) { return (v.ad_soyad || "").trim(); });
    const tm = '<br><span style="color:#1e3a8a"><b>Tebligat Muhatabı: ' + (bv.length ? "Borçlu Vekili " + bv.map(function (v) { return "Av. " + esc(String(v.ad_soyad).replace(/^Av\.?\s*/i, "")); }).join(", ") + " (Tebligat K. m. 11)" : "Doğrudan Borçlu") + "</b></span>";
    return tm + (bv.length ? '<br><span style="color:#1e3a8a"><b>Borçlu Vekili (Tebligat K. m. 11 — Tebligat Vekile Çıkar):</b> ' + bv.map(function (v) { return esc(v.ad_soyad) + (mobUetsGoster(v) ? " — " + esc(mobUetsGoster(v)) : ""); }).join(", ") + "</span>" : "");
  }
  // Mobil PWA v15: İlam önizlemesinde Borçlu (Davalı), Borçlu Vekili ve gerçek TL işlemiş faiz
  function bvAltSatirHtml(tur) {
    if (global.UYAP_KV) {
      const notu = bvAdresNotu(global.UYAP_KV.etkin(tur));
      return notu ? '<br><span style="color:#1e3a8a"><b>' + esc(notu) + '</b></span>' : "";
    }
    if (["ilam", "kira", "nafaka", "genel", "rehin"].indexOf(tur) < 0 || tebligatMuhatabi(tur) === "borclu") return "";
    const bv = tebligatBvDolu(tur);
    const notu = bvAdresNotu(bv);
    return notu ? '<br><span style="color:#1e3a8a"><b>' + esc(notu) + '</b></span>' : "";
  }
  function mobIlamTaraflar(t) {
    const il = global.UYAP_ILAM && global.UYAP_ILAM.onizlemeVerisi ? global.UYAP_ILAM.onizlemeVerisi() : null;
    const etk = il && il.taraf === "davali" ? "Borçlu (Davacı)" : "Borçlu (Davalı)";
    let h = (t.borclular || []).map(function (b, i) { return "<b>" + etk + (t.borclular.length > 1 ? " " + (i + 1) : "") + ":</b> " + esc(b.ad || "—") + " (" + esc(b.kimlik || "TC/VKN yok") + (b.mersis && b.mersis !== b.kimlik ? " · MERSİS: " + esc(b.mersis) : "") + ") — " + esc(mobUetsGoster(b) || "Adres yok") + bvAltSatirHtml("ilam"); }).join("<br>") || "<b>" + etk + ":</b> —";
    const bv = global.UYAP_KV ? global.UYAP_KV.etkin("ilam") : (il && tebligatMuhatabi("ilam") !== "borclu" ? (il.borclu_vekilleri || []).filter(function (v) { return (v.ad_soyad || "").trim(); }) : []);
    h += bv.length ? '<br><span style="color:#1e3a8a"><b>Borçlu Vekili (Tebligat K. m. 11 — Tebligat Vekile Çıkar):</b> ' + bv.map(function (v) { return esc(v.ad_soyad) + (mobUetsGoster(v) ? " — " + esc(mobUetsGoster(v)) : ""); }).join(", ") + "</span>" : '<br><span class="kucuk">Borçlu vekili tespit edilmedi (tebligat borçlu asile çıkar).</span>';
    h += '<br><span style="color:#1e3a8a"><b>Tebligat Muhatabı: ' + (bv.length ? "Borçlu Vekili " + bv.map(function (v) { return "Av. " + esc(String(v.ad_soyad).replace(/^Av\.?\s*/i, "")); }).join(", ") + " (Tebligat K. m. 11)" : "Doğrudan Borçlu") + "</b></span>";
    return h;
  }
  function mobIlamKalemler() {
    const il = global.UYAP_ILAM && global.UYAP_ILAM.onizlemeVerisi ? global.UYAP_ILAM.onizlemeVerisi() : null;
    if (!il) return "";
    let h = '<div style="overflow-x:auto"><table style="width:100%;font-size:12px;border-collapse:collapse"><thead><tr><th style="text-align:left">Kalem</th><th>Anapara</th><th style="text-align:left">Faiz</th><th>İşlemiş Faiz</th><th>Toplam</th></tr></thead><tbody>'
      + il.rows.map(function (r) { return '<tr><td>' + esc(r.ad) + '</td><td style="text-align:right">' + esc(r.anapara) + '</td><td>' + esc(r.faiz) + '</td><td style="text-align:right">' + esc(r.islemis) + '</td><td style="text-align:right">' + esc(r.toplam) + "</td></tr>"; }).join("")
      + "</tbody></table></div><div style=\"margin:6px 0;font-size:13px\"><b>" + esc(il.toplam) + "</b></div>";
    h += (il.sari || []).map(function (m) { return '<div class="uyari-kutu" style="background:#fff4d1;border:1px solid #e0b040;color:#7a5200">⚠️ ' + esc(m) + "</div>"; }).join("");
    return h;
  }

  // Mobil v16: dönemsel faiz dökümü — üretilecek XML'deki 7182 satırları birebir gösterilir
  function mobDonemFaizOnizleme(tur) {
    let res;
    try { res = tur === "rehin" && global.UYAP_REHIN ? global.UYAP_REHIN.xmlUret() : (tur === "kira" || tur === "nafaka" || tur === "genel") ? aktifEkXmlUret(tur) : global.UYAP_APP_XML(); }
    catch (e) { return '<div class="uyari-kutu sari">Faiz dökümü hazırlanamadı: ' + esc(e.message) + "</div>"; }
    if (!res || !res.xml) return "";
    if (window.UYAP_V140 && ["genel","kira","nafaka","rehin"].indexOf(tur) >= 0) res = Object.assign({}, res, { xml: window.UYAP_V140.mobilXml(res.xml, tur) });
    let doc;
    try { doc = new DOMParser().parseFromString(res.xml, "application/xml"); } catch (e) { return ""; }
    const kalemler = Array.prototype.slice.call(doc.querySelectorAll("alacakKalemi"));
    if (!kalemler.length) return "";
    let ana = 0, faiz = 0, rows = "", grup = {};
    kalemler.forEach(function (k) {
      const kod = k.getAttribute("alacakKalemKod"), tut = parseFloat(k.getAttribute("alacakKalemTutar")) || 0;
      const ack = k.getAttribute("alacakKalemKodAciklama") || k.getAttribute("alacakKalemAdi") || "";
      const fz = kod === "7182" || kod === "7183";
      if (fz) faiz += tut; else ana += tut;
      const pb = ({ PRBRMTL:"TL", PRBRMEUR:"EUR", PRBRMUSD:"USD", PRBRMGBP:"GBP", PRBRMCHF:"CHF" })[k.getAttribute("tutarTur")] || "TL";
      if (!grup[pb]) grup[pb] = [0,0];
      grup[pb][fz ? 1 : 0] += tut;
      rows += '<tr' + (fz ? ' style="background:#eef6ff"' : "") + '><td>' + esc(fz ? "Geçmiş Gün Faizi" : (k.getAttribute("alacakKalemAdi") || "")) + '<br><small>' + esc(ack) + "</small></td><td>" + esc(kod) + '</td><td style="text-align:right">' + trSayi(tut) + " " + pb + "</td></tr>";
    });
    const ps = Object.keys(grup);
    if (ps.some(function (p) { return p !== "TL"; })) {
      return '<div style="overflow-x:auto;margin:6px 0"><b style="font-size:13px">Alacak Kalemleri ve Dönemsel Faiz Dökümü</b><table style="width:100%;font-size:12px;border-collapse:collapse"><thead><tr><th style="text-align:left">Kalem / Dönem</th><th>Kod</th><th>Tutar</th></tr></thead><tbody>' + rows
        + '</tbody></table>' + ps.map(function (p) { return '<div style="font-size:13px;margin-top:4px"><b>Toplam (' + p + '): Anapara ' + trSayi(grup[p][0]) + " " + p + " + İşlemiş Faiz " + trSayi(grup[p][1]) + " " + p + " = " + trSayi(grup[p][0] + grup[p][1]) + " " + p + "</b></div>"; }).join("") + "</div>";
    }
    return '<div style="overflow-x:auto;margin:6px 0"><b style="font-size:13px">Alacak Kalemleri ve Dönemsel Faiz Dökümü</b><table style="width:100%;font-size:12px;border-collapse:collapse"><thead><tr><th style="text-align:left">Kalem / Dönem</th><th>Kod</th><th>Tutar</th></tr></thead><tbody>' + rows
      + '</tbody></table><div style="font-size:13px;margin-top:4px"><b>Genel Toplam: Anapara ' + trSayi(ana) + " TL + İşlemiş Faiz " + trSayi(faiz) + " TL = " + trSayi(ana + faiz) + " TL</b></div></div>";
  }

  function onizlemeAc(tur, paylas, onConfirm) {
    if ((tur === "bono" || tur === "cek") && window.UYAP_V140 && !onizlemeAc.__gec) {
      if (tur === "cek" && window.UYAP_V137 && !window.UYAP_V137.onayEksik()) return;
      window.UYAP_V140.kontrol().then(function (ok) {
        if (!ok) return;
        onizlemeAc.__gec = true;
        try { return onizlemeAc(tur, paylas, onConfirm); }
        finally { onizlemeAc.__gec = false; }
      });
      return;
    }
    const modal = $("#mobOnizlemeModal");
    if (!modal) return onConfirm();
    st.onizlemePaylas = !!paylas;
    const t = ortakTaraflariAl();
    let baslik = tur.toUpperCase(), kirmizi = [];
    if (tur === "kira") {
      baslik = st.kiraMod === "ornek14" ? "Örnek 14 — Yazılı Tahliye Taahhüdü" : st.kiraMod === "ornek13" ? "Örnek 13 — Haciz ve Tahliye" : "Örnek 7 — Kira Sadece Haciz";
      kirmizi = kiraUyarilar({ mod: st.kiraMod, kira_turu: $("#mk_turu").value, sozlesme_sekli: $("#mk_sekil").value, kira_baslangic: $("#mk_bas").value, aylik_kira: $("#mk_aylik").value, taahhut_tarihi: $("#mk_taahhut").value, tahliye_tarihi: $("#mk_tahliye").value, tasinmaz_adresi: $("#mk_adres").value }, st.kiraKalemler, $("#takipTarihi") ? $("#takipTarihi").value : "").kirmizi;
    } else if (tur === "nafaka") {
      baslik = st.nafakaYol === "ara_karar" ? "Nafaka — Ara Karar (Örnek 7 · Kod 9009)" : "Nafaka — İlamlı (Örnek 4-5 · Kod 1045)";
    } else if (tur === "rehin" && global.UYAP_REHIN) {
      baslik = global.UYAP_REHIN.modAdi();
      kirmizi = global.UYAP_REHIN.kirmizi();
    } else if (tur === "genel") {
      baslik = "Genel Haciz — Örnek 7 (Kod 1407)";
    } else if (tur === "ilam") {
      baslik = "İlamlı İcra Takibi — Örnek 4-5";
    }
    $("#mobOnizlemeIcerik").innerHTML = ''
      + '<div class="uyari-kutu bilgi"><strong>Takip Türü:</strong> ' + esc(baslik) + '</div>'
      + '<div style="font-size:13px;margin:8px 0"><b>Alacaklı:</b> ' + esc(t.alacakli.ad || "—") + ((window.UYAP_V138 && window.UYAP_V138.ekAdlar().length) ? " ve " + window.UYAP_V138.ekAdlar().map(esc).join(" ve ") : "") + (mobUetsGoster(t.alacakli) ? " — " + esc(mobUetsGoster(t.alacakli)) : "") + '<br>' + (tur === "ilam" ? mobIlamTaraflar(t) : '<b>Borçlu(lar):</b> ' + (t.borclular.map(function (b) { return esc(b.ad || "—") + (mobUetsGoster(b) ? " — " + esc(mobUetsGoster(b)) : "") + bvAltSatirHtml(tur); }).join(", ") || "—") + mobEkBVOnizleme(tur)) + '<br><b>Vekil:</b> ' + esc(t.vekil.adsoyad || "—") + '</div>'
      + (tur === "ilam" ? mobIlamKalemler() : mobDonemFaizOnizleme(tur))
      + (kirmizi.length ? kirmizi.map(function (m) { return '<div class="uyari-kutu kirmizi">🚨 ' + esc(m) + '</div>'; }).join("") : '<div class="uyari-kutu ok">✅ Kırmızı hukuki uyarı yok. Bilgileri kontrol ettiyseniz XML indirebilirsiniz.</div>');
    $("#mobOnizlemeKirmiziWrap").style.display = kirmizi.length ? "block" : "none";
    $("#mobOnizlemeKirmiziChk").checked = false;
    $("#mobOnizlemeOnaylaBtn").onclick = async function () {
      if (kirmizi.length && !$("#mobOnizlemeKirmiziChk").checked) { alert("Kırmızı uyarıyı onaylamadan devam edilemez."); return; }
      if (!(await kimlikTeyitGerekliyse())) return;
      modal.style.display = "none";
      onConfirm();
    };
    $("#mobOnizlemeKapatBtn").onclick = function () { modal.style.display = "none"; };
    modal.style.display = "flex";
  }




  // ==================== Mobil PWA v19: Borçlu vekilini borçlunun adres satırına yaz + UYAP PDF '?' karakter temizliği ====================
  function bvAdresNotu(bvList) {
    const U = global.UYAP_UETS;
    return (bvList || []).map(function (v) {
      let ad = String(v.ad_soyad || v.ad || "").trim().replace(/^(av\.?|avukat)\s+/i, "").trim();
      if (!ad) return "";
      const ay = U && U.ayir ? U.ayir(v.adres, v.uets) : { adres: v.adres || "", uets: v.uets || "" };
      const p = ["Vekili: Av. " + ad];
      if (ay && ay.uets) p.push("PTT UETS: " + ay.uets);
      if (ay && String(ay.adres || "").trim()) p.push(String(ay.adres).trim());
      return p.join(" - ") + " (Tebligat K. m.11)";
    }).filter(Boolean).join(" / ");
  }
  function borcluAdresineVekilEkle(xml, bvList) {
    const notu = bvAdresNotu(bvList);
    if (!notu || !xml) return xml;
    try {
      const doc = new DOMParser().parseFromString(xml, "application/xml");
      if (doc.querySelector("parsererror")) return xml;
      const taraflar = Array.prototype.slice.call(doc.querySelectorAll("dosya > taraf"));
      taraflar.forEach(function (t) {
        const rol = t.querySelector("rolTur");
        if (!rol || rol.getAttribute("rolID") !== "22") return;
        const kk = t.querySelector("kisiKurumBilgileri"); if (!kk) return;
        let adr = kk.querySelector("adres");
        if (!adr) {
          adr = doc.createElement("adres");
          adr.setAttribute("id", "adres_bv_" + (t.getAttribute("id") || "borclu"));
          const kurum = !!kk.querySelector("kurum");
          adr.setAttribute("adresTuru", kurum ? "ADRTR00002" : "ADRTR00001");
          adr.setAttribute("adresTuruAciklama", kurum ? "Yurt İçi İşyeri Adresi" : "Yurt İçi İkametgah Adresi");
          kk.appendChild(adr);
        }
        const mevcut = (adr.getAttribute("adres") || "").trim();
        if (mevcut.indexOf("Vekili: Av.") >= 0) return;
        adr.setAttribute("adres", ((mevcut ? mevcut + " - " : "") + notu).slice(0, 500));
      });
      const decl = (xml.match(/^<\?xml[^>]*\?>/) || ['<?xml version="1.0" encoding="utf-8"?>'])[0];
      return decl + "\n" + new XMLSerializer().serializeToString(doc.documentElement);
    } catch (e) { return xml; }
  }
  function uyapXmlKarakterTemizle(xml) {
    return typeof xml === "string" ? xml.replace(/[\u2014\u2013\u2012\u2015\u2212\u00b7\u2022\u2027\u2010\u2011]/g, "-") : xml;
  }
  global.UYAP_BVADRES = { notu: bvAdresNotu, ekle: borcluAdresineVekilEkle, temizle: uyapXmlKarakterTemizle };

  // ==================== Mobil PWA v19: Taraf Kimlik / MERSİS / VKN Kontrolü (tüm takip türleri) ====================
  const kimlikOnayDurum = {};
  const KIMLIK_KURUM_KELIME = /(LİMİTED|LIMITED|LTD|A\.?\s?Ş\.?|ANONİM|ŞTİ|ŞİRKET|KOOPERATİF|VAKFI|DERNE[KĞ]|BANKASI|HOLDİNG|SİGORTA|BELEDİYE|BAKANLI[KĞ]|MÜDÜRLÜ[KĞ]|ÜNİVERSİTE|KURUMU|TİCARET)/i;
  function kimlikTcOk(v) { const b = global.UYAP_BRIDGE; return b && b.tcGecerli ? b.tcGecerli(v) : /^\d{11}$/.test(v); }
  function kimlikVknOk(v) { const b = global.UYAP_BRIDGE; return b && b.vknGecerli ? b.vknGecerli(v) : /^\d{10}$/.test(v); }
  function kimlikTaraflari() {
    const t = ortakTaraflariAl();
    const liste = [{ onek: "alacakli", etiket: "Alacaklı", p: t.alacakli || {} }];
    (t.borclular || []).forEach(function (b, i) { liste.push({ onek: "borclu" + i, etiket: "Borçlu " + (i + 1), p: b || {} }); });
    return liste.map(function (x) {
      const p = x.p, tip = String(p.tip || "kisi");
      const ad = String(p.ad || "").trim();
      const kimlik = String(p.kimlik || "").replace(/\s/g, "");
      const mersis = String(p.mersis || "").replace(/\s/g, "");
      const kurum = tip === "kurum" || tip === "tuzel" || KIMLIK_KURUM_KELIME.test(ad) || mersis.length === 16 || (kimlik.length === 10 && tip !== "kisi");
      return { onek: x.onek, etiket: x.etiket, tip: tip, ad: ad, kimlik: kimlik, mersis: mersis, vd: String(p.vergi_dairesi || "").trim(), kurum: kurum };
    });
  }
  function kimlikImza(t) { return [t.kurum ? "K" : "G", t.ad, t.kimlik, t.mersis, t.vd].join("|"); }
  function kimlikOnayli(t) { return kimlikOnayDurum[t.onek] === kimlikImza(t); }
  function kimlikRozet(t) {
    if (!t.kurum) {
      if (!t.kimlik) return '<span style="color:#b42318"><b>✖ T.C. Kimlik No girilmemiş</b></span>';
      return kimlikTcOk(t.kimlik) ? '<span style="color:#1f7a4d"><b>✔ T.C. Kimlik No geçerli (kontrol hanesi doğru)</b></span>' : '<span style="color:#b42318"><b>✖ T.C. Kimlik No geçersiz (11 hane ve kontrol hanesi tutmalı)</b></span>';
    }
    const r = [];
    if (!t.kimlik) r.push('<span style="color:#7a5200"><b>⚠ Vergi No girilmemiş</b></span>');
    else r.push(/^\d{10}$/.test(t.kimlik) && kimlikVknOk(t.kimlik) ? '<span style="color:#1f7a4d"><b>✔ Vergi No geçerli</b></span>' : '<span style="color:#b42318"><b>✖ Vergi No geçersiz (10 hane)</b></span>');
    if (!t.vd) r.push('<span style="color:#7a5200"><b>⚠ Vergi Dairesi girilmemiş</b></span>');
    if (!t.mersis) r.push('<span style="color:#7a5200"><b>⚠ MERSİS No girilmemiş</b></span>');
    else if (!/^\d{16}$/.test(t.mersis)) r.push('<span style="color:#b42318"><b>✖ MERSİS No 16 hane olmalı</b></span>');
    else if (t.kimlik && t.mersis.startsWith("0") && t.mersis.slice(1, 11) !== t.kimlik) r.push('<span style="color:#b42318"><b>✖ MERSİS içindeki VKN, Vergi No ile uyuşmuyor</b></span>');
    else r.push('<span style="color:#1f7a4d"><b>✔ MERSİS No 16 hane</b></span>');
    return r.join(" · ");
  }
  function kimlikKontrolCiz() {
    const kap = $("#mTarafKimlikKontrol"); if (!kap) return;
    let h = '<div style="font-weight:700;color:#1e3a8a;margin-bottom:4px">🔍 Taraf Kimlik / MERSİS / VKN Kontrolü</div>'
      + '<div class="kucuk" style="margin-bottom:6px">Sistem numarayı doğru okumuş olsa bile her taraf için kontrol edip teyit kutusunu işaretleyin. XML oluştururken eksik teyit varsa tekrar sorulur.</div>';
    kimlikTaraflari().forEach(function (t) {
      const onay = kimlikOnayli(t);
      h += '<div style="border:1px solid ' + (onay ? "#1f7a4d" : "#e0b040") + ';background:' + (onay ? "#f1faf4" : "#fffdf5") + ';border-radius:8px;padding:8px 10px;margin-bottom:6px">'
        + '<div><b>' + esc(t.etiket) + ':</b> ' + esc(t.ad || "—") + ' <span class="kucuk">(' + (t.kurum ? "Şirket / Tüzel Kişi" : "Gerçek Kişi") + ')</span></div>';
      if (t.kurum) {
        h += '<div class="alan" style="margin-top:4px"><label>Vergi No</label><input type="text" inputmode="numeric" data-mkimlik-alan="kimlik" data-onek="' + t.onek + '" maxlength="11" value="' + esc(t.kimlik) + '"></div>'
          + '<div class="izgara2"><div class="alan"><label>Vergi Dairesi</label><input type="text" data-mkimlik-alan="vergi_dairesi" data-onek="' + t.onek + '" value="' + esc(t.vd) + '"></div>'
          + '<div class="alan"><label>MERSİS No</label><input type="text" inputmode="numeric" data-mkimlik-alan="mersis" data-onek="' + t.onek + '" maxlength="16" value="' + esc(t.mersis) + '"></div></div>';
      } else {
        h += '<div class="alan" style="margin-top:4px"><label>T.C. Kimlik No</label><input type="text" inputmode="numeric" data-mkimlik-alan="kimlik" data-onek="' + t.onek + '" maxlength="11" value="' + esc(t.kimlik) + '"></div>';
      }
      h += '<div class="kucuk" style="margin-top:4px">' + kimlikRozet(t) + '</div>'
        + '<label style="display:flex;gap:6px;align-items:flex-start;margin-top:6px;font-weight:600"><input type="checkbox" data-mkimlik-onay="' + t.onek + '" ' + (onay ? "checked" : "") + ' style="margin-top:3px"><span>'
        + (t.kurum ? "Şirketin Vergi No, Vergi Dairesi ve MERSİS bilgilerini kontrol ettim, doğrudur" : "T.C. Kimlik Numarasını kontrol ettim, doğrudur") + '</span></label></div>';
    });
    kap.innerHTML = h;
  }
  function kimlikAlanYaz(onek, alan, deger) {
    let el = null;
    if (onek === "alacakli") el = $({ kimlik: "#al_kimlik", mersis: "#al_mersis", vergi_dairesi: "#al_vd" }[alan]);
    else {
      const i = +onek.replace("borclu", "");
      const kart = document.querySelectorAll("#borcluListesi .alt-kart")[i];
      if (kart) el = kart.querySelector({ kimlik: ".br-kimlik", mersis: ".br-mersis", vergi_dairesi: ".br-vd" }[alan]);
    }
    if (!el) return false;
    el.value = deger;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }
  document.addEventListener("change", function (e) {
    const t = e.target; if (!t || !t.dataset) return;
    if (t.dataset.mkimlikOnay) {
      const taraf = kimlikTaraflari().find(function (x) { return x.onek === t.dataset.mkimlikOnay; });
      if (t.checked && taraf) kimlikOnayDurum[t.dataset.mkimlikOnay] = kimlikImza(taraf); else delete kimlikOnayDurum[t.dataset.mkimlikOnay];
      kimlikKontrolCiz();
    } else if (t.dataset.mkimlikAlan) {
      kimlikAlanYaz(t.dataset.onek, t.dataset.mkimlikAlan, t.value); kimlikKontrolCiz();
    } else {
      setTimeout(kimlikKontrolCiz, 150);
    }
  });
  document.addEventListener("input", function (e) {
    const t = e.target; if (t && t.dataset && (t.dataset.mkimlikAlan || t.dataset.mkimlikOnay)) return;
    clearTimeout(kimlikZaman); kimlikZaman = setTimeout(kimlikKontrolCiz, 300);
  });
  let kimlikZaman = null;
  function kimlikTeyitModal() {
    return new Promise(function (resolve) {
      let m = $("#kimlikTeyitModal");
      if (!m) { m = document.createElement("div"); m.id = "kimlikTeyitModal"; document.body.appendChild(m); }
      m.style.cssText = "position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:99999;display:flex;align-items:center;justify-content:center;padding:12px";
      const satir = kimlikTaraflari().map(function (t) {
        return '<li style="margin:4px 0"><b>' + esc(t.etiket) + ':</b> ' + esc(t.ad || "—") + (t.kurum
          ? ' · Vergi No: <b>' + esc(t.kimlik || "—") + '</b> · Vergi Dairesi: <b>' + esc(t.vd || "—") + '</b> · MERSİS No: <b>' + esc(t.mersis || "—") + '</b>'
          : ' · T.C. Kimlik No: <b>' + esc(t.kimlik || "—") + '</b>') + (kimlikOnayli(t) ? ' <span style="color:#1f7a4d">✔ teyit edildi</span>' : ' <span style="color:#b42318">✖ teyit bekliyor</span>') + '<br><span class="kucuk">' + kimlikRozet(t) + '</span></li>';
      }).join("");
      m.innerHTML = '<div style="background:#fff;border-radius:10px;max-width:640px;width:100%;padding:14px 16px;max-height:90vh;overflow:auto">'
        + '<h3 style="margin-top:0;color:#1e3a8a">🔍 Taraf Kimlik Kontrolü</h3>'
        + '<p><b>Şirketler için MERSİS / Vergi No / Vergi Dairesi, gerçek kişiler için T.C. Kimlik Numarası kontrol edildi mi?</b></p>'
        + '<ul style="padding-left:18px">' + satir + '</ul>'
        + '<div style="display:flex;flex-direction:column;gap:8px;margin-top:12px">'
        + '<button type="button" id="kimlikTeyitEvet" class="btn btn-ana">✓ Evet, Kontrol Ettim — XML Oluştur</button>'
        + '<button type="button" id="kimlikTeyitGeri" class="btn btn-ikincil">← Geri Dön ve Düzenle</button></div></div>';
      const kapat = function (s) { m.style.display = "none"; resolve(s); };
      $("#kimlikTeyitEvet").onclick = function () { kimlikTaraflari().forEach(function (t) { kimlikOnayDurum[t.onek] = kimlikImza(t); }); kimlikKontrolCiz(); kapat(true); };
      $("#kimlikTeyitGeri").onclick = function () { kapat(false); const k = $("#mTarafKimlikKontrol"); if (k) k.scrollIntoView({ behavior: "smooth", block: "center" }); };
    });
  }
  async function kimlikTeyitGerekliyse() {
    if (!$("#mTarafKimlikKontrol")) return true;
    kimlikKontrolCiz();
    if (!kimlikTaraflari().some(function (t) { return !kimlikOnayli(t); })) return true;
    return await kimlikTeyitModal();
  }
  if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", function () { setTimeout(kimlikKontrolCiz, 900); });

  // ==================== Mobil PWA v19: Tebligat Muhatabı (Karşı Taraf Avukatı — Tebligat K. m. 11) ====================
  const tebligatDurum = { ilam: "vekil", kira: "vekil", nafaka: "vekil", genel: "vekil", rehin: "vekil" };
  const tebligatOcr = { ilam: false, kira: false, nafaka: false, genel: false, rehin: false };
  function tebligatMuhatabi(tur) {
    if (global.UYAP_KV) return global.UYAP_KV.etkin(tur).length ? "vekil" : "borclu";
    return tebligatDurum[tur] === "borclu" ? "borclu" : "vekil";
  }
  function tebligatBvHam(tur) {
    if (global.UYAP_KV) return global.UYAP_KV.etkin(tur);
    if (tur === "ilam") { const il = global.UYAP_ILAM && global.UYAP_ILAM.onizlemeVerisi ? global.UYAP_ILAM.onizlemeVerisi() : null; return il ? (il.borclu_vekilleri || []) : []; }
    return st[tur + "BV"] || [];
  }
  function tebligatBvDolu(tur) { return tebligatBvHam(tur).filter(function (v) { return v && String(v.ad_soyad || v.ad || "").trim(); }); }
  function tebligatBvGonder(tur, liste) {
    if (global.UYAP_KV) return global.UYAP_KV.etkin(tur);
    return tebligatMuhatabi(tur) === "borclu" ? [] : (liste || []);
  }
  function tebligatKap(tur) {
    if (tur === "ilam") return $("#m_ilamTebligatSecim");
    return $("#" + (tur === "kira" ? "mKiraBVWrap" : tur === "nafaka" ? "mNafakaBVWrap" : tur === "rehin" ? "mRehinBVWrap" : "mGenelBVWrap"));
  }
  function tebligatHtml(tur) {
    const bv = tebligatBvDolu(tur), sec = tebligatMuhatabi(tur);
    const adlar = bv.map(function (v) { return "Av. " + esc(String(v.ad_soyad || v.ad || "").replace(/^Av\.?\s*/i, "")); }).join(", ");
    function opt(val, baslik, alt) {
      return '<label style="display:flex;gap:8px;align-items:flex-start;padding:8px 10px;margin:4px 0;border-radius:8px;border:2px solid ' + (sec === val ? "#1e3a8a" : "#d6d3cb") + ';background:' + (sec === val ? "#e8eefc" : "#fff") + '">'
        + '<input type="radio" name="' + tur + 'TebligatMuhatabi" value="' + val + '" data-tebligat-tur="' + tur + '" ' + (sec === val ? "checked" : "") + ' style="margin-top:3px">'
        + '<span><b>' + baslik + '</b><br><span class="kucuk">' + alt + '</span></span></label>';
    }
    let h = '<div style="font-weight:700;color:#1e3a8a;margin-bottom:4px">📬 Tebligat Muhatabı (Karşı Taraf Avukatı — Tebligat K. m. 11)</div>'
      + '<div style="margin-bottom:4px"><b>Karşı tarafta avukat (Borçlu Vekili) var mı? Tebligat kime çıksın?</b></div>'
      + opt("vekil", "⚖️ Avukata (Borçlu Vekiline) Çıksın — Tebligat K. m. 11 (Zorunlu / Önerilen)", "Avukatlı ilamlarda tebligat vekile yapılmazsa takip iptal edilebilir — Tebligat K. m. 11.")
      + opt("borclu", "👤 Doğrudan Borçluya (Asile) Çıksın", "Borçlu vekili XML'e ve tebligata yazılmaz.");
    if (sec === "vekil") {
      h += bv.length ? '<div class="kucuk" style="color:#1f7a4d;margin-top:4px">Tebligat Muhatabı: <b>Borçlu Vekili ' + adlar + '</b> (Tebligat K. m. 11) — borçlu vekili bilgileri XML\'e yazılır.</div>'
        : '<div class="kucuk" style="color:#7a5200;margin-top:4px">Borçlu vekili girilmedi. Karşı tarafın avukatı varsa "+ Borçlu Vekili Ekle" ile ekleyin; yoksa "Doğrudan Borçluya" seçin.</div>';
    } else {
      h += (bv.length || tebligatOcr[tur]) ? '<div style="margin-top:6px;padding:8px 10px;background:#fff4d1;border:1px solid #e0b040;border-radius:8px;color:#7a5200"><b>⚠️ Dikkat:</b> ' + (bv.length ? 'Karşı taraf vekili (' + adlar + ') girilmiş görünüyor. ' : 'Belgede karşı taraf vekili tespit edilmişti. ') + 'Avukatla takip edilen işlerde tebligatın asile yapılması Tebligat K. m. 11 uyarınca geçersiz sayılabilir ve takip iptal edilebilir.</div>'
        : '<div class="kucuk" style="margin-top:4px">Tebligat Muhatabı: <b>Doğrudan Borçlu</b></div>';
    }
    h += '<div class="kucuk" style="margin-top:4px;color:#555">ℹ️ Borçlu vekili XML\'de borçlu tarafına bağlı ayrı bir &lt;VekilKisi borcluVekiliMi="E"&gt; kaydı olarak yazılır. UYAP\'a yükledikten sonra "Tamamlanmayan Dosyalarım"da borçlu vekilinin göründüğünü kontrol edin.</div>';
    return '<div class="tebligatSecimKutu" data-tebligat-kutu="' + tur + '" style="margin:10px 0;padding:10px 12px;background:#eef3ff;border:2px solid #1e3a8a;border-radius:8px">' + h + '</div>';
  }
  function tebligatCiz(tur) {
    const kap = tebligatKap(tur); if (!kap) return;
    if (tur === "ilam") { kap.innerHTML = tebligatHtml(tur); const w = $("#m_ilam_bv_wrap"); if (w) w.style.display = tebligatMuhatabi("ilam") === "borclu" ? "none" : ""; return; }
    let kutu = kap.querySelector('[data-tebligat-kutu="' + tur + '"]');
    if (!kutu) { kap.insertAdjacentHTML("afterbegin", tebligatHtml(tur)); kutu = kap.querySelector('[data-tebligat-kutu="' + tur + '"]'); }
    else { const tmp = document.createElement("div"); tmp.innerHTML = tebligatHtml(tur); kutu.replaceWith(tmp.firstChild); }
    const gizle = tebligatMuhatabi(tur) === "borclu";
    Array.prototype.forEach.call(kap.children, function (ch) { if (ch !== kap.querySelector('[data-tebligat-kutu="' + tur + '"]')) ch.style.display = gizle ? "none" : ""; });
  }
  function tebligatHepsiCiz() { ["ilam", "kira", "nafaka", "genel", "rehin"].forEach(tebligatCiz); }
  function tebligatOcrIsaretle(tur, varMi) {
    if (global.UYAP_KV && varMi) {
      let bulunan = [];
      if (tur === "ilam") { const il = global.UYAP_ILAM && global.UYAP_ILAM.onizlemeVerisi ? global.UYAP_ILAM.onizlemeVerisi() : null; bulunan = il ? (il.borclu_vekilleri || []) : []; }
      else if (tur === "rehin" && global.UYAP_REHIN) bulunan = global.UYAP_REHIN.borcluVekilleri() || [];
      else bulunan = st[tur + "BV"] || [];
      global.UYAP_KV.ocr(tur, bulunan);
    }
    tebligatOcr[tur] = !!varMi; if (varMi) tebligatDurum[tur] = "vekil"; tebligatCiz(tur); }
  document.addEventListener("change", function (e) {
    const t = e.target; if (!t || !t.dataset || !t.dataset.tebligatTur) return;
    tebligatDurum[t.dataset.tebligatTur] = t.value === "borclu" ? "borclu" : "vekil";
    tebligatCiz(t.dataset.tebligatTur);
  });
  document.addEventListener("input", function (e) {
    const t = e.target; if (!t || !t.dataset) return;
    if (t.dataset.bv === "ad_soyad") setTimeout(function () { tebligatCiz("ilam"); }, 0);
    if (t.dataset.mbv && t.dataset.k === "ad_soyad") { const tur = t.dataset.mbv; setTimeout(function () { tebligatCiz(tur); }, 0); }
  });
  global.UYAP_TEBLIGAT = { muhatabi: tebligatMuhatabi, gonder: tebligatBvGonder, ciz: tebligatCiz, hepsi: tebligatHepsiCiz, ocr: tebligatOcrIsaretle };
  // ==================== Mobil v18: Borçlu Vekili (Tebligat K. m. 11) + PTT UETS Adresi (Kira / Nafaka / Genel Haciz) ====================
  function mobBVCiz(tur) {
    const kap = $("#" + (tur === "kira" ? "mKiraBVWrap" : tur === "nafaka" ? "mNafakaBVWrap" : tur === "rehin" ? "mRehinBVWrap" : "mGenelBVWrap"));
    if (!kap) return;
    const key = tur + "BV";
    const lst = st[key] || (st[key] = []);
    let h = '<div style="display:flex;justify-content:space-between;align-items:center;margin:6px 0"><strong>Borçlu Vekili (Tebligat K. m.11)</strong>'
      + '<button type="button" class="btn-mini" data-mbv-ekle="' + tur + '">+ Borçlu Vekili Ekle</button></div>';
    if (!lst.length) h += '<div class="kucuk">Borçlu vekili yok (varsa + Borçlu Vekili Ekle ile ekleyebilirsiniz).</div>';
    h += lst.map(function (v, i) {
      if (global.UYAP_UETS) { const p = global.UYAP_UETS.ayir(v.adres, v.uets); v.adres = p.adres; v.uets = p.uets; }
      return '<div style="border:1px solid var(--cizgi);border-radius:8px;padding:8px;margin-bottom:6px;background:#fff">'
        + '<div style="display:flex;gap:6px;margin-bottom:6px"><input type="text" data-mbv="' + tur + '" data-k="ad_soyad" data-i="' + i + '" value="' + esc(v.ad_soyad || "") + '" placeholder="Av. Ad Soyad" style="flex:1">'
        + '<button type="button" class="btn-mini" data-mbv-sil="' + tur + '" data-i="' + i + '">Sil</button></div>'
        + '<div class="alan" style="margin-top:6px"><label>TC / VKN (varsa)</label><input type="text" data-mbv="' + tur + '" data-k="tc" data-i="' + i + '" maxlength="11" inputmode="numeric" value="' + esc(v.tc || v.kimlik || "") + '" placeholder="Borçlu vekilinin TC veya vergi no"></div>'
        + '<div class="izgara2"><input type="text" data-mbv="' + tur + '" data-k="baro_sicil" data-i="' + i + '" value="' + esc(v.baro_sicil || "") + '" placeholder="Baro/Sicil No">'
        + '<input type="text" data-mbv="' + tur + '" data-k="adres" data-i="' + i + '" value="' + esc(v.adres || "") + '" placeholder="Adres"></div>'
        + '<div class="alan" style="margin-top:6px"><label>PTT UETS Adresi</label><input type="text" data-mbv="' + tur + '" data-k="uets" data-i="' + i + '" maxlength="25" value="' + esc(v.uets || "") + '" placeholder="Örn: 16336-33266-65275"></div></div>';
    }).join("");
    kap.innerHTML = h;
  }
  function mobBVHepsi() { ["kira", "nafaka", "genel", "rehin"].forEach(function (t) { mobBVCiz(t); tebligatCiz(t); }); tebligatCiz("ilam"); }
  document.addEventListener("click", function (e) {
    const t = e.target; if (!t || !t.dataset) return;
    if (t.dataset.mbvEkle) { const tur = t.dataset.mbvEkle; (st[tur + "BV"] = st[tur + "BV"] || []).push({ ad_soyad: "", baro_sicil: "", adres: "", uets: "" }); mobBVCiz(tur); }
    if (t.dataset.mbvSil) { const tur = t.dataset.mbvSil; (st[tur + "BV"] || []).splice(+t.dataset.i, 1); mobBVCiz(tur); }
  });
  document.addEventListener("input", function (e) {
    const t = e.target; if (!t || !t.dataset || !t.dataset.mbv) return;
    const v = (st[t.dataset.mbv + "BV"] || [])[+t.dataset.i]; if (v) v[t.dataset.k] = t.value;
  });
  function mobUetsOkuUygula(tur, v) {
    const U = global.UYAP_UETS; if (!U || !v) return;
    const alU = U.kodBul(v.alacakli_uets, v.kiraya_veren && v.kiraya_veren.uets, v.alacakli && v.alacakli.uets);
    const boU = U.kodBul(v.borclu_uets, v.kiraci && v.kiraci.uets, v.borclu && v.borclu.uets);
    if (alU && $("#al_uets") && !$("#al_uets").value) $("#al_uets").value = alU;
    const br = global.UYAP_BRIDGE;
    if (boU && br && br.borclularTopla && br.setIlkBorclu) { const b0 = br.borclularTopla()[0]; if (b0 && !b0.uets) br.setIlkBorclu(Object.assign({}, b0, { uets: boU })); }
    let bv = Array.isArray(v.borclu_vekilleri) ? v.borclu_vekilleri.filter(function (x) { return x && (x.ad_soyad || x.ad); }) : [];
    if (!bv.length && v.borclu_vekili_uets && U.kodBul(v.borclu_vekili_uets)) bv = [{ ad_soyad: "", baro_sicil: "", adres: "", uets: U.kodBul(v.borclu_vekili_uets) }];
    if (bv.length) { st[tur + "BV"] = bv.map(function (x) { const o = typeof x === "string" ? { ad_soyad: x, baro_sicil: "", adres: "", uets: "" } : Object.assign({ ad_soyad: "", baro_sicil: "", adres: "", uets: "" }, x); if (U) { const p = U.ayir(o.adres, o.uets); o.adres = p.adres; o.uets = p.uets; } return o; }); }
    mobBVCiz(tur);
    if (bv.length) tebligatOcrIsaretle(tur, true); else tebligatCiz(tur);
  }
  if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", function () { setTimeout(mobBVHepsi, 700); });

  // ==================== Mobil v17: ✍️ Manuel İşlemiş Faiz sekmesi (Kira / Nafaka / Genel Haciz) ====================
  function mfMobTakip() { const t = $("#takipTarihi"); return (t && t.value) || tarihTr(new Date()); }
  function mfMobGorunur(tur, kartId) {
    const k = $(kartId);
    return !!(global.UYAP_BRIDGE && global.UYAP_BRIDGE.getTur() === tur) && k && k.style.display !== "none";
  }
  function mfNafakaListesi() {
    if (st.nafakaKalemler && st.nafakaKalemler.length) return st.nafakaKalemler;
    if (st.__mfNafakaOto && st.__mfNafakaOtoAnahtar === mfNafakaAnahtar()) return st.__mfNafakaOto;
    const aylik = yuvarla(sayiCoz(($("#mn_aylik") || {}).value));
    const bas = tarihCoz(($("#mn_bas") || {}).value);
    const out = [];
    if (aylik > 0 && bas) {
      let cur = bas, son = tarihCoz(mfMobTakip()) || new Date(), c = 0;
      while (cur <= son && c < 120) {
        out.push({ aciklama: (cur.getMonth() + 1) + "/" + cur.getFullYear() + " Birikmiş Nafaka", tutar: aylik, faiz_turu: "yasal", faiz_baslangic: tarihTr(cur), secili: true });
        cur = ayEkle(cur, 1); c++;
      }
    }
    st.__mfNafakaOto = out; st.__mfNafakaOtoAnahtar = mfNafakaAnahtar();
    return out;
  }
  function mfNafakaAnahtar() { return [($("#mn_aylik") || {}).value, ($("#mn_bas") || {}).value, mfMobTakip()].join("|"); }
  function mfNafakaYazilabilir() {
    if (!(st.nafakaKalemler && st.nafakaKalemler.length)) st.nafakaKalemler = mfNafakaListesi().map(function (k) { return Object.assign({}, k); });
    return st.nafakaKalemler;
  }
  function mfEkSatir(k, ad, takip) {
    const M = global.UYAP_MANUEL_FAIZ;
    const t = yuvarla(sayiCoz(k.tutar));
    const bas = String(k.faiz_baslangic || "").trim();
    const fd = mfKademeliFaizDetay(k, t, bas, takip, k.faiz_turu || "yasal", k.ozel_oran);
    const gecerli = !!(bas && tarihCoz(bas));
    const elle = String(k.manuel_islemis_faiz == null ? "" : k.manuel_islemis_faiz);
    const ft = fd.ft || k.faiz_turu || "yasal";
    return { ad: ad, tutar: t, para: "TL", basGoster: bas, okunamadi: !gecerli && ft !== "yok", secim: k.faiz_secim || "",
      oran: k.manuel_oran || "", elleTutarGiris: elle, elleTutar: elle.trim() !== "", dokum: gecerli ? (fd.dokum || []) : [],
      faiz: gecerli ? (Number(fd.faiz) || 0) : 0, secili: k.secili !== false,
      otoEtiket: ({ yasal: "Dönemsel Yasal", ticari: "Dönemsel Ticari Avans", ticari_avans: "Dönemsel Ticari Avans", mevduat: "Dönemsel Mevduat", yok: "Faizsiz" })[k.faiz_turu || "yasal"] || "Dönemsel Yasal" };
  }
  function mfEkDegistir(liste, i, alan, v, sonra) {
    const k = liste[i]; if (!k) return;
    if (alan === "bas") k.faiz_baslangic = v;
    else if (alan === "secim") k.faiz_secim = v;
    else if (alan === "oran") k.manuel_oran = v;
    else if (alan === "tutar") k.manuel_islemis_faiz = v;
    if (sonra) sonra();
  }
  function mfMobEkKur() {
    const M = global.UYAP_MANUEL_FAIZ; if (!M || global.__mfMobEk) return; global.__mfMobEk = true;
    M.kaydet("kira", {
      kapId: "mfPanelKira", sonra: "#mKiraKalemListe",
      gorunur: function () { return mfMobGorunur("kira", "#mobKiraKart") || (!!(global.UYAP_BRIDGE && global.UYAP_BRIDGE.getTur() === "kira")); },
      satirlar: function () { return (st.kiraKalemler || []).map(function (k) { return mfEkSatir(k, k.donem || "Kira", mfMobTakip()); }); },
      degistir: function (i, alan, v) { mfEkDegistir(st.kiraKalemler, i, alan, v, function () { renderKiraKalem(); if (typeof kiraUyariCiz === "function") kiraUyariCiz(); }); }
    });
    M.kaydet("nafaka", {
      kapId: "mfPanelNafaka", sonra: "#mNafWrap", ic: "son",
      gorunur: function () { return !!(global.UYAP_BRIDGE && global.UYAP_BRIDGE.getTur() === "nafaka") && st.nafakaYol !== "cocuk_teslimi"; },
      satirlar: function () { return mfNafakaListesi().map(function (k) { return mfEkSatir(k, k.aciklama || "Birikmiş Nafaka", mfMobTakip()); }); },
      degistir: function (i, alan, v) { mfEkDegistir(mfNafakaYazilabilir(), i, alan, v, null); }
    });
    M.kaydet("genel", {
      kapId: "mfPanelGenel", sonra: "#mGenelKalemListe",
      gorunur: function () { return !!(global.UYAP_BRIDGE && global.UYAP_BRIDGE.getTur() === "genel"); },
      satirlar: function () { return (st.genelKalemler || []).map(function (k) { return mfEkSatir(k, k.aciklama || "Alacak", mfMobTakip()); }); },
      degistir: function (i, alan, v) { mfEkDegistir(st.genelKalemler, i, alan, v, function () { renderGenelKalem(); }); }
    });
  }
  if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", function () { setTimeout(mfMobEkKur, 600); });
  global.UYAP_EK = {
    v140: { st: st, ciz: renderGenelKalem, nafaka: function (yaz) { return yaz ? mfNafakaYazilabilir() : mfNafakaListesi(); } },
    _ic: { mfKademeliFaizDetay: mfKademeliFaizDetay, donemFaizXml: donemFaizXml, xmlVekilVeTaraflar: xmlVekilVeTaraflar, ortakTaraflariAl: ortakTaraflariAl, geminiOku: geminiOku, okunamadiKutusuCiz: okunamadiKutusuCiz, mfEkSatir: mfEkSatir, mfEkDegistir: mfEkDegistir, mfMobTakip: mfMobTakip },
    sekmeDegisti: sekmeDegisti,
    belgeOku: belgeOku,
    xmlUret: aktifEkXmlUret,
    borcluVekilleri: function (tur) { return st[tur + "BV"] || []; },
    onizlemeAc: onizlemeAc,
    kiraXmlUret: kiraXmlUret,
    nafakaXmlUret: nafakaXmlUret,
    genelXmlUret: genelXmlUret,
    kiraUyarilar: kiraUyarilar
  };
})(typeof window !== "undefined" ? window : globalThis);
