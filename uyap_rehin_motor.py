#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UYAP İpotek & Rehin Takibi Motoru (v1.20.0) — 2026 exchange.dtd + KodluBilgilerData.xml (11.12.2026 paketi) ile doğrulanmış kodlar.

  Mod                 takipTuru  takipYolu  takipSekli  asıl alacak kalemi
  ipotek_ilamli       0          3          0           7172 Asıl Alacak (ilamlı)
  tasinir_ilamli      0          3          0           7172 Asıl Alacak (ilamlı)
  ipotek_ilamsiz      1          2          0           1 Rehin Asıl Alacağı (ilamsız)
  tasinir_ilamsiz     1          2          1           1 Rehin Asıl Alacağı (ilamsız)

Kaynak (KodluBilgilerData.xml):
  takipYoluIlamsiz kod=2 "Rehnin Paraya Çevrilmesi Yolu İle Takip"
  takipSekliIlamsizRehninParayaCevrilmesi kod=0 "... Yeni No: 9 İpoteğin Paraya Çevrilmesi ...", kod=1 "... Yeni No: 8 Taşınır Rehninin Paraya Çevrilmesi ..."
  takipYoluIlamli kod=3 "Rehnin Paraya Çevrilmesi Yolu ile Takip"
  takipSekliIlamliRehninParayaCevrilmesi kod=0 "(... Yeni No: 44) Taşınır Rehninin Paraya Çevrilmesi Yolu İle İlamlı Takiplerde İcra Emri"
DTD: <dosya> öğesinde rehinIpotek15Aciklama (06.03.2026 duyurusu: takip talebinde 5 nolu açıklama alanına yansır).
DTD'de <rehin>/<ipotek>/<tasinmaz>/<tasinir> öğesi YOKTUR; rehin/ipotek konusu bu alana ve alacak kalemi açıklamasına yazılır.
Alacak <digerAlacak> altında yazılır (DTD dosya içeriği: cek | senet | taraf | VekilKisi | police | kontratKefil | digerAlacak | evrak | ref | ilam).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from xml.etree import ElementTree as ET

import uyap_ilam_motor as IM
import uyap_ek_takipler as EK

MODLAR: Dict[str, Dict[str, str]] = {
    "ipotek_ilamli": {
        "ad": "İpoteğin Paraya Çevrilmesi - İlamlı (Örnek 6 / İİK m. 149-150/ı)",
        "kisa": "İpotek İlamlı", "tur": "ipotek", "ilamli": "1",
        "takipTuru": "0", "takipYolu": "3", "takipSekli": "0", "ornek": "6",
        "kalemKod": "7172", "kalemAdi": "Asıl Alacak",
        "a48": "Rehnin Paraya Çevrilmesi (İpoteğin Paraya Çevrilmesi - İlamlı, İcra Emri)",
    },
    "ipotek_ilamsiz": {
        "ad": "İpoteğin Paraya Çevrilmesi - İlamsız (Örnek 9 / İİK m. 148, 149/b)",
        "kisa": "İpotek İlamsız", "tur": "ipotek", "ilamli": "0",
        "takipTuru": "1", "takipYolu": "2", "takipSekli": "0", "ornek": "9",
        "kalemKod": "1", "kalemAdi": "Rehin Asıl Alacağı",
        "a48": "Rehnin Paraya Çevrilmesi (İpoteğin Paraya Çevrilmesi - İlamsız, Ödeme Emri)",
    },
    "tasinir_ilamsiz": {
        "ad": "Taşınır Rehninin Paraya Çevrilmesi - İlamsız (Örnek 8 / İİK m. 145)",
        "kisa": "Taşınır Rehni İlamsız", "tur": "tasinir", "ilamli": "0",
        "takipTuru": "1", "takipYolu": "2", "takipSekli": "1", "ornek": "8",
        "kalemKod": "1", "kalemAdi": "Rehin Asıl Alacağı",
        "a48": "Rehnin Paraya Çevrilmesi (Taşınır Rehninin Paraya Çevrilmesi - İlamsız, Ödeme Emri)",
    },
    "tasinir_ilamli": {
        "ad": "Taşınır Rehninin Paraya Çevrilmesi - İlamlı (Örnek 6 / İİK m. 150/h)",
        "kisa": "Taşınır Rehni İlamlı", "tur": "tasinir", "ilamli": "1",
        "takipTuru": "0", "takipYolu": "3", "takipSekli": "0", "ornek": "6",
        "kalemKod": "7172", "kalemAdi": "Asıl Alacak",
        "a48": "Rehnin Paraya Çevrilmesi (Taşınır Rehninin Paraya Çevrilmesi - İlamlı, İcra Emri)",
    },
}


