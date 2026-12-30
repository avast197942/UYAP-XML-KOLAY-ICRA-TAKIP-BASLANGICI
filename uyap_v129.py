# -*- coding: utf-8 -*-
"""
UYAP XML v1.29.0 — İlam Taraf Tespiti, İtirazın İptali %20 Tazminat & Ödeme Emri,
UDF Okuyucu, Yerel-Öncelikli Çıkarım, Maskeleme, Yapay Zekâsız Mod,
Yerel Takip Arşivi ve İhtiyati Haciz Talep Dilekçesi (Word/PDF).
"""
from __future__ import annotations

import base64
import copy
import io
import json
import logging
import os
import re
import uuid
import zipfile
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET

log = logging.getLogger("uyap_v129")

KVKK_BILGILENDIRME = (
    "KVKK BİLGİLENDİRMESİ: Yapay zekâ destekli okuma kullanıldığında belge içeriği "
    "Google Gemini hizmetine (yurt dışı) gönderilir; ücretsiz kullanımda Google bu içeriği "
    "hizmetlerini geliştirmek için kullanabilir ve insan incelemeciler okuyabilir. "
    "6698 sayılı Kişisel Verilerin Korunması Kanunu gereğince yapay zekâ destekli sistemi "
    "kullanmak istemeyenler, Yapay Zekâsız Mod ile bu işlemlerin tamamını manuel olarak girebilir."
)

MAHKEME_SECENEKLERI = [
    "Asliye Ticaret Mahkemesi",
    "Asliye Hukuk Mahkemesi",
    "Tüketici Mahkemesi",
    "Sulh Hukuk Mahkemesi",
    "İş Mahkemesi",
    "Diğer",
]


def _yuvarla(x: float) -> float:
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _tr_fold(s: str) -> str:
    if not s:
        return ""
    tab = str.maketrans({
        "İ": "i", "I": "i", "ı": "i",
        "Ş": "s", "ş": "s",
        "Ğ": "g", "ğ": "g",
        "Ü": "u", "ü": "u",
        "Ö": "o", "ö": "o",
        "Ç": "c", "ç": "c",
    })
    return s.translate(tab).lower()


def _tr_tutar_coz(s: Any) -> float:
    if s is None:
        return 0.0
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip().replace("TL", "").replace("₺", "").replace(" ", "")
    t = re.sub(r"[^0-9.,\-]", "", t)
    if not t:
        return 0.0
    if "," in t and "." in t:
        if t.rfind(",") > t.rfind("."):
            t = t.replace(".", "").replace(",", ".")
        else:
            t = t.replace(",", "")
    elif "," in t:
        parts = t.split(",")
        if len(parts[-1]) == 2:
            t = "".join(parts[:-1]) + "." + parts[-1]
        else:
            t = t.replace(",", "")
    elif t.count(".") > 1:
        t = t.replace(".", "")
    elif "." in t:
        parts = t.split(".")
        if len(parts[-1]) == 3 and len(parts[0]) <= 3:
            t = "".join(parts)
    try:
        return float(t)
    except ValueError:
        return 0.0


def _tr_para_bicim(x: float) -> str:
    s = f"{_yuvarla(x):,.2f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def tc_gecerli_mi(tc: str) -> bool:
    if not tc or not re.fullmatch(r"\d{11}", tc) or tc[0] == "0":
        return False
    d = [int(c) for c in tc]
    d10 = ((sum(d[0:9:2]) * 7) - sum(d[1:8:2])) % 10
    d11 = sum(d[:10]) % 10
    return d[9] == d10 and d[10] == d11


# ==============================================================================
# 1. UDF OKUYUCU (salt okunur, hiçbir UYAP belgesini değiştirmez)
# ==============================================================================

def udf_mi(veri: bytes, dosya_adi: str = "") -> bool:
    if dosya_adi and dosya_adi.lower().endswith(".udf"):
        return True
    if veri and veri[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(veri), "r") as zf:
                names = [n.lower() for n in zf.namelist()]
                return any(n.endswith("content.xml") for n in names)
        except Exception:
            return False
    return False


def udf_metin_cikar(veri: bytes) -> Dict[str, Any]:
    """UYAP .udf (ZIP -> content.xml -> <content><![CDATA[...]]></content>) dosyasını salt okunur açar.
    E-imzalı dosyalardaki sign.sgn dosyasını güvenle yok sayar."""
    if not veri:
        return {"ok": False, "metin": "", "imzali": False, "hata": "Boş UDF verisi"}
    try:
        with zipfile.ZipFile(io.BytesIO(veri), "r") as zf:
            names = zf.namelist()
            imzali = any(n.lower().endswith("sign.sgn") or n.lower().endswith(".sgn") for n in names)
            content_name = None
            for n in names:
                if n.lower().endswith("content.xml"):
                    content_name = n
                    break
            if not content_name:
                return {"ok": False, "metin": "", "imzali": imzali, "hata": "UDF içinde content.xml bulunamadı"}
            raw_xml = zf.read(content_name)
    except zipfile.BadZipFile:
        return {"ok": False, "metin": "", "imzali": False, "hata": "Geçersiz UDF/ZIP arşivi"}
    except Exception as e:
        return {"ok": False, "metin": "", "imzali": False, "hata": f"UDF okuma hatası: {type(e).__name__}"}

    xml_text = ""
    for enc in ("utf-8-sig", "utf-8", "cp1254", "iso-8859-9", "latin-1"):
        try:
            xml_text = raw_xml.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if not xml_text:
        xml_text = raw_xml.decode("utf-8", errors="replace")

    metin = ""
    # 1) Doğrudan <content><![CDATA[...]]></content> çıkarımı
    m = re.search(r"<content[^>]*>\s*<!\[CDATA\[(.*?)\]\]>\s*</content>", xml_text, re.S | re.I)
    if m:
        metin = m.group(1)
    else:
        # 2) XML parser ile <content> düğümü
        try:
            root = ET.fromstring(xml_text.encode("utf-8"))
            for el in root.iter():
                tag = el.tag.split("}")[-1].lower()
                if tag == "content" and el.text:
                    metin = el.text
                    break
            if not metin:
                metin = "\n".join(t.strip() for t in root.itertext() if t and t.strip())
        except Exception:
            m2 = re.search(r"<content[^>]*>(.*?)</content>", xml_text, re.S | re.I)
            if m2:
                metin = re.sub(r"<[^>]+>", " ", m2.group(1))
            else:
                metin = re.sub(r"<[^>]+>", " ", xml_text)

    # Kontrol karakterlerini temizle (satır sonu ve tab kalsın)
    metin = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", metin)
    metin = metin.replace("\r\n", "\n").replace("\r", "\n").strip()
    return {"ok": bool(metin), "metin": metin, "imzali": imzali, "hata": "" if metin else "UDF metni boş"}


def metin_cikar_genel(veri: bytes, dosya_adi: str = "") -> Tuple[str, bool, bool]:
    """(metin, udf_mi_flag, imzali_flag) döndürür. PDF metin katmanını da yerelde okur."""
    if udf_mi(veri, dosya_adi):
        r = udf_metin_cikar(veri)
        return r.get("metin", ""), True, bool(r.get("imzali"))
    ext = Path(dosya_adi or "").suffix.lower()
    if ext == ".pdf" or (veri and veri[:4] == b"%PDF"):
        try:
            try:
                import pymupdf as fitz
            except ImportError:
                import fitz
            doc = fitz.open(stream=veri, filetype="pdf")
            sayfalar = [doc[i].get_text("text") for i in range(min(len(doc), 30))]
            doc.close()
            return "\n".join(sayfalar).strip(), False, False
        except Exception:
            return "", False, False
    if ext in (".txt", ".xml", ".csv"):
        try:
            return veri.decode("utf-8-sig", errors="replace").strip(), False, False
        except Exception:
            return "", False, False
    return "", False, False


# ==============================================================================
# 2. MASKELEME MOTORU (TC, VKN, MERSİS, IBAN, TEL, ADRES — İsimler maskelenmez!)
# ==============================================================================

_TOKEN_RE = re.compile(r"\[(?:TC|VKN|MERSIS|IBAN|TEL|ADRES)_\d+\]")


def maskele(metin: str) -> Tuple[str, Dict[str, str]]:
    """Metindeki TC, VKN, MERSİS, IBAN, telefon ve adresleri [TC_1] vb. belirteçlerle değiştirir.
    Taraf ve avukat isimleri maskelenmez (taraf tespiti için gerekir).
    Harita yalnızca bellekte tutulur."""
    if not metin:
        return "", {}
    harita: Dict[str, str] = {}
    ters: Dict[str, str] = {}
    sayac: Dict[str, int] = {"IBAN": 0, "MERSIS": 0, "TC": 0, "VKN": 0, "TEL": 0, "ADRES": 0}

    def _al_token(tur: str, deger: str) -> str:
        temiz = deger.strip()
        if not temiz:
            return deger
        anahtar = f"{tur}:{temiz}"
        if anahtar in ters:
            return ters[anahtar]
        sayac[tur] += 1
        tok = f"[{tur}_{sayac[tur]}]"
        harita[tok] = temiz
        ters[anahtar] = tok
        return tok

    out = metin

    # 1) IBAN (TR + 24 rakam, aralarda boşluk olabilir)
    def _rep_iban(m: re.Match) -> str:
        raw = m.group(0)
        compact = re.sub(r"[\s\-]", "", raw).upper()
        if re.fullmatch(r"TR\d{24}", compact):
            return _al_token("IBAN", raw)
        return raw

    out = re.sub(r"\bTR\d{2}(?:[\s\-]?\d{4}){5}[\s\-]?\d{2}\b", _rep_iban, out, flags=re.I)

    # 2) MERSİS (16 haneli sayı)
    def _rep_mersis(m: re.Match) -> str:
        return _al_token("MERSIS", m.group(0))

    out = re.sub(r"(?<!\d)\d{16}(?!\d)", _rep_mersis, out)

    # 3) Telefon numaraları (+90 / 05xx / (0xxx) xxx xx xx)
    def _rep_tel(m: re.Match) -> str:
        digits = re.sub(r"\D", "", m.group(0))
        if 10 <= len(digits) <= 13:
            return _al_token("TEL", m.group(0))
        return m.group(0)

    out = re.sub(
        r"(?:\+90|0)\s*\(?\s*[2-5]\d{2}\s*\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}\b",
        _rep_tel,
        out,
    )

    # 4) TC Kimlik No (11 haneli geçerli TC veya etiketli 11 hane)
    def _rep_tc(m: re.Match) -> str:
        val = m.group(0)
        if tc_gecerli_mi(val):
            return _al_token("TC", val)
        return val

    out = re.sub(r"(?<!\d)\d{11}(?!\d)", _rep_tc, out)
    # Etiketli ama kontrol hanesi bozuk/sentetik 11 haneli TC'ler de maskelensin
    def _rep_tc_etiket(m: re.Match) -> str:
        return m.group(1) + _al_token("TC", m.group(2))

    out = re.sub(
        r"((?:T\.?\s*C\.?\s*(?:Kimlik)?\s*(?:No|Numarası)?|TCKN)\s*[:\-]?\s*)(\d{11})\b",
        _rep_tc_etiket,
        out,
        flags=re.I,
    )

    # 5) VKN (10 haneli, etiketli veya bağımsız 10 hane)
    def _rep_vkn_etiket(m: re.Match) -> str:
        return m.group(1) + _al_token("VKN", m.group(2))

    out = re.sub(
        r"((?:V\.?\s*K\.?\s*N\.?|Vergi\s*(?:Kimlik)?\s*(?:No|Numarası)?)\s*[:\-]?\s*)(\d{10})\b",
        _rep_vkn_etiket,
        out,
        flags=re.I,
    )

    def _rep_vkn_bare(m: re.Match) -> str:
        return _al_token("VKN", m.group(0))

    out = re.sub(r"(?<!\d)\d{10}(?!\d)", _rep_vkn_bare, out)

    # 6) Adres satırları (Adres:, Adresi:, Tebligat Adresi:, İkametgah:)
    def _rep_adres(m: re.Match) -> str:
        etiket = m.group(1)
        deger = m.group(2).strip()
        if len(deger) < 6 or _TOKEN_RE.fullmatch(deger):
            return m.group(0)
        return etiket + _al_token("ADRES", deger)

    out = re.sub(
        r"((?:Tebligat\s+|İkametg[aâ]h\s+|İş\s+|Yerleşim\s+Yeri\s+)?Adres(?:i)?\s*[:\-]\s*)([^\n]{6,220})",
        _rep_adres,
        out,
        flags=re.I,
    )

    return out, harita


def maske_coz(veri: Any, harita: Dict[str, str], _yol: str = "") -> Tuple[Any, List[str]]:
    """Maskelenmiş yanıt içindeki tüm [TC_1] vb. belirteçleri geri yerleştirir.
    Geri yerleştirilemeyen belirteçlerin alan yollarını döndürür."""
    cozulmeyen: List[str] = []

    def _walk(obj: Any, yol: str) -> Any:
        if isinstance(obj, str):
            s = obj
            for tok, gercek in harita.items():
                if tok in s:
                    s = s.replace(tok, gercek)
            kalan = _TOKEN_RE.findall(s)
            if kalan:
                cozulmeyen.append(yol or ",".join(kalan))
            return s
        if isinstance(obj, list):
            return [_walk(v, f"{yol}[{i}]") for i, v in enumerate(obj)]
        if isinstance(obj, dict):
            return {k: _walk(v, f"{yol}.{k}" if yol else str(k)) for k, v in obj.items()}
        return obj

    return _walk(veri, _yol), cozulmeyen


# ==============================================================================
# 3. AVUKAT EŞLEŞTİRME & İLAM TARAF TESPİTİ / KALEM FİLTRELEME
# ==============================================================================

def avukat_adi_norm(ad: str) -> str:
    if not ad:
        return ""
    s = _tr_fold(str(ad))
    s = re.sub(r"\b(stj\.?|stajyer|av\.?|avukat|sayin|sn\.?|dr\.?|prof\.?)\b", " ", s)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    if abs(len(a) - len(b)) > 3:
        return 4
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def avukat_eslesir_mi(ad1: str, ad2: str) -> bool:
    n1 = avukat_adi_norm(ad1)
    n2 = avukat_adi_norm(ad2)
    if not n1 or not n2:
        return False
    if n1 == n2:
        return True
    t1 = [t for t in n1.split() if len(t) >= 2]
    t2 = [t for t in n2.split() if len(t) >= 2]
    if len(t1) >= 2 and len(t2) >= 2:
        s1, s2 = set(t1), set(t2)
        kisa, uzun = (s1, s2) if len(s1) <= len(s2) else (s2, s1)
        if kisa.issubset(uzun):
            return True
    if len(n1) >= 6 and len(n2) >= 6 and _levenshtein(n1, n2) <= 2:
        return True
    return False


