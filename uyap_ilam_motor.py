# -*- coding: utf-8 -*-
"""
UYAP İlamlı İcra Takip Motoru (2026 exchange.dtd v1.2)
======================================================
- TCMB EVDS3 anahtarsız canlı en yüksek mevduat faizi (TP.TRY.MT04.S, 1 yıla kadar/1 yıl dahil TL)
- Yargıtay yıllık devre mevduat faizi, kademeli yasal faiz (3095 s.K.) ve ticari avans faizi hesabı
- 2026 brüt -> net işçilik alacağı tahmini kesinti hesabı (SGK %14, İşsizlik %1, GV dilimleri, DV %0,759)
- Kesinleşme zorunluluğu deterministik kural denetimi (HMK m. 350/2, 367/2, İİK m. 31/a, 72/5, MÖHUK m. 57/2, 5275 m. 4)
- 2026 UYAP <ilam> XML üretici (takipTuru="0", takipYolu="1", takipSekli="0", mahiyetKodu="4045")
- Gemini + PyMuPDF tabanlı mahkeme kararı (ilam) yapılandırılmış okuma
"""
from __future__ import annotations

import base64
import json
import os
import logging
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import uyap_donemsel_faiz as DF  # v1.16.0 dönemsel faiz motoru
from xml.dom import minidom

log = logging.getLogger(__name__)

EVDS3_FE = "https://evds3.tcmb.gov.tr/igmevdsms-dis/fe"
TCMB_MEVDUAT_SAYFA = (
    "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB%2BTR/Main%2BMenu/Istatistikler/"
    "Faiz%2BIstatistikleri/Mevzuat/Banka%2BMevduat%2BAzami%2BFaiz/"
)
MT04_SERI = "TP.TRY.MT04.S"  # 1 yıla kadar vadeli (1 yıl dahil) TL azami mevduat faizi

# 26.12.2026 tarihinde EVDS3'ten canlı çekilmiş doğrulanmış yedek tablo (TP.TRY.MT04.S)
GOMULU_MT04: Dict[str, float] = {
    "2021-01": 19.00, "2021-02": 18.20, "2021-03": 20.22, "2021-04": 20.50,
    "2021-05": 20.75, "2021-06": 20.50, "2021-07": 20.92, "2021-08": 20.10,
    "2021-09": 20.10, "2021-10": 20.00, "2021-11": 19.76, "2021-12": 25.50,
    "2022-01": 27.17, "2022-02": 25.50, "2022-03": 27.24, "2022-04": 26.05,
    "2022-05": 22.00, "2022-06": 30.00, "2022-07": 32.50, "2022-08": 31.00,
    "2022-09": 31.00, "2022-10": 28.00, "2022-11": 32.50, "2022-12": 32.50,
    "2023-01": 34.50, "2023-02": 34.50, "2023-03": 39.00, "2023-04": 39.00,
    "2023-05": 45.00, "2023-06": 48.00, "2023-07": 45.00, "2023-08": 49.00,
    "2023-09": 60.00, "2023-10": 60.00, "2023-11": 61.00, "2023-12": 66.00,
    "2024-01": 62.00, "2024-02": 62.00, "2024-03": 80.00, "2024-04": 75.00,
    "2024-05": 75.00, "2024-06": 58.00, "2024-07": 60.00, "2024-08": 58.00,
    "2024-09": 55.00, "2024-10": 54.00, "2024-11": 54.00, "2024-12": 55.00,
    "2025-01": 50.00, "2025-02": 45.00, "2025-03": 46.00, "2025-04": 52.00,
    "2025-05": 50.50, "2025-06": 49.22, "2025-07": 47.06, "2025-08": 50.00,
    "2025-09": 44.00, "2025-10": 44.25, "2025-11": 44.50, "2025-12": 42.00,
    "2026-01": 40.50, "2026-02": 40.50, "2026-03": 43.00, "2026-04": 44.50,
    "2026-05": 45.50, "2026-06": 45.25, "2026-07": 45.17, "2026-08": 43.00,
    "2026-09": 42.00, "2026-10": 43.50,
}

# 3095 s.K. Kanuni (Yasal) Faiz Kademeleri
YASAL_FAIZ_TABLOSU: List[Tuple[date, float]] = [
    (date(2006, 1, 1), 9.0),
    (date(2024, 6, 1), 24.0),
    (date(2026, 7, 31), 31.0),
]

# 2026 Ücret Gelirleri Kesinti Sabitleri (332 Seri No.lu GVGT, RG 31.12.2025)
SGK_ISCI = 0.14
ISSIZLIK_ISCI = 0.01
DAMGA_VERGISI = 0.00759
GV_UCRET_2026: List[Tuple[float, float]] = [
    (190_000.0, 0.15),
    (400_000.0, 0.20),
    (1_500_000.0, 0.27),
    (5_300_000.0, 0.35),
    (float("inf"), 0.40),
]

# 2026 UYAP İlamlı Takip Alacak Kalemi Kodları (KodluBilgilerData.xml)
ILAM_KALEM_KODLARI: Dict[str, Tuple[str, str]] = {
    "7172": ("Asıl Alacak", "1"),
    "8719": ("Kıdem Tazminatı", "1"),
    "9216": ("Kıdem Tazminatı (Net)", "1"),
    "6664": ("İhbar Tazminatı", "1"),
    "9217": ("İhbar Tazminatı (Net)", "1"),
    "8723": ("Fazla Mesai", "1"),
    "9220": ("UBGT UCRETİ", "1"),
    "8721": ("Yıllık İzin Ücreti", "1"),
    "9984": ("işçi ücret alacağı", "1"),
    "6659": ("Haftasonu Tazminatı", "1"),
    "12800": ("Maddi Tazminat", "1"),
    "12032": ("Manevi Tazminat", "1"),
    "9472": ("İnkar Tazminatı", "1"),
    "9227": ("kötü niyet tazminatı", "1"),
    "7188": ("Mahkeme vekalet Ücreti", "1"),
    "8709": ("Yargı giderleri", "1"),
    "8732": ("Harç", "0"),
    "8960": ("Peşin Harç", "1"),
    "8962": ("Karar Harcı", "0"),
    "7182": ("Geçmiş Gün Faizi", "2"),
    "10496": ("Diğer Alacaklar", "0"),
}

FAIZ_UYAP_KODLARI: Dict[str, Tuple[str, str]] = {
    "yasal": ("FAIZT00002", "Adi Kanuni Faiz"),
    "mevduat": ("FAIZT00011", "Bankalarca 1 Yıla Kadar Vadeli Mevduatlara Fiilen Uygulanan Azami Faiz (TL)"),
    "ticari_avans": ("FAIZT00005", "Ticari Avans Faizi"),
}


def _yuvarla(x: float) -> float:
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def tarih_coz(s: Optional[str]) -> Optional[date]:
    if not s:
        return None
    s = str(s).strip()
    for fmt in ("%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    m = re.search(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", s)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    return None


def tarih_tr(d: Optional[date]) -> str:
    return d.strftime("%d/%m/%Y") if d else ""


def _tr_sayi(x: float, basamak: int = 2) -> str:
    s = f"{x:,.{basamak}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


# ==================== TCMB EN YÜKSEK MEVDUAT FAİZİ (EVDS3 CANLI) ====================
class TcmbMevduatFaizi:
    _bellek: Optional[Dict[str, Any]] = None
    _zaman: float = 0.0
    _ttl: int = 60

    @classmethod
    def _cache_dosyasi(cls) -> Path:
        base = Path(__file__).resolve().parent
        return base / "logs" / "tcmb_mevduat_cache.json"

    @classmethod
    def canli_cek(cls, baslangic: date = date(2021, 1, 1), timeout: int = 12) -> Dict[str, float]:
        bitis = date.today()
        body = {
            "type": "json",
            "series": MT04_SERI,
            "aggregationTypes": "avg",
            "formulas": "0",
            "startDate": baslangic.strftime("%d-%m-%Y"),
            "endDate": bitis.strftime("%d-%m-%Y"),
            "frequency": "5",
            "decimalSeperator": ".",
            "decimal": "2",
            "dateFormat": "0",
            "lang": "TR",
            "yon": "asc",
            "sira": "tarih",
            "ozelFormuller": [],
            "groupSeperator": True,
            "isRaporSayfasi": False,
        }
        req = urllib.request.Request(
            EVDS3_FE,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0",
            },
        )
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        out: Dict[str, float] = {}
        key = MT04_SERI.replace(".", "_")
        for it in data.get("items", []):
            v = it.get(key)
            if v not in (None, "", "ND"):
                try:
                    out[str(it["Tarih"])] = float(str(v).replace(",", "."))
                except ValueError:
                    pass
        if not out:
            raise RuntimeError("EVDS3 TP.TRY.MT04.S boş veri döndürdü")
        return out

    @classmethod
    def getir(cls, yenile: bool = False) -> Dict[str, Any]:
        if not yenile and cls._bellek and (time.time() - cls._zaman) < cls._ttl:
            return cls._bellek

        oranlar = dict(GOMULU_MT04)
        canli = False
        kaynak = "TCMB Doğrulanmış Gömülü Tablo (TP.TRY.MT04.S)"

        try:
            canli_veri = cls.canli_cek(timeout=10)
            oranlar.update(canli_veri)
            canli = True
            kaynak = "TCMB EVDS3 Canlı (1 Yıla Kadar TL Azami Mevduat Faizi)"
            try:
                p = cls._cache_dosyasi()
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(json.dumps({"oranlar": oranlar, "kaynak": kaynak}, ensure_ascii=False), encoding="utf-8")
            except Exception:
                pass
        except Exception as e:
            log.warning("TCMB EVDS3 mevduat faizi canlı çekilemedi: %s", e)
            try:
                p = cls._cache_dosyasi()
                if p.exists():
                    c = json.loads(p.read_text(encoding="utf-8"))
                    if isinstance(c.get("oranlar"), dict) and c["oranlar"]:
                        oranlar.update({str(k): float(v) for k, v in c["oranlar"].items()})
                        kaynak = "TCMB Yerel Önbellek (TP.TRY.MT04.S)"
            except Exception:
                pass

        son_ay = sorted(oranlar)[-1]
        sonuc = {
            "canli": canli,
            "kaynak": kaynak,
            "kaynak_url": TCMB_MEVDUAT_SAYFA,
            "seri": MT04_SERI,
            "son_ay": son_ay,
            "son_oran": oranlar[son_ay],
            "oranlar": oranlar,
        }
        cls._bellek = sonuc
        cls._zaman = time.time()
        return sonuc


# ==================== FAİZ & BRÜT/NET HESAPLAYICI ====================
def _yil_ekle(d: date, n: int) -> date:
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def _mt04_oran_bul(oranlar: Dict[str, float], d: date) -> Tuple[float, str]:
    ay = f"{d.year:04d}-{d.month:02d}"
    if ay in oranlar:
        return float(oranlar[ay]), ay
    aylar = sorted(oranlar)
    onceki = [a for a in aylar if a <= ay]
    if onceki:
        return float(oranlar[onceki[-1]]), onceki[-1]
    return float(oranlar[aylar[0]]), aylar[0]


def mevduat_faizi_yillik_devre(
    anapara: float,
    bas: date,
    son: date,
    oranlar: Optional[Dict[str, float]] = None,
    yil_gun: int = 365,
) -> Dict[str, Any]:
    """Yargıtay 9. HD yıllık devre yöntemi: her 1 yıllık devrenin başındaki en yüksek mevduat oranı. Basit faiz."""
    return DF.mevduat_yillik_devre(anapara, bas, son, oranlar or GOMULU_MT04)


def yasal_faiz_kademeli(
    anapara: float,
    bas: date,
    son: date,
    tablo: Optional[List[Tuple[date, float]]] = None,
    yil_gun: int = 365,
) -> Dict[str, Any]:
    """3095 s.K. kanuni faiz dönemleri (9 / 24 / 31 / 2027: 29,4 ...). Basit faiz."""
    return DF.kademeli(anapara, bas, son, tablo or DF.yasal_donem_tablosu(), "kademeli_yasal")


def ticari_avans_faizi_kademeli(
    anapara: float,
    bas: date,
    son: date,
    faiz_satirlari: Optional[List[Tuple[date, float, float]]] = None,
    yil_gun: int = 365,
) -> Dict[str, Any]:
    """3095 s.K. m.2/2 ticari temerrüt: 31 Aralık / 30 Haziran dönemleri (UYAP faiz modülü ile aynı). Basit faiz."""
    return DF.kademeli(anapara, bas, son, DF.ticari_donem_tablosu(faiz_satirlari), "kademeli_avans")


def gelir_vergisi_ucret_2026(matrah: float, kumulatif_once: float = 0.0) -> float:
    def vergi(x: float) -> float:
        v, alt = 0.0, 0.0
        for ust, oran in GV_UCRET_2026:
            if x > alt:
                v += (min(x, ust) - alt) * oran
            alt = ust
        return v
    return vergi(kumulatif_once + matrah) - vergi(kumulatif_once)


def kalem_brut_net_turu(kod: str, ad: str = "") -> Optional[str]:
    k = str(kod or "").strip()
    a = (ad or "").lower()
    if k in ("8719", "9216") or "kıdem" in a or "kidem" in a:
        return "kidem"
    if k in ("6664", "9217") or "ihbar" in a:
        return "ihbar"
    if k in ("8723", "9220", "8721", "9984", "6659") or any(
        w in a for w in ("fazla mesai", "ubgt", "yıllık izin", "yillik izin", "hafta tatili", "ücret", "ucret", "maaş", "maas")
    ):
        return "ucret"
    return None