def mod_bilgi(mod: Any) -> Dict[str, str]:
    m = str(mod or "").strip()
    return MODLAR.get(m) or MODLAR["ipotek_ilamsiz"]


def _s(v: Any) -> str:
    return str(v if v is not None else "").strip()


def konu_metni(mod: str, b: Dict[str, Any]) -> str:
    """Takip talebinin 5 nolu alanına (rehinIpotek15Aciklama) yazılacak rehin/ipotek konusu."""
    mb = mod_bilgi(mod)
    p: List[str] = []
    if mb["tur"] == "ipotek":
        yer = " ".join(x for x in [_s(b.get("il")), _s(b.get("ilce")), _s(b.get("mahalle"))] if x)
        if yer:
            p.append(yer)
        if _s(b.get("ada")):
            p.append("Ada: " + _s(b.get("ada")))
        if _s(b.get("parsel")):
            p.append("Parsel: " + _s(b.get("parsel")))
        if _s(b.get("bagimsiz_bolum")):
            p.append("Bağımsız Bölüm: " + _s(b.get("bagimsiz_bolum")))
        if _s(b.get("tapu_mudurlugu")):
            p.append("Tapu Müdürlüğü: " + _s(b.get("tapu_mudurlugu")))
        ip = []
        if _s(b.get("ipotek_tarihi")):
            ip.append("İpotek Tarihi: " + _s(b.get("ipotek_tarihi")))
        if _s(b.get("yevmiye_no")):
            ip.append("Yevmiye No: " + _s(b.get("yevmiye_no")))
        if _s(b.get("ipotek_derecesi")):
            ip.append("Derece/Sıra: " + _s(b.get("ipotek_derecesi")))
        if _s(b.get("ipotek_turu")):
            ip.append("İpotek Türü: " + _s(b.get("ipotek_turu")))
        bed = EK._sayi_coz(b.get("ipotek_bedeli"))
        if bed > 0:
            ip.append("İpotek Bedeli: " + IM._tr_sayi(bed) + " TL")
        bas = "İpotekli Taşınmaz: " + ", ".join(p) if p else "İpotekli Taşınmaz"
        metin = bas + (("; " + ", ".join(ip)) if ip else "")
    else:
        rt = _s(b.get("rehin_turu")) or "Taşınır Rehni"
        if _s(b.get("plaka")):
            p.append("Plaka: " + _s(b.get("plaka")))
        if _s(b.get("sasi_no")):
            p.append("Şasi No: " + _s(b.get("sasi_no")))
        if _s(b.get("motor_no")):
            p.append("Motor No: " + _s(b.get("motor_no")))
        if _s(b.get("tescil_no")):
            p.append("Rehin Sicil/Tescil No: " + _s(b.get("tescil_no")))
        if _s(b.get("rehin_tarihi")):
            p.append("Rehin Tarihi: " + _s(b.get("rehin_tarihi")))
        bed = EK._sayi_coz(b.get("rehin_bedeli"))
        if bed > 0:
            p.append("Rehin Bedeli: " + IM._tr_sayi(bed) + " TL")
        if _s(b.get("rehin_aciklama")):
            p.append(_s(b.get("rehin_aciklama")))
        metin = "Rehinli Taşınır (" + rt + ")" + (": " + ", ".join(p) if p else "")
    uc = _s(b.get("ucuncu_kisi_ad"))
    if uc:
        metin += "; Üçüncü Kişi " + ("İpotek Veren/Malik" if mb["tur"] == "ipotek" else "Rehin Veren/Malik") + ": " + uc
        if _s(b.get("ucuncu_kisi_kimlik")):
            metin += " (T.C./VKN: " + _s(b.get("ucuncu_kisi_kimlik")) + ")"
    if _s(b.get("sonraki_rehin_hakki")):
        metin += "; Sonra gelen rehin hakkı sahibi: " + _s(b.get("sonraki_rehin_hakki"))
    return metin


