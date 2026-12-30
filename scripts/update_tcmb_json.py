# -*- coding: utf-8 -*-
"""TCMB güncel verilerini docs/tcmb_guncel.json dosyasına yazar (mobil PWA için).
Çek banka sorumluluk tutarı, reeskont/avans faiz tablosu ve günlük EUR/USD/GBP/CHF efektif satış kuru.
TCMB'ye ulaşılamayan bölüm için önceki JSON değeri korunur. Kişisel veri içermez."""
import json, sys, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
import requests
import uyap_xml_uretici as U
import uyap_ilam_motor as IM

HEDEF = KOK / "docs" / "tcmb_guncel.json"
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("Europe/Istanbul")
except Exception:
    TZ = timezone(timedelta(hours=3))


def onceki():
    try:
        return json.loads(HEDEF.read_text(encoding="utf-8"))
    except Exception:
        return {}


def kurlar():
    gun0 = datetime.now(TZ)
    adaylar = [("https://www.tcmb.gov.tr/kurlar/today.xml", None)]
    for geri in range(0, 11):
        g = gun0 - timedelta(days=geri)
        adaylar.append((f"https://www.tcmb.gov.tr/kurlar/{g.strftime('%Y%m')}/{g.strftime('%d%m%Y')}.xml", g))
    for url, _ in adaylar:
        try:
            r = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.content)
            sonuc = {"bulten_tarihi": root.get("Tarih") or "", "kaynak": url}
            for c in root.findall("Currency"):
                kod = c.get("Kod")
                if kod in ("EUR", "USD", "GBP", "CHF"):
                    for alan in ("BanknoteSelling", "ForexSelling"):
                        el = c.find(alan)
                        if el is not None and (el.text or "").strip():
                            sonuc[kod] = float(el.text.strip().replace(",", "."))
                            break
            if sonuc.get("EUR") and sonuc.get("USD"):
                return sonuc
        except Exception as e:
            print("kur denemesi başarısız:", url, e)
    return None