def brut_net_hesapla(brut: float, tur: str, kumulatif_gv_matrah: float = 0.0) -> Dict[str, Any]:
    sgk = iss = 0.0
    if tur == "ucret":
        sgk = brut * SGK_ISCI
        iss = brut * ISSIZLIK_ISCI
    gv_matrah = max(0.0, brut - sgk - iss)
    gv = 0.0 if tur == "kidem" else gelir_vergisi_ucret_2026(gv_matrah, kumulatif_gv_matrah)
    dv = brut * DAMGA_VERGISI
    net = max(0.0, brut - sgk - iss - gv - dv)
    return {
        "tur": tur,
        "brut": _yuvarla(brut),
        "sgk_isci": _yuvarla(sgk),
        "issizlik_isci": _yuvarla(iss),
        "gv_matrah": _yuvarla(gv_matrah),
        "gelir_vergisi": _yuvarla(gv),
        "damga": _yuvarla(dv),
        "kesinti_toplam": _yuvarla(sgk + iss + gv + dv),
        "net": _yuvarla(net),
    }


# ==================== KESİNLEŞME ZORUNLULUĞU KURAL MOTORU ====================
KESINLESME_KURALLARI: List[Tuple[str, str, str]] = [
    (
        r"menfi\s+tespit|istirdat.{0,40}menfi|menfi.{0,40}istirdat|borçlu\s+olmadığının\s+tespiti",
        "Menfi tespit davası veya menfi tespitten dönüşen istirdat ilamıdır (eklentileri dahil).",
        "İİK m. 72/5 · HGK 2018/55 E., 2020/130 K.",
    ),
    (
        r"boşanma|velayet|soybağı|babalık|evlat\s+edinme|aile\s+mahkemesi|isim\s+tashih|yaş\s+tashih|nüfus\s+kayd",
        "Aile veya kişiler hukukuna ilişkin ilamdır (boşanmanın fer'i tazminat, vekâlet ve giderleri dahil).",
        "HMK m. 350/2, 367/2 · HGK 2005/12-534 E., 2005/554 K.",
    ),
    (
        r"tapu\s+iptal|tescil|taşınmazın\s+aynı|ortaklığın\s+giderilmesi|izale[\-\s]?i\s+şüyu|şufa|önalım|geçit\s+hakkı|elatmanın\s+önlenmesi|müdahalenin\s+men",
        "Taşınmazın aynına ilişkin ilamdır (eklenti vekâlet ücreti ve yargılama giderleri dahil).",
        "HMK m. 350/2, 367/2",
    ),
    (
        r"tenfiz|yabancı\s+mahkeme.{0,30}tanı",
        "Yabancı mahkeme kararının tenfizi / tanınmasına ilişkin ilamdır.",
        "MÖHUK m. 57/2",
    ),
    (
        r"gemi.{0,30}ayni|gemi\s+sicil",
        "Gemi ve üzerindeki ayni haklara ilişkin ilamdır.",
        "İİK m. 31/a",
    ),
    (
        r"ağır\s+ceza|asliye\s+ceza|ceza\s+mahkemesi|mahkumiyet.{0,30}eklenti",
        "Ceza mahkemesi ilamı / mahkûmiyet eklentisidir.",
        "5275 s.K. m. 4",
    ),
    (
        r"sayıştay",
        "Sayıştay ilamıdır.",
        "6085 s.K. m. 53",
    ),
]


def kesinlesme_kontrol(
    dava_turu: str = "",
    mahkeme: str = "",
    aciklama: str = "",
    kesinlesme_serhi_var: bool = False,
    kesinlesme_tarihi: str = "",
    ai_gerektirir: bool = False,
    ai_neden: str = "",
) -> Dict[str, Any]:
    metin = " ".join([dava_turu or "", mahkeme or "", aciklama or ""]).lower().replace("i\u0307", "i")
    eslesen_neden = []
    dayanaklar = []
    for desen, neden, dayanak in KESINLESME_KURALLARI:
        if re.search(desen, metin, re.I):
            eslesen_neden.append(neden)
            dayanaklar.append(dayanak)

    gerektirir = bool(ai_gerektirir or eslesen_neden)
    kesinlesme_d = tarih_coz(kesinlesme_tarihi)
    kesinlesme_var = bool(kesinlesme_d is not None)

    neden_str = " ".join(eslesen_neden) if eslesen_neden else (ai_neden or "")
    if gerektirir and not neden_str:
        neden_str = "Bu ilam kesinleşme şartına tabi dava türleri arasındadır."
    dayanak_str = " | ".join(dict.fromkeys(dayanaklar)) if dayanaklar else ("HMK m. 350/2, 367/2 / İİK m. 72/5" if gerektirir else "")

    uyari_goster = bool(gerektirir and not kesinlesme_var)
    return {
        "gerektirir": gerektirir,
        "kesinlesme_serhi_var": bool(kesinlesme_serhi_var),
        "kesinlesme_var": kesinlesme_var,
        "uyari_goster": uyari_goster,
        "baslik": "⚠️ BU İLAM KESİNLEŞMELİ — Kesinleşmeden icraya konulamaz!" if uyari_goster else "",
        "neden": neden_str,
        "dayanak": dayanak_str,
    }


# ==================== İLAM HESAP MOTORU ====================
def ilam_hesapla(
    kalemler: List[Dict[str, Any]],
    takip_tarihi: str,
    hesap_modu: str = "brut",
    mevduat_oranlar: Optional[Dict[str, float]] = None,
    avans_satirlari: Optional[List[Tuple[date, float, float]]] = None,
) -> Dict[str, Any]:
    """Her alacak kaleminin brüt & tahmini net tutarı ile işlemiş faizini deterministik hesaplar."""
    takip_d = tarih_coz(takip_tarihi) or date.today()
    if mevduat_oranlar is None:
        mevduat_oranlar = TcmbMevduatFaizi.getir()["oranlar"]

    mod = "net" if str(hesap_modu).lower() == "net" else "brut"
    sonuc_kalemler = []
    top_brut_ana = top_brut_faiz = 0.0
    top_net_ana = top_net_faiz = 0.0

    def _faiz_hesap(anapara: float, faiz_turu: str, bas_d: Optional[date], sabit_oran: Optional[float] = None) -> Dict[str, Any]:
        ft = (faiz_turu or "yok").strip().lower()
        if anapara <= 0 or ft == "yok" or not bas_d or bas_d >= takip_d:
            return {"faiz": 0.0, "dokum": [], "son_oran": 0.0}
        if sabit_oran and sabit_oran > 0:
            # v1.17.0 Manuel İşlemiş Faiz: satır bazında Manuel Sabit Oran (%)
            import uyap_donemsel_faiz as _DF
            return _DF.sabit(anapara, bas_d, takip_d, float(sabit_oran), "Sözleşmesel Sabit Faiz")
        if ft == "mevduat":
            return mevduat_faizi_yillik_devre(anapara, bas_d, takip_d, mevduat_oranlar)
        if ft == "ticari_avans":
            return ticari_avans_faizi_kademeli(anapara, bas_d, takip_d, avans_satirlari)
        return yasal_faiz_kademeli(anapara, bas_d, takip_d)

    for idx, k in enumerate(kalemler):
        kod = str(k.get("tur_kodu") or "7172").strip()
        ad = str(k.get("ad") or ILAM_KALEM_KODLARI.get(kod, ("Asıl Alacak", "1"))[0]).strip()
        try:
            t_str = str(k.get("tutar") or 0).strip()
            if "," in t_str and "." in t_str:
                t_str = t_str.replace(".", "").replace(",", ".")
            elif "," in t_str:
                t_str = t_str.replace(",", ".")
            tutar = float(t_str)
        except ValueError:
            tutar = 0.0
        tutar = _yuvarla(max(0.0, tutar))
        brut_mu = bool(k.get("brut_mu"))
        faiz_turu = str(k.get("faiz_turu") or "yasal").strip().lower()
        bas_str = str(k.get("faiz_baslangic") or "").strip()
        bas_d = tarih_coz(bas_str)
        # v1.17.0 Manuel İşlemiş Faiz sekmesi
        import uyap_donemsel_faiz as _DFM
        _m = _DFM.manuel_alanlari_oku(k)
        _sabit = None
        if _m["secim"] == "sabit" and _m["oran"] and _m["oran"] > 0:
            _sabit = _m["oran"]
        elif _m["secim"] in ("ticari", "ticari_avans", "yasal", "mevduat", "yok"):
            faiz_turu = "ticari_avans" if _m["secim"].startswith("ticari") else _m["secim"]

        bn_tur = kalem_brut_net_turu(kod, ad) if brut_mu else None
        bn = brut_net_hesapla(tutar, bn_tur) if bn_tur else None
        net_tutar = bn["net"] if bn else tutar

        _doviz_faizi = k.get("para_birimi") in ("EUR", "USD", "GBP", "CHF") and faiz_turu != "yok" and _m["secim"] not in ("ticari", "ticari_avans", "yasal", "mevduat", "yok")
        _hesap_sabit = _sabit
        if _doviz_faizi and not _sabit:
            import uyap_xml_uretici as _U
            _hesap_sabit = _U.VARSAYILAN_MEVDUAT_FAIZ.get(k["para_birimi"], _U.VARSAYILAN_MEVDUAT_FAIZ["EUR"])
        f_brut = _faiz_hesap(tutar, faiz_turu, bas_d, _hesap_sabit)
        f_net = _faiz_hesap(net_tutar, faiz_turu, bas_d, _hesap_sabit) if bn else f_brut
        if _m["tutar"] is not None and _m["tutar"] >= 0 and faiz_turu != "yok" and bas_d:
            _hedef = _yuvarla(float(_m["tutar"]))
            def _uygula(f):
                dk = f.get("dokum") or []
                if dk:
                    dk = _DFM.dokum_olcekle(dk, _hedef)
                elif _hedef > 0:
                    dk = [{"bas": tarih_tr(bas_d), "son": tarih_tr(takip_d), "gun": (takip_d - bas_d).days, "oran": f.get("son_oran", 0.0), "faiz": _hedef}]
                return dict(f, faiz=_hedef, dokum=dk)
            f_brut = _uygula(f_brut)
            f_net = _uygula(f_net) if bn else f_brut

        top_brut_ana += tutar
        top_brut_faiz += f_brut["faiz"]
        top_net_ana += net_tutar
        top_net_faiz += f_net["faiz"]

        esas_tutar = net_tutar if (mod == "net" and bn) else tutar
        esas_faiz = f_net["faiz"] if (mod == "net" and bn) else f_brut["faiz"]
        esas_dokum = f_net["dokum"] if (mod == "net" and bn) else f_brut["dokum"]
        son_oran = f_brut.get("son_oran", 0.0)

        sonuc_kalemler.append({
            "sira": idx + 1,
            "tur_kodu": kod,
            "ad": ad,
            "brut_mu": brut_mu,
            "brut_net_turu": bn_tur,
            "brut_tutar": tutar,
            "net_tutar": net_tutar,
            "kesinti": bn,
            "faiz_turu": faiz_turu,
            "faiz_baslangic": tarih_tr(bas_d) if bas_d else bas_str,
            "son_oran": son_oran,
            "brut_faiz": f_brut["faiz"],
            "net_faiz": f_net["faiz"],
            "esas_tutar": esas_tutar,
            "islemis_faiz": esas_faiz,
            "toplam": _yuvarla(esas_tutar + esas_faiz),
            "dokum": esas_dokum,
            "aciklama": str(k.get("aciklama") or "").strip(),
            **({"doviz_faizi": True} if _doviz_faizi else {}),
            **({"para_birimi": k["para_birimi"]} if k.get("para_birimi") in ("EUR", "USD", "GBP", "CHF") else {}),
        })

    genel_brut = _yuvarla(top_brut_ana + top_brut_faiz)
    genel_net = _yuvarla(top_net_ana + top_net_faiz)
    secili_ana = _yuvarla(top_net_ana if mod == "net" else top_brut_ana)
    secili_faiz = _yuvarla(top_net_faiz if mod == "net" else top_brut_faiz)

    return {
        "takip_tarihi": tarih_tr(takip_d),
        "hesap_modu": mod,
        "kalemler": sonuc_kalemler,
        "brut_anapara": _yuvarla(top_brut_ana),
        "brut_faiz": _yuvarla(top_brut_faiz),
        "genel_toplam_brut": genel_brut,
        "net_anapara": _yuvarla(top_net_ana),
        "net_faiz": _yuvarla(top_net_faiz),
        "genel_toplam_net": genel_net,
        "secili_anapara": secili_ana,
        "secili_faiz": secili_faiz,
        "secili_toplam": _yuvarla(secili_ana + secili_faiz),
    }


# ==================== 2026 UYAP <ilam> XML ÜRETİCİ ====================
def _no_bol(no_str: str) -> Tuple[str, str]:
    m = re.search(r"(\d{4})\s*/\s*(\d+)", str(no_str or ""))
    if m:
        return m.group(1), m.group(2)
    return "", ""


# ==================== v1.19.0: Borçlu vekilini borçlunun adres satırına yaz ====================
def _bv_adres_notu(bv_list: List[Dict[str, Any]]) -> str:
    """'Vekili: Av. AD SOYAD - PTT UETS: ... - adres (Tebligat K. m.11)' metni."""
    import uyap_xml_uretici as _U
    parcalar = []
    for vk in bv_list or []:
        ad = str(vk.get("ad_soyad") or vk.get("ad") or "").strip()
        ad = re.sub(r"^(av\.?|avukat)\s+", "", ad, flags=re.I).strip()
        if not ad:
            continue
        fiz, kod = _U.uets_adresten_ayir(vk.get("adres") or "", vk.get("uets") or vk.get("uets_adresi") or "")
        p = ["Vekili: Av. " + ad]
        if kod:
            p.append("PTT UETS: " + kod)
        if fiz:
            p.append(fiz)
        parcalar.append(" - ".join(p) + " (Tebligat K. m.11)")
    return " / ".join(parcalar)