def rehin_hesapla(rehin_bilgi: Dict[str, Any], kalemler: List[Dict[str, Any]], takip_tarihi: str) -> Dict[str, Any]:
    b = rehin_bilgi or {}
    mod = str(b.get("mod") or "ipotek_ilamsiz")
    mb = mod_bilgi(mod)
    h = EK.genel_hesapla({"belge_turu": mb["kisa"], "dayanak_aciklama": "rehin"}, kalemler, takip_tarihi)
    u = h["uyarilar"]
    u["bilgi"] = [mb["ad"] + ". Önce rehne başvurma kuralı (İİK m. 45): rehinle temin edilmiş alacakta önce rehnin paraya çevrilmesi yoluyla takip yapılır."]
    u["eksik_sorular"] = []
    if mb["tur"] == "ipotek":
        if not (_s(b.get("ada")) and _s(b.get("parsel"))):
            u["sari"].append("İpotekli taşınmazın ada ve parsel bilgisi eksik; tapu kaydından kontrol edin.")
        if not _s(b.get("yevmiye_no")):
            u["sari"].append("İpotek yevmiye numarası girilmedi.")
        if "limit" in _s(b.get("ipotek_turu")).lower() or "üst" in _s(b.get("ipotek_turu")).lower() or "ust" in _s(b.get("ipotek_turu")).lower():
            lim = EK._sayi_coz(b.get("ipotek_bedeli"))
            u["sari"].append("Üst sınır (limit) ipoteğinde toplam talep ipotek limitini aşamaz; İİK m. 150/ı hesap özeti ihtarı varsa ekleyin.")
            if lim > 0 and h["genel_toplam"] > lim:
                u["kirmizi"].append("Toplam talep (" + IM._tr_sayi(h["genel_toplam"]) + " TL) üst sınır ipotek limitini (" + IM._tr_sayi(lim) + " TL) aşıyor.")
            if mb["ilamli"] == "1" and not _s(b.get("hesap_ozeti_tarihi")):
                u["sari"].append("Limit ipoteğinde ilamlı yol için İİK m. 150/ı noter hesap özeti/ihtar bilgisi kontrol edilmelidir.")
    else:
        if not (_s(b.get("plaka")) or _s(b.get("sasi_no")) or _s(b.get("tescil_no")) or _s(b.get("rehin_aciklama"))):
            u["sari"].append("Rehinli taşınırın plaka/şasi veya rehin tescil bilgisi girilmedi.")
    if _s(b.get("ucuncu_kisi_ad")) and not b.get("ucuncu_kisi_taraf"):
        u["sari"].append("Üçüncü kişi malik/rehin veren var: İİK m. 146/149 gereği ona da ödeme/icra emri gönderilir; borçlu olarak taraflara ekleyin veya 'üçüncü kişiyi taraf olarak ekle' seçeneğini işaretleyin.")
    h["mod"] = mod
    h["mod_adi"] = mb["ad"]
    h["konu"] = konu_metni(mod, b)
    h["kodlar"] = {"takipTuru": mb["takipTuru"], "takipYolu": mb["takipYolu"], "takipSekli": mb["takipSekli"], "alacakKalemKod": mb["kalemKod"]}
    u["kirmizi_var"] = len(u["kirmizi"]) > 0
    return h


