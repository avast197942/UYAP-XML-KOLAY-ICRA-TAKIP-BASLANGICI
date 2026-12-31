#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
UYAP Ek Takip Türleri Motoru (2026 exchange.dtd uyumlu):
  1. Kira & Tahliye: Örnek 7 (Sadece Haciz), Örnek 13 (Haciz ve Tahliye, İİK m.269),
     Örnek 14 (Yazılı Tahliye Taahhüdü, İİK m.272 & TBK m.352/1)
  2. Nafaka & Çocuk Teslimi:
     - Ara Karar Tedbir Nafakası (İlamsız Örnek 7, mahiyetKodu="9009")
     - Nihai İlam İştirak/Yoksulluk Nafakası (İlamlı Örnek 4-5, mahiyetKodu="1045")
     - Çocuk Teslimi / Kişisel İlişki: 7343 s.K. & 5395 s.K. m.41/A gereğince
       icra XML üretilmez; ADM (Adli Destek ve Mağdur Hizmetleri Müdürlüğü) başvuru özeti üretilir.
  3. Genel Haciz (Örnek 7, mahiyetKodu="1407"): Sözleşme, fatura, makbuz, banka dekontu, cari hesap.

Tüm belge okumaları Gemini + isteğe bağlı Alibaba Qwen çapraz teyit destekler.
Tüm faiz ve XML hesaplamaları deterministik kurallı motorla yapılır.
"""

from __future__ import annotations

import base64
import calendar
import json
import re
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from xml.dom import minidom
from xml.etree import ElementTree as ET

import requests

import uyap_ilam_motor as IM


def _yuvarla(x: float) -> float:
    return round(float(x or 0.0) + 1e-12, 2)


def _sayi_coz(v: Any) -> float:
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("TL", "").replace("₺", "").replace(" ", "")
    if not s:
        return 0.0
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except Exception:
        return 0.0


def _ay_ekle(d: date, ay: int = 1) -> date:
    m = d.month - 1 + ay
    y = d.year + m // 12
    m = m % 12 + 1
    gun = min(d.day, calendar.monthrange(y, m)[1])
    return date(y, m, gun)


def _ay_adi_tr(m: int) -> str:
    adlar = [
        "", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
        "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
    ]
    return adlar[m] if 1 <= m <= 12 else str(m)


def _xml_pretty(root: ET.Element) -> str:
    ham = ET.tostring(root, encoding="utf-8")
    dom = minidom.parseString(ham)
    return IM.uyap_xml_karakter_temizle(dom.toprettyxml(indent="  ", encoding="UTF-8").decode("utf-8"))


def _taraf_ve_vekil_kur(
    dosya: ET.Element,
    vekil: Any,
    alacakli: Any,
    borclular: List[Any],
    borclu_vekilleri: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[str, List[str]]:
    """2026 DTD uyumlu <VekilKisi> (alacaklı & borçlu vekili) ve <taraf> öğelerini kurar."""
    import uyap_xml_uretici as U

    olusturucu = U.UyapXmlOlusturucu()
    has_vekil = bool(vekil and (getattr(vekil, "ad", "") or getattr(vekil, "soyad", "")))
    if has_vekil:
        olusturucu._vekil_element(dosya, vekil)

    bv_list = [
        x for x in (borclu_vekilleri or [])
        if isinstance(x, dict) and str(x.get("ad_soyad") or x.get("ad") or "").strip()
    ]
    bv_ids: List[str] = []
    for idx, bvk in enumerate(bv_list, 1):
        bv_ids.append(IM._borclu_vekil_element(dosya, bvk, idx))

    alacakli_tid = olusturucu._taraf_element(dosya, alacakli, "ALACAKLI", "21")
    if has_vekil:
        a_el = dosya.find(f".//taraf[@id='{alacakli_tid}']")
        if a_el is not None:
            ET.SubElement(a_el, "ref", {"id": "VekilKisi_1", "to": "VekilKisi"})

    borclu_tids: List[str] = []
    for b in borclular:
        tid = olusturucu._taraf_element(dosya, b, "BORÇLU", "22")
        borclu_tids.append(tid)
        if bv_ids:
            b_el = dosya.find(f".//taraf[@id='{tid}']")
            if b_el is not None:
                for vid in bv_ids:
                    ET.SubElement(b_el, "ref", {"id": vid, "to": "VekilKisi"})

    if bv_ids:
        IM.borclu_adresine_vekil_ekle(dosya, bv_list)
    return alacakli_tid, borclu_tids


def _faiz_tip_bilgi(faiz_turu: str) -> Tuple[str, str]:
    ft = str(faiz_turu or "yasal").lower().strip()
    if ft in ("ticari", "avans", "faizt00006"):
        return "FAIZT00006", "Avans Faizi (Ticari)"
    if ft in ("mevduat", "faizt00011"):
        return "FAIZT00011", "En Yüksek Banka Mevduat Faizi"
    return "FAIZT00002", "Adi Kanuni Faiz"


def _kalem_faiz_hesapla(anapara: float, faiz_turu: str, baslangic: str, takip_tarihi: str, ozel_oran: Optional[float] = None) -> Dict[str, Any]:
    """v1.16.0: dönemsel (kademeli) basit faiz. Sözleşmesel sabit oran yalnızca kullanıcı elle girdiyse uygulanır."""
    import uyap_donemsel_faiz as DF
    ft = str(faiz_turu or "yasal").lower().strip()
    if anapara <= 0 or ft in ("yok", "none", "") or not baslangic:
        return {"faiz": 0.0, "gun": 0, "detay": [], "etiket": "Faizsiz", "son_oran": 0.0, "dokum_metni": "", "sabit": False}
    b_dt = IM.tarih_coz(baslangic)
    t_dt = IM.tarih_coz(takip_tarihi) or date.today()
    if not b_dt or b_dt >= t_dt:
        return {"faiz": 0.0, "gun": 0, "detay": [], "etiket": "Başlangıç takip tarihinden sonra", "son_oran": 0.0, "dokum_metni": "", "sabit": False}
    sabit = bool(ozel_oran and ozel_oran > 0)
    r = DF.hesapla(anapara, ft, b_dt, t_dt, sabit_oran=(ozel_oran if sabit else None))
    if sabit:
        etiket = f"Sözleşmesel Sabit Faiz %{ozel_oran:g}"
    elif ft == "mevduat":
        etiket = "En Yüksek Mevduat Faizi (yıllık devre)"
    elif ft in ("ticari", "avans", "ticari_avans"):
        etiket = "Ticari Avans Faizi (dönemsel)"
    else:
        etiket = "Yasal Faiz (dönemsel)"
    return {"faiz": r["faiz"], "gun": (t_dt - b_dt).days, "detay": r.get("dokum") or [], "etiket": etiket,
            "son_oran": r.get("son_oran", 0.0), "dokum_metni": DF.dokum_metni(r.get("dokum") or []), "sabit": sabit}


def _kalem_faiz_manuel(k: Dict[str, Any], anapara: float, faiz_turu: str, baslangic: str, takip_tarihi: str,
                       ozel_oran: Optional[float] = None) -> Dict[str, Any]:
    """v1.17.0 Manuel İşlemiş Faiz sekmesi: satır bazında faiz türü seçimi, sabit oran ve elle TL tutar."""
    import uyap_donemsel_faiz as DF
    m = DF.manuel_alanlari_oku(k or {})
    ft = faiz_turu
    ozel = ozel_oran
    if m["secim"] == "sabit" and m["oran"] and m["oran"] > 0:
        ozel = m["oran"]
    elif m["secim"] in ("ticari", "ticari_avans", "yasal", "mevduat", "yok"):
        ft = m["secim"]
        ozel = None
    fh = _kalem_faiz_hesapla(anapara, ft, baslangic, takip_tarihi, ozel)
    if m["tutar"] is not None and m["tutar"] >= 0 and ft != "yok" and baslangic:
        hedef = round(float(m["tutar"]), 2)
        dk = fh.get("detay") or []
        if dk:
            dk = DF.dokum_olcekle(dk, hedef)
        elif hedef > 0:
            dk = [{"bas": baslangic, "son": takip_tarihi, "gun": fh.get("gun", 0), "oran": fh.get("son_oran", 0.0), "faiz": hedef}]
        fh = dict(fh, faiz=hedef, detay=dk, dokum_metni=DF.dokum_metni(dk), etiket=(fh.get("etiket") or "") + " · Elle girilen işlemiş faiz")
    fh = dict(fh, faiz_turu_uygulanan=ft)
    return fh


def _faiz_dokum_alanlari(fh: Dict[str, Any]) -> Dict[str, Any]:
    return {"faiz_dokum": fh.get("detay") or [], "faiz_dokum_metni": fh.get("dokum_metni") or "",
            "faiz_etiket": fh.get("etiket") or "", "son_oran": fh.get("son_oran", 0.0), "faiz_sabit": bool(fh.get("sabit"))}


def _donem_faiz_kalemleri(parent, k: Dict[str, Any], kid: int, alacakli_tid: str, borclu_tids, ad: str) -> int:
    """v1.16.0: her faiz dönemi için AYRI 7182 Geçmiş Gün Faizi <alacakKalemi> satırı ekler."""
    import uyap_donemsel_faiz as DF
    for d in (k.get("faiz_dokum") or []):
        if float(d.get("faiz") or 0) <= 0:
            continue
        ack = DF.donem_aciklama(ad, d)
        fk = ET.SubElement(parent, "alacakKalemi", {
            "id": f"kalem_faiz_{kid}_{d['bas'].replace('/', '')}",
            "alacakKalemKod": "7182",
            "alacakKalemKodTuru": "2",
            "alacakKalemAdi": "Geçmiş Gün Faizi",
            "alacakKalemKodAciklama": ack[:300],
            "alacakKalemTutar": f"{float(d['faiz']):.2f}",
            "alacakKalemIlkTutar": f"{float(d['faiz']):.2f}",
            "tutarTur": "PRBRMTL",
            "tutarAdi": "TL - Türk Lirası",
            "aciklama": ack[:300],
        })
        _fp = str(k.get("para_birimi") or "TL")
        if _fp in ("EUR", "USD", "GBP", "CHF"):
            import uyap_xml_uretici as _U
            fk.set("tutarTur", _U.PARA_BIRIMLERI[_fp]["kod"])
            fk.set("tutarAdi", _U.PARA_BIRIMLERI[_fp]["adi"])
            fk.set("dovizKurCevrimi", "0")
        ET.SubElement(fk, "ref", {"id": alacakli_tid, "to": "taraf"})
        for bt in borclu_tids:
            ET.SubElement(fk, "ref", {"id": bt, "to": "taraf"})
    return kid


# =====================================================================
# 1. KİRA & TAHLİYE (ÖRNEK 7 / 13 / 14)
# =====================================================================

def kira_uyari_kontrol(
    kira_bilgi: Dict[str, Any],
    kalemler: List[Dict[str, Any]],
    takip_tarihi: str,
) -> Dict[str, Any]:
    """TBK m. 315, 352/1, 362 ve İİK m. 269, 272 uyarılarını ve eksik alan sorularını üretir."""
    mod = str(kira_bilgi.get("mod") or "ornek13").lower().strip()
    t_dt = IM.tarih_coz(takip_tarihi) or date.today()
    kira_turu = str(kira_bilgi.get("kira_turu") or "konut_catili").lower().strip()
    sozlesme_sekli = str(kira_bilgi.get("sozlesme_sekli") or "yazili").lower().strip()
    kira_bas_dt = IM.tarih_coz(kira_bilgi.get("kira_baslangic"))
    taahhut_dt = IM.tarih_coz(kira_bilgi.get("taahhut_tarihi"))
    tahliye_dt = IM.tarih_coz(kira_bilgi.get("tahliye_tarihi"))
    adres = str(kira_bilgi.get("tasinmaz_adresi") or "").strip()
    aylik_kira = _sayi_coz(kira_bilgi.get("aylik_kira"))

    kirmizi: List[str] = []
    sari: List[str] = []
    bilgi: List[str] = []
    eksik_sorular: List[Dict[str, str]] = []

    if not adres:
        eksik_sorular.append({"alan": "tasinmaz_adresi", "soru": "Kiralanan taşınmazın açık adresi belgede okunamadı; lütfen girin."})

    if mod == "ornek14":
        if not tahliye_dt:
            eksik_sorular.append({"alan": "tahliye_tarihi", "soru": "Taahhüt edilen tahliye tarihi (GG/AA/YYYY) nedir?"})
        if not taahhut_dt:
            eksik_sorular.append({"alan": "taahhut_tarihi", "soru": "Yazılı tahliye taahhüdünün düzenleme tarihi (GG/AA/YYYY) nedir?"})
        if not kira_bas_dt:
            eksik_sorular.append({"alan": "kira_baslangic", "soru": "Kira başlangıç / taşınmaz teslim tarihi nedir? (Taahhüt geçerlilik kontrolü için gerekli)"})

        if tahliye_dt:
            son_gun = _ay_ekle(tahliye_dt, 1)
            if t_dt > son_gun:
                kirmizi.append(
                    f"1 AYLIK HAK DÜŞÜRÜCÜ SÜRE GEÇMİŞ! (TBK m. 352/1, İİK m. 272): "
                    f"Tahliye tarihi {IM.tarih_tr(tahliye_dt)} olup 1 aylık takip süresi {IM.tarih_tr(son_gun)} tarihinde dolmuştur."
                )
            elif t_dt < tahliye_dt:
                kirmizi.append(
                    f"TAHLİYE TARİHİ HENÜZ GELMEDİ! Taahhüt edilen tahliye tarihi {IM.tarih_tr(tahliye_dt)} olup "
                    f"takip tarihi ({IM.tarih_tr(t_dt)}) bundan öncedir."
                )
            else:
                kalan = (son_gun - t_dt).days
                if kalan <= 7:
                    sari.append(f"1 aylık hak düşürücü sürenin dolmasına yalnızca {kalan} gün kaldı (Son gün: {IM.tarih_tr(son_gun)}).")
                else:
                    bilgi.append(f"1 aylık hak düşürücü süre içinde (Son gün: {IM.tarih_tr(son_gun)}, kalan: {kalan} gün).")

        if taahhut_dt and kira_bas_dt and taahhut_dt <= kira_bas_dt:
            kirmizi.append(
                f"GEÇERSİZ TAAHHÜT RİSKİ! Taahhüt düzenleme tarihi ({IM.tarih_tr(taahhut_dt)}), "
                f"kira başlangıç/teslim tarihinden ({IM.tarih_tr(kira_bas_dt)}) sonra olmalıdır (TBK m. 352/1)."
            )

        sari.append("Aile konutu (TMK m. 194) ve birden fazla kiracı varsa tüm kiracıların imzasının taahhütnamede bulunduğunu kontrol edin.")
        if kira_bilgi.get("kira_sozlesmesi_ekle"):
            bilgi.append("Kira sözleşmesi Örnek 14 takibine ek olarak belirtildi.")
        else:
            bilgi.append("Yalnızca yazılı tahliye taahhüdüyle Örnek 14 takibi açılıyor (kira sözleşmesi eklenmedi).")
    else:
        # Örnek 7 veya Örnek 13
        if aylik_kira <= 0 and not kalemler:
            eksik_sorular.append({"alan": "aylik_kira", "soru": "Aylık kira bedeli belgede okunamadı; aylık tutar nedir?"})
        aktif_toplam = sum(_sayi_coz(k.get("tutar")) for k in (kalemler or []) if k.get("secili", True))
        if aktif_toplam <= 0:
            kirmizi.append("Ödenmeyen kira alacağı kalemi girilmemiş (tutar 0 TL). En az bir ödenmeyen kira ayı ekleyin.")
            eksik_sorular.append({"alan": "kalemler", "soru": "Hangi aylara ait kira bedelleri ödenmedi? Lütfen dönem ve tutar girin."})

        if mod == "ornek13":
            gun_metin = {"adi_10": "10 gün (TBK m. 315)", "konut_catili": "30 gün (TBK m. 315 — Konut/Çatılı İşyeri)", "hasilat_60": "60 gün (TBK m. 362 — Hasılat Kirası)"}.get(kira_turu, "30 gün")
            bilgi.append(f"Örnek 13 (Haciz ve Tahliye — İİK m. 269): Ödeme süresi {gun_metin}; itiraz süresi 7 gün.")
            if sozlesme_sekli == "sozlu":
                sari.append("Sözlü kira sözleşmesinde borçlu kira ilişkisini inkâr ederse icra mahkemesinde tahliye istenemeyebilir.")
        else:
            bilgi.append("Örnek 7 (Sadece Haciz — mahiyetKodu=1407): Bu yolla yalnızca kira alacağı tahsil edilir, tahliye istenmez.")

        if kira_bilgi.get("kefil_var"):
            sari.append("Kefil varsa TBK m. 583 (el yazısıyla azami tutar ve tarih) ve TBK m. 584 (eş rızası) geçerlilik şartlarını kontrol edin.")
        if kira_bilgi.get("isyeri_stopaj"):
            sari.append("İşyeri kiralarında brüt/net ve stopaj (%20) durumunu sözleşmeye göre doğrulayın.")

    return {
        "mod": mod,
        "kirmizi": kirmizi,
        "sari": sari,
        "bilgi": bilgi,
        "eksik_sorular": eksik_sorular,
        "kirmizi_var": len(kirmizi) > 0,
    }


def kira_hesapla(
    kira_bilgi: Dict[str, Any],
    kalemler: List[Dict[str, Any]],
    takip_tarihi: str,
) -> Dict[str, Any]:
    mod = str(kira_bilgi.get("mod") or "ornek13").lower().strip()
    t_str = IM.tarih_tr(IM.tarih_coz(takip_tarihi)) or datetime.now().strftime("%d/%m/%Y")
    satirlar: List[Dict[str, Any]] = []
    toplam_anapara = 0.0
    toplam_faiz = 0.0

    if mod != "ornek14":
        for i, k in enumerate(kalemler or []):
            secili = bool(k.get("secili", True))
            tutar = _yuvarla(_sayi_coz(k.get("tutar")))
            ft = str(k.get("faiz_turu") or "yasal").lower().strip()
            bas = str(k.get("faiz_baslangic") or "").strip()
            fh = _kalem_faiz_manuel(k, tutar, ft, bas, t_str) if (secili and tutar > 0) else {"faiz": 0.0, "gun": 0, "detay": [], "etiket": "Faizsiz"}
            satir_top = _yuvarla(tutar + fh["faiz"])
            if secili and tutar > 0:
                toplam_anapara = _yuvarla(toplam_anapara + tutar)
                toplam_faiz = _yuvarla(toplam_faiz + fh["faiz"])
            satirlar.append({
                "index": i,
                "donem": str(k.get("donem") or f"Kira Alacağı {i+1}").strip(),
                "tutar": tutar,
                "faiz_turu": fh.get("faiz_turu_uygulanan", ft),
                "faiz_baslangic": bas,
                "islemis_faiz": fh["faiz"],
                **_faiz_dokum_alanlari(fh),
                "toplam": satir_top,
                "gun": fh["gun"],
                "secili": secili,
            })

    uyarilar = kira_uyari_kontrol(kira_bilgi, kalemler, t_str)
    return {
        "mod": mod,
        "takip_tarihi": t_str,
        "kalemler": satirlar,
        "toplam_anapara": toplam_anapara,
        "toplam_faiz": toplam_faiz,
        "genel_toplam": _yuvarla(toplam_anapara + toplam_faiz),
        "uyarilar": uyarilar,
    }


def kira_xml_uret(
    vekil: Any,
    alacakli: Any,
    borclular: List[Any],
    kira_bilgi: Dict[str, Any],
    kalemler: List[Dict[str, Any]],
    takip_tarihi: str,
    borclu_vekilleri: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """2026 exchange.dtd uyumlu Kira Örnek 7 / Örnek 13 / Örnek 14 XML üretir."""
    hesap = kira_hesapla(kira_bilgi, kalemler, takip_tarihi)
    mod = hesap["mod"]
    t_str = hesap["takip_tarihi"]
    kira_turu = str(kira_bilgi.get("kira_turu") or "konut_catili").lower().strip()
    gun_say = {"adi_10": "10", "konut_catili": "30", "hasilat_60": "60"}.get(kira_turu, "30")
    soz_sekli = "S" if str(kira_bilgi.get("sozlesme_sekli") or "yazili").lower().strip() == "sozlu" else "B"
    kira_bas = IM.tarih_tr(IM.tarih_coz(kira_bilgi.get("kira_baslangic"))) or str(kira_bilgi.get("kira_baslangic") or "").strip()
    kira_bit = IM.tarih_tr(IM.tarih_coz(kira_bilgi.get("kira_bitis"))) or str(kira_bilgi.get("kira_bitis") or "").strip()
    taahhut_tar = IM.tarih_tr(IM.tarih_coz(kira_bilgi.get("taahhut_tarihi"))) or str(kira_bilgi.get("taahhut_tarihi") or "").strip()
    tahliye_tar = IM.tarih_tr(IM.tarih_coz(kira_bilgi.get("tahliye_tarihi"))) or str(kira_bilgi.get("tahliye_tarihi") or "").strip()
    adres = str(kira_bilgi.get("tasinmaz_adresi") or "").strip()
    aylik = _yuvarla(_sayi_coz(kira_bilgi.get("aylik_kira")))
    soz_ekle = bool(kira_bilgi.get("kira_sozlesmesi_ekle", True))

    bv_list = [x for x in (borclu_vekilleri or []) if isinstance(x, dict) and str(x.get("ad_soyad") or x.get("ad") or "").strip()]
    bv_not = ""
    if bv_list:
        bv_not = " (Tebligat K. m. 11 gereğince borçlu vekili Av. " + ", ".join(str(x.get("ad_soyad") or x.get("ad")).strip() for x in bv_list) + " adına tebligat çıkarılması talebiyle.)"

    if mod == "ornek14":
        takip_yolu, takip_sekli, mahiyet = "4", "0", ""
        aciklama48 = "Tahliye"
        ek_not = f" {kira_bas} başlangıç tarihli kira sözleşmesi ekte sunulmuştur." if (soz_ekle and kira_bas) else (" Kira sözleşmesi ekte sunulmuştur." if soz_ekle else " Yalnızca yazılı tahliye taahhüdüne dayanılmaktadır.")
        talep = (
            f"{taahhut_tar or 'belirtilen'} düzenleme tarihli yazılı tahliye taahhüdü uyarınca "
            f"{tahliye_tar or 'belirtilen'} tarihinde tahliye edileceği taahhüt edilen kiralanan taşınmazın "
            f"İİK m. 272 ve TBK m. 352/1 gereğince tahliyesi ve teslimi talebidir.{ek_not}{bv_not}"
        )
        belirleyici = f"{alacakli.ad} - {borclular[0].ad} (Örnek 14 Tahliye Taahhüdü)"
        kontrat_hazir = kira_bas if (soz_ekle and kira_bas) else (taahhut_tar or t_str)
        kontrat_acik = (
            f"Yazılı tahliye taahhüdü (düzenleme: {taahhut_tar}, tahliye: {tahliye_tar}). "
            + ("Kira sözleşmesi eklenmiştir." if soz_ekle else "Yalnızca yazılı tahliye taahhüdü sunulmuştur.")
        )
        soz_sekli = "B"
    elif mod == "ornek13":
        takip_yolu, takip_sekli, mahiyet = "4", "1", ""
        aciklama48 = f"Haciz ve Tahliye (kira borcu {gun_say} gün içinde ödenmezse akdin feshi ve tahliye talep edilecektir)"
        donemler = ", ".join(k["donem"] for k in hesap["kalemler"] if k["secili"] and k["tutar"] > 0)
        talep = (
            f"{kira_bas or 'belirtilen'} tarihli kira sözleşmesine göre ödenmeyen {donemler} kira bedeli toplam "
            f"{IM._tr_sayi(hesap['toplam_anapara'])} TL asıl alacak ve {IM._tr_sayi(hesap['toplam_faiz'])} TL işlemiş faiz "
            f"olmak üzere toplam {IM._tr_sayi(hesap['genel_toplam'])} TL'nin işleyecek yasal faizi, icra giderleri ve "
            f"vekâlet ücreti ile birlikte tahsili ile {gun_say} günlük yasal sürede ödenmemesi hâlinde kiralananın tahliyesi ve teslimi talebidir.{bv_not}"
        )
        belirleyici = f"{alacakli.ad} - {borclular[0].ad} (Örnek 13 Haciz ve Tahliye)"
        kontrat_hazir = kira_bas or t_str
        kontrat_acik = f"{kira_bas} tarihli kira sözleşmesi; aylık kira {IM._tr_sayi(aylik)} TL ({gun_say} gün ihtarlı Haciz ve Tahliye)"
    else:
        # Örnek 7 (Sadece Haciz)
        takip_yolu, takip_sekli, mahiyet = "0", "0", "1407"
        aciklama48 = "Haciz"
        donemler = ", ".join(k["donem"] for k in hesap["kalemler"] if k["secili"] and k["tutar"] > 0)
        talep = (
            f"{kira_bas or 'belirtilen'} tarihli kira sözleşmesinden kaynaklanan ödenmeyen {donemler} kira bedeli toplam "
            f"{IM._tr_sayi(hesap['toplam_anapara'])} TL asıl alacak ve {IM._tr_sayi(hesap['toplam_faiz'])} TL işlemiş faiz "
            f"olmak üzere toplam {IM._tr_sayi(hesap['genel_toplam'])} TL'nin takip tarihinden itibaren işleyecek yasal faizi, "
            f"icra giderleri ve vekâlet ücreti ile birlikte tahsili talebidir (sadece haciz, tahliye talep edilmemektedir).{bv_not}"
        )
        belirleyici = f"{alacakli.ad} - {borclular[0].ad} (Örnek 7 Kira Sadece Haciz)"
        kontrat_hazir = kira_bas or t_str
        kontrat_acik = f"{kira_bas} tarihli kira sözleşmesi; aylık kira {IM._tr_sayi(aylik)} TL (Sadece Haciz — Örnek 7)"

    root = ET.Element("exchangeData")
    ET.SubElement(root, "exchangeHeader", {"versiyon": "1.2"})
    dosyalar = ET.SubElement(root, "dosyalar")

    d_attrs = {
        "id": "dosya_1",
        "dosyaTipi": "Genel İcra Dairesi",
        "dosyaTuru": "0",
        "takipTuru": "1",
        "takipYolu": takip_yolu,
        "takipSekli": takip_sekli,
        "BK84MaddeUygulansin": "H",
        "BSMV5Uygulansin": "H",
        "BSMV15Uygulansin": "H",
        "KKDFUygulansin": "H",
        "dosyaBelirleyicisi": belirleyici[:120],
        "alacaklininTalepEttigiHak": talep[:1000],
        "aciklama48e9": aciklama48[:250],
    }
    if mahiyet:
        d_attrs["mahiyetKodu"] = mahiyet
    dosya = ET.SubElement(dosyalar, "dosya", d_attrs)

    alacakli_tid, borclu_tids = _taraf_ve_vekil_kur(dosya, vekil, alacakli, borclular, borclu_vekilleri)

    kk = ET.SubElement(dosya, "kontratKefil", {"id": "kk_1"})
    k_attrs = {
        "id": "kontrat_1",
        "sozlesmeSozluBelgeli": soz_sekli,
        "tutarTur": "PRBRMTL",
        "tutarTurAciklama": "TL - Türk Lirası",
        "aciklama": kontrat_acik[:500],
    }
    if aylik > 0:
        k_attrs["belgeninTutari"] = f"{aylik:.2f}"
    if kontrat_hazir:
        k_attrs["hazirlanisTarihi"] = kontrat_hazir
    if kira_bas:
        k_attrs["gecerlilikBaslangicTarihi"] = kira_bas
    if kira_bit:
        k_attrs["gecerlilikSonlanmaTarihi"] = kira_bit
    if adres:
        k_attrs["adresAciklama"] = adres[:250]

    kontrat = ET.SubElement(kk, "kontrat", k_attrs)

    if mod != "ornek14":
        kid = 1
        for k in hesap["kalemler"]:
            if not k["secili"] or k["tutar"] <= 0:
                continue
            ak = ET.SubElement(kontrat, "alacakKalemi", {
                "id": f"kalem_{kid}",
                "alacakKalemKod": "6913",
                "alacakKalemKodTuru": "1",
                "alacakKalemAdi": "Kira Alacağı",
                "alacakKalemKodAciklama": k["donem"][:120],
                "alacakKalemTutar": f"{k['tutar']:.2f}",
                "alacakKalemIlkTutar": f"{k['tutar']:.2f}",
                "tutarTur": "PRBRMTL",
                "tutarAdi": "TL - Türk Lirası",
                "aciklama": k["donem"][:250],
            })
            if k["faiz_baslangic"] and k["faiz_turu"] != "yok":
                fkod, fad = _faiz_tip_bilgi(k["faiz_turu"])
                ET.SubElement(ak, "faiz", {
                    "id": f"faiz_{kid}",
                    "baslangicTarihi": k["faiz_baslangic"],
                    "faizTipKod": fkod,
                    "faizTipKodAciklama": fad,
                    "faizSureTip": "2",
                })
            ET.SubElement(ak, "ref", {"id": alacakli_tid, "to": "taraf"})
            for bt in borclu_tids:
                ET.SubElement(ak, "ref", {"id": bt, "to": "taraf"})
            _donem_faiz_kalemleri(kontrat, k, kid, alacakli_tid, borclu_tids, str(k.get("donem") or "Kira Alacağı"))
            kid += 1

    ET.SubElement(kontrat, "ref", {"id": alacakli_tid, "to": "taraf"})
    for bt in borclu_tids:
        ET.SubElement(kontrat, "ref", {"id": bt, "to": "taraf"})

    if adres:
        ET.SubElement(kk, "adres", {
            "id": "adr_tasinmaz",
            "adresTuru": "ADRTR00001",
            "adresTuruAciklama": "Yurt İçi İkametgah Adresi",
            "adres": adres[:250],
        })

    return {"xml": _xml_pretty(root), "hesap": hesap}


# =====================================================================
# 2. NAFAKA & ÇOCUK TESLİMİ (ADM)
# =====================================================================

def nafaka_hesapla(
    nafaka_bilgi: Dict[str, Any],
    kalemler: List[Dict[str, Any]],
    takip_tarihi: str,
) -> Dict[str, Any]:
    t_str = IM.tarih_tr(IM.tarih_coz(takip_tarihi)) or datetime.now().strftime("%d/%m/%Y")
    yol = str(nafaka_bilgi.get("yol") or "ilam").lower().strip()  # "ara_karar" | "ilam"
    aylik_nafaka = _yuvarla(_sayi_coz(nafaka_bilgi.get("aylik_nafaka")))
    isleyecek_talep = bool(nafaka_bilgi.get("isleyecek_talep", True))

    kirmizi: List[str] = []
    sari: List[str] = []
    bilgi: List[str] = []
    eksik_sorular: List[Dict[str, str]] = []

    if yol == "ara_karar":
        bilgi.append("Ara Karar Tedbir Nafakası → İlamsız Genel Haciz (Örnek 7, mahiyetKodu=9009). Kesinleşme aranmaz.")
    else:
        bilgi.append("Nihai İlam İştirak/Yoksulluk Nafakası → İlamlı İcra (Örnek 4-5, mahiyetKodu=1045).")
        if str(nafaka_bilgi.get("nafaka_turu") or "").lower() in ("yoksulluk", "istirak", "iştirak"):
            sari.append("Boşanmanın eki niteliğindeki yoksulluk/iştirak nafakası için boşanma hükmünün kesinleşip kesinleşmediğini kontrol edin (HMK m. 367/2).")

    if not str(nafaka_bilgi.get("mahkeme") or "").strip():
        eksik_sorular.append({"alan": "mahkeme", "soru": "Kararı veren mahkeme adı belgede okunamadı; lütfen girin."})
    if not str(nafaka_bilgi.get("esas_no") or "").strip():
        eksik_sorular.append({"alan": "esas_no", "soru": "Dosya Esas No nedir?"})
    if aylik_nafaka <= 0 and not kalemler:
        eksik_sorular.append({"alan": "aylik_nafaka", "soru": "Aylık nafaka tutarı belgede okunamadı; aylık tutar nedir?"})

    # Eğer manuel kalem yoksa ve aylık nafaka + başlangıç tarihi verilmişse birikmiş ayları otomatik üret
    calisilacak = list(kalemler or [])
    if not calisilacak and aylik_nafaka > 0:
        bas_dt = IM.tarih_coz(nafaka_bilgi.get("baslangic_tarihi"))
        t_dt = IM.tarih_coz(t_str) or date.today()
        if bas_dt and bas_dt <= t_dt:
            cur = bas_dt
            sayac = 0
            while cur <= t_dt and sayac < 120:
                calisilacak.append({
                    "aciklama": f"{_ay_adi_tr(cur.month)} {cur.year} Birikmiş Nafaka",
                    "tutar": aylik_nafaka,
                    "faiz_turu": "yasal",
                    "faiz_baslangic": IM.tarih_tr(cur),
                    "kod": "7172" if yol == "ilam" else "7168",
                    "secili": True,
                })
                cur = _ay_ekle(cur, 1)
                sayac += 1

    satirlar: List[Dict[str, Any]] = []
    toplam_anapara = 0.0
    toplam_faiz = 0.0
    for i, k in enumerate(calisilacak):
        secili = bool(k.get("secili", True))
        tutar = _yuvarla(_sayi_coz(k.get("tutar")))
        ft = str(k.get("faiz_turu") or "yasal").lower().strip()
        bas = str(k.get("faiz_baslangic") or "").strip()
        fh = _kalem_faiz_manuel(k, tutar, ft, bas, t_str) if (secili and tutar > 0) else {"faiz": 0.0, "gun": 0, "detay": [], "etiket": "Faizsiz"}
        satir_top = _yuvarla(tutar + fh["faiz"])
        if secili and tutar > 0:
            toplam_anapara = _yuvarla(toplam_anapara + tutar)
            toplam_faiz = _yuvarla(toplam_faiz + fh["faiz"])
        satirlar.append({
            "index": i,
            "aciklama": str(k.get("aciklama") or f"Birikmiş Nafaka {i+1}").strip(),
            "kod": str(k.get("kod") or ("7172" if yol == "ilam" else "7168")).strip(),
            "tutar": tutar,
            "para_birimi": str(k.get("para_birimi") or "TL").upper() if str(k.get("para_birimi") or "TL").upper() in ("TL","EUR","USD","GBP","CHF") else "TL",
            "faiz_turu": fh.get("faiz_turu_uygulanan", ft),
            "faiz_baslangic": bas,
            "islemis_faiz": fh["faiz"],
                **_faiz_dokum_alanlari(fh),
            "toplam": satir_top,
            "gun": fh["gun"],
            "secili": secili,
        })

    if toplam_anapara <= 0 and not isleyecek_talep:
        kirmizi.append("Ne birikmiş nafaka tutarı ne de işleyecek aylık nafaka seçili. En az birini girin.")

    return {
        "yol": yol,
        "takip_tarihi": t_str,
        "aylik_nafaka": aylik_nafaka,
        "isleyecek_talep": isleyecek_talep,
        "kalemler": satirlar,
        "toplam_anapara": toplam_anapara,
        "toplam_faiz": toplam_faiz,
        "genel_toplam": _yuvarla(toplam_anapara + toplam_faiz),
        "uyarilar": {
            "kirmizi": kirmizi,
            "sari": sari,
            "bilgi": bilgi,
            "eksik_sorular": eksik_sorular,
            "kirmizi_var": len(kirmizi) > 0,
        },
    }


def nafaka_xml_uret(
    vekil: Any,
    alacakli: Any,
    borclular: List[Any],
    nafaka_bilgi: Dict[str, Any],
    kalemler: List[Dict[str, Any]],
    takip_tarihi: str,
    borclu_vekilleri: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """2026 DTD uyumlu Nafaka XML üretir:
       - yol='ara_karar' -> İlamsız Örnek 7 (mahiyetKodu='9009', <digerAlacak>)
       - yol='ilam'      -> İlamlı Örnek 4-5 (mahiyetKodu='1045', <ilam>)
    """
    hesap = nafaka_hesapla(nafaka_bilgi, kalemler, takip_tarihi)
    yol = hesap["yol"]
    t_str = hesap["takip_tarihi"]
    mahkeme = str(nafaka_bilgi.get("mahkeme") or "AİLE MAHKEMESİ").strip()
    esas = str(nafaka_bilgi.get("esas_no") or "").strip()
    karar = str(nafaka_bilgi.get("karar_no") or "").strip()
    karar_tar = IM.tarih_tr(IM.tarih_coz(nafaka_bilgi.get("karar_tarihi"))) or str(nafaka_bilgi.get("karar_tarihi") or "").strip()
    nafaka_turu = str(nafaka_bilgi.get("nafaka_turu") or ("tedbir" if yol == "ara_karar" else "istirak")).strip()
    aylik = hesap["aylik_nafaka"]
    artis = str(nafaka_bilgi.get("artis_orani") or "").strip()

    isleyecek_metin = ""
    if hesap["isleyecek_talep"] and aylik > 0:
        isleyecek_metin = f" Ayrıca takip tarihinden itibaren her ay işleyecek aylık {IM._tr_sayi(aylik)} TL {nafaka_turu} nafakasının"
        if artis:
            isleyecek_metin += f" ({artis} artış oranıyla)"
        isleyecek_metin += " muacceliyet tarihlerinden itibaren yasal faiziyle birlikte tahsili talep edilir."

    bv_list = [x for x in (borclu_vekilleri or []) if isinstance(x, dict) and str(x.get("ad_soyad") or x.get("ad") or "").strip()]
    bv_not = ""
    if bv_list:
        bv_not = " (Tebligat K. m. 11 gereğince borçlu vekili Av. " + ", ".join(str(x.get("ad_soyad") or x.get("ad")).strip() for x in bv_list) + " adına tebligat çıkarılması talebiyle.)"

    talep = (
        f"{mahkeme} {esas} E." + (f" {karar} K." if karar else "") + (f" ({karar_tar} tarihli)" if karar_tar else "")
        + f" sayılı kararı gereğince birikmiş {IM._tr_sayi(hesap['toplam_anapara'])} TL nafaka alacağı ve "
        + f"{IM._tr_sayi(hesap['toplam_faiz'])} TL işlemiş yasal faiz olmak üzere toplam "
        + f"{IM._tr_sayi(hesap['genel_toplam'])} TL'nin tahsili.{isleyecek_metin}{bv_not}"
    )

    root = ET.Element("exchangeData")
    ET.SubElement(root, "exchangeHeader", {"versiyon": "1.2"})
    dosyalar = ET.SubElement(root, "dosyalar")

    if yol == "ara_karar":
        dosya = ET.SubElement(dosyalar, "dosya", {
            "id": "dosya_1",
            "dosyaTipi": "Genel İcra Dairesi",
            "dosyaTuru": "0",
            "takipTuru": "1",
            "takipYolu": "0",
            "takipSekli": "0",
            "mahiyetKodu": "9009",
            "BK84MaddeUygulansin": "H",
            "BSMV5Uygulansin": "H",
            "BSMV15Uygulansin": "H",
            "KKDFUygulansin": "H",
            "dosyaBelirleyicisi": f"{mahkeme} {esas} E. Tedbir Nafakası (Örnek 7)"[:120],
            "alacaklininTalepEttigiHak": talep[:1000],
            "aciklama48e9": f"Haciz (Tedbir Nafakası - Birikmiş + İşleyecek Aylık {IM._tr_sayi(aylik)} TL)"[:250],
        })
        alacakli_tid, borclu_tids = _taraf_ve_vekil_kur(dosya, vekil, alacakli, borclular, borclu_vekilleri)

        da = ET.SubElement(dosya, "digerAlacak", {
            "id": "diger_1",
            "digerAlacakAciklama": f"{mahkeme} {esas} E. {karar_tar} tarihli ara karar - {nafaka_turu} nafakası"[:250],
            "tarih": karar_tar or t_str,
            "tutar": f"{(hesap['toplam_anapara'] or aylik):.2f}",
            "tutarTur": "PRBRMTL",
            "tutarAdi": "TL - Türk Lirası",
        })
        kid = 1
        for k in hesap["kalemler"]:
            if not k["secili"] or k["tutar"] <= 0:
                continue
            ak = ET.SubElement(da, "alacakKalemi", {
                "id": f"kalem_{kid}",
                "alacakKalemKod": "7168",
                "alacakKalemKodTuru": "1",
                "alacakKalemAdi": "Asıl Alacak",
                "alacakKalemKodAciklama": k["aciklama"][:120],
                "alacakKalemTutar": f"{k['tutar']:.2f}",
                "alacakKalemIlkTutar": f"{k['tutar']:.2f}",
                "tutarTur": "PRBRMTL",
                "tutarAdi": "TL - Türk Lirası",
                "aciklama": k["aciklama"][:250],
            })
            if k["faiz_baslangic"] and k["faiz_turu"] != "yok":
                fkod, fad = _faiz_tip_bilgi(k["faiz_turu"])
                ET.SubElement(ak, "faiz", {
                    "id": f"faiz_{kid}",
                    "baslangicTarihi": k["faiz_baslangic"],
                    "faizTipKod": fkod,
                    "faizTipKodAciklama": fad,
                    "faizSureTip": "2",
                })
            ET.SubElement(ak, "ref", {"id": alacakli_tid, "to": "taraf"})
            for bt in borclu_tids:
                ET.SubElement(ak, "ref", {"id": bt, "to": "taraf"})
            _donem_faiz_kalemleri(da, k, kid, alacakli_tid, borclu_tids, str(k.get("aciklama") or "Birikmiş Nafaka"))
            kid += 1
        ET.SubElement(da, "ref", {"id": alacakli_tid, "to": "taraf"})
        for bt in borclu_tids:
            ET.SubElement(da, "ref", {"id": bt, "to": "taraf"})
    else:
        # İlamlı Nafaka (Örnek 4-5, mahiyetKodu="1045")
        esas_yil, esas_sira = IM._no_bol(esas)
        karar_yil, karar_sira = IM._no_bol(karar)
        dosya = ET.SubElement(dosyalar, "dosya", {
            "id": "dosya_1",
            "dosyaTipi": "Genel İcra Dairesi",
            "dosyaTuru": "0",
            "takipTuru": "0",
            "takipYolu": "1",
            "takipSekli": "0",
            "mahiyetKodu": "1045",
            "BK84MaddeUygulansin": "H",
            "BSMV5Uygulansin": "H",
            "BSMV15Uygulansin": "H",
            "KKDFUygulansin": "H",
            "dosyaBelirleyicisi": f"{mahkeme} {esas} E. {karar} K. Nafaka İlamı"[:120],
            "alacaklininTalepEttigiHak": talep[:1000],
            "aciklama48e9": f"İlamlı Nafaka (Birikmiş + İşleyecek Aylık {IM._tr_sayi(aylik)} TL)"[:250],
        })
        alacakli_tid, borclu_tids = _taraf_ve_vekil_kur(dosya, vekil, alacakli, borclular, borclu_vekilleri)

        ilam_attrs = {
            "id": "ilam_1",
            "ilamiVerenMahkeme": mahkeme[:120],
            "ilamAciklama": f"{nafaka_turu.title()} Nafakası (Aylık {IM._tr_sayi(aylik)} TL)"[:250],
        }
        if karar_tar:
            ilam_attrs["ilamTarihi"] = karar_tar
        if esas_yil:
            ilam_attrs["ilamDosyaNoYil"] = esas_yil
        if esas_sira:
            ilam_attrs["ilamDosyaSira"] = esas_sira
        if karar_yil:
            ilam_attrs["ilamKararNoYil"] = karar_yil
        if karar_sira:
            ilam_attrs["ilamKararSira"] = karar_sira
        kes_tar = IM.tarih_tr(IM.tarih_coz(nafaka_bilgi.get("kesinlesme_tarihi")))
        if kes_tar:
            ilam_attrs["kesinlesmeTarih"] = kes_tar

        ilam_el = ET.SubElement(dosya, "ilam", ilam_attrs)
        kid = 1
        for k in hesap["kalemler"]:
            if not k["secili"] or k["tutar"] <= 0:
                continue
            kod = k["kod"] if k["kod"] in ("7172", "7188", "8709", "8732") else "7172"
            kod_ad = {"7172": "Asıl Alacak", "7188": "İlam Vekalet Ücreti", "8709": "Yargılama Gideri", "8732": "Harç"}.get(kod, "Asıl Alacak")
            ak = ET.SubElement(ilam_el, "alacakKalemi", {
                "id": f"kalem_{kid}",
                "alacakKalemKod": kod,
                "alacakKalemKodTuru": "1" if kod == "7172" else "0",
                "alacakKalemAdi": kod_ad,
                "alacakKalemKodAciklama": k["aciklama"][:120],
                "alacakKalemTutar": f"{k['tutar']:.2f}",
                "alacakKalemIlkTutar": f"{k['tutar']:.2f}",
                "tutarTur": "PRBRMTL",
                "tutarAdi": "TL - Türk Lirası",
                "aciklama": k["aciklama"][:250],
            })
            if k["faiz_baslangic"] and k["faiz_turu"] != "yok":
                fkod, fad = _faiz_tip_bilgi(k["faiz_turu"])
                ET.SubElement(ak, "faiz", {
                    "id": f"faiz_{kid}",
                    "baslangicTarihi": k["faiz_baslangic"],
                    "faizTipKod": fkod,
                    "faizTipKodAciklama": fad,
                    "faizSureTip": "2",
                })
            ET.SubElement(ak, "ref", {"id": alacakli_tid, "to": "taraf"})
            for bt in borclu_tids:
                ET.SubElement(ak, "ref", {"id": bt, "to": "taraf"})
            _donem_faiz_kalemleri(ilam_el, k, kid, alacakli_tid, borclu_tids, str(k.get("aciklama") or "Birikmiş Nafaka"))
            kid += 1

    return {"xml": _xml_pretty(root), "hesap": hesap}


def cocuk_teslimi_adm_ozet(bilgi: Dict[str, Any]) -> Dict[str, Any]:
    """7343 s.K. & 5395 s.K. m.41/A gereğince İcra XML yerine ADM Başvuru Bilgi Özeti üretir."""
    mahkeme = str(bilgi.get("mahkeme") or "AİLE MAHKEMESİ").strip()
    esas = str(bilgi.get("esas_no") or "").strip()
    karar = str(bilgi.get("karar_no") or "").strip()
    karar_tar = str(bilgi.get("karar_tarihi") or "").strip()
    talep_eden = str(bilgi.get("talep_eden") or "").strip()
    karsi_taraf = str(bilgi.get("karsi_taraf") or "").strip()
    cocuklar = str(bilgi.get("cocuklar") or "").strip()
    duzenleme = str(bilgi.get("kisisel_iliski_duzenlemesi") or "").strip()
    il_ilce = str(bilgi.get("adliye") or "YEREL ADLİYE").strip()

    metin = "\n".join([
        f"T.C. {il_ilce.upper()} ADLİ DESTEK VE MAĞDUR HİZMETLERİ MÜDÜRLÜĞÜNE (ADM)",
        "",
        "KONU: 7343 sayılı Kanun ve 5395 sayılı Çocuk Koruma Kanunu m. 41/A uyarınca Çocuk Teslimi / Çocukla Kişisel İlişki Kurulması Kararının Yerine Getirilmesi Talebidir.",
        "",
        "DAYANAK KARAR:",
        f"- Mahkeme: {mahkeme}",
        f"- Esas / Karar No: {esas} E. / {karar} K.",
        f"- Karar Tarihi: {karar_tar}",
        "",
        "TARAFLAR VE ÇOCUK BİLGİLERİ:",
        f"- Talep Eden (Hak Sahibi): {talep_eden}",
        f"- Yükümlü (Karşı Taraf): {karsi_taraf}",
        f"- Çocuk(lar): {cocuklar}",
        "",
        "KARARDAKİ TESLİM / KİŞİSEL İLİŞKİ DÜZENLEMESİ:",
        duzenleme or "(Mahkeme kararındaki hüküm fıkrası eklenecektir.)",
        "",
        "YASAL NOT: 7343 sayılı Kanun ile İİK m. 25, 25/a, 25/b yürürlükten kaldırılmış olup çocuk teslimi ve kişisel ilişki işlemleri icra dairelerinden (UYAP e-İcra XML ile) DEĞİL, Adli Destek ve Mağdur Hizmetleri Müdürlüğü (ADM) üzerinden harçsız olarak yürütülmektedir.",
    ])
    return {
        "ok": True,
        "uyari": "Çocuk Teslimi ve Kişisel İlişki İcra Dairesinden (UYAP e-İcra XML ile) Yapılmaz! (7343 s.K., 5395 s.K. m. 41/A)",
        "adm_ozet": metin,
    }


# =====================================================================
# 3. GENEL HACİZ (ÖRNEK 7 — SÖZLEŞME / FATURA / MAKBUZ / DEKONT)
# =====================================================================

def genel_hesapla(
    genel_bilgi: Dict[str, Any],
    kalemler: List[Dict[str, Any]],
    takip_tarihi: str,
) -> Dict[str, Any]:
    t_str = IM.tarih_tr(IM.tarih_coz(takip_tarihi)) or datetime.now().strftime("%d/%m/%Y")
    belge_turu = str(genel_bilgi.get("belge_turu") or "fatura").strip()
    kirmizi: List[str] = []
    sari: List[str] = []
    bilgi: List[str] = [f"Genel Haciz Yoluyla İlamsız Takip (Örnek 7, mahiyetKodu=1407) — Dayanak: {belge_turu}. İtiraz süresi 7 gündür (İİK m. 62)."]
    eksik_sorular: List[Dict[str, str]] = []

    if not str(genel_bilgi.get("dayanak_aciklama") or "").strip():
        eksik_sorular.append({"alan": "dayanak_aciklama", "soru": "Alacağın dayanağı (sözleşme/fatura/dekont tarih ve no) nedir?"})

    satirlar: List[Dict[str, Any]] = []
    toplam_anapara = 0.0
    toplam_faiz = 0.0
    for i, k in enumerate(kalemler or []):
        secili = bool(k.get("secili", True))
        tutar = _yuvarla(_sayi_coz(k.get("tutar")))
        ft = str(k.get("faiz_turu") or "yasal").lower().strip()
        bas = str(k.get("faiz_baslangic") or "").strip()
        ozel = _sayi_coz(k.get("ozel_oran")) if k.get("ozel_oran") else None
        fh = _kalem_faiz_manuel(k, tutar, ft, bas, t_str, ozel) if (secili and tutar > 0) else {"faiz": 0.0, "gun": 0, "detay": [], "etiket": "Faizsiz"}
        satir_top = _yuvarla(tutar + fh["faiz"])
        if secili and tutar > 0:
            toplam_anapara = _yuvarla(toplam_anapara + tutar)
            toplam_faiz = _yuvarla(toplam_faiz + fh["faiz"])
        satirlar.append({
            "index": i,
            "aciklama": str(k.get("aciklama") or f"Asıl Alacak {i+1}").strip(),
            "tutar": tutar,
            "para_birimi": str(k.get("para_birimi") or "TL").upper() if str(k.get("para_birimi") or "TL").upper() in ("TL","EUR","USD","GBP","CHF") else "TL",
            "faiz_turu": fh.get("faiz_turu_uygulanan", ft),
            "faiz_baslangic": bas,
            "islemis_faiz": fh["faiz"],
                **_faiz_dokum_alanlari(fh),
            "toplam": satir_top,
            "gun": fh["gun"],
            "secili": secili,
        })

    if toplam_anapara <= 0:
        kirmizi.append("Geçerli tutara sahip en az bir alacak kalemi girilmelidir.")
        eksik_sorular.append({"alan": "kalemler", "soru": "Talep edilecek alacak kalemleri ve tutarları nedir?"})

    if any(k["faiz_turu"] in ("ticari", "avans") for k in satirlar if k["secili"]):
        sari.append("Ticari avans faizi yalnızca her iki tarafın tacir olduğu veya ticari iş niteliğindeki alacaklarda istenebilir (3095 s.K. m. 2/2).")

    return {
        "takip_tarihi": t_str,
        "kalemler": satirlar,
        "toplam_anapara": toplam_anapara,
        "toplam_faiz": toplam_faiz,
        "genel_toplam": _yuvarla(toplam_anapara + toplam_faiz),
        "uyarilar": {
            "kirmizi": kirmizi,
            "sari": sari,
            "bilgi": bilgi,
            "eksik_sorular": eksik_sorular,
            "kirmizi_var": len(kirmizi) > 0,
        },
    }


def genel_xml_uret(
    vekil: Any,
    alacakli: Any,
    borclular: List[Any],
    genel_bilgi: Dict[str, Any],
    kalemler: List[Dict[str, Any]],
    takip_tarihi: str,
    borclu_vekilleri: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """2026 DTD uyumlu Genel Haciz (Örnek 7, mahiyetKodu='1407', <digerAlacak>) XML üretir."""
    hesap = genel_hesapla(genel_bilgi, kalemler, takip_tarihi)
    t_str = hesap["takip_tarihi"]
    belge_turu = str(genel_bilgi.get("belge_turu") or "Sözleşme / Fatura").strip()
    dayanak = str(genel_bilgi.get("dayanak_aciklama") or belge_turu).strip()
    belge_tar = IM.tarih_tr(IM.tarih_coz(genel_bilgi.get("belge_tarihi"))) or t_str
    belge_no = str(genel_bilgi.get("belge_no") or "").strip()

    bv_list = [x for x in (borclu_vekilleri or []) if isinstance(x, dict) and str(x.get("ad_soyad") or x.get("ad") or "").strip()]
    bv_not = ""
    if bv_list:
        bv_not = " (Tebligat K. m. 11 gereğince borçlu vekili Av. " + ", ".join(str(x.get("ad_soyad") or x.get("ad")).strip() for x in bv_list) + " adına tebligat çıkarılması talebiyle.)"

    talep = (
        f"{dayanak} gereğince toplam {IM._tr_sayi(hesap['toplam_anapara'])} TL asıl alacak ve "
        f"{IM._tr_sayi(hesap['toplam_faiz'])} TL işlemiş faiz olmak üzere toplam "
        f"{IM._tr_sayi(hesap['genel_toplam'])} TL'nin takip tarihinden itibaren işleyecek faizi, "
        f"icra giderleri ve vekâlet ücreti ile birlikte tahsili talebidir.{bv_not}"
    )

    root = ET.Element("exchangeData")
    ET.SubElement(root, "exchangeHeader", {"versiyon": "1.2"})
    dosyalar = ET.SubElement(root, "dosyalar")

    dosya = ET.SubElement(dosyalar, "dosya", {
        "id": "dosya_1",
        "dosyaTipi": "Genel İcra Dairesi",
        "dosyaTuru": "0",
        "takipTuru": "1",
        "takipYolu": "0",
        "takipSekli": "0",
        "mahiyetKodu": "1407",
        "BK84MaddeUygulansin": "H",
        "BSMV5Uygulansin": "H",
        "BSMV15Uygulansin": "H",
        "KKDFUygulansin": "H",
        "dosyaBelirleyicisi": f"{alacakli.ad} - {borclular[0].ad} (Örnek 7 Genel Haciz)"[:120],
        "alacaklininTalepEttigiHak": talep[:1000],
        "aciklama48e9": "Haciz",
    })

    alacakli_tid, borclu_tids = _taraf_ve_vekil_kur(dosya, vekil, alacakli, borclular, borclu_vekilleri)

    da_attrs = {
        "id": "diger_1",
        "digerAlacakAciklama": dayanak[:250],
        "tarih": belge_tar,
        "tutar": f"{hesap['toplam_anapara']:.2f}",
        "tutarTur": "PRBRMTL",
        "tutarAdi": "TL - Türk Lirası",
    }
    if belge_no:
        da_attrs["alacakNo"] = belge_no[:60]
    da = ET.SubElement(dosya, "digerAlacak", da_attrs)

    kid = 1
    for k in hesap["kalemler"]:
        if not k["secili"] or k["tutar"] <= 0:
            continue
        ak = ET.SubElement(da, "alacakKalemi", {
            "id": f"kalem_{kid}",
            "alacakKalemKod": "7168",
            "alacakKalemKodTuru": "1",
            "alacakKalemAdi": "Asıl Alacak",
            "alacakKalemKodAciklama": k["aciklama"][:120],
            "alacakKalemTutar": f"{k['tutar']:.2f}",
            "alacakKalemIlkTutar": f"{k['tutar']:.2f}",
            "tutarTur": "PRBRMTL",
            "tutarAdi": "TL - Türk Lirası",
            "aciklama": k["aciklama"][:250],
        })
        _pb = str(k.get("para_birimi") or "TL")
        if _pb in ("EUR","USD","GBP","CHF"):
            import uyap_xml_uretici as _U
            ak.set("tutarTur", _U.PARA_BIRIMLERI[_pb]["kod"])
            ak.set("tutarAdi", _U.PARA_BIRIMLERI[_pb]["adi"])
            ak.set("dovizKurCevrimi", "0")
        if k["faiz_baslangic"] and k["faiz_turu"] != "yok":
            fkod, fad = _faiz_tip_bilgi(k["faiz_turu"])
            if _pb in ("EUR","USD","GBP","CHF"):
                fkod, fad = "FAIZT00003", "Diğer"
            ET.SubElement(ak, "faiz", {
                "id": f"faiz_{kid}",
                "baslangicTarihi": k["faiz_baslangic"],
                "faizTipKod": fkod,
                "faizTipKodAciklama": fad,
                "faizSureTip": "2",
            })
        ET.SubElement(ak, "ref", {"id": alacakli_tid, "to": "taraf"})
        for bt in borclu_tids:
            ET.SubElement(ak, "ref", {"id": bt, "to": "taraf"})
        _donem_faiz_kalemleri(da, k, kid, alacakli_tid, borclu_tids, str(k.get("aciklama") or "Asıl Alacak"))
        kid += 1

    ET.SubElement(da, "ref", {"id": alacakli_tid, "to": "taraf"})
    for bt in borclu_tids:
        ET.SubElement(da, "ref", {"id": bt, "to": "taraf"})

    import uyap_v140 as _V140
    return _V140.genel_duzelt({"xml": _xml_pretty(root), "hesap": hesap}, genel_bilgi)


# =====================================================================
# 4. GEMİNİ + QWEN ÇAPRAZ TEYİTLİ BELGE OKUMA
# =====================================================================

KIRA_PROMPT = """Sen Türk icra ve kira hukuku uzmanısın. Sana verilen belgeyi (kira sözleşmesi ve/veya yazılı tahliye taahhüdü) oku ve SADECE geçerli JSON döndür:
{
  "belge_turu": "kira_sozlesmesi | tahliye_taahhudu | ikisi_birlikte | belirsiz",
  "onerilen_mod": "ornek13 | ornek14 | ornek7",
  "kira_turu": "konut_catili | adi_10 | hasilat_60",
  "sozlesme_sekli": "yazili | sozlu",
  "kira_baslangic": "GG/AA/YYYY veya boş",
  "kira_bitis": "GG/AA/YYYY veya boş",
  "taahhut_tarihi": "GG/AA/YYYY veya boş",
  "tahliye_tarihi": "GG/AA/YYYY veya boş",
  "aylik_kira": 0.0,
  "tasinmaz_adresi": "açık adres",
  "kefil_var": false,
  "isyeri_stopaj": false,
  "kiraya_veren": {"ad": "", "tc_vkn": "", "adres": "", "tip": "gercek|tuzel", "uets": ""},
  "kiraci": {"ad": "", "tc_vkn": "", "adres": "", "tip": "gercek|tuzel", "uets": ""},
  "borclu_vekilleri": [{"ad_soyad": "", "baro_sicil": "", "adres": "", "uets": ""}],
  "odenmeyen_aylar": [{"donem": "Ekim 2026", "tutar": 0.0, "faiz_baslangic": "GG/AA/YYYY"}],
  "okunamayan_alanlar": [{"alan": "kira_baslangic", "etiket": "Kira Başlangıç Tarihi", "neden": "Okunamadı"}],
  "tereddut_sorulari": ["Okunamayan veya tereddütlü her husus için kullanıcıya doğrudan soru"],
  "ozet": "Tek cümlelik özet"
}
KESİN KURAL (YORUM VE TAHMİN YASAK — BONO/ÇEK STANDARDI):
- Belgede açıkça okunamayan, silik, kesik, çelişkili veya tereddütlü HİÇBİR değeri tahmin etme, yorumlama, tamamlama veya uydurma!
- Okunamayan veya tereddütlü her alanı boş ("") veya null bırak.
- Okunamayan her alanı mutlaka "okunamayan_alanlar" dizisine {"alan": "<alan_kodu>", "etiket": "<Türkçe alan adı>", "neden": "Okunamadı / belgede yok / tereddütlü"} biçiminde ekle.
- Kullanıcıya sorulması gereken her belirsizliği mutlaka "tereddut_sorulari" dizisine açık bir soru olarak ekle.
 PTT UETS: tarafların ve vekillerin 15 haneli UETS adresini (XXXXX-XXXXX-XXXXX; köşeli parantez içinde, "UETS:" / "PTT UETS:" / "KEP/UETS" yanında olabilir) ilgili "uets" alanına yaz, fiziksel "adres" alanına yazma; belgede yoksa boş bırak, tahmin etme.
