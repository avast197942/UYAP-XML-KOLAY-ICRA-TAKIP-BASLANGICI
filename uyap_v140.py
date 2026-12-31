# -*- coding: utf-8 -*-
"""v1.40.0 — elle seçilen UYAP kalem kodları ve genel hacizde para birimi."""
import copy
import re
from pathlib import Path
import xml.etree.ElementTree as ET

PARA = {
    "PRBRMTL": ("TL", "TL - Türk Lirası"),
    "PRBRMEUR": ("EUR", "EUR - Euro"),
    "PRBRMUSD": ("USD", "USD - ABD Doları"),
    "PRBRMGBP": ("GBP", "GBP - İngiliz Sterlini"),
    "PRBRMCHF": ("CHF", "CHF - İsviçre Frankı"),
}
KODLAR = {
 "7168":"Asıl Alacak (İlamsız)","7172":"Asıl Alacak","6913":"Kira Alacağı",
 "9472":"İcra İnkâr Tazminatı","9227":"Kötü Niyet Tazminatı","7176":"Çek Tazminatı",
 "7174":"Komisyon","7188":"Mahkeme Vekalet Ücreti","8709":"Yargı Giderleri","8732":"Harç",
 "8719":"Kıdem Tazminatı","6664":"İhbar Tazminatı","8723":"Fazla Mesai","9220":"UBGT Ücreti",
 "8721":"Yıllık İzin Ücreti","9984":"İşçi Ücret Alacağı","12800":"Maddi Tazminat",
 "12032":"Manevi Tazminat","10496":"Diğer Alacaklar",
}

def para_fmt(n):
    return f"{n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

def gruplar(kalemler):
    g = {}
    for k in kalemler or []:
        if not k.get("secili", True) or float(k.get("tutar") or 0) <= 0:
            continue
        p = str(k.get("para_birimi") or "TL")
        z = g.setdefault(p, [0.0, 0.0])
        z[0] += float(k.get("tutar") or 0)
        z[1] += float(k.get("islemis_faiz") or 0)
    return g

def genel_duzelt(res, genel_bilgi):
    hesap = res.get("hesap") or {}
    ks = [k for k in hesap.get("kalemler") or [] if k.get("secili", True) and float(k.get("tutar") or 0) > 0]
    g = gruplar(ks)
    if not any(p != "TL" for p in g):
        return res
    xml = res["xml"]
    kok = ET.fromstring(xml.encode("utf-8"))
    dosya = kok.find(".//dosya")
    da = dosya.find("digerAlacak")
    ps = list(g)
    by = {v[0]: (k, v[1]) for k, v in PARA.items()}
    if da is not None:
        if len(ps) == 1:
            da.set("tutarTur", by[ps[0]][0]); da.set("tutarAdi", by[ps[0]][1])
        else:
            idx = list(dosya).index(da)
            for i, p in enumerate(ps):
                nd = ET.Element("digerAlacak", dict(da.attrib))
                nd.set("id", da.get("id") if i == 0 else f"diger_{i+1}")
                nd.set("tutar", f"{g[p][0]:.2f}")
                nd.set("tutarTur", by[p][0]); nd.set("tutarAdi", by[p][1])
                for c in list(da):
                    if c.tag == "alacakKalemi":
                        if (PARA.get(c.get("tutarTur")) or PARA["PRBRMTL"])[0] == p:
                            nd.append(c)
                    else:
                        nd.append(copy.deepcopy(c))
                dosya.insert(idx + i, nd)
            dosya.remove(da)
    dayanak = str(genel_bilgi.get("dayanak_aciklama") or genel_bilgi.get("belge_turu") or "Sözleşme / Fatura").strip()
    eski = dosya.get("alacaklininTalepEttigiHak") or ""
    poz = eski.find(" TL'nin takip tarihinden")
    son = eski[poz + len(" TL"):] if poz >= 0 else "'nin tahsili talebidir."
    if len(ps) == 1:
        p = ps[0]; a, f = g[p]
        metin = f"toplam {para_fmt(a)} {p} asıl alacak ve {para_fmt(f)} {p} işlemiş faiz olmak üzere toplam {para_fmt(a+f)} {p}"
    else:
        metin = "; ".join(f"{para_fmt(g[p][0])} {p} asıl alacak ve {para_fmt(g[p][1])} {p} işlemiş faiz olmak üzere toplam {para_fmt(sum(g[p]))} {p}" for p in ps)
    dosya.set("alacaklininTalepEttigiHak", (f"{dayanak} gereğince {metin}{son}")[:1000])
    res["xml"] = serialize(xml, kok)
    return res

def serialize(eski, kok):
    m = re.match(r"^\s*(<\?xml[^>]*\?>)", eski or "")
    decl = m.group(1) if m else '<?xml version="1.0" encoding="utf-8"?>'
    return decl + "\n" + ET.tostring(kok, encoding="unicode") + "\n"

def uygula(res, form):
    if not isinstance(res, dict) or not res.get("xml") or not isinstance(form, dict):
        return res
    if isinstance(form.get("ilam"), dict):
        return res
    kalemler = form.get("kalemler")
    if not isinstance(kalemler, list):
        return res
    import uyap_ek_takipler as EK
    sec = [k for k in kalemler if isinstance(k, dict) and k.get("secili", True) is not False and EK._sayi_coz(k.get("tutar")) > 0]
    if not any(k.get("v140_kod") or k.get("v140_faiz_oran") for k in sec):
        return res
    xml = res["xml"]
    kok = ET.fromstring(xml.encode("utf-8"))
    ana = [a for a in kok.iter("alacakKalemi") if a.get("alacakKalemKodTuru") != "2" and not str(a.get("id") or "").startswith("kalem_faiz_")]
    if isinstance(form.get("genel"), dict) and len({str(k.get("para_birimi") or "TL") for k in sec}) > 1:
        grup = {}
        for k in sec:
            grup.setdefault(str(k.get("para_birimi") or "TL"), []).append(k)
        sec = [k for ls in grup.values() for k in ls]
    for a, k in zip(ana, sec):
        kod = str(k.get("v140_kod") or "").strip()
        if kod and re.fullmatch(r"[0-9]{3,6}", kod):
            a.set("alacakKalemKod", kod)
            ad = k.get("v140_kod_adi") or KODLAR.get(kod)
            if ad:
                a.set("alacakKalemAdi", str(ad))
            if k.get("v140_kod_turu") is not None:
                a.set("alacakKalemKodTuru", str(k["v140_kod_turu"]))
        if k.get("v140_faiz_oran"):
            f = a.find("faiz")
            if f is not None:
                f.set("faizOran", f"{float(k['v140_faiz_oran']):.2f}")
    res["xml"] = serialize(xml, kok)
    for alan in ("yol", "yedek"):
        try:
            if res.get(alan) and Path(res[alan]).exists():
                Path(res[alan]).write_text(res["xml"], encoding="utf-8")
        except Exception:
            pass
    return res
