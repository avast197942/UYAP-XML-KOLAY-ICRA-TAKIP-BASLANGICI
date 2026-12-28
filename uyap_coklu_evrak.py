# -*- coding: utf-8 -*-
"""v1.23.0 — tek sayfada birden fazla bono/çek: istem kuralı, bant bölme, tekilleştirme."""
import io
import re
from datetime import datetime

TTK676_KURALI = """
TUTAR KURALI — TTK m. 676 / m. 778 / m. 784 (ÇOK ÖNEMLİ!):
- "senetler" dizisindeki HER bono/çek için İKİ ayrı alan döndür:
  * "tutar_rakam": tutar kutusunda / üst kısımda RAKAMLA yazan tutar (ör. "#1.750,00 TL#" -> "1750.00").
  * "tutar_yazi": "Yukarıda yazılı yalnız ..." satırında YAZIYLA yazan tutar; belgede gördüğün gibi AYNEN kopyala (ör. "#Birmilyonyediyüzellibintürklirası#").
- Rakamla yazılı tutar ile yazıyla yazılı tutar arasında fark/çelişki varsa HER ZAMAN YAZIYLA YAZILI TUTAR esas alınır!
  Bu durumda "tutar" alanına yazıyla yazılı tutarın rakam karşılığını yaz, tutar için "durum": "supheli" yap ve "neden" alanına Türkçe çelişki notu yaz
  (ör. "TTK m. 676: Rakamla 1.750,00 TL yazsa da yazıyla 'Birmilyonyediyüzellibintürklirası' yazdığı için 1.750.000,00 TL esas alındı.").
- Yazıyla yazılan tutarı dikkatle, harf harf oku: "birmilyonyediyüzellibin" = 1.750.000; "yediyüzellibin" = 750.000. Rakamdaki binlik/ondalık ayırıcıları (nokta/virgül) yazıyla karşılaştır.
- Çelişki yoksa "tutar" = tutarın rakam karşılığı.
"""

COKLU_EVRAK_KURALI = """

ÖNEMLİ — TEK SAYFADA BİRDEN FAZLA BONO/ÇEK OLABİLİR!
- Her sayfayı yukarıdan aşağıya (üst, orta, alt) ve soldan sağa tara. Sayfadaki her ayrı bono veya çeki say (sayfa_evrak_sayisi).
- Bulduğun HER bono/çeki "senetler" dizisinde AYRI bir öğe olarak döndür. İlkini okuduktan sonra ASLA durma!
- Sıralı bonolar/çekler çoğu zaman AYNI borçlu, AYNI alacaklı, AYNI tutar ve AYNI tanzim tarihine sahiptir; yalnızca "vade" (ödeme günü) veya "cek_no" / senet no farklıdır. Vadesi, keşide/tanzim tarihi, çek no veya senet no farklı olan her evrakı AYRI listele!
- Aynı bono/çekin ön ve arka yüzü (ciro sayfası) ayrı evrak DEĞİLDİR; onu iki kez yazma.
- Her öğeye bulunduğu sayfanın numarasını "sayfa" olarak yaz (ilk görüntü = 1).
- "senet" alanına "senetler" dizisinin ilk öğesini yaz. "sayfa_evrak_sayisi": tüm sayfalardaki toplam ayrı evrak sayısı.
- "senetler" öğeleri "senet" ile aynı alanları içerir, ek olarak "sayfa" ve varsa "senet_no".
""" + TTK676_KURALI

