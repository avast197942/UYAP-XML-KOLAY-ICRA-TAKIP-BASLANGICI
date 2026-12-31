# -*- coding: utf-8 -*-
"""v1.37.0: Çek seri kodu, karşılıksızdır şerhi ve yerel çek okuma."""
import re

SERH_ADLARI = {
    "karsiliksiz": "Karşılıksız (para yetersizliği)",
    "hesap_kapali": "Hesap kapalı",
    "imza_farkli": "İmza farklı",
    "diger": "Diğer",
}


def seri_ayir(cek_no, seri_kodu=""):
    """Eski tek alandaki seri kısmını ayırır. Ayrılamazsa çek no aynen kalır."""
    no = str(cek_no or "").strip()
    seri = str(seri_kodu or "").strip()
    if seri or not no:
        return no, seri
    m = re.match(r"^([A-Za-zÇĞİÖŞÜçğıöşü]{1,6})\s*[-/]?\s*(\d{3,})$", no)
    if m:
        return m.group(2), m.group(1).upper()
    return no, ""


def seri_no_yaz(cek_no, seri_kodu=""):
    no = str(cek_no or "").strip()
    seri = str(seri_kodu or "").strip()
    if seri and seri.upper() not in no.upper().split():
        return (seri + " " + no).strip()
    return no


def _alan(deger, neden="PDF metin katmanından okundu; kontrol edin"):
    return {"deger": deger, "durum": "supheli", "neden": neden}


def _bos(a):
    if a is None:
        return True
    if isinstance(a, dict):
        return a.get("deger") in (None, "")
    return str(a).strip() == ""


def _deger(a):
    if isinstance(a, dict):
        return a.get("deger")
    return a


def serh_turu_bul(metin):
    t = metin or ""
    if re.search(r"hesap\s+kapal[ıi]", t, re.I):
        return "hesap_kapali"
    if re.search(r"imza\s*(uyuşmazl[ıi][ğg][ıi]|farkl[ıi]|benzemiyor)|imzalar\s+farkl[ıi]", t, re.I):
        return "imza_farkli"
    if re.search(r"karş[ıi]l[ıi][ğg][ıi]\s+yoktur|karş[ıi]l[ıi]ks[ıi]zd[ıi]r|karş[ıi]l[ıi]ks[ıi]z", t, re.I):
        return "karsiliksiz"
    return ""