def _vekil_listesi_adlari(vekiller: Any) -> List[str]:
    out: List[str] = []
    if not vekiller:
        return out
    if isinstance(vekiller, str):
        return [vekiller]
    if isinstance(vekiller, dict):
        vekiller = [vekiller]
    for v in vekiller:
        if isinstance(v, str) and v.strip():
            out.append(v.strip())
        elif isinstance(v, dict):
            ad = str(v.get("ad_soyad") or v.get("ad") or "").strip()
            if not ad:
                ad = f"{v.get('adi', '')} {v.get('soyadi', '')}".strip()
            if ad:
                out.append(ad)
    return out


def ilam_taraf_tespit_ve_filtrele(
    sonuc: Dict[str, Any],
    kayitli_avukatlar: List[Any],
    manuel_taraf: Optional[str] = None,
) -> Dict[str, Any]:
    """İlam sonucundaki davacı/davalı vekillerini kayıtlı avukatlarla karşılaştırır,
    müvekkil tarafını belirler ve kalemleri buna göre filtreler.

    Dönüş alanları:
      - muvekkil_taraf: "davaci" | "davali" | ""
      - tespit_durumu: "otomatik" | "manuel" | "bulunamadi" | "iki_tarafta"
      - eslesen_avukat: str
      - taraf_uyari: str
      - uyari_kalem_yok: str
      - alacakli / borclular / borclu_vekilleri / karsi_vekil_var
      - tum_kalemler (filtresiz yedek), kalemler (filtrelenmiş)
    """
    res = copy.deepcopy(sonuc or {})
    kayitli_adlar: List[str] = []
    for ka in (kayitli_avukatlar or []):
        if isinstance(ka, str) and ka.strip():
            kayitli_adlar.append(ka.strip())
        elif isinstance(ka, dict):
            ad = str(ka.get("ad_soyad") or ka.get("ad") or "").strip()
            if not ad:
                ad = f"{ka.get('adi', '')} {ka.get('soyadi', '')}".strip()
            if ad:
                kayitli_adlar.append(ad)

    davaci_v = _vekil_listesi_adlari(res.get("davaci_vekilleri") or res.get("davaci_vekili"))
    davali_v = _vekil_listesi_adlari(res.get("davali_vekilleri") or res.get("davali_vekili"))

    davaci_eslesme = ""
    davali_eslesme = ""
    for ka in kayitli_adlar:
        if not davaci_eslesme and any(avukat_eslesir_mi(ka, v) for v in davaci_v):
            davaci_eslesme = ka
        if not davali_eslesme and any(avukat_eslesir_mi(ka, v) for v in davali_v):
            davali_eslesme = ka

    taraf_uyari = ""
    eslesen_avukat = ""
    if manuel_taraf in ("davaci", "davali"):
        muvekkil_taraf = manuel_taraf
        tespit_durumu = "manuel"
        eslesen_avukat = davaci_eslesme if manuel_taraf == "davaci" else davali_eslesme
    else:
        if davaci_eslesme and davali_eslesme:
            muvekkil_taraf = ""
            tespit_durumu = "iki_tarafta"
            taraf_uyari = (
                "Kayıtlı avukat hem davacı hem davalı taraf vekilleri arasında eşleşti. "
                "Tahmin yapılmadı; lütfen müvekkilinizin tarafını (Davacı / Davalı) elle seçin."
            )
        elif davaci_eslesme:
            muvekkil_taraf = "davaci"
            tespit_durumu = "otomatik"
            eslesen_avukat = davaci_eslesme
        elif davali_eslesme:
            muvekkil_taraf = "davali"
            tespit_durumu = "otomatik"
            eslesen_avukat = davali_eslesme
        else:
            muvekkil_taraf = ""
            tespit_durumu = "bulunamadi"
            taraf_uyari = (
                "Ayarlar'da kayıtlı avukat ilamdaki taraf vekilleriyle eşleşmedi. "
                "Tahmin yapılmadı; lütfen müvekkilinizin tarafını (Davacı / Davalı) seçin."
            )

    # Tüm kalemleri sakla (tek tıkla Davacı/Davalı geçişinde yeniden hesaplama için)
    tum_kalemler = list(res.get("tum_kalemler") or res.get("kalemler") or [])
    res["tum_kalemler"] = copy.deepcopy(tum_kalemler)

    def _kalem_lehine(k: Dict[str, Any]) -> str:
        t = _tr_fold(str(k.get("lehine") or k.get("taraf") or "")).strip()
        if "davali" in t or "borclu" in t:
            return "davali"
        if "hazine" in t:
            return "hazine"
        if "davaci" in t or "alacakli" in t:
            return "davaci"
        # Açıklamadan çıkarım yedeği
        ac = _tr_fold(f"{k.get('ad', '')} {k.get('aciklama', '')}")
        if "davaliya verilmesine" in ac or "davali lehine" in ac or "davali kendisini vekille" in ac:
            return "davali"
        return "davaci"

    for k in res["tum_kalemler"]:
        lh = _kalem_lehine(k)
        k["lehine"] = lh
        k["taraf"] = lh
        k["aleyhine"] = "davaci" if lh == "davali" else ("davali" if lh == "davaci" else "")

    davacilar = res.get("davacilar") or ([res["davaci"]] if isinstance(res.get("davaci"), dict) else [])
    davalilar = res.get("davalilar") or ([res["davali"]] if isinstance(res.get("davali"), dict) else [])
    davaci_v_obj = res.get("davaci_vekilleri") or []
    davali_v_obj = res.get("davali_vekilleri") or []

    uyari_kalem_yok = ""
    if muvekkil_taraf == "davali":
        filtreli = [copy.deepcopy(k) for k in res["tum_kalemler"] if k.get("lehine") == "davali"]
        res["kalemler"] = filtreli
        res["alacakli"] = davalilar[0] if davalilar else {}
        res["alacaklilar"] = davalilar
        res["borclular"] = davacilar
        res["borclu_vekilleri"] = davaci_v_obj
        res["karsi_vekil_var"] = bool(davaci_v_obj)
        res["secili_taraf"] = "davali"
        if not filtreli:
            uyari_kalem_yok = "Müvekkil lehine takip edilecek kalem bulunamadı"
    elif muvekkil_taraf == "davaci":
        filtreli = [copy.deepcopy(k) for k in res["tum_kalemler"] if k.get("lehine") != "davali" and k.get("lehine") != "hazine"]
        res["kalemler"] = filtreli
        res["alacakli"] = davacilar[0] if davacilar else {}
        res["alacaklilar"] = davacilar
        res["borclular"] = davalilar
        res["borclu_vekilleri"] = davali_v_obj
        res["karsi_vekil_var"] = bool(davali_v_obj)
        res["secili_taraf"] = "davaci"
        if not filtreli and res["tum_kalemler"]:
            uyari_kalem_yok = "Müvekkil lehine takip edilecek kalem bulunamadı"
    else:
        # Belirsiz durumda varsayılanı zorlama, kullanıcı seçsin
        res["secili_taraf"] = ""
        res["karsi_vekil_var"] = bool(davali_v_obj)

    res["muvekkil_taraf"] = muvekkil_taraf
    res["tespit_durumu"] = tespit_durumu
    res["eslesen_avukat"] = eslesen_avukat
    res["taraf_uyari"] = taraf_uyari
    res["uyari_kalem_yok"] = uyari_kalem_yok
    return res


# ==============================================================================
# 4. YEREL-ÖNCELİKLİ ÇIKARIM (İLAM & ÖDEME EMRİ)
# ==============================================================================

def _icra_dosya_norm(dairesi: str, dosya_no: str) -> Tuple[str, str]:
    d = _tr_fold(dairesi or "")
    d = re.sub(r"^\s*\d{1,2}\s*[-)]\s*", "", d)
    d = re.sub(r"\b(icra|mudurlugu|dairesi|mud\.?|dair\.?|sayili|dosyasi|esas|e\.?)\b", " ", d)
    d = re.sub(r"[^a-z0-9\s]", " ", d)
    d = re.sub(r"\s+", " ", d).strip()
    n = re.sub(r"\s+", "", str(dosya_no or "")).upper()
    m = re.search(r"(\d{4})\s*/\s*(\d+)", n)
    n_norm = f"{m.group(1)}/{m.group(2)}" if m else n
    return d, n_norm


def _metinden_taraf_satiri(metin: str, etiket_re: str) -> Tuple[str, str]:
    """(ad_unvan, tc_vkn) döndürür."""
    m = re.search(rf"(?:^|\n)\s*(?:{etiket_re})\s*[:\-]\s*([^\n]+)", metin, re.I)
    if not m:
        return "", ""
    satir = m.group(1).strip()
    tc = ""
    mtc = re.search(r"\b(\d{11})\b", satir)
    if mtc:
        tc = mtc.group(1)
    else:
        mvkn = re.search(r"(?:VKN|Vergi\s*No)\s*[:\-]?\s*(\d{10})", satir, re.I)
        if mvkn:
            tc = mvkn.group(1)
    ad = re.split(r"\s*(?:\(|T\.?\s*C\.?|TCKN|VKN|Vergi|MERS[İI]S|Adres)", satir, maxsplit=1, flags=re.I)[0].strip(" -,:;")
    return ad, tc


def _metinden_vekil_bul(metin: str, taraf_etiket_re: str) -> List[Dict[str, Any]]:
    """Taraf başlığından sonra gelen VEKİLİ satırını okur."""
    m = re.search(
        rf"(?:^|\n)\s*(?:{taraf_etiket_re})\s*[:\-].*?(?:\n\s*VEK[İI]L[İI]?\s*[:\-]\s*([^\n]+))",
        metin,
        re.I | re.S,
    )
    if not m:
        return []
    satir = m.group(1).strip()
    # Arada başka taraf başlığı varsa alma
    bolum = metin[m.start():m.end()]
    diger = "DAVALI" if "DAVAC" in taraf_etiket_re.upper() else ("DAVACI" if "DAVAL" in taraf_etiket_re.upper() else ("BORÇLU" if "ALACAK" in taraf_etiket_re.upper() else "ALACAKLI"))
    if re.search(rf"\n\s*{diger}\s*[:\-]", bolum, re.I):
        return []
    ad = re.split(r"\s*(?:\(|Baro|Sicil|UETS|Adres|T\.?\s*C\.?)", satir, maxsplit=1, flags=re.I)[0].strip(" -,:;")
    ad = re.sub(r"^(?:Av\.?|Avukat)\s+", "", ad, flags=re.I).strip()
    uets = ""
    mu = re.search(r"\b(\d{5}-\d{5}-\d{5})\b", satir)
    if mu:
        uets = mu.group(1)
    return [{"ad_soyad": ad, "baro": "", "sicil": "", "uets": uets, "adres": ""}] if ad else []


def yerel_odeme_emri_cikar(metin: str) -> Dict[str, Any]:
    """UYAP Ödeme Emri (UDF veya metinli PDF) metninden yerelde alanları çıkarır."""
    supheli: List[str] = []
    if not metin:
        return {
            "ok": False,
            "icra_dairesi": "",
            "dosya_no": "",
            "alacakli": {"ad": "", "tc_vkn": ""},
            "alacakli_vekili": "",
            "borclu": {"ad": "", "tc_vkn": ""},
            "borclu_vekili": "",
            "asil_alacak": 0.0,
            "toplam_alacak": 0.0,
            "tarih": "",
            "supheli_alanlar": ["icra_dairesi", "dosya_no", "asil_alacak"],
            "kaynak": "yerel",
        }

    # İcra Dairesi
    icra_dairesi = ""
    m_icra = re.search(
        r"([A-ZÇĞİÖŞÜa-zçğıöşü0-9.\-\s]{2,55}?\bİcra\s+(?:Müdürlüğü|Dairesi))",
        metin,
        re.I,
    )
    if m_icra:
        icra_dairesi = re.sub(r"\s+", " ", m_icra.group(1)).strip(" -,:;.\n")
        icra_dairesi = re.sub(r"^T\.?\s*C\.?\s*", "", icra_dairesi, flags=re.I).strip()
    else:
        supheli.append("icra_dairesi")

    # Dosya No (Esas No)
    dosya_no = ""
    m_dno = re.search(
        r"(?:Dosya\s*No|Esas\s*No|Takip\s*No|Dosya\s*Esas)\s*[:\-]?\s*(\d{4}\s*/\s*\d+\s*E?\.?)",
        metin,
        re.I,
    )
    if not m_dno:
        m_dno = re.search(r"\b(\d{4}\s*/\s*\d+)\s*(?:E\.|Esas|sayılı)", metin, re.I)
    if m_dno:
        dosya_no = re.sub(r"\s+", "", m_dno.group(1)).rstrip(".")
        if not dosya_no.upper().endswith("E"):
            dosya_no = dosya_no + " E."
        else:
            dosya_no = dosya_no[:-1] + " E."
    else:
        supheli.append("dosya_no")

    # Taraflar & Vekiller
    al_ad, al_tc = _metinden_taraf_satiri(metin, r"ALACAKLI(?:LAR)?")
    bo_ad, bo_tc = _metinden_taraf_satiri(metin, r"BOR[ÇC]LU(?:LAR)?")
    al_v = _metinden_vekil_bul(metin, r"ALACAKLI(?:LAR)?")
    bo_v = _metinden_vekil_bul(metin, r"BOR[ÇC]LU(?:LAR)?")

    # Asıl Alacak
    asil_alacak = 0.0
    m_asil = re.search(
        r"(?:As[ıi]l\s*Alacak|Ana\s*Para|Anapara)[^\n\d]{0,40}(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)\s*(?:TL|₺)?",
        metin,
        re.I,
    )
    if not m_asil:
        m_asil = re.search(
            r"(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?)\s*(?:TL|₺)\s*(?:As[ıi]l\s*Alacak|Anapara)",
            metin,
            re.I,
        )
    if m_asil:
        asil_alacak = _tr_tutar_coz(m_asil.group(1))
    if asil_alacak <= 0:
        supheli.append("asil_alacak")

    # Toplam Alacak
    toplam_alacak = 0.0
    m_top = re.search(
        r"(?:Toplam\s*(?:Alacak|Takip\s*Çıkışı|Tutar))[^\n\d]{0,40}(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?|\d+(?:[.,]\d{1,2})?)\s*(?:TL|₺)?",
        metin,
        re.I,
    )
    if m_top:
        toplam_alacak = _tr_tutar_coz(m_top.group(1))

    # Tarih
    tarih = ""
    m_tar = re.search(r"(?:Takip\s*Tarihi|Tarih)\s*[:\-]?\s*(\d{2}[./]\d{2}[./]\d{4})", metin, re.I)
    if m_tar:
        tarih = m_tar.group(1).replace(".", "/")

    return {
        "ok": True,
        "icra_dairesi": icra_dairesi,
        "dosya_no": dosya_no,
        "alacakli": {"ad": al_ad, "tc_vkn": al_tc},
        "alacakli_vekili": al_v[0]["ad_soyad"] if al_v else "",
        "borclu": {"ad": bo_ad, "tc_vkn": bo_tc},
        "borclu_vekili": bo_v[0]["ad_soyad"] if bo_v else "",
        "asil_alacak": _yuvarla(asil_alacak) if asil_alacak > 0 else 0.0,
        "toplam_alacak": _yuvarla(toplam_alacak) if toplam_alacak > 0 else 0.0,
        "tarih": tarih,
        "supheli_alanlar": supheli,
        "kaynak": "yerel",
    }


