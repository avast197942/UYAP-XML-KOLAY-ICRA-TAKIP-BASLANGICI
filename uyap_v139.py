# -*- coding: utf-8 -*-
"""v1.39.0 — İlam tazminat kodu ilamdaki ifadeye göre (9472 icra inkâr / 9227 kötü niyet)."""
import re
from pathlib import Path
from typing import Any, Dict

ADLAR = {"9472": "İcra İnkâr Tazminatı", "9227": "Kötü Niyet Tazminatı"}
NOT = "kod ilamdaki ifadeye göre kontrol ediniz"
# İlamda "icra inkâr tazminatı" ve "kötü niyet tazminatı" ifadelerinden yalnız biri yoksa (ikisi de ya da hiçbiri) kullanılacak varsayılan kod.
# Değiştirmek için yalnızca bu satırı düzenleyin: "9227" (Kötü Niyet) veya "9472" (İcra İnkâr).
VARSAYILAN_IIK170_TAZMINAT_KODU = "9227"
VARSAYILAN_IIK67_TAZMINAT_KODU = "9472"


def _katla(s: str) -> str:
    s = str(s or "").replace("İ", "i").replace("I", "ı").lower()
    for a, b in (("â", "a"), ("î", "i"), ("û", "u"), ("ı", "i"), ("ö", "o"), ("ü", "u"), ("ş", "s"), ("ç", "c"), ("ğ", "g")):
        s = s.replace(a, b)
    return s


def ifade_bul(metin: str) -> Dict[str, bool]:
    t = _katla(metin)
    inkar = bool(re.search(r"icra\s+inkar\w*\s+tazminat", t))
    kotu = bool(re.search(r"kotu\s*niyet\w*\s+tazminat", t))
    return {"inkar": inkar, "kotu": kotu}


def _tazminat_mi(k: Dict[str, Any]) -> bool:
    kod = str(k.get("tur_kodu") or k.get("kod") or "")
    if kod in ("9472", "9227") or k.get("v132_tazminat"):
        return True
    ad = _katla(k.get("ad"))
    tum = ad + " " + _katla(k.get("aciklama") or "")
    return "tazminat" in ad and bool(re.search(r"inkar|kotu.*niyet|imzaya|170|68/a|169", tum)) and not re.search(r"maddi|manevi|kidem|ihbar", ad)


def ilam_turu(sonuc: Dict[str, Any], metin: str) -> str:
    tur = str(sonuc.get("tazminat_ilam_turu") or "")
    dava = _katla(sonuc.get("dava_turu") or "")
    if "itirazin iptali" in dava:
        return "67"
    if "imzaya itiraz" in dava:
        return "170"
    if tur:
        return tur
    t = _katla(metin)
    i67 = bool(re.search(r"itirazin\s+iptali", t))
    i170 = bool(re.search(r"imzaya\s+itiraz", t)) or bool(re.search(r"170\s*/\s*3", t))
    if i67 and not i170:
        return "67"
    if i170:
        return "170"
    return ""


def tazminat_kodu_uygula(sonuc: Dict[str, Any], metin: str) -> Dict[str, Any]:
    if not isinstance(sonuc, dict):
        return sonuc
    f = ifade_bul(metin)
    tur = ilam_turu(sonuc, metin)
    ikisi = f["inkar"] and f["kotu"]
    if tur == "67":
        hedef = "9227" if (f["kotu"] and not f["inkar"]) else VARSAYILAN_IIK67_TAZMINAT_KODU
    elif f["inkar"] and not f["kotu"]:
        hedef = "9472"
    elif f["kotu"] or tur in ("170", "68a"):
        hedef = "9227" if (f["kotu"] and not f["inkar"]) else VARSAYILAN_IIK170_TAZMINAT_KODU
    else:
        hedef = ""
    sonuc["tazminat_kod_ifadesi"] = "ikisi" if ikisi else ("icra_inkar" if f["inkar"] else ("kotu_niyet" if f["kotu"] else "yok"))
    sonuc["tazminat_kod_turu"] = tur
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
                    k["ad"] = ADLAR[hedef] + ((" (" + par.group(1) + ")") if par and par.group(1) != "İlamdan" else "")
            if ikisi:
                k["tazminat_kod_notu"] = NOT
            else:
                k.pop("tazminat_kod_notu", None)
    if bulundu:
        sonuc["tazminat_kod_notu"] = NOT if ikisi else ""
    return sonuc
