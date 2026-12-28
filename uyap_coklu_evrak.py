# -*- coding: utf-8 -*-
"""v1.23.0 — tek sayfada birden fazla bono/çek: istem kuralı, bant bölme, tekilleştirme."""
import io
import re
from datetime import datetime

COKLU_EVRAK_KURALI = """

ÖNEMLİ — TEK SAYFADA BİRDEN FAZLA BONO/ÇEK OLABİLİR!
- Her sayfayı yukarıdan aşağıya (üst, orta, alt) ve soldan sağa tara. Sayfadaki her ayrı bono veya çeki say (sayfa_evrak_sayisi).
- Bulduğun HER bono/çeki "senetler" dizisinde AYRI bir öğe olarak döndür. İlkini okuduktan sonra ASLA durma!
- Sıralı bonolar/çekler çoğu zaman AYNI borçlu, AYNI alacaklı, AYNI tutar ve AYNI tanzim tarihine sahiptir; yalnızca "vade" (ödeme günü) veya "cek_no" / senet no farklıdır. Vadesi, keşide/tanzim tarihi, çek no veya senet no farklı olan her evrakı AYRI listele!
- Aynı bono/çekin ön ve arka yüzü (ciro sayfası) ayrı evrak DEĞİLDİR; onu iki kez yazma.
- Her öğeye bulunduğu sayfanın numarasını "sayfa" olarak yaz (ilk görüntü = 1).
- "senet" alanına "senetler" dizisinin ilk öğesini yaz. "sayfa_evrak_sayisi": tüm sayfalardaki toplam ayrı evrak sayısı.
- "senetler" öğeleri "senet" ile aynı alanları içerir, ek olarak "sayfa" ve varsa "senet_no".
"""

BANT_ISTEMI = """Sen bir Türk icra hukuku belge okuma asistanısın. Ekteki görseller AYNI sayfanın parçalarıdır (üst yarı / alt yarı; yatay sayfada ayrıca sol yarı / sağ yarı). Görsellerin sırası ve hangi parçaya ait olduğu aşağıda yazılıdır.
ÖNEMLİ — TEK SAYFADA BİRDEN FAZLA BONO/ÇEK OLABİLİR! Her parçayı üst, orta, alt ve soldan sağa tara.
Üstteki ve alttaki (ve varsa soldaki/sağdaki) her ayrı bono/çeki eksiksiz oku ve "senetler" dizisinde ayrı ayrı döndür! İlkini okuduktan sonra ASLA durma.
Sıralı bonolar/çekler çoğu zaman aynı borçlu, alacaklı, tutar ve tanzim tarihine sahiptir; yalnızca ödeme günü (vade) veya çek no / senet no farklıdır. Bunları ayrı ayrı listele.
Aynı bono iki parçada birden görünüyorsa (örtüşme bölgesi) onu yalnızca BİR kez yaz. Yarım kesilmiş ve hiçbir tutar/tarih okunamayan parçayı evrak olarak yazma.
ASLA tahmin yapma; tereddütlü alanı "supheli" işaretle. Yalnızca JSON döndür:
{"senetler": [{"sayfa": 1, "tur": {"deger": "bono" | "cek" | "adi" | null, "durum": "kesin|supheli|okunamadi", "neden": ""}, "tutar": {"deger": "rakam, ör. 1750000.00" | null, "durum": "...", "neden": ""}, "para": {"deger": "TL|EUR|USD|GBP" | null, "durum": "...", "neden": ""}, "vade": {"deger": "GG/AA/YYYY" | null, "durum": "...", "neden": ""}, "tanzim": {"deger": "GG/AA/YYYY" | null, "durum": "...", "neden": ""}, "tanzim_yeri": {"deger": null, "durum": "...", "neden": ""}, "cek_no": {"deger": null, "durum": "...", "neden": ""}, "senet_no": {"deger": null, "durum": "...", "neden": ""}, "banka_adi": {"deger": null, "durum": "...", "neden": ""}, "banka_sube_adi": {"deger": null, "durum": "...", "neden": ""}, "ibraz_tarihi": {"deger": null, "durum": "...", "neden": ""}}]}
"""


def _duz(v):
    if isinstance(v, dict):
        v = v.get("deger")
    return "" if v is None else str(v).strip()


def _tarih(v):
    s = _duz(v)
    m = re.fullmatch(r"(\d{1,2})[./\-\s](\d{1,2})[./\-\s](\d{4})", s)
    if not m:
        return ""
    try:
        return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).strftime("%d/%m/%Y")
    except Exception:
        return ""


def _tutar(v):
    if isinstance(v, dict):
        v = v.get("deger")
    if v is None or v == "":
        return ""
    if isinstance(v, (int, float)):
        return "%.2f" % float(v) if v > 0 else ""
    s = re.sub(r"(?i)(tl|try|eur|usd|gbp|₺|€|\$|£)", "", str(v))
    s = re.sub(r"[\s#*]+", "", s)
    if not s or not re.fullmatch(r"[\d.,]+", s):
        return ""
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        p = s.split(",")
        s = s.replace(",", "") if (len(p) > 2 or len(p[-1]) == 3) else s.replace(",", ".")
    elif "." in s:
        p = s.split(".")
        if len(p) > 2 or (len(p) == 2 and len(p[1]) == 3):
            s = s.replace(".", "")
    try:
        f = float(s)
    except Exception:
        return ""
    return "%.2f" % f if f > 0 else ""


