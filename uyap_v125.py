# -*- coding: utf-8 -*-
"""v1.25.0 / Mobil PWA v25 ortak motor (masaüstü).

1) Evrak türü tespiti (tespit_edilen_evrak_turu) + takip yolu uyumsuzluk matrisi
2) Banka alacaklı takipleri: %5 BSMV ayrı <alacakKalemi> (KodluBilgilerData.xml: 7177 ilamsız / 7178 ilamlı)
3) Çek ibraz süresi (TTK m. 796) ve bono ciranta/avalist protesto (TTK m. 714) uyarıları
4) Ek borçlu / müteselsil kefil / ciranta / avalist -> ayrı <taraf> + "Tahsilde tekerrür olmamak kaydıyla"
"""
from __future__ import annotations

import copy
import re
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any, Dict, List, Optional

EVRAK_TURLERI = ("bono", "cek", "ilam", "ipotek_rehin", "kira_sozlesmesi", "nafaka_karari",
                 "banka_kredi_ihtarname", "genel_alacak", "bilinmiyor")

EVRAK_ADI = {
    "bono": "Kambiyo Senedi (Bono)",
    "cek": "Kambiyo Senedi (Çek)",
    "ilam": "Mahkeme İlamı / Kararı",
    "ipotek_rehin": "İpotek / Rehin Belgesi",
    "kira_sozlesmesi": "Kira Sözleşmesi / Tahliye Taahhüdü",
    "nafaka_karari": "Nafaka Kararı",
    "banka_kredi_ihtarname": "Banka Kredi Sözleşmesi / Hesap Kat İhtarnamesi",
    "genel_alacak": "Genel Alacak Belgesi (sözleşme / fatura / cari hesap)",
    "bilinmiyor": "Belirsiz Evrak",
}

MOD_ADI = {
    "bono": "Kambiyo Senetlerine Mahsus Haciz Yolu - Bono (Örnek 10)",
    "cek": "Kambiyo Senetlerine Mahsus Haciz Yolu - Çek (Örnek 10)",
    "adi": "Genel Haciz Yolu - Adi Senet (Örnek 7)",
    "ilam": "İlamlı İcra (Örnek 4-5)",
    "kira": "Kira / Tahliye (Örnek 13 / 7 / 14)",
    "nafaka": "Nafaka / Çocuk Teslimi",
    "genel": "Genel Haciz Yolu (Örnek 7)",
    "rehin": "İpotek & Rehin (Örnek 6 / 8 / 9)",
}

ONERILEN_MOD = {
    "bono": "bono", "cek": "cek", "ilam": "ilam", "ipotek_rehin": "rehin",
    "kira_sozlesmesi": "kira", "nafaka_karari": "nafaka",
    "banka_kredi_ihtarname": "genel", "genel_alacak": "genel",
}

# Hangi evrak türü hangi aktif sekmede KABUL edilir
UYUMLU = {
    "bono": {"bono", "cek"},
    "cek": {"bono", "cek"},
    "ilam": {"ilam"},
    "ipotek_rehin": {"rehin"},
    "kira_sozlesmesi": {"kira"},
    "nafaka_karari": {"nafaka", "ilam"},
    "banka_kredi_ihtarname": {"genel", "rehin"},
    "genel_alacak": {"genel", "adi"},
    "bilinmiyor": {"bono", "cek", "adi", "ilam", "kira", "nafaka", "genel", "rehin"},
}

BSMV_KOD_ILAMSIZ = "7177"
BSMV_KOD_ILAMLI = "7178"
TEKERRUR = "Tahsilde tekerrür olmamak kaydıyla"


def _kucuk(s: Any) -> str:
    s = str(s or "")
    s = s.replace("İ", "i").replace("I", "ı").lower()
    return s


def _duz(s: Any) -> str:
    """Türkçe karakterleri sadeleştirilmiş küçük harf."""
    t = _kucuk(s)
    for a, b in (("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c"), ("â", "a")):
        t = t.replace(a, b)
    return t


def _metin_topla(v: Any, derinlik: int = 0) -> str:
    if derinlik > 6 or v is None:
        return ""
    if isinstance(v, dict):
        return " ".join(_metin_topla(x, derinlik + 1) for x in v.values())
    if isinstance(v, (list, tuple)):
        return " ".join(_metin_topla(x, derinlik + 1) for x in v)
    if isinstance(v, (str, int, float)):
        return str(v)
    return ""