def cek_metin_cikar(metin):
    """Yerel regex ile çek alanları. Bulunamayan alan dönmez."""
    t = metin or ""
    out = {}
    if len(t.strip()) < 8:
        return out
    up = t.upper()
    cek_mi = bool(re.search(r"\bÇEK\b|\bCEK\b|KEŞİDE|KESIDE|MUHATAP|KARŞILIKSIZ|KARSILIKSIZ", up))
    if not cek_mi:
        return out
    if re.search(r"\bBONO\b", up) and not re.search(r"\bÇEK\b|\bCEK\b", up):
        return out

    def tek(desen, flags=re.I):
        bulunan = list(re.finditer(desen, t, flags))
        if len(bulunan) == 1:
            return bulunan[0].group(1).strip()
        return ""

    tutar = tek(r"(?:ÇEK\s+BEDEL[İI]|TUTAR|BEDEL)\s*[:\-]?\s*#?\s*([\d]{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?)")
    if not tutar:
        m = list(re.finditer(r"#\s*([\d.,]+)\s*#", t))
        if len(m) == 1:
            tutar = m[0].group(1)
    if tutar:
        try:
            out["tutar"] = float(tutar.replace(".", "").replace(",", ".")) if ("," in tutar or "." in tutar) else float(tutar)
        except ValueError:
            out["tutar"] = tutar

    for p, kod in ((r"\bCHF\b|FRANK", "CHF"), (r"\bGBP\b|STERL[İI]N", "GBP"), (r"\bUSD\b|DOLAR", "USD"), (r"\bEUR\b|EURO", "EUR"), (r"\bTL\b|TRY|TÜRK LİRASI|₺", "TL")):
        if re.search(p, up):
            out["para"] = kod
            break

    tarih = r"(\d{1,2}[./\-]\d{1,2}[./\-]\d{4})"
    tz = tek(r"(?:TANZ[İI]M|KEŞ[İI]DE|KESIDE|DÜZENLEME)\s*(?:TAR[İI]H[İI])?\s*[:\-]?\s*" + tarih)
    if tz:
        out["tanzim"] = tz.replace(".", "/").replace("-", "/")
    ib = tek(r"İBRAZ\s*(?:TAR[İI]H[İI])?\s*[:\-]?\s*" + tarih)
    if not ib:
        ib = tek(r"IBRAZ\s*(?:TAR[İI]H[İI])?\s*[:\-]?\s*" + tarih)
    if ib:
        out["ibraz_tarihi"] = ib.replace(".", "/").replace("-", "/")
        out["vade"] = out["ibraz_tarihi"]
    sh = tek(r"(?:KARŞILIKSIZDIR\s+ŞERH[İIiı]|KARSILIKSIZDIR\s+SERH[İIiı]|ŞERH[İIiı]?\s+TAR[İIiı]H[İIiı])\s*[:\-]?\s*" + tarih)
    if sh:
        out["serh_tarihi"] = sh.replace(".", "/").replace("-", "/")
    elif out.get("ibraz_tarihi"):
        out["serh_tarihi"] = out["ibraz_tarihi"]

    yer = tek(r"(?:TANZ[İI]M|KEŞ[İI]DE|KESIDE)\s+YER[İI]\s*[:\-]?\s*([^\n\d]{2,40})")
    if yer:
        out["tanzim_yeri"] = yer
    oy = tek(r"ÖDEME\s+YER[İI]\s*[:\-]?\s*([^\n\d]{2,40})")
    if oy:
        out["odeme_yeri"] = oy

    seri = tek(r"SER[İI]\s*KODU\s*[:\-]?\s*([A-Za-zÇĞİÖŞÜçğıöşü0-9]{1,8})")
    no = tek(r"(?:ÇEK\s*(?:NO|NUMARASI)|CEK\s*(?:NO|NUMARASI))\s*[:\-]?\s*([A-Za-zÇĞİÖŞÜçğıöşü]{0,6}\s*\d{3,})")
    if not no:
        no = tek(r"SER[İI]\s*NO\s*[:\-]?\s*([A-Za-zÇĞİÖŞÜçğıöşü]{0,6}\s*\d{3,})")
    if no:
        n2, s2 = seri_ayir(no, seri)
        out["cek_no"] = n2
        if s2:
            seri = s2
    if seri:
        out["seri_kodu"] = seri.upper()

    banka = tek(r"(?:DÜZENLEYEN\s+BANKA|MUHATAP\s+BANKA|BANKA(?:\s+ADI)?)\s*[:\-]?\s*([^\n]{3,60})")
    if banka:
        out["banka_adi"] = banka
    sube = tek(r"ŞUBE(?:\s+ADI)?\s*[:\-]\s*([^\n]{2,40})")
    if sube:
        out["banka_sube_adi"] = sube
    kod = tek(r"ŞUBE\s+KODU\s*[:\-]?\s*(\d{2,6})")
    if kod:
        out["banka_sube_kod"] = kod
    hesap = tek(r"(?:HESAP|KOÇAN|KOCAN)\s*(?:NO|NUMARASI)\s*[:\-]?\s*([A-Za-z0-9\-]{3,30})")
    if hesap:
        out["hesap_no"] = hesap

    st = serh_turu_bul(t)
    if st:
        out["serh_turu"] = st
    kismi = tek(r"(?:KISM[İI]\s+ÖDENEN|ÖDENEN\s+TUTAR|KISM[İI]\s+ÖDEME)\s*[:\-]?\s*([\d]{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2})?)")
    if kismi:
        out["kismi_odenen"] = kismi
    out["tur"] = "cek"
    return out