def yerel_ilam_cikar(metin: str) -> Dict[str, Any]:
    """İlam (UDF veya metinli PDF) metninden kurallarla taraf, vekil, hüküm sonucu,
    itirazın iptali & tazminat bilgisi ve hüküm kalemlerini yerelde çıkarır."""
    if not metin:
        return {}
    fold = _tr_fold(metin)

    # Mahkeme
    mahkeme = ""
    m_mah = re.search(r"([A-ZÇĞİÖŞÜ0-9.\-\s]{3,80}MAHKEMES[İI])", metin)
    if m_mah:
        mahkeme = re.sub(r"\s+", " ", m_mah.group(1)).strip()

    esas_no = ""
    m_e = re.search(r"ESAS\s*NO\s*[:\-]?\s*(\d{4}\s*/\s*\d+)", metin, re.I)
    if m_e:
        esas_no = re.sub(r"\s+", "", m_e.group(1))
    karar_no = ""
    m_k = re.search(r"KARAR\s*NO\s*[:\-]?\s*(\d{4}\s*/\s*\d+)", metin, re.I)
    if m_k:
        karar_no = re.sub(r"\s+", "", m_k.group(1))
    karar_tarihi = ""
    m_kt = re.search(r"KARAR\s*TAR[İI]H[İI]\s*[:\-]?\s*(\d{2}[./]\d{2}[./]\d{4})", metin, re.I)
    if m_kt:
        karar_tarihi = m_kt.group(1).replace(".", "/")
    dava_tarihi = ""
    m_dt = re.search(r"DAVA\s*TAR[İI]H[İI]\s*[:\-]?\s*(\d{2}[./]\d{2}[./]\d{4})", metin, re.I)
    if m_dt:
        dava_tarihi = m_dt.group(1).replace(".", "/")

    # Taraflar & Vekiller
    davaci_ad, davaci_tc = _metinden_taraf_satiri(metin, r"DAVACI(?:LAR)?")
    davali_ad, davali_tc = _metinden_taraf_satiri(metin, r"DAVALI(?:LAR)?")
    davaci_v = _metinden_vekil_bul(metin, r"DAVACI(?:LAR)?")
    davali_v = _metinden_vekil_bul(metin, r"DAVALI(?:LAR)?")

    def _taraf_obj(ad: str, tc: str) -> Dict[str, Any]:
        kurum = bool(re.search(r"\b(A\.?Ş\.?|LTD\.?|ŞTİ\.?|SAN\.?|TİC\.?|HOLDİNG|BANKASI|BELEDİYESİ|MÜDÜRLÜĞÜ|KURUMU)\b", ad, re.I)) or (len(tc) == 10)
        return {
            "ad": ad,
            "tip": "kurum" if kurum else "kisi",
            "tc": tc if not kurum and len(tc) == 11 else "",
            "vkn": tc if kurum and len(tc) == 10 else "",
            "adres": "",
        }

    # Hüküm sonucu
    hukum_bol = metin
    m_huk = re.search(r"H\s*Ü\s*K\s*Ü\s*M\s*[:\-]?", metin, re.I)
    if m_huk:
        hukum_bol = metin[m_huk.start():]
    h_fold = _tr_fold(hukum_bol)

    hukum_sonucu = ""
    if "kismen kabul" in h_fold or ("kabulune" in h_fold and "reddi" in h_fold):
        hukum_sonucu = "kismen_kabul"
    elif "davanin reddine" in h_fold or "itirazin iptali davasinin reddine" in h_fold or "reddi ile" in h_fold:
        hukum_sonucu = "ret"
    elif "davanin kabulune" in h_fold or "itirazin iptaline" in h_fold or "kabulune" in h_fold:
        hukum_sonucu = "tam_kabul"

    # İtirazın iptali tespiti
    itirazin_iptali_mi = bool(
        re.search(r"itirazin\s+iptali|takibin\s+devamina|icra\s+inkar\s+tazminat|kotu\s*niyet\s+tazminat", fold)
    )
    takip_icra_dairesi = ""
    takip_dosya_no = ""
    m_tak = re.search(
        r"([A-ZÇĞİÖŞÜa-zçğıöşü0-9.\-\s]{2,55}?\bİcra\s+(?:Müdürlüğü|Dairesi)(?:'?n[ıiuü]n|'nin|'nın)?)\s*(\d{4}\s*/\s*\d+)\s*(?:E\.|Esas|sayılı)",
        metin,
        re.I,
    )
    if m_tak:
        takip_icra_dairesi = re.sub(r"(?:'?n[ıiuü]n|'nin|'nın)$", "", m_tak.group(1), flags=re.I).strip(" -,:;.\n")
        takip_dosya_no = re.sub(r"\s+", "", m_tak.group(2)) + " E."

    # Tazminat bilgileri
    tazminat_orani = 20.0
    m_or = re.search(r"%\s*(\d{1,2}(?:[.,]\d+)?)\s*(?:oranında\s*)?(?:icra\s+ink[aâ]r|k[öo]t[üu]\s*niyet)\s+tazminat", hukum_bol, re.I)
    if m_or:
        tazminat_orani = _tr_tutar_coz(m_or.group(1)) or 20.0

    tazminat_turu = ""
    tazminat_lehine = ""
    tazminat_tutar = 0.0
    iptal_edilen_tutar = 0.0

    # İptal edilen / kabul edilen tutar (kısmen kabulde varsa)
    m_ipt = re.search(
        r"(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?)\s*(?:TL|₺)[^.\n]{0,80}(?:üzerinden\s*takibin\s*devam|itirazın\s*iptali|asıl\s*alacak\s*üzerinden)",
        hukum_bol,
        re.I,
    )
    if m_ipt:
        iptal_edilen_tutar = _tr_tutar_coz(m_ipt.group(1))

    # Hüküm satırlarını cümle/madde bazında incele
    kalemler: List[Dict[str, Any]] = []
    maddeler = re.split(r"\n(?=\s*(?:\d+[\-\.\)]|[a-zçğıöşü]\)|\-))|\n\n+", hukum_bol)

    for mad in maddeler:
        mf = _tr_fold(mad)
        if not mf.strip():
            continue

        # Kimin lehine?
        lehine = ""
        if re.search(r"davacidan\s+alinarak\s+davaliya\s+verilmesine|davali\s+lehine|davali\s+kendisini\s+vekille", mf):
            lehine = "davali"
        elif re.search(r"davalidan\s+alinarak\s+davaciya\s+verilmesine|davaci\s+lehine|davaci\s+kendisini\s+vekille", mf):
            lehine = "davaci"
        elif "hazineye irat" in mf:
            lehine = "hazine"

        tutarlar = [_tr_tutar_coz(x) for x in re.findall(r"(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?)\s*(?:TL|₺)", mad)]
        tutar = tutarlar[0] if tutarlar else 0.0

        # Kötü niyet tazminatı
        if "kotu" in mf and "niyet" in mf and "tazminat" in mf and "reddine" not in mf and "yer olmadigina" not in mf:
            tazminat_turu = "kotu_niyet"
            tazminat_lehine = lehine or "davali"
            if tutar > 0:
                tazminat_tutar = tutar
            continue

        # İcra inkâr tazminatı
        if "inkar" in mf and "tazminat" in mf and "reddine" not in mf and "yer olmadigina" not in mf:
            tazminat_turu = "icra_inkar"
            tazminat_lehine = lehine or "davaci"
            if tutar > 0:
                tazminat_tutar = tutar
            continue

        # Vekalet ücreti
        if "vekalet ucret" in mf and tutar > 0 and lehine in ("davaci", "davali"):
            kalemler.append({
                "kod": "7188",
                "ad": "Karşı Vekalet Ücreti" if lehine == "davali" else "Mahkeme Vekalet Ücreti",
                "tutar": tutar,
                "faiz_turu": "yasal",
                "faiz_baslangic": karar_tarihi,
                "taraf": lehine,
                "lehine": lehine,
                "aleyhine": "davaci" if lehine == "davali" else "davali",
                "aciklama": re.sub(r"\s+", " ", mad.strip())[:240],
            })
            continue

        # Yargılama gideri
        if "yargilama gider" in mf and tutar > 0 and lehine in ("davaci", "davali"):
            kalemler.append({
                "kod": "8709",
                "ad": "Yargılama Gideri",
                "tutar": tutar,
                "faiz_turu": "yasal",
                "faiz_baslangic": karar_tarihi,
                "taraf": lehine,
                "lehine": lehine,
                "aleyhine": "davaci" if lehine == "davali" else "davali",
                "aciklama": re.sub(r"\s+", " ", mad.strip())[:240],
            })
            continue

        # Asıl alacak / maddi / manevi tazminat
        if tutar > 0 and lehine in ("davaci", "davali") and not any(x in mf for x in ["harc", "vekalet", "yargilama gider"]):
            if any(x in mf for x in ["alacagin", "tazminat", "tahsiline", "verilmesine"]):
                kod = "12032" if "manevi" in mf else ("12800" if "maddi" in mf else "7172")
                ad = "Manevi Tazminat" if kod == "12032" else ("Maddi Tazminat" if kod == "12800" else "Asıl Alacak")
                kalemler.append({
                    "kod": kod,
                    "ad": ad,
                    "tutar": tutar,
                    "faiz_turu": "ticari_avans" if "avans" in mf else ("mevduat" in mf and "mevduat" or "yasal"),
                    "faiz_baslangic": dava_tarihi or karar_tarihi,
                    "taraf": lehine,
                    "lehine": lehine,
                    "aleyhine": "davaci" if lehine == "davali" else "davali",
                    "aciklama": re.sub(r"\s+", " ", mad.strip())[:240],
                })

    return {
        "mahkeme": mahkeme,
        "esas_no": esas_no,
        "karar_no": karar_no,
        "karar_tarihi": karar_tarihi,
        "dava_tarihi": dava_tarihi,
        "hukum_sonucu": hukum_sonucu,
        "davaci": _taraf_obj(davaci_ad, davaci_tc),
        "davacilar": [_taraf_obj(davaci_ad, davaci_tc)] if davaci_ad else [],
        "davali": _taraf_obj(davali_ad, davali_tc),
        "davalilar": [_taraf_obj(davali_ad, davali_tc)] if davali_ad else [],
        "davaci_vekilleri": davaci_v,
        "davali_vekilleri": davali_v,
        "itirazin_iptali_mi": itirazin_iptali_mi,
        "takip_icra_dairesi": takip_icra_dairesi,
        "takip_dosya_no": takip_dosya_no,
        "tazminat_orani": tazminat_orani,
        "tazminat_lehine": tazminat_lehine,
        "tazminat_turu": tazminat_turu,
        "tazminat_tutar": tazminat_tutar,
        "iptal_edilen_tutar": iptal_edilen_tutar,
        "kalemler": kalemler,
        "kaynak": "yerel",
        **v132_ilam_matrah_cikar(metin),
    }


# ==============================================================================
# 5. ÖDEME EMRİ OKUMA & İTİRAZIN İPTALİ %20 TAZMİNAT HESABI
# ==============================================================================

ODEME_EMRI_GEMINI_ISTEM = """Sen bir Türk icra hukuku uzmanısın. Ekteki UYAP Ödeme Emri belgesini oku ve YALNIZCA geçerli JSON döndür.
ASLA tahmin yapma; okunamayan alanları boş bırak.
{
  "icra_dairesi": "Örn: KONYA 3. İCRA MÜDÜRLÜĞÜ",
  "dosya_no": "Örn: 2025/1234 E.",
  "alacakli": {"ad": "", "tc_vkn": ""},
  "alacakli_vekili": "",
  "borclu": {"ad": "", "tc_vkn": ""},
  "borclu_vekili": "",
  "asil_alacak": 0.0,
  "toplam_alacak": 0.0,
  "tarih": "GG/AA/YYYY"
}"""