def _alan(v: Any) -> str:
    if isinstance(v, dict):
        return str(v.get("deger") or "")
    return str(v or "")


def tespit_evrak_turu(veri: Any, kaynak_endpoint: str = "") -> str:
    """OCR sonucundan evrak türünü belirler. Önce modelin verdiği alan, sonra deterministik anahtar kelime."""
    if isinstance(veri, dict):
        m = _duz(_alan(veri.get("tespit_edilen_evrak_turu")))
        if m in EVRAK_TURLERI and m != "bilinmiyor":
            return m
    metin = _duz(_metin_topla(veri))
    ep = _duz(kaynak_endpoint)

    def var(*kelimeler: str) -> bool:
        return any(k in metin for k in kelimeler)

    # Kambiyo senetleri
    senet_tur = ""
    if isinstance(veri, dict):
        sn = veri.get("senet")
        if isinstance(sn, dict):
            senet_tur = _duz(_alan(sn.get("tur")))
        if not senet_tur and isinstance(veri.get("senetler"), list) and veri["senetler"]:
            s0 = veri["senetler"][0]
            if isinstance(s0, dict):
                senet_tur = _duz(_alan(s0.get("tur")))
    if senet_tur == "cek" or var("cek no", "kesideci", "karsiliksiz", "cek hamili") and not var("bono", "emre muharrer"):
        if senet_tur != "bono":
            return "cek"
    if senet_tur == "bono" or var("bono", "emre muharrer senet", "emre yazili senet"):
        return "bono"
    if var("ipotek akit", "ipotek belgesi", "resmi senet", "ipotek derecesi", "tasinmaz rehni", "rehin sozlesmesi",
           "ticari isletme rehni", "tasinir rehni", "ipotekli"):
        return "ipotek_rehin"
    if var("genel kredi sozlesmesi", "hesap kat", "hesabin kat", "kredi sozlesmesi", "150/i", "banka ve sigorta muamele",
           "bsmv", "kredi karti sozlesmesi", "nakdi kredi"):
        return "banka_kredi_ihtarname"
    if var("nafaka"):
        return "nafaka_karari"
    if var("kira sozlesmesi", "tahliye taahhu", "kiraci", "kiralayan", "tahliye"):
        return "kira_sozlesmesi"
    if var("gerekceli karar", "mahkeme", "esas no", "karar no", "ilam") and "oku" in ep and "ilam" in ep:
        return "ilam"
    if "ilam" in ep:
        return "ilam"
    if "kira" in ep:
        return "kira_sozlesmesi"
    if "nafaka" in ep:
        return "nafaka_karari"
    if "rehin" in ep:
        return "ipotek_rehin"
    if var("fatura", "cari hesap", "sozlesme", "dekont", "makbuz"):
        return "genel_alacak"
    if "/api/oku" in ep or ep.endswith("oku"):
        return "bono" if senet_tur != "adi" else "genel_alacak"
    return "bilinmiyor"


def uyumsuzluk(evrak: str, mod: str) -> Dict[str, Any]:
    evrak = evrak if evrak in EVRAK_TURLERI else "bilinmiyor"
    mod = mod if mod in MOD_ADI else "genel"
    uyumlu = mod in UYUMLU[evrak]
    onerilen = ONERILEN_MOD.get(evrak, "")
    if evrak in ("bono", "cek") and mod == "cek" and evrak == "bono":
        onerilen = "bono"
    sonuc = {"uyumsuz": not uyumlu, "evrak": evrak, "evrak_adi": EVRAK_ADI[evrak], "mod": mod,
             "mod_adi": MOD_ADI[mod], "onerilen_mod": onerilen,
             "onerilen_mod_adi": MOD_ADI.get(onerilen, ""), "mesaj": ""}
    if not uyumlu:
        normalde = MOD_ADI.get(onerilen, "")
        if evrak in ("bono", "cek"):
            normalde = "Kambiyo Senetlerine Mahsus Haciz Yolu (Örnek 10)"
        sonuc["mesaj"] = ("Yüklenen evrak %s olarak tespit edildi. Normalde %s uygulanır; yine de %s ile devam etmek istiyor musunuz?"
                          % (EVRAK_ADI[evrak], normalde, MOD_ADI[mod]))
    return sonuc