def _yerel_uygula(hedef, yerel):
    if not isinstance(hedef, dict):
        return
    for k, v in yerel.items():
        if k == "kismi_odenen":
            continue
        if k not in hedef or _bos(hedef.get(k)):
            hedef[k] = _alan(v)
        elif k in ("cek_no", "seri_kodu"):
            # Yerel ayrıştırma seri/no ayrımını net yaptıysa onu kullan.
            if k == "seri_kodu" or (yerel.get("seri_kodu") and _bos(hedef.get("seri_kodu"))):
                hedef[k] = _alan(v)
    if yerel.get("cek_no") and yerel.get("seri_kodu"):
        hedef["cek_no"] = _alan(yerel["cek_no"])
        hedef["seri_kodu"] = _alan(yerel["seri_kodu"])
    # Eski birleşik çek no
    no = _deger(hedef.get("cek_no"))
    seri = _deger(hedef.get("seri_kodu"))
    n2, s2 = seri_ayir(no, seri)
    if s2 and s2 != (seri or ""):
        hedef["cek_no"] = _alan(n2, "Seri kodu çek numarasından ayrıldı; kontrol edin")
        hedef["seri_kodu"] = _alan(s2, "Seri kodu çek numarasından ayrıldı; kontrol edin")
    if _bos(hedef.get("serh_tarihi")):
        ib = _deger(hedef.get("ibraz_tarihi")) or _deger(hedef.get("vade"))
        if ib:
            hedef["serh_tarihi"] = _alan(ib, "İbraz tarihinden alındı; kontrol edin")


def sonuc_zenginlestir(sonuc, metin):
    if not isinstance(sonuc, dict):
        return sonuc
    yerel = cek_metin_cikar(metin)
    senet = sonuc.get("senet") if isinstance(sonuc.get("senet"), dict) else {}
    tur = _deger(senet.get("tur"))
    if tur in ("bono", "adi"):
        return sonuc
    if not yerel and tur != "cek":
        return sonuc
    if yerel:
        _yerel_uygula(senet, yerel)
        sonuc["senet"] = senet
        if yerel.get("kismi_odenen"):
            sonuc["v137_kismi_odenen"] = yerel["kismi_odenen"]
    elif tur == "cek":
        _yerel_uygula(senet, {})
    liste = sonuc.get("senetler")
    if isinstance(liste, list):
        for it in liste:
            if isinstance(it, dict) and (_deger(it.get("tur")) == "cek" or yerel):
                _yerel_uygula(it, yerel if len(liste) == 1 else {})
    return sonuc


def serh_notu(senetler):
    parcalar = []
    coklu = len([s for s in senetler if getattr(s, "tur", "") == "cek"]) > 1
    i = 0
    for sn in senetler:
        if getattr(sn, "tur", "") != "cek":
            continue
        i += 1
        tarih = str(getattr(sn, "serh_tarihi", "") or "").strip()
        tur = str(getattr(sn, "serh_turu", "") or "").strip()
        if not tarih and not tur:
            continue
        onek = f"{i}. çek: " if coklu else ""
        p = onek + "Karşılıksızdır şerhi"
        if tarih:
            p += " tarihi: " + tarih
        if tur:
            p += ("; " if tarih else ": ") + "Şerh türü: " + SERH_ADLARI.get(tur, tur)
        parcalar.append(p + ".")
    return (" " + " ".join(parcalar)) if parcalar else ""


ZORUNLU_CEK = ("tutar", "para", "tanzim", "ibraz_tarihi", "cek_no", "seri_kodu", "banka_adi", "banka_sube_adi")


def yerel_tam(yerel, yedek, metin):
    """Yerel metinden çekin tüm temel bilgileri ve taraflar okunmuşsa Gemini'ye gerek yoktur."""
    if not yerel or len(re.findall(r"(?im)^\s*(?:ÇEK|CEK)\s*(?:NO|NUMARASI)\b", metin or "")) > 1:
        return False
    if not all(yerel.get(k) for k in ZORUNLU_CEK):
        return False
    al = (yedek or {}).get("alacakli") or {}
    bo = ((yedek or {}).get("borclular") or [{}])[0]
    return all(_deger(t.get(k)) for t in (al, bo) for k in ("ad", "kimlik"))