def odeme_emri_oku(
    veri: bytes,
    dosya_adi: str,
    gemini_anahtar: Optional[str] = None,
    yapay_zekasiz: bool = False,
) -> Dict[str, Any]:
    """Ödeme emrini (UDF, PDF veya fotoğraf) okur.
    - Önce yerel kural/regex ile okur.
    - yapay_zekasiz=True ise Gemini'ye ASLA ağ çağrısı yapmaz.
    - Gemini'ye metin gönderilecekse önce maskeler, dönüşte maskeyi çözer."""
    metin, is_udf, is_imzali = metin_cikar_genel(veri, dosya_adi)
    yerel = yerel_odeme_emri_cikar(metin) if metin else yerel_odeme_emri_cikar("")
    yerel["udf_mi"] = is_udf
    yerel["imzali_udf"] = is_imzali
    yerel["yapay_zekasiz"] = bool(yapay_zekasiz)
    yerel["gorsel_maskelenemez_uyari"] = False

    # Yerel okuma yeterliyse veya Yapay Zekâsız Mod açıksa Gemini'ye gitme
    eksik_kritik = not yerel.get("icra_dairesi") or not yerel.get("dosya_no") or float(yerel.get("asil_alacak") or 0) <= 0
    if yapay_zekasiz or (metin and not eksik_kritik):
        yerel["kaynak"] = "yerel_udf" if is_udf else ("yerel_pdf" if metin else "yerel_bos")
        return yerel

    if not gemini_anahtar:
        yerel["uyari"] = "Gemini API anahtarı tanımlı değil; yalnızca yerel okuma yapıldı."
        return yerel

    # Gemini çağrısı (maskeli metin; görüntü ise uyarı ver)
    try:
        import uyap_ilam_motor as IM
        parts: List[Dict[str, Any]] = [{"text": ODEME_EMRI_GEMINI_ISTEM}]
        harita: Dict[str, str] = {}
        if metin and len(metin) >= 20:
            import uyap_v130 as _V130
            maskeli, harita = _V130.maskele(metin)
            parts[0] = {"text": ODEME_EMRI_GEMINI_ISTEM + "\n\n" + _V130.ISTEM}
            parts.append({"text": "ÖDEME EMRİ METNİ (maskeli):\n" + maskeli[:20000]})
        else:
            ext = Path(dosya_adi or "").suffix.lower()
            mime = "application/pdf" if ext == ".pdf" or veri[:4] == b"%PDF" else (
                "image/png" if ext == ".png" else "image/jpeg"
            )
            parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(veri).decode("ascii")}})
            yerel["gorsel_maskelenemez_uyari"] = True

        ham, model, neden = IM.gemini_json_istek(parts, gemini_anahtar, timeout=60)
        if isinstance(ham, dict):
            import uyap_v130 as _V130
            cozulmus, cozulmeyen = _V130.coz(ham, harita) if metin and len(metin) >= 20 else maske_coz(ham, harita)
            for k in ("icra_dairesi", "dosya_no", "alacakli_vekili", "borclu_vekili", "tarih"):
                if cozulmus.get(k) and not yerel.get(k):
                    yerel[k] = cozulmus[k]
            for tk in ("alacakli", "borclu"):
                if isinstance(cozulmus.get(tk), dict):
                    if cozulmus[tk].get("ad") and not yerel[tk].get("ad"):
                        yerel[tk]["ad"] = cozulmus[tk]["ad"]
                    if cozulmus[tk].get("tc_vkn") and not yerel[tk].get("tc_vkn"):
                        yerel[tk]["tc_vkn"] = cozulmus[tk]["tc_vkn"]
            if _tr_tutar_coz(cozulmus.get("asil_alacak")) > 0 and float(yerel.get("asil_alacak") or 0) <= 0:
                yerel["asil_alacak"] = _yuvarla(_tr_tutar_coz(cozulmus["asil_alacak"]))
            if _tr_tutar_coz(cozulmus.get("toplam_alacak")) > 0 and float(yerel.get("toplam_alacak") or 0) <= 0:
                yerel["toplam_alacak"] = _yuvarla(_tr_tutar_coz(cozulmus["toplam_alacak"]))
            yerel["kaynak"] = f"gemini_maskeli ({model})" if harita else f"gemini ({model})"
            if cozulmeyen:
                yerel.setdefault("supheli_alanlar", []).extend(cozulmeyen)
                if metin and len(metin) >= 20:
                    yerel["maske_cozulmeyen"] = list(cozulmeyen)
            # Şüpheli alanları yeniden hesapla
            sup = []
            if not yerel.get("icra_dairesi"):
                sup.append("icra_dairesi")
            if not yerel.get("dosya_no"):
                sup.append("dosya_no")
            if float(yerel.get("asil_alacak") or 0) <= 0:
                sup.append("asil_alacak")
            yerel["supheli_alanlar"] = sorted(set(sup + cozulmeyen))
    except Exception as e:
        log.warning("Ödeme emri Gemini hatası: %s", type(e).__name__)
        yerel["uyari"] = f"Gemini okunamadı ({type(e).__name__}); yerel okuma kullanıldı."

    return yerel


def itirazin_iptali_tazminat_hesapla(
    ilam: Dict[str, Any],
    odeme_emri: Dict[str, Any],
    muvekkil_taraf: str = "",
) -> Dict[str, Any]:
    """İtirazın iptali ilamı + ödeme emri bilgilerini karşılaştırır ve %20 tazminat kalemini hesaplar.
    Asıl alacağı yeni takibe eklemez (çifte tahsil / tahsilde tekerrür koruması)."""
    ilam = ilam or {}
    oe = odeme_emri or {}
    taraf = muvekkil_taraf or ilam.get("muvekkil_taraf") or ""
    taz_lehine = ilam.get("tazminat_lehine") or ("davali" if ilam.get("hukum_sonucu") == "ret" else "davaci")
    taz_turu = ilam.get("tazminat_turu") or ("kotu_niyet" if taz_lehine == "davali" else "icra_inkar")
    oran = v132_sayi(ilam.get("tazminat_orani")) or 20.0

    # 1. İcra dairesi + dosya numarası eşleşme kontrolü
    ilam_d, ilam_n = _icra_dosya_norm(ilam.get("takip_icra_dairesi", ""), ilam.get("takip_dosya_no", ""))
    oe_d, oe_n = _icra_dosya_norm(oe.get("icra_dairesi", ""), oe.get("dosya_no", ""))

    dosya_no_uyusmazlik = False
    dosya_no_uyari = ""
    if not oe:
        # Ödeme emri yüklenmedi; ilamdaki matrahla doğrudan hesaplanabilir.
        pass
    elif not ilam_n or not oe_n:
        dosya_no_uyusmazlik = True
        dosya_no_uyari = (
            "İlamdaki veya ödeme emrindeki icra dosya numarası okunamadı! "
            f"(İlam: {ilam.get('takip_icra_dairesi', '—')} {ilam.get('takip_dosya_no', '—')} | "
            f"Ödeme Emri: {oe.get('icra_dairesi', '—')} {oe.get('dosya_no', '—')}). "
            "Lütfen aynı dosya olduğunu doğrulayıp onaylayın."
        )
    elif ilam_n != oe_n or (ilam_d and oe_d and ilam_d not in oe_d and oe_d not in ilam_d):
        dosya_no_uyusmazlik = True
        dosya_no_uyari = (
            "DİKKAT — DOSYA NUMARASI UYUŞMAZLIĞI! İlamdaki takip dosyası ile yüklenen ödeme emri FARKLI: "
            f"İlam: {ilam.get('takip_icra_dairesi', '')} {ilam.get('takip_dosya_no', '')} ≠ "
            f"Ödeme Emri: {oe.get('icra_dairesi', '')} {oe.get('dosya_no', '')}. "
            "Devam etmeden önce mutlaka kontrol edip açık onay verin."
        )

    # 2. Tazminat müvekkil lehine mi?
    if ilam.get("tazminat_reddedildi"):
        return {
            "ok": True, "uygulanabilir": False,
            "neden": "İlamda tazminat talebi reddedilmiştir; tazminat kalemi eklenmedi.",
            "dosya_no_uyusmazlik": dosya_no_uyusmazlik, "dosya_no_uyari": dosya_no_uyari,
            "kalem": None,
            "asil_alacak_eklenmedi_uyari": "Asıl alacak mevcut icra dosyasında takibin devamıyla tahsil edileceğinden yeni takibe eklenmez (çifte tahsil riski).",
        }
    if taraf and taz_lehine and taraf != taz_lehine:
        return {
            "ok": True,
            "uygulanabilir": False,
            "neden": f"Tazminat müvekkiliniz ({taraf}) lehine değil, karşı taraf ({taz_lehine}) lehine hükmedilmiştir.",
            "dosya_no_uyusmazlik": dosya_no_uyusmazlik,
            "dosya_no_uyari": dosya_no_uyari,
            "kalem": None,
            "asil_alacak_eklenmedi_uyari": (
                "Asıl alacak mevcut icra dosyasında takibin devamıyla tahsil edileceğinden "
                "yeni takibe eklenmez (çifte tahsil riski)."
            ),
        }

    # 3. Matrah & tutar hesabı (ilamda açık rakam varsa ilam esas, ödeme emri çapraz kontrol)
    oe_asil = v132_sayi(oe.get("asil_alacak"))
    ilam_iptal = v132_sayi(ilam.get("iptal_edilen_tutar"))
    ilam_taz = v132_sayi(ilam.get("tazminat_tutar"))
    ilam_asil = v132_sayi(ilam.get("takip_asil_alacak"))
    ilam_cikis = v132_sayi(ilam.get("takip_cikisi"))
    hukum_sonucu = ilam.get("hukum_sonucu") or ""
    matrah_kaynak = ""

    tutar_uyusmazlik = False
    tutar_uyari = ""
    supheli_alanlar: List[str] = list(oe.get("supheli_alanlar") or [])

    ilam_matrah = 0.0
    if ilam.get("tazminat_matrah_turu") == "asil_alacak" and ilam_asil:
        ilam_matrah = ilam_asil
    elif ilam.get("tazminat_matrah_turu") == "takip_cikisi" and ilam_cikis:
        ilam_matrah = ilam_cikis
    else:
        ilam_matrah = ilam_cikis or ilam_asil

    if ilam_taz > 0:
        matrah_kaynak = "ilam_acik_tazminat"
        taz_tutar = _yuvarla(ilam_taz)
        matrah = _yuvarla(ilam_iptal or ilam_matrah or oe_asil)
        karsilastirma = ilam_iptal or ilam_matrah or oe_asil
        if oe_asil > 0 and abs(taz_tutar - _yuvarla(oe_asil * oran / 100.0)) > 1.0:
            tutar_uyusmazlik = True
            tutar_uyari = (
                f"İlamdaki açık tazminat tutarı ({_tr_para_bicim(taz_tutar)} TL) esas alındı; "
                f"ödeme emrindeki asıl alacağın %{oran:g}'si ({_tr_para_bicim(oe_asil * oran / 100.0)} TL) ile farklıdır "
                "(kısmen kabul veya kısmi itiraz olabilir). Lütfen doğrulayın."
            )
    elif ilam_iptal > 0:
        matrah_kaynak = "ilam_iptal_edilen"
        matrah = _yuvarla(ilam_iptal)
        taz_tutar = _yuvarla(matrah * oran / 100.0)
        if oe_asil > 0 and abs(matrah - oe_asil) > 1.0:
            tutar_uyusmazlik = True
            tutar_uyari = (
                f"İlamda itirazın iptal edildiği tutar ({_tr_para_bicim(matrah)} TL) esas alındı; "
                f"ödeme emrindeki asıl alacak ({_tr_para_bicim(oe_asil)} TL) ile farklıdır (kısmen kabul). Lütfen doğrulayın."
            )
    elif ilam_matrah > 0:
        matrah_kaynak = "ilam_takip_cikisi" if (ilam_cikis and ilam_matrah == ilam_cikis and not (ilam.get("tazminat_matrah_turu") == "asil_alacak" and ilam_asil)) else "ilam_asil_alacak"
        matrah = _yuvarla(ilam_matrah)
        taz_tutar = _yuvarla(matrah * oran / 100.0)
    elif oe_asil > 0:
        matrah_kaynak = "odeme_emri"
        matrah = _yuvarla(oe_asil)
        taz_tutar = _yuvarla(matrah * oran / 100.0)
        if hukum_sonucu == "kismen_kabul":
            tutar_uyusmazlik = True
            tutar_uyari = (
                "Kısmen kabul kararında tazminat yalnızca itirazın iptal edildiği kısım üzerinden hesaplanmalıdır. "
                "Lütfen matrahı ilamdaki kabul edilen kısma göre doğrulayın."
            )
    else:
        matrah = 0.0
        taz_tutar = 0.0
        supheli_alanlar.append("asil_alacak")

    if oe and (ilam_asil or ilam_cikis):
        oe_toplam = v132_sayi(oe.get("toplam_alacak"))
        farklar = []
        if ilam_asil and oe_asil and abs(ilam_asil - oe_asil) > 1.0:
            farklar.append(f"İlamdaki asıl alacak ({_tr_para_bicim(ilam_asil)} TL), ödeme emrindeki asıl alacaktan ({_tr_para_bicim(oe_asil)} TL) farklıdır.")
        if ilam_cikis and oe_toplam and abs(ilam_cikis - oe_toplam) > 1.0:
            farklar.append(f"İlamdaki takip çıkışı ({_tr_para_bicim(ilam_cikis)} TL), ödeme emrindeki toplam alacaktan ({_tr_para_bicim(oe_toplam)} TL) farklıdır.")
        if ilam_cikis and not ilam_asil and not oe_toplam and oe_asil and abs(ilam_cikis-oe_asil)>1.0:
            farklar.append(f"İlamdaki takip çıkışı ({_tr_para_bicim(ilam_cikis)} TL), ödeme emrindeki asıl alacaktan ({_tr_para_bicim(oe_asil)} TL) farklıdır.")
        if farklar:
            tutar_uyusmazlik = True
            tutar_uyari = " ".join(farklar) + " İlam esas alındı. Lütfen doğrulayın."

    for k in ilam.get("itiraz_supheli_alanlar") or []:
        supheli_alanlar.append(str(k))

    if matrah_kaynak and matrah_kaynak != "odeme_emri":
        icra_ad = ilam.get("takip_icra_dairesi") or oe.get("icra_dairesi") or "İcra Müdürlüğü"
        dno_ad = ilam.get("takip_dosya_no") or oe.get("dosya_no") or "—/— E."
    else:
        icra_ad = oe.get("icra_dairesi") or ilam.get("takip_icra_dairesi") or "İcra Müdürlüğü"
        dno_ad = oe.get("dosya_no") or ilam.get("takip_dosya_no") or "—/— E."
    karar_tar = ilam.get("karar_tarihi") or ""

    if taz_turu == "kotu_niyet":
        kod = "9227"  # KodluBilgilerData.xml: kötü niyet tazminatı (ilamliIlamsiz=0)
        ad = "Kötü Niyet Tazminatı"
        aciklama = (
            f"{icra_ad} {dno_ad} sayılı dosyada itirazın iptali davasının reddine ilişkin ilam uyarınca "
            f"%{oran:g} kötü niyet tazminatı (İİK m. 67/3, matrah: {_tr_para_bicim(matrah)} TL)"
        )
    else:
        kod = "9472"  # KodluBilgilerData.xml: İnkar Tazminatı (ilamliIlamsiz=0)
        ad = "İcra İnkâr Tazminatı"
        aciklama = (
            f"{icra_ad} {dno_ad} sayılı dosyada itirazın iptali ve takibin devamına ilişkin ilam uyarınca "
            f"%{oran:g} icra inkâr tazminatı (İİK m. 67/2, matrah: {_tr_para_bicim(matrah)} TL)"
        )

    kalem = {
        "kod": kod,
        "ad": ad,
        "tutar": taz_tutar,
        "faiz_turu": "yasal",
        "faiz_baslangic": karar_tar,
        "taraf": taz_lehine,
        "lehine": taz_lehine,
        "aleyhine": "davaci" if taz_lehine == "davali" else "davali",
        "aciklama": aciklama,
    }

    return {
        "ok": True,
        "uygulanabilir": True,
        "tazminat_turu": taz_turu,
        "tazminat_lehine": taz_lehine,
        "oran": oran,
        "matrah": matrah,
        "matrah_kaynak": matrah_kaynak,
        "tazminat_tutar": taz_tutar,
        "kalem": kalem,
        "dosya_no_uyusmazlik": dosya_no_uyusmazlik,
        "dosya_no_uyari": dosya_no_uyari,
        "tutar_uyusmazlik": tutar_uyusmazlik,
        "tutar_uyari": tutar_uyari,
        "supheli_alanlar": sorted(set(supheli_alanlar)),
        "asil_alacak_eklenmedi_uyari": (
            "Asıl alacak mevcut icra dosyasında takibin devamıyla tahsil edileceğinden "
            "yeni takibe varsayılan olarak eklenmedi. Eklemek isterseniz tahsilde tekerrür riskine dikkat edin."
        ),
    }


