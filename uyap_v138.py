# -*- coding: utf-8 -*-
"""v1.38.0 — İlamdaki tüm davacı / davalıların çıkarılması (çoklu alacaklı / borçlu)."""
import re
from typing import Any, Dict, List

_KURUM = re.compile(r"limited|ltd|anonim|a.?s*ş|şirket|sirket|ticaret|sanayi|bank|belediye|kooperatif|holding|vakf|derne|kurum|müdürl|bakanl", re.I)


def _ad_norm(s: Any) -> str:
    s = str(s or "").casefold().replace("i̇", "i")
    s = re.sub(r"[^\wçğıöşü]+", " ", s)
    s = s.replace("limited şirketi", "ltd").replace("ltd şti", "ltd").replace("şti", "")
    return re.sub(r"\s+", " ", s).strip()


def _tip(ad: str, kimlik: str = "") -> str:
    k = re.sub(r"\D", "", kimlik or "")
    if len(k) == 11:
        return "kisi"
    if len(k) in (10, 16):
        return "kurum"
    return "kurum" if _KURUM.search(ad or "") else "kisi"


def _taraf(x: Any) -> Dict[str, Any]:
    if isinstance(x, str):
        x = {"ad": x}
    x = dict(x or {})
    ad = str(x.get("ad") or x.get("unvan") or x.get("ad_soyad") or "").strip()
    kimlik = str(x.get("kimlik") or x.get("tc_vkn") or "").strip()
    t = {"tip": x.get("tip") if x.get("tip") in ("kisi", "kurum") else _tip(ad, kimlik),
         "ad": ad, "kimlik": kimlik, "mersis": str(x.get("mersis") or ""),
         "uets": x.get("uets") or "", "adres": str(x.get("adres") or ""),
         "il": str(x.get("il") or ""), "ilce": str(x.get("ilce") or "")}
    if t["tip"] == "kurum" and not t["mersis"] and len(re.sub(r"\D", "", kimlik)) == 16:
        t["mersis"] = kimlik
    return t


