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
    oran = float(ilam.get("tazminat_orani") or 20.0)

    # 1. İcra dairesi + dosya numarası eşleşme kontrolü
    ilam_d, ilam_n = _icra_dosya_norm(ilam.get("takip_icra_dairesi", ""), ilam.get("takip_dosya_no", ""))
    oe_d, oe_n = _icra_dosya_norm(oe.get("icra_dairesi", ""), oe.get("dosya_no", ""))

    dosya_no_uyusmazlik = False
    dosya_no_uyari = ""
    if not ilam_n or not oe_n:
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
    oe_asil = _tr_tutar_coz(oe.get("asil_alacak"))
    ilam_iptal = _tr_tutar_coz(ilam.get("iptal_edilen_tutar"))
    ilam_taz = _tr_tutar_coz(ilam.get("tazminat_tutar"))
    hukum_sonucu = ilam.get("hukum_sonucu") or ""

    tutar_uyusmazlik = False
    tutar_uyari = ""
    supheli_alanlar: List[str] = list(oe.get("supheli_alanlar") or [])

    if ilam_taz > 0:
        taz_tutar = _yuvarla(ilam_taz)
        matrah = _yuvarla(ilam_iptal if ilam_iptal > 0 else oe_asil)
        if oe_asil > 0 and abs(taz_tutar - _yuvarla(oe_asil * oran / 100.0)) > 1.0:
            tutar_uyusmazlik = True
            tutar_uyari = (
                f"İlamdaki açık tazminat tutarı ({_tr_para_bicim(taz_tutar)} TL) esas alındı; "
                f"ödeme emrindeki asıl alacağın %{oran:g}'si ({_tr_para_bicim(oe_asil * oran / 100.0)} TL) ile farklıdır "
                "(kısmen kabul veya kısmi itiraz olabilir). Lütfen doğrulayın."
            )
    elif ilam_iptal > 0:
        matrah = _yuvarla(ilam_iptal)
        taz_tutar = _yuvarla(matrah * oran / 100.0)
        if oe_asil > 0 and abs(matrah - oe_asil) > 1.0:
            tutar_uyusmazlik = True
            tutar_uyari = (
                f"İlamda itirazın iptal edildiği tutar ({_tr_para_bicim(matrah)} TL) esas alındı; "
                f"ödeme emrindeki asıl alacak ({_tr_para_bicim(oe_asil)} TL) ile farklıdır (kısmen kabul). Lütfen doğrulayın."
            )
    elif oe_asil > 0:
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
