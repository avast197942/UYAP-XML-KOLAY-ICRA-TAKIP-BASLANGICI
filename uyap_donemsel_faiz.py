# -*- coding: utf-8 -*-
"""
Dönemsel (kademeli) faiz motoru — Masaüstü v1.16.0 / Mobil PWA v16 ile birebir aynı algoritma.
- Kanuni (yasal) faiz, 3095 s.K. m.1:
    01.01.2006–31.05.2024 %9 · 01.06.2024–30.07.2026 %24 (8485 s. CB Kararı)
    31.07.2026'dan itibaren (7589 s.K. m.10): önceki yılın 31 Aralık reeskont oranı × %80;
    30 Haziran reeskontu yılbaşından 5 puan veya daha fazla farklıysa 1 Temmuz'dan itibaren o oran × %80.
- Ticari temerrüt / avans faizi, 3095 s.K. m.2/2 (UYAP faiz modülü ile aynı):
    her 31 Aralık gününden itibaren o gün geçerli TCMB kısa vadeli avans oranı;
    30 Haziran avans oranı önceki 31 Aralık oranından 5 puan veya daha fazla farklıysa
    30 Haziran'dan itibaren 30 Haziran oranı.
- En yüksek mevduat faizi (TP.TRY.MT04.S): Yargıtay yıllık devre yöntemi.
- Her zaman BASİT faiz: anapara × oran × gün / 365; dönem faizi kuruşa yuvarlanır, faize faiz işlemez.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple

YIL_GUN = 365

YASAL_SABIT_DONEMLER: List[Tuple[date, float]] = [
    (date(2006, 1, 1), 9.0),
    (date(2024, 6, 1), 24.0),
]
YASAL_FORMUL_BASLANGIC = date(2026, 7, 31)

TCMB_YEDEK: List[Tuple[date, float, float]] = [
    (date(1990, 1, 1), 40.0, 45.0), (date(1990, 9, 20), 43.0, 48.25), (date(1990, 11, 23), 45.0, 50.75),
    (date(1991, 2, 15), 48.0, 54.5), (date(1994, 1, 27), 56.0, 65.0), (date(1994, 4, 21), 79.0, 98.0),
    (date(1994, 7, 12), 70.0, 85.0), (date(1994, 7, 27), 63.0, 75.0), (date(1994, 10, 1), 55.0, 64.0),
    (date(1995, 6, 10), 52.0, 60.0), (date(1995, 8, 1), 50.0, 57.0), (date(1997, 8, 2), 67.0, 80.0),
    (date(1999, 12, 30), 60.0, 70.0), (date(2002, 5, 17), 55.0, 64.0), (date(2003, 6, 14), 50.0, 57.0),
    (date(2003, 10, 8), 43.0, 48.0), (date(2004, 6, 15), 38.0, 42.0), (date(2005, 1, 13), 32.0, 35.0),
    (date(2005, 5, 25), 28.0, 30.0), (date(2005, 12, 20), 23.0, 25.0), (date(2006, 12, 20), 27.0, 29.0),
    (date(2007, 12, 28), 25.0, 27.0), (date(2009, 4, 9), 19.0, 20.0), (date(2009, 6, 12), 18.0, 19.0),
    (date(2009, 12, 22), 15.0, 16.0), (date(2010, 12, 30), 14.0, 15.0), (date(2011, 12, 29), 17.0, 17.75),
    (date(2012, 6, 19), 16.0, 16.5), (date(2012, 12, 20), 13.5, 13.75), (date(2013, 6, 21), 9.5, 11.0),
    (date(2013, 12, 27), 10.25, 11.75), (date(2014, 12, 14), 9.0, 10.5), (date(2016, 12, 31), 8.75, 9.75),
    (date(2018, 6, 29), 18.5, 19.5), (date(2019, 10, 11), 17.25, 18.25), (date(2019, 12, 21), 12.75, 13.75),
    (date(2020, 6, 13), 9.0, 10.0), (date(2020, 12, 19), 15.75, 16.75), (date(2021, 12, 31), 14.75, 15.75),
    (date(2022, 12, 31), 9.75, 10.75), (date(2023, 6, 24), 15.75, 16.75), (date(2023, 9, 1), 25.75, 26.75),
    (date(2023, 9, 28), 30.75, 31.75), (date(2023, 11, 1), 35.75, 36.75), (date(2023, 12, 1), 40.75, 41.75),
    (date(2023, 12, 23), 43.25, 44.25), (date(2024, 4, 1), 50.75, 51.75), (date(2024, 12, 28), 48.25, 49.25),
    (date(2025, 3, 8), 43.25, 44.25), (date(2025, 9, 17), 41.25, 42.25), (date(2025, 12, 20), 38.75, 39.75),
    (date(2026, 12, 17), 36.75, 37.75),
]


def yuvarla(x: float) -> float:
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _oran_yuvarla(x: float) -> float:
    return float(Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def tarih_tr(d: Optional[date]) -> str:
    return d.strftime("%d/%m/%Y") if d else ""


def tarih_coz(s: Any) -> Optional[date]:
    if isinstance(s, datetime):
        return s.date()
    if isinstance(s, date):
        return s
    if not s:
        return None
    s = str(s).strip()
    for fmt in ("%d/%m/%Y", "%d.%m.%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def tcmb_satirlari(satirlar=None) -> List[Tuple[date, float, float]]:
    if not satirlar:
        try:
            import uyap_xml_uretici as U
            satirlar, _ = U.TCMB_API.faiz_tablosu_getir()
        except Exception:
            satirlar = None
    out = []
    for s in (satirlar or TCMB_YEDEK):
        t = tarih_coz(s[0])
        if t:
            out.append((t, float(s[1]), float(s[2])))
    out.sort(key=lambda x: x[0])
    return out or list(TCMB_YEDEK)


def _son(satirlar, sinir: date, idx: int) -> Optional[float]:
    u = [x for x in satirlar if x[0] <= sinir]
    return u[-1][idx] if u else None


def _birlestir(tablo):
    tablo = sorted(tablo, key=lambda x: x[0])
    out = []
    for t, o in tablo:
        if out and out[-1][0] == t:
            out[-1] = (t, o)
            continue
        if out and abs(out[-1][1] - o) < 1e-9:
            continue
        out.append((t, o))
    return out


def ticari_donem_tablosu(satirlar=None, son_yil: Optional[int] = None):
    sat = tcmb_satirlari(satirlar)
    son_yil = son_yil or (date.today().year + 1)
    tablo = []
    for Y in range(sat[0][0].year + 1, son_yil + 2):
        onc = _son(sat, date(Y - 1, 12, 31), 2)
        if onc is None:
            continue
        tablo.append((date(Y - 1, 12, 31), onc))
        haz = _son(sat, date(Y, 6, 30), 2)
        if haz is not None and abs(haz - onc) >= 5.0 - 1e-9:
            tablo.append((date(Y, 6, 30), haz))
    return _birlestir(tablo)


def yasal_donem_tablosu(satirlar=None, son_yil: Optional[int] = None):
    sat = tcmb_satirlari(satirlar)
    son_yil = son_yil or (date.today().year + 1)
    tablo = list(YASAL_SABIT_DONEMLER)
    onc = _son(sat, date(2025, 12, 31), 1)
    tablo.append((YASAL_FORMUL_BASLANGIC, _oran_yuvarla(onc * 0.8) if onc is not None else 31.0))
    for Y in range(2027, son_yil + 2):
        onc = _son(sat, date(Y - 1, 12, 31), 1)
        if onc is None:
            continue
        tablo.append((date(Y, 1, 1), _oran_yuvarla(onc * 0.8)))
        haz = _son(sat, date(Y, 6, 30), 1)
        if haz is not None and abs(haz - onc) >= 5.0 - 1e-9:
            tablo.append((date(Y, 7, 1), _oran_yuvarla(haz * 0.8)))
    return _birlestir(tablo)


def kademeli(anapara: float, bas, son, tablo, yontem: str) -> Dict[str, Any]:
    if anapara <= 0 or not bas or not son or bas >= son or not tablo:
        ref = son or bas
        uyg = [r for (t, r) in tablo if ref and t <= ref]
        return {"yontem": yontem, "anapara": yuvarla(max(0.0, anapara)), "dokum": [], "faiz": 0.0,
                "son_oran": (uyg[-1] if uyg else (tablo[0][1] if tablo else 0.0)), "gun": 0}
    dokum = []
    d = bas
    son_oran = tablo[-1][1]
    while d < son:
        uygun = [r for (t, r) in tablo if t <= d]
        o = uygun[-1] if uygun else tablo[0][1]
        son_oran = o
        sonraki = [t for (t, _) in tablo if t > d]
        d1 = min(son, sonraki[0]) if sonraki else son
        gun = (d1 - d).days
        f = yuvarla(anapara * o / 100.0 * gun / YIL_GUN)
        dokum.append({"bas": tarih_tr(d), "son": tarih_tr(d1), "gun": gun, "oran": o, "faiz": f})
        d = d1
    return {"yontem": yontem, "anapara": yuvarla(anapara), "dokum": dokum,
            "faiz": yuvarla(sum(x["faiz"] for x in dokum)), "son_oran": son_oran, "gun": (son - bas).days}


def sabit(anapara: float, bas, son, oran: float, etiket: str = "Sözleşmesel Sabit Faiz") -> Dict[str, Any]:
    if anapara <= 0 or not bas or not son or bas >= son:
        return {"yontem": "sabit", "etiket": etiket, "dokum": [], "faiz": 0.0, "son_oran": oran, "gun": 0}
    gun = (son - bas).days
    f = yuvarla(anapara * oran / 100.0 * gun / YIL_GUN)
    return {"yontem": "sabit", "etiket": etiket, "anapara": yuvarla(anapara), "gun": gun, "son_oran": oran, "faiz": f,
            "dokum": [{"bas": tarih_tr(bas), "son": tarih_tr(son), "gun": gun, "oran": oran, "faiz": f}]}


def _yil_ekle(d: date, n: int) -> date:
    try:
        return d.replace(year=d.year + n)
    except ValueError:
        return d.replace(year=d.year + n, day=28)


def mevduat_yillik_devre(anapara: float, bas, son, oranlar: Dict[str, float]) -> Dict[str, Any]:
    if anapara <= 0 or not bas or not son or bas >= son:
        return {"yontem": "yillik_devre", "dokum": [], "faiz": 0.0, "son_oran": 0.0, "gun": 0}
    aylar = sorted(oranlar)
    dokum = []
    son_oran = 0.0
    k = 0
    while True:
        d0 = _yil_ekle(bas, k)
        if d0 >= son:
            break
        d1 = min(_yil_ekle(bas, k + 1), son)
        ay = "%04d-%02d" % (d0.year, d0.month)
        if ay in oranlar:
            o = float(oranlar[ay])
        else:
            onc = [a for a in aylar if a <= ay]
            o = float(oranlar[onc[-1]]) if onc else float(oranlar[aylar[0]])
        son_oran = o
        gun = (d1 - d0).days
        f = yuvarla(anapara * o / 100.0 * gun / YIL_GUN)
        dokum.append({"devre": k + 1, "bas": tarih_tr(d0), "son": tarih_tr(d1), "gun": gun, "oran": o, "faiz": f})
        k += 1
    return {"yontem": "yillik_devre", "anapara": yuvarla(anapara), "dokum": dokum,
            "faiz": yuvarla(sum(x["faiz"] for x in dokum)), "son_oran": son_oran, "gun": (son - bas).days}


def hesapla(anapara: float, faiz_turu: str, bas: Any, son: Any, *, satirlar=None,
            mevduat_oranlar: Optional[Dict[str, float]] = None, sabit_oran: Optional[float] = None) -> Dict[str, Any]:
    ft = str(faiz_turu or "yasal").strip().lower()
    b, s = tarih_coz(bas), tarih_coz(son)
    if sabit_oran and sabit_oran > 0:
        return sabit(anapara, b, s, float(sabit_oran))
    if ft in ("yok", "none", ""):
        return {"yontem": "yok", "dokum": [], "faiz": 0.0, "son_oran": 0.0, "gun": 0}
    if ft == "mevduat":
        if mevduat_oranlar is None:
            try:
                import uyap_ilam_motor as IM
                mevduat_oranlar = IM.TcmbMevduatFaizi.getir()["oranlar"]
            except Exception:
                mevduat_oranlar = {"2021-01": 19.0}
        return mevduat_yillik_devre(anapara, b, s, mevduat_oranlar)
    if ft in ("ticari", "avans", "ticari_avans", "faizt00006", "faizt00005"):
        return kademeli(anapara, b, s, ticari_donem_tablosu(satirlar), "kademeli_ticari")
    return kademeli(anapara, b, s, yasal_donem_tablosu(satirlar), "kademeli_yasal")


def oran_tr(o: float) -> str:
    s = "%.2f" % float(o)
    return "%" + s.replace(".", ",")


def tl(x: float) -> str:
    s = "{:,.2f}".format(float(x))
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def dokum_metni(dokum, tl_goster: bool = True) -> str:
    parca = []
    for d in dokum or []:
        p = "%s–%s: %s (%s gün)" % (d["bas"], d["son"], oran_tr(d["oran"]), d["gun"])
        if tl_goster:
            p += " = %s TL" % tl(d["faiz"])
        parca.append(p)
    return " · ".join(parca)


def donem_aciklama(ad: str, d: Dict[str, Any]) -> str:
    return "%s İşlemiş Faizi (%s - %s · %s · %s gün)" % (ad, d["bas"], d["son"], oran_tr(d["oran"]), d["gun"])


def isleyecek_metni(son_oran: float, sabit_mi: bool = False) -> str:
    if sabit_mi:
        return "Sözleşmesel Sabit Faiz " + oran_tr(son_oran)
    return "değişen oranlarda (güncel: %s)" % oran_tr(son_oran)


# ==================== v1.17.0: Manuel İşlemiş Faiz sekmesi yardımcıları ====================
def manuel_alanlari_oku(k: Dict[str, Any]) -> Dict[str, Any]:
    """Kalem/evrak sözlüğünden manuel sekme alanlarını okur.
    faiz_secim: '' (otomatik) | ticari | yasal | mevduat | sabit | yok
    manuel_oran: sabit oran (%), manuel_islemis_faiz: elle girilen işlemiş faiz (TL)."""
    secim = str(k.get("faiz_secim") or "").strip().lower()
    if secim not in ("", "ticari", "ticari_avans", "yasal", "mevduat", "sabit", "yok"):
        secim = ""
    def _s(v):
        if v in (None, ""):
            return None
        try:
            t = str(v).strip().replace(" ", "")
            if "," in t:
                t = t.replace(".", "").replace(",", ".")
            return float(t)
        except ValueError:
            return None
    return {"secim": secim, "oran": _s(k.get("manuel_oran")), "tutar": _s(k.get("manuel_islemis_faiz"))}


def dokum_olcekle(dokum: List[Dict[str, Any]], hedef: float) -> List[Dict[str, Any]]:
    """Dönem satırlarını koruyarak toplamı elle girilen TL tutara oranlar."""
    hedef = yuvarla(max(0.0, float(hedef or 0)))
    dk = [dict(d) for d in (dokum or [])]
    if hedef <= 0:
        return []
    top = sum(float(d.get("faiz") or 0) for d in dk)
    if top <= 0:
        return dk
    yeni_top, son = 0.0, -1
    for i, d in enumerate(dk):
        d["faiz"] = yuvarla(float(d.get("faiz") or 0) * hedef / top)
        yeni_top += d["faiz"]
        if d["faiz"] > 0:
            son = i
    if son >= 0:
        dk[son]["faiz"] = yuvarla(dk[son]["faiz"] + hedef - yeni_top)
    return [d for d in dk if float(d.get("faiz") or 0) > 0]