def borclu_adresine_vekil_ekle(dosya: ET.Element, bv_list: List[Dict[str, Any]]) -> None:
    """UYAP takip talebi PDF'inde borçlu adı/VKN'nin hemen altındaki adres satırına borçlu vekilini yazar.

    Borçlu vekili <VekilKisi> olarak da yazılır; ancak UYAP'ın kendi takip talebinde borçlu
    satırının altında yalnızca borçlunun <adres> metni basıldığı için vekil adı, UETS ve
    adresi bu satıra da eklenir (icra memuru doğrudan görsün)."""
    notu = _bv_adres_notu(bv_list)
    if not notu:
        return
    for t in dosya.findall("taraf"):
        rol = t.find("rolTur")
        if rol is None or rol.get("rolID") != "22":
            continue
        kk = t.find("kisiKurumBilgileri")
        if kk is None:
            continue
        adr = kk.find("adres")
        if adr is None:
            adr = ET.SubElement(kk, "adres")
            adr.set("id", "adres_bv_" + (t.get("id") or "borclu"))
            kurum = kk.find("kurum") is not None
            adr.set("adresTuru", "ADRTR00002" if kurum else "ADRTR00001")
            adr.set("adresTuruAciklama", "Yurt İçi İşyeri Adresi" if kurum else "Yurt İçi İkametgah Adresi")
        mevcut = (adr.get("adres") or "").strip()
        if "Vekili: Av." in mevcut:
            continue
        adr.set("adres", ((mevcut + " - " + notu) if mevcut else notu)[:500])


_UYAP_PDF_KARAKTER = {"\u2014": "-", "\u2013": "-", "\u2012": "-", "\u2015": "-", "\u2212": "-", "\u00b7": "-", "\u2022": "-", "\u2027": "-", "\u2010": "-", "\u2011": "-"}


def uyap_xml_karakter_temizle(xml_str: str) -> str:
    """UYAP takip talebi PDF yazı tipi (Windows-1254) '—', '–', '·', '•' karakterlerini '?' bastığı için
    XML içindeki bu karakterler düz '-' yapılır."""
    if not isinstance(xml_str, str):
        return xml_str
    for k, v in _UYAP_PDF_KARAKTER.items():
        if k in xml_str:
            xml_str = xml_str.replace(k, v)
    return xml_str


def _borclu_vekil_element(dosya: ET.Element, vk: Dict[str, Any], idx: int) -> str:
    """2026 exchange.dtd uyumlu borçlu vekili (<VekilKisi> + borcluVekiliMi="E").

    v1.19.0: Kayıt, UYAP'ın sorunsuz içe aktardığı alacaklı vekili (Sinerji) <VekilKisi>
    biçimiyle aynı yazılır: ad/soyad YALNIZ <kisiTumBilgileri> içinde, <vekil> üzerinde
    avukatlikBuroAdi (+ varsa vergiNo), geçerli adresTuru kodu (ADRTR00002 / UETS için
    ADRTR00013). Önceki biçimde <vekil> üzerinde adi/soyadi ve geçersiz adresTuru="2"
    vardı; UYAP XML'i kabul ediyor ama borçlu vekilini tarafa bağlamıyordu.
    """
    vid = f"VekilKisi_B{idx}"
    adsoyad = str(vk.get("ad_soyad") or vk.get("ad") or "").strip()
    adsoyad = re.sub(r"^(av\.?|avukat)\s+", "", adsoyad, flags=re.I).strip() or adsoyad
    parca = adsoyad.split()
    adi = " ".join(parca[:-1]) if len(parca) > 1 else (adsoyad or "VEKİL")
    soyadi = parca[-1] if len(parca) > 1 else ""
    baro = str(vk.get("baro_sicil") or vk.get("baro_no") or "").strip()
    tbb = str(vk.get("tbb_no") or "").strip()
    kimlik = re.sub(r"\D", "", str(vk.get("tc") or vk.get("tc_kimlik") or vk.get("kimlik") or vk.get("vergi_no") or ""))
    import uyap_xml_uretici as _U
    fiz, kod = _U.uets_adresten_ayir(vk.get("adres") or "", vk.get("uets") or vk.get("uets_adresi") or "")
    adres_str = _U.ptt_uets_adres_birlestir(vk.get("adres") or "", vk.get("uets") or vk.get("uets_adresi") or "")

    vk_elem = ET.SubElement(dosya, "VekilKisi")
    vk_elem.set("id", vid)
    v = ET.SubElement(vk_elem, "vekil")
    v.set("kurumAvukatiMi", "H")
    v.set("avukatlikBuroAdi", adsoyad or "VEKİL")
    v.set("borcluVekiliMi", "E")
    v.set("vekilTipi", "S")
    v.set("sigortaliMi", "H")
    if kimlik:
        v.set("vergiNo", kimlik)
    if baro:
        v.set("baroNo", baro)
    if tbb:
        v.set("tbbNo", tbb)

    kisi = ET.SubElement(vk_elem, "kisiTumBilgileri")
    kisi.set("id", f"kisi_vkB{idx}")
    if len(kimlik) == 11:
        kisi.set("tcKimlikNo", kimlik)
    kisi.set("adi", adi)
    if soyadi:
        kisi.set("soyadi", soyadi)

    adr = ET.SubElement(vk_elem, "adres")
    adr.set("id", f"adres_vkB{idx}")
    adr.set("adres", (adres_str or "")[:250])
    if kod and not fiz:
        adr.set("adresTuru", "ADRTR00013")
        adr.set("adresTuruAciklama", "Elektronik Tebligat Adresi")
    else:
        adr.set("adresTuru", "ADRTR00002")
        adr.set("adresTuruAciklama", "Yurt İçi İşyeri Adresi")
    adr.set("ilKodu", "")
    adr.set("il", "")
    adr.set("ilce", "")
    adr.set("ilceKodu", "")
    return vid


NET_HESAP_NOTU = "(netten hesaplanmıştır)"


def net_hesap_notu_ekle(metin: Any, sinir: int = 300) -> str:
    """Brütten nete çevrilen işçilik kalemine tek bir net hesap notu ekler."""
    s = str(metin or "").strip()
    desen = re.compile(r"\(?\s*netten\s+hesaplanmıştır\s*\)?", re.IGNORECASE)
    s = desen.sub("", s)
    s = re.sub(r"[ \t]{2,}", " ", s).strip()
    s = s[:max(0, sinir - len(NET_HESAP_NOTU) - 1)].rstrip()
    return (s + " " + NET_HESAP_NOTU).strip()


def ilam_doviz_gruplari(hesap: Dict[str, Any], mod: Optional[str] = None) -> Dict[str, Dict[str, float]]:
    gruplar: Dict[str, Dict[str, float]] = {}
    mod = mod or hesap.get("hesap_modu") or "brut"
    for k in hesap.get("kalemler", []) or []:
        p = k.get("para_birimi") if k.get("para_birimi") in ("EUR", "USD", "GBP", "CHF") else "TL"
        a = float(k.get("net_tutar" if mod == "net" else "brut_tutar") or 0)
        f = float(k.get("net_faiz" if mod == "net" else "brut_faiz") or 0)
        g = gruplar.setdefault(p, {"ana": 0.0, "faiz": 0.0, "toplam": 0.0})
        g["ana"] += a
        g["faiz"] += f
        g["toplam"] += a + f
    return gruplar


