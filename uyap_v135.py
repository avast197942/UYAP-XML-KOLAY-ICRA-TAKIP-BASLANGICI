# -*- coding: utf-8 -*-
"""v1.35.0 — Çoklu vekil ve ofis modu (Masaüstü).

Vekil listesi yalnızca yerel ayar dosyasında (ayarlar.json) tutulur; depoya veya
herhangi bir sunucuya gönderilmez. API anahtarları hiçbir yanıtta açık yazılmaz.
"""
from __future__ import annotations

import copy
import json
import re
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ALANLAR = ("adsoyad", "tc", "baro", "sicil", "uets", "adres", "buro", "il", "ilce", "telefon", "iban")
_KILIT = threading.RLock()
_SON: Dict[str, Any] = {"kaynak": "", "zaman": 0.0}
_KOTU: Dict[str, float] = {}  # anahtar -> son kota/yetki hatası zamanı (anahtar dışarı verilmez)


def _W():
    import uyap_web as W
    return W


def _oku() -> dict:
    return _W()._ayarlari_oku()


def _yaz(d: dict) -> None:
    _W()._ayarlari_yaz(d)


def _temiz(s: Any) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip()


def _ad_anahtar(ad: str) -> str:
    s = re.sub(r"^\s*(av\.?|avukat)\s+", "", _temiz(ad), flags=re.I)
    try:
        import uyap_v130 as V130
        return re.sub(r"\s+", " ", V130.fold(s)).strip()
    except Exception:
        return s.lower()


def _ad_soyad_bol(adsoyad: str) -> Tuple[str, str]:
    p = re.sub(r"^\s*(av\.?|avukat)\s+", "", _temiz(adsoyad), flags=re.I).split()
    if not p:
        return "", ""
    if len(p) == 1:
        return p[0].upper(), ""
    return " ".join(p[:-1]).upper(), p[-1].upper()


def _kayit_yap(v: Dict[str, Any], kaynak: str = "") -> Optional[Dict[str, Any]]:
    adsoyad = _temiz(v.get("adsoyad") or v.get("ad_soyad"))
    if not adsoyad:
        adsoyad = _temiz(f"{v.get('ad') or v.get('adi') or ''} {v.get('soyad') or v.get('soyadi') or ''}")
    if not adsoyad:
        return None
    k = {a: _temiz(v.get(a)) for a in ALANLAR}
    k["adsoyad"] = adsoyad
    k["tc"] = re.sub(r"\D", "", k["tc"])
    if not k["sicil"]:
        k["sicil"] = _temiz(v.get("baro_sicil"))
    k["id"] = _temiz(v.get("id")) or ("vk_" + uuid.uuid4().hex[:10])
    k["gemini_api_key"] = _temiz(v.get("gemini_api_key"))
    if kaynak:
        k["kaynak"] = kaynak
    elif v.get("kaynak"):
        k["kaynak"] = str(v.get("kaynak"))
    if v.get("vekil_no"):
        k["vekil_no"] = str(v.get("vekil_no"))
    return k