def rehin_xml_uret(
    vekil: Any,
    alacakli: Any,
    borclular: List[Any],
    rehin_bilgi: Dict[str, Any],
    kalemler: List[Dict[str, Any]],
    takip_tarihi: str,
    borclu_vekilleri: Optional[List[Dict[str, Any]]] = None,
    ucuncu_kisi_taraf: Any = None,
) -> Dict[str, Any]:
    b = rehin_bilgi or {}
    mod = str(b.get("mod") or "ipotek_ilamsiz")
    mb = mod_bilgi(mod)
    hesap = rehin_hesapla(b, kalemler, takip_tarihi)
    t_str = hesap["takip_tarihi"]
    konu = hesap["konu"]

    bl = list(borclular or [])
    if ucuncu_kisi_taraf is not None:
        ad_u = _s(getattr(ucuncu_kisi_taraf, "ad", ""))
        if ad_u and all(_s(getattr(x, "ad", "")).upper() != ad_u.upper() for x in bl):
            bl.append(ucuncu_kisi_taraf)
    if not bl:
        raise ValueError("En az bir borçlu bilgisi girin.")

    bv_list = [x for x in (borclu_vekilleri or []) if isinstance(x, dict) and _s(x.get("ad_soyad") or x.get("ad"))]
    bv_not = ""
    if bv_list:
        bv_not = " (Tebligat K. m. 11 gereğince borçlu vekili Av. " + ", ".join(_s(x.get("ad_soyad") or x.get("ad")) for x in bv_list) + " adına tebligat çıkarılması talebiyle.)"
    dayanak = _s(b.get("dayanak_aciklama")) or (("İpotek akit tablosu" if mb["tur"] == "ipotek" else "Taşınır rehin sözleşmesi") + ((" - " + _s(b.get("ipotek_tarihi") or b.get("rehin_tarihi"))) if _s(b.get("ipotek_tarihi") or b.get("rehin_tarihi")) else ""))
    satis = "ipotekli taşınmazın" if mb["tur"] == "ipotek" else "rehinli taşınırın"
    talep = (
        dayanak + " ile temin edilen toplam " + IM._tr_sayi(hesap["toplam_anapara"]) + " TL asıl alacak ve "
        + IM._tr_sayi(hesap["toplam_faiz"]) + " TL işlemiş faiz olmak üzere toplam " + IM._tr_sayi(hesap["genel_toplam"])
        + " TL'nin takip tarihinden itibaren işleyecek faizi, icra giderleri ve vekâlet ücreti ile birlikte tahsili, ödenmediği takdirde "
        + satis + " paraya çevrilmesi talebidir." + bv_not
    )

    root = ET.Element("exchangeData")
    ET.SubElement(root, "exchangeHeader", {"versiyon": "1.2"})
    dosyalar = ET.SubElement(root, "dosyalar")
    dosya = ET.SubElement(dosyalar, "dosya", {
        "id": "dosya_1",
        "dosyaTipi": "Genel İcra Dairesi",
        "dosyaTuru": "0",
        "takipTuru": mb["takipTuru"],
        "takipYolu": mb["takipYolu"],
        "takipSekli": mb["takipSekli"],
        "BK84MaddeUygulansin": "H",
        "BSMV5Uygulansin": "H",
        "BSMV15Uygulansin": "H",
        "KKDFUygulansin": "H",
        "dosyaBelirleyicisi": (getattr(alacakli, "ad", "") + " - " + getattr(bl[0], "ad", "") + " (" + mb["kisa"] + ")")[:120],
        "alacaklininTalepEttigiHak": talep[:1000],
        "aciklama48e9": mb["a48"][:250],
        "rehinIpotek15Aciklama": konu[:900],
    })
    alacakli_tid, borclu_tids = EK._taraf_ve_vekil_kur(dosya, vekil, alacakli, bl, borclu_vekilleri)

    belge_tar = IM.tarih_tr(IM.tarih_coz(b.get("ipotek_tarihi") or b.get("rehin_tarihi") or b.get("belge_tarihi"))) or t_str
    da_attrs = {
        "id": "diger_1",
        "digerAlacakAciklama": (dayanak + " - " + konu)[:250],
        "tarih": belge_tar,
        "tutar": "%.2f" % hesap["toplam_anapara"],
        "tutarTur": "PRBRMTL",
        "tutarAdi": "TL - Türk Lirası",
    }
    if _s(b.get("yevmiye_no") or b.get("tescil_no")):
        da_attrs["alacakNo"] = _s(b.get("yevmiye_no") or b.get("tescil_no"))[:60]
    da = ET.SubElement(dosya, "digerAlacak", da_attrs)

    kid = 1
    for k in hesap["kalemler"]:
        if not k["secili"] or k["tutar"] <= 0:
            continue
        ack = _s(k.get("aciklama")) or mb["kalemAdi"]
        ak = ET.SubElement(da, "alacakKalemi", {
            "id": "kalem_%d" % kid,
            "alacakKalemKod": mb["kalemKod"],
            "alacakKalemKodTuru": "1",
            "alacakKalemAdi": mb["kalemAdi"],
            "alacakKalemKodAciklama": ack[:120],
            "alacakKalemTutar": "%.2f" % k["tutar"],
            "alacakKalemIlkTutar": "%.2f" % k["tutar"],
            "tutarTur": "PRBRMTL",
            "tutarAdi": "TL - Türk Lirası",
            "aciklama": ack[:250],
        })
        if k["faiz_baslangic"] and k["faiz_turu"] != "yok":
            fkod, fad = EK._faiz_tip_bilgi(k["faiz_turu"])
            ET.SubElement(ak, "faiz", {
                "id": "faiz_%d" % kid,
                "baslangicTarihi": k["faiz_baslangic"],
                "faizTipKod": fkod,
                "faizTipKodAciklama": fad,
                "faizSureTip": "2",
            })
        ET.SubElement(ak, "ref", {"id": alacakli_tid, "to": "taraf"})
        for bt in borclu_tids:
            ET.SubElement(ak, "ref", {"id": bt, "to": "taraf"})
        EK._donem_faiz_kalemleri(da, k, kid, alacakli_tid, borclu_tids, ack)
        kid += 1

    ET.SubElement(da, "ref", {"id": alacakli_tid, "to": "taraf"})
    for bt in borclu_tids:
        ET.SubElement(da, "ref", {"id": bt, "to": "taraf"})

    return {"xml": EK._xml_pretty(root), "hesap": hesap}