# ---------------- tarihler / uyarılar ----------------
def _tarih(s: Any) -> Optional[datetime]:
    s = str(s or "").strip()
    for f in ("%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, f)
        except Exception:
            pass
    return None


def cek_ibraz_uyarisi(keside: Any, ibraz: Any, keside_yeri: Any = "", odeme_yeri: Any = "") -> Dict[str, str]:
    ib = _tarih(ibraz)
    if not ib:
        return {"seviye": "amber", "mesaj": "Çekte bankaya ibraz tarihi girilmedi (TTK m. 796: aynı yerde 10 gün, farklı yerde 1 ay içinde ibraz şarttır)."}
    ke = _tarih(keside)
    if not ke:
        return {"seviye": "", "mesaj": ""}
    gun = (ib - ke).days
    ky, oy = _duz(keside_yeri).strip(), _duz(odeme_yeri).strip()
    ayni = bool(ky and oy and ky == oy)
    sinir = 10 if ayni else 30
    if gun > sinir:
        return {"seviye": "kirmizi", "mesaj": "TTK m. 796 ibraz süresi aşılmış olabilir (keşide ile ibraz arası %d gün; sınır %d gün) — süresinde ibraz edilmeyen çekle kambiyo takibi (Örnek 10) yapılamaz, Genel Haciz (Örnek 7) değerlendirin." % (gun, sinir)}
    return {"seviye": "", "mesaj": ""}


def bono_protesto_uyarisi(ek_borclular: List[Dict[str, Any]], mevcut_borclular: Optional[List[Dict[str, Any]]] = None) -> Dict[str, str]:
    roller = [_duz(b.get("sifat") or b.get("rol") or b.get("borclu_rolu") or "") for b in (ek_borclular or [])]
    roller += [_duz(b.get("rol") or b.get("borclu_rolu") or b.get("sifat") or "") for b in (mevcut_borclular or [])]
    if any(("ciranta" in r) or ("aval" in r) for r in roller):
        return {"seviye": "amber", "mesaj": "Cirantaya başvuru için vadeden itibaren 2 iş günü içinde ödememe protestosu (TTK m. 714) gereklidir; asıl borçlu (düzenleyen) ve onun lehine avalist için protesto aranmaz."}
    return {"seviye": "", "mesaj": ""}


def bsmv_hesapla(islemis_faiz: float) -> float:
    return round(float(islemis_faiz or 0) * 0.05 + 1e-9, 2)


def _sayi(v: Any) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "")
    if not s:
        return 0.0
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except Exception:
        return 0.0


def _tl(v: float) -> str:
    s = "{:,.2f}".format(float(v))
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------- XML ----------------
_KURUM = re.compile(r"(LİMİTED|LIMITED|LTD|A\.?\s?Ş\.?|ANONİM|ŞTİ|ŞİRKET|KOOPERATİF|BANKASI|HOLDİNG|SİGORTA|BELEDİYE)", re.I)


def _yeni_id_uretici(kok: ET.Element):
    en = 0
    for el in kok.iter():
        for a in ("id",):
            v = el.get(a) or ""
            m = re.search(r"_(\d+)$", v)
            # tarih ekli kimlikler (ör. kalem_faiz_1_01012026) sayaç değildir
            if m and len(m.group(1)) < 6:
                en = max(en, int(m.group(1)))
    sayac = [en]

    def yeni(onek: str) -> str:
        sayac[0] += 1
        return "%s_%d" % (onek, sayac[0])
    return yeni


def _borclu_taraflar(dosya: ET.Element) -> List[ET.Element]:
    out = []
    for t in dosya.findall("taraf"):
        r = t.find("rolTur")
        if r is not None and "BOR" in (r.get("Rol") or "").upper().replace("Ç", "C"):
            out.append(t)
    return out


def _adres_birlestir(adres: str, uets: str) -> str:
    adres = (adres or "").strip()
    uets = (uets or "").strip()
    if uets and uets not in adres:
        return (adres + " · PTT UETS Adresi: " + uets) if adres else ("PTT UETS Adresi: " + uets)
    return adres