# ==============================================================================
# 6. YEREL TAKİP ARŞİVİ (yalnızca bu bilgisayarda JSON — sunucuya gitmez)
# ==============================================================================

def _arsiv_oku(yol: Path) -> List[Dict[str, Any]]:
    try:
        if yol.is_file():
            data = json.loads(yol.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def _arsiv_yaz(yol: Path, kayitlar: List[Dict[str, Any]]) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(kayitlar[:500], ensure_ascii=False, indent=2), encoding="utf-8")


def arsiv_listele(yol: Path, sorgu: str = "") -> List[Dict[str, Any]]:
    kayitlar = _arsiv_oku(yol)
    if not sorgu or not sorgu.strip():
        return kayitlar
    q = _tr_fold(sorgu.strip())
    q_rakam = re.sub(r"\D", "", sorgu)
    sonuc = []
    for k in kayitlar:
        blob = _tr_fold(json.dumps(k, ensure_ascii=False))
        if q in blob or (q_rakam and len(q_rakam) >= 4 and q_rakam in re.sub(r"\D", "", json.dumps(k))):
            sonuc.append(k)
    return sonuc


def arsiv_ekle(yol: Path, kayit: Dict[str, Any]) -> Dict[str, Any]:
    kayitlar = _arsiv_oku(yol)
    yeni = {
        "id": str(kayit.get("id") or uuid.uuid4().hex[:12]),
        "tarih": str(kayit.get("tarih") or datetime.now().strftime("%d/%m/%Y %H:%M")),
        "takip_turu": str(kayit.get("takip_turu") or ""),
        "alacakli": kayit.get("alacakli") or {},
        "alacakli_vekili": str(kayit.get("alacakli_vekili") or ""),
        "borclular": kayit.get("borclular") or [],
        "borclu_vekili": str(kayit.get("borclu_vekili") or ""),
        "toplam_alacak": float(kayit.get("toplam_alacak") or 0.0),
        "para_birimi": str(kayit.get("para_birimi") or "TL"),
        "dayanak": str(kayit.get("dayanak") or ""),
        "icra_dairesi": str(kayit.get("icra_dairesi") or ""),
        "icra_esas_no": str(kayit.get("icra_esas_no") or ""),
        "ilama_dayali": bool(kayit.get("ilama_dayali")),
        "ihtiyati_haciz_talebi": bool(kayit.get("ihtiyati_haciz_talebi")),
        "kalemler": kayit.get("kalemler") or [],
    }
    if isinstance(kayit.get("v135_vekiller"), list):
        yeni["v135_vekiller"] = [str(x) for x in kayit["v135_vekiller"][:100]]
    if isinstance(kayit.get("v135_secim"), dict):
        vs = kayit["v135_secim"]
        yeni["v135_secim"] = {"ids": [str(x) for x in (vs.get("ids") or [])[:100]] if isinstance(vs.get("ids"), list) else [],
                              "vekilsiz": bool(vs.get("vekilsiz"))}
    kayitlar = [x for x in kayitlar if x.get("id") != yeni["id"]]
    kayitlar.insert(0, yeni)
    _arsiv_yaz(yol, kayitlar)
    return yeni


def arsiv_sil(yol: Path, kayit_id: str) -> bool:
    kayitlar = _arsiv_oku(yol)
    yeni = [x for x in kayitlar if x.get("id") != kayit_id]
    if len(yeni) == len(kayitlar):
        return False
    _arsiv_yaz(yol, yeni)
    return True


def arsiv_temizle(yol: Path) -> None:
    _arsiv_yaz(yol, [])


# ==============================================================================
# 7. İHTİYATİ HACİZ TALEP DİLEKÇESİ (Metin + Word .docx + PDF)
# ==============================================================================

def ihtiyati_haciz_dilekce_verisi(veri: Dict[str, Any]) -> Dict[str, Any]:
    """İhtiyati haciz talep dilekçesinin yapılandırılmış paragraflarını üretir."""
    sehir = str(veri.get("mahkeme_sehir") or "").strip().upper()
    no = str(veri.get("mahkeme_no") or "").strip()
    mahkeme_turu = str(veri.get("mahkeme_turu") or "Asliye Ticaret Mahkemesi").strip()
    if mahkeme_turu == "Diğer":
        mahkeme_turu = str(veri.get("mahkeme_diger") or "Görevli Mahkeme").strip()
    no_ek = f" {no}." if no else " NÖBETÇİ"
    baslik = f"{(sehir + ' ') if sehir else ''}{no_ek.strip()} {mahkeme_turu.upper()} HÂKİMLİĞİ'NE".strip()

    icra_dairesi = str(veri.get("icra_dairesi") or "").strip()
    icra_esas = str(veri.get("icra_esas_no") or "").strip()
    takip_no_metin = f"{icra_dairesi} {icra_esas}".strip()

    al = veri.get("alacakli") or {}
    al_ad = str(al.get("ad") or veri.get("alacakli_ad") or "—").strip()
    al_kimlik = str(al.get("tc") or al.get("vkn") or al.get("mersis") or al.get("tc_vkn") or "").strip()
    al_adres = str(al.get("adres") or "").strip()
    al_vekil = str(veri.get("alacakli_vekili") or "").strip()

    borclular = veri.get("borclular") or []
    if not borclular and veri.get("borclu_ad"):
        borclular = [{"ad": veri.get("borclu_ad"), "tc_vkn": veri.get("borclu_kimlik", ""), "adres": veri.get("borclu_adres", "")}]
    borclu_vekil = str(veri.get("borclu_vekili") or "").strip()

    toplam = _tr_tutar_coz(veri.get("toplam_alacak"))
    para = str(veri.get("para_birimi") or "TL").strip()
    dayanak = str(veri.get("dayanak") or veri.get("takip_turu") or "İcra takip dayanağı belge").strip()
    ilama_dayali = bool(veri.get("ilama_dayali")) or ("ilam" in _tr_fold(str(veri.get("takip_turu") or "")))
    ek_gerekce = str(veri.get("gerekce") or "").strip()

    if ilama_dayali:
        teminat_metni = (
            "Alacağımız mahkeme ilamına dayandığından, 2004 sayılı İcra ve İflas Kanunu'nun 259/2. maddesi "
            "uyarınca ihtiyati haciz kararı verilebilmesi için teminat aranmaz."
        )
    else:
        teminat_metni = (
            "Alacağımızın niteliği ve dosyaya sunulan deliller göz önünde bulundurularak İİK m. 259 uyarınca "
            "takdir edilecek en düşük oranda teminat mukabilinde (veya mahkemenizce uygun görülmesi hâlinde "
            "teminatsız olarak) ihtiyati haciz kararı verilmesini talep ederiz."
        )

    aciklamalar = [
        (
            f"1. Müvekkil alacaklı {al_ad} tarafından, karşı taraf borçlu(lar) aleyhine {takip_no_metin or '[İCRA TAKİP NUMARASI GİRİNİZ]'} "
            f"sayılı dosya ile {dayanak} uyarınca {_tr_para_bicim(toplam)} {para} tutarlı alacak için icra takibi başlatılmıştır."
        ),
        (
            "2. Borçlunun vadesi gelmiş/muaccel olan söz konusu borcu ödemekten kaçındığı, malvarlığını "
            "kaçırma veya üçüncü kişilere devretme ihtimalinin bulunduğu nazara alındığında, alacağın "
            "tahsili tehlikeye girmektedir. 2004 sayılı İİK'nın 257 ve devamı maddeleri gereğince ihtiyati "
            "haciz koşullarının oluştuğu sabittir."
        ),
        f"3. {teminat_metni}",
    ]
    if ek_gerekce:
        aciklamalar.append(f"4. Olaya Özgü Ek Açıklama: {ek_gerekce}")

    sonuc_ve_istem = (
        f"Yukarıda arz ve izah edilen nedenlerle; {takip_no_metin or '[İCRA TAKİP NUMARASI]'} sayılı takip konusu "
        f"{_tr_para_bicim(toplam)} {para} alacak ile işlemiş ve işleyecek faiz, vekâlet ücreti ve takip giderleri "
        f"toplamını karşılayacak miktarda, borçlu(lar)ın taşınır ve taşınmaz malları ile üçüncü kişilerdeki "
        f"hak ve alacakları (banka hesapları dâhil) üzerine İİK m. 257 vd. uyarınca İHTİYATİ HACİZ KONULMASINA, "
        f"yargılama giderleri ile vekâlet ücretinin karşı tarafa yükletilmesine karar verilmesini saygıyla arz ve talep ederiz."
    )

    return {
        "baslik": baslik,
        "tarih": datetime.now().strftime("%d/%m/%Y"),
        "alacakli": {"ad": al_ad, "kimlik": al_kimlik, "adres": al_adres},
        "alacakli_vekili": al_vekil,
        "borclular": borclular,
        "borclu_vekili": borclu_vekil,
        "takip_no": takip_no_metin,
        "konu": f"İİK m. 257 vd. uyarınca İhtiyati Haciz Talebimizden ibarettir. (Takip No: {takip_no_metin or '—'})",
        "aciklamalar": aciklamalar,
        "hukuki_nedenler": "2004 sayılı İİK m. 257, 258, 259, 261 ve ilgili mevzuat, HMK.",
        "deliller": f"{takip_no_metin or 'İcra takip'} dosyası, {dayanak}, banka/tapu/trafik kayıtları ve her türlü yasal delil.",
        "sonuc_ve_istem": sonuc_ve_istem,
        "iik_261_notu": (
            "HATIRLATMA (İİK m. 261): İhtiyati haciz kararının verildiği tarihten itibaren 10 gün içinde "
            "kararı veren mahkemenin yargı çevresindeki icra dairesinden kararın infazı istenmelidir; aksi hâlde "
            "ihtiyati haciz kararı kendiliğinden kalkar. Dilekçedeki gerekçe bölümünü olaya özgü olarak kontrol ediniz."
        ),
    }