"""

NAFAKA_PROMPT = """Sen Türk aile ve icra hukuku uzmanısın. Sana verilen mahkeme kararını/ara kararını oku ve SADECE geçerli JSON döndür:
{
  "belge_turu": "ara_karar | ilam | cocuk_teslimi | belirsiz",
  "onerilen_yol": "ara_karar | ilam | cocuk_teslimi",
  "nafaka_turu": "tedbir | istirak | yoksulluk",
  "mahkeme": "",
  "esas_no": "",
  "karar_no": "",
  "karar_tarihi": "GG/AA/YYYY",
  "kesinlesme_tarihi": "GG/AA/YYYY veya boş",
  "aylik_nafaka": 0.0,
  "baslangic_tarihi": "GG/AA/YYYY veya boş",
  "artis_orani": "TÜFE / ÜFE vb. veya boş",
  "alacakli": {"ad": "", "tc_vkn": "", "adres": "", "tip": "gercek", "uets": ""},
  "borclu": {"ad": "", "tc_vkn": "", "adres": "", "tip": "gercek", "uets": ""},
  "borclu_vekilleri": [{"ad_soyad": "", "baro_sicil": "", "adres": "", "uets": ""}],
  "cocuklar": "",
  "kisisel_iliski_duzenlemesi": "",
  "okunamayan_alanlar": [{"alan": "aylik_nafaka", "etiket": "Aylık Nafaka Tutarı", "neden": "Okunamadı"}],
  "tereddut_sorulari": ["Varsa takip yolu, tutar veya başlangıç tarihi tereddüt sorusu"]
}
KESİN KURAL (YORUM VE TAHMİN YASAK — BONO/ÇEK STANDARDI):
- Belgede açıkça okunamayan, silik, kesik, çelişkili veya tereddütlü HİÇBİR değeri tahmin etme, yorumlama, tamamlama veya uydurma!
- Okunamayan veya tereddütlü her alanı boş ("") veya null bırak.
- Okunamayan her alanı mutlaka "okunamayan_alanlar" dizisine {"alan": "<alan_kodu>", "etiket": "<Türkçe alan adı>", "neden": "Okunamadı / belgede yok / tereddütlü"} biçiminde ekle.
- Kullanıcıya sorulması gereken her belirsizliği mutlaka "tereddut_sorulari" dizisine açık bir soru olarak ekle.
 PTT UETS: tarafların ve vekillerin 15 haneli UETS adresini (XXXXX-XXXXX-XXXXX; köşeli parantez içinde, "UETS:" / "PTT UETS:" / "KEP/UETS" yanında olabilir) ilgili "uets" alanına yaz, fiziksel "adres" alanına yazma; belgede yoksa boş bırak, tahmin etme.