def sayfa_no(sn):
    try:
        n = int(_duz(sn.get("sayfa")))
        return n if n >= 1 else None
    except Exception:
        return None


def parca(sn):
    tur = _duz(sn.get("tur")).lower()
    vade = _tarih(sn.get("vade")) or _tarih(sn.get("ibraz_tarihi"))
    tanzim = _tarih(sn.get("tanzim"))
    tutar = _tutar(sn.get("tutar"))
    cek = re.sub(r"\s+", "", _duz(sn.get("cek_no"))).upper()
    sno = re.sub(r"\s+", "", _duz(sn.get("senet_no"))).upper()
    return tur, vade, tanzim, tutar, cek, sno


def hayalet(sn):
    return not any(parca(sn)[1:])


def celisir(a, b):
    for x, y in zip(parca(a)[1:], parca(b)[1:]):
        if x and y and x != y:
            return True
    return False


def ham_liste(ham):
    if not isinstance(ham, dict):
        return []
    for k in ("senetler", "evraklar"):
        lst = ham.get(k)
        if isinstance(lst, list):
            out = [x for x in lst if isinstance(x, dict)]
            if out:
                return out
    return []


def tekillestir(liste):
    """Yalnızca gerçek kopyaları birleştirir; vade, tanzim, tutar, çek no veya senet no farklıysa ASLA birleştirmez."""
    liste = [x for x in liste if isinstance(x, dict)]
    gercek = [x for x in liste if not hayalet(x)] or liste[:1]
    sonuc = []
    for sn in gercek:
        hedef = None
        for v in sonuc:
            if parca(v)[1:] == parca(sn)[1:] and (not parca(v)[0] or not parca(sn)[0] or parca(v)[0] == parca(sn)[0]):
                hedef = v
                break
        if hedef is None:
            adaylar = []
            ps = parca(sn)
            for v in sonuc:
                if celisir(v, sn):
                    continue
                pv = parca(v)
                if not (ps[1] or ps[4] or ps[5]) or not (pv[1] or pv[4] or pv[5]):
                    adaylar.append(v)
            if len(adaylar) == 1:
                hedef = adaylar[0]
        if hedef is None:
            sonuc.append(dict(sn))
            continue
        for k, val in sn.items():
            if k == "sayfa":
                if not hedef.get("sayfa") and val:
                    hedef["sayfa"] = val
                continue
            if not _duz(hedef.get(k)) and _duz(val):
                hedef[k] = val
    return sonuc


def sira(sn):
    p = parca(sn)
    t = p[1] or p[2]
    try:
        return (0, datetime.strptime(t, "%d/%m/%Y"), sayfa_no(sn) or 0)
    except Exception:
        return (1, datetime.max, sayfa_no(sn) or 0)


def bantlar(png):
    """PyMuPDF ile sayfayı üst/alt (yatay veya kareye yakınsa sol/sağ) örtüşmeli bantlara böler."""
    import fitz
    src = fitz.open(stream=png, filetype="png")
    try:
        sayfa = src[0]
        r = sayfa.rect
        w, h = r.width, r.height

        def kes(x0, y0, x1, y1):
            clip = fitz.Rect(r.x0 + x0, r.y0 + y0, r.x0 + x1, r.y0 + y1)
            return sayfa.get_pixmap(clip=clip, alpha=False).tobytes("png")

        out = [("ÜST yarısı", kes(0, 0, w, h * 0.55)),
               ("ALT yarısı", kes(0, h * 0.45, w, h))]
        if w / max(h, 1) >= 0.95:
            out.append(("SOL yarısı", kes(0, 0, w * 0.55, h)))
            out.append(("SAĞ yarısı", kes(w * 0.45, 0, w, h)))
        if h / max(w, 1) >= 1.6:
            out.append(("ORTA bölümü", kes(0, h * 0.30, w, h * 0.70)))
        return out
    finally:
        src.close()


def kontrol_sayfalari(ilk, n):
    sayfa_say, etiketsiz = {}, False
    for x in ilk:
        sf = sayfa_no(x)
        if not sf or sf > n:
            etiketsiz = True
        else:
            sayfa_say[sf] = sayfa_say.get(sf, 0) + 1
    if etiketsiz:
        return list(range(1, n + 1)) if (len(ilk) < 2 or len(ilk) <= n) else []
    return [i for i in range(1, n + 1) if sayfa_say.get(i, 0) < 2]


def rozet(adet, sayfa, tur=""):
    if adet <= 1:
        return ""
    ad = "çek" if tur == "cek" else ("bono" if tur == "bono" else "evrak")
    if sayfa <= 1:
        return "📄 1 sayfada %d ayrı %s tespit edildi" % (adet, ad)
    return "📄 %d sayfada %d ayrı %s tespit edildi" % (sayfa, adet, ad)