def ihtiyati_haciz_docx(veri: Dict[str, Any]) -> bytes:
    """İhtiyati Haciz Talep Dilekçesi Word (.docx) üretir; taraf ve vekil isimleri kalın ve büyük puntoludur."""
    d = ihtiyati_haciz_dilekce_verisi(veri)
    try:
        from docx import Document
    except ImportError:
        return _minimal_ooxml_docx(d)
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    p_bas = doc.add_paragraph()
    p_bas.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_bas = p_bas.add_run(d["baslik"])
    r_bas.bold = True
    r_bas.font.size = Pt(13)

    p_tar = doc.add_paragraph()
    p_tar.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_tar.add_run(d["tarih"])

    def _taraf_satiri(etiket: str, isim: str, detay: str = "") -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        r0 = p.add_run(f"{etiket}: ")
        r0.bold = True
        r0.font.size = Pt(11)
        r1 = p.add_run(isim or "—")
        r1.bold = True
        r1.font.size = Pt(13)
        r1.font.color.rgb = RGBColor(15, 42, 82)
        if detay:
            r2 = p.add_run(f"  ({detay})")
            r2.font.size = Pt(10.5)

    al_det = " · ".join(x for x in [d["alacakli"]["kimlik"], d["alacakli"]["adres"]] if x)
    _taraf_satiri("İHTİYATİ HACİZ TALEP EDEN (ALACAKLI)", d["alacakli"]["ad"], al_det)
    if d["alacakli_vekili"]:
        _taraf_satiri("VEKİLİ", f"Av. {d['alacakli_vekili']}")

    for i, b in enumerate(d["borclular"] or [{"ad": "—"}], 1):
        etiket = "KARŞI TARAF (BORÇLU)" if len(d["borclular"]) <= 1 else f"KARŞI TARAF (BORÇLU {i})"
        b_kim = b.get("tc") or b.get("vkn") or b.get("mersis") or b.get("tc_vkn") or ""
        b_det = " · ".join(x for x in [b_kim, b.get("adres", "")] if x)
        _taraf_satiri(etiket, str(b.get("ad") or "—"), b_det)
    if d["borclu_vekili"]:
        _taraf_satiri("BORÇLU VEKİLİ", f"Av. {d['borclu_vekili']}")

    p_konu = doc.add_paragraph()
    rk = p_konu.add_run("KONU: ")
    rk.bold = True
    p_konu.add_run(d["konu"])

    p_ah = doc.add_paragraph()
    rah = p_ah.add_run("AÇIKLAMALAR:")
    rah.bold = True
    for par in d["aciklamalar"]:
        doc.add_paragraph(par)

    p_hn = doc.add_paragraph()
    rhn = p_hn.add_run("HUKUKİ NEDENLER: ")
    rhn.bold = True
    p_hn.add_run(d["hukuki_nedenler"])

    p_dl = doc.add_paragraph()
    rdl = p_dl.add_run("DELİLLER: ")
    rdl.bold = True
    p_dl.add_run(d["deliller"])

    p_sn = doc.add_paragraph()
    rsn = p_sn.add_run("SONUÇ VE İSTEM: ")
    rsn.bold = True
    p_sn.add_run(d["sonuc_ve_istem"])

    p_imz = doc.add_paragraph()
    p_imz.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r_imz1 = p_imz.add_run("Alacaklı Vekili\n")
    r_imz1.bold = True
    r_imz2 = p_imz.add_run(f"Av. {d['alacakli_vekili']}" if d["alacakli_vekili"] else d["alacakli"]["ad"])
    r_imz2.bold = True
    r_imz2.font.size = Pt(12)

    p_not = doc.add_paragraph()
    r_not = p_not.add_run(d["iik_261_notu"])
    r_not.italic = True
    r_not.font.size = Pt(9.5)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def ihtiyati_haciz_pdf(veri: Dict[str, Any]) -> bytes:
    """İhtiyati Haciz Talep Dilekçesi PDF üretir (Türkçe karakter destekli, taraf/vekil isimleri kalın ve büyük)."""
    d = ihtiyati_haciz_dilekce_verisi(veri)
    try:
        from reportlab.lib.pagesizes import A4
    except ImportError:
        import uyap_web as _UW
        return _UW.takip_talebi_pdf_uret(_dilekce_html(d))
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from xml.sax.saxutils import escape

    font_reg = "Helvetica"
    font_bold = "Helvetica-Bold"
    adaylar = [
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
        (os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts", "arial.ttf"),
         os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts", "arialbd.ttf")),
    ]
    for reg_p, bold_p in adaylar:
        if os.path.isfile(reg_p):
            try:
                if "UyapTR" not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont("UyapTR", reg_p))
                font_reg = "UyapTR"
                if os.path.isfile(bold_p):
                    if "UyapTR-Bold" not in pdfmetrics.getRegisteredFontNames():
                        pdfmetrics.registerFont(TTFont("UyapTR-Bold", bold_p))
                    font_bold = "UyapTR-Bold"
                else:
                    font_bold = font_reg
                break
            except Exception:
                pass

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)
    st = getSampleStyleSheet()
    s_bas = ParagraphStyle("Bas", parent=st["Normal"], fontName=font_bold, fontSize=13, leading=17, alignment=1, spaceAfter=10)
    s_sag = ParagraphStyle("Sag", parent=st["Normal"], fontName=font_reg, fontSize=10.5, leading=14, alignment=2, spaceAfter=8)
    s_norm = ParagraphStyle("Norm", parent=st["Normal"], fontName=font_reg, fontSize=10.5, leading=15, spaceAfter=6)
    s_taraf = ParagraphStyle("Taraf", parent=st["Normal"], fontName=font_reg, fontSize=11, leading=16, spaceAfter=4)
    s_not = ParagraphStyle("Not", parent=st["Normal"], fontName=font_reg, fontSize=8.5, leading=12, textColor=colors.HexColor("#555555"), spaceBefore=10)

    story = [
        Paragraph(escape(d["baslik"]), s_bas),
        Paragraph(escape(d["tarih"]), s_sag),
    ]

    def _p_taraf(etiket: str, isim: str, detay: str = "") -> Paragraph:
        det_html = f" ({escape(detay)})" if detay else ""
        return Paragraph(
            f'<font name="{font_bold}">{escape(etiket)}:</font> '
            f'<font name="{font_bold}" size="13" color="#0f2a52">{escape(isim or "—")}</font>{det_html}',
            s_taraf,
        )

    al_det = " · ".join(x for x in [d["alacakli"]["kimlik"], d["alacakli"]["adres"]] if x)
    story.append(_p_taraf("İHTİYATİ HACİZ TALEP EDEN (ALACAKLI)", d["alacakli"]["ad"], al_det))
    if d["alacakli_vekili"]:
        story.append(_p_taraf("VEKİLİ", f"Av. {d['alacakli_vekili']}"))
    for i, b in enumerate(d["borclular"] or [{"ad": "—"}], 1):
        etiket = "KARŞI TARAF (BORÇLU)" if len(d["borclular"]) <= 1 else f"KARŞI TARAF (BORÇLU {i})"
        b_kim = b.get("tc") or b.get("vkn") or b.get("mersis") or b.get("tc_vkn") or ""
        b_det = " · ".join(x for x in [b_kim, b.get("adres", "")] if x)
        story.append(_p_taraf(etiket, str(b.get("ad") or "—"), b_det))
    if d["borclu_vekili"]:
        story.append(_p_taraf("BORÇLU VEKİLİ", f"Av. {d['borclu_vekili']}"))

    story.append(Spacer(1, 6))
    story.append(Paragraph(f'<font name="{font_bold}">KONU:</font> {escape(d["konu"])}', s_norm))
    story.append(Paragraph(f'<font name="{font_bold}">AÇIKLAMALAR:</font>', s_norm))
    for par in d["aciklamalar"]:
        story.append(Paragraph(escape(par), s_norm))
    story.append(Paragraph(f'<font name="{font_bold}">HUKUKİ NEDENLER:</font> {escape(d["hukuki_nedenler"])}', s_norm))
    story.append(Paragraph(f'<font name="{font_bold}">DELİLLER:</font> {escape(d["deliller"])}', s_norm))
    story.append(Paragraph(f'<font name="{font_bold}">SONUÇ VE İSTEM:</font> {escape(d["sonuc_ve_istem"])}', s_norm))
    story.append(Spacer(1, 10))
    imza_isim = f"Av. {d['alacakli_vekili']}" if d["alacakli_vekili"] else d["alacakli"]["ad"]
    story.append(Paragraph(
        f'<font name="{font_bold}">Alacaklı Vekili</font><br/>'
        f'<font name="{font_bold}" size="12" color="#0f2a52">{escape(imza_isim)}</font>',
        s_sag,
    ))
    story.append(Paragraph(escape(d["iik_261_notu"]), s_not))

    doc.build(story)
    return buf.getvalue()


def _minimal_ooxml_docx(d: Dict[str, Any]) -> bytes:
    """python-docx olmayan ortamda (Windows tek-dosya .exe) saf Python ile geçerli .docx üretir."""
    from xml.sax.saxutils import escape as xe

    def _p(runs, align=""):
        ppr = f'<w:pPr><w:jc w:val="{align}"/></w:pPr>' if align else ""
        rxml = ""
        for txt, bold, sz, color in runs:
            rpr = "<w:rPr>"
            if bold:
                rpr += "<w:b/>"
            if sz:
                rpr += f'<w:sz w:val="{int(sz * 2)}"/>'
            if color:
                rpr += f'<w:color w:val="{color}"/>'
            rpr += "</w:rPr>"
            rxml += f'<w:r>{rpr}<w:t xml:space="preserve">{xe(str(txt))}</w:t></w:r>'
        return f"<w:p>{ppr}{rxml}</w:p>"

    body = [
        _p([(d["baslik"], True, 13, "0F2A52")], "center"),
        _p([(d["tarih"], False, 10.5, "")], "right"),
    ]
    al_det = " · ".join(x for x in [d["alacakli"]["kimlik"], d["alacakli"]["adres"]] if x)
    body.append(_p([
        ("İHTİYATİ HACİZ TALEP EDEN (ALACAKLI): ", True, 11, ""),
        (d["alacakli"]["ad"], True, 13, "0F2A52"),
        (f"  ({al_det})" if al_det else "", False, 10.5, ""),
    ]))
    if d["alacakli_vekili"]:
        body.append(_p([("VEKİLİ: ", True, 11, ""), (f"Av. {d['alacakli_vekili']}", True, 13, "0F2A52")]))
    for i, b in enumerate(d["borclular"] or [{"ad": "—"}], 1):
        et = "KARŞI TARAF (BORÇLU)" if len(d["borclular"]) <= 1 else f"KARŞI TARAF (BORÇLU {i})"
        bk = b.get("tc") or b.get("vkn") or b.get("mersis") or b.get("tc_vkn") or ""
        bd = " · ".join(x for x in [bk, b.get("adres", "")] if x)
        body.append(_p([(f"{et}: ", True, 11, ""), (str(b.get("ad") or "—"), True, 13, "0F2A52"), (f"  ({bd})" if bd else "", False, 10.5, "")]))
    if d["borclu_vekili"]:
        body.append(_p([("BORÇLU VEKİLİ: ", True, 11, ""), (f"Av. {d['borclu_vekili']}", True, 13, "0F2A52")]))
    body.append(_p([("KONU: ", True, 11, ""), (d["konu"], False, 11, "")]))
    body.append(_p([("AÇIKLAMALAR:", True, 11, "")]))
    for par in d["aciklamalar"]:
        body.append(_p([(par, False, 11, "")]))
    body.append(_p([("HUKUKİ NEDENLER: ", True, 11, ""), (d["hukuki_nedenler"], False, 11, "")]))
    body.append(_p([("DELİLLER: ", True, 11, ""), (d["deliller"], False, 11, "")]))
    body.append(_p([("SONUÇ VE İSTEM: ", True, 11, ""), (d["sonuc_ve_istem"], False, 11, "")]))
    imz = f"Av. {d['alacakli_vekili']}" if d["alacakli_vekili"] else d["alacakli"]["ad"]
    body.append(_p([("Alacaklı Vekili", True, 11, "")], "right"))
    body.append(_p([(imz, True, 12, "0F2A52")], "right"))
    body.append(_p([(d["iik_261_notu"], False, 9.5, "555555")]))

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:body>' + "".join(body) + '<w:sectPr/></w:body></w:document>'
    )
    ct_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '</Types>'
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct_xml)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("word/document.xml", doc_xml)
    return buf.getvalue()


def _dilekce_html(d: Dict[str, Any]) -> str:
    from html import escape as he
    sat = [f'<h2 style="text-align:center;color:#0f2a52">{he(d["baslik"])}</h2>',
           f'<p style="text-align:right">{he(d["tarih"])}</p>']
    al_det = " · ".join(x for x in [d["alacakli"]["kimlik"], d["alacakli"]["adres"]] if x)
    sat.append(f'<p><b>İHTİYATİ HACİZ TALEP EDEN (ALACAKLI):</b> <b style="font-size:13pt;color:#0f2a52">{he(d["alacakli"]["ad"])}</b>' + (f' ({he(al_det)})' if al_det else '') + '</p>')
    if d["alacakli_vekili"]:
        sat.append(f'<p><b>VEKİLİ:</b> <b style="font-size:13pt;color:#0f2a52">Av. {he(d["alacakli_vekili"])}</b></p>')
    for i, b in enumerate(d["borclular"] or [{"ad": "—"}], 1):
        et = "KARŞI TARAF (BORÇLU)" if len(d["borclular"]) <= 1 else f"KARŞI TARAF (BORÇLU {i})"
        bk = b.get("tc") or b.get("vkn") or b.get("mersis") or b.get("tc_vkn") or ""
        bd = " · ".join(x for x in [bk, b.get("adres", "")] if x)
        sat.append(f'<p><b>{he(et)}:</b> <b style="font-size:13pt;color:#0f2a52">{he(str(b.get("ad") or "—"))}</b>' + (f' ({he(bd)})' if bd else '') + '</p>')
    if d["borclu_vekili"]:
        sat.append(f'<p><b>BORÇLU VEKİLİ:</b> <b style="font-size:13pt;color:#0f2a52">Av. {he(d["borclu_vekili"])}</b></p>')
    sat.append(f'<p><b>KONU:</b> {he(d["konu"])}</p>')
    sat.append('<p><b>AÇIKLAMALAR:</b></p>')
    for par in d["aciklamalar"]:
        sat.append(f'<p>{he(par)}</p>')
    sat.append(f'<p><b>HUKUKİ NEDENLER:</b> {he(d["hukuki_nedenler"])}</p>')
    sat.append(f'<p><b>DELİLLER:</b> {he(d["deliller"])}</p>')
    sat.append(f'<p><b>SONUÇ VE İSTEM:</b> {he(d["sonuc_ve_istem"])}</p>')
    imz = f"Av. {d['alacakli_vekili']}" if d["alacakli_vekili"] else d["alacakli"]["ad"]
    sat.append(f'<p style="text-align:right"><b>Alacaklı Vekili</b><br/><b style="font-size:12pt;color:#0f2a52">{he(imz)}</b></p>')
    sat.append(f'<p style="font-size:9pt;color:#555"><i>{he(d["iik_261_notu"])}</i></p>')
    return "\n".join(sat)


# ==============================================================================
# v1.32.0 — İtirazın iptali ilamının tamamından tazminat matrahı çıkarımı
# ==============================================================================
V132_ISTEM = """İTİRAZIN İPTALİ / TAKİBİN DEVAMI (v1.32.0): Böyle bir dava ise ilamın tüm sayfalarını; başlık, dava dilekçesi özeti, savunma, gerekçe ve hüküm dahil baştan sona okuyun. UDF, PDF ve fotoğraf için aynı kurallar geçerlidir.
- "itirazin_iptali_mi": true yazın.
- "takip_asil_alacak": İlamda yazılı, davaya konu icra dosyasındaki ASIL ALACAK (TL).
- "takip_cikisi": İlamda yazılı takip çıkışı / icra takibinin toplam tutarı (TL).
- "iptal_edilen_tutar": Hükümde itirazın iptal edildiği / kabul edilen ve tazminata esas alınan tutar (TL). Kötü niyet tazminatında mahkemenin tazminata esas aldığı belirli tutarı da buraya yazın. Dava dilekçesindeki talep ile hükümdeki kabulü karıştırmayın.
- "tazminat_orani": Hükümdeki tazminat oranı (ör. 20); yazmıyorsa 20.
- "tazminat_tutar": YALNIZCA hükümde icra inkâr veya kötü niyet tazminatının kendisi için açıkça yazılmış TL tutarı. Tazminat matrahını, asıl alacağı, vekalet ücretini veya başka bir tazminatı buraya yazmayın; açık tutar yoksa 0 yazın, kendiniz hesaplamayın.
- "tazminat_matrah_turu": Hüküm tazminatı açıkça asıl alacak üzerinden veriyorsa "asil_alacak", takip çıkışı üzerinden veriyorsa "takip_cikisi", aksi halde boş.
- "tazminat_reddedildi": Mahkeme tazminat talebini reddetmiş ve hiçbir tarafa icra inkâr / kötü niyet tazminatı vermemişse true.
- "takip_icra_dairesi" ve "takip_dosya_no": Mahkeme esas numarası değil, davaya konu icra dosyasının icra dairesi ve dosya numarası.
- Hükümde taraflar lehine verilen tüm vekalet ücretlerini, yargılama giderlerini ve diğer tazminatları, her birini doğru "taraf" ("davaci"|"davali") ile "kalemler" listesine ekleyin. Davacının da davalının da lehine kalemlerini çıkarın.
- Asıl alacağı / takip tutarını "kalemler" listesine EKLEMEYİN; mevcut icra dosyasında devam ettiği için tahsilde tekerrür olur.
- İlamda matrah veya açık tazminat varsa ödeme emri istenmesini önermeyin; hesaplamayı uygulama yapacaktır.
- İlamda bulunmayan tutarları 0 bırakın; tahmin etmeyin. Okunamayan veya tereddütlü her tutarı "okunamayan_alanlar" listesine "Okunamadı / Doğrula: ..." olarak yazın.
- Köşeli parantezli maskeleme belirteçlerini ([DAVACI_1], [DAVALI_1], [AVUKAT_1], [TC_1] vb.) aynen koruyun; tutar alanlarına belirteç yazmayın.
"""