"""

GENEL_PROMPT = """Sen Türk icra hukuku uzmanısın. Sana verilen belgeyi (sözleşme, fatura, makbuz, banka dekontu, cari hesap özeti vb.) oku ve SADECE geçerli JSON döndür:
{
  "belge_turu": "Fatura | Sözleşme | Banka Dekontu | Makbuz | Cari Hesap | Diğer",
  "onerilen_sekme": "genel | bono | cek | ilam | kira | nafaka",
  "oneri_nedeni": "Neden bu takip yolunun önerildiği",
  "dayanak_aciklama": "Kısa dayanak açıklaması",
  "belge_tarihi": "GG/AA/YYYY",
  "belge_no": "",
  "alacakli": {"ad": "", "tc_vkn": "", "adres": "", "tip": "gercek|tuzel", "uets": ""},
  "borclu": {"ad": "", "tc_vkn": "", "adres": "", "tip": "gercek|tuzel", "uets": ""},
  "borclu_vekilleri": [{"ad_soyad": "", "baro_sicil": "", "adres": "", "uets": ""}],
  "kalemler": [{"aciklama": "", "tutar": 0.0, "faiz_turu": "yasal|ticari", "faiz_baslangic": "GG/AA/YYYY"}],
  "okunamayan_alanlar": [{"alan": "belge_tarihi", "etiket": "Belge Tarihi", "neden": "Okunamadı"}],
  "tereddut_sorulari": ["Okunamayan veya tereddütlü her husus için kullanıcıya doğrudan soru"]
}
KESİN KURAL (YORUM VE TAHMİN YASAK — BONO/ÇEK STANDARDI):
- Belgede açıkça okunamayan, silik, kesik, çelişkili veya tereddütlü HİÇBİR değeri tahmin etme, yorumlama, tamamlama veya uydurma!
- Okunamayan veya tereddütlü her alanı boş ("") veya null bırak.
- Okunamayan her alanı mutlaka "okunamayan_alanlar" dizisine {"alan": "<alan_kodu>", "etiket": "<Türkçe alan adı>", "neden": "Okunamadı / belgede yok / tereddütlü"} biçiminde ekle.
- Kullanıcıya sorulması gereken her belirsizliği mutlaka "tereddut_sorulari" dizisine açık bir soru olarak ekle.
 PTT UETS: tarafların ve vekillerin 15 haneli UETS adresini (XXXXX-XXXXX-XXXXX; köşeli parantez içinde, "UETS:" / "PTT UETS:" / "KEP/UETS" yanında olabilir) ilgili "uets" alanına yaz, fiziksel "adres" alanına yazma; belgede yoksa boş bırak, tahmin etme.
