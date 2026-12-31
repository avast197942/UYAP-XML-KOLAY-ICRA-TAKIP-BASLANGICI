# -*- coding: utf-8 -*-
"""v1.39.0 — İlam tazminat kodu ilamdaki ifadeye göre (9472 icra inkâr / 9227 kötü niyet)."""
import re
from pathlib import Path
from typing import Any, Dict

ADLAR = {"9472": "İcra İnkâr Tazminatı", "9227": "Kötü Niyet Tazminatı"}
NOT = "kod ilamdaki ifadeye göre kontrol ediniz"
# İlamda "icra inkâr tazminatı" ve "kötü niyet tazminatı" ifadelerinden yalnız biri yoksa (ikisi de ya da hiçbiri) kullanılacak varsayılan kod.
# Değiştirmek için yalnızca bu satırı düzenleyin: "9227" (Kötü Niyet) veya "9472" (İcra İnkâr).
VARSAYILAN_IIK170_TAZMINAT_KODU = "9472"


def _katla(s: str) -> str:
    s = str(s or "").replace("İ", "i").replace("I", "ı").lower()
    for a, b in (("â", "a"), ("î", "i"), ("û", "u"), ("ı", "i"), ("ö", "o"), ("ü", "u"), ("ş", "s"), ("ç", "c"), ("ğ", "g")):
        s = s.replace(a, b)
    return s


def ifade_bul(metin: str) -> Dict[str, bool]:
    t = _katla(metin)
    inkar = bool(re.search(r"(icra\s+)?inkar\w*\s+tazminat", t))
    kotu = bool(re.search(r"kotu\s*niyet\w*\s+tazminat", t))
    return {"inkar": inkar, "kotu": kotu}


def _tazminat_mi(k: Dict[str, Any]) -> bool:
    kod = str(k.get("tur_kodu") or k.get("kod") or "")
    if kod in ("9472", "9227") or k.get("v132_tazminat"):
        return True
    ad = _katla(k.get("ad"))
    return "tazminat" in ad and not re.search(r"maddi|manevi|kidem|ihbar", ad)


def tazminat_kodu_uygula(sonuc: Dict[str, Any], metin: str) -> Dict[str, Any]:
    if not isinstance(sonuc, dict):
        return sonuc
    f = ifade_bul(metin)
    if f["inkar"] and not f["kotu"]:
        hedef, belirsiz = "9472", False
    elif f["kotu"] and not f["inkar"]:
        hedef, belirsiz = "9227", False
    else:
        hedef, belirsiz = "", True
    sonuc["tazminat_kod_ifadesi"] = "icra_inkar" if hedef == "9472" else ("kotu_niyet" if hedef == "9227" else ("ikisi" if f["inkar"] else "yok"))
    bulundu = False
    for key in ("kalemler", "tum_kalemler"):
        for k in sonuc.get(key) or []:
            if not isinstance(k, dict) or not _tazminat_mi(k):
                continue
            bulundu = True
            if k.get("kod_elle"):
                continue
            if hedef:
                eski = str(k.get("tur_kodu") or k.get("kod") or "")
                k["tur_kodu"] = hedef
                if "kod" in k:
                    k["kod"] = hedef
                ad = str(k.get("ad") or "")
                if eski != hedef or not ad:
                    par = re.search(r"\(([^)]*)\)\s*$", ad)
                    k["ad"] = ADLAR[hedef] + ((" (" + par.group(1) + ")") if par and par.group(1) not in ("İlamdan",) else "")
                k.pop("tazminat_kod_notu", None)
            else:
                v = VARSAYILAN_IIK170_TAZMINAT_KODU
                if v in ADLAR and str(k.get("tur_kodu") or k.get("kod") or "") != v:
                    ad = str(k.get("ad") or "")
                    par = re.search(r"\(([^)]*)\)\s*$", ad)
                    k["ad"] = ADLAR[v] + ((" (" + par.group(1) + ")") if par and par.group(1) not in ("İlamdan",) else "")
                if v in ADLAR:
                    k["tur_kodu"] = v
                    if "kod" in k:
                        k["kod"] = v
                k["tazminat_kod_notu"] = NOT
    if bulundu:
        sonuc["tazminat_kod_notu"] = "" if hedef else NOT
    return sonuc


KOD_ADLARI = {
    "7172": "Asıl Alacak", "7168": "Asıl Alacak", "6913": "Kira Alacağı", "9472": "İnkar Tazminatı", "9227": "kötü niyet tazminatı",
    "7188": "Mahkeme vekalet Ücreti", "8709": "Yargı giderleri", "8732": "Harç",
}


def xml_kod_uygula(res: Dict[str, Any], form: Dict[str, Any]) -> Dict[str, Any]:
    import xml.etree.ElementTree as ET
    if not isinstance(res, dict) or not res.get("xml") or not isinstance(form, dict):
        return res
    if isinstance(form.get("ilam"), dict):
        return res
    kalemler = form.get("kalemler")
    if not isinstance(kalemler, list) or not any(isinstance(k, dict) and str(k.get("kod") or "").strip() for k in kalemler):
        return res
    secili = [k for k in kalemler if isinstance(k, dict) and k.get("secili", True) is not False]
    kok = ET.fromstring(res["xml"].encode("utf-8"))
    ana = [a for a in kok.iter("alacakKalemi") if a.get("alacakKalemKodTuru") != "2" and not str(a.get("id") or "").startswith("kalem_faiz")]
    degisti = False
    for a, k in zip(ana, secili):
        kod = str(k.get("kod") or "").strip()
        if kod:
            a.set("alacakKalemKod", kod)
            if kod in KOD_ADLARI:
                a.set("alacakKalemAdi", KOD_ADLARI[kod])
            degisti = True
    if degisti:
        from xml.dom import minidom
        res["xml"] = minidom.parseString(ET.tostring(kok, encoding="utf-8")).toprettyxml(indent="  ", encoding="utf-8").decode("utf-8")
        for anahtar in ("yol", "yedek"):
            try:
                if res.get(anahtar) and Path(res[anahtar]).exists():
                    Path(res[anahtar]).write_text(res["xml"], encoding="utf-8")
            except Exception:
                pass
    return res
