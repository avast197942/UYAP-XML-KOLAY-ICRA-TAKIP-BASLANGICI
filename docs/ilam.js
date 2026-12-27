/* UYAP-XML Mobil PWA — İlam (Mahkeme Kararı) Modülü (v4)
 * %100 cihazda çalışır: TCMB MT04 yıllık devre mevduat faizi, kademeli yasal/ticari faiz,
 * 2026 brüt-net kesinti tahmini, kesinleşme uyarısı, Borçlu Vekili (Tebligat K. m.11),
 * Gemini okuma + opsiyonel Qwen çapraz teyit, 2026 UYAP <ilam> XML.
 */
(function (global) {
  "use strict";

  const LS_QWEN = "uyap_pwa_qwen_v1";
  const LS_GEMINI = "uyap_pwa_gemini_key_v1";
  const $ = function (s, p) { return (p || document).querySelector(s); };
  const esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]; }); };

  // ===== v7: OpenRouter ücretsiz model yönetimi (ölü model göçü + 404/429/503 yedeği) =====
  // Not: OpenRouter'da şu an aktif "qwen/...:free" modeli yok (qwen3-235b-a22b:free 9 Ekim 2026'da kaldırıldı).
  // Bu yüzden ücretsiz çapraz teyit için OpenRouter'ın ücretsiz yönlendiricisi ve canlı doğrulanmış ücretsiz modeller kullanılır.
  const QWEN_VARSAYILAN_MODEL = "openrouter/free";
  const QWEN_YEDEK_MODELLER = ["openrouter/free", "nvidia/nemotron-3.5-lightning:free", "nvidia/nemotron-3.5-super-vl:free", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"];
  const QWEN_OLU_MODELLER = ["qwen/qwen3-235b-a22b:free", "qwen/qwen-2.5-72b-instruct:free", "qwen/qwen3-235b-a22b"];
  function qwenOpenRouterMi(qa) {
    const sag = String((qa && qa.saglayici) || "").toLowerCase();
    const ep = String((qa && qa.endpoint) || "");
    if (sag === "dashscope" || /dashscope/i.test(ep)) return false;
    return sag === "openrouter" || /openrouter\.ai/i.test(ep) || (!sag && !ep);
  }
  function qwenModelGocur(qa) {
    qa = qa || {};
    const m = String(qa.model || "").trim();
    if (qwenOpenRouterMi(qa) && (!m || QWEN_OLU_MODELLER.indexOf(m) >= 0)) { qa.model = QWEN_VARSAYILAN_MODEL; return { ayar: qa, degisti: true }; }
    return { ayar: qa, degisti: false };
  }
  function qwenAyarGocVeKaydet() {
    try {
      const ham = localStorage.getItem(LS_QWEN);
      if (!ham) return;
      const qa = JSON.parse(ham) || {};
      const g = qwenModelGocur(qa);
      if (g.degisti) { localStorage.setItem(LS_QWEN, JSON.stringify(g.ayar)); }
    } catch (e) {}
  }
  function qwenJsonAyikla(txt) {
    txt = String(txt || "").trim().replace(/^\s*\x60{3}(?:json)?\s*|\s*\x60{3}\s*$/g, "").trim();
    const jm = txt.match(/\{[\s\S]*\}/);
    return JSON.parse(jm ? jm[0] : txt);
  }
  // Döner: {ok, parsed, model, status, hata}
  async function qwenCagirYedekli(qa, messages) {
    const g = qwenModelGocur(Object.assign({}, qa));
    const ilk = String(g.ayar.model || QWEN_VARSAYILAN_MODEL).trim();
    const adaylar = [ilk];
    if (qwenOpenRouterMi(qa)) QWEN_YEDEK_MODELLER.forEach(function (m) { if (adaylar.indexOf(m) < 0) adaylar.push(m); });
    let sonDurum = 0, sonHata = "";
    for (let i = 0; i < adaylar.length; i++) {
      try {
        const qr = await fetch(qa.endpoint, {
          method: "POST",
          headers: { "Authorization": "Bearer " + qa.api_key, "Content-Type": "application/json" },
          body: JSON.stringify({ model: adaylar[i], temperature: 0.0, messages: messages })
        });
        sonDurum = qr.status;
        if (qr.ok) {
          const qd = await qr.json();
          try {
            const parsed = qwenJsonAyikla(((((qd.choices || [])[0] || {}).message || {}).content || ""));
            return { ok: true, parsed: parsed, model: (qd && qd.model) || adaylar[i], status: 200 };
          } catch (je) { sonHata = "JSON çözülemedi"; if (!qwenOpenRouterMi(qa)) break; continue; }
        }
        sonHata = "HTTP " + qr.status;
        if (!(qwenOpenRouterMi(qa) && [404, 408, 429, 500, 502, 503, 504].indexOf(qr.status) >= 0)) break;
      } catch (ne) { sonHata = ne.message || String(ne); if (!qwenOpenRouterMi(qa)) break; }
    }
    return { ok: false, status: sonDurum, hata: sonHata || ("HTTP " + sonDurum) };
  }
  // Belge türü farklıysa doğru sekmeyi öner
  const SEKME_ADLARI = { bono: "Bono", cek: "Çek", adi: "Adi Senet", ilam: "⚖️ İlam", kira: "🏠 Kira & Tahliye", nafaka: "👨‍👩‍👧 Nafaka / ADM", genel: "📄 Genel Haciz (7)" };
  function belgeTuruSekmeOnerisi(metin, mevcutSekme) {
    const t = String(metin || "").toLocaleLowerCase("tr-TR");
    if (!t) return "";
    const farkliBelge = /(değil|degil|olmayıp|olmayip|ait değil)|fatura|e-arşiv|e arşiv|dekont|makbuz|sözleşme|kira|tahliye taahh|nafaka|bono|senet|çek\b/.test(t);
    if (!farkliBelge) return "";
    let hedef = "";
    if (/fatura|e-arşiv|e arşiv|dekont|makbuz|cari hesap/.test(t)) hedef = "genel";
    else if (/nafaka|çocuk teslim/.test(t)) hedef = "nafaka";
    else if (/kira sözleşme|tahliye taahh|kira kontrat/.test(t)) hedef = "kira";
    else if (/\bbono\b/.test(t)) hedef = "bono";
    else if (/\bçek\b/.test(t)) hedef = "cek";
    else if (/senet/.test(t)) hedef = "adi";
    else if (/sözleşme/.test(t)) hedef = "genel";
    if (!hedef || hedef === mevcutSekme) return "";
    return '<div class="uyari-kutu sari" style="margin-top:6px">💡 <strong>Bu belge ' + esc(SEKME_ADLARI[mevcutSekme] || mevcutSekme) + ' sekmesine uygun görünmüyor.</strong> Lütfen üstteki <strong>' + esc(SEKME_ADLARI[hedef]) + '</strong> sekmesine geçip belgeyi orada yükleyin.</div>';
  }
  qwenAyarGocVeKaydet();
  const xmlEsc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" })[c]; }); };
  const yuvarla = function (x) { return Math.round((Number(x) + Number.EPSILON) * 100) / 100; };
  const trSayi = function (x, b) { if (b === undefined) b = 2; return Number(x || 0).toLocaleString("tr-TR", { minimumFractionDigits: b, maximumFractionDigits: b }); };

  const MT04_YEDEK = {
    "2021-01":19.00,"2021-02":18.20,"2021-03":20.22,"2021-04":20.50,"2021-05":20.75,"2021-06":20.50,"2021-07":20.92,"2021-08":20.10,"2021-09":20.10,"2021-10":20.00,"2021-11":19.76,"2021-12":25.50,
    "2022-01":27.17,"2022-02":25.50,"2022-03":27.24,"2022-04":26.05,"2022-05":22.00,"2022-06":30.00,"2022-07":32.50,"2022-08":31.00,"2022-09":31.00,"2022-10":28.00,"2022-11":32.50,"2022-12":32.50,
    "2023-01":34.50,"2023-02":34.50,"2023-03":39.00,"2023-04":39.00,"2023-05":45.00,"2023-06":48.00,"2023-07":45.00,"2023-08":49.00,"2023-09":60.00,"2023-10":60.00,"2023-11":61.00,"2023-12":66.00,
    "2024-01":62.00,"2024-02":62.00,"2024-03":80.00,"2024-04":75.00,"2024-05":75.00,"2024-06":58.00,"2024-07":60.00,"2024-08":58.00,"2024-09":55.00,"2024-10":54.00,"2024-11":54.00,"2024-12":55.00,
    "2025-01":50.00,"2025-02":45.00,"2025-03":46.00,"2025-04":52.00,"2025-05":50.50,"2025-06":49.22,"2025-07":47.06,"2025-08":50.00,"2025-09":44.00,"2025-10":44.25,"2025-11":44.50,"2025-12":42.00,
    "2026-01":40.50,"2026-02":40.50,"2026-03":43.00,"2026-04":44.50,"2026-05":45.50,"2026-06":45.25,"2026-07":45.17,"2026-08":43.00,"2026-09":42.00,"2026-10":43.50
  };
  let mt04Oranlar = Object.assign({}, MT04_YEDEK);
  let mt04Meta = { canli: false, son_ay: "2026-10", son_oran: 43.5 };
  let avansSatirlar = [];

  const YASAL_KADEME = [
    { t: new Date(2006, 0, 1), o: 9.0 },
    { t: new Date(2024, 5, 1), o: 24.0 },
    { t: new Date(2026, 6, 31), o: 31.0 }
  ];

  const ILAM_KODLARI = {
    "7172": ["Asıl Alacak", "1"], "8719": ["Kıdem Tazminatı", "1"], "9216": ["Kıdem Tazminatı (Net)", "1"],
    "6664": ["İhbar Tazminatı", "1"], "9217": ["İhbar Tazminatı (Net)", "1"], "8723": ["Fazla Mesai", "1"],
    "9220": ["UBGT UCRETİ", "1"], "8721": ["Yıllık İzin Ücreti", "1"], "9984": ["işçi ücret alacağı", "1"],
    "6659": ["Haftasonu Tazminatı", "1"], "12800": ["Maddi Tazminat", "1"], "12032": ["Manevi Tazminat", "1"],
    "9472": ["İnkar Tazminatı", "1"], "7188": ["Mahkeme vekalet Ücreti", "1"], "8709": ["Yargı giderleri", "1"],
    "8732": ["Harç", "0"], "8960": ["Peşin Harç", "1"], "10496": ["Diğer Alacaklar", "0"]
  };
  const FAIZ_KODLARI = {
    yasal: ["FAIZT00002", "Adi Kanuni Faiz"],
    mevduat: ["FAIZT00011", "Bankalarca 1 Yıla Kadar Vadeli Mevduatlara Fiilen Uygulanan Azami Faiz (TL)"],
    ticari_avans: ["FAIZT00005", "Ticari Avans Faizi"]
  };

  function tarihCoz(s) {
    if (!s) return null;
    const m = String(s).trim().match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/);
    if (m) return new Date(+m[3], +m[2] - 1, +m[1]);
    const iso = String(s).trim().match(/^(\d{4})-(\d{2})-(\d{2})$/);
    if (iso) return new Date(+iso[1], +iso[2] - 1, +iso[3]);
    return null;
  }
  function tarihTr(d) {
    if (!d) return "";
    return String(d.getDate()).padStart(2, "0") + "/" + String(d.getMonth() + 1).padStart(2, "0") + "/" + d.getFullYear();
  }
  function gunFarki(d0, d1) {
    const utc0 = Date.UTC(d0.getFullYear(), d0.getMonth(), d0.getDate());
    const utc1 = Date.UTC(d1.getFullYear(), d1.getMonth(), d1.getDate());
    return Math.round((utc1 - utc0) / 86400000);
  }
  function yilEkle(d, n) {
    const y = d.getFullYear() + n, m = d.getMonth(), g = d.getDate();
    const dt = new Date(y, m, g);
    if (dt.getMonth() !== m) return new Date(y, m, 28);
    return dt;
  }
  function mt04Bul(d) {
    const ay = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0");
    if (mt04Oranlar[ay] != null) return { o: Number(mt04Oranlar[ay]), ay: ay };
    const aylar = Object.keys(mt04Oranlar).sort();
    const onc = aylar.filter(function (a) { return a <= ay; });
    const sec = onc.length ? onc[onc.length - 1] : aylar[0];
    return { o: Number(mt04Oranlar[sec]), ay: sec };
  }

  function mevduatFaiziYillikDevre(anapara, bas, son) {
    if (anapara <= 0 || !bas || !son || bas >= son) return { faiz: 0, son_oran: 0, dokum: [] };
    let toplam = 0, sonOran = 0, k = 0;
    const dokum = [];
    while (true) {
      const d0 = yilEkle(bas, k);
      if (d0 >= son) break;
      const d1n = yilEkle(bas, k + 1);
      const d1 = d1n < son ? d1n : son;
      const m = mt04Bul(d0);
      sonOran = m.o;
      const gun = gunFarki(d0, d1);
      const f = yuvarla(anapara * m.o / 100 * gun / 365);
      dokum.push({ devre: k + 1, bas: tarihTr(d0), son: tarihTr(d1), gun: gun, oran: m.o, faiz: f });
      toplam += f;
      k++;
    }
    return { faiz: yuvarla(toplam), son_oran: sonOran, dokum: dokum };
  }

  function kademeliFaiz(anapara, bas, son, tablo) {
    if (anapara <= 0 || !bas || !son || bas >= son || !tablo.length) return { faiz: 0, son_oran: 0, dokum: [] };
    let d = bas, toplam = 0, sonOran = tablo[tablo.length - 1].o;
    const dokum = [];
    while (d < son) {
      const uyg = tablo.filter(function (x) { return x.t <= d; });
      const o = uyg.length ? uyg[uyg.length - 1].o : tablo[0].o;
      sonOran = o;
      const snr = tablo.filter(function (x) { return x.t > d; });
      const d1 = (snr.length && snr[0].t < son) ? snr[0].t : son;
      const gun = gunFarki(d, d1);
      const f = yuvarla(anapara * o / 100 * gun / 365);
      dokum.push({ bas: tarihTr(d), son: tarihTr(d1), gun: gun, oran: o, faiz: f });
      toplam += f;
      d = d1;
    }
    return { faiz: yuvarla(toplam), son_oran: sonOran, dokum: dokum };
  }

  function gv2026(matrah) {
    const dilim = [[190000, 0.15], [400000, 0.20], [1500000, 0.27], [5300000, 0.35], [Infinity, 0.40]];
    let v = 0, alt = 0;
    for (let i = 0; i < dilim.length; i++) {
      const ust = dilim[i][0], o = dilim[i][1];
      if (matrah > alt) v += (Math.min(matrah, ust) - alt) * o;
      alt = ust;
    }
    return v;
  }

  function brutNetTuru(kod, ad) {
    const k = String(kod || ""), a = String(ad || "").toLowerCase();
    if (k === "8719" || k === "9216" || a.includes("kıdem") || a.includes("kidem")) return "kidem";
    if (k === "6664" || k === "9217" || a.includes("ihbar")) return "ihbar";
    if (["8723","9220","8721","9984","6659"].includes(k) || /(fazla mesai|ubgt|yıllık izin|yillik izin|hafta tatili|ücret|ucret)/.test(a)) return "ucret";
    return null;
  }

  function brutNetHesapla(brut, tur) {
    const sgk = tur === "ucret" ? brut * 0.14 : 0;
    const iss = tur === "ucret" ? brut * 0.01 : 0;
    const matrah = Math.max(0, brut - sgk - iss);
    const gv = tur === "kidem" ? 0 : gv2026(matrah);
    const dv = brut * 0.00759;
    return { net: yuvarla(Math.max(0, brut - sgk - iss - gv - dv)), sgk: yuvarla(sgk), iss: yuvarla(iss), gv: yuvarla(gv), dv: yuvarla(dv) };
  }

  const KESINLESME_KURALLARI = [
    [/menfi\s+tespit|istirdat.{0,40}menfi|menfi.{0,40}istirdat|borçlu\s+olmadığının\s+tespiti/i, "Menfi tespit veya menfi tespitten dönüşen istirdat ilamıdır (eklentileri dahil).", "İİK m. 72/5 · HGK 2018/55 E., 2020/130 K."],
    [/boşanma|velayet|soybağı|babalık|evlat\s+edinme|aile\s+mahkemesi|isim\s+tashih|yaş\s+tashih/i, "Aile veya kişiler hukukuna ilişkin ilamdır (eklentileri dahil).", "HMK m. 350/2, 367/2"],
    [/tapu\s+iptal|tescil|taşınmazın\s+aynı|ortaklığın\s+giderilmesi|izale[\-\s]?i\s+şüyu|şufa|önalım|geçit\s+hakkı|elatmanın\s+önlenmesi/i, "Taşınmazın aynına ilişkin ilamdır.", "HMK m. 350/2, 367/2"],
    [/tenfiz|yabancı\s+mahkeme.{0,30}tanı/i, "Yabancı mahkeme kararının tenfizi / tanınması ilamıdır.", "MÖHUK m. 57/2"],
    [/gemi.{0,30}ayni|gemi\s+sicil/i, "Gemi ve ayni haklara ilişkin ilamdır.", "İİK m. 31/a"],
    [/ağır\s+ceza|asliye\s+ceza|ceza\s+mahkemesi/i, "Ceza mahkemesi ilamı / mahkûmiyet eklentisidir.", "5275 s.K. m. 4"],
    [/sayıştay/i, "Sayıştay ilamıdır.", "6085 s.K. m. 53"]
  ];

  function kesinlesmeKontrol(opts) {
    const metin = [opts.dava_turu || "", opts.mahkeme || "", opts.aciklama || ""].join(" ").toLowerCase();
    const nedenler = [], dayanaklar = [];
    KESINLESME_KURALLARI.forEach(function (k) { if (k[0].test(metin)) { nedenler.push(k[1]); dayanaklar.push(k[2]); } });
    const gerektirir = !!(opts.ai_gerektirir || nedenler.length);
    const kesVar = !!tarihCoz(opts.kesinlesme_tarihi);
    const uyari = gerektirir && !kesVar;
    return {
      gerektirir: gerektirir,
      uyari_goster: uyari,
      baslik: uyari ? "⚠️ BU İLAM KESİNLEŞMELİ — Kesinleşmeden icraya konulamaz!" : "",
      neden: nedenler.join(" ") || opts.ai_neden || (gerektirir ? "Kesinleşme şartına tabi ilamdır." : ""),
      dayanak: dayanaklar.join(" | ") || (gerektirir ? "HMK m. 350/2, 367/2 / İİK m. 72/5" : "")
    };
  }

  function ilamHesapla(kalemler, takipStr, mod) {
    const takip = tarihCoz(takipStr) || new Date();
    const isNet = mod === "net";
    let bAna = 0, bFaiz = 0, nAna = 0, nFaiz = 0;
    const calcF = function (ana, ft, bas) {
      if (ana <= 0 || ft === "yok" || !bas || bas >= takip) return { faiz: 0, son_oran: 0, dokum: [] };
      if (ft === "mevduat") return mevduatFaiziYillikDevre(ana, bas, takip);
      if (ft === "ticari_avans") return kademeliFaiz(ana, bas, takip, avansSatirlar.length ? avansSatirlar : [{ t: new Date(2024, 0, 1), o: 44.25 }]);
      return kademeliFaiz(ana, bas, takip, YASAL_KADEME);
    };
    const outK = (kalemler || []).map(function (k) {
      const tutar = yuvarla(Math.max(0, Number(String(k.tutar || 0).replace(",", ".")) || 0));
      const bnTur = k.brut_mu ? brutNetTuru(k.tur_kodu, k.ad) : null;
      const bn = bnTur ? brutNetHesapla(tutar, bnTur) : null;
      const netTutar = bn ? bn.net : tutar;
      const bas = tarihCoz(k.faiz_baslangic);
      const fb = calcF(tutar, k.faiz_turu || "yasal", bas);
      const fn = bn ? calcF(netTutar, k.faiz_turu || "yasal", bas) : fb;
      bAna += tutar; bFaiz += fb.faiz; nAna += netTutar; nFaiz += fn.faiz;
      const esas = (isNet && bn) ? netTutar : tutar;
      const isl = (isNet && bn) ? fn.faiz : fb.faiz;
      return Object.assign({}, k, { brut_tutar: tutar, net_tutar: netTutar, esas_tutar: esas, islemis_faiz: isl, toplam: yuvarla(esas + isl), son_oran: fb.son_oran });
    });
    return {
      takip_tarihi: tarihTr(takip),
      hesap_modu: isNet ? "net" : "brut",
      kalemler: outK,
      brut_anapara: yuvarla(bAna), brut_faiz: yuvarla(bFaiz), genel_toplam_brut: yuvarla(bAna + bFaiz),
      net_anapara: yuvarla(nAna), net_faiz: yuvarla(nFaiz), genel_toplam_net: yuvarla(nAna + nFaiz),
      secili_anapara: yuvarla(isNet ? nAna : bAna),
      secili_faiz: yuvarla(isNet ? nFaiz : bFaiz),
      secili_toplam: yuvarla((isNet ? nAna : bAna) + (isNet ? nFaiz : bFaiz))
    };
  }

  // ==================== DURUM & ARAYÜZ ====================
  const st = {
    taraf: "davaci",
    davaci: {}, davali: {},
    davaci_vekilleri: [], davali_vekilleri: [], borclu_vekilleri: [],
    tumKalemler: [], kalemler: [],
    kesinlesme_serhi_var: false, kesinlesme_gerektirir: false, kesinlesme_nedeni: "", ozet_notlar: "",
    sonHesap: null, sonKes: null
  };

  function loadQwenAyar() { try { const qa = JSON.parse(localStorage.getItem(LS_QWEN) || "null") || {}; return qwenModelGocur(qa).ayar; } catch (e) { return {}; } }
  function saveQwenAyar(o) { try { localStorage.setItem(LS_QWEN, JSON.stringify(o)); } catch (e) {} }

  function guncelleHesap() {
    if (typeof document === "undefined") return;
    const mod = ($('input[name="m_ilam_mod"]:checked') || { value: "brut" }).value;
    const takip = ($("#takipTarihi") && $("#takipTarihi").value) || tarihTr(new Date());
    const h = ilamHesapla(st.kalemler, takip, mod);
    st.sonHesap = h;
    const kes = kesinlesmeKontrol({
      mahkeme: ($("#m_ilam_mahkeme") || {}).value,
      dava_turu: ($("#m_ilam_dava_turu") || {}).value,
      aciklama: st.ozet_notlar,
      kesinlesme_tarihi: ($("#m_ilam_kes_tarih") || {}).value,
      ai_gerektirir: st.kesinlesme_gerektirir,
      ai_neden: st.kesinlesme_nedeni
    });
    st.sonKes = kes;

    const ku = $("#m_ilam_kes_uyari");
    if (ku) {
      ku.style.display = kes.uyari_goster ? "block" : "none";
      if (kes.uyari_goster) {
        $("#m_ilam_kes_baslik").textContent = kes.baslik;
        $("#m_ilam_kes_neden").textContent = kes.neden + (kes.dayanak ? " (" + kes.dayanak + ")" : "");
      }
    }
    const roz = $("#m_ilam_mt04_rozet");
    if (roz) roz.textContent = "TCMB Mevduat (MT04): %" + trSayi(mt04Meta.son_oran) + " (" + mt04Meta.son_ay + ", " + (mt04Meta.canli ? "Canlı" : "Yedek") + ")";

    const oz = $("#m_ilam_ozet");
    if (oz) {
      oz.innerHTML =
        '<div class="uyari-kutu ok" style="margin:6px 0"><strong>GENEL TOPLAM (BRÜT): ' + trSayi(h.genel_toplam_brut) + " TL</strong> (Anapara " + trSayi(h.brut_anapara) + " + Faiz " + trSayi(h.brut_faiz) + ")</div>" +
        '<div class="uyari-kutu bilgi" style="margin:6px 0"><strong>TAHMİNİ GENEL TOPLAM (NET · 2026): ' + trSayi(h.genel_toplam_net) + " TL</strong> (Net Anapara " + trSayi(h.net_anapara) + " + Faiz " + trSayi(h.net_faiz) + ")</div>" +
        '<div class="kucuk">Seçili Mod: <b>' + (h.hesap_modu === "net" ? "TAHMİNİ NET" : "BRÜT") + " — " + trSayi(h.secili_toplam) + " TL</b> · Peşin Harç: 0 TL (Harçlar K. m.29)</div>";
    }
    const canli = $("#canliOzet");
    if (canli && global.UYAP_BRIDGE && global.UYAP_BRIDGE.getTur() === "ilam") {
      canli.innerHTML = '<div><strong>İlamlı Takip Toplamı (' + (h.hesap_modu === "net" ? "Net" : "Brüt") + '):</strong> ' + trSayi(h.secili_toplam) + ' TL (' + h.kalemler.length + ' kalem)</div>';
    }
    h.kalemler.forEach(function (hk, i) {
      const el = $("#m_ilam_k_ozet_" + i);
      if (el) el.textContent = "İşlemiş Faiz: " + trSayi(hk.islemis_faiz) + " TL · Toplam: " + trSayi(hk.toplam) + " TL";
    });
  }

  function renderKalemler() {
    const kap = $("#m_ilam_kalemler"); if (!kap) return;
    if (!st.kalemler.length) {
      kap.innerHTML = '<div class="kucuk" style="padding:8px 0">Henüz kalem yok — karar PDF/fotoğraf yükleyin veya "+ Kalem Ekle"ye dokunun.</div>';
      guncelleHesap(); return;
    }
    const kodSec = Object.keys(ILAM_KODLARI).map(function (k) { return [k, k + " - " + ILAM_KODLARI[k][0]]; });
    kap.innerHTML = st.kalemler.map(function (k, i) {
      return '<div style="border:1px solid var(--cizgi);border-radius:8px;padding:8px;margin-bottom:8px;background:#fff">' +
        '<div style="display:flex;gap:6px;align-items:center;margin-bottom:6px">' +
        '<input type="text" value="' + esc(k.ad) + '" data-ik="ad" data-i="' + i + '" placeholder="Kalem adı" style="flex:1">' +
        '<button type="button" class="btn-mini" data-ik-sil="' + i + '">Sil</button></div>' +
        '<div class="izgara2">' +
        '<div class="alan"><label>UYAP Kodu</label><select data-ik="tur_kodu" data-i="' + i + '">' + kodSec.map(function (x) { return '<option value="' + x[0] + '"' + (k.tur_kodu === x[0] ? " selected" : "") + '>' + esc(x[1]) + '</option>'; }).join("") + '</select></div>' +
        '<div class="alan"><label>Tutar (TL)</label><input type="text" inputmode="decimal" value="' + esc(k.tutar) + '" data-ik="tutar" data-i="' + i + '"></div>' +
        '<div class="alan"><label>Faiz Türü</label><select data-ik="faiz_turu" data-i="' + i + '">' +
        [["mevduat","En Yüksek Mevduat"],["yasal","Yasal Faiz"],["ticari_avans","Ticari Avans"],["yok","Faiz Yok"]].map(function (x) { return '<option value="' + x[0] + '"' + (k.faiz_turu === x[0] ? " selected" : "") + '>' + x[1] + '</option>'; }).join("") +
        '</select></div>' +
        '<div class="alan"><label>Faiz Başl. (GG/AA/YYYY)</label><input type="text" value="' + esc(k.faiz_baslangic || "") + '" data-ik="faiz_baslangic" data-i="' + i + '" placeholder="GG/AA/YYYY"></div>' +
        '</div>' +
        '<div style="display:flex;justify-content:space-between;align-items:center;margin-top:6px">' +
        '<label style="font-size:12px"><input type="checkbox" data-ik="brut_mu" data-i="' + i + '"' + (k.brut_mu ? " checked" : "") + '> Brüt işçilik kalemi</label>' +
        '<span class="kucuk" id="m_ilam_k_ozet_' + i + '" style="font-weight:600"></span>' +
        '</div></div>';
    }).join("");
    kap.querySelectorAll("[data-ik]").forEach(function (el) {
      el.addEventListener("input", function () {
        const i = +el.dataset.i, key = el.dataset.ik;
        st.kalemler[i][key] = el.type === "checkbox" ? el.checked : el.value;
        guncelleHesap();
      });
      el.addEventListener("change", function () {
        const i = +el.dataset.i, key = el.dataset.ik;
        st.kalemler[i][key] = el.type === "checkbox" ? el.checked : el.value;
        guncelleHesap();
      });
    });
    kap.querySelectorAll("[data-ik-sil]").forEach(function (btn) {
      btn.addEventListener("click", function () { st.kalemler.splice(+btn.dataset.ikSil, 1); renderKalemler(); });
    });
    guncelleHesap();
  }

  function renderBorcluVekilleri() {
    const kap = $("#m_ilam_borclu_vekiller"); if (!kap) return;
    if (!st.borclu_vekilleri.length) {
      kap.innerHTML = '<div class="kucuk">Kararda karşı taraf vekili yok. Tebligat K. m. 11 kapsamında borçlu vekili varsa "+ Borçlu Vekili Ekle" ile ekleyin.</div>';
      return;
    }
    kap.innerHTML = st.borclu_vekilleri.map(function (v, i) {
      return '<div style="border:1px solid var(--cizgi);border-radius:8px;padding:8px;margin-bottom:6px;background:#fff">' +
        '<div style="display:flex;gap:6px;margin-bottom:6px"><input type="text" data-bv="ad_soyad" data-i="' + i + '" value="' + esc(v.ad_soyad || "") + '" placeholder="Av. Ad Soyad" style="flex:1">' +
        '<button type="button" class="btn-mini" data-bv-sil="' + i + '">Sil</button></div>' +
        '<div class="izgara2"><input type="text" data-bv="baro_sicil" data-i="' + i + '" value="' + esc(v.baro_sicil || "") + '" placeholder="Baro/Sicil No">' +
        '<input type="text" data-bv="adres" data-i="' + i + '" value="' + esc(v.adres || "") + '" placeholder="Adres (varsa)"></div></div>';
    }).join("");
    kap.querySelectorAll("[data-bv]").forEach(function (el) {
      el.addEventListener("input", function () { st.borclu_vekilleri[+el.dataset.i][el.dataset.bv] = el.value; });
    });
    kap.querySelectorAll("[data-bv-sil]").forEach(function (btn) {
      btn.addEventListener("click", function () { st.borclu_vekilleri.splice(+btn.dataset.bvSil, 1); renderBorcluVekilleri(); });
    });
  }

  function renderYanKutular() {
    const karsiT = st.taraf === "davaci" ? "davali" : "davaci";
    const karsilar = st.tumKalemler.filter(function (k) { return k.taraf === karsiT; });
    const haz = st.tumKalemler.filter(function (k) { return k.taraf === "hazine"; });
    const kk = $("#m_ilam_karsi_kutu"), hk = $("#m_ilam_hazine_kutu");
    if (kk) {
      if (karsilar.length) {
        kk.style.display = "block";
        kk.innerHTML = "<strong>Karşı Taraf Lehine Kalemler (Av. K. m. 164/son — Takibinizden Düşülmez):</strong><br>" +
          karsilar.map(function (k) { return "• " + esc(k.ad) + ": " + trSayi(k.tutar) + " TL"; }).join("<br>");
      } else kk.style.display = "none";
    }
    if (hk) {
      if (haz.length) {
        hk.style.display = "block";
        hk.innerHTML = "<strong>Hazine Lehine Kalemler (XML'e Dahil Edilmez):</strong><br>" +
          haz.map(function (k) { return "• " + esc(k.ad) + ": " + trSayi(k.tutar) + " TL"; }).join("<br>");
      } else hk.style.display = "none";
    }
  }

  function tarafSec(taraf) {
    st.taraf = taraf;
    $("#m_ilam_btn_davaci").classList.toggle("aktif", taraf === "davaci");
    $("#m_ilam_btn_davali").classList.toggle("aktif", taraf === "davali");
    const al = taraf === "davaci" ? st.davaci : st.davali;
    const bo = taraf === "davaci" ? st.davali : st.davaci;
    if (al && al.ad) {
      $("#al_tip").value = al.tip || "kisi";
      $("#al_ad").value = al.ad || "";
      $("#al_kimlik").value = al.kimlik || "";
      $("#al_adres").value = al.adres || "";
      $("#al_il").value = al.il || "";
      $("#al_ilce").value = al.ilce || "";
    }
    if (bo && bo.ad && global.UYAP_BRIDGE) {
      global.UYAP_BRIDGE.setIlkBorclu(bo);
    }
    st.borclu_vekilleri = (taraf === "davaci" ? st.davali_vekilleri : st.davaci_vekilleri).map(function (v) { return Object.assign({}, v); });
    if (st.tumKalemler.length) {
      st.kalemler = st.tumKalemler.filter(function (k) { return k.taraf === taraf; }).map(function (k) { return Object.assign({}, k); });
    }
    renderBorcluVekilleri();
    renderYanKutular();
    renderKalemler();
  }

  // ==================== GEMINI + OPSİYONEL QWEN OKUMA ====================
  const ILAM_ISTEM = 'Sen bir Türk icra hukuku uzmanısın. Ekteki mahkeme kararını (ilam) incele ve YALNIZCA geçerli JSON döndür (ekstra metin/markdown yazma). ' +
    'Kurallar: 1) ASLA tahmin/yorum yapma; okunamayan veya tereddütlü her alanı boş bırakıp okunamayan_alanlar ([{alan,etiket,neden}]) ve tereddut_sorulari ([soru]) dizilerine ekle. 2) Aile/kişiler hukuku, taşınmazın aynı, gemi, menfi tespit, menfi tespitten dönüşen istirdat, tenfiz/tanıma, ceza mahkumiyeti eklentisi, Sayıştay ise kesinlesme_gerektirir=true. ' +
    '3) davaci_vekilleri ve davali_vekilleri dizilerini eksiksiz çıkar (ad_soyad, baro_sicil, adres). 4) Her kalemde taraf="davaci"|"davali"|"hazine", tur_kodu (7172/8719/6664/8723/9220/8721/9984/12800/12032/7188/8709/8732), ad, tutar (noktalı sayı), brut_mu, faiz_turu ("mevduat"|"yasal"|"ticari_avans"|"yok"), faiz_baslangic ("GG/AA/YYYY"), aciklama. ' +
    'JSON şeması: {"mahkeme":"","esas_no":"","karar_no":"","karar_tarihi":"","dava_tarihi":"","dava_turu":"","kesinlesme_serhi_var":false,"kesinlesme_tarihi":"","kesinlesme_gerektirir":false,"kesinlesme_nedeni":"","davaci":{"tip":"kisi|kurum","ad":"","kimlik":"","adres":"","il":"","ilce":""},"davaci_vekilleri":[{"ad_soyad":"","baro_sicil":"","adres":""}],"davali":{"tip":"kisi|kurum","ad":"","kimlik":"","adres":"","il":"","ilce":""},"davali_vekilleri":[{"ad_soyad":"","baro_sicil":"","adres":""}],"kalemler":[],"ozet_notlar":""}';

  function dosyaBase64(file) {
    return new Promise(function (resolve, reject) {
      const r = new FileReader();
      r.onload = function () { resolve(String(r.result).split(",")[1] || ""); };
      r.onerror = reject;
      r.readAsDataURL(file);
    });
  }
  function gorselKucult(file) {
    return new Promise(function (resolve, reject) {
      const img = new Image(), url = URL.createObjectURL(file);
      img.onload = function () {
        URL.revokeObjectURL(url);
        const max = 1600, s = Math.min(1, max / Math.max(img.width, img.height));
        const c = document.createElement("canvas");
        c.width = Math.round(img.width * s); c.height = Math.round(img.height * s);
        c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
        resolve(c.toDataURL("image/jpeg", 0.85).split(",")[1]);
      };
      img.onerror = reject; img.src = url;
    });
  }

  function caprazKarsilastir(g, q) {
    const farklar = [], norm = function (s) { return String(s || "").trim().toUpperCase().replace(/\s+/g, " "); };
    [["esas_no","Esas No"],["karar_no","Karar No"],["karar_tarihi","Karar Tarihi"]].forEach(function (x) {
      if (norm(g[x[0]]) !== norm(q[x[0]]) && (g[x[0]] || q[x[0]])) farklar.push(x[1] + ": Gemini=" + (g[x[0]] || "-") + " | Qwen=" + (q[x[0]] || "-"));
    });
    if (!!g.kesinlesme_gerektirir !== !!q.kesinlesme_gerektirir) farklar.push("Kesinleşme Şartı: Gemini=" + (g.kesinlesme_gerektirir ? "Gerekli" : "Gerekmez") + " | Qwen=" + (q.kesinlesme_gerektirir ? "Gerekli" : "Gerekmez"));
    const gk = (g.kalemler || []).length, qk = (q.kalemler || []).length;
    if (gk !== qk) farklar.push("Kalem sayısı: Gemini=" + gk + " | Qwen=" + qk);
    else {
      const sfn = function (a, b) { return (Number(a.tutar) || 0) - (Number(b.tutar) || 0); };
      const ga = (g.kalemler || []).slice().sort(sfn), qa = (q.kalemler || []).slice().sort(sfn);
      for (let i = 0; i < ga.length; i++) {
        if (Math.abs((Number(ga[i].tutar) || 0) - (Number(qa[i].tutar) || 0)) > 0.01 || ga[i].faiz_turu !== qa[i].faiz_turu) {
          farklar.push("Kalem (" + (ga[i].ad || i + 1) + "): Gemini=" + ga[i].tutar + " (" + ga[i].faiz_turu + ") | Qwen=" + qa[i].tutar + " (" + qa[i].faiz_turu + ")");
        }
      }
    }
    return farklar.length
      ? { durum: "farkli", rozet: "⚠️ Gemini ve Qwen arasında " + farklar.length + " fark bulundu", farklar: farklar }
      : { durum: "mutabik", rozet: "✅ Gemini ve Qwen tam mutabık", farklar: [] };
  }

  async function belgeOku(fileOrFiles) {
    const liste = Array.isArray(fileOrFiles) ? fileOrFiles : (fileOrFiles ? [fileOrFiles] : []);
    if (!liste.length) return;
    const file = liste[0];
    const durumEl = $("#ocrDurum"), teyitEl = $("#m_ilam_teyit");
    const key = (localStorage.getItem(LS_GEMINI) || "").trim();
    if (!key) {
      durumEl.innerHTML = '<div class="uyari-kutu sari">Mahkeme kararını otomatik okumak için <strong>Ayarlar / Vekil</strong> bölümüne ücretsiz Gemini API anahtarınızı girin veya kalemleri aşağıya elle ekleyin.</div>';
      return;
    }
    durumEl.innerHTML = '<div class="uyari-kutu bilgi">Mahkeme kararı Gemini ile okunuyor (' + liste.length + ' dosya)…</div>';
    if (teyitEl) teyitEl.style.display = "none";
    try {
      let parcalar = [];
      if (root.UYAP_BRIDGE && root.UYAP_BRIDGE.dosyalarGeminiParcalari) {
        parcalar = await root.UYAP_BRIDGE.dosyalarGeminiParcalari(liste);
      } else {
        for (let k = 0; k < liste.length; k++) {
          const f = liste[k];
          const pdfMi = f.type === "application/pdf" || /\.pdf$/i.test(f.name);
          const b64 = pdfMi ? await dosyaBase64(f) : await gorselKucult(f);
          parcalar.push({ inline_data: { mime_type: pdfMi ? "application/pdf" : "image/jpeg", data: b64 } });
        }
      }
      const modeller = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest", "gemini-3-flash-preview"];
      let parsed = null, sonHata = "";
      for (let i = 0; i < modeller.length; i++) {
        const resp = await fetch("https://generativelanguage.googleapis.com/v1beta/models/" + modeller[i] + ":generateContent?key=" + encodeURIComponent(key), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            contents: [{ parts: [{ text: ILAM_ISTEM }].concat(parcalar) }],
            generationConfig: { temperature: 0.0, responseMimeType: "application/json" }
          })
        });
        if (resp.ok) {
          const data = await resp.json();
          let txt = ((((data.candidates || [])[0] || {}).content || {}).parts || [{}])[0].text || "";
          txt = txt.replace(/^\s*\x60{3}(?:json)?\s*|\s*\x60{3}\s*$/g, "").trim();
          parsed = JSON.parse(txt);
          break;
        }
        sonHata = "HTTP " + resp.status;
      }
      if (!parsed) throw new Error(sonHata || "Gemini yanıt vermedi");

      $("#m_ilam_mahkeme").value = parsed.mahkeme || "";
      $("#m_ilam_esas").value = parsed.esas_no || "";
      $("#m_ilam_karar").value = parsed.karar_no || "";
      $("#m_ilam_karar_tarih").value = parsed.karar_tarihi || "";
      $("#m_ilam_dava_tarih").value = parsed.dava_tarihi || "";
      $("#m_ilam_kes_tarih").value = parsed.kesinlesme_tarihi || "";
      $("#m_ilam_dava_turu").value = parsed.dava_turu || "";
      st.davaci = parsed.davaci || {};
      st.davali = parsed.davali || {};
      st.davaci_vekilleri = parsed.davaci_vekilleri || [];
      st.davali_vekilleri = parsed.davali_vekilleri || [];
      st.tumKalemler = (parsed.kalemler || []).map(function (k) {
        const fb = k.faiz_baslangic || (["7188","8709","8732","8960"].includes(String(k.tur_kodu)) ? (parsed.karar_tarihi || "") : "");
        return Object.assign({ taraf: "davaci", tur_kodu: "7172", ad: "Asıl Alacak", tutar: 0, brut_mu: false, faiz_turu: "yasal", faiz_baslangic: fb, aciklama: "" }, k, { faiz_baslangic: fb });
      });
      st.kesinlesme_serhi_var = !!parsed.kesinlesme_serhi_var;
      st.kesinlesme_gerektirir = !!parsed.kesinlesme_gerektirir;
      st.kesinlesme_nedeni = parsed.kesinlesme_nedeni || "";
      st.ozet_notlar = parsed.ozet_notlar || "";
      const dvVar = st.tumKalemler.some(function (k) { return k.taraf === "davaci"; });
      const dlVar = st.tumKalemler.some(function (k) { return k.taraf === "davali"; });
      tarafSec(!dvVar && dlVar ? "davali" : "davaci");
      durumEl.innerHTML = '<div class="uyari-kutu ok"><strong>Karar okundu!</strong> ' + esc(st.ozet_notlar || "Kalemleri kontrol edip XML üretebilirsiniz.") + '</div>'
        + belgeTuruSekmeOnerisi([parsed.ozet_notlar, parsed.belge_turu, parsed.dava_turu].filter(Boolean).join(" "), "ilam");

      // Opsiyonel Qwen çapraz teyit (OpenRouter / DashScope)
      const qa = loadQwenAyar();
      if (qa.aktif && qa.api_key && qa.endpoint) {
        if (teyitEl) { teyitEl.style.display = "block"; teyitEl.className = "uyari-kutu bilgi"; teyitEl.textContent = "Qwen çapraz teyidi yapılıyor…"; }
        try {
          const sonuc = await qwenCagirYedekli(qa, [
            { role: "system", content: ILAM_ISTEM },
            { role: "user", content: "Aşağıdaki mahkeme kararı özetini ve kalemlerini bağımsız denetle, aynı JSON şemasıyla yanıtla:\n" + JSON.stringify(parsed) }
          ]);
          if (sonuc.ok) {
            const ct = caprazKarsilastir(parsed, sonuc.parsed);
            if (teyitEl) {
              teyitEl.className = ct.durum === "mutabik" ? "uyari-kutu ok" : "uyari-kutu sari";
              teyitEl.innerHTML = "<strong>" + esc(ct.rozet) + "</strong> <small>(" + esc(sonuc.model || "") + ")</small>" + (ct.farklar.length ? "<br>" + ct.farklar.map(esc).join("<br>") : "");
            }
          } else if (teyitEl) {
            teyitEl.className = "uyari-kutu sari"; teyitEl.textContent = "⚠️ Qwen çapraz teyidi yapılamadı (" + (sonuc.hata || ("HTTP " + sonuc.status)) + "; ücretsiz yedek modeller de denendi)";
          }
        } catch (qe) {
          if (teyitEl) { teyitEl.className = "uyari-kutu sari"; teyitEl.textContent = "⚠️ Qwen çapraz teyidi yapılamadı: " + qe.message; }
        }
      }
    } catch (err) {
      durumEl.innerHTML = '<div class="uyari-kutu kirmizi"><strong>Okuma Hatası:</strong> ' + esc(err.message) + '</div>';
    }
  }

  // ==================== 2026 UYAP <ilam> XML ÜRETİCİ ====================
  function noBol(s) {
    const m = String(s || "").match(/(\d{4})\s*\/\s*(\d+)/);
    return m ? [m[1], m[2]] : ["", ""];
  }

  function xmlUret() {
    guncelleHesap();
    if (st.sonKes && st.sonKes.uyari_goster && !($("#m_ilam_kes_onay") && $("#m_ilam_kes_onay").checked)) {
      throw new Error("BU İLAM KESİNLEŞMELİ — Kesinleşmeden icraya konulamaz! Devam etmek için Kesinleşme Tarihi girin veya uyarı kutusundaki sorumluluk onayını işaretleyin.");
    }
    const h = st.sonHesap;
    if (!h || !h.kalemler.length || h.secili_toplam <= 0) throw new Error("En az bir geçerli alacak kalemi ekleyin.");
    const B = global.UYAP_BRIDGE;
    const vk = B.loadVekil();
    const al = B.alacakliTopla();
    const borclular = B.borclularTopla();
    if (!al.ad) throw new Error("Alacaklı adı/unvanı zorunludur.");
    if (!borclular.length || !borclular[0].ad) throw new Error("En az bir borçlu adı/unvanı zorunludur.");

    const mahkeme = ($("#m_ilam_mahkeme") || {}).value || "";
    const esas = noBol(($("#m_ilam_esas") || {}).value);
    const karar = noBol(($("#m_ilam_karar") || {}).value);
    const kararT = ($("#m_ilam_karar_tarih") || {}).value || "";
    const davaT = ($("#m_ilam_dava_tarih") || {}).value || "";
    const kesT = ($("#m_ilam_kes_tarih") || {}).value || "";
    const davaTuru = ($("#m_ilam_dava_turu") || {}).value || "";
    const bvList = st.borclu_vekilleri.filter(function (v) { return (v.ad_soyad || "").trim(); });

    const talep = mahkeme + " " + kararT + " tarihli " + esas[0] + "/" + esas[1] + " E., " + karar[0] + "/" + karar[1] + " K. sayılı ilamı gereğince toplam " + trSayi(h.secili_toplam) + " TL tahsili talebidir." +
      (bvList.length ? " (Tebligat K. m.11 gereğince borçlu vekili Av. " + bvList.map(function (x) { return x.ad_soyad; }).join(", ") + " adına tebligat çıkarılması talep olunur.)" : "");

    const L = ['<?xml version="1.0" encoding="utf-8"?>', '<exchangeData>', '  <exchangeHeader versiyon="1.2"/>', '  <dosyalar>'];
    L.push('    <dosya id="dosya_1" dosyaTipi="Genel İcra Dairesi" dosyaTuru="0" takipTuru="0" takipYolu="1" takipSekli="0" mahiyetKodu="4045" BK84MaddeUygulansin="E" BSMV5Uygulansin="H" BSMV15Uygulansin="H" KKDFUygulansin="H" dosyaBelirleyicisi="' + xmlEsc((mahkeme + " " + esas[0] + "/" + esas[1]).trim() || borclular[0].ad) + '" alacaklininTalepEttigiHak="' + xmlEsc(talep) + '">');

    const hasVk = !!(vk && vk.adsoyad);
    if (hasVk) {
      const vp = vk.adsoyad.trim().split(/\s+/);
      const vad = vp.slice(0, -1).join(" ") || vp[0], vsoy = vp.length > 1 ? vp[vp.length - 1] : "";
      L.push('      <VekilKisi id="VekilKisi_1">');
      L.push('        <vekil id="vekil_1" adi="' + xmlEsc(vad) + '" soyadi="' + xmlEsc(vsoy) + '" vekilTipi="B" kurumAvukatiMi="H" sigortaliMi="H" borcluVekiliMi="H"/>');
      L.push('        <kisiTumBilgileri id="kisi_vk1" tcKimlikNo="' + xmlEsc(vk.tc || "") + '" adi="' + xmlEsc(vad) + '" soyadi="' + xmlEsc(vsoy) + '"/>');
      if (vk.adres) L.push('        <adres id="adres_vk1" adres="' + xmlEsc(vk.adres) + '" adresTuru="2" adresTuruAciklama="İş Adresi"/>');
      L.push('      </VekilKisi>');
    }
    const bvIds = [];
    bvList.forEach(function (bv, idx) {
      const id = "VekilKisi_B" + (idx + 1); bvIds.push(id);
      const p = bv.ad_soyad.trim().split(/\s+/), ad = p.slice(0, -1).join(" ") || p[0], soy = p.length > 1 ? p[p.length - 1] : "";
      L.push('      <VekilKisi id="' + id + '">');
      L.push('        <vekil id="vekil_B' + (idx + 1) + '" adi="' + xmlEsc(ad) + '"' + (soy ? ' soyadi="' + xmlEsc(soy) + '"' : '') + (bv.baro_sicil ? ' baroNo="' + xmlEsc(bv.baro_sicil) + '"' : '') + ' vekilTipi="B" kurumAvukatiMi="H" sigortaliMi="H" borcluVekiliMi="E"/>');
      L.push('        <kisiTumBilgileri id="kisi_vkB' + (idx + 1) + '" adi="' + xmlEsc(ad) + '"' + (soy ? ' soyadi="' + xmlEsc(soy) + '"' : '') + '/>');
      if (bv.adres) L.push('        <adres id="adres_vkB' + (idx + 1) + '" adres="' + xmlEsc(bv.adres) + '" adresTuru="2" adresTuruAciklama="İş Adresi"/>');
      L.push('      </VekilKisi>');
    });

    const emitTaraf = function (t, id, rolId, rolAd, refs) {
      L.push('      <taraf id="' + id + '">');
      L.push('        <kisiKurumBilgileri id="kk_' + id + '" ad="' + xmlEsc(t.ad) + '">');
      if (t.tip === "kurum") {
        L.push('          <kurum id="kurum_' + id + '" kurumAdi="' + xmlEsc(t.ad) + '"' + (t.kimlik ? ' vergiNo="' + xmlEsc(t.kimlik) + '"' : '') + '/>');
      } else {
        const p = t.ad.trim().split(/\s+/), ad = p.slice(0, -1).join(" ") || p[0], soy = p.length > 1 ? p[p.length - 1] : "";
        L.push('          <kisiTumBilgileri id="kisi_' + id + '"' + (t.kimlik ? ' tcKimlikNo="' + xmlEsc(t.kimlik) + '"' : '') + ' adi="' + xmlEsc(ad) + '"' + (soy ? ' soyadi="' + xmlEsc(soy) + '"' : '') + '/>');
      }
      if (t.adres) L.push('          <adres id="adr_' + id + '" adres="' + xmlEsc(t.adres) + '" adresTuru="1" adresTuruAciklama="Mernis/Adres"/>');
      L.push('        </kisiKurumBilgileri>');
      L.push('        <rolTur rolID="' + rolId + '" Rol="' + rolAd + '"/>');
      if (t.iban) L.push('        <iban id="iban_' + id + '" ibanNo="' + xmlEsc(t.iban.replace(/\s+/g, "")) + '"/>');
      refs.forEach(function (rid) { L.push('        <ref id="' + rid + '" to="VekilKisi"/>'); });
      L.push('      </taraf>');
    };

    emitTaraf(al, "taraf_1", "21", "ALACAKLI", hasVk ? ["VekilKisi_1"] : []);
    const tarafIds = ["taraf_1"];
    borclular.forEach(function (b, i) {
      const tid = "taraf_" + (i + 2); tarafIds.push(tid);
      emitTaraf(b, tid, "22", "BORÇLU", bvIds);
    });

    L.push('      <ilam id="ilam_1"' +
      (kararT ? ' ilamTarihi="' + xmlEsc(kararT) + '"' : '') +
      (esas[0] ? ' ilamDosyaNoYil="' + esas[0] + '" ilamDosyaSira="' + esas[1] + '"' : '') +
      (karar[0] ? ' ilamKararNoYil="' + karar[0] + '" ilamKararSira="' + karar[1] + '"' : '') +
      (mahkeme ? ' ilamiVerenMahkeme="' + xmlEsc(mahkeme) + '"' : '') +
      (davaT ? ' davaAcilisTarih="' + xmlEsc(davaT) + '"' : '') +
      (kesT ? ' kesinlesmeTarih="' + xmlEsc(kesT) + '"' : '') +
      (davaTuru ? ' ilamAciklama="' + xmlEsc(davaTuru) + '"' : '') + '>');

    let ks = 0, fs = 0;
    h.kalemler.forEach(function (k) {
      if (k.esas_tutar <= 0) return;
      ks++;
      let kod = String(k.tur_kodu || "7172"), info = ILAM_KODLARI[kod] || [k.ad || "Asıl Alacak", "1"];
      if (h.hesap_modu === "net" && kod === "8719") { kod = "9216"; info = ["Kıdem Tazminatı (Net)", "1"]; }
      else if (h.hesap_modu === "net" && kod === "6664") { kod = "9217"; info = ["İhbar Tazminatı (Net)", "1"]; }
      L.push('        <alacakKalemi id="kalem_' + ks + '" alacakKalemKod="' + kod + '" alacakKalemKodTuru="' + info[1] + '" alacakKalemAdi="' + xmlEsc(info[0]) + '" alacakKalemKodAciklama="' + xmlEsc(k.ad || info[0]) + '" alacakKalemTutar="' + k.esas_tutar.toFixed(2) + '" alacakKalemIlkTutar="' + k.esas_tutar.toFixed(2) + '" tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası">');
      if (FAIZ_KODLARI[k.faiz_turu]) {
        fs++;
        const fi = FAIZ_KODLARI[k.faiz_turu];
        L.push('          <faiz id="faiz_' + fs + '" baslangicTarihi="' + xmlEsc(h.takip_tarihi) + '"' + (k.son_oran ? ' faizOran="' + Number(k.son_oran).toFixed(2) + '"' : '') + ' faizTipKod="' + fi[0] + '" faizTipKodAciklama="' + xmlEsc(fi[1]) + '" faizSureTip="2"/>');
      }
      tarafIds.forEach(function (tid) { L.push('          <ref id="' + tid + '" to="taraf"/>'); });
      L.push('        </alacakKalemi>');
      if (k.islemis_faiz > 0) {
        ks++;
        L.push('        <alacakKalemi id="kalem_' + ks + '" alacakKalemKod="7182" alacakKalemKodTuru="2" alacakKalemAdi="Geçmiş Gün Faizi" alacakKalemKodAciklama="' + xmlEsc((k.ad || info[0]) + " İşlemiş Faizi") + '" alacakKalemTutar="' + k.islemis_faiz.toFixed(2) + '" alacakKalemIlkTutar="' + k.islemis_faiz.toFixed(2) + '" tutarTur="PRBRMTL" tutarAdi="TL - Türk Lirası" aciklama="' + xmlEsc((k.ad || info[0]) + " işlemiş faizi (" + (k.faiz_baslangic || "") + " - " + h.takip_tarihi + ")") + '">');
        tarafIds.forEach(function (tid) { L.push('          <ref id="' + tid + '" to="taraf"/>'); });
        L.push('        </alacakKalemi>');
      }
    });

    L.push('      </ilam>', '    </dosya>', '  </dosyalar>', '</exchangeData>');
    const now = new Date();
    const damga = now.getFullYear() + String(now.getMonth() + 1).padStart(2, "0") + String(now.getDate()).padStart(2, "0") + "_" + String(now.getHours()).padStart(2, "0") + String(now.getMinutes()).padStart(2, "0");
    return { xml: L.join("\n"), dosyaAdi: "UYAP_ILAM_" + damga + ".xml", uyarilar: [], ozet: { toplamAlacak: h.secili_toplam, para: "TL" } };
  }

  function sekmeDegisti(tur) {
    const ilamMi = tur === "ilam";
    const ik = $("#ilamKart"), ek = $("#evrakKart"), ps = $("#paraKurSatir"), bc = $("#baskaCirantaLbl");
    if (ik) ik.style.display = ilamMi ? "block" : "none";
    if (ek) ek.style.display = ilamMi ? "none" : "block";
    if (ps) ps.style.display = ilamMi ? "none" : "grid";
    if (bc) bc.style.display = ilamMi ? "none" : "flex";
    if (ilamMi) { renderBorcluVekilleri(); renderKalemler(); }
  }

  function tcmbGuncelle(d) {
    if (d && d.mevduat_faizi_mt04 && d.mevduat_faizi_mt04.oranlar) {
      mt04Oranlar = Object.assign({}, MT04_YEDEK, d.mevduat_faizi_mt04.oranlar);
      mt04Meta = { canli: !!d.mevduat_faizi_mt04.canli, son_ay: d.mevduat_faizi_mt04.son_ay || "2026-10", son_oran: d.mevduat_faizi_mt04.son_oran || 43.5 };
    }
    if (d && d.faiz && Array.isArray(d.faiz.satirlar)) {
      avansSatirlar = d.faiz.satirlar.map(function (x) { return { t: tarihCoz(x.tarih), o: Number(x.avans) }; }).filter(function (x) { return x.t && isFinite(x.o); }).sort(function (a, b) { return a.t - b.t; });
    }
    guncelleHesap();
  }

  function init() {
    if (typeof document === "undefined") return;
    const bDavaci = $("#m_ilam_btn_davaci"), bDavali = $("#m_ilam_btn_davali");
    if (bDavaci) bDavaci.addEventListener("click", function () { tarafSec("davaci"); });
    if (bDavali) bDavali.addEventListener("click", function () { tarafSec("davali"); });
    const bKE = $("#m_ilam_kalem_ekle");
    if (bKE) bKE.addEventListener("click", function () {
      st.kalemler.push({ taraf: st.taraf, tur_kodu: "7172", ad: "Asıl Alacak", tutar: 0, brut_mu: false, faiz_turu: "yasal", faiz_baslangic: ($("#m_ilam_karar_tarih") || {}).value || "", aciklama: "" });
      renderKalemler();
    });
    const bBV = $("#m_ilam_bv_ekle");
    if (bBV) bBV.addEventListener("click", function () { st.borclu_vekilleri.push({ ad_soyad: "", baro_sicil: "", adres: "" }); renderBorcluVekilleri(); });
    ["m_ilam_mahkeme","m_ilam_dava_turu","m_ilam_kes_tarih","takipTarihi"].forEach(function (id) {
      const el = $("#" + id); if (el) el.addEventListener("input", guncelleHesap);
    });
    document.querySelectorAll('input[name="m_ilam_mod"]').forEach(function (r) { r.addEventListener("change", guncelleHesap); });

    // Qwen ayarlarını Ayarlar modalına bağla
    const qAc = $("#ayarlarAcBtn"), qKaydet = $("#ayarlarKaydetBtn"), qSag = $("#ay_qwen_saglayici");
    if (qAc) qAc.addEventListener("click", function () {
      const qa = loadQwenAyar();
      if ($("#ay_qwen_aktif")) $("#ay_qwen_aktif").checked = !!qa.aktif;
      if ($("#ay_qwen_saglayici")) $("#ay_qwen_saglayici").value = qa.saglayici || "openrouter";
      if ($("#ay_qwen_endpoint")) $("#ay_qwen_endpoint").value = qa.endpoint || "https://openrouter.ai/api/v1/chat/completions";
      if ($("#ay_qwen_model")) $("#ay_qwen_model").value = qa.model || QWEN_VARSAYILAN_MODEL;
      if ($("#ay_qwen_key")) $("#ay_qwen_key").value = qa.api_key || "";
    });
    if (qSag) qSag.addEventListener("change", function () {
      if (qSag.value === "openrouter") { $("#ay_qwen_endpoint").value = "https://openrouter.ai/api/v1/chat/completions"; $("#ay_qwen_model").value = QWEN_VARSAYILAN_MODEL; }
      else if (qSag.value === "dashscope") { $("#ay_qwen_endpoint").value = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"; $("#ay_qwen_model").value = "qwen-plus"; }
    });
    if (qKaydet) qKaydet.addEventListener("click", function () {
      saveQwenAyar({
        aktif: !!($("#ay_qwen_aktif") && $("#ay_qwen_aktif").checked),
        saglayici: $("#ay_qwen_saglayici") ? $("#ay_qwen_saglayici").value : "openrouter",
        endpoint: $("#ay_qwen_endpoint") ? $("#ay_qwen_endpoint").value.trim() : "",
        model: $("#ay_qwen_model") ? $("#ay_qwen_model").value.trim() : "",
        api_key: $("#ay_qwen_key") ? $("#ay_qwen_key").value.trim() : ""
      });
    });
  }

  global.UYAP_ILAM = {
    sekmeDegisti: sekmeDegisti,
    tcmbGuncelle: tcmbGuncelle,
    belgeOku: belgeOku,
    xmlUret: xmlUret,
    ilamHesapla: ilamHesapla,
    qwenCagirYedekli: qwenCagirYedekli,
    qwenModelGocur: qwenModelGocur,
    belgeTuruSekmeOnerisi: belgeTuruSekmeOnerisi,
    kesinlesmeKontrol: kesinlesmeKontrol
  };
  if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", init);
})(typeof window !== "undefined" ? window : globalThis);