V132_SAYISAL = ("takip_asil_alacak", "takip_cikisi", "iptal_edilen_tutar", "tazminat_tutar")
V132_ETIKET = {
    "takip_asil_alacak": "İlamdaki asıl alacak",
    "takip_cikisi": "İlamdaki takip çıkışı",
    "iptal_edilen_tutar": "İtirazın iptal edildiği tutar",
    "tazminat_tutar": "Açık tazminat tutarı",
    "tazminat_orani": "Tazminat oranı",
}

def _f132(s: Any) -> str:
    return _tr_fold(str(s or "")).replace("â", "a").replace("î", "i").replace("û", "u")

def v132_sayi(v: Any) -> float:
    if v is None or isinstance(v, bool):
        return 0.0
    if isinstance(v, (int, float)):
        return max(0.0, float(v))
    t = str(v).strip()
    if not t or re.search(r"\[[A-Z_]+(?:_\d+)?\]|\?", t):
        return 0.0
    return max(0.0, _tr_tutar_coz(t))

def v132_sayi_supheli(v: Any) -> bool:
    if v is None or isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        return v < 0
    t = str(v).strip()
    if not t:
        return False
    return not bool(re.fullmatch(r"[\d.,\s%]+(?:TL|tl|₺)?", t))

_P132 = {
    "para": r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?|\d+\.\d{1,2})\s*(?:tl\b|₺|turk lirasi)",
    "asil": r"(?:asil\s+alac\w*|asil\s+borc\w*|ana\s*para\w*)",
    "cikis": r"(?:takip\s+cikis\w*|takibin\s+cikis\w*|toplam\s+takip\w*|takip\s+toplam\w*|toplam\s+alac\w*|takip\s+tutar\w*|takip\s+miktar\w*|takibe\s+konu\s+toplam\w*)",
    "iptal": r"(?:iptal\s+edilen(?:\s+(?:kis\w*|tutar\w*|miktar\w*|alac\w*))?|kabul\s+edilen(?:\s+(?:kis\w*|tutar\w*|miktar\w*|alac\w*))?)",
    "taz": r"(?:inkar|kotu\s*niyet)\w*\s+tazminat\w*",
    "oran": r"(?:%|\byuzde\s*)\s*(\d{1,2}(?:[.,]\d+)?)",
    "suphe": r"(?:[\d.,]*[?…]+[\d.,?…]*|\b[x*]{2,}\b|\[\s*okunamadi\s*\])\s*(?:tl\b|₺)",
}

def _bolumler132(metin: str) -> List[str]:
    t = str(metin or "").replace("\r", "")
    t = re.sub(r"(?<=[,;:])[ \t]+(?=\d{1,2}\s*[-)]\s)", "\n", t)
    bloklar: List[str] = []
    for line in t.split("\n"):
        line = line.strip()
        if not line:
            continue
        yeni = bool(re.match(r"^(?:\d{1,2}\s*[-)]\s|\d{1,2}\.\s+[A-ZÇĞİÖŞÜ(]|[a-zçğıöşü]\)\s|[-•]\s)", line))
        baslik = bool(re.match(r"^[A-ZÇĞİÖŞÜ ]{2,30}\s*:", line)) or bool(re.fullmatch(r"[Hh]\s*[Üü]\s*[Kk]\s*[Üü]\s*[Mm]", line))
        if bloklar and not yeni and not baslik and not re.search(r"[,;:.!?]$", bloklar[-1]):
            bloklar[-1] += " " + line
        else:
            bloklar.append(line)

    sonuc: List[str] = []
    for b in bloklar:
        parca = re.split(r"(?<=[.!?;])\s+(?=[A-ZÇĞİÖŞÜ\[])", b)
        birlesik: List[str] = []
        for p in parca:
            if birlesik and re.search(r"(?:\b\d+\.|\b[A-ZÇĞİÖŞÜ]\.|\b(?:Ltd|Şti|Sti|Av|Md|Ltd)\.)$", birlesik[-1], re.I):
                birlesik[-1] += " " + p
            else:
                birlesik.append(p)
        for p in birlesik:
            alt = re.split(r"(?<=,)\s+", p)
            mevcut = ""
            for a in alt:
                mevcut = (mevcut + " " + a).strip() if mevcut else a
                fm = _f132(mevcut)
                if re.search(r"(?:iptaline|devamina|verilmesine|reddine|tahsiline|odenmesine|alinmasina|kabulune|edildi|edildi,)\s*,$", fm):
                    sonuc.append(mevcut)
                    mevcut = ""
            if mevcut:
                sonuc.append(mevcut)
    return sonuc

def v132_ilam_matrah_cikar(metin: str) -> Dict[str, Any]:
    """Yerel metnin tamamını tarar; yalnızca itirazın iptali / takibin devamı ilamlarında çalışır."""
    if not metin:
        return {}
    f = _f132(metin)
    if not re.search(r"itirazin\s+iptali|itirazin.{0,60}iptaline|takibin\s+devamina|icra\s+inkar\s+tazminat|kotu\s*niyet\s+tazminat", f, re.S):
        return {}

    bolumler = _bolumler132(metin)
    hukum_idx = -1
    for i, b in enumerate(bolumler):
        if re.match(r"^h\s*u\s*k\s*u\s*m\b", _f132(b)) and len(b) < 40:
            hukum_idx = i
    if hukum_idx < 0:
        for i, b in enumerate(bolumler):
            if re.search(r"\bh\s*u\s*k\s*u\s*m\s*:", _f132(b)):
                hukum_idx = i

    hukum = "\n".join(bolumler[hukum_idx:] if hukum_idx >= 0 else bolumler)
    hf = _f132(hukum)
    kismi = bool(re.search(r"kismen\s+kabul|davanin\s+kismen", hf))
    ret = bool(re.search(r"davasinin\s+reddine|davanin\s+reddine", hf)) and not kismi and not re.search(r"davanin\s+kabulune|kabulune", hf)

    aday: Dict[str, List[Tuple[int, float]]] = {k: [] for k in V132_SAYISAL}
    supheli: List[str] = []
    oran = 0.0
    taz_turu = ""
    taz_lehine = ""
    red_taz = False
    matrah_turu = ""
    diger: List[Dict[str, Any]] = []

    def ekle(k: str, v: float, oncelik: int) -> None:
        if v > 0:
            aday[k].append((oncelik, v))

    def ad_etiketi(x: str) -> str:
        if re.match(_P132["iptal"], x):
            return "iptal_edilen_tutar"
        if re.match(_P132["cikis"], x):
            return "takip_cikisi"
        if re.match(_P132["asil"], x):
            return "takip_asil_alacak"
        return ""

    for i, b in enumerate(bolumler):
        c = _f132(b)
        hukumde = hukum_idx < 0 or i >= hukum_idx
        paralar = list(re.finditer(_P132["para"], c))

        if re.search(_P132["suphe"], c) and re.search(r"alac|takip|tazminat|itiraz|kabul edilen", c):
            if re.search(_P132["taz"], c):
                sk = "tazminat_tutar"
            elif re.search(_P132["cikis"], c):
                sk = "takip_cikisi"
            elif hukumde and re.search(r"iptal|devamina|kabul edilen", c):
                sk = "iptal_edilen_tutar"
            else:
                sk = "takip_asil_alacak"
            supheli.append(sk)
        if re.search(r"(?:asil\s+alac\w*|takip\s+cikis\w*|tazminat\w*)\s*[:=]?\s*\[[A-Z_]+_\d+\]\s*(?:tl|$)", b, re.I):
            if re.search(r"\[\s*(?:TUTAR|TL)_", b, re.I):
                supheli.append("takip_asil_alacak")

        lehine = ""
        if re.search(r"davacidan\s+alinarak\s+davaliya|davali\s+lehine|davalidan\s+tahsil.*davaliya|davaliya\s+(?:verilmesine|odenmesine|odeme)", c):
            lehine = "davali"
        elif re.search(r"davalidan\s+alinarak\s+davaciya|davaci\s+lehine|davaciya\s+(?:verilmesine|odenmesine|odeme)", c):
            lehine = "davaci"

        taz = bool(re.search(_P132["taz"], c))
        if taz and hukumde:
            reddedildi = bool(re.search(
                r"tazminat\w*.{0,70}(?:reddine|reddedilmesine|yer olmadigina|yer olmadigi)|"
                r"(?:inkar|kotu\s*niyet).{0,100}(?:reddine)", c))
            if reddedildi:
                red_taz = True
                continue
            tur = "kotu_niyet" if re.search(r"kotu\s*niyet", c) else "icra_inkar"
            # Talebin anlatıldığı hüküm içermeyen giriş cümlelerini atla.
            if hukum_idx < 0 and re.search(r"talep et|istemis|dava dilekces", c) and not re.search(r"verilmesine|tahsiline|odenmesine|hukmedilmesine", c):
                continue
            if taz_turu and taz_turu != tur:
                # Kısmen kabulde iki tazminat varsa ilk hükmü esas al; diğerini ayrı kalem olarak koru.
                pass
            ilk = not taz_turu
            if ilk:
                taz_turu = tur
                taz_lehine = lehine or ("davali" if tur == "kotu_niyet" else "davaci")
            mr = re.search(_P132["oran"], c)
            oran_c = float(mr.group(1).replace(",", ".")) if mr else 0.0
            if ilk and oran_c:
                oran = oran_c
            if ilk:
                if re.search(_P132["cikis"], c):
                    matrah_turu = "takip_cikisi"
                elif re.search(_P132["asil"], c):
                    matrah_turu = "asil_alacak"
            ikinci_acik = 0.0
            for j, m in enumerate(paralar):
                v = _tr_tutar_coz(m.group(1))
                before = c[paralar[j-1].end() if j else 0:m.start()]
                after = c[m.end():paralar[j+1].start() if j+1 < len(paralar) else len(c)]
                ek_sonra = re.sub(r"^\s*['’][a-z]+", "", after).strip()
                et = ad_etiketi(ek_sonra)
                acik_sonra = bool(re.match(r"(?:(?:tutarinda|miktarinda|bedelli)\s+)?(?:icra\s*)?(?:inkar|kotu\s*niyet|tazminat)", ek_sonra))
                acik_once = bool(re.search(r"tazminat\w*\s*(?:olarak|:|=|tutari|miktari)?\s*[:=]?\s*$", before)) or bool(
                    re.search(r"(?:%|yuzde).{0,45}(?:olan|karsiligi|tekabul eden|esdegeri)\s*$", before))
                if acik_sonra or acik_once:
                    tip = "tazminat_tutar"
                elif re.search(_P132["oran"], after):
                    tip = "matrah"
                elif et or re.match(r"(?:uzerinden|uzerine|kismi|kisim|tutari|tutar|miktar|alacag|yonunden)", ek_sonra):
                    tip = "matrah"
                elif not oran_c:
                    tip = "tazminat_tutar"
                elif re.search(r"(?:%|yuzde).{0,45}(?:hesaplanan|hesaplanacak)\s*$", before):
                    tip = "tazminat_tutar"
                else:
                    tip = "matrah"
                if not ilk:
                    if tip == "tazminat_tutar":
                        ikinci_acik = v
                    continue
                if tip == "tazminat_tutar":
                    ekle("tazminat_tutar", v, 100)
                else:
                    if et in ("takip_asil_alacak", "takip_cikisi"):
                        if kismi and tur == "icra_inkar":
                            ekle("iptal_edilen_tutar", v, 95)
                        else:
                            ekle(et, v, 90)
                    else:
                        ekle("iptal_edilen_tutar", v, 95)
            if not ilk and ikinci_acik:
                kod2 = "9227" if tur == "kotu_niyet" else "9472"
                lh2 = lehine or ("davali" if tur == "kotu_niyet" else "davaci")
                diger.append({"tur_kodu": kod2, "ad": "Kötü Niyet Tazminatı" if tur == "kotu_niyet" else "İcra İnkâr Tazminatı",
                              "tutar": ikinci_acik, "taraf": lh2, "aciklama": b[:240]})
            elif not ilk and oran_c:
                ek_matrah = 0.0
                for j, m in enumerate(paralar):
                    ek_matrah = _tr_tutar_coz(m.group(1))
                    break
                if ek_matrah:
                    kod2 = "9227" if tur == "kotu_niyet" else "9472"
                    lh2 = lehine or ("davali" if tur == "kotu_niyet" else "davaci")
                    diger.append({"tur_kodu": kod2, "ad": "Kötü Niyet Tazminatı" if tur == "kotu_niyet" else "İcra İnkâr Tazminatı",
                                  "tutar": _yuvarla(ek_matrah * oran_c / 100.0), "taraf": lh2, "aciklama": b[:240]})
            continue

        for j, m in enumerate(paralar):
            v = _tr_tutar_coz(m.group(1))
            before = c[paralar[j-1].end() if j else 0:m.start()]
            after = c[m.end():paralar[j+1].start() if j+1 < len(paralar) else len(c)]
            ek_sonra = re.sub(r"^\s*['’][a-z]+", "", after).strip()
            et = ad_etiketi(ek_sonra)
            if not et:
                et_ek = re.match(r"(?:lik|luk|nin|nun|in|un)\s+(.+)", ek_sonra)
                if et_ek:
                    et = ad_etiketi(et_ek.group(1))
            if not et:
                pm = re.search("(" + "|".join([_P132["iptal"], _P132["cikis"], _P132["asil"]]) +
                               r")(?:\s+(?:tutari|miktari|bedeli|toplami|olan|ise|olarak|de|da|toplam))*\s*[:=\-]?\s*\(?\s*(?:toplam\s*)?$", before)
                if pm:
                    et = ad_etiketi(pm.group(1))
            if re.match(r"(?:islemis\s+)?(?:faiz|vekalet|yargilama|harc|masraf|manevi|maddi)", ek_sonra):
                continue
            if re.search(r"(?:islemis\s+)?(?:faiz|veka\w*\s+ucreti|yargilama\s+gider\w*|harc\w*)\s*[:=]?\s*$", before):
                continue

            if hukumde and re.search(r"reddine|reddedilen", c) and not re.search(r"iptaline|devamina", c):
                if et in ("takip_asil_alacak", "takip_cikisi") and not re.search(r"reddedilen|fazlaya", c):
                    ekle(et, v, 40)
                continue

            if hukumde and not ret and re.search(r"iptaline|devamina|kabulune|kabul\s+edilen", c):
                if et in ("takip_asil_alacak", "takip_cikisi") and not kismi:
                    ekle(et, v, 70)
                elif et == "takip_cikisi" and re.search(r"toplam\s+takip", c) and not re.search(r"iptaline|devamina", c):
                    ekle(et, v, 60)
                else:
                    ekle("iptal_edilen_tutar", v, 90 if et == "iptal_edilen_tutar" or kismi else 80)
                continue

            if et:
                if et == "iptal_edilen_tutar" and not hukumde:
                    continue
                ekle(et, v, 60 if not hukumde else 50)
                continue

            if not hukumde or hukum_idx < 0:
                if re.search(r"icra\s+takib|takip\s+basla|takibe\s+gec|takip\s+yap|ilamsiz\s+takip|takip\s+taleb|takibe\s+konu", c):
                    if not re.search(r"vekalet|yargilama|harc|tazminat", before[-35:] + after[:25]):
                        toplam = bool(re.search(r"toplam\s*$", before)) or bool(re.match(r"toplam", ek_sonra))
                        ekle("takip_cikisi" if toplam else "takip_asil_alacak", v, 30)

    out: Dict[str, Any] = {}
    for k, vals in aday.items():
        if vals:
            en = max(p for p, _ in vals)
            sec = [v for p, v in vals if p == en][0]
            out[k] = sec
            if any(p == en and abs(v - sec) > 0.01 for p, v in vals):
                supheli.append(k)
        else:
            out[k] = 0.0

    # İcra dairesi ve dosya numarası: mahkeme numarasından ayrı oku.
    icra = ""
    dosya = ""
    stop = {
        "davaci", "davacinin", "davalinin", "davali", "alacakli", "alacaklinin", "borclu", "borclunun",
        "muvekkil", "muvekkilin", "muvekkilim", "ve", "ile", "ayrica", "tarafindan", "mahkeme", "mahkemenin",
        "ilgili", "dayanak", "dava", "davanin", "icra", "dairesi", "mudurlugu", "t.c.", "tc", "bu", "soz",
        "konusu", "konu", "uyarinca", "davaci,", "hakkinda", "aleyhine", "lehine", "dosya", "dosyasi",
    }
    for m in re.finditer(r"\bicra\s+(?:mudurlug\w*|daires\w*|mud\.)(?:['’][a-z]+)?", f):
        ls = f.rfind("\n", 0, m.start()) + 1
        once = metin[ls:m.start()]
        toks = list(re.finditer(r"\S+", once))
        idx = len(toks) - 1
        if idx < 0:
            continue
        start_idx = idx + 1
        if re.fullmatch(r"\d{1,2}\.?", toks[idx].group(0)):
            start_idx = idx
            idx -= 1
        if idx >= 0:
            tok = toks[idx].group(0)
            ft = _f132(tok)
            if re.fullmatch(r"[A-Za-zÇĞİÖŞÜçğıöşü]+", tok) and ft not in stop:
                start_idx = idx
                if idx > 0:
                    prev = toks[idx-1].group(0)
                    if _f132(prev) in {"istanbul", "ankara", "izmir", "konya", "bursa", "antalya", "adana", "mersin", "kocaeli", "diyarbakir"} and ft not in {"merkez"}:
                        # İstanbul Anadolu, Ankara Batı gibi iki kelimeli yerler
                        if not re.fullmatch(r"\d{1,2}\.?", tok):
                            start_idx = idx - 1
            else:
                continue
        else:
            continue
        aday_icra = metin[ls + toks[start_idx].start():m.end()]
        aday_icra = re.sub(r"['’](?:nin|nın|nun|nün|in|ın|un|ün)$", "", aday_icra, flags=re.I)
        aday_icra = re.sub(r"(?i)(Müdürlüğü|Dairesi)n[ıiuü]n$", r"\1", aday_icra)
        aday_icra = re.sub(r"(?i)(MÜDÜRLÜĞÜ|DAİRESİ)N[İI]N$", r"\1", aday_icra)
        kalan = f[m.end():m.end()+100]
        dn = re.match(r"^[\s:,]*(?:(?:dosya|esas)\s*(?:no|numarasi)?\s*[:.]?\s*)?(\d{4}\s*/\s*\d+)", kalan)
        if dn:
            icra = re.sub(r"\s+", " ", aday_icra).strip()
            dosya = re.sub(r"\s+", "", dn.group(1)) + " E."
            break
        if not icra:
            icra = re.sub(r"\s+", " ", aday_icra).strip()
    if icra and not dosya:
        dn = re.search(r"(?im)^\s*(?:icra\s+)?(?:dosya|takip)\s*(?:no|numarasi|numarası)\s*[:.]?\s*(\d{4}\s*/\s*\d+)", metin)
        if dn:
            dosya = re.sub(r"\s+", "", dn.group(1)) + " E."

    out.update({
        "takip_icra_dairesi": icra,
        "takip_dosya_no": dosya,
        "tazminat_matrah_turu": matrah_turu,
        "tazminat_reddedildi": bool(red_taz and not taz_turu),
        "itiraz_supheli_alanlar": sorted(set(supheli)),
        "_v132_diger_tazminatlar": diger,
    })
    if taz_turu:
        out.update({"tazminat_turu": taz_turu, "tazminat_lehine": taz_lehine, "tazminat_orani": oran or 20.0})
        if oran:
            out["_v132_oran_acik"] = True
    elif red_taz:
        out.update({"tazminat_turu": "", "tazminat_lehine": ""})
    return out