BANT_ISTEMI = """Sen bir Türk icra hukuku belge okuma asistanısın. Ekteki görseller AYNI sayfanın parçalarıdır (üst yarı / alt yarı; yatay sayfada ayrıca sol yarı / sağ yarı). Görsellerin sırası ve hangi parçaya ait olduğu aşağıda yazılıdır.
ÖNEMLİ — TEK SAYFADA BİRDEN FAZLA BONO/ÇEK OLABİLİR! Her parçayı üst, orta, alt ve soldan sağa tara.
Üstteki ve alttaki (ve varsa soldaki/sağdaki) her ayrı bono/çeki eksiksiz oku ve "senetler" dizisinde ayrı ayrı döndür! İlkini okuduktan sonra ASLA durma.
Sıralı bonolar/çekler çoğu zaman aynı borçlu, alacaklı, tutar ve tanzim tarihine sahiptir; yalnızca ödeme günü (vade) veya çek no / senet no farklıdır. Bunları ayrı ayrı listele.
Aynı bono iki parçada birden görünüyorsa (örtüşme bölgesi) onu yalnızca BİR kez yaz. Yarım kesilmiş ve hiçbir tutar/tarih okunamayan parçayı evrak olarak yazma.
ASLA tahmin yapma; tereddütlü alanı "supheli" işaretle. """ + TTK676_KURALI + """Yalnızca JSON döndür:
{"senetler": [{"sayfa": 1, "tur": {"deger": "bono" | "cek" | "adi" | null, "durum": "kesin|supheli|okunamadi", "neden": ""}, "tutar": {"deger": "rakam, ör. 1750000.00" | null, "durum": "...", "neden": ""}, "tutar_rakam": {"deger": "rakamla yazan tutar" | null, "durum": "...", "neden": ""}, "tutar_yazi": {"deger": "yazıyla yazan tutar, aynen" | null, "durum": "...", "neden": ""}, "para": {"deger": "TL|EUR|USD|GBP" | null, "durum": "...", "neden": ""}, "vade": {"deger": "GG/AA/YYYY" | null, "durum": "...", "neden": ""}, "tanzim": {"deger": "GG/AA/YYYY" | null, "durum": "...", "neden": ""}, "tanzim_yeri": {"deger": null, "durum": "...", "neden": ""}, "cek_no": {"deger": null, "durum": "...", "neden": ""}, "senet_no": {"deger": null, "durum": "...", "neden": ""}, "banka_adi": {"deger": null, "durum": "...", "neden": ""}, "banka_sube_adi": {"deger": null, "durum": "...", "neden": ""}, "ibraz_tarihi": {"deger": null, "durum": "...", "neden": ""}}]}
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

_YAZI_BIRIM = {"sifir": 0, "bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}
_YAZI_ONLUK = {"on": 10, "yirmi": 20, "otuz": 30, "kirk": 40, "elli": 50, "altmis": 60, "yetmis": 70, "seksen": 80, "doksan": 90}
_YAZI_CARPAN = {"yuz": 100, "bin": 1000, "milyon": 10**6, "milyar": 10**9, "trilyon": 10**12}
_YAZI_ATLA = {"turk", "lirasi", "lira", "tl", "try", "yalniz", "yalnız", "ve", "bedel", "bedeli", "tutar", "tutari", "karsiligi", "tam", "olarak", "eur", "euro", "usd", "dolar", "gbp", "sterlin", "kr", "adedi"}
_YAZI_KELIMELER = sorted(list(_YAZI_BIRIM) + list(_YAZI_ONLUK) + list(_YAZI_CARPAN) + list(_YAZI_ATLA) + ["kurus"], key=len, reverse=True)


def _yazi_sadelestir(s):
    s = str(s or "")
    s = s.replace("İ", "i").replace("I", "ı")
    s = s.lower()
    for a, b in (("ı", "i"), ("ş", "s"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c"), ("â", "a"), ("î", "i"), ("û", "u")):
        s = s.replace(a, b)
    return s


def _yazi_parcala(metin):
    """Boşluklu veya bitişik Türkçe sayı yazısını bilinen kelimelere ayırır; bilinmeyen parça varsa None."""
    kelimeler = []
    for parca_ in re.split(r"[^a-z]+", metin):
        if not parca_:
            continue
        i = 0
        while i < len(parca_):
            for k in _YAZI_KELIMELER:
                if parca_.startswith(k, i):
                    kelimeler.append(k)
                    i += len(k)
                    break
            else:
                return None
    return kelimeler


def _yazi_tamsayi(kelimeler):
    sonuc, mevcut, gorulen = 0, 0, False
    for k in kelimeler:
        if k in _YAZI_ATLA:
            continue
        gorulen = True
        if k in _YAZI_BIRIM:
            mevcut += _YAZI_BIRIM[k]
        elif k in _YAZI_ONLUK:
            mevcut += _YAZI_ONLUK[k]
        elif k == "yuz":
            mevcut = (mevcut or 1) * 100
        elif k == "bin":
            sonuc += (mevcut or 1) * 1000
            mevcut = 0
        else:
            c = _YAZI_CARPAN[k]
            if sonuc < c:
                sonuc = ((sonuc + mevcut) or 1) * c
            else:
                sonuc = sonuc + (mevcut or 1) * c
            mevcut = 0
    if not gorulen:
        return None
    return sonuc + mevcut


def turkce_yazi_tutara_cevir(metin):
    """'Birmilyonyediyüzellibintürklirası' / 'iki milyon beş yüz bin' -> 1750000.0 / 2500000.0; çözülemezse None."""
    if isinstance(metin, dict):
        metin = metin.get("deger")
    if metin is None:
        return None
    ham = str(metin).strip()
    if not ham:
        return None
    if re.fullmatch(r"[\d.,\s#*]+(tl|try|₺)?", ham, re.I):
        t = _tutar(ham)
        return float(t) if t else None
    s = _yazi_sadelestir(ham)
    s = re.sub(r"[#*()\[\]{}\"':;_\-/]+", " ", s)
    kurus = 0
    ana = s
    m = re.search(r"kurus", s)
    if m:
        ana = s[:m.start()]
    kel = _yazi_parcala(ana)
    if kel is None:
        return None
    if m:
        son_lira = -1
        for idx, k in enumerate(kel):
            if k in ("lira", "lirasi", "tl"):
                son_lira = idx
        kurus_kel = []
        if son_lira >= 0:
            kurus_kel, kel = kel[son_lira + 1:], kel[:son_lira + 1]
        elif not any(k not in _YAZI_ATLA for k in kel):
            kurus_kel, kel = kel, []
        if kurus_kel:
            kv = _yazi_tamsayi(kurus_kel)
            if kv is not None and 0 <= kv < 100:
                kurus = kv
        else:
            rk = re.match(r"\s*(\d{1,2})(?!\d)", s[m.end():])
            if rk:
                kurus = int(rk.group(1))
    tam = _yazi_tamsayi(kel)
    if tam is None:
        tam = 0
        if not kurus:
            return None
    if tam <= 0 and not kurus:
        return None
    return round(tam + kurus / 100.0, 2)


def _tr_para(x):
    try:
        return ("{:,.2f}".format(float(x))).replace(",", "X").replace(".", ",").replace("X", ".")
    except Exception:
        return str(x)


def _sayiya(v):
    t = _tutar(v)
    try:
        return float(t) if t else None
    except Exception:
        return None


def ttk676_uygula(sn):
    """Bir senet öğesinde yazıyla tutar çözülür ve tutar'dan farklıysa YAZI esas alınır (TTK m. 676)."""
    if not isinstance(sn, dict):
        return sn
    yazi_ham = sn.get("tutar_yazi")
    if not _duz(yazi_ham) and isinstance(sn.get("senet"), dict):
        yazi_ham = sn["senet"].get("tutar_yazi")
        if not sn.get("tutar_rakam"):
            sn["tutar_rakam"] = sn["senet"].get("tutar_rakam")
    yazi_metin = _duz(yazi_ham)
    if not yazi_metin and re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]", _duz(sn.get("tutar"))):
        yazi_ham = _duz(sn.get("tutar"))
        yazi_metin = yazi_ham
    yazi = turkce_yazi_tutara_cevir(yazi_ham) if yazi_metin else None
    rakam = _sayiya(sn.get("tutar_rakam"))
    mevcut = _sayiya(sn.get("tutar"))
    if yazi is None or yazi <= 0:
        return sn
    karsilastir = mevcut if mevcut is not None else rakam
    if karsilastir is not None and abs(yazi - karsilastir) <= 0.01:
        return sn
    rakam_goster = rakam if rakam is not None else mevcut
    tur_ = _duz(sn.get("tur")).lower()
    madde = "TTK m. 676"
    if rakam_goster is not None:
        notu = "%s: Rakamla %s TL yazsa da yazıyla '%s' yazdığı için %s TL esas alındı." % (madde, _tr_para(rakam_goster), yazi_metin.strip("#* "), _tr_para(yazi))
    else:
        notu = "%s: Tutar yazıyla '%s' olarak yazdığı için %s TL esas alındı." % (madde, yazi_metin.strip("#* "), _tr_para(yazi))
    eski = sn.get("tutar")
    if isinstance(eski, dict):
        yeni = dict(eski)
        yeni.update({"deger": "%.2f" % yazi, "durum": "supheli", "neden": notu})
    else:
        yeni = {"deger": "%.2f" % yazi, "durum": "supheli", "neden": notu}
    sn["tutar"] = yeni
    sn["tutar_durum"] = "tereddutlu"
    sn["tutar_not"] = notu
    return sn


def ttk676_liste(liste):
    for sn in liste or []:
        try:
            ttk676_uygula(sn)
        except Exception:
            pass
    return liste