"""


def _json_cikar(metin: str) -> Optional[Dict[str, Any]]:
    if not metin:
        return None
    m = re.search(r"\{[\s\S]*\}", metin)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def _gemini_json_oku(metin: str, gorseller: List[Tuple[str, bytes]], gemini_key: str, prompt: str) -> Tuple[Optional[Dict[str, Any]], str]:
    # v1.13.0: anahtar her çağrıda yeniden okunur (Ayarlar'a kaydedilen anahtar dahil); canlı doğrulanmış modeller sırayla denenir.
    gemini_key = IM.gemini_anahtar_bul(gemini_key)
    if not gemini_key:
        return None, "Gemini API anahtarı tanımlı değil"
    import uyap_v130 as _V130
    parts: List[Dict[str, Any]] = [{"text": prompt}]
    harita = {}
    maskeli = bool(metin and len(metin.strip()) > 30)
    if maskeli:
        mt, harita = _V130.maskele(metin)
        parts[0] = {"text": prompt + "\n\n" + _V130.ISTEM}
        parts.append({"text": "BELGE METNİ:\n" + mt[:24000]})
    giden = _V130.gonderilecek_gorseller(gorseller[:25]) if maskeli else gorseller[:25]
    for mime, veri in giden:
        parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(veri).decode("ascii")}})
    try:
        obj, model, neden = IM.gemini_json_istek(parts, gemini_key)
        if maskeli and isinstance(obj, dict):
            obj, eksik = _V130.coz(obj, harita)
            if eksik:
                eski = obj.get("okunamayan_alanlar")
                obj["okunamayan_alanlar"] = (eski if isinstance(eski, list) else []) + [f"Okunamadı / Doğrula: {x}" for x in eksik]
    except Exception as e:

        obj, model, neden = None, "", f"beklenmeyen hata ({type(e).__name__})"
    if isinstance(obj, dict):
        return obj, f"gemini ({model})"
    return None, f"Gemini yanıt vermedi ({neden or 'bilinmeyen neden'}); anahtar kayıtlı ancak Gemini okuması tamamlanamadı"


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


def _qwen_json_oku(metin: str, qwen_ayar: Optional[Dict[str, Any]], prompt: str) -> Tuple[Optional[Dict[str, Any]], str]:
    if not qwen_ayar or not qwen_ayar.get("aktif"):
        return None, ""
    api_key = str(qwen_ayar.get("api_key") or "").strip()
    if not api_key:
        return None, "Qwen API anahtarı boş"
    endpoint = str(qwen_ayar.get("endpoint") or "https://openrouter.ai/api/v1/chat/completions").strip()
    model = str(qwen_ayar.get("model") or OPENROUTER_VARSAYILAN_MODEL).strip()
    son_hata = "Qwen yanıt vermedi"
    import uyap_v130 as _V130
    _q_metin, _q_harita = _V130.maskele(metin) if metin else ("", {})
    for m in openrouter_aday_modeller(model, endpoint):
        try:
            r = requests.post(
                endpoint,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": m,
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": "Yalnızca geçerli JSON döndür."},
                        {"role": "user", "content": (prompt + chr(10) + chr(10) + _V130.ISTEM + chr(10) + chr(10) + "BELGE METNİ:" + chr(10) + _q_metin[:20000]) if metin else (prompt + chr(10) + chr(10) + "BELGE METNİ:" + chr(10))},
                    ],
                },
                timeout=45,
            )
            if r.status_code != 200:
                son_hata = f"Qwen HTTP {r.status_code}"
                if r.status_code in OPENROUTER_YEDEK_KODLARI and "openrouter.ai" in endpoint:
                    continue
                return None, son_hata
            txt = ((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            obj = _json_cikar(txt)
            if obj and metin:
                obj, _q_eksik = _V130.coz(obj, _q_harita)
                if _q_eksik and isinstance(obj, dict):
                    obj["okunamayan_alanlar"] = (obj.get("okunamayan_alanlar") if isinstance(obj.get("okunamayan_alanlar"), list) else []) + ["Okunamadı / Doğrula: " + x for x in _q_eksik]
            if obj:
                kullanilan = m
                try:
                    kullanilan = str(r.json().get("model") or m)
                except Exception:
                    pass
                return obj, f"qwen ({kullanilan})"
            son_hata = "Qwen JSON çözülemedi"
            if "openrouter.ai" not in endpoint:
                return None, son_hata
        except Exception as e:
            son_hata = f"Qwen hata: {e}"
    return None, son_hata


def _capraz_fark_bul(g: Dict[str, Any], q: Dict[str, Any], alanlar: List[str]) -> Dict[str, Any]:
    farklar: List[str] = []
    for k in alanlar:
        gv = str(g.get(k) or "").strip()
        qv = str(q.get(k) or "").strip()
        if gv and qv and gv.lower() != qv.lower():
            farklar.append(f"{k}: Gemini='{gv}' ≠ Qwen='{qv}'")
    return {
        "aktif": True,
        "uyumlu": len(farklar) == 0,
        "farklar": farklar,
        "ozet": "✅ Gemini ve Qwen tüm ana alanlarda mutabık." if not farklar else f"⚠️ Gemini ve Qwen arasında {len(farklar)} fark bulundu; lütfen kontrol edin.",
    }


def kira_belge_oku(veri: bytes, dosya_adi: str, gemini_key: str, qwen_ayar: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    metin, gorseller = IM.pdf_metin_cikar(veri, dosya_adi)
    g, g_bilgi = _gemini_json_oku(metin, gorseller, gemini_key, KIRA_PROMPT)
    if not g:
        # Basit metin yedek tespiti
        m_low = (metin or "").lower()
        taahhut_mi = any(w in m_low for w in ("tahliye taahhü", "boşaltacağımı", "tahliye edeceğimi"))
        g = {
            "belge_turu": "tahliye_taahhudu" if taahhut_mi else "kira_sozlesmesi",
            "onerilen_mod": "ornek14" if taahhut_mi else "ornek13",
            "kira_turu": "konut_catili",
            "sozlesme_sekli": "yazili",
            "eksik_sorular": [f"Belge otomatik okunamadı ({g_bilgi}); alanları kontrol ederek doldurun."],
            "ozet": "Metin yedek analizi kullanıldı.",
        }
    qwen_sonuc = {"aktif": False}
    if qwen_ayar and qwen_ayar.get("aktif") and metin:
        q, q_bilgi = _qwen_json_oku(metin, qwen_ayar, KIRA_PROMPT)
        if q:
            qwen_sonuc = _capraz_fark_bul(g, q, ["belge_turu", "onerilen_mod", "aylik_kira", "kira_baslangic", "taahhut_tarihi", "tahliye_tarihi"])
            qwen_sonuc["model"] = q_bilgi
        else:
            qwen_sonuc = {"aktif": True, "uyumlu": False, "farklar": [], "ozet": f"Qwen teyidi alınamadı: {q_bilgi}"}
    return {"veri": g, "kaynak": g_bilgi, "qwen_teyit": qwen_sonuc}


def nafaka_belge_oku(veri: bytes, dosya_adi: str, gemini_key: str, qwen_ayar: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    metin, gorseller = IM.pdf_metin_cikar(veri, dosya_adi)
    g, g_bilgi = _gemini_json_oku(metin, gorseller, gemini_key, NAFAKA_PROMPT)
    if not g:
        m_low = (metin or "").lower()
        ara_mi = "ara karar" in m_low or "tedbir nafaka" in m_low
        cocuk_mi = "çocuk teslimi" in m_low or "kişisel ilişki" in m_low
        g = {
            "belge_turu": "cocuk_teslimi" if cocuk_mi and "nafaka" not in m_low else ("ara_karar" if ara_mi else "ilam"),
            "onerilen_yol": "cocuk_teslimi" if cocuk_mi and "nafaka" not in m_low else ("ara_karar" if ara_mi else "ilam"),
            "nafaka_turu": "tedbir" if ara_mi else "istirak",
            "eksik_sorular": [f"Belge otomatik okunamadı ({g_bilgi}); lütfen alanları doldurun."],
            "tereddutler": ["Takip yolunu (Ara Karar Örnek 7 / İlamlı Örnek 4-5) lütfen doğrulayın."],
        }
    qwen_sonuc = {"aktif": False}
    if qwen_ayar and qwen_ayar.get("aktif") and metin:
        q, q_bilgi = _qwen_json_oku(metin, qwen_ayar, NAFAKA_PROMPT)
        if q:
            qwen_sonuc = _capraz_fark_bul(g, q, ["onerilen_yol", "nafaka_turu", "aylik_nafaka", "baslangic_tarihi", "mahkeme", "esas_no"])
            qwen_sonuc["model"] = q_bilgi
        else:
            qwen_sonuc = {"aktif": True, "uyumlu": False, "farklar": [], "ozet": f"Qwen teyidi alınamadı: {q_bilgi}"}
    return {"veri": g, "kaynak": g_bilgi, "qwen_teyit": qwen_sonuc}


def genel_belge_oku(veri: bytes, dosya_adi: str, gemini_key: str, qwen_ayar: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    metin, gorseller = IM.pdf_metin_cikar(veri, dosya_adi)
    g, g_bilgi = _gemini_json_oku(metin, gorseller, gemini_key, GENEL_PROMPT)
    if not g:
        g = {
            "belge_turu": "Diğer",
            "onerilen_sekme": "genel",
            "oneri_nedeni": "Belge otomatik okunamadığından Genel Haciz (Örnek 7) seçildi.",
            "eksik_sorular": [f"Belge otomatik okunamadı ({g_bilgi}); lütfen alacak kalemlerini ve tarafları girin."],
            "tereddutler": [],
        }
    qwen_sonuc = {"aktif": False}
    if qwen_ayar and qwen_ayar.get("aktif") and metin:
        q, q_bilgi = _qwen_json_oku(metin, qwen_ayar, GENEL_PROMPT)
        if q:
            qwen_sonuc = _capraz_fark_bul(g, q, ["belge_turu", "onerilen_sekme", "belge_tarihi", "belge_no"])
            qwen_sonuc["model"] = q_bilgi
        else:
            qwen_sonuc = {"aktif": True, "uyumlu": False, "farklar": [], "ozet": f"Qwen teyidi alınamadı: {q_bilgi}"}
    return {"veri": g, "kaynak": g_bilgi, "qwen_teyit": qwen_sonuc}