def ek_borclu_taraflari_ekle(xml: str, ek: List[Dict[str, Any]]) -> str:
    ek = [b for b in (ek or []) if str(b.get("ad") or "").strip()]
    if not ek:
        return xml
    kok = ET.fromstring(xml.encode("utf-8"))
    yeni = _yeni_id_uretici(kok)
    for dosya in kok.iter("dosya"):
        mevcut = _borclu_taraflar(dosya)
        if not mevcut:
            continue
        sablon = mevcut[-1]
        son_taraf_idx = max(i for i, c in enumerate(list(dosya)) if c.tag == "taraf")
        yeni_idler = []
        for j, b in enumerate(ek):
            ad = str(b.get("ad") or "").strip()
            kimlik = re.sub(r"\s", "", str(b.get("kimlik") or ""))
            kurum = len(kimlik) == 10 or bool(_KURUM.search(ad))
            t = ET.Element("taraf", {"id": yeni("taraf")})
            kk = ET.SubElement(t, "kisiKurumBilgileri", {"id": yeni("KisiKurumBilgileri"), "ad": ad})
            if kurum:
                ET.SubElement(kk, "kurum", {"kurumAdi": ad, "vergiNo": kimlik, "kamuOzel": "O", "harcDurumu": "1"})
            else:
                parca = ad.split()
                soyad = parca[-1] if len(parca) > 1 else ""
                adi = " ".join(parca[:-1]) if len(parca) > 1 else ad
                ET.SubElement(kk, "kisiTumBilgileri", {"id": yeni("kisiTumBilgileri"), "tcKimlikNo": kimlik,
                                                        "adi": adi, "soyadi": soyad, "cinsiyeti": "E"})
            sab_adres = sablon.find(".//adres")
            adr = {"id": yeni("adres"), "adres": _adres_birlestir(str(b.get("adres") or ""), str(b.get("uets") or "")),
                   "adresTuruAciklama": "Yurt İçi İşyeri Adresi" if kurum else "Yurt İçi İkametgah Adresi",
                   "adresTuru": "ADRTR00002" if kurum else "ADRTR00001",
                   "ilKodu": (sab_adres.get("ilKodu") if sab_adres is not None else "") or "",
                   "il": (sab_adres.get("il") if sab_adres is not None else "") or "",
                   "ilce": "", "ilceKodu": ""}
            ET.SubElement(kk, "adres", adr)
            ET.SubElement(t, "rolTur", {"Rol": "BORÇLU", "rolID": "22"})
            dosya.insert(son_taraf_idx + 1 + j, t)
            yeni_idler.append(t.get("id"))
        borclu_idler = {x.get("id") for x in mevcut}
        # alacak kalemleri ve alacak kapları: mevcut borçluya ref veren her yere ek borçlu ref'i
        for kap in dosya.iter():
            if kap.tag not in ("alacakKalemi", "senet", "cek", "digerAlacak", "kontrat", "police"):
                continue
            refs = [c for c in kap if c.tag == "ref" and c.get("to") == "taraf"]
            if not any(r.get("id") in borclu_idler for r in refs):
                continue
            var_olan = {r.get("id") for r in refs}
            son = max(i for i, c in enumerate(list(kap)) if c.tag == "ref" and c.get("to") == "taraf")
            k = 1
            for nid in yeni_idler:
                if nid in var_olan:
                    continue
                kap.insert(son + k, ET.Element("ref", {"id": nid, "to": "taraf"}))
                k += 1
        # tahsilde tekerrür şerhi
        hak = dosya.get("alacaklininTalepEttigiHak") or ""
        if "tekerrür" not in hak.lower():
            dosya.set("alacaklininTalepEttigiHak", (hak.rstrip() + " " + TEKERRUR + ".").strip())
    return _yaz(kok, xml)


def _yaz(kok: ET.Element, orijinal: str) -> str:
    decl = '<?xml version="1.0" encoding="UTF-8"?>'
    m = re.match(r"\s*(<\?xml[^>]*\?>)", orijinal or "")
    if m:
        decl = m.group(1)
    ET.indent(kok, space="  ")
    return decl + "\n" + ET.tostring(kok, encoding="unicode") + "\n"


def _islemis_faiz_toplami(dosya: ET.Element) -> float:
    t = 0.0
    for k in dosya.iter("alacakKalemi"):
        if k.get("alacakKalemKod") in ("7182", "10753", "11009", "11266"):
            t += _sayi(k.get("alacakKalemTutar"))
    return round(t, 2)