REHIN_PROMPT = """Sen Türk icra hukuku uzmanısın. Sana verilen ipotek/rehin belgelerini (ipotek akit tablosu, tapu kaydı, ihtarname, İİK m. 68/b-150/ı hesap özeti, araç rehin sözleşmesi, taşınır rehin belgesi) oku ve SADECE geçerli JSON döndür:
{
  "belge_turu": "İpotek Akit Tablosu | Tapu Kaydı | Hesap Özeti | İhtarname | Araç Rehin Sözleşmesi | Taşınır Rehin Belgesi | İlam | Diğer",
  "onerilen_mod": "ipotek_ilamli | ipotek_ilamsiz | tasinir_ilamsiz | tasinir_ilamli",
  "alacakli": {"ad": "", "tc_vkn": "", "adres": "", "tip": "gercek|tuzel", "uets": ""},
  "borclu": {"ad": "", "tc_vkn": "", "adres": "", "tip": "gercek|tuzel", "uets": ""},
  "borclu_vekilleri": [{"ad_soyad": "", "baro_sicil": "", "adres": "", "uets": ""}],
  "il": "", "ilce": "", "mahalle": "", "ada": "", "parsel": "", "bagimsiz_bolum": "", "tapu_mudurlugu": "",
  "ipotek_tarihi": "GG/AA/YYYY", "yevmiye_no": "", "ipotek_derecesi": "", "ipotek_turu": "Anapara İpoteği | Üst Sınır (Limit) İpoteği", "ipotek_bedeli": 0,
  "rehin_turu": "Araç Rehni | Ticari İşletme Rehni | Diğer Menkul", "plaka": "", "sasi_no": "", "motor_no": "", "tescil_no": "", "rehin_tarihi": "GG/AA/YYYY", "rehin_bedeli": 0, "rehin_aciklama": "",
  "ucuncu_kisi_ad": "", "ucuncu_kisi_kimlik": "", "sonraki_rehin_hakki": "", "hesap_ozeti_tarihi": "", "dayanak_aciklama": "",
  "kalemler": [{"aciklama": "", "tutar": 0.0, "faiz_turu": "yasal|ticari", "faiz_baslangic": "GG/AA/YYYY"}],
  "okunamayan_alanlar": [{"alan": "ada", "etiket": "Ada", "neden": "Okunamadı"}],
  "tereddut_sorulari": []
}
KESİN KURAL (YORUM VE TAHMİN YASAK): Belgede açıkça okunamayan, silik, kesik veya tereddütlü hiçbir değeri tahmin etme; boş bırak ve okunamayan_alanlar dizisine ekle.
PTT UETS: 15 haneli UETS adresini (XXXXX-XXXXX-XXXXX) ilgili "uets" alanına yaz.
"""


def rehin_belge_oku(veri: bytes, dosya_adi: str, gemini_key: str, qwen_ayar: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    metin, gorseller = IM.pdf_metin_cikar(veri, dosya_adi)
    g, g_bilgi = EK._gemini_json_oku(metin, gorseller, gemini_key, REHIN_PROMPT)
    if not g:
        g = {
            "belge_turu": "Diğer",
            "onerilen_mod": "",
            "okunamayan_alanlar": [],
            "tereddut_sorulari": [],
            "eksik_sorular": ["Belge otomatik okunamadı (" + str(g_bilgi) + "); ipotek/rehin bilgilerini ve alacak kalemlerini elle girin."],
        }
    qwen_sonuc = {"aktif": False}
    if qwen_ayar and qwen_ayar.get("aktif") and metin:
        q, q_bilgi = EK._qwen_json_oku(metin, qwen_ayar, REHIN_PROMPT)
        if q:
            qwen_sonuc = EK._capraz_fark_bul(g, q, ["belge_turu", "onerilen_mod", "ada", "parsel", "yevmiye_no", "plaka"])
            qwen_sonuc["model"] = q_bilgi
        else:
            qwen_sonuc = {"aktif": True, "uyumlu": False, "farklar": [], "ozet": "Qwen teyidi alınamadı: " + str(q_bilgi)}
    return {"veri": g, "kaynak": g_bilgi, "qwen_teyit": qwen_sonuc}