def ilam_xml_uret(
    vekil: Any,
    alacakli: Any,
    borclular: List[Any],
    ilam_bilgi: Dict[str, Any],
    hesap: Dict[str, Any],
    borclu_vekilleri: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """2026 exchange.dtd (versiyon 1.2) uyumlu <ilam> UYAP XML üretir (Borçlu Vekili dahil)."""
    import uyap_xml_uretici as U

    takip_tarihi = hesap.get("takip_tarihi") or datetime.now().strftime("%d/%m/%Y")
    mahkeme = str(ilam_bilgi.get("mahkeme") or "").strip()
    esas_yil, esas_sira = _no_bol(ilam_bilgi.get("esas_no") or "")
    karar_yil, karar_sira = _no_bol(ilam_bilgi.get("karar_no") or "")
    karar_tarihi = tarih_tr(tarih_coz(ilam_bilgi.get("karar_tarihi"))) or str(ilam_bilgi.get("karar_tarihi") or "").strip()
    dava_tarihi = tarih_tr(tarih_coz(ilam_bilgi.get("dava_tarihi"))) or str(ilam_bilgi.get("dava_tarihi") or "").strip()
    kesinlesme_tarihi = tarih_tr(tarih_coz(ilam_bilgi.get("kesinlesme_tarihi"))) or ""
    ilam_aciklama = str(ilam_bilgi.get("aciklama") or ilam_bilgi.get("dava_turu") or "").strip()

    bv_list = [x for x in (borclu_vekilleri or []) if isinstance(x, dict) and str(x.get("ad_soyad") or x.get("ad") or "").strip()]

    belirleyici = f"{mahkeme} {esas_yil}/{esas_sira} E. {karar_yil}/{karar_sira} K.".strip()
    if len(belirleyici) < 5:
        belirleyici = borclular[0].ad if borclular else "İLAMLI TAKİP"

    talep_parcalar = [
        f"{mahkeme} {karar_tarihi} tarihli, {esas_yil}/{esas_sira} E., {karar_yil}/{karar_sira} K. sayılı ilamı gereğince;",
        f"toplam {_tr_sayi(hesap['secili_anapara'])} TL asıl/fer'i alacak ve {_tr_sayi(hesap['secili_faiz'])} TL işlemiş faiz olmak üzere",
        f"toplam {_tr_sayi(hesap['secili_toplam'])} TL'nin takip tarihinden itibaren işleyecek faizleri, icra giderleri ve vekâlet ücreti ile birlikte tahsili talebidir.",
    ]
    if any(k.get("para_birimi") in ("EUR", "USD", "GBP", "CHF") for k in hesap.get("kalemler", []) or []):
        gruplar = ilam_doviz_gruplari(hesap)
        parcalar = []
        for p, g in gruplar.items():
            parcalar.append(f"{_tr_sayi(g['ana'])} {p} asıl/fer'i alacak ve {_tr_sayi(g['faiz'])} {p} işlemiş faiz olmak üzere toplam {_tr_sayi(g['toplam'])} {p}")
        talep_parcalar[1:] = ["; ".join(parcalar) + " tutarlarının takip tarihinden itibaren işleyecek faizleri, icra giderleri ve vekâlet ücreti ile birlikte tahsili talebidir."]
    if bv_list:
        bv_adlar = ", ".join(str(x.get("ad_soyad") or x.get("ad")).strip() for x in bv_list)
        talep_parcalar.append(f"(Tebligat K. m. 11 gereğince borçlu vekili Av. {bv_adlar} adına tebligat çıkarılması talep olunur.)")
    if hesap.get("hesap_modu") == "net":
        talep_parcalar.append("(İşçilik alacakları tahmini net tutar üzerinden hesaplanmıştır.)")
        if any(float(k.get("esas_tutar") or 0) > 0 and k.get("brut_net_turu") for k in hesap.get("kalemler", [])):
            talep_parcalar.append("Brüt hükmedilen işçilik alacakları " + NET_HESAP_NOTU + ".")
    else:
        talep_parcalar.append("(Brüt hükmedilen kalemlerde yasal kesintiler infaz/ödeme aşamasında dikkate alınacaktır.)")
    talep_metni = " ".join(p for p in talep_parcalar if p)

    root = ET.Element("exchangeData")
    header = ET.SubElement(root, "exchangeHeader")
    header.set("versiyon", "1.2")

    dosyalar = ET.SubElement(root, "dosyalar")
    dosya = ET.SubElement(dosyalar, "dosya")
    dosya.set("id", "dosya_1")
    dosya.set("dosyaTipi", "Genel İcra Dairesi")
    dosya.set("dosyaTuru", "0")
    dosya.set("takipTuru", "0")
    dosya.set("takipYolu", "1")
    dosya.set("takipSekli", "0")
    dosya.set("mahiyetKodu", "4045")
    dosya.set("BK84MaddeUygulansin", "E")
    dosya.set("BSMV5Uygulansin", "H")
    dosya.set("BSMV15Uygulansin", "H")
    dosya.set("KKDFUygulansin", "H")
    dosya.set("dosyaBelirleyicisi", belirleyici[:120])
    dosya.set("alacaklininTalepEttigiHak", talep_metni)
    dosya.set("aciklama48e9", "Haciz")  # v1.18.0: UYAP "açıklama 48e9 bilgisi bulunamadı" hatası için zorunlu alan

    olusturucu = U.UyapXmlOlusturucu()
    has_vekil = bool(vekil and (getattr(vekil, "ad", "") or getattr(vekil, "soyad", "")))
    if has_vekil:
        olusturucu._vekil_element(dosya, vekil)

    bv_ids: List[str] = []
    for i, bv in enumerate(bv_list, start=1):
        bv_ids.append(_borclu_vekil_element(dosya, bv, i))

    alacakli_id = olusturucu._taraf_element(dosya, alacakli, "ALACAKLI", "21")
    if has_vekil:
        alacakli_elem = dosya.find(f".//taraf[@id='{alacakli_id}']")
        if alacakli_elem is not None:
            ref = ET.SubElement(alacakli_elem, "ref")
            ref.set("id", "VekilKisi_1")
            ref.set("to", "VekilKisi")

    taraf_idleri = [alacakli_id]
    for borclu in borclular:
        bid = olusturucu._taraf_element(dosya, borclu, "BORÇLU", "22")
        taraf_idleri.append(bid)
        if bv_ids:
            borclu_elem = dosya.find(f".//taraf[@id='{bid}']")
            if borclu_elem is not None:
                for bvid in bv_ids:
                    ref = ET.SubElement(borclu_elem, "ref")
                    ref.set("id", bvid)
                    ref.set("to", "VekilKisi")

    if bv_ids:
        borclu_adresine_vekil_ekle(dosya, bv_list)

    ilam = ET.SubElement(dosya, "ilam")
    ilam.set("id", "ilam_1")
    if karar_tarihi:
        ilam.set("ilamTarihi", karar_tarihi)
    if esas_yil:
        ilam.set("ilamDosyaNoYil", esas_yil)
    if esas_sira:
        ilam.set("ilamDosyaSira", esas_sira)
    if karar_yil:
        ilam.set("ilamKararNoYil", karar_yil)
    if karar_sira:
        ilam.set("ilamKararSira", karar_sira)
    if mahkeme:
        ilam.set("ilamiVerenMahkeme", mahkeme)
    if dava_tarihi:
        ilam.set("davaAcilisTarih", dava_tarihi)
    if kesinlesme_tarihi:
        ilam.set("kesinlesmeTarih", kesinlesme_tarihi)
    if ilam_aciklama:
        ilam.set("ilamAciklama", ilam_aciklama[:400])

    k_sayac = 0
    f_sayac = 0
    for k in hesap.get("kalemler", []):
        tutar = float(k.get("esas_tutar") or 0.0)
        if tutar <= 0:
            continue
        k_sayac += 1
        kod = str(k.get("tur_kodu") or "7172")
        uyap_ad, kod_turu = ILAM_KALEM_KODLARI.get(kod, (k.get("ad") or "Asıl Alacak", "1"))
        if hesap.get("hesap_modu") == "net" and kod == "8719":
            kod, uyap_ad, kod_turu = "9216", "Kıdem Tazminatı (Net)", "1"
        elif hesap.get("hesap_modu") == "net" and kod == "6664":
            kod, uyap_ad, kod_turu = "9217", "İhbar Tazminatı (Net)", "1"

        ak = ET.SubElement(ilam, "alacakKalemi")
        ak.set("id", f"kalem_{k_sayac}")
        ak.set("alacakKalemKod", kod)
        ak.set("alacakKalemKodTuru", kod_turu)
        ak.set("alacakKalemAdi", uyap_ad)
        _ack = str(k.get("ad") or uyap_ad)
        if k.get("faiz_baslangic") and str(k.get("faiz_turu") or "yok").lower() != "yok":
            _ack += f" — faiz başlangıcı {k.get('faiz_baslangic')}"
        elif str(k.get("faiz_turu") or "").lower() != "yok":
            _ack += " — faiz başlangıç tarihi eksik"
        _netten = hesap.get("hesap_modu") == "net" and bool(k.get("brut_net_turu"))
        if k.get("aciklama") and not _netten:
            _ack = str(k.get("aciklama")).strip() or _ack
        ak.set("alacakKalemKodAciklama", net_hesap_notu_ekle(_ack) if _netten else _ack[:300])
        ak.set("alacakKalemTutar", f"{tutar:.2f}")
        ak.set("alacakKalemIlkTutar", f"{tutar:.2f}")
        ak.set("tutarTur", "PRBRMTL")
        ak.set("tutarAdi", "TL - Türk Lirası")
        if k.get("para_birimi") in ("EUR", "USD", "GBP", "CHF"):
            _pb = U.PARA_BIRIMLERI[k["para_birimi"]]
            ak.set("tutarTur", _pb["kod"])
            ak.set("tutarAdi", _pb["adi"])
            ak.set("dovizKurCevrimi", "0")
        if _netten:
            ak.set("aciklama", net_hesap_notu_ekle(k.get("aciklama") or k.get("ad") or uyap_ad))
        elif k.get("aciklama"):
            ak.set("aciklama", str(k["aciklama"])[:300])

        ft = str(k.get("faiz_turu") or "yok").lower()
        if ft in FAIZ_UYAP_KODLARI:
            f_sayac += 1
            f_kod, f_acik = FAIZ_UYAP_KODLARI[ft]
            if k.get("doviz_faizi"):
                f_kod, f_acik = "FAIZT00003", "Diğer"
            fz = ET.SubElement(ak, "faiz")
            fz.set("id", f"faiz_{f_sayac}")
            fz.set("baslangicTarihi", takip_tarihi)
            if k.get("son_oran"):
                fz.set("faizOran", f"{float(k['son_oran']):.2f}")
            fz.set("faizTipKod", f_kod)
            fz.set("faizTipKodAciklama", f_acik)
            fz.set("faizSureTip", "2")

        for tid in taraf_idleri:
            r = ET.SubElement(ak, "ref")
            r.set("id", tid)
            r.set("to", "taraf")

        isl = float(k.get("islemis_faiz") or 0.0)
        if isl > 0:
            # v1.16.0: her faiz dönemi AYRI 7182 Geçmiş Gün Faizi satırı
            dokum = [d for d in (k.get("dokum") or []) if float(d.get("faiz") or 0) > 0]
            if not dokum:
                dokum = [{"bas": k.get("faiz_baslangic") or "", "son": takip_tarihi, "gun": 0, "oran": float(k.get("son_oran") or 0), "faiz": isl}]
            for d in dokum:
                k_sayac += 1
                fk = ET.SubElement(ilam, "alacakKalemi")
                fk.set("id", f"kalem_{k_sayac}")
                fk.set("alacakKalemKod", "7182")
                fk.set("alacakKalemKodTuru", "2")
                fk.set("alacakKalemAdi", "Geçmiş Gün Faizi")
                ack = DF.donem_aciklama(str(k.get("ad") or uyap_ad), d)
                fk.set("alacakKalemKodAciklama", net_hesap_notu_ekle(ack) if _netten else ack[:300])
                fk.set("alacakKalemTutar", f"{float(d['faiz']):.2f}")
                fk.set("alacakKalemIlkTutar", f"{float(d['faiz']):.2f}")
                fk.set("tutarTur", "PRBRMTL")
                fk.set("tutarAdi", "TL - Türk Lirası")
                if k.get("para_birimi") in ("EUR", "USD", "GBP", "CHF"):
                    _pb = U.PARA_BIRIMLERI[k["para_birimi"]]
                    fk.set("tutarTur", _pb["kod"])
                    fk.set("tutarAdi", _pb["adi"])
                    fk.set("dovizKurCevrimi", "0")
                fk.set("aciklama", net_hesap_notu_ekle(ack + f", {ft}") if _netten else (ack + f", {ft}")[:300])
                for tid in taraf_idleri:
                    r = ET.SubElement(fk, "ref")
                    r.set("id", tid)
                    r.set("to", "taraf")

    ham = ET.tostring(root, encoding="utf-8")
    return uyap_xml_karakter_temizle(minidom.parseString(ham).toprettyxml(indent="  ", encoding="utf-8").decode("utf-8"))


# ==================== MAHKEME KARARI (İLAM) OKUMA & QWEN ÇAPRAZ TEYİT ====================
ILAM_GEMINI_ISTEM = """Sen bir Türk icra hukuku uzmanısın. Ekteki mahkeme kararını (ilam) dikkatle incele ve YALNIZCA geçerli JSON döndür (ekstra metin, markdown veya kod bloğu yazma).

KURALLAR:
1. ASLA tahmin yapma; kararda yazmayan bilgiyi null veya boş string bırak.
2. KESİNLEŞME KONTROLÜ: Aile/kişiler hukuku (boşanma, velayet, nafaka/tazminat eklentisi), taşınmazın aynı (tapu iptal/tescil, ortaklığın giderilmesi, şufa, elatmanın önlenmesi), gemi ayni hakları, menfi tespit, MENFİ TESPİTTEN DÖNÜŞEN İSTİRDAT, tenfiz/tanıma, ceza mahkûmiyeti eklentisi ve Sayıştay ilamları KESİNLEŞMEDEN İCRAYA KONULAMAZ. Bu durum varsa "kesinlesme_gerektirir": true yap ve nedenini yaz. İşçilik alacağı veya alelade para alacağı ise false yap.
3. TARAF VE VEKİL AYRIMI (Tebligat K. m. 11):
   - Hem davacı vekillerini ("davaci_vekilleri") hem davalı/karşı davacı vekillerini ("davali_vekilleri") karardaki başlık kısmından eksiksiz çıkar (ad_soyad, baro_sicil varsa, adres varsa).
   - Her kalem için "taraf" ve "lehine" alanı: "davaci" (davacı lehine hükmedilen), "davali" (davalı / karşı davacı lehine hükmedilen) veya "hazine"; ayrıca "aleyhine" ("davali"/"davaci").
   - Hüküm sonucunu "hukum_sonucu" alanına yaz: "tam_kabul" | "kismen_kabul" | "ret".
   - İtirazın iptali / takibin devamı davası ise "itirazin_iptali_mi": true, "takip_icra_dairesi", "takip_dosya_no", "tazminat_orani" (varsayılan 20), "tazminat_lehine" ("davaci"|"davali"), "tazminat_turu" ("icra_inkar"|"kotu_niyet"), varsa "tazminat_tutar" ve "iptal_edilen_tutar" alanlarını doldur.
   - 9227=Kötü Niyet Tazminatı, 9472=İnkar Tazminatı.
   - Her kalem için "taraf" alanı: "davaci" (davacı lehine hükmedilen), "davali" (davalı / karşı davacı lehine hükmedilen) veya "hazine" (eksik karar harcı, Hazineye irat kaydedilen arabuluculuk gideri vb. — devlete ait kalemler).
4. FAİZ TÜRÜ:
   - "mevduat": bankalarca mevduata uygulanan en yüksek faiz (kıdem tazminatı, ücret, fazla mesai, UBGT, hafta tatili veya kararda açıkça en yüksek mevduat faizi yazıyorsa).
   - "ticari_avans": ticari avans / reeskont faizi yazıyorsa.
   - "yasal": kanuni/yasal faiz veya vekâlet ücreti / yargılama gideri / harç (hükümde faiz yazmasa bile karar tarihinden itibaren yasal faiz işler).
   - "yok": faiz yürütülmeyecek kalemler.
5. UYAP KALEM KODLARI:
   7172=Asıl Alacak, 8719=Kıdem Tazminatı, 6664=İhbar Tazminatı, 8723=Fazla Mesai, 9220=UBGT Ücreti, 8721=Yıllık İzin Ücreti, 9984=İşçi Ücret Alacağı, 12800=Maddi Tazminat, 12032=Manevi Tazminat, 7188=Mahkeme Vekalet Ücreti, 8709=Yargı Giderleri, 8732=Harç.
6. Tarihler GG/AA/YYYY biçiminde, tutarlar noktalı ondalık sayı (örn: 22709.00) olsun.
   TÜM İLAM TÜRLERİNDE PARA BİRİMİ: Hükmedilen her kaleme "para_birimi" alanını TL, EUR, USD, GBP veya CHF olarak ekleyin. EURO/EUR/€ = EUR; USD/Dolar/ABD Doları/$ = USD; GBP/Sterlin/£ = GBP; CHF/İsviçre Frangı = CHF. Döviz tutarını TL'ye çevirmeyin; ilamda yazan tutarı ve para birimini aynen koruyun.

7. DAVA / TEMERRÜT TARİHİ ile ISLAH TARİHİ FAİZ AYRIMI (ÇOK ÖNEMLİ — TÜM İLAMLARDA):
   - Gerekçe, dilekçe özeti ve hüküm metninin tamamında "ıslah" / "bedel artırım" tarihini ara ve "islah_tarihi" alanına GG/AA/YYYY olarak yaz (yoksa boş bırak; ASLA tahmin etme).
   - Bir alacak kaleminde iki farklı faiz başlangıcı varsa (örn: "22.053,00 TL Fazla Mesai Ücreti alacağının 100,00 TL'sine dava tarihinden (15/01/2023), kalan 21.953,00 TL'sine ıslah tarihinden (12/05/2025) itibaren en yüksek banka mevduat faizi" veya "temerrüt/ihtar tarihinden X TL, ıslah tarihinden Y TL" veya "kısmi dava + bedel artırım/ıslah"), bu kalemi ASLA tek satırda ve boş tarihle birleştirme; DAİMA iki ayrı "kalemler" kaydına böl:
     * {"ad": "Fazla Mesai Ücreti (Dava Tarihinden)", "tutar": <dava tarihinden işleyen kısım>, "faiz_baslangic": "<dava/temerrüt tarihi>", "faiz_donem_notu": "Dava tarihinden (...) itibaren"}
     * {"ad": "Fazla Mesai Ücreti (Islah Tarihinden)", "tutar": <ıslah tarihinden işleyen kısım>, "faiz_baslangic": "<ıslah tarihi>", "faiz_donem_notu": "Islah tarihinden (...) itibaren"}
   - Hükümde bir kısım için "ıslah tarihinden itibaren" yazıyorsa ıslah tarihini kararın tüm sayfalarında ara. Gerçekten yazmıyorsa yine iki satıra böl, ıslah satırında "faiz_baslangic": "" bırak ve "okunamayan_alanlar" listesine "Islah tarihi kararda geçmiyor — lütfen elle girin" ekle.
   - İki kısmın tutarları toplamı hükümdeki kalem tutarına eşit olmalıdır.
8. TARAF VE VEKİL BİLGİSİ (BAŞLIK KISMI): Kararın ilk sayfasındaki "DAVACI :", "DAVALI :", "VEKİLİ :" satırlarını eksiksiz oku. Şirket/kurum davalıda tip="kurum" yaz; 16 haneli MERSİS numarasını "mersis" alanına, 10 haneli vergi numarasını veya 11 haneli TC'yi "kimlik" alanına, köşeli parantez içindeki veya "UETS" / "PTT UETS" yanında yazan 15 haneli UETS adresini (XXXXX-XXXXX-XXXXX) davacı, davalı ve vekiller için "uets" alanına yaz; UETS kodunu "adres" alanına yazma. Vekiller için de ad_soyad, baro_sicil, adres ve "uets" alanını yaz. Davacı ve davalı birden fazlaysa "davacilar"/"davalilar" dizisi de kullanılabilir; ancak "davaci" ve "davali" nesnelerini asla boş bırakma.

DÖNDÜRÜLECEK JSON ŞEMASI:
{
  "mahkeme": "MAHKEME ADI (BÜYÜK HARF)",
  "esas_no": "YYYY/NNN",
  "karar_no": "YYYY/NNN",
  "karar_tarihi": "GG/AA/YYYY",
  "dava_tarihi": "GG/AA/YYYY",
  "islah_tarihi": "GG/AA/YYYY (varsa ıslah / bedel artırım tarihi, yoksa boş)",
  "dava_turu": "Kısa dava türü (örn: İşçilik Alacağı, Menfi Tespitten Dönüşen İstirdat)",
  "kesinlesme_serhi_var": false,
  "kesinlesme_tarihi": "",
  "kesinlesme_gerektirir": false,
  "kesinlesme_nedeni": "",
  "davaci": {"tip": "kisi|kurum", "ad": "", "kimlik": "", "mersis": "", "uets": "", "adres": "", "il": "", "ilce": ""},
  "davaci_vekilleri": [{"ad_soyad": "AV. AD SOYAD", "baro_sicil": "", "uets": "", "adres": ""}],
  "davali": {"tip": "kisi|kurum", "ad": "", "kimlik": "", "mersis": "", "uets": "", "adres": "", "il": "", "ilce": ""},
  "davali_vekilleri": [{"ad_soyad": "AV. AD SOYAD", "baro_sicil": "", "uets": "", "adres": ""}],
  "kalemler": [
    {
      "taraf": "davaci|davali|hazine",
      "tur_kodu": "8719",
      "ad": "Kıdem Tazminatı (Brüt)",
      "tutar": 22709.00,
      "brut_mu": true,
      "faiz_turu": "mevduat|yasal|ticari_avans|yok",
      "faiz_baslangic": "GG/AA/YYYY",
      "faiz_donem_notu": "Dava tarihinden / Islah tarihinden / Karar tarihinden itibaren",
      "aciklama": "Hükümdeki kısa açıklama"
    }
  ],
  "hukum_sonucu": "tam_kabul|kismen_kabul|ret",
  "itirazin_iptali_mi": false,
  "takip_icra_dairesi": "",
  "takip_dosya_no": "",
  "takip_asil_alacak": 0,
  "takip_cikisi": 0,
  "iptal_edilen_tutar": 0,
  "tazminat_orani": 20,
  "tazminat_tutar": 0,
  "tazminat_matrah_turu": "",
  "tazminat_lehine": "",
  "tazminat_turu": "",
  "tazminat_reddedildi": false,
  "okunamayan_alanlar": [],
  "ozet_notlar": "Varsa önemli uyarılar (kısmen kabul/red, ödeme tarihi eksikliği vb.)"
}"""
import uyap_v129 as _V132_PROMPT
ILAM_GEMINI_ISTEM = ILAM_GEMINI_ISTEM.replace("DÖNDÜRÜLECEK JSON ŞEMASI:", _V132_PROMPT.V132_ISTEM + "\nDÖNDÜRÜLECEK JSON ŞEMASI:", 1)



# ===== v1.15.0: Dava/Temerrüt vs Islah faizi ayrımı + taraf/vekil tamamlama =====
_TR_TARIH_RX = r"(\d{1,2}[./]\d{1,2}[./]\d{4})"
_TUTAR_RX = r"(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?|\d+\.\d{1,2})"
_ISLAH_RX = r"(?:ıslah|islah|isilah|bedel\s+art[ıi]r[ıi]m\w*)"
_DAVA_RX = r"(?:dava|temerr[üu]t|ihtar|fesih|k[ıi]smi\s+dava)\s+tarih"


def _tr_tutar(s: str) -> float:
    s = str(s or "").strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _islah_tarihi_bul(metin: str) -> str:
    if not metin:
        return ""
    kaliplar = [
        _ISLAH_RX + r"[^\d\n]{0,60}?" + _TR_TARIH_RX,
        _TR_TARIH_RX + r"\s*tarih(?:li|inde)\s+(?:\w+\s+){0,3}?" + _ISLAH_RX,
    ]
    for kp in kaliplar:
        for m in re.finditer(kp, metin, re.I):
            t = tarih_tr(tarih_coz(m.group(1).replace(".", "/")))
            if t:
                return t
    return ""


def _taraf_metinden(metin: str, etiketler: str) -> Dict[str, str]:
    """Karar başlığındaki 'DAVALI : UNVAN - 16 haneli MERSİS [UETS] UETS' satırını ve altındaki VEKİLİ satırını okur."""
    out: Dict[str, str] = {}
    if not metin:
        return out
    # PDF satır kaydırmasıyla bölünen UETS parçalarını birleştir
    metin = re.sub(r"\[([\d\-]{6,16})\s*\n\s*([\d\-]{1,10})\]", lambda mm: "[" + mm.group(1) + mm.group(2) + "]", metin)
    m = re.search(r"^\s*(?:" + etiketler + r")\s*[:\-]\s*(.+)$", metin, re.I | re.M)
    if not m:
        return out
    satir = m.group(1).strip()
    uets = ""
    mu = re.search(r"\[(\d{5}-\d{5}-\d{5})\]", satir)
    if mu:
        uets = mu.group(1)
    elif re.search(r"UETS", satir, re.I):
        mu2 = re.search(r"(\d{5}-\d{5}-\d{5})", satir)
        uets = mu2.group(1) if mu2 else ""
    kimlik = ""
    for mk in re.finditer(r"\b(\d{16}|\d{11}|\d{10})\b", re.sub(r"\[\d{5}-\d{5}-\d{5}\]", " ", satir)):
        kimlik = mk.group(1)
        break
    ad = re.split(r"\s+[-–]\s+|\s+\[", satir)[0]
    ad = re.sub(r"\s+\d{10,16}\b.*$", "", ad).strip(" -–,")
    if ad:
        out.update({"ad": ad, "kimlik": kimlik, "uets": uets})
    kalan = metin[m.end():]
    son = re.search(r"^\s*(?:DAVACI(?:LAR)?|DAVALI(?:LAR)?|KARŞI\s+DAVACI|MÜDAHİL|DAVA\s+TARİHİ|KARAR\s+TARİHİ)\s*[:\-]", kalan, re.I | re.M)
    bolge = kalan[: son.start()] if son else kalan[:600]
    mv = re.search(r"^\s*VEK[İI]L(?:İ|LERİ)?\s*[:\-]\s*(.+)$", bolge, re.I | re.M)
    if mv:
        vs = mv.group(1).strip()
        vu = re.search(r"\[(\d{5}-\d{5}-\d{5})\]", vs) or (re.search(r"(\d{5}-\d{5}-\d{5})", vs) if re.search(r"UETS", vs, re.I) else None)
        vad = re.split(r"\s+[-–]\s+|\s+\[", vs)[0].strip(" -–,")
        vad = re.sub(r"^Av\.?\s*", "", vad, flags=re.I).strip()
        if vad:
            out["vekil_ad"] = vad
            out["vekil_uets"] = vu.group(1) if vu else ""
    return out


def _taraf_ham_sec(ham: Dict[str, Any], tekil: str, cogul: str) -> Any:
    v = ham.get(tekil)
    if isinstance(v, list):
        v = next((x for x in v if x), None)
    if isinstance(v, str) and v.strip():
        v = {"ad": v}
    if not (isinstance(v, dict) and str(v.get("ad") or v.get("unvan") or v.get("ad_soyad") or "").strip()):
        c = ham.get(cogul)
        if isinstance(c, dict):
            c = [c]
        if isinstance(c, list):
            v = next((x if isinstance(x, dict) else {"ad": str(x)} for x in c if x), v)
    if isinstance(v, dict):
        v = dict(v)
        if not str(v.get("ad") or "").strip():
            v["ad"] = v.get("unvan") or v.get("ad_soyad") or v.get("isim") or ""
        if not str(v.get("kimlik") or "").strip():
            v["kimlik"] = v.get("mersis") or v.get("mersis_no") or v.get("vkn") or v.get("vergi_no") or v.get("tc") or ""
    return v


def _vekil_ham_sec(ham: Dict[str, Any], anahtar: str, tekil: str) -> List[Any]:
    v = ham.get(anahtar)
    if isinstance(v, dict):
        v = [v]
    if isinstance(v, str) and v.strip():
        v = [v]
    if not v and isinstance(ham.get(tekil), (dict, str)):
        v = [ham.get(tekil)]
    return v if isinstance(v, list) else []


def ilam_dava_islah_bol(kalemler: List[Dict[str, Any]], dava_tarihi: str, islah_tarihi: str) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Tek kalemde 'X TL'sine dava tarihinden, kalan Y TL'sine ıslah tarihinden' varsa iki ayrı kaleme böler."""
    uyarilar: List[str] = []
    out: List[Dict[str, Any]] = []
    for k in kalemler:
        metin = " ".join(str(k.get(x) or "") for x in ("ad", "aciklama", "faiz_donem_notu", "faiz_aciklama"))
        ad = str(k.get("ad") or "")
        zaten_bolunmus = bool(re.search(r"\((?:Dava|Islah|Temerrüt) Tarihinden\)", ad, re.I))
        var_islah = re.search(_ISLAH_RX + r"\s+tarih", metin, re.I)
        var_dava = re.search(_DAVA_RX, metin, re.I)
        if zaten_bolunmus or not (var_islah and var_dava):
            if var_islah and not zaten_bolunmus and not str(k.get("faiz_baslangic") or "").strip() and islah_tarihi:
                k = dict(k, faiz_baslangic=islah_tarihi)
            out.append(k)
            continue
        toplam = float(k.get("tutar") or 0)
        parcalar = []
        for mm in re.finditer(r"(" + _DAVA_RX + r"|" + _ISLAH_RX + r"\s+tarih)", metin, re.I):
            once = metin[: mm.start()]
            tt = list(re.finditer(_TUTAR_RX + r"\s*TL", once, re.I))
            tur = "islah" if re.search(_ISLAH_RX, mm.group(1), re.I) else "dava"
            sonra = metin[mm.end(): mm.end() + 40]
            mt = re.search(_TR_TARIH_RX, sonra)
            tarih = tarih_tr(tarih_coz(mt.group(1).replace(".", "/"))) if mt else ""
            tutar = _tr_tutar(tt[-1].group(1)) if tt else 0.0
            parcalar.append({"tur": tur, "tutar": tutar, "tarih": tarih})
        dava_p = next((p for p in parcalar if p["tur"] == "dava"), None)
        isl_p = next((p for p in parcalar if p["tur"] == "islah"), None)
        if not dava_p or not isl_p:
            out.append(k)
            continue
        if abs(dava_p["tutar"] - toplam) < 0.01 and abs(isl_p["tutar"] - toplam) > 0.01:
            dava_p["tutar"] = 0.0
        if abs(isl_p["tutar"] - toplam) < 0.01 and abs(dava_p["tutar"] - toplam) > 0.01:
            isl_p["tutar"] = 0.0
        if (dava_p["tutar"] <= 0 or isl_p["tutar"] <= 0) and not k.get("_metin_tamamlama"):
            if dava_p["tutar"] <= 0 and isl_p["tutar"] > 0:
                dava_p["tutar"] = _yuvarla(toplam - isl_p["tutar"])
            if isl_p["tutar"] <= 0 and dava_p["tutar"] > 0:
                isl_p["tutar"] = _yuvarla(toplam - dava_p["tutar"])
        if dava_p["tutar"] <= 0 or isl_p["tutar"] <= 0 or abs(dava_p["tutar"] + isl_p["tutar"] - toplam) > 0.05:
            uyarilar.append(f"{ad}: hükümde dava ve ıslah tarihinden ayrı faiz var ancak kısım tutarları ayrıştırılamadı — lütfen '✂️ Dava/Islah Böl' ile elle bölün")
            out.append(k)
            continue
        temel = re.sub(r"\s*\((?:Dava|Islah|Temerrüt) Tarihinden\)\s*", "", ad, flags=re.I).strip() or "Alacak"
        d_tarih = dava_p["tarih"] or (dava_tarihi if re.search(r"dava\s+tarih", metin, re.I) else "") or str(k.get("faiz_baslangic") or "")
        i_tarih = isl_p["tarih"] or islah_tarihi
        d_etiket = "Temerrüt" if (re.search(r"temerr", metin, re.I) and not re.search(r"dava\s+tarih", metin, re.I)) else "Dava"
        a = dict(k, ad=f"{temel} ({d_etiket} Tarihinden)", tutar=_yuvarla(dava_p["tutar"]), faiz_baslangic=d_tarih,
                 faiz_donem_notu=f"{d_etiket} tarihinden" + (f" ({d_tarih})" if d_tarih else "") + " itibaren")
        b = dict(k, ad=f"{temel} (Islah Tarihinden)", tutar=_yuvarla(isl_p["tutar"]), faiz_baslangic=i_tarih,
                 faiz_donem_notu="Islah tarihinden" + (f" ({i_tarih})" if i_tarih else "") + " itibaren")
        if not i_tarih:
            uyarilar.append("Islah tarihi kararda geçmiyor — lütfen elle girin")
        if not d_tarih:
            uyarilar.append(f"{a['ad']}: Faiz başlangıç tarihi kararda geçmiyor — lütfen elle girin")
        out.extend([a, b])
    return out, uyarilar


def _vekil_listesi_norm(lst: Any) -> List[Dict[str, str]]:
    import uyap_xml_uretici as U
    out: List[Dict[str, str]] = []
    if not isinstance(lst, list):
        return out
    for x in lst:
        if isinstance(x, str):
            ad = re.sub(r"^Av\.?\s*", "", x.strip(), flags=re.I).strip()
            if ad:
                out.append({"ad_soyad": ad, "baro_sicil": "", "adres": "", "uets": ""})
        elif isinstance(x, dict):
            ad = re.sub(r"^Av\.?\s*", "", str(x.get("ad_soyad") or x.get("ad") or "").strip(), flags=re.I).strip()
            if ad:
                out.append({
                    "ad_soyad": ad,
                    "baro_sicil": str(x.get("baro_sicil") or x.get("baro_no") or "").strip(),
                    "adres": U.uets_adresten_ayir(x.get("adres"), "")[0],
                    "uets": U.uets_kod_bul(x.get("uets"), x.get("uets_adresi"), x.get("adres")),
                })
    return out


def _v132_norm(ham: Dict[str, Any]) -> Dict[str, Any]:
    if str(ham.get("tazminat_ilam_turu") or "") in ("67", "170", "68a", "169a", "72"):
        ham = dict(ham, itirazin_iptali_mi=True)
    if not ham.get("itirazin_iptali_mi"):
        return {
            "tazminat_orani": float(ham.get("tazminat_orani") or 20.0),
            "tazminat_tutar": float(ham.get("tazminat_tutar") or 0.0),
            "iptal_edilen_tutar": float(ham.get("iptal_edilen_tutar") or 0.0),
        }
    import uyap_v129 as V
    d = {k: V.v132_sayi(ham.get(k)) for k in V.V132_SAYISAL}
    d["tazminat_orani"] = V.v132_sayi(ham.get("tazminat_orani")) or 20.0
    d["tazminat_matrah_turu"] = str(ham.get("tazminat_matrah_turu") or "").strip()
    d["tazminat_reddedildi"] = ham.get("tazminat_reddedildi") is True
    sup = list(ham.get("itiraz_supheli_alanlar") or [])
    for k in list(V.V132_SAYISAL) + ["tazminat_orani"]:
        if V.v132_sayi_supheli(ham.get(k)):
            sup.append(k)
    d["itiraz_supheli_alanlar"] = sorted(set(map(str, sup)))
    return d


def ilam_sonuc_normalize(ham: Dict[str, Any]) -> Dict[str, Any]:
    x = _ilam_sonuc_normalize_1351(ham)
    if str(ham.get("tazminat_ilam_turu") or "") in ("67", "170", "68a", "169a", "72"):
        import uyap_v129 as V
        for k in V.X32_ALANLAR:
            if ham.get(k) not in (None, "", []):
                x[k] = ham[k]
        x["tazminat_ilam_turu"] = str(ham["tazminat_ilam_turu"])
        x["takip_para_birimi"] = V.x32_para_norm(ham.get("takip_para_birimi")) or "TL"
    return x


def _ilam_sonuc_normalize_1351(ham: Dict[str, Any]) -> Dict[str, Any]:
    import uyap_xml_uretici as U
    mahkeme = str(ham.get("mahkeme") or "").strip()
    esas_no = str(ham.get("esas_no") or "").strip()
    karar_no = str(ham.get("karar_no") or "").strip()
    karar_tarihi = tarih_tr(tarih_coz(ham.get("karar_tarihi"))) or str(ham.get("karar_tarihi") or "").strip()
    dava_tarihi = tarih_tr(tarih_coz(ham.get("dava_tarihi"))) or str(ham.get("dava_tarihi") or "").strip()
    dava_turu = str(ham.get("dava_turu") or "").strip()
    kes_serh = bool(ham.get("kesinlesme_serhi_var"))
    kes_tarih = tarih_tr(tarih_coz(ham.get("kesinlesme_tarihi"))) or ""
    ozet_notlar = str(ham.get("ozet_notlar") or "").strip()
    islah_tarihi = tarih_tr(tarih_coz(ham.get("islah_tarihi"))) or ""
    okunamayan = [str(x).strip() for x in (ham.get("okunamayan_alanlar") or []) if str(x).strip()] if isinstance(ham.get("okunamayan_alanlar"), list) else []

    def _taraf_norm(t: Any) -> Dict[str, str]:
        t = t if isinstance(t, dict) else {}
        tip = str(t.get("tip") or "").lower()
        ad = str(t.get("ad") or "").strip()
        kimlik = re.sub(r"\D", "", str(t.get("kimlik") or ""))
        mersis = re.sub(r"\D", "", str(t.get("mersis") or t.get("mersis_no") or ""))
        if len(kimlik) == 16 and not mersis:
            mersis = kimlik
        if len(mersis) == 16 and not kimlik:
            kimlik = mersis
        if tip in ("sirket", "şirket", "tuzel", "tüzel", "kurulus"):
            tip = "kurum"
        if len(mersis) == 16:
            tip = "kurum"
        if tip not in ("kisi", "kurum"):
            tip = "kurum" if (len(kimlik) == 10 or any(w in ad.upper() for w in ("LTD", "A.Ş", "AŞ", "KOOP", "BELEDİYE", "ŞTİ", "SAN.", "TİC."))) else "kisi"
        return {
            "tip": tip, "ad": ad, "kimlik": kimlik, "mersis": mersis,
            "uets": U.uets_kod_bul(t.get("uets"), t.get("uets_adresi"), t.get("adres")),
            "adres": U.uets_adresten_ayir(t.get("adres"), "")[0],
            "il": str(t.get("il") or "").strip(),
            "ilce": str(t.get("ilce") or "").strip(),
        }

    kalemler = []
    for k in (ham.get("kalemler") or []):
        if not isinstance(k, dict):
            continue
        taraf = str(k.get("taraf") or "davaci").strip().lower()
        if taraf not in ("davaci", "davali", "hazine"):
            taraf = "davaci"
        kod = str(k.get("tur_kodu") or "7172").strip()
        if ham.get("itirazin_iptali_mi"):
            import uyap_v129 as _V132k
            if not k.get("tur_kodu") and k.get("kod"):
                kod = str(k.get("kod")).strip()
            k = dict(k, tur_kodu=kod)
            if kod in ILAM_KALEM_KODLARI:
                kod = _V132k._v132_kod(k)
        if kod not in ILAM_KALEM_KODLARI:
            kod = "7172"
        ad = str(k.get("ad") or ILAM_KALEM_KODLARI[kod][0]).strip()
        try:
            tutar_ham = str(k.get("tutar") or 0).strip()
            if "," in tutar_ham and "." in tutar_ham:
                tutar_ham = tutar_ham.replace(".", "").replace(",", ".")
            elif "," in tutar_ham:
                tutar_ham = tutar_ham.replace(",", ".")
            tutar = _yuvarla(max(0.0, float(tutar_ham)))
        except ValueError:
            tutar = 0.0
        if tutar <= 0:
            continue
        ft = str(k.get("faiz_turu") or "yasal").strip().lower()
        if ft not in ("yasal", "mevduat", "ticari_avans", "yok"):
            ft = "yasal"
        fb = tarih_tr(tarih_coz(k.get("faiz_baslangic"))) or ""
        if not fb and kod in ("7188", "8709", "8732", "8960") and karar_tarihi and ft != "yok":
            fb = karar_tarihi
        import uyap_v129 as _VP
        _kp = _VP.x32_para_norm(k.get("para_birimi") or k.get("para") or "")
        kalemler.append({
            **({"para_birimi": _kp} if _kp and _kp != "TL" else {}),
            "taraf": taraf, "tur_kodu": kod, "ad": ad, "tutar": tutar,
            "brut_mu": bool(k.get("brut_mu")), "faiz_turu": ft,
            "faiz_baslangic": fb, "aciklama": str(k.get("aciklama") or "").strip(),
            "faiz_donem_notu": str(k.get("faiz_donem_notu") or "").strip(),
        })

    if not islah_tarihi:
        islah_tarihi = _islah_tarihi_bul(" ".join([ozet_notlar] + [x["ad"] + " " + x["aciklama"] + " " + x.get("faiz_donem_notu", "") for x in kalemler]))
    kalemler, bol_uyari = ilam_dava_islah_bol(kalemler, dava_tarihi, islah_tarihi)
    for u in bol_uyari:
        if u not in okunamayan:
            okunamayan.append(u)

    kes = kesinlesme_kontrol(
        dava_turu=dava_turu, mahkeme=mahkeme,
        aciklama=" ".join([ozet_notlar, str(ham.get("kesinlesme_nedeni") or ""), " ".join(x["ad"] + " " + x["aciklama"] for x in kalemler)]),
        kesinlesme_serhi_var=kes_serh, kesinlesme_tarihi=kes_tarih,
        ai_gerektirir=bool(ham.get("kesinlesme_gerektirir")), ai_neden=str(ham.get("kesinlesme_nedeni") or ""),
    )

    return {
        "hukum_sonucu": str(ham.get("hukum_sonucu") or "").strip(),
        "itirazin_iptali_mi": bool(ham.get("itirazin_iptali_mi") or str(ham.get("tazminat_ilam_turu") or "") in ("67", "170", "68a", "169a", "72")),
        "takip_icra_dairesi": str(ham.get("takip_icra_dairesi") or "").strip(),
        "takip_dosya_no": str(ham.get("takip_dosya_no") or "").strip(),
        **_v132_norm(ham),
        "tazminat_lehine": str(ham.get("tazminat_lehine") or "").strip(),
        "tazminat_turu": str(ham.get("tazminat_turu") or "").strip(),
        "mahkeme": mahkeme, "esas_no": esas_no, "karar_no": karar_no,
        "karar_tarihi": karar_tarihi, "dava_tarihi": dava_tarihi, "dava_turu": dava_turu,
        "kesinlesme_serhi_var": kes_serh, "kesinlesme_tarihi": kes_tarih, "kesinlesme": kes,
        "islah_tarihi": islah_tarihi,
        "davaci": _taraf_norm(_taraf_ham_sec(ham, "davaci", "davacilar")),
        "davaci_vekilleri": _vekil_listesi_norm(_vekil_ham_sec(ham, "davaci_vekilleri", "davaci_vekili")),
        "davali": _taraf_norm(_taraf_ham_sec(ham, "davali", "davalilar")),
        "davali_vekilleri": _vekil_listesi_norm(_vekil_ham_sec(ham, "davali_vekilleri", "davali_vekili")),
        "kalemler": kalemler, "ozet_notlar": ozet_notlar,
        "okunamayan_alanlar": okunamayan,
    }


def pdf_metin_cikar(veri: bytes, dosya_adi: str = "") -> Tuple[str, List[Tuple[str, bytes]]]:
    ext = Path(dosya_adi).suffix.lower()
    metin = ""
    gorseller: List[Tuple[str, bytes]] = []
    import uyap_v130 as _V130
    gorseller = _V130.GorselListesi()
    try:
        import uyap_v129 as _V129
        if _V129.udf_mi(veri, dosya_adi):
            r_udf = _V129.udf_metin_cikar(veri)
            return r_udf.get("metin", ""), []
    except Exception:
        pass
    if ext == ".pdf" or veri[:4] == b"%PDF":
        try:
            try:
                import pymupdf as fitz
            except ImportError:
                import fitz
            doc = fitz.open(stream=veri, filetype="pdf")
            sayfalar = [doc[i].get_text("text") for i in range(min(len(doc), 25))]
            metin = "\n".join(sayfalar).strip()
            # v1.13.0: sayfa görüntüleri her zaman hazırlanır; Gemini'ye hem metin hem görüntü verilir
            # (taranmış/fotoğraf sayfalarda eksik metin katmanı olsa bile hüküm kalemleri görüntüden okunur).
            for i in range(min(len(doc), 25)):
                pix = doc[i].get_pixmap(dpi=150)
                gorseller.append(("image/png", pix.tobytes("png")))
                if _V130.sayfa_metinli(sayfalar[i]):
                    gorseller.metinli_indeksler.add(i)
            doc.close()
        except Exception as e:
            log.warning("PyMuPDF ilam okuma hatası: %s", e)
            if metin and len(metin) >= 40 and all(_V130.sayfa_metinli(x) for x in locals().get("sayfalar", [""])):
                pass
            elif metin:
                # Karma PDF kısmen işlenemediyse ham belgeyi gönderme.
                raise
            else:
                gorseller.append(("application/pdf", veri))
    else:
        mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
        gorseller.append((mime, veri))
    return metin, gorseller


# ===== v1.13.0: Gemini anahtarı ve canlı doğrulanmış model listesi =====
# Anahtar içe aktarma (import) anında ÖNBELLEĞE ALINMAZ; her çağrıda yeniden okunur.
GEMINI_OCR_MODELLER = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest", "gemini-3-flash-preview"]


def _ayarlar_gemini_key() -> str:
    """Ayarlar / Vekil / API ekranından kaydedilen Gemini anahtarını ayarlar.json'dan okur (asla loglanmaz)."""
    try:
        if os.name == "nt":
            kok = Path(os.environ.get("APPDATA") or Path.home()) / "UYAP-XML-Kolay-Icra"
        else:
            kok = Path.home() / ".uyap-xml-kolay-icra"
        yol = kok / "ayarlar.json"
        if yol.exists():
            d = json.loads(yol.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return str(d.get("gemini_api_key") or "").strip()
    except Exception:
        pass
    return ""


def gemini_anahtar_bul(api_key: Optional[str] = None) -> str:
    k = str(api_key or "").strip()
    if k:
        return k
    # Ayarlar ekranına kaydedilen anahtar önceliklidir (kullanıcının en son girdiği anahtar).
    k = _ayarlar_gemini_key()
    if k:
        return k
    return str(os.environ.get("GEMINI_API_KEY") or "").strip()


def gemini_hata_acikla(hatalar: List[str]) -> str:
    """Model denemelerinden kalan hataları kullanıcıya gösterilecek kısa Türkçe nedene çevirir."""
    t = " | ".join(hatalar)
    kodlar = sorted(set(re.findall(r"HTTP (\d{3})", t)))
    if "zaman aşımı" in t or "Timeout" in t or "timed out" in t:
        neden = "zaman aşımı / bağlantı yavaş"
    elif "429" in kodlar:
        neden = "HTTP 429 / kota veya yoğunluk"
    elif "401" in kodlar or "403" in kodlar or "400" in kodlar:
        neden = "HTTP " + "/".join(k for k in kodlar if k in ("400", "401", "403")) + " / anahtar geçersiz veya yetkisiz olabilir"
    elif kodlar and all(k == "404" for k in kodlar):
        neden = "HTTP 404 / model bulunamadı"
    elif kodlar:
        neden = "HTTP " + "/".join(kodlar)
    elif "bağlantı" in t or "Connection" in t:
        neden = "bağlantı hatası"
    else:
        neden = "yanıt çözümlenemedi"
    return neden


def gemini_json_istek(parts: List[Dict[str, Any]], api_key: str, timeout: int = 90) -> Tuple[Optional[Dict[str, Any]], str, str]:
    """Gemini'ye JSON yanıtlı istek atar; model listesini sırayla dener. Dönüş: (json, model, hata_nedeni)."""
    import requests
    hatalar: List[str] = []
    govde = {"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"}}
    for model in GEMINI_OCR_MODELLER:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for deneme in range(2):
            try:
                resp = requests.post(url, json=govde, headers={"x-goog-api-key": api_key}, timeout=timeout)
            except requests.Timeout:
                hatalar.append(f"{model}: zaman aşımı")
                break
            except requests.RequestException as e:
                hatalar.append(f"{model}: bağlantı hatası ({type(e).__name__})")
                time.sleep(1.0)
                continue
            if resp.status_code == 200:
                try:
                    j = resp.json()
                    cands = j.get("candidates") or []
                    txt = "".join(pp.get("text", "") for pp in ((cands[0].get("content") or {}).get("parts") or [])).strip() if cands else ""
                    fence = chr(96) * 3
                    txt = re.sub(r"^" + fence + r"(?:json)?\s*|\s*" + fence + r"$", "", txt).strip()
                    try:
                        ham = json.loads(txt)
                    except Exception:
                        a, b = txt.find("{"), txt.rfind("}")
                        ham = json.loads(txt[a:b + 1]) if a >= 0 and b > a else None
                    if isinstance(ham, dict):
                        return ham, model, ""
                    hatalar.append(f"{model}: yanıt çözümlenemedi")
                except Exception:
                    hatalar.append(f"{model}: yanıt çözümlenemedi")
                break
            hatalar.append(f"{model}: HTTP {resp.status_code}")
            if resp.status_code in (429, 500, 502, 503, 504) and deneme == 0:
                time.sleep(1.5)
                continue
            break
    neden = gemini_hata_acikla(hatalar)
    log.warning("Gemini okuma başarısız (%s): %s", neden, "; ".join(hatalar).replace(api_key, "***"))
    return None, "", neden


def _ilam_metin_yedek(metin: str, neden: str = "") -> Dict[str, Any]:
    m_mah = re.search(r"([A-ZÇĞİÖŞÜ0-9.\s]{4,80}MAHKEMESİ)", metin)
    m_esas = re.search(r"ESAS\s*NO\s*[:\-]?\s*(\d{4}\s*/\s*\d+)", metin, re.I)
    m_karar = re.search(r"KARAR\s*NO\s*[:\-]?\s*(\d{4}\s*/\s*\d+)", metin, re.I)
    m_kt = re.search(r"KARAR\s*TARİHİ\s*[:\-]?\s*(\d{1,2}[./]\d{1,2}[./]\d{4})", metin, re.I)
    m_dt = re.search(r"DAVA\s*TARİHİ\s*[:\-]?\s*(\d{1,2}[./]\d{1,2}[./]\d{4})", metin, re.I)
    m_tur = re.search(r"DAVA\s*[:\-]\s*([^\n]{3,100})", metin, re.I)
    vekiller = re.findall(r"VEKİLİ\s*[:\-]\s*(?:Av\.?\s*)?([A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜa-zçğıöşü\s\.]{3,60})", metin)
    dv_v = [{"ad_soyad": vekiller[0].strip(), "baro_sicil": "", "adres": ""}] if len(vekiller) >= 1 else []
    dl_v = [{"ad_soyad": vekiller[1].strip(), "baro_sicil": "", "adres": ""}] if len(vekiller) >= 2 else []
    k_txt = kesinlesme_kontrol(dava_turu=m_tur.group(1).strip() if m_tur else "", mahkeme=m_mah.group(1).strip() if m_mah else "", aciklama=metin[:8000])
    return {
        "mahkeme": m_mah.group(1).strip() if m_mah else "",
        "esas_no": re.sub(r"\s+", "", m_esas.group(1)) if m_esas else "",
        "karar_no": re.sub(r"\s+", "", m_karar.group(1)) if m_karar else "",
        "karar_tarihi": m_kt.group(1).replace(".", "/") if m_kt else "",
        "dava_tarihi": m_dt.group(1).replace(".", "/") if m_dt else "",
        "dava_turu": m_tur.group(1).strip() if m_tur else "",
        "kesinlesme_serhi_var": bool(re.search(r"kesinleşme\s+şerhi|kesinleşmiştir", metin, re.I)),
        "kesinlesme_tarihi": "",
        "kesinlesme_gerektirir": bool(k_txt["gerektirir"]),
        "kesinlesme_nedeni": k_txt["neden"],
        "davaci": {}, "davaci_vekilleri": dv_v,
        "davali": {}, "davali_vekilleri": dl_v,
        "kalemler": [],
        "ozet_notlar": neden or "Gemini anahtarı bulunamadığı için yalnızca temel başlık bilgileri metinden okundu; hüküm kalemlerini aşağıdan ekleyebilirsiniz.",
    }


def capraz_karsilastir(g: Dict[str, Any], q: Dict[str, Any]) -> Dict[str, Any]:
    farklar: List[str] = []
    norm = lambda s: re.sub(r"\s+", " ", str(s or "").strip().upper())
    for alan, ad in [("esas_no", "Esas No"), ("karar_no", "Karar No"), ("karar_tarihi", "Karar Tarihi")]:
        if norm(g.get(alan)) != norm(q.get(alan)) and (g.get(alan) or q.get(alan)):
            farklar.append(f"{ad}: Gemini={g.get(alan) or '-'} | Qwen={q.get(alan) or '-'}")
    gk = bool((g.get("kesinlesme") or {}).get("gerektirir"))
    qk = bool((q.get("kesinlesme") or {}).get("gerektirir"))
    if gk != qk:
        farklar.append(f"Kesinleşme Şartı: Gemini={'Gerekli' if gk else 'Gerekmez'} | Qwen={'Gerekli' if qk else 'Gerekmez'}")
    for tk, tad in [("davaci", "Davacı"), ("davali", "Davalı")]:
        ga, qa = norm((g.get(tk) or {}).get("ad")), norm((q.get(tk) or {}).get("ad"))
        if ga != qa and (ga or qa):
            farklar.append(f"{tad}: Gemini={ga or '-'} | Qwen={qa or '-'}")
    for vk, vad in [("davaci_vekilleri", "Davacı Vekili"), ("davali_vekilleri", "Davalı Vekili")]:
        gv = ", ".join(norm(x.get("ad_soyad")) for x in (g.get(vk) or []))
        qv = ", ".join(norm(x.get("ad_soyad")) for x in (q.get(vk) or []))
        if gv != qv and (gv or qv):
            farklar.append(f"{vad}: Gemini={gv or '-'} | Qwen={qv or '-'}")

    gk_list = sorted(g.get("kalemler") or [], key=lambda x: (x.get("taraf", ""), x.get("tur_kodu", ""), round(float(x.get("tutar") or 0), 2)))
    qk_list = sorted(q.get("kalemler") or [], key=lambda x: (x.get("taraf", ""), x.get("tur_kodu", ""), round(float(x.get("tutar") or 0), 2)))
    if len(gk_list) != len(qk_list):
        farklar.append(f"Kalem sayısı: Gemini={len(gk_list)} | Qwen={len(qk_list)}")
    else:
        for idx, (a, b) in enumerate(zip(gk_list, qk_list), start=1):
            if a.get("taraf") != b.get("taraf") or abs(float(a.get("tutar", 0)) - float(b.get("tutar", 0))) > 0.01:
                farklar.append(f"Kalem {idx} ({a.get('ad')}): Gemini={a.get('taraf')} {a.get('tutar')} TL | Qwen={b.get('taraf')} {b.get('tutar')} TL")
            elif a.get("faiz_turu") != b.get("faiz_turu") or a.get("faiz_baslangic") != b.get("faiz_baslangic"):
                farklar.append(f"Kalem {idx} ({a.get('ad')}) faiz: Gemini={a.get('faiz_turu')} {a.get('faiz_baslangic')} | Qwen={b.get('faiz_turu')} {b.get('faiz_baslangic')}")

    if not farklar:
        return {"durum": "mutabik", "rozet": "✅ Gemini ve Qwen tam mutabık", "farklar": []}
    return {"durum": "farkli", "rozet": f"⚠️ Gemini ve Qwen arasında {len(farklar)} fark bulundu", "farklar": farklar}


# ===== v1.3.1: OpenRouter ücretsiz model yönetimi (ölü model göçü + 404/429/503 yedeği) =====
# OpenRouter'da şu an aktif "qwen/...:free" modeli yok (qwen/qwen3-235b-a22b:free 9 Ekim 2026'da kaldırıldı, HTTP 404).
# Ücretsiz çapraz teyit için OpenRouter'ın ücretsiz yönlendiricisi (openrouter/free) ve canlı doğrulanmış ücretsiz modeller kullanılır.
OPENROUTER_VARSAYILAN_MODEL = "openrouter/free"
OPENROUTER_YEDEK_MODELLER = ["openrouter/free", "nvidia/nemotron-3.5-lightning:free", "nvidia/nemotron-3.5-super-vl:free", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"]
OPENROUTER_OLU_MODELLER = {"qwen/qwen3-235b-a22b:free", "qwen/qwen-2.5-72b-instruct:free", "qwen/qwen3-235b-a22b"}
OPENROUTER_YEDEK_KODLARI = {404, 408, 429, 500, 502, 503, 504}


def openrouter_model_gocur(model: str, endpoint: str) -> str:
    """OpenRouter'da kayıtlı ölü/boş ücretsiz Qwen model adını çalışan ücretsiz modele çevirir."""
    m = str(model or "").strip()
    if "openrouter.ai" in str(endpoint or "") and (not m or m in OPENROUTER_OLU_MODELLER):
        return OPENROUTER_VARSAYILAN_MODEL
    return m


def openrouter_aday_modeller(model: str, endpoint: str) -> List[str]:
    m = openrouter_model_gocur(model, endpoint) or OPENROUTER_VARSAYILAN_MODEL
    adaylar = [m]
    if "openrouter.ai" in str(endpoint or ""):
        for y in OPENROUTER_YEDEK_MODELLER:
            if y not in adaylar:
                adaylar.append(y)
    return adaylar


def qwen_capraz_oku(metin: str, qwen_ayar: Optional[Dict[str, Any]]) -> Tuple[Optional[Dict[str, Any]], str, str]:
    if not qwen_ayar or not qwen_ayar.get("aktif") or not qwen_ayar.get("api_key"):
        return None, "kapali", ""
    if not metin or len(metin.strip()) < 40:
        return None, "hata", "PDF metni çıkarılamadığı için metin tabanlı Qwen çapraz teyidi atlandı."
    endpoint = str(qwen_ayar.get("endpoint") or "https://openrouter.ai/api/v1/chat/completions").strip()
    model = str(qwen_ayar.get("model") or OPENROUTER_VARSAYILAN_MODEL).strip()
    api_key = str(qwen_ayar.get("api_key") or "").strip()
    modeller = openrouter_aday_modeller(model, endpoint)

    import requests
    import uyap_v130 as _V130
    _q_metin, _q_harita = _V130.maskele(metin)
    son_hata = ""
    for m in modeller:
        try:
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            if "openrouter.ai" in endpoint:
                headers["HTTP-Referer"] = "https://avast197942.github.io/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/"
                headers["X-Title"] = "UYAP-XML Kolay Icra Takip"
            body = {
                "model": m, "temperature": 0.0,
                "messages": [
                    {"role": "system", "content": ILAM_GEMINI_ISTEM + "\n\n" + _V130.ISTEM},
                    {"role": "user", "content": "MAHKEME KARARI METNİ:\n" + _q_metin},
                ],
            }
            resp = requests.post(endpoint, headers=headers, json=body, timeout=60)
            if resp.status_code == 200:
                try:
                    txt = resp.json()["choices"][0]["message"]["content"].strip()
                except Exception:
                    son_hata = "yanıt okunamadı"
                    continue
                fence = chr(96) * 3
                txt = re.sub(r"^" + fence + r"(?:json)?\s*|\s*" + fence + r"$", "", txt)
                m_json = re.search(r"\{[\s\S]*\}", txt)
                if m_json:
                    txt = m_json.group(0)
                try:
                    ham = json.loads(txt)
                except Exception:
                    son_hata = "JSON çözülemedi"
                    continue
                kullanilan = m
                try:
                    kullanilan = str(resp.json().get("model") or m)
                except Exception:
                    pass
                ham, _q_eksik = _V130.coz(ham, _q_harita)
                if _q_eksik and isinstance(ham, dict):
                    ham["okunamayan_alanlar"] = (ham.get("okunamayan_alanlar") if isinstance(ham.get("okunamayan_alanlar"), list) else []) + ["Okunamadı / Doğrula: " + x for x in _q_eksik]
                return ilam_sonuc_normalize(ham), f"qwen ({kullanilan})", ""
            son_hata = f"HTTP {resp.status_code}"
            if resp.status_code not in OPENROUTER_YEDEK_KODLARI:
                break
        except Exception as e:
            son_hata = str(e)
            log.warning("Qwen çapraz teyit hatası (%s): %s", m, e)
    return None, "hata", f"Qwen çapraz teyidi tamamlanamadı ({son_hata})."


def ilam_belge_oku(
    veri: bytes,
    dosya_adi: str,
    gemini_anahtar: Optional[str] = None,
    qwen_ayar: Optional[Dict[str, Any]] = None,
    kayitli_avukatlar: Optional[List[Any]] = None,
    yapay_zekasiz: bool = False,
) -> Dict[str, Any]:
    import uyap_v129 as _V129
    metin, gorseller = pdf_metin_cikar(veri, dosya_adi)
    yerel_v129 = _V129.yerel_ilam_cikar(metin) if metin else {}
    ham = None
    kaynak = "yerel_yapay_zekasiz" if yapay_zekasiz else "metin_yedek"
    gemini_anahtar = None if yapay_zekasiz else gemini_anahtar_bul(gemini_anahtar)
    gemini_neden = ""
    maske_harita: Dict[str, str] = {}
    cozulmeyen_maske: List[str] = []
    gorsel_maskelenemez = False
    if gemini_anahtar and not yapay_zekasiz:
        import uyap_v130 as _V130
        parts: List[Dict[str, Any]] = [{"text": ILAM_GEMINI_ISTEM}]
        if metin and len(metin) >= 40:
            maskeli_metin, maske_harita = _V130.maskele(metin, kayitli=kayitli_avukatlar if kayitli_avukatlar is not None else None)
            parts[0] = {"text": ILAM_GEMINI_ISTEM + "\n\n" + _V130.ISTEM}
            parts.append({"text": "MAHKEME KARARI METİN KATMANI (maskeli; belirteçleri aynen koru):\n" + maskeli_metin})
        _giden = _V130.gonderilecek_gorseller(gorseller[:25]) if metin and len(metin) >= 40 else gorseller[:25]
        for mime, raw in _giden:
            parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(raw).decode("ascii")}})
            gorsel_maskelenemez = True
        try:
            ham, model, gemini_neden = gemini_json_istek(parts, gemini_anahtar)
        except Exception as e:
            ham, model, gemini_neden = None, "", f"beklenmeyen hata ({type(e).__name__})"
            log.warning("Gemini ilam okuma hatası: %s", type(e).__name__)
        if isinstance(ham, dict):
            if maske_harita or (metin and len(metin) >= 40):
                ham, cozulmeyen_maske = _V130.coz(ham, maske_harita)
            kaynak = f"gemini_maskeli ({model})" if maske_harita else f"gemini ({model})"
        else:
            ham = None
    elif yapay_zekasiz and yerel_v129:
        ham = dict(yerel_v129)

    if not isinstance(ham, dict):
        if not gemini_anahtar:
            neden = ""
        else:
            neden = (f"Gemini yanıt vermedi ({gemini_neden or 'bilinmeyen neden'}); anahtarınız kayıtlı ancak Gemini okuması tamamlanamadı. "
                     "Yalnızca temel başlık bilgileri metinden okundu; hüküm kalemlerini aşağıdan ekleyebilir veya biraz sonra tekrar deneyebilirsiniz.")
        ham = _ilam_metin_yedek(metin, neden)
    sonuc = ilam_sonuc_normalize(ham)
    sonuc["okuma_kaynak"] = kaynak
    ilam_metin_ile_tamamla(sonuc, metin)
    if not sonuc.get("itirazin_iptali_mi") and yerel_v129.get("itirazin_iptali_mi"):
        sonuc["itirazin_iptali_mi"] = True

    q_sonuc, q_kaynak, q_hata = (None, '', '') if yapay_zekasiz else qwen_capraz_oku(metin, qwen_ayar)
    if q_sonuc is not None:
        teyit = capraz_karsilastir(sonuc, q_sonuc)
        teyit["model"] = q_kaynak
        sonuc["capraz_teyit"] = teyit
    elif q_kaynak == "hata":
        sonuc["capraz_teyit"] = {"durum": "hata", "rozet": "⚠️ Qwen çapraz teyidi yapılamadı", "farklar": [q_hata]}
    else:
        sonuc["capraz_teyit"] = {"durum": "kapali", "rozet": "", "farklar": []}

    sonuc["yapay_zekasiz"] = bool(yapay_zekasiz)
    sonuc["maske_uygulandi"] = bool(maske_harita)
    sonuc["gorsel_maskelenemez_uyari"] = bool(gorsel_maskelenemez)
    if cozulmeyen_maske:
        sonuc.setdefault("okunamayan_alanlar", []).extend(["Okunamadı / Doğrula: " + str(x) for x in cozulmeyen_maske])
        sonuc["maske_cozulmeyen"] = list(cozulmeyen_maske)
    for _fk in ("hukum_sonucu", "itirazin_iptali_mi", "takip_icra_dairesi", "takip_dosya_no",
                "tazminat_lehine", "tazminat_turu", "tazminat_tutar", "iptal_edilen_tutar"):
        if not sonuc.get(_fk) and yerel_v129.get(_fk):
            sonuc[_fk] = yerel_v129[_fk]
    if not sonuc.get("kalemler") and yerel_v129.get("kalemler"):
        sonuc["kalemler"] = yerel_v129["kalemler"]
    if kayitli_avukatlar:
        sonuc = _V129.ilam_taraf_tespit_ve_filtrele(sonuc, kayitli_avukatlar)
    if sonuc.get("itirazin_iptali_mi"):
        sonuc = _V129.v132_ilam_uygula(sonuc, yerel_v129)
    sonuc = _V129.x32_genel_sonuc(sonuc, metin)
    try:
        import uyap_v139 as _V139
        sonuc = _V139.tazminat_kodu_uygula(sonuc, metin)
    except Exception as _e139:
        log.warning("v1.39 tazminat kodu atlandı: %s", type(_e139).__name__)
    try:
        import uyap_v138 as _V138
        sonuc = _V138.coklu_taraflar(sonuc, ham, yerel_v129, metin)
    except Exception as _e138:
        log.warning("v1.38 çoklu taraf çıkarımı atlandı: %s", type(_e138).__name__)
    try:
        import uyap_v135 as _V135
        sonuc["v135_uets"] = _V135.uets_eslestir(metin or "", sonuc)
    except Exception:
        pass
    return sonuc



