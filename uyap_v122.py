# -*- coding: utf-8 -*-
"""v1.22.0 ortak motor: TBK m.100 kısmi ödeme mahsubu, 2026 DTD normalizasyonu,
TCMB efektif satış kuru (USD/EUR/GBP/CHF), toplu takip (çoklu <dosya>), müvekkil profilleri."""
from __future__ import annotations

import copy
import csv
import io
import json
import os
import re
import zipfile
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET

import uyap_donemsel_faiz as DF

PARA_ADLARI = {"TL": "TL - Türk Lirası", "USD": "USD - ABD Doları", "EUR": "EUR - Euro",
              "GBP": "GBP - İngiliz Sterlini", "CHF": "CHF - İsviçre Frankı"}
DOVIZLER = ("USD", "EUR", "GBP", "CHF")
MASRAF_KODLARI = {"7174", "7176"}


def yuvarla(x: float) -> float:
    return float(Decimal(repr(float(x))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def sayi(v: Any) -> float:
    if v is None:
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(" ", "").replace("TL", "")
    if not s:
        return 0.0
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    elif s.count(".") > 1 or (s.count(".") == 1 and len(s.split(".")[1]) == 3):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def tl(x: float) -> str:
    return DF.tl(x)


def ascii_temizle(s: str) -> str:
    if not s:
        return s
    for a, b in (("\u2014", "-"), ("\u2013", "-"), ("\u2012", "-"), ("\u2015", "-"), ("\u2212", "-"),
                 ("\u00b7", "-"), ("\u2022", "-"), ("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'),
                 ("\u2026", "..."), ("\u00a0", " ")):
        s = s.replace(a, b)
    return s


# ---------------------------------------------------------------- XML yardımcıları
def _ayristir(xml: str) -> Tuple[ET.ElementTree, str]:
    decl = ""
    m = re.match(r"\s*(<\?xml[^>]*\?>)", xml)
    if m:
        decl = m.group(1)
    return ET.ElementTree(ET.fromstring(xml.encode("utf-8"))), decl


def _yaz(tree: ET.ElementTree, decl: str) -> str:
    try:
        ET.indent(tree, space="  ")
    except Exception:
        pass
    govde = ET.tostring(tree.getroot(), encoding="unicode")
    return (decl or '<?xml version="1.0" encoding="utf-8"?>') + "\n" + govde + "\n"


def dtd_normalize(xml: str) -> str:
    """2026 exchange.dtd (11.12.2026): versiyon 1.2, BSMV5Uygulansin, ADRTR adres türleri, ASCII tire."""
    xml = re.sub(r'(<exchangeHeader\s+versiyon=")[^"]*(")', r"\g<1>1.2\2", xml)
    xml = re.sub(r'\sBSMVUygulansin="([EH])"', r' BSMV5Uygulansin="\1"', xml)
    xml = xml.replace('adresTuru="1"', 'adresTuru="ADRTR00001"').replace('adresTuru="2"', 'adresTuru="ADRTR00002"')
    xml = xml.replace('adresTuruAciklama="Mernis/Adres"', 'adresTuruAciklama="Yurt İçi İkametgah Adresi"')
    xml = xml.replace('adresTuruAciklama="İş Adresi"', 'adresTuruAciklama="Yurt İçi İşyeri Adresi"')
    xml = ascii_temizle(xml)
    # dosya id yoksa ekle (toplu takip ve tek dosya için tek tip)
    n = [0]
    def _id(m):
        n[0] += 1
        return m.group(0) if ' id="' in m.group(0) else '<dosya id="dosya_%d"' % n[0] + m.group(0)[6:]
    xml = re.sub(r"<dosya\b[^>]*>", _id, xml)
    for d in re.findall(r"<dosya\b[^>]*>", xml):
        if "aciklama48e9=" not in d:
            yeni = d[:-1].rstrip() + ' aciklama48e9="Haciz"' + (">" if not d.endswith("/>") else "/>")
            xml = xml.replace(d, yeni, 1)
    return xml


def _kalem_turu(k: ET.Element) -> str:
    kod = k.get("alacakKalemKod") or ""
    if kod == "7182" or k.get("alacakKalemKodTuru") == "2":
        return "faiz"
    ad = ((k.get("alacakKalemAdi") or "") + " " + (k.get("alacakKalemKodAciklama") or "")).lower()
    if k.get("alacakKalemKodTuru") == "1":
        return "asil"
    if kod in MASRAF_KODLARI or "komisyon" in ad or ("cek tazminat" in ad or "çek tazminat" in ad) or "masraf" in ad:
        return "masraf"
    return "asil"


_DONEM_RE = re.compile(r"\((\d{2}[/.]\d{2}[/.]\d{4})\s*-\s*(\d{2}[/.]\d{2}[/.]\d{4})\s*-\s*%\s*([\d.,]+)\s*-\s*(\d+)\s*g")


def _oran_coz(s: str) -> float:
    return float(s.replace(".", "").replace(",", ".")) if "," in s else float(s)


def _gruplar(dosya: ET.Element) -> List[Dict[str, Any]]:
    """Her asıl alacak kalemi + onu izleyen 7182 dönem satırları."""
    gruplar: List[Dict[str, Any]] = []
    masraflar: List[ET.Element] = []
    for kap in dosya.iter():
        cocuklar = list(kap)
        son_asil = None
        for c in cocuklar:
            if c.tag != "alacakKalemi":
                if c.tag not in ("ref", "faiz"):
                    son_asil = None
                continue
            t = _kalem_turu(c)
            if t == "asil":
                g = {"el": c, "kap": kap, "faiz": [], "ad": c.get("alacakKalemKodAciklama") or c.get("alacakKalemAdi") or "Asıl Alacak"}
                gruplar.append(g)
                son_asil = g
            elif t == "faiz":
                if son_asil is not None:
                    son_asil["faiz"].append(c)
            else:
                masraflar.append(c)
    for g in gruplar:
        g["masraf"] = []
    if gruplar:
        gruplar[0]["masraf"] = masraflar
    return gruplar


def _segmentler(g: Dict[str, Any]) -> List[Dict[str, Any]]:
    segs = []
    for f in g["faiz"]:
        metin = (f.get("alacakKalemKodAciklama") or "") + " | " + (f.get("aciklama") or "")
        m = _DONEM_RE.search(metin)
        tutar = sayi(f.get("alacakKalemTutar"))
        if not m:
            segs.append({"el": f, "bas": None, "son": None, "oran": None, "gun": 0, "faiz": tutar})
            continue
        bas, son = DF.tarih_coz(m.group(1)), DF.tarih_coz(m.group(2))
        segs.append({"el": f, "bas": bas, "son": son, "oran": _oran_coz(m.group(3)), "gun": (son - bas).days if bas and son else 0, "faiz": tutar})
    return segs


def _dilim_faiz(anapara: float, seg: Dict[str, Any], a: date, b: date) -> float:
    if seg["oran"] is None or not seg["bas"] or not seg["son"]:
        return 0.0
    a, b = max(a, seg["bas"]), min(b, seg["son"])
    if b <= a or anapara <= 0:
        return 0.0
    gun_seg = (seg["son"] - seg["bas"]).days or 1
    tam = yuvarla(anapara * seg["oran"] / 100.0 * gun_seg / 365.0)
    olcek = (seg["faiz"] / seg["tam"]) if seg.get("tam") else 1.0
    ham = anapara * seg["oran"] / 100.0 * (b - a).days / 365.0 * olcek
    return yuvarla(ham)


def tbk100_uygula(xml: str, odemeler: List[Dict[str, Any]], takip_tarihi: str = "") -> Tuple[str, Optional[Dict[str, Any]]]:
    """TBK m.100: her ödeme önce o tarihe kadar işlemiş faiz + masrafa, kalanı asıl alacağa mahsup edilir."""
    od = []
    for o in odemeler or []:
        t = DF.tarih_coz(o.get("tarih"))
        tut = sayi(o.get("tutar"))
        if t and tut > 0:
            od.append({"tarih": t, "tutar": yuvarla(tut), "aciklama": str(o.get("aciklama") or "").strip()})
    if not od:
        return xml, None
    od.sort(key=lambda x: x["tarih"])
    tree, decl = _ayristir(xml)
    root = tree.getroot()
    rapor_dosyalar = []
    for di, dosya in enumerate(root.iter("dosya")):
        gruplar = _gruplar(dosya)
        if not gruplar:
            continue
        takip = DF.tarih_coz(takip_tarihi)
        for g in gruplar:
            g["segs"] = _segmentler(g)
            g["anapara0"] = sayi(g["el"].get("alacakKalemTutar"))
            g["anapara"] = g["anapara0"]
            tarihler = [s["son"] for s in g["segs"] if s["son"]]
            if tarihler and (takip is None):
                takip = max(tarihler)
            for s in g["segs"]:
                if s["oran"] is not None and s["bas"] and s["son"]:
                    s["tam"] = yuvarla(g["anapara0"] * s["oran"] / 100.0 * (s["son"] - s["bas"]).days / 365.0)
            baslar = [s["bas"] for s in g["segs"] if s["bas"]]
            g["bas"] = min(baslar) if baslar else None
            f = g["el"].find("faiz")
            g["takip_faiz"] = DF.tarih_coz(f.get("baslangicTarihi")) if f is not None else None
        if takip is None:
            takipler = [g["takip_faiz"] for g in gruplar if g["takip_faiz"]]
            takip = max(takipler) if takipler else max(o["tarih"] for o in od)
        masraf_el = gruplar[0]["masraf"]
        masraf = yuvarla(sum(sayi(m.get("alacakKalemTutar")) for m in masraf_el))
        masraf0 = masraf
        # faiz parçaları (mahsup sonrası kalan)
        parcalar: List[Dict[str, Any]] = []
        for gi, g in enumerate(gruplar):
            for s in g["segs"]:
                if s["bas"] is None:
                    # dönemi okunamayan faiz satırı: faiz başlangıcında doğmuş kabul edilir
                    parcalar.append({"g": gi, "seg": s, "bas": None, "son": None, "tutar": s["faiz"], "sabit": True})
        tablo = []
        uyarilar = []
        imlec = {gi: g["bas"] for gi, g in enumerate(gruplar)}

        def faiz_islet(gi, hedef):
            g = gruplar[gi]
            bas = imlec[gi]
            if bas is None or hedef is None or hedef <= bas:
                return
            for s in g["segs"]:
                if s["bas"] is None:
                    continue
                a, b = max(bas, s["bas"]), min(hedef, s["son"])
                if b <= a:
                    continue
                f = _dilim_faiz(g["anapara"], s, a, b)
                if f > 0:
                    parcalar.append({"g": gi, "seg": s, "bas": a, "son": b, "tutar": f, "anapara": g["anapara"]})
            imlec[gi] = hedef

        def faiz_toplam():
            return sum(p["tutar"] for p in parcalar)

        for o in od:
            t = o["tarih"]
            if t > takip:
                uyarilar.append("%s tarihli ödeme takip tarihinden sonra; mahsuba alınmadı." % DF.tarih_tr(t))
                continue
            for gi in range(len(gruplar)):
                faiz_islet(gi, t)
            kalan = o["tutar"]
            # 1) masraf
            m_mah = min(kalan, masraf)
            masraf = yuvarla(masraf - m_mah)
            kalan -= m_mah
            # 2) işlemiş faiz (en eski parçadan başlayarak)
            f_once = faiz_toplam()
            f_mah = 0.0
            for p in parcalar:
                if kalan <= 1e-9:
                    break
                x = min(kalan, p["tutar"])
                p["tutar"] -= x
                kalan -= x
                f_mah += x
            # 3) asıl alacak
            a_mah = 0.0
            for g in gruplar:
                if kalan <= 1e-9:
                    break
                x = min(kalan, g["anapara"])
                g["anapara"] = yuvarla(g["anapara"] - x)
                kalan -= x
                a_mah += x
            tablo.append({"tarih": DF.tarih_tr(t), "tutar": o["tutar"], "aciklama": o["aciklama"],
                          "masrafa": yuvarla(m_mah), "faize": yuvarla(f_mah), "anaparaya": yuvarla(a_mah),
                          "fazla": yuvarla(max(0.0, kalan)), "faiz_once": yuvarla(f_once),
                          "kalan_faiz": yuvarla(faiz_toplam()), "kalan_anapara": yuvarla(sum(g["anapara"] for g in gruplar)),
                          "kalan_masraf": masraf})
        for gi in range(len(gruplar)):
            faiz_islet(gi, takip)

        # XML güncelle
        ids = [int(m) for m in re.findall(r'id="[A-Za-z_]*?(\d+)"', xml)] or [100]
        sayac = [max(ids) + 1]
        toplam_faiz_kalan = 0.0
        for gi, g in enumerate(gruplar):
            el = g["el"]
            if abs(g["anapara"] - g["anapara0"]) > 0.004:
                el.set("alacakKalemTutar", "%.2f" % g["anapara"])
            kap = g["kap"]
            eski = g["faiz"]
            konum = list(kap).index(eski[0]) if eski else list(kap).index(el) + 1
            for f in eski:
                kap.remove(f)
            yeni_satirlar = []
            for p in parcalar:
                if p["g"] != gi:
                    continue
                tut = yuvarla(p["tutar"])
                if tut <= 0:
                    continue
                kaynak = p["seg"]["el"]
                y = copy.deepcopy(kaynak)
                y.set("id", "tbkFaiz_%d" % sayac[0]); sayac[0] += 1
                if not p.get("sabit") and p["bas"] and p["son"]:
                    eski_ack = kaynak.get("alacakKalemKodAciklama") or ""
                    ad = eski_ack.split(" İşlemiş Faizi")[0] if " İşlemiş Faizi" in eski_ack else (g["ad"] or "Asıl Alacak")
                    ack = "%s İşlemiş Faizi (%s - %s - %s - %d gün)" % (ad, DF.tarih_tr(p["bas"]), DF.tarih_tr(p["son"]), DF.oran_tr(p["seg"]["oran"]), (p["son"] - p["bas"]).days)
                    if "TBK" not in ack:
                        ack += " - TBK m.100 mahsup sonrası"
                    y.set("alacakKalemKodAciklama", ascii_temizle(ack))
                    if kaynak.get("aciklama") is not None:
                        ek = ""
                        ea = kaynak.get("aciklama") or ""
                        if ")," in ea:
                            ek = ea.split("),", 1)[1]
                        y.set("aciklama", ascii_temizle(ack + (("," + ek) if ek else "")))
                y.set("alacakKalemTutar", "%.2f" % tut)
                y.set("alacakKalemIlkTutar", "%.2f" % tut)
                yeni_satirlar.append(y)
                toplam_faiz_kalan += tut
            for i, y in enumerate(yeni_satirlar):
                kap.insert(konum + i, y)
        # masraf
        if masraf_el and masraf0 > 0 and masraf < masraf0:
            oran = masraf / masraf0
            kalan_m = masraf
            for i, m in enumerate(masraf_el):
                v = masraf if i == len(masraf_el) - 1 else yuvarla(sayi(m.get("alacakKalemTutar")) * oran)
                if i < len(masraf_el) - 1:
                    kalan_m = yuvarla(kalan_m - v)
                m.set("alacakKalemTutar", "%.2f" % max(0.0, v))
        rapor_dosyalar.append({
            "dosya": di + 1, "takip_tarihi": DF.tarih_tr(takip),
            "anapara_ilk": yuvarla(sum(g["anapara0"] for g in gruplar)),
            "anapara_kalan": yuvarla(sum(g["anapara"] for g in gruplar)),
            "masraf_ilk": masraf0, "masraf_kalan": masraf,
            "faiz_kalan": yuvarla(toplam_faiz_kalan),
            "satirlar": tablo, "uyarilar": uyarilar,
            "gruplar": [{"ad": g["ad"], "ilk": g["anapara0"], "kalan": g["anapara"]} for g in gruplar],
        })
    if not rapor_dosyalar:
        return xml, None
    yeni = _yaz(tree, decl)
    r0 = rapor_dosyalar[0]
    not_ = " (TBK m.100 geregince kismi odemeler mahsup edilmistir: kalan asil alacak %s, kalan islemis faiz %s)" % (tl(r0["anapara_kalan"]), tl(r0["faiz_kalan"]))
    # Türkçe karakterli not
    not_ = " (TBK m.100 gereğince kısmi ödemeler mahsup edilmiştir: kalan asıl alacak %s, kalan işlemiş faiz %s)" % (tl(r0["anapara_kalan"]), tl(r0["faiz_kalan"]))
    def _talep(m):
        v = m.group(2)
        if "mahsup edilmiştir: kalan" in v:
            return m.group(0)
        return m.group(1) + v + not_.replace('"', "'") + m.group(3)
    yeni = re.sub(r'(alacaklininTalepEttigiHak=")([^"]*)(")', _talep, yeni, count=1)
    return yeni, {"dosyalar": rapor_dosyalar}


def dokum_html_satirlari(rapor: Dict[str, Any]) -> List[List[str]]:
    return []


# ---------------------------------------------------------------- Döviz
def tcmb_kur(para: str, tarih: str = "") -> Dict[str, Any]:
    import uyap_xml_uretici as U
    para = (para or "").upper()
    if para not in DOVIZLER:
        return {"kur": None}
    d = U.TCMB_API.doviz_kuru_cek(para, tarih or None)
    if not d:
        return {"kur": None, "hata": "TCMB kuru alınamadı; kuru elle girin"}
    return {"kur": d.kur, "tarih": d.tarih, "para": para, "kaynak": "TCMB Efektif Satış"}


def doviz_notu_ekle(xml: str, para: str, kur: float, tutar_doviz: Optional[float] = None) -> str:
    para = (para or "").upper()
    if para not in DOVIZLER or not kur or kur <= 0:
        return xml
    kod = "PRBRM" + para
    ad = PARA_ADLARI[para]
    tree, decl = _ayristir(xml)
    toplam = 0.0
    for k in tree.getroot().iter("alacakKalemi"):
        if (k.get("tutarTur") or "PRBRMTL") == "PRBRMTL":
            k.set("tutarTur", kod)
            k.set("tutarAdi", ad)
        if _kalem_turu(k) != "faiz":
            toplam += sayi(k.get("alacakKalemTutar"))
    for s in tree.getroot().iter("senet"):
        s.set("tutarTur", kod); s.set("tutarAdi", ad)
    for c in tree.getroot().iter("cek"):
        c.set("tutarTur", kod); c.set("tutarTurAciklama", ad)
    for c in list(tree.getroot().iter("digerAlacak")) + list(tree.getroot().iter("kontrat")):
        if c.get("tutarTur") is not None:
            c.set("tutarTur", kod)
        if c.get("tutarAdi") is not None:
            c.set("tutarAdi", ad)
        if c.get("tutarTurAciklama") is not None:
            c.set("tutarTurAciklama", ad)
    xml2 = _yaz(tree, decl)
    if tutar_doviz is None:
        tutar_doviz = toplam
    tl_k = yuvarla(tutar_doviz * kur)
    kur_s = ("%.4f" % kur).replace(".", ",")
    not_ = " (%s %s - İİK m.58/3 uyarınca takip tarihindeki TCMB efektif satış kuru 1 %s = %s TL üzerinden TL karşılığı %s TL; 3095 s. Kanun m.4/a uyarınca döviz alacağına devlet bankalarının o dövizle açılmış bir yıl vadeli mevduat hesabına ödediği en yüksek faiz oranı uygulanır)" % (
        tl(tutar_doviz), para, para, kur_s, tl(tl_k))
    def _t(m):
        if "efektif satış kuru" in m.group(2) and "İİK m.58/3" in m.group(2):
            return m.group(0)
        return m.group(1) + m.group(2) + not_ + m.group(3)
    return re.sub(r'(alacaklininTalepEttigiHak=")([^"]*)(")', _t, xml2, count=1)


def ilam_doviz_notlari_ekle(xml: str, kur_al) -> str:
    """İlam kalemlerini ve faizlerini değiştirmeden her döviz için açıklama ekler."""
    from xml.sax.saxutils import escape

    def dosya_isle(m):
        blok = m.group(0)
        if not re.search(r"<ilam(?:\s|>)", blok) or not re.search(r'tutarTur="PRBRM(?:EUR|USD|GBP|CHF)"', blok):
            return blok
        kok = ET.fromstring(blok.encode("utf-8"))
        mevcut = kok.get("alacaklininTalepEttigiHak")
        if mevcut is None:
            return blok
        toplamlar, tl_kalemler = {}, []
        for k in kok.iter("alacakKalemi"):
            kod = k.get("tutarTur") or "PRBRMTL"
            tutar = float(k.get("alacakKalemTutar") or 0)
            para = kod[5:] if kod.startswith("PRBRM") else ""
            if para in DOVIZLER:
                toplamlar[para] = toplamlar.get(para, 0.0) + tutar
            elif kod == "PRBRMTL":
                ad = k.get("alacakKalemAdi") or k.get("alacakKalemKodAciklama") or "Alacak"
                ad = " ".join(ad.split())
                tl_kalemler.append("%s: %s TL" % (ad, tl(tutar)))
        if not toplamlar:
            return blok

        def var_mi(para):
            return bool(re.search(r"(?:^|[^\d])1\s+" + para + r"\s*=", mevcut)) and (
                "Harca Esas Değer" in mevcut or "efektif satış" in mevcut.lower())

        eksik = [p for p in toplamlar if not var_mi(p)]
        if not eksik:
            return blok
        notlar = []
        for p in eksik:
            kur = float(kur_al(p) or 0)
            if not kur > 0:
                continue
            tutar = yuvarla(toplamlar[p])
            notlar.append(
                " (%s %s - Takip tarihindeki TCMB efektif satış kuru; Takip tarihindeki karşılığı: '1 %s = %s TL' Harca Esas Değer %s TL; %s %s alacağının fiili ödeme günündeki efektif satış kuru üzerinden tahsili talep olunur.)"
                % (tl(tutar), p, p, ("%.4f" % kur).replace(".", ","), tl(yuvarla(tutar * kur)), tl(tutar), p))
        if not notlar:
            return blok
        if tl_kalemler and "(TL olarak tahsil edilecek kalemler:" not in mevcut:
            notlar.append(" (TL olarak tahsil edilecek kalemler: " + "; ".join(tl_kalemler) + ".)")
        ek = escape("".join(notlar), {'"': "&quot;"})
        acilis = re.match(r"""<dosya\b(?:[^>"']|"[^"]*"|'[^']*')*>""", blok).group(0)
        yeni = re.sub(r'(\balacaklininTalepEttigiHak=")([^"]*)(")', lambda a: a.group(1) + a.group(2) + ek + a.group(3), acilis, count=1)
        return yeni + blok[len(acilis):]

    return re.sub(r"""<dosya\b(?:[^>"']|"[^"]*"|'[^']*')*>.*?</dosya>""", dosya_isle, xml, flags=re.S)


# ---------------------------------------------------------------- Toplu takip
TOPLU_BASLIKLAR = ["Takip Türü (Genel Haciz/Kira/Bono)", "Borçlu Adı/Unvanı", "Borçlu TC/VKN", "Borçlu Vergi Dairesi", "Borçlu MERSİS",
                   "Borçlu Adresi", "Borçlu İl", "Borçlu İlçe", "Borçlu UETS", "Asıl Alacak", "Para Birimi", "Faiz Başlangıç Tarihi",
                   "Faiz Türü", "Açıklama"]
_ALAN_ANAHTAR = ["tur", "ad", "kimlik", "vd", "mersis", "adres", "il", "ilce", "uets", "tutar", "para", "faiz_bas", "faiz_turu", "aciklama"]


def _baslik_esle(h: str) -> Optional[str]:
    h = (h or "").strip().lower().replace("i̇", "i")
    for anahtar, kelime in (("tur", "takip türü"), ("ad", "borçlu adı"), ("kimlik", "tc/vkn"), ("vd", "vergi dairesi"), ("mersis", "mersis"),
                            ("adres", "adres"), ("ilce", "ilçe"), ("il", "borçlu i̇l"), ("uets", "uets"), ("tutar", "asıl alacak"),
                            ("para", "para birimi"), ("faiz_bas", "faiz başlangıç"), ("faiz_turu", "faiz türü"), ("aciklama", "açıklama")):
        if kelime in h:
            return anahtar
    if h in ("il", "borçlu il"):
        return "il"
    return None


def _xlsx_oku(veri: bytes) -> List[List[str]]:
    z = zipfile.ZipFile(io.BytesIO(veri))
    ortak = []
    if "xl/sharedStrings.xml" in z.namelist():
        r = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in r:
            ortak.append("".join(t.text or "" for t in si.iter() if t.tag.endswith("}t")))
    sayfalar = sorted(n for n in z.namelist() if n.startswith("xl/worksheets/sheet"))
    r = ET.fromstring(z.read(sayfalar[0]))
    satirlar = []
    for row in r.iter():
        if not row.tag.endswith("}row"):
            continue
        hucreler = {}
        for c in row:
            if not c.tag.endswith("}c"):
                continue
            ref = c.get("r") or ""
            kol = 0
            for ch in re.match(r"[A-Z]*", ref).group(0):
                kol = kol * 26 + ord(ch) - 64
            kol = max(kol - 1, 0)
            tip = c.get("t")
            v = ""
            if tip == "s":
                vv = c.find("{*}v")
                v = ortak[int(vv.text)] if vv is not None else ""
            elif tip == "inlineStr":
                v = "".join(t.text or "" for t in c.iter() if t.tag.endswith("}t"))
            else:
                vv = c.find("{*}v")
                v = vv.text if vv is not None else ""
                if v and re.fullmatch(r"\d+(\.0+)?", v) is None and re.fullmatch(r"\d{5}(\.\d+)?", v) and False:
                    pass
            hucreler[kol] = v
        if hucreler:
            satirlar.append([hucreler.get(i, "") for i in range(max(hucreler) + 1)])
    return satirlar


def _excel_tarih(v: str) -> str:
    v = (v or "").strip()
    if re.fullmatch(r"\d{5}(\.\d+)?", v):
        d = date(1899, 12, 30) + timedelta(days=int(float(v)))
        return d.strftime("%d/%m/%Y")
    d = DF.tarih_coz(v[:10]) if v else None
    return d.strftime("%d/%m/%Y") if d else v


def tablo_oku(veri: bytes, ad: str = "") -> List[Dict[str, str]]:
    if veri[:2] == b"PK":
        satirlar = _xlsx_oku(veri)
    else:
        metin = None
        for enc in ("utf-8-sig", "cp1254", "latin-1"):
            try:
                metin = veri.decode(enc); break
            except UnicodeDecodeError:
                continue
        ilk = metin.splitlines()[0] if metin and metin.splitlines() else ""
        ayrac = ";" if ilk.count(";") >= ilk.count(",") else ","
        if "\t" in ilk:
            ayrac = "\t"
        satirlar = [list(r) for r in csv.reader(io.StringIO(metin or ""), delimiter=ayrac)]
    if not satirlar:
        return []
    basliklar = [_baslik_esle(h) for h in satirlar[0]]
    if not any(basliklar):
        basliklar = _ALAN_ANAHTAR[:len(satirlar[0])]
        govde = satirlar
    else:
        govde = satirlar[1:]
    sonuc = []
    for s in govde:
        if not any(str(x).strip() for x in s):
            continue
        d = {}
        for i, a in enumerate(basliklar):
            if a and i < len(s):
                d[a] = str(s[i] or "").strip()
        if d.get("faiz_bas"):
            d["faiz_bas"] = _excel_tarih(d["faiz_bas"])
        sonuc.append(d)
    return sonuc


def sablon_csv() -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(TOPLU_BASLIKLAR)
    w.writerow(["Genel Haciz", "ÖRNEK BORÇLU LTD. ŞTİ.", "9876543217", "ÖRNEK VD", "", "Örnek Mah. Örnek Cad. No:1", "KONYA", "SELÇUKLU", "", "10000,00", "TL", "01/01/2026", "Yasal", "Ocak 2026 aidat"])
    w.writerow(["Kira", "ÖRNEK KİRACI", "10000000146", "", "", "Örnek Mah. No:2", "KONYA", "MERAM", "", "7500,00", "TL", "01/02/2026", "Yasal", "Ocak 2026 kira"])
    w.writerow(["Bono", "ÖRNEK SENET BORÇLUSU", "10000000146", "", "", "Örnek Mah. No:3", "ANTALYA", "ALANYA", "", "5000,00", "TL", "01/03/2026", "Ticari", "Bono"])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def sablon_xlsx() -> bytes:
    """openpyxl gerektirmeyen basit .xlsx (inline string hücreler)."""
    from xml.sax.saxutils import escape
    satirlar = list(csv.reader(io.StringIO(sablon_csv().decode("utf-8-sig")), delimiter=";"))
    def kol(i):
        s = ""
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            s = chr(65 + r) + s
        return s
    rows = []
    for ri, satir in enumerate(satirlar, 1):
        h = "".join('<c r="%s%d" t="inlineStr"><is><t>%s</t></is></c>' % (kol(ci), ri, escape(v)) for ci, v in enumerate(satir))
        rows.append('<row r="%d">%s</row>' % (ri, h))
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
             + "".join(rows) + "</sheetData></worksheet>")
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Toplu Takip" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    return bio.getvalue()


def _tc_ok(tc: str) -> bool:
    if not re.fullmatch(r"\d{11}", tc) or tc[0] == "0":
        return False
    d = [int(x) for x in tc]
    return ((sum(d[0:9:2]) * 7 - sum(d[1:8:2])) % 10 == d[9]) and (sum(d[:10]) % 10 == d[10])


def _vkn_ok(v: str) -> bool:
    if not re.fullmatch(r"\d{10}", v):
        return False
    d = [int(x) for x in v]
    top = 0
    for i in range(9):
        t = (d[i] + 9 - i) % 10
        if t != 0:
            t = (t * (2 ** (9 - i))) % 9
            if t == 0:
                t = 9
        top += t
    return (10 - top % 10) % 10 == d[9]


def toplu_dogrula(satirlar: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    out = []
    for i, s in enumerate(satirlar):
        hata = []
        kim = re.sub(r"\D", "", s.get("kimlik", ""))
        if not kim:
            hata.append("TC/VKN boş")
        if kim:
            if len(kim) == 11 and not _tc_ok(kim):
                hata.append("TC Kimlik No geçersiz")
            elif len(kim) == 10 and not _vkn_ok(kim):
                hata.append("Vergi No geçersiz")
            elif len(kim) not in (10, 11):
                hata.append("TC/VKN 10 veya 11 hane olmalı")
        mer = re.sub(r"\D", "", s.get("mersis", ""))
        if mer and len(mer) != 16:
            hata.append("MERSİS 16 hane olmalı")
        if not s.get("ad"):
            hata.append("Borçlu adı boş")
        if sayi(s.get("tutar")) <= 0:
            hata.append("Asıl alacak geçersiz")
        out.append(dict(s, sira=i + 1, kimlik=kim, hatalar=hata))
    return out


def _onek_ids(dosya: ET.Element, onek: str) -> None:
    for el in dosya.iter():
        if el.get("id"):
            el.set("id", onek + el.get("id"))


def toplu_birlestir(xmller: List[str]) -> str:
    kok = ET.Element("exchangeData")
    ET.SubElement(kok, "exchangeHeader", {"versiyon": "1.2"})
    kap = ET.SubElement(kok, "dosyalar")
    for i, x in enumerate(xmller):
        r = ET.fromstring(dtd_normalize(x).encode("utf-8"))
        for d in r.iter("dosya"):
            d = copy.deepcopy(d)
            onek = "d%d_" % (i + 1)
            harita = {}
            for el in d.iter():
                if el.get("id"):
                    harita[el.get("id")] = onek + el.get("id")
            for el in d.iter():
                if el.get("id"):
                    el.set("id", harita[el.get("id")])
                if el.tag == "ref" and el.get("id") in harita:
                    el.set("id", harita[el.get("id")])
            d.set("id", "dosya_%d" % (i + 1))
            kap.append(d)
    t = ET.ElementTree(kok)
    return dtd_normalize(_yaz(t, '<?xml version="1.0" encoding="utf-8"?>'))


# ---------------------------------------------------------------- Profiller (yerel)
def profil_dosyasi() -> Path:
    yerel = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / ".local" / "share")) / "UYAP-XML-Kolay-Icra"
    yerel.mkdir(parents=True, exist_ok=True)
    return yerel / "muvekkil_profilleri.json"


def profilleri_oku() -> List[Dict[str, Any]]:
    p = profil_dosyasi()
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    except Exception:
        return []


def profil_kaydet(profil: Dict[str, Any]) -> List[Dict[str, Any]]:
    lst = profilleri_oku()
    ad = str(profil.get("ad") or "").strip()
    if not ad:
        raise ValueError("Alacaklı adı/unvanı boş")
    alanlar = ["tip", "ad", "kimlik", "vergi_dairesi", "mersis", "iban", "banka", "adres", "il", "ilce", "uets"]
    yeni = {a: str(profil.get(a) or "").strip() for a in alanlar}
    lst = [x for x in lst if str(x.get("ad") or "").strip().lower() != ad.lower() or str(x.get("kimlik") or "") != yeni["kimlik"]]
    lst.append(yeni)
    profil_dosyasi().write_text(json.dumps(lst, ensure_ascii=False, indent=1), encoding="utf-8")
    return lst


def profil_sil(ad: str, kimlik: str = "") -> List[Dict[str, Any]]:
    lst = [x for x in profilleri_oku() if not (str(x.get("ad") or "") == ad and (not kimlik or str(x.get("kimlik") or "") == kimlik))]
    profil_dosyasi().write_text(json.dumps(lst, ensure_ascii=False, indent=1), encoding="utf-8")
    return lst