def banka_bsmv_ekle(xml: str, banka: Dict[str, Any]) -> Dict[str, Any]:
    kok = ET.fromstring(xml.encode("utf-8"))
    rapor = []
    for dosya in kok.iter("dosya"):
        ilamli = (dosya.get("takipTuru") or "1") == "0"
        kod = BSMV_KOD_ILAMLI if ilamli else BSMV_KOD_ILAMSIZ
        faiz = _sayi(banka.get("islemis_faiz")) or _islemis_faiz_toplami(dosya)
        bsmv = _sayi(banka.get("bsmv"))
        if bsmv <= 0:
            bsmv = bsmv_hesapla(faiz)
        kap = None
        for c in dosya:
            if c.tag in ("digerAlacak", "senet", "cek"):
                kap = c
        if kap is None:
            kap = dosya.find("ilam")
        if kap is None or bsmv <= 0:
            continue
        if any(k.get("alacakKalemKod") in (BSMV_KOD_ILAMLI, BSMV_KOD_ILAMSIZ) for k in kap.iter("alacakKalemi")):
            continue
        yeni = _yeni_id_uretici(kok)
        ornek = None
        for k in kap.iter("alacakKalemi"):
            ornek = k
        pb = (ornek.get("tutarTur") if ornek is not None else None) or "PRBRMTL"
        pa = (ornek.get("tutarAdi") if ornek is not None else None) or "TL - Türk Lirası"
        ack = "%%5 BSMV (işlemiş temerrüt faizi %s TL üzerinden)" % _tl(faiz)
        el = ET.Element("alacakKalemi", {"id": yeni("kalem"), "alacakKalemKod": kod, "alacakKalemKodTuru": "0",
                                         "alacakKalemAdi": "BSMV", "alacakKalemKodAciklama": "BSMV",
                                         "alacakKalemTutar": "%.2f" % bsmv, "alacakKalemIlkTutar": "%.2f" % bsmv,
                                         "tutarTur": pb, "tutarAdi": pa, "aciklama": ack})
        if ornek is not None:
            for r in ornek:
                if r.tag == "ref":
                    el.append(copy.deepcopy(r))
        # son alacakKalemi'nden sonra ekle
        idx = max([i for i, c in enumerate(list(kap)) if c.tag == "alacakKalemi"] or [len(list(kap)) - 1])
        kap.insert(idx + 1, el)
        rapor.append({"bsmv": bsmv, "islemis_faiz": faiz, "kod": kod})
        # açıklama notları
        notlar = []
        nt, ny = str(banka.get("noter_tarih") or "").strip(), str(banka.get("noter_yevmiye") or "").strip()
        if nt or ny:
            notlar.append("Noter tasdikli hesap kat ihtarnamesi%s%s" % ((" " + nt + " tarihli") if nt else "", (" (Yevmiye No: " + ny + ")") if ny else ""))
        kefiller = [b for b in (banka.get("kefiller") or []) if str(b.get("ad") or "").strip()]
        for kf in kefiller:
            p = "Müteselsil kefil " + str(kf.get("ad")).strip()
            if kf.get("kefalet_limiti"):
                p += ", kefalet limiti %s TL" % _tl(_sayi(kf.get("kefalet_limiti")))
            if kf.get("kefalet_tarihi"):
                p += ", kefalet tarihi %s" % kf.get("kefalet_tarihi")
            notlar.append(p + " (TBK m. 583)")
        if notlar:
            hak = dosya.get("alacaklininTalepEttigiHak") or ""
            ek = "; ".join(notlar)
            if ek not in hak:
                dosya.set("alacaklininTalepEttigiHak", (hak.rstrip() + " " + ek + ".").strip())
    return {"xml": _yaz(kok, xml), "rapor": rapor}