_KALEM_ADLARI = ["Kıdem Tazminatı", "İhbar Tazminatı", "Fazla Mesai", "UBGT", "Ulusal Bayram", "Yıllık İzin", "Hafta Tatili", "Ücret Alacağı", "Vekalet Ücreti", "Vekâlet Ücreti", "Yargılama Gider", "Maddi Tazminat", "Manevi Tazminat", "Asıl Alacak"]


def ilam_metin_ile_tamamla(sonuc: Dict[str, Any], metin: str) -> Dict[str, Any]:
    """v1.15.0: Gemini'nin boş bıraktığı davacı/davalı/vekil ve ıslah tarihini kararın metin katmanından tamamlar;
    metindeki dava/ıslah bölünmesini deterministik olarak uygular. Tahmin yapmaz."""
    if not metin or len(metin) < 20:
        return sonuc
    for anahtar, vk, etiket in (("davaci", "davaci_vekilleri", r"DAVACI(?:LAR)?"), ("davali", "davali_vekilleri", r"DAVALI(?:LAR)?")):
        t = _taraf_metinden(metin, etiket)
        if not t:
            continue
        hedef = sonuc.get(anahtar) or {}
        if not str(hedef.get("ad") or "").strip() and t.get("ad"):
            hedef["ad"] = t["ad"]
        elif t.get("ad") and hedef.get("ad") and hedef["ad"] != t["ad"]:
            import difflib
            if difflib.SequenceMatcher(None, str(hedef["ad"]).upper(), t["ad"].upper()).ratio() >= 0.9:
                hedef["ad"] = t["ad"]
        ad_ayni = re.sub(r"\W", "", str(hedef.get("ad") or "").upper())[:12] == re.sub(r"\W", "", t.get("ad", "").upper())[:12]
        if ad_ayni:
            if not hedef.get("kimlik") and t.get("kimlik"):
                hedef["kimlik"] = t["kimlik"]
            if not hedef.get("mersis") and len(t.get("kimlik") or "") == 16:
                hedef["mersis"] = t["kimlik"]
            mu_u = re.search(r"\d{5}-\d{5}-\d{5}", str(hedef.get("uets") or ""))
            hedef["uets"] = mu_u.group(0) if mu_u else (t.get("uets") or "")
            kim = re.sub(r"\D", "", str(hedef.get("kimlik") or ""))
            if len(kim) == 16 or hedef.get("mersis") or any(w in str(hedef.get("ad") or "").upper() for w in ("LİMİTED", "LTD", "A.Ş", "ANONİM", "ŞİRKET", "KOOPERAT")):
                hedef["tip"] = "kurum"
        sonuc[anahtar] = hedef
        if t.get("vekil_ad") and not (sonuc.get(vk) or []):
            sonuc[vk] = [{"ad_soyad": t["vekil_ad"], "baro_sicil": "", "adres": "", "uets": t.get("vekil_uets", "")}]
        for vv in (sonuc.get(vk) or []):
            mu_u = re.search(r"\d{5}-\d{5}-\d{5}", str(vv.get("uets") or ""))
            if mu_u:
                vv["uets"] = mu_u.group(0)
            elif t.get("vekil_uets") and vv is sonuc[vk][0]:
                vv["uets"] = t["vekil_uets"]
    if not sonuc.get("islah_tarihi"):
        it = _islah_tarihi_bul(metin)
        if it:
            sonuc["islah_tarihi"] = it
    for k in sonuc.get("kalemler") or []:
        if "(Islah Tarihinden)" in str(k.get("ad")) and not str(k.get("faiz_baslangic") or "").strip() and sonuc.get("islah_tarihi"):
            k["faiz_baslangic"] = sonuc["islah_tarihi"]
            k["faiz_donem_notu"] = f"Islah tarihinden ({sonuc['islah_tarihi']}) itibaren"
    kalemler = sonuc.get("kalemler") or []
    yeni = []
    uyarilar = []
    for k in kalemler:
        ad = str(k.get("ad") or "")
        if re.search(r"\((?:Dava|Islah|Temerrüt) Tarihinden\)", ad, re.I):
            yeni.append(k); continue
        temel = re.sub(r"\s*\(.*?\)\s*", " ", ad).strip()
        anahtar_kelime = " ".join(temel.split()[:2])
        bolundu = False
        if anahtar_kelime and len(anahtar_kelime) >= 4:
            for m in re.finditer(re.escape(anahtar_kelime), metin, re.I):
                cumle = metin[m.start(): m.start() + 600].replace("\n", " ")
                # yalnızca bu kalemin kendi hüküm cümlesi: sonraki "3-" gibi bent numarasında veya başka kalem adında kes
                kes = re.search(r"[,;.]\s*\d{1,2}\s*[-)]\s*|[;]\s", cumle[len(anahtar_kelime):])
                if kes:
                    cumle = cumle[: len(anahtar_kelime) + kes.start() + 1]
                for baska in _KALEM_ADLARI:
                    if baska.lower() in anahtar_kelime.lower():
                        continue
                    mb = re.search(re.escape(baska), cumle[len(anahtar_kelime):], re.I)
                    if mb:
                        cumle = cumle[: len(anahtar_kelime) + mb.start()]
                if re.search(_ISLAH_RX + r"\s+tarih", cumle, re.I) and re.search(_DAVA_RX, cumle, re.I):
                    deneme, uy = ilam_dava_islah_bol([dict(k, aciklama=cumle, faiz_donem_notu="", _metin_tamamlama=True)], sonuc.get("dava_tarihi", ""), sonuc.get("islah_tarihi", ""))
                    if len(deneme) == 2:
                        yeni.extend(deneme); uyarilar.extend(uy); bolundu = True
                        break
        if not bolundu:
            yeni.append(k)
    sonuc["kalemler"], uy2 = ilam_dava_islah_bol(yeni, sonuc.get("dava_tarihi", ""), sonuc.get("islah_tarihi", ""))
    ok = sonuc.setdefault("okunamayan_alanlar", [])
    for u in uyarilar + uy2:
        if u not in ok:
            ok.append(u)
    if sonuc.get("islah_tarihi"):
        ok[:] = [x for x in ok if "Islah tarihi kararda geçmiyor" not in x]
    for k in sonuc["kalemler"]:
        if "(Islah Tarihinden)" in str(k.get("ad")) and not k.get("faiz_baslangic"):
            u = "Islah tarihi kararda geçmiyor — lütfen elle girin"
            if u not in ok:
                ok.append(u)
    return sonuc