def _ayni(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    na, nb = _ad_norm(a.get("ad")), _ad_norm(b.get("ad"))
    if not na or not nb:
        return False
    return na == nb or na in nb or nb in na


def _liste(ham: Any) -> List[Dict[str, Any]]:
    if isinstance(ham, dict):
        ham = [ham]
    out = []
    for x in ham or []:
        if isinstance(x, (dict, str)):
            t = _taraf(x)
            if t["ad"]:
                out.append(t)
    return out


def _baslik_taraflari(metin: str, etiket: str) -> List[Dict[str, Any]]:
    """Başlıkta 'DAVACI :' satırı ve altındaki numaralı / 've' ile bağlı ek taraflar."""
    if not metin:
        return []
    m = re.search(r"^\s*(?:" + etiket + r")\s*[:-]\s*(.+)$", metin, re.I | re.M)
    if not m:
        return []
    parcalar = [m.group(1)]
    for satir in metin[m.end():].splitlines():
        s = satir.strip()
        if not s:
            continue
        if re.match(r"(?:DAVACI|DAVALI|VEK[İI]L|KARŞI|MÜDAHİL|DAVA|KARAR|İHBAR)", s, re.I):
            break
        if re.match(r"^\d\s*[-.)]\s*\S", s):
            parcalar.append(re.sub(r"^\d\s*[-.)]\s*", "", s))
        else:
            break
    out = []
    for p in parcalar:
        for ad in re.split(r"\s+ve\s+(?=[A-ZÇĞİÖŞÜ])", p):
            ad = re.split(r"\s+[-–]\s+|\s+\[", ad)[0]
            ad = re.sub(r"\s+\d{10,16}\b.*$", "", ad).strip(" -–,")
            if len(ad) >= 3:
                kim = ""
                mk = re.search(r"\b(\d{16}|\d{11}|\d{10})\b", p)
                if mk and len(parcalar) == 1 and " ve " not in p:
                    kim = mk.group(1)
                out.append(_taraf({"ad": ad, "kimlik": kim}))
    return out


def coklu_taraflar(sonuc: Dict[str, Any], ham: Dict[str, Any], yerel: Dict[str, Any], metin: str) -> Dict[str, Any]:
    if not isinstance(sonuc, dict):
        return sonuc
    ham = ham if isinstance(ham, dict) else {}
    yerel = yerel if isinstance(yerel, dict) else {}
    sonuc_out = {}
    for tekil, cogul, etiket in (("davaci", "davacilar", r"DAVACI(?:LAR)?"), ("davali", "davalilar", r"DAVALI(?:LAR)?")):
        liste: List[Dict[str, Any]] = []
        ilk = _taraf(sonuc.get(tekil) or {})
        if ilk["ad"]:
            liste.append(ilk)
        adaylar = _liste(ham.get(cogul)) + _liste(sonuc.get(cogul)) + _baslik_taraflari(metin or "", etiket)
        if tekil == "davaci":
            # İmzaya itiraz vb.: önceki takip borçluları davacıdır.
            if str(sonuc.get("tazminat_ilam_turu") or yerel.get("tazminat_ilam_turu") or "") in ("170", "68a", "169a"):
                adaylar += [_taraf(x) for x in (sonuc.get("takip_borclular") or yerel.get("takip_borclular") or []) if str(x).strip()]
        else:
            if str(sonuc.get("tazminat_ilam_turu") or yerel.get("tazminat_ilam_turu") or "") in ("170", "68a", "169a"):
                ta = sonuc.get("takip_alacakli") or yerel.get("takip_alacakli")
                if ta:
                    adaylar += [_taraf(x) for x in re.split(r"\s+ve\s+", str(ta)) if x.strip()]
        karsi = _taraf(sonuc.get("davali" if tekil == "davaci" else "davaci") or {})
        for a in adaylar:
            if not a["ad"] or (karsi["ad"] and _ayni(a, karsi)):
                continue
            mevcut = next((x for x in liste if _ayni(x, a)), None)
            if mevcut is None:
                liste.append(a)
            else:
                for k in ("kimlik", "mersis", "adres", "il", "ilce"):
                    if not mevcut.get(k) and a.get(k):
                        mevcut[k] = a[k]
        sonuc_out[cogul] = liste
    sonuc["davacilar"] = sonuc_out["davacilar"]
    sonuc["davalilar"] = sonuc_out["davalilar"]
    mt = sonuc.get("muvekkil_taraf") or ""
    if mt == "davali":
        sonuc["alacaklilar"] = list(sonuc["davalilar"])
        sonuc["borclular"] = list(sonuc["davacilar"])
    else:
        sonuc["alacaklilar"] = list(sonuc["davacilar"])
        sonuc["borclular"] = list(sonuc["davalilar"])
    return sonuc


def _xml_coklu_alacakli(xml: str, form: Dict[str, Any]) -> str:
    import copy
    import xml.etree.ElementTree as ET
    liste = form.get("alacaklilar") if isinstance(form, dict) else None
    if not xml or not isinstance(liste, list) or len(liste) < 2 or "<exchangeData" not in xml:
        return xml
    import uyap_web as W
    ekler = []
    for a in liste[1:]:
        if isinstance(a, dict) and str(a.get("ad") or "").strip():
            try:
                ekler.append(W._taraf_yap(a, "Alacaklı"))
            except Exception:
                pass
    if not ekler:
        return xml
    import uyap_xml_uretici as U
    kok = ET.fromstring(xml.encode("utf-8"))
    olusturucu = U.UyapXmlOlusturucu()
    mevcut_idler = {e.get("id") for e in kok.iter() if e.get("id")}
    # yeni id üretimi mevcutlarla çakışmasın
    sayac = [900]
    def yeni(onek):
        while True:
            sayac[0] += 1
            aday = f"{onek}_ek{sayac[0]}"
            if aday not in mevcut_idler:
                mevcut_idler.add(aday)
                return aday
    degisti = False
    for dosya in kok.iter("dosya"):
        ilk = None
        for t in dosya.findall("taraf"):
            rol = t.find("rolTur")
            if rol is not None and rol.get("rolID") == "21":
                ilk = t
                break
        if ilk is None:
            continue
        ilk_id = ilk.get("id")
        vekil_refler = [copy.deepcopy(r) for r in ilk.findall("ref") if r.get("to") == "VekilKisi"]
        yeni_idler = []
        konum = list(dosya).index(ilk)
        for n, taraf in enumerate(ekler, 1):
            gecici = ET.Element("gecici")
            tid = olusturucu._taraf_element(gecici, taraf, "ALACAKLI", "21")
            el = gecici.find("taraf")
            # id'leri benzersizleştir
            harita = {}
            for e in el.iter():
                if e.get("id"):
                    harita[e.get("id")] = yeni(e.get("id").split("_")[0] if "_" in e.get("id") else e.tag)
                    e.set("id", harita[e.get("id")])
            yeni_tid = el.get("id")
            for vr in vekil_refler:
                el.append(copy.deepcopy(vr))
            iban = str((liste[n] or {}).get("iban") or "").replace(" ", "")
            if iban:
                ET.SubElement(el, "iban", {"no": iban})
            dosya.insert(konum + n, el)
            yeni_idler.append(yeni_tid)
        # alacak kalemleri ilk alacaklıya bağlıysa ek alacaklılara da bağla
        for kalem in dosya.iter("alacakKalemi"):
            refs = [r for r in kalem.findall("ref") if r.get("to") == "taraf" and r.get("id") == ilk_id]
            if refs:
                for nid in yeni_idler:
                    ET.SubElement(kalem, "ref", {"id": nid, "to": "taraf"})
        for diger in list(dosya):
            if diger.tag in ("senet", "cek", "police", "kontratKefil", "digerAlacak", "ilam"):
                refs = [r for r in diger.findall("ref") if r.get("to") == "taraf" and r.get("id") == ilk_id]
                if refs:
                    for nid in yeni_idler:
                        ET.SubElement(diger, "ref", {"id": nid, "to": "taraf"})
        degisti = True
    if not degisti:
        return xml
    govde = ET.tostring(kok, encoding="utf-8")
    from xml.dom import minidom
    return minidom.parseString(govde).toprettyxml(indent="  ", encoding="utf-8").decode("utf-8")