def _ayni(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    if a.get("tc") and b.get("tc") and a["tc"] == b["tc"]:
        return True
    return bool(_ad_anahtar(a.get("adsoyad", ""))) and _ad_anahtar(a.get("adsoyad", "")) == _ad_anahtar(b.get("adsoyad", ""))


def _varsayilan_duzelt(ofis: dict) -> None:
    ids = [v["id"] for v in ofis["vekiller"]]
    if not ids:
        ofis["varsayilan_id"] = ""
    elif ofis.get("varsayilan_id") not in ids:
        ofis["varsayilan_id"] = ids[0]


def yukle() -> dict:
    """Ofis vekil listesini döndürür; ilk çağrıda eski kayıtları taşır ve VEKILLER'i eşitler."""
    with _KILIT:
        W = _W()
        import uyap_xml_uretici as U
        ay = _oku()
        ofis = ay.get("v135_ofis")
        _ozel_konumlari_al()
        degisti = False
        if not isinstance(ofis, dict) or not isinstance(ofis.get("vekiller"), list):
            ofis = {"vekiller": [], "varsayilan_id": "", "silinen": [], "gorulen": []}
            # 1) vekil_ayarlari.json (VEKILLER) — yerel kopyadaki kayıtlı vekiller
            for no, v in (U.VEKILLER or {}).items():
                k = _kayit_yap(v, "vekil_ayarlari")
                if k:
                    k["vekil_no"] = str(no)
                    ofis["vekiller"].append(k)
            # 2) Ayarlar'daki "Varsayılan Vekil Bilgileri"
            vv = ay.get("varsayilan_vekil") if isinstance(ay.get("varsayilan_vekil"), dict) else {}
            k = _kayit_yap(vv, "varsayilan_vekil") if vv else None
            if k:
                mevcut = next((x for x in ofis["vekiller"] if _ayni(x, k)), None)
                if mevcut:
                    for a in ALANLAR:
                        if not mevcut.get(a) and k.get(a):
                            mevcut[a] = k[a]
                else:
                    ofis["vekiller"].append(k)
            # 3) Diğer kayıtlı avukat adları
            for ad in list(ay.get("kayitli_avukatlar") or []) + [ay.get("vekil_ad_soyad"), ay.get("avukat_ad_soyad")]:
                if isinstance(ad, str) and ad.strip():
                    k = _kayit_yap({"adsoyad": ad}, "kayitli_avukatlar")
                    if k and not any(_ayni(x, k) for x in ofis["vekiller"]):
                        ofis["vekiller"].append(k)
            degisti = True
        else:
            ofis.setdefault("silinen", [])
            ofis.setdefault("gorulen", [])
            # Sonradan eski yolla (vekil_ayarlari.json) eklenen vekilleri listeye al
            for no, v in (U.VEKILLER or {}).items():
                k = _kayit_yap(v, "vekil_ayarlari")
                if not k:
                    continue
                anahtar = _ad_anahtar(k["adsoyad"]) + "|" + k["tc"]
                if anahtar in ofis["gorulen"] or anahtar in ofis["silinen"]:
                    continue
                if not any(_ayni(x, k) for x in ofis["vekiller"]):
                    k["vekil_no"] = str(no)
                    ofis["vekiller"].append(k)
                    degisti = True
        temiz = []
        for v in ofis["vekiller"]:
            k = _kayit_yap(v) if isinstance(v, dict) else None
            if k:
                temiz.append(k)
        if len(temiz) != len(ofis["vekiller"]):
            degisti = True
        ofis["vekiller"] = temiz
        onceki = ofis.get("varsayilan_id")
        _varsayilan_duzelt(ofis)
        if onceki != ofis.get("varsayilan_id"):
            degisti = True
        gorulen = set(ofis.get("gorulen") or [])
        for v in ofis["vekiller"]:
            gorulen.add(_ad_anahtar(v["adsoyad"]) + "|" + v.get("tc", ""))
        if sorted(gorulen) != sorted(ofis.get("gorulen") or []):
            ofis["gorulen"] = sorted(gorulen)
            degisti = True
        if degisti:
            _yaz({"v135_ofis": ofis})
        _vekilleri_esitle(ofis)
        return ofis


_OZEL_KONUMLAR: Dict[str, dict] = {}
_OZEL_ALINDI = False


def _ozel_konumlari_al() -> None:
    global _OZEL_ALINDI
    if _OZEL_ALINDI:
        return
    _OZEL_ALINDI = True
    import uyap_xml_uretici as U
    kaynaklar = list((U.VEKILLER or {}).values())
    try:
        kaynaklar += list((U.vekilleri_yukle() or {}).values())
    except Exception:
        pass
    for v in kaynaklar:
        if isinstance(v, dict):
            k = _kayit_yap(v, "vekil_ayarlari")
            if k and (v.get("ilce_kodu") or v.get("il_kodu")):
                _OZEL_KONUMLAR.setdefault(_ad_anahtar(k["adsoyad"]) + "|" + k["tc"], {
                    "il": _temiz(v.get("il")).upper(), "ilce": _temiz(v.get("ilce")).upper(),
                    "il_kodu": str(v.get("il_kodu") or ""), "ilce_kodu": str(v.get("ilce_kodu") or "")})


def _konum_kodlari(v: dict, il: str, ilce: str) -> dict:
    W = _W()
    try:
        il_kodu = str(W.il_kodu_bul(il) or "")
    except Exception:
        il_kodu = ""
    sonuc = {"il_kodu": il_kodu, "ilce_kodu": "3" if (il == "ANTALYA" and ilce == "ALANYA") else ""}
    o = _OZEL_KONUMLAR.get(_ad_anahtar(v.get("adsoyad", "")) + "|" + v.get("tc", ""))
    if o and o["il"] == il:
        if o["il_kodu"]:
            sonuc["il_kodu"] = o["il_kodu"]
        if o["ilce"] == ilce:
            sonuc["ilce_kodu"] = o["ilce_kodu"]
    return sonuc


def _vekilleri_esitle(ofis: dict) -> None:
    """U.VEKILLER'i ofis listesiyle eşitler (varsayılan vekil ilk sırada)."""
    import uyap_xml_uretici as U
    W = _W()
    sirali = sorted(ofis["vekiller"], key=lambda v: 0 if v["id"] == ofis.get("varsayilan_id") else 1)
    yeni: Dict[str, Dict[str, str]] = {}
    kullanilan = set()
    no = 1
    for v in sirali:
        k = str(v.get("vekil_no") or "")
        if not k or k in kullanilan or k == "4":
            while str(no) in kullanilan or str(no) == "4":
                no += 1
            k = str(no)
        kullanilan.add(k)
        v["vekil_no"] = k
        ad, soyad = _ad_soyad_bol(v["adsoyad"])
        il = (v.get("il") or "ANTALYA").upper()
        ilce = (v.get("ilce") or ("ALANYA" if il == "ANTALYA" else "")).upper()
        konum = _konum_kodlari(v, il, ilce)
        il_kodu = konum["il_kodu"]
        yeni[k] = {"ad": ad, "soyad": soyad, "tc": v.get("tc", ""), "buro": v.get("buro") or v["adsoyad"],
                   "adres": adres_uets(v), "il": il, "ilce": ilce, "il_kodu": il_kodu,
                   "ilce_kodu": konum["ilce_kodu"]}
    U.VEKILLER.clear()
    U.VEKILLER.update(yeni)


def adres_uets(v: Dict[str, Any]) -> str:
    adres = _temiz(v.get("adres"))
    uets = _temiz(v.get("uets"))
    m = re.search(r"\d{5}-\d{5}-\d{5}", uets)
    if m and m.group(0) not in adres:
        return (adres + " · PTT UETS Adresi: " + m.group(0)).strip(" ·")
    return adres


def _disa(v: Dict[str, Any], anahtar: bool = False) -> Dict[str, Any]:
    d = {a: v.get(a, "") for a in ("id",) + ALANLAR}
    d["gemini_tanimli"] = bool(v.get("gemini_api_key"))
    if anahtar:
        d["gemini_api_key"] = v.get("gemini_api_key", "")
    return d


def liste_yaniti() -> dict:
    ofis = yukle()
    return {"ok": True, "vekiller": [dict(_disa(v), varsayilan=(v["id"] == ofis.get("varsayilan_id")), vekil_no=v.get("vekil_no", "")) for v in ofis["vekiller"]],
            "varsayilan_id": ofis.get("varsayilan_id", ""), "anahtar_kaynagi": anahtar_kaynagi_notu()}


def kaydet(veri: dict) -> dict:
    """Tek vekil ekler veya günceller."""
    with _KILIT:
        ofis = yukle()
        gelen = veri.get("vekil") if isinstance(veri.get("vekil"), dict) else veri
        vid = _temiz(gelen.get("id"))
        mevcut = next((v for v in ofis["vekiller"] if v["id"] == vid), None) if vid else None
        k = _kayit_yap(gelen)
        if not k:
            raise ValueError("Vekil ad soyad girin")
        W = _W()
        if k["tc"] and not W.tc_gecerli(k["tc"]):
            raise ValueError("Vekil TC kimlik numarası geçersiz")
        if mevcut:
            for a in ALANLAR:
                mevcut[a] = k[a]
            if gelen.get("gemini_temizle"):
                mevcut["gemini_api_key"] = ""
            elif k["gemini_api_key"]:
                mevcut["gemini_api_key"] = k["gemini_api_key"]
            hedef = mevcut
        else:
            if any(_ayni(x, k) for x in ofis["vekiller"]):
                raise ValueError("Bu vekil zaten kayıtlı.")
            k["id"] = "vk_" + uuid.uuid4().hex[:10]
            ofis["vekiller"].append(k)
            hedef = k
        if gelen.get("varsayilan") or not ofis.get("varsayilan_id"):
            ofis["varsayilan_id"] = hedef["id"]
        _varsayilan_duzelt(ofis)
        _yaz({"v135_ofis": ofis})
    return dict(liste_yaniti(), id=hedef["id"])


def sil(vid: str) -> dict:
    with _KILIT:
        ofis = yukle()
        v = next((x for x in ofis["vekiller"] if x["id"] == vid), None)
        if not v:
            raise ValueError("Vekil bulunamadı")
        ofis["vekiller"] = [x for x in ofis["vekiller"] if x["id"] != vid]
        ofis.setdefault("silinen", []).append(_ad_anahtar(v["adsoyad"]) + "|" + v.get("tc", ""))
        _varsayilan_duzelt(ofis)  # varsayılan silindiyse başka bir vekil varsayılan olur
        _yaz({"v135_ofis": ofis})
        _vekilleri_dosyadan_sil(v)
    return liste_yaniti()


def _vekilleri_dosyadan_sil(v: dict) -> None:
    import uyap_xml_uretici as U
    try:
        yol = Path(U.VEKIL_AYAR_DOSYASI)
        if not yol.exists():
            return
        veri = json.loads(yol.read_text(encoding="utf-8"))
        vk = veri.get("vekiller") if isinstance(veri, dict) and isinstance(veri.get("vekiller"), (list, dict)) else veri
        def esle(x):
            if not isinstance(x, dict):
                return False
            k = _kayit_yap(x)
            return bool(k) and _ayni(k, v)
        if isinstance(vk, dict):
            for key in [k for k, x in vk.items() if esle(x)]:
                vk.pop(key, None)
        elif isinstance(vk, list):
            vk[:] = [x for x in vk if not esle(x)]
        yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def varsayilan_yap(vid: str) -> dict:
    with _KILIT:
        ofis = yukle()
        if not any(v["id"] == vid for v in ofis["vekiller"]):
            raise ValueError("Vekil bulunamadı")
        ofis["varsayilan_id"] = vid
        _yaz({"v135_ofis": ofis})
    return liste_yaniti()


def disa_aktar(anahtarlar: bool = False) -> dict:
    ofis = yukle()
    return {"bicim": "uyap-vekil-listesi", "surum": "1.35.0", "varsayilan_id": ofis.get("varsayilan_id", ""),
            "anahtarlar_dahil": bool(anahtarlar),
            "vekiller": [_disa(v, anahtarlar) for v in ofis["vekiller"]]}


def ice_aktar(veri: Any) -> dict:
    if isinstance(veri, dict) and isinstance(veri.get("veri"), (dict, list)):
        veri = veri["veri"]
    if isinstance(veri, str):
        veri = json.loads(veri)
    liste = veri.get("vekiller") if isinstance(veri, dict) else veri
    if not isinstance(liste, list):
        raise ValueError("Geçersiz vekil listesi dosyası")
    with _KILIT:
        ofis = yukle()
        eklenen = 0
        id_harita = {}
        for x in liste:
            if not isinstance(x, dict):
                continue
            k = _kayit_yap(x, "ice_aktar")
            if not k:
                continue
            mevcut = next((y for y in ofis["vekiller"] if _ayni(y, k)), None)
            if mevcut:
                for a in ALANLAR:
                    if k.get(a):
                        mevcut[a] = k[a]
                if k.get("gemini_api_key"):
                    mevcut["gemini_api_key"] = k["gemini_api_key"]
                id_harita[str(x.get("id") or "")] = mevcut["id"]
            else:
                k["id"] = "vk_" + uuid.uuid4().hex[:10]
                ofis["vekiller"].append(k)
                id_harita[str(x.get("id") or "")] = k["id"]
                eklenen += 1
        if isinstance(veri, dict) and not ofis.get("varsayilan_id"):
            ofis["varsayilan_id"] = id_harita.get(str(veri.get("varsayilan_id") or ""), "")
        _varsayilan_duzelt(ofis)
        _yaz({"v135_ofis": ofis})
    return dict(liste_yaniti(), eklenen=eklenen)


# ---------------------------------------------------------------- seçim / XML
def secili_vekiller(form: dict) -> List[dict]:
    ofis = yukle()
    sec = _secili_vekiller(form)
    ov = form.get("v135_uets") if isinstance(form, dict) else None
    if isinstance(ov, dict):
        sec = [dict(v) for v in sec]
        for v in sec:
            k = str(ov.get(v["id"]) or "").strip()
            m = re.search(r"\d{5}-\d{5}-\d{5}", k)
            if m:
                v["adres"] = re.sub(r"\s*·?\s*PTT UETS Adresi:\s*\d{5}-\d{5}-\d{5}", "", v.get("adres") or "")
                v["uets"] = m.group(0)
    return sec


def _secili_vekiller(form: dict) -> List[dict]:
    ofis = yukle()
    ids = form.get("v135_secili") if isinstance(form, dict) else None
    if not isinstance(ids, list):
        return []
    harita = {v["id"]: v for v in ofis["vekiller"]}
    sec = [harita[str(i)] for i in ids if str(i) in harita]
    # varsayılan önce
    sec.sort(key=lambda v: 0 if v["id"] == ofis.get("varsayilan_id") else 1)
    return sec


def formu_hazirla(form: dict) -> dict:
    if not isinstance(form, dict) or not isinstance(form.get("v135_secili"), list):
        return form
    if str(form.get("vekil_secim") or "") == "yok":
        return form
    sec = secili_vekiller(form)
    if not sec:
        return form
    ilk = sec[0]
    ad, soyad = _ad_soyad_bol(ilk["adsoyad"])
    f = dict(form)
    import uyap_xml_uretici as U
    no = str(ilk.get("vekil_no") or "")
    kayitli = U.VEKILLER.get(no) if no and no != "4" else None
    if kayitli and kayitli.get("adres", "") == adres_uets(ilk):
        # v1.34.0'daki kayıtlı vekil yolu korunur (ilçe kodu dahil).
        f["vekil_secim"] = no
        return f
    f["vekil_secim"] = "4"
    f["vekil_diger"] = {"adsoyad": f"{ad} {soyad}".strip(), "tc": ilk.get("tc", ""),
                        "buro": ilk.get("buro") or ilk["adsoyad"], "adres": adres_uets(ilk),
                        "il": ilk.get("il") or "ANTALYA", "ilce": ilk.get("ilce") or ""}
    return f


def _vekil_adi(vk: ET.Element) -> str:
    k = vk.find("kisiTumBilgileri")
    v = vk.find("vekil")
    ad = soyad = ""
    if k is not None:
        ad, soyad = k.get("adi", ""), k.get("soyadi", "")
    if not (ad or soyad) and v is not None:
        ad, soyad = v.get("adi", ""), v.get("soyadi", "")
    return _ad_anahtar(f"{ad} {soyad}")


def xml_ekle(xml: str, sec: List[dict]) -> str:
    """Seçili diğer vekilleri alacaklı vekili olarak ekler (mevcut VekilKisi yapısıyla aynı)."""
    if not xml or len(sec) < 1 or "<exchangeData" not in xml:
        return xml
    kok = ET.fromstring(xml.encode("utf-8"))
    degisti = False
    for dosya in kok.iter("dosya"):
        cocuklar = list(dosya)
        alacakli_vk = [vk for vk in dosya.findall("VekilKisi")
                       if not (vk.find("vekil") is not None and vk.find("vekil").get("borcluVekiliMi") == "E")]
        if not alacakli_vk:
            continue  # vekilsiz takip: ekleme yapılmaz
        sablon = alacakli_vk[0]
        mevcut_adlar = {_vekil_adi(vk) for vk in alacakli_vk}
        mevcut_tc = set()
        for vk in alacakli_vk:
            k = vk.find("kisiTumBilgileri")
            if k is not None and k.get("tcKimlikNo"):
                mevcut_tc.add(k.get("tcKimlikNo"))
        tum_idler = {e.get("id") for e in kok.iter() if e.get("id")}
        alacaklilar = []
        for t in dosya.findall("taraf"):
            rol = t.find("rolTur")
            if rol is not None and rol.get("rolID") == "21":
                alacaklilar.append(t)
        if not alacaklilar:
            continue
        n = 1
        son_eklenen = sablon
        for v in sec:
            anahtar = _ad_anahtar(v["adsoyad"])
            if anahtar in mevcut_adlar or (v.get("tc") and v["tc"] in mevcut_tc):
                continue
            while f"VekilKisi_E{n}" in tum_idler:
                n += 1
            vid = f"VekilKisi_E{n}"
            tum_idler.add(vid)
            yeni = copy.deepcopy(sablon)
            yeni.set("id", vid)
            ad, soyad = _ad_soyad_bol(v["adsoyad"])
            ve = yeni.find("vekil")
            if ve is not None:
                if "id" in ve.attrib:
                    ve.set("id", f"vekil_E{n}")
                if "avukatlikBuroAdi" in ve.attrib:
                    ve.set("avukatlikBuroAdi", v.get("buro") or v["adsoyad"])
                if "vergiNo" in ve.attrib:
                    ve.set("vergiNo", v.get("tc", ""))
                if "adi" in ve.attrib:
                    ve.set("adi", ad)
                if "soyadi" in ve.attrib:
                    ve.set("soyadi", soyad)
                if v.get("sicil") and "baroNo" in ve.attrib:
                    ve.set("baroNo", v["sicil"])
                ve.set("borcluVekiliMi", "H")
            ki = yeni.find("kisiTumBilgileri")
            if ki is not None:
                if "id" in ki.attrib:
                    ki.set("id", f"kisiTumBilgileri_E{n}")
                ki.set("adi", ad)
                if soyad or "soyadi" in ki.attrib:
                    ki.set("soyadi", soyad)
                if v.get("tc") or "tcKimlikNo" in ki.attrib:
                    ki.set("tcKimlikNo", v.get("tc", ""))
            adr = yeni.find("adres")
            adres = adres_uets(v)
            if adr is None and adres and sablon.find("adres") is None:
                # şablonda adres yoksa (mobil ek takipler) adres öğesi eklenmez
                pass
            if adr is not None:
                if "id" in adr.attrib:
                    adr.set("id", f"adres_E{n}")
                adr.set("adres", adres)
                il = (v.get("il") or "").upper()
                if il and "il" in adr.attrib:
                    adr.set("il", il)
                    try:
                        adr.set("ilKodu", str(_W().il_kodu_bul(il) or ""))
                    except Exception:
                        pass
                if v.get("ilce") and "ilce" in adr.attrib:
                    adr.set("ilce", v["ilce"].upper())
            idx = list(dosya).index(son_eklenen) + 1
            dosya.insert(idx, yeni)
            son_eklenen = yeni
            for t in alacaklilar:
                ET.SubElement(t, "ref", {"id": vid, "to": "VekilKisi"})
            mevcut_adlar.add(anahtar)
            degisti = True
    if not degisti:
        return xml
    import uyap_v122 as V122
    decl = (re.match(r"^\s*(<\?xml[^>]*\?>)", xml) or [None, '<?xml version="1.0" encoding="UTF-8"?>'])[1]
    govde = ET.tostring(kok, encoding="unicode")
    try:
        from xml.dom import minidom
        govde = minidom.parseString(govde.encode("utf-8")).toprettyxml(indent="  ")
        govde = "\n".join(l for l in govde.splitlines()[1:] if l.strip())
    except Exception:
        pass
    out = decl + "\n" + govde + "\n"
    try:
        out = V122.dtd_normalize(out)
    except Exception:
        pass
    return out


def sonuc_uygula(res: dict, form: dict) -> dict:
    try:
        import uyap_v140 as _V140
        _V140.uygula(res, form)
    except Exception:
        __import__("logging").getLogger(__name__).exception("v140 kod/faiz uygulanamadı")
    try:
        import uyap_v139 as _V139x
        _V139x.xml_kod_uygula(res, form)
    except Exception:
        pass
    try:
        import uyap_v138 as _V138
        if isinstance(res, dict) and res.get("xml"):
            _y = _V138._xml_coklu_alacakli(res["xml"], form)
            if _y != res["xml"]:
                res["xml"] = _y
                for _a in ("yol", "yedek"):
                    try:
                        if res.get(_a) and Path(res[_a]).exists():
                            Path(res[_a]).write_text(_y, encoding="utf-8")
                    except Exception:
                        pass
    except Exception:
        pass
    if not isinstance(res, dict) or not isinstance(form, dict) or not isinstance(form.get("v135_secili"), list):
        return res
    if str(form.get("vekil_secim") or "") == "yok":
        return res
    sec = secili_vekiller(form)
    if len(sec) < 2 or not res.get("xml"):
        return res
    try:
        yeni = xml_ekle(res["xml"], sec)
    except Exception:
        return res
    if yeni != res["xml"]:
        res["xml"] = yeni
        for anahtar in ("yol", "yedek"):
            try:
                if res.get(anahtar) and Path(res[anahtar]).exists():
                    Path(res[anahtar]).write_text(yeni, encoding="utf-8")
            except Exception:
                pass
        if res.get("dosya_adi") and not res.get("yol"):
            try:
                p = _W().CIKTI / res["dosya_adi"]
                if p.exists():
                    p.write_text(yeni, encoding="utf-8")
            except Exception:
                pass
    res["v135_vekiller"] = [v["adsoyad"] for v in sec]
    return res


# ---------------------------------------------------------------- Gemini anahtarları
def _ortak_anahtar() -> str:
    W = _W()
    try:
        k = str(_oku().get("gemini_api_key") or "").strip()
        if k:
            return k
    except Exception:
        pass
    try:
        return str(W._gemini_anahtari_v135_eski() or "").strip()
    except Exception:
        return ""


def anahtar_sirasi(secili: Optional[List[str]] = None) -> List[Tuple[str, str]]:
    """(anahtar, kaynak adı) listesi: seçili vekillerin kendi anahtarları (varsayılan önce), sonra ofis ortak."""
    ofis = yukle()
    harita = {v["id"]: v for v in ofis["vekiller"]}
    if secili is None:
        secili = [ofis.get("varsayilan_id")]
    sira = [harita[str(i)] for i in secili if str(i) in harita]
    sira.sort(key=lambda v: 0 if v["id"] == ofis.get("varsayilan_id") else 1)
    out: List[Tuple[str, str]] = []
    for v in sira:
        k = (v.get("gemini_api_key") or "").strip()
        if k and all(k != x for x, _ in out):
            out.append((k, f"Av. {v['adsoyad']} anahtarı"))
    ortak = _ortak_anahtar()
    if ortak and all(ortak != x for x, _ in out):
        out.append((ortak, "Ofis Ortak Gemini Anahtarı"))
    return out


_YEREL = threading.local()


def istek_secimi_ayarla(baslik: Optional[str]) -> None:
    if baslik is None:
        _YEREL.secili = None
        return
    try:
        d = json.loads(baslik)
        _YEREL.secili = [str(x) for x in d] if isinstance(d, list) else None
    except Exception:
        _YEREL.secili = None


def aktif_sira() -> List[Tuple[str, str]]:
    return anahtar_sirasi(getattr(_YEREL, "secili", None))


def anahtar_kaynagi_notu() -> str:
    s = aktif_sira()
    return s[0][1] if s else ""


def gemini_anahtari_yeni() -> str:
    W = _W()
    if W._yapay_zekasiz_mi():
        return ""
    try:
        s = aktif_sira()
        if s:
            return s[0][0]
    except Exception:
        pass
    return W._gemini_anahtari_v135_eski()


def _kota_veya_yetki(resp) -> bool:
    kod = getattr(resp, "status_code", 0)
    if kod in (401, 403, 429):
        return True
    if kod == 400:
        try:
            t = resp.text or ""
        except Exception:
            t = ""
        return "API_KEY_INVALID" in t or "API key not valid" in t
    return False


def requests_sar(requests_mod) -> None:
    """Gemini isteklerinde kota/yetki hatasında sıradaki anahtara geçer."""
    if getattr(requests_mod, "_v135_sarili", False):
        return
    orijinal = requests_mod.post

    def post(url, *a, **kw):
        if "generativelanguage.googleapis.com" not in str(url):
            return orijinal(url, *a, **kw)
        W = _W()
        if W._yapay_zekasiz_mi():
            return orijinal(url, *a, **kw)
        try:
            sira = aktif_sira()
        except Exception:
            sira = []
        if len(sira) <= 1:
            r = orijinal(url, *a, **kw)
            if sira:
                _SON.update(kaynak=sira[0][1], zaman=time.time())
            return r
        headers = dict(kw.get("headers") or {})
        kullanilan = headers.get("x-goog-api-key") or ""
        adaylar = [x for x in sira]
        if kullanilan and all(kullanilan != k for k, _ in adaylar):
            adaylar.insert(0, (kullanilan, "Ofis Ortak Gemini Anahtarı"))
        # Yakın zamanda kota/yetki hatası veren anahtarları sona al
        simdi = time.time()
        adaylar.sort(key=lambda x: 1 if simdi - _KOTU.get(x[0], 0) < 60 else 0)
        son = None
        for k, kaynak in adaylar:
            h = dict(headers)
            h["x-goog-api-key"] = k
            kw2 = dict(kw)
            kw2["headers"] = h
            son = orijinal(url, *a, **kw2)
            _SON.update(kaynak=kaynak, zaman=time.time())
            if _kota_veya_yetki(son):
                _KOTU[k] = time.time()
                continue
            return son
        return son

    requests_mod.post = post
    requests_mod._v135_sarili = True


def son_kaynak() -> dict:
    return {"ok": True, "kaynak": _SON.get("kaynak") or anahtar_kaynagi_notu(), "sira": [ad for _, ad in aktif_sira()]}


# ---------------------------------------------------------------- UETS (v1.35.0 ek)
_UETS = re.compile(r"(?<!\d)(\d{5})\s*-\s*(\d{5})\s*-\s*(\d{5})(?!\d)")


def _uets_kod(s: Any) -> str:
    m = _UETS.search(str(s or ""))
    return "-".join(m.groups()) if m else ""


def uets_eslestir(metin: str, sonuc: Optional[dict] = None) -> List[Dict[str, str]]:
    """Belge metnindeki vekil UETS adreslerini vekil adı/TC ile eşleştirir (yerel regex)."""
    bulunan: List[Dict[str, str]] = []
    def ekle(ad, tc, uets, taraf=""):
        uets = _uets_kod(uets)
        ad = re.sub(r"^\s*(av\.?|avukat)\s+", "", _temiz(ad), flags=re.I)
        if not uets or not ad:
            return
        for b in bulunan:
            if _ad_anahtar(b["ad"]) == _ad_anahtar(ad):
                if tc and not b.get("tc"):
                    b["tc"] = tc
                return
        bulunan.append({"ad": ad, "tc": re.sub(r"\D", "", str(tc or "")), "uets": uets, "taraf": taraf})

    sonuc = sonuc or {}
    for taraf in ("davaci", "davali"):
        liste = sonuc.get(taraf + "_vekilleri") or []
        if isinstance(liste, dict):
            liste = [liste]
        for v in liste:
            if isinstance(v, dict):
                ekle(v.get("ad_soyad") or v.get("ad"), v.get("tc") or v.get("kimlik"), v.get("uets") or v.get("uets_adresi") or v.get("adres"), taraf)
    if metin:
        t = re.sub(r"\[([\d\-]{6,16})\s*\n\s*([\d\-]{1,10})\]", lambda m: "[" + m.group(1) + m.group(2) + "]", metin)
        taraf = ""
        for satir in t.splitlines():
            st = satir.strip()
            mt = re.match(r"^(DAVACI(?:LAR)?|KARŞI\s+DAVACI|DAVALI(?:LAR)?|ALACAKLI(?:LAR)?|BORÇLU(?:LAR)?)\s*[:\-]", st, re.I)
            if mt:
                taraf = "davali" if re.match(r"DAVALI|BOR", mt.group(1), re.I) else "davaci"
            mv = re.match(r"^(?:VEK[İI]L(?:İ|LERİ)?|AVUKAT(?:I|LARI)?)\s*[:\-]\s*(.+)$", st, re.I)
            if not mv:
                continue
            govde = mv.group(1)
            kod = _uets_kod(govde)
            if not kod:
                continue
            tc = ""
            for mk in re.finditer(r"\b(\d{11})\b", _UETS.sub(" ", govde)):
                tc = mk.group(1)
                break
            ad = re.split(r"\s+[-–]\s+|\s*\[|\s{2,}|,", govde)[0]
            ad = re.sub(r"\s+\d{5,}.*$", "", ad).strip(" -–,")
            # "Av. A B - Av. C D" gibi birden çok vekil aynı satırda ise yalnızca ilk ad alınır
            ekle(ad, tc, kod, taraf)
    return bulunan


def uets_kayda_isle(vid: str, uets: str) -> dict:
    """Kullanıcı onayından sonra kayıtlı vekilin UETS adresini günceller."""
    kod = _uets_kod(uets)
    if not kod:
        raise ValueError("Geçerli UETS adresi yok")
    with _KILIT:
        ofis = yukle()
        v = next((x for x in ofis["vekiller"] if x["id"] == vid), None)
        if not v:
            raise ValueError("Vekil bulunamadı")
        v["uets"] = kod
        _yaz({"v135_ofis": ofis})
    return liste_yaniti()