def gecmis_kurlari(eski_doviz, guncel):
    """Mobil ilamlar için takip tarihine göre TCMB efektif satış kurlarını saklar."""
    from concurrent.futures import ThreadPoolExecutor
    gecmis = dict((eski_doviz or {}).get("gecmis") or {})
    bugun = datetime.now(TZ).replace(tzinfo=None)

    def getir(i):
        g = bugun - timedelta(days=i)
        key = g.strftime("%Y-%m-%d")
        if key in gecmis and all(gecmis[key].get(p) for p in ("EUR", "USD", "GBP", "CHF")):
            return key, gecmis[key]
        # Hafta sonlarında normalde TCMB bülteni yayımlanmaz.
        if g.weekday() >= 5:
            return key, None
        try:
            r = requests.get("https://www.tcmb.gov.tr/kurlar/" + g.strftime("%Y%m/%d%m%Y") + ".xml",
                             timeout=5, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code != 200:
                return key, None
            root = ET.fromstring(r.content)
            sonuc = {}
            for c in root.findall("Currency"):
                p = c.get("Kod")
                if p in ("EUR", "USD", "GBP", "CHF"):
                    for alan in ("BanknoteSelling", "ForexSelling"):
                        v = c.findtext(alan)
                        if v and v.strip():
                            sonuc[p] = float(v.strip().replace(",", "."))
                            break
            return key, sonuc or None
        except Exception:
            return key, None

    eksik_sure = 90 if not gecmis else 15
    with ThreadPoolExecutor(max_workers=8) as ex:
        for key, sonuc in ex.map(getir, range(eksik_sure)):
            if sonuc:
                gecmis[key] = sonuc
    try:
        b = datetime.strptime(str(guncel.get("bulten_tarihi") or ""), "%d.%m.%Y")
        kur = {p: guncel[p] for p in ("EUR", "USD", "GBP", "CHF") if guncel.get(p)}
        if kur:
            gecmis[b.strftime("%Y-%m-%d")] = kur
    except ValueError:
        pass
    sinir = (bugun - timedelta(days=365)).strftime("%Y-%m-%d")
    return {k: v for k, v in sorted(gecmis.items()) if k >= sinir}


def main():
    eski = onceki()
    veri = {"aciklama": "TCMB güncel verileri - mobil UYAP XML uygulaması için otomatik oluşturulur."}
    durum = {}

    # 1) Çek banka sorumluluk tutarı
    try:
        satirlar, kaynak = U.CekBankaSorumluluk._canli()
        bugun = datetime.now(TZ).date()
        sec = U.CekBankaSorumluluk._sec(satirlar, bugun)
        yil = int(sec["yururluk"][-4:])
        veri["cek_banka_sorumluluk"] = {
            "tutar": float(sec["tutar"]), "yil": yil, "yururluk": sec["yururluk"], "rg": sec.get("rg", ""),
            "kaynak": "TCMB - 5941 Sayılı Kanun Kapsamında Karşılıksız Çek Yaprağı İçin Bankanın Sorumlu Olduğu Tutar",
            "kaynak_url": kaynak, "canli": True, "satirlar": satirlar,
        }
        durum["cek"] = "canli"
    except Exception as e:
        print("çek listesi alınamadı:", e)
        if eski.get("cek_banka_sorumluluk"):
            veri["cek_banka_sorumluluk"] = dict(eski["cek_banka_sorumluluk"], canli=False)
        else:
            veri["cek_banka_sorumluluk"] = {"tutar": U.BANKA_CEK_SORUMLULUK_2026, "yil": 2026, "yururluk": "30.01.2026",
                                           "rg": "29 Ocak 2026 – 33152", "kaynak": "Program içi doğrulanmış yedek (TCMB Tebliği 2026/4)", "canli": False}
        durum["cek"] = "yedek"

    # 2) Reeskont / avans faiz tablosu
    faiz = None
    for url in (U.TCMB_FAIZ_URL_TR, U.TCMB_FAIZ_URL_EN):
        try:
            r = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            r.encoding = "utf-8"
            satirlar = U.TCMB_API.faiz_tablosu_ayristir(r.text)
            if len(satirlar) >= 2:
                faiz = {"kaynak": "TCMB Reeskont ve Avans Faiz Oranları", "kaynak_url": url, "canli": True,
                        "satirlar": [{"tarih": t.strftime("%d.%m.%Y"), "reeskont": rr, "avans": a} for t, rr, a in satirlar]}
                break
        except Exception as e:
            print("faiz alınamadı:", url, e)
    if faiz:
        durum["faiz"] = "canli"
    else:
        faiz = dict(eski.get("faiz") or {"kaynak": "Doğrulanmış yedek", "satirlar": [
            {"tarih": t, "reeskont": rr, "avans": a} for t, rr, a in U.TCMB_FAIZ_YEDEK_SATIRLAR]}, canli=False)
        durum["faiz"] = "yedek"
    try:
        U.TCMB_API._faiz_tablo_bellek = ([(datetime.strptime(s["tarih"], "%d.%m.%Y").date(), s["reeskont"], s["avans"]) for s in faiz["satirlar"]], "(json)")
        U.TCMB_API._faiz_tablo_zaman = 9e18
        o = U.FaizSecici.oranlari_hesapla(datetime.now(TZ).date())
        faiz["bugun_ticari"] = o["ticari"]
        faiz["bugun_kanuni"] = o["kanuni"]
    except Exception as e:
        print("oran hesabı yapılamadı:", e)
    veri["faiz"] = faiz

    # 3) Döviz
    k = kurlar()
    if k:
        k["canli"] = True
        veri["doviz"] = k
        durum["doviz"] = "canli"
    else:
        veri["doviz"] = dict(eski.get("doviz") or {}, canli=False)
        durum["doviz"] = "yedek"

    veri["doviz"]["gecmis"] = gecmis_kurlari(eski.get("doviz") or {}, veri["doviz"])

    # 4) TCMB En Yüksek Mevduat Faizi (TP.TRY.MT04.S - 1 yıla kadar TL, EVDS3 anahtarsız)
    try:
        mt = IM.TcmbMevduatFaizi.getir(yenile=True)
        veri["mevduat_faizi_mt04"] = {
            "kaynak": mt["kaynak"],
            "kaynak_url": mt["kaynak_url"],
            "seri": mt["seri"],
            "canli": bool(mt["canli"]),
            "son_ay": mt["son_ay"],
            "son_oran": mt["son_oran"],
            "oranlar": mt["oranlar"],
        }
        durum["mevduat_faizi_mt04"] = "canli" if mt["canli"] else "yedek"
    except Exception as e:
        print("mevduat_faizi_mt04 alınamadı:", e)
        veri["mevduat_faizi_mt04"] = dict(eski.get("mevduat_faizi_mt04") or {"canli": False, "oranlar": IM.GOMULU_MT04}, canli=False)
        durum["mevduat_faizi_mt04"] = "yedek"

    try:
        from upd_donemler import donemler
        veri = donemler(veri)
    except Exception as e:
        print('donem dizileri yazilamadi:', e)
    # Değişiklik kontrolü: yalnızca veri değiştiyse zaman damgasını yenile ve yaz
    kars = lambda d: json.dumps({x: d.get(x) for x in ("cek_banka_sorumluluk", "faiz", "doviz", "mevduat_faizi_mt04")}, sort_keys=True, ensure_ascii=False)
    if eski and kars(eski) == kars(veri):
        print("DEGISIKLIK_YOK", durum)
        return
    veri["guncelleme_tarihi"] = datetime.now(TZ).isoformat(timespec="seconds")
    HEDEF.write_text(json.dumps(veri, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("YAZILDI", durum, "limit=", veri["cek_banka_sorumluluk"]["tutar"], veri["cek_banka_sorumluluk"]["yil"])


if __name__ == "__main__":
    main()