def v125_uygula(res: Dict[str, Any], form: Dict[str, Any], tur: str) -> Dict[str, Any]:
    if not isinstance(res, dict) or not res.get("xml"):
        return res
    xml = res["xml"]
    form = form or {}
    banka = form.get("v125_banka") or {}
    if isinstance(banka, dict) and banka.get("aktif") and tur in ("genel", "rehin"):
        r = banka_bsmv_ekle(xml, banka)
        xml = r["xml"]
        if r["rapor"]:
            res["v125_bsmv"] = r["rapor"]
    ek = list(form.get("v125_ek_borclular") or [])
    if isinstance(banka, dict) and banka.get("aktif"):
        for kf in banka.get("kefiller") or []:
            if str(kf.get("ad") or "").strip() and not any(str(x.get("ad") or "").strip() == str(kf.get("ad")).strip() for x in ek):
                ek.append(dict(kf, sifat="Müteselsil Kefil"))
    if ek:
        xml = ek_borclu_taraflari_ekle(xml, ek)
    try:
        import uyap_v122 as V122
        xml = V122.dtd_normalize(xml)
    except Exception:
        pass
    res["xml"] = xml
    from pathlib import Path
    for anahtar in ("yol", "yedek"):
        try:
            if res.get(anahtar) and Path(res[anahtar]).exists():
                Path(res[anahtar]).write_text(xml, encoding="utf-8")
        except Exception:
            pass
    return res


def karsi_vekil_uygula(res: Dict[str, Any], form: Dict[str, Any]) -> Dict[str, Any]:
    """v1.28.0: Tüm takip türlerinde karşı vekil seçimini XML'e uygular."""
    if not isinstance(res, dict) or not res.get("xml"):
        return res
    import uyap_ilam_motor as IM
    import uyap_v122 as V122
    xml = res["xml"]
    kok = ET.fromstring(xml.encode("utf-8"))
    liste = []
    if str(form.get("karsi_vekil") or "yok").lower() in ("var", "true", "1") and str(form.get("tebligat_muhatabi") or "") not in ("borclu", "asil", "dogrudan"):
        for v in form.get("borclu_vekilleri") or []:
            if isinstance(v, dict) and str(v.get("ad_soyad") or v.get("ad") or "").strip():
                liste.append(v)
    degisti = False
    for dosya in kok.iter("dosya"):
        eski = []
        for vk in list(dosya.findall("VekilKisi")):
            v = vk.find("vekil")
            if v is not None and v.get("borcluVekiliMi") == "E":
                eski.append(vk.get("id"))
                dosya.remove(vk)
                degisti = True
        if eski:
            for parent in list(dosya.iter()):
                for ref in list(parent):
                    if ref.tag == "ref" and ref.get("to") == "VekilKisi" and ref.get("id") in eski:
                        parent.remove(ref)
        if not liste:
            continue
        ids = []
        ilk = dosya.find("taraf")
        for i, v in enumerate(liste, 1):
            vid = IM._borclu_vekil_element(dosya, v, i)
            yeni = list(dosya)[-1]
            if ilk is not None:
                dosya.remove(yeni)
                dosya.insert(list(dosya).index(ilk), yeni)
            ids.append(vid)
        for t in dosya.findall("taraf"):
            rol = t.find("rolTur")
            if rol is not None and rol.get("rolID") == "22":
                for vid in ids:
                    ET.SubElement(t, "ref", {"id": vid, "to": "VekilKisi"})
        IM.borclu_adresine_vekil_ekle(dosya, liste)
        hak = dosya.get("alacaklininTalepEttigiHak") or ""
        if "borçlu vekili" not in hak:
            adlar = ", ".join(re.sub(r"^(av\.?|avukat)\s+", "", str(v.get("ad_soyad") or v.get("ad") or "").strip(), flags=re.I) for v in liste)
            dosya.set("alacaklininTalepEttigiHak", (hak.rstrip() + f" (Tebligat K. m. 11 gereğince borçlu vekili Av. {adlar} adına tebligat çıkarılması talep olunur.)").strip())
        degisti = True
    if degisti:
        xml = V122.dtd_normalize(_yaz(kok, xml))
        res["xml"] = xml
        from pathlib import Path
        for anahtar in ("yol", "yedek"):
            try:
                if res.get(anahtar) and Path(res[anahtar]).exists():
                    Path(res[anahtar]).write_text(xml, encoding="utf-8")
            except Exception:
                pass
    return res


def ocr_etiketle(sonuc: Any, endpoint: str = "") -> Any:
    if isinstance(sonuc, dict):
        try:
            sonuc["tespit_edilen_evrak_turu"] = tespit_evrak_turu(sonuc, endpoint)
        except Exception:
            sonuc["tespit_edilen_evrak_turu"] = "bilinmiyor"
    return sonuc