def _v132_kod(k: Dict[str, Any]) -> str:
    kod = str(k.get("tur_kodu") or k.get("kod") or "7172").strip()
    ad = _f132(k.get("ad"))
    if kod == "7172":
        if "vekalet" in ad:
            return "7188"
        if "yargilama gider" in ad or "yargi gider" in ad:
            return "8709"
        if "inkar tazminat" in ad:
            return "9472"
        if re.search(r"kotu\s*niyet", ad):
            return "9227"
        if "manevi tazminat" in ad:
            return "12032"
        if "maddi tazminat" in ad:
            return "12800"
        if ad.strip() == "harc":
            return "8732"
    return kod

def v132_ilam_uygula(sonuc: Dict[str, Any], yerel: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """İtiraz ilamında tekerrür eden asıl alacağı çıkarır, tazminatı kalemlere bir kez ekler."""
    if not sonuc or not sonuc.get("itirazin_iptali_mi"):
        return sonuc
    yerel = yerel or {}
    sup = list(sonuc.get("itiraz_supheli_alanlar") or [])

    if yerel and yerel.get("itirazin_iptali_mi") and "takip_asil_alacak" in yerel:
        kaynak_yerel = sonuc.get("okuma_kaynak", "")
        for k in V132_SAYISAL:
            lv = v132_sayi(yerel.get(k))
            av = v132_sayi(sonuc.get(k))
            if lv > 0:
                if av > 0 and abs(av-lv) > 0.01:
                    sup.append(k)
                sonuc[k] = lv
            elif k == "tazminat_tutar" and av > 0:
                # Yapay zekâ matrahı tazminatın kendisi sanmışsa düzelt.
                matrahlar = [v132_sayi(yerel.get(x)) for x in ("takip_asil_alacak", "takip_cikisi", "iptal_edilen_tutar")]
                if any(m > 0 and abs(m-av) < 0.01 for m in matrahlar):
                    sonuc[k] = 0.0
                    sup.append(k)
        for k in ("takip_icra_dairesi", "takip_dosya_no", "tazminat_matrah_turu"):
            if yerel.get(k):
                if not sonuc.get(k) or k in ("takip_icra_dairesi", "takip_dosya_no", "tazminat_matrah_turu"):
                    if k == "takip_dosya_no" and sonuc.get(k):
                        if _icra_dosya_norm("", sonuc[k])[1] != _icra_dosya_norm("", yerel[k])[1]:
                            sup.append(k)
                    sonuc[k] = yerel[k]
        if yerel.get("tazminat_turu"):
            sonuc["tazminat_turu"] = yerel["tazminat_turu"]
            sonuc["tazminat_lehine"] = yerel.get("tazminat_lehine") or sonuc.get("tazminat_lehine")
        if yerel.get("_v132_oran_acik"):
            sonuc["tazminat_orani"] = yerel["tazminat_orani"]
        if yerel.get("tazminat_reddedildi"):
            sonuc["tazminat_reddedildi"] = True
        sup.extend(yerel.get("itiraz_supheli_alanlar") or [])

    tum = list(sonuc.get("tum_kalemler") or sonuc.get("kalemler") or [])
    ekler = list(yerel.get("kalemler") or []) if yerel else []
    temiz: List[Dict[str, Any]] = []
    for hamk in tum:
        if not isinstance(hamk, dict):
            continue
        k = dict(hamk)
        kod = _v132_kod(k)
        k["tur_kodu"] = kod
        if "kod" in k:
            k["kod"] = kod
        if kod == "7172":
            continue
        if kod in ("9472", "9227"):
            # Hükümde başka bir tarafa verilmiş ikinci tazminatı aşağıda koru.
            if k.get("v132_ikinci"):
                temiz.append(k)
            else:
                # Açık tazminat yalnızca kalemler arasında verilmişse onu kullan.
                tarafk = str(k.get("lehine") or k.get("taraf") or "davaci")
                beklenen = sonuc.get("tazminat_lehine") or ("davali" if sonuc.get("hukum_sonucu") == "ret" else "davaci")
                if tarafk == beklenen and not v132_sayi(sonuc.get("tazminat_tutar")) and not sonuc.get("v132_kalemler_hazir"):
                    v = v132_sayi(k.get("tutar"))
                    tabanlar = [v132_sayi(sonuc.get(x)) for x in ("takip_asil_alacak", "takip_cikisi", "iptal_edilen_tutar")]
                    if v > 0 and not any(m > 0 and abs(m-v) < .01 for m in tabanlar):
                        # Yerel metin yüzdesel tazminat okuduysa hesaplanmış AI kalemini açık tutar sayma.
                        if not (yerel and yerel.get("tazminat_turu")):
                            sonuc["tazminat_tutar"] = v
                elif tarafk != beklenen and v132_sayi(k.get("tutar")) > 0:
                    k["v132_ikinci"] = True
                    temiz.append(k)
            continue
        temiz.append(k)

    # AI'nın atladığı yerel hüküm kalemlerini tamamla; yerel kodları düzelt.
    for lk in ekler + list(yerel.get("_v132_diger_tazminatlar") or []):
        l = dict(lk)
        kod = _v132_kod(l)
        if kod == "7172":
            continue
        taraf = l.get("lehine") or l.get("taraf") or "davaci"
        if kod in ("9472", "9227"):
            beklenen = sonuc.get("tazminat_lehine") or ("davali" if sonuc.get("hukum_sonucu") == "ret" else "davaci")
            if taraf == beklenen:
                continue
            l["v132_ikinci"] = True
        var = any(str(k.get("tur_kodu")) == kod and str(k.get("lehine") or k.get("taraf")) == taraf and
                  (abs(v132_sayi(k.get("tutar")) - v132_sayi(l.get("tutar"))) < .01 or kod in ("7188", "8709")) for k in temiz)
        if not var:
            l.update({"tur_kodu": kod, "taraf": taraf, "lehine": taraf,
                      "aleyhine": "davaci" if taraf == "davali" else "davali"})
            l.setdefault("brut_mu", False)
            l.setdefault("faiz_turu", "yasal")
            l.setdefault("faiz_baslangic", sonuc.get("karar_tarihi") or "")
            l.setdefault("faiz_donem_notu", "")
            temiz.append(l)

    sup = sorted(set(sup))
    sonuc["itiraz_supheli_alanlar"] = sup
    uyarilar = list(sonuc.get("okunamayan_alanlar") or [])
    for k in sup:
        u = "Okunamadı / Doğrula: " + V132_ETIKET.get(k, "İcra dosya numarası" if k == "takip_dosya_no" else k)
        if u not in uyarilar:
            uyarilar.append(u)
    sonuc["okunamayan_alanlar"] = uyarilar

    hesap = itirazin_iptali_tazminat_hesapla(dict(sonuc, muvekkil_taraf=""), {})
    if hesap.get("uygulanabilir") and hesap.get("tazminat_tutar", 0) > 0:
        tazk = dict(hesap["kalem"])
        tazk.update({"tur_kodu": tazk["kod"], "brut_mu": False, "faiz_donem_notu": "", "v132_tazminat": True})
        temiz.insert(0, tazk)
    sonuc["v132_kalemler_hazir"] = True
    muvekkil = sonuc.get("muvekkil_taraf") or ""
    if "tum_kalemler" in sonuc:
        sonuc["tum_kalemler"] = copy.deepcopy(temiz)
    if muvekkil == "davali":
        sonuc["kalemler"] = [k for k in temiz if (k.get("lehine") or k.get("taraf")) == "davali"]
    elif muvekkil == "davaci":
        sonuc["kalemler"] = [k for k in temiz if (k.get("lehine") or k.get("taraf")) not in ("davali", "hazine")]
    else:
        sonuc["kalemler"] = temiz
    if muvekkil and sonuc["kalemler"]:
        sonuc["uyari_kalem_yok"] = ""
    sonuc["odeme_emri_gerekli"] = not bool(
        v132_sayi(sonuc.get("tazminat_tutar")) or v132_sayi(sonuc.get("iptal_edilen_tutar")) or
        v132_sayi(sonuc.get("takip_asil_alacak")) or v132_sayi(sonuc.get("takip_cikisi")) or
        sonuc.get("tazminat_reddedildi"))
    sonuc["itiraz_tazminat_hesabi"] = itirazin_iptali_tazminat_hesapla(sonuc, {}, muvekkil)
    return sonuc
