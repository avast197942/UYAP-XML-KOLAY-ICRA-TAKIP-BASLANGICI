# -*- coding: utf-8 -*-
"""
UYAP e-İcra XML Üretici v5.0
=============================
✅ Vekil seçimi: vekil_ayarlari.json dosyasındaki vekiller / Diğer
✅ TCMB Reeskont Avans Faizi (TL bono/çek)
✅ 3095 Sayılı Kanun Temerrüt Faizi (adi belge)
✅ Kamu Bankaları Azami Mevduat Faizi (döviz bono/çek)
✅ Komisyon otomatik hesaplama (%0.3 varsayılan)
✅ TCMB Döviz Kuru otomatik çekme
✅ Şeffaf OCR (okunamayan alanları manuel sorar, ASLA tahmin yapmaz)

Kullanım: python uyap_xml_uretici.py
"""

import json
import re
import logging
import requests
import xml.etree.ElementTree as ET
from xml.dom import minidom
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple, Any
from pathlib import Path
import shutil
import sys

# ==================== UYGULAMA KLASÖRÜ (FROZEN UYUMLU) ====================
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent

# ==================== LOGGING ====================
(APP_DIR / "logs").mkdir(exist_ok=True)
(APP_DIR / "yedekler").mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(APP_DIR / 'logs' / 'uyap_xml.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# ==================== OCR (OPSİYONEL) ====================
OCR_KURULU = False
try:
    import fitz
    from paddleocr import PaddleOCR
    OCR_KURULU = True
except ImportError:
    pass

# ==================== SABİTLER ====================
PARA_BIRIMLERI = {
    "TL":  {"kod": "PRBRMTL", "adi": "TL - Türk Lirası"},
    "EUR": {"kod": "PRBRMEUR", "adi": "EUR - Euro"},
    "USD": {"kod": "PRBRMUSD", "adi": "USD - ABD Doları"},
    "GBP": {"kod": "PRBRMGBP", "adi": "GBP - İngiliz Sterlini"},
    "CHF": {"kod": "PRBRMCHF", "adi": "CHF - İsviçre Frankı"},
}

ALACAK_KODLARI = {
    "bono": {"kod": "7168", "aciklama": "Bono", "kod_turu": "1"},
    "cek":  {"kod": "7168", "aciklama": "Çek",  "kod_turu": "1"},
    "adi":  {"kod": "7174", "aciklama": "Adi Senet", "kod_turu": "0"},
}

# Çek sabitleri (6102 s. TTK m. 783/3 ve TCMB Tebliği 2026/4 - RG 29.01.2026 / 33152)
VARSAYILAN_CEK_TAZMINATI_ORANI = 0.10
BANKA_CEK_SORUMLULUK_2026 = 16350.0

# TCMB'nin resmi listesi: "5941 Sayılı Kanun Kapsamında Karşılıksız Çek Yaprağı İçin
# Bankanın Sorumlu Olduğu Tutar" (TCMB > Mevzuat > Ödeme Sistemleri > Tebliğler sayfasından bağlanır).
TCMB_CEK_LISTE_SAYFA = "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Banka+Hakkinda/Mevzuat/Odeme+Sistemleri/Teblig/Karsiliksiz+Cek+Yapragi+Icin+Bankanin+Sorumlu+Oldugu+Tutarr/"
TCMB_CEK_LISTE_YEDEK_PDF = "https://www.tcmb.gov.tr/wps/wcm/connect/f04e05db-705c-49ce-a48b-862def9aac7e/5941_liste_2026.pdf?MOD=AJPERES"
TCMB_CEK_CACHE = APP_DIR / "logs" / "tcmb_cek_sorumluluk_cache.json"
TCMB_CEK_CACHE_GUN = 0  # artık kullanılmıyor: her açılışta canlı kontrol
TCMB_BELLEK_SANIYE = 60
# Doğrulanmış yedek satırlar: (yürürlük GG.AA.YYYY, tutar TL, RG)
TCMB_CEK_YEDEK_SATIRLAR = [
    ("31.01.2025", 12650.0, "24 Ocak 2025 – 32792"),
    ("30.01.2026", 16350.0, "29 Ocak 2026 – 33152"),
]

# ==================== VEKİLLER (AVUKATLAR) ====================
# Vekil bilgileri kişisel veridir; kod içine yazılmaz.
# Programın bulunduğu klasördeki vekil_ayarlari.json dosyasından okunur.
# Örnek dosya: vekil_ayarlari.example.json (kopyalayıp vekil_ayarlari.json adıyla kaydedin).
VEKIL_AYAR_DOSYASI = APP_DIR / "vekil_ayarlari.json"


def vekilleri_yukle() -> Dict[str, Dict[str, str]]:
    try:
        veri = json.loads(VEKIL_AYAR_DOSYASI.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except Exception as e:
        logging.getLogger(__name__).warning("vekil_ayarlari.json okunamadı: %s", e)
        return {}
    if isinstance(veri, dict) and isinstance(veri.get("vekiller"), (list, dict)):
        veri = veri["vekiller"]
    sonuc: Dict[str, Dict[str, str]] = {}
    ogeler = veri.items() if isinstance(veri, dict) else [(str(i + 1), v) for i, v in enumerate(veri)]
    for k, v in ogeler:
        if not isinstance(v, dict) or str(k) == "4":
            continue
        kayit = {alan: str(v.get(alan, "") or "") for alan in ("ad", "soyad", "tc", "buro", "adres", "il", "ilce", "il_kodu", "ilce_kodu")}
        kayit["il"] = kayit["il"] or "ANTALYA"
        kayit["ilce"] = kayit["ilce"] or "ALANYA"
        if kayit["ad"] or kayit["soyad"]:
            sonuc[str(k)] = kayit
    return sonuc


def vekil_kaydet(kayit: Dict[str, str]) -> str:
    """Yeni vekili vekil_ayarlari.json dosyasına ekler ve verilen seçim numarasını döndürür."""
    mevcut = vekilleri_yukle()
    no = 1
    while str(no) in mevcut or str(no) == "4":
        no += 1
    mevcut[str(no)] = {alan: str(kayit.get(alan, "") or "") for alan in ("ad", "soyad", "tc", "buro", "adres", "il", "ilce", "il_kodu", "ilce_kodu")}
    VEKIL_AYAR_DOSYASI.write_text(json.dumps({"vekiller": mevcut}, ensure_ascii=False, indent=2), encoding="utf-8")
    VEKILLER.clear()
    VEKILLER.update(mevcut)
    return str(no)


VEKILLER = vekilleri_yukle()

# ==================== FAİZ ORANLARI ====================
# TL bono/çek ve adi belge faizleri TCMB'nin resmi "Reeskont ve Avans Faiz Oranları"
# tablosundan CANLI çekilir ve 3095 sayılı Kanun kurallarıyla hesaplanır
# (bkz. TCMB_API.faiz_tablosu_getir / FaizSecici.oranlari_hesapla).
# TCMB'ye ulaşılamazsa önce yerel önbellek (logs/tcmb_faiz_cache.json),
# o da yoksa aşağıdaki doğrulanmış yedek satırlar kullanılır.
#   20.12.2025: reeskont %38,75 / avans %39,75 (RG 20.12.2025 / 33113)
#   17.12.2026: reeskont %36,75 / avans %37,75 (RG 17.12.2026 / 33463)
TCMB_FAIZ_YEDEK_SATIRLAR = [
    ("20.12.2025", 38.75, 39.75),
    ("17.12.2026", 36.75, 37.75),
]
TCMB_FAIZ_URL_TR = "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/Reeskont+ve+Avans+Faiz+Oranlari"
TCMB_FAIZ_URL_EN = "https://www.tcmb.gov.tr/wps/wcm/connect/EN/TCMB+EN/Main+Menu/Core+Functions/Monetary+Policy/Rediscount+and+Advance+Interest+Rates"
TCMB_FAIZ_CACHE = APP_DIR / "logs" / "tcmb_faiz_cache.json"

# Günlük EUR/USD efektif satış kuru önbelleği (yalnızca TCMB çevrimdışıyken kullanılır)
TCMB_KUR_CACHE = APP_DIR / "logs" / "tcmb_kur_cache.json"

# Geriye dönük uyumluluk için (canlı hesap başarısız olursa son çare)
VARSAYILAN_REESKONT_FAIZ = 39.75
VARSAYILAN_TEMERRUT_FAIZ = 31.0

# Kamu Bankaları Azami Mevduat Faizi (döviz bono/çek için)
VARSAYILAN_MEVDUAT_FAIZ = {
    "EUR": 3.75,
    "USD": 4.50,
    "GBP": 4.25,
}

# Komisyon oranı (varsayılan %0.3)
VARSAYILAN_KOMISYON_ORANI = 0.003

# ==================== VERİ MODELLERİ ====================
@dataclass
class OkumaSonucu:
    deger: Any = None
    guven: float = 0.0
    okunamadi: bool = True
    neden: str = ""

@dataclass
class Vekil:
    ad: str
    soyad: str
    tc: str
    buro: str
    adres: str
    il: str = "ANTALYA"
    ilce: str = "ALANYA"
    il_kodu: str = "7"
    ilce_kodu: str = "3"

@dataclass
class Taraf:
    tip: str
    ad: str
    kimlik: str
    adres: str
    il: str = "ANTALYA"
    ilce: str = "ALANYA"
    il_kodu: str = "7"
    ilce_kodu: str = "3"
    posta_kodu: str = ""
    vergi_dairesi: str = ""
    mersis: str = ""
    iban: str = ""
    uets: str = ""
    cinsiyet: str = "E"
    borclu_rolu: str = ""  # "", "kesideci", "ciranta", "kefil", "avalist"

@dataclass
class Senet:
    tur: str
    tutar: float
    para: str
    vade: str
    tanzim: str
    tanzim_yeri: str = "ALANYA"
    faiz_orani: float = 0.0
    faiz_kaynagi: str = ""
    faiz_sabit: bool = False  # v1.16.0: kullanıcı elle oran girdiyse Sözleşmesel Sabit Faiz
    # v1.17.0: Manuel İşlemiş Faiz sekmesi
    faiz_baslangic: str = ""        # elle girilen faiz başlangıcı (boşsa vade+1 / ibraz)
    faiz_bas_elle: bool = False     # True ise faiz_baslangic kullanılır; geçersiz/boşsa "Okunamadı" (faiz hesaplanmaz)
    faiz_secim: str = ""            # '' otomatik | ticari | yasal | mevduat | sabit | yok
    manuel_oran: Optional[float] = None
    manuel_islemis_faiz: Optional[float] = None
    faiz_okunamadi: bool = False
    faiz_dokum: Optional[List[Dict[str, Any]]] = None
    faiz_dokum_metni: str = ""
    komisyon_orani: float = VARSAYILAN_KOMISYON_ORANI
    komisyon_tutari: float = 0.0
    odeme_tutari: float = 0.0
    # Çek alanları (opsiyonel; bonoda boş kalır)
    cek_no: str = ""
    banka_adi: str = ""
    banka_sube_adi: str = ""
    banka_sube_kod: str = ""
    hesap_no: str = ""
    ibraz_tarihi: str = ""
    odeme_yeri: str = ""
    seri_kodu: str = ""
    serh_tarihi: str = ""
    serh_turu: str = ""
    cek_tazminati_orani: float = 0.0
    cek_tazminati_tutari: float = 0.0
    cek_tazminati_ciranta_haric: bool = True
    odeme_turu: str = ""  # çek: hayir | yasal | farkli

@dataclass
class DovizBilgisi:
    kur: float
    harca_esas_deger_tl: float
    tarih: str = ""

# ==================== TCMB API ====================
class TCMB_API:
    _kur_bellek: Dict[str, Tuple[float, Any]] = {}  # bugünün kuru: 60 sn kısa bellek
    """TCMB API - Döviz Kuru"""
    
    @staticmethod
    def doviz_kuru_cek(para: str, tarih: Optional[str] = None, yenile: bool = False) -> Optional[DovizBilgisi]:
        """
        TCMB'den efektif satış kurunu çek.
        Sıra: kurlar/today.xml (tarih verilmediyse) -> kurlar/YYYYMM/DDMMYYYY.xml
        Verilen gün / bugün için kur yoksa (hafta sonu, tatil) en fazla 10 gün geriye gidilir.
        tarih: 'GG/AA/YYYY' (opsiyonel)
        """
        try:
            if tarih:
                gun0 = datetime.strptime(tarih, "%d/%m/%Y")
            else:
                gun0 = datetime.now()
        except ValueError:
            gun0 = datetime.now()
            tarih = None

        bugunun_kuru = (not tarih) or gun0.date() == datetime.now().date()
        if bugunun_kuru and not yenile:
            b = TCMB_API._kur_bellek.get(para)
            if b and (__import__("time").time() - b[0]) < TCMB_BELLEK_SANIYE:
                return b[1]

        adaylar = []
        if not tarih:
            adaylar.append(("https://www.tcmb.gov.tr/kurlar/today.xml", gun0.strftime("%d/%m/%Y")))
        for geri in range(0, 11):
            g = gun0 - timedelta(days=geri)
            adaylar.append((f"https://www.tcmb.gov.tr/kurlar/{g.strftime('%Y%m')}/{g.strftime('%d%m%Y')}.xml",
                            g.strftime("%d/%m/%Y")))

        for url, gun_str in adaylar:
            try:
                response = requests.get(url, timeout=6, headers={"User-Agent": "Mozilla/5.0"})
                if response.status_code != 200:
                    continue
                root = ET.fromstring(response.content)
                bulten = root.get("Tarih") or gun_str
                for currency in root.findall('Currency'):
                    if currency.get('Kod') == para:
                        kur = None
                        for alan in ('BanknoteSelling', 'ForexSelling'):
                            el = currency.find(alan)
                            if el is not None and (el.text or "").strip():
                                kur = float(el.text.strip().replace(",", "."))
                                break
                        if kur:
                            logger.info(f"✅ TCMB'den {para} kuru çekildi: {kur} ({bulten})")
                            sonuc = DovizBilgisi(kur=kur, harca_esas_deger_tl=0, tarih=bulten)
                            if bugunun_kuru:
                                TCMB_API._kur_onbellege_yaz(para, sonuc)
                                TCMB_API._kur_bellek[para] = (__import__("time").time(), sonuc)
                            return sonuc
            except requests.exceptions.RequestException as e:
                # Bağlantı yok / zaman aşımı: diğer günleri tek tek beklememek için hemen önbelleğe geç
                logger.warning(f"⚠️ TCMB döviz kuru bağlantısı başarısız ({url}): {e}")
                break
            except Exception as e:
                logger.warning(f"⚠️ TCMB döviz kuru denemesi başarısız ({url}): {e}")
                continue
        logger.error(f"❌ TCMB döviz kuru alınamadı: {para}")
        if bugunun_kuru:
            return TCMB_API._kur_onbellekten_oku(para)
        return None

    @staticmethod
    def _kur_onbellege_yaz(para: str, bilgi) -> None:
        try:
            veri = {}
            if TCMB_KUR_CACHE.exists():
                veri = json.loads(TCMB_KUR_CACHE.read_text(encoding="utf-8"))
            veri[para] = {"kur": bilgi.kur, "tarih": bilgi.tarih, "guncelleme": datetime.now().isoformat(timespec="seconds")}
            TCMB_KUR_CACHE.parent.mkdir(exist_ok=True)
            TCMB_KUR_CACHE.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as e:
            logger.warning(f"⚠️ TCMB kur önbelleği yazılamadı: {e}")

    @staticmethod
    def _kur_onbellekten_oku(para: str) -> Optional[DovizBilgisi]:
        try:
            k = json.loads(TCMB_KUR_CACHE.read_text(encoding="utf-8")).get(para)
            if k and float(k["kur"]) > 0:
                logger.info(f"↩️ {para} kuru son kaydedilen TCMB değerinden alındı: {k['kur']} ({k.get('tarih')})")
                return DovizBilgisi(kur=float(k["kur"]), harca_esas_deger_tl=0, tarih=(k.get("tarih") or "") + " (önbellek)")
        except Exception:
            pass
        return None

    @classmethod
    def gunluk_kurlari_kontrol(cls, yenile: bool = False) -> Dict[str, Any]:
        """Her açılışta / sayfa açılışında bugünün EUR ve USD efektif satış kurunu canlı kontrol eder."""
        import time as _time
        sonuc = {}
        for para in ("EUR", "USD"):
            b = cls._kur_bellek.get(para)
            if b and not yenile and (_time.time() - b[0]) < TCMB_BELLEK_SANIYE:
                d = b[1]
            else:
                d = cls.doviz_kuru_cek(para)
            if d:
                sonuc[para] = {"kur": d.kur, "tarih": d.tarih}
        return sonuc

    # ---------- Reeskont / Avans faiz tablosu ----------
    _faiz_tablo_bellek = None  # (satirlar, kaynak_etiketi) - 60 sn kısa bellek
    _faiz_tablo_zaman = 0.0

    @staticmethod
    def _oran_sayi(metin: str) -> Optional[float]:
        """'38,75' / '38.75' / ' 40' / '48.25' -> float"""
        t = (metin or "").replace("\xa0", " ").replace("%", "").strip()
        t = re.sub(r"\s+", "", t)
        if not re.fullmatch(r"\d+(?:[.,]\d+)?", t):
            return None
        return float(t.replace(",", "."))

    @staticmethod
    def faiz_tablosu_ayristir(html_metin: str) -> List[Tuple[Any, float, float]]:
        """TCMB HTML tablosundan (tarih, reeskont, avans) satırlarını çıkarır"""
        satirlar = []
        try:
            from lxml import html as lxml_html
            kok = lxml_html.fromstring(html_metin)
            hucre_satirlari = [[(td.text_content() or "") for td in tr.xpath("./td|./th")]
                               for tr in kok.xpath("//tr")]
        except Exception:
            from html.parser import HTMLParser

            class _P(HTMLParser):
                def __init__(self):
                    super().__init__()
                    self.rows, self.cur, self.cell, self.in_cell = [], None, "", False
                def handle_starttag(self, tag, attrs):
                    if tag == "tr":
                        self.cur = []
                    elif tag in ("td", "th") and self.cur is not None:
                        self.in_cell, self.cell = True, ""
                def handle_endtag(self, tag):
                    if tag in ("td", "th") and self.in_cell:
                        self.cur.append(self.cell)
                        self.in_cell = False
                    elif tag == "tr" and self.cur is not None:
                        self.rows.append(self.cur)
                        self.cur = None
                def handle_data(self, data):
                    if self.in_cell:
                        self.cell += data
            p = _P()
            p.feed(html_metin)
            hucre_satirlari = p.rows

        for hucreler in hucre_satirlari:
            if len(hucreler) < 3:
                continue
            m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", hucreler[0] or "")
            if not m:
                continue
            reeskont = TCMB_API._oran_sayi(hucreler[1])
            avans = TCMB_API._oran_sayi(hucreler[2])
            if reeskont is None or avans is None:
                continue
            try:
                tarih = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
            except ValueError:
                continue
            satirlar.append((tarih, reeskont, avans))
        # aynı tarih birden çoksa sonuncusu kalsın
        tekil = {}
        for t, r, a in satirlar:
            tekil[t] = (t, r, a)
        return sorted(tekil.values(), key=lambda x: x[0])

    @staticmethod
    def _cache_satirlari(veri) -> List[Tuple[Any, float, float]]:
        satirlar = []
        for t, r, a in veri.get("satirlar", []):
            g, ay, y = t.split(".")
            satirlar.append((datetime(int(y), int(ay), int(g)).date(), float(r), float(a)))
        return sorted(satirlar, key=lambda x: x[0])

    @staticmethod
    def _yedek_satirlar() -> List[Tuple[Any, float, float]]:
        sonuc = []
        for t, r, a in TCMB_FAIZ_YEDEK_SATIRLAR:
            g, ay, y = t.split(".")
            sonuc.append((datetime(int(y), int(ay), int(g)).date(), float(r), float(a)))
        return sorted(sonuc, key=lambda x: x[0])

    @staticmethod
    def faiz_tablosu_getir(yenile: bool = False) -> Tuple[List[Tuple[Any, float, float]], str]:
        """
        TCMB reeskont/avans tablosunu döndürür.
        Sıra: canlı TCMB (TR, sonra EN) -> yerel önbellek -> gömülü yedek satırlar.
        Dönüş: (satırlar, kaynak etiketi)
        """
        import time as _time
        # Her açılışta / her sayfa açılışında TCMB canlı kontrol edilir; yalnızca 60 sn'lik
        # kısa bellek süresi art arda tıklamalarda TCMB'yi yormamak içindir.
        if (TCMB_API._faiz_tablo_bellek is not None and not yenile
                and (_time.time() - TCMB_API._faiz_tablo_zaman) < TCMB_BELLEK_SANIYE):
            return TCMB_API._faiz_tablo_bellek

        # Günlük/haftalık önbellek kapısı kaldırıldı: her açılışta canlı TCMB denenir.
        # Önbellek yalnızca TCMB'ye ulaşılamazsa (aşağıda) kullanılır.

        for url in (TCMB_FAIZ_URL_TR, TCMB_FAIZ_URL_EN):
            try:
                resp = requests.get(url, timeout=6, headers={"User-Agent": "Mozilla/5.0"})
                resp.raise_for_status()
                resp.encoding = "utf-8"
                satirlar = TCMB_API.faiz_tablosu_ayristir(resp.text)
                if len(satirlar) >= 2:
                    try:
                        TCMB_FAIZ_CACHE.parent.mkdir(exist_ok=True)
                        with open(TCMB_FAIZ_CACHE, "w", encoding="utf-8") as f:
                            json.dump({
                                "guncelleme": datetime.now().isoformat(timespec="seconds"),
                                "kaynak": url,
                                "satirlar": [[t.strftime("%d.%m.%Y"), r, a] for t, r, a in satirlar],
                            }, f, ensure_ascii=False, indent=1)
                    except Exception as e:
                        logger.warning(f"⚠️ TCMB faiz önbelleği yazılamadı: {e}")
                    son = satirlar[-1][0].strftime("%d.%m.%Y")
                    logger.info(f"✅ TCMB faiz tablosu canlı çekildi: {len(satirlar)} satır, son değişiklik {son}")
                    TCMB_API._faiz_tablo_zaman = __import__('time').time(); TCMB_API._faiz_tablo_bellek = (satirlar, f"(TCMB canlı, son tebliğ: {son})")
                    return TCMB_API._faiz_tablo_bellek
                logger.warning(f"⚠️ TCMB faiz tablosu ayrıştırılamadı: {url}")
            except Exception as e:
                logger.warning(f"⚠️ TCMB faiz tablosu alınamadı ({url}): {e}")

        try:
            if TCMB_FAIZ_CACHE.exists():
                with open(TCMB_FAIZ_CACHE, "r", encoding="utf-8") as f:
                    veri = json.load(f)
                satirlar = TCMB_API._cache_satirlari(veri)
                if len(satirlar) >= 2:
                    son = satirlar[-1][0].strftime("%d.%m.%Y")
                    TCMB_API._faiz_tablo_zaman = __import__('time').time(); TCMB_API._faiz_tablo_bellek = (satirlar, f"(önbellek, son tebliğ: {son})")
                    return TCMB_API._faiz_tablo_bellek
        except Exception as e:
            logger.warning(f"⚠️ TCMB faiz önbelleği okunamadı: {e}")

        satirlar = TCMB_API._yedek_satirlar()
        son = satirlar[-1][0].strftime("%d.%m.%Y")
        TCMB_API._faiz_tablo_zaman = __import__('time').time(); TCMB_API._faiz_tablo_bellek = (satirlar, f"(çevrimdışı yedek, son tebliğ: {son})")
        return TCMB_API._faiz_tablo_bellek

# ==================== FAİZ SEÇİCİ ====================
class FaizSecici:
    """Senet türü ve para birimine göre faiz oranı seç (TCMB tablosundan otomatik)"""

    _oran_bellek: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def _son_satir(satirlar, sinir):
        """sinir tarihine eşit veya ondan önceki en son TCMB satırı"""
        uygun = [x for x in satirlar if x[0] <= sinir]
        return uygun[-1] if uygun else None

    @staticmethod
    def oranlari_hesapla(hedef: Optional[Any] = None) -> Dict[str, Any]:
        """
        3095 sayılı Kanun'a göre hedef tarihte (varsayılan: bugün) geçerli oranlar.

        - Ticari temerrüt / TL bono-çek (m.2/2): önceki yılın 31 Aralık günü geçerli
          TCMB kısa vadeli avans faizi. Hedef 1 Temmuz veya sonrasıysa ve 30 Haziran'daki
          avans oranı yılbaşındakinden 5 puan veya daha çok farklıysa 30 Haziran oranı.
        - Kanuni faiz / adi belge (m.1 ve m.2/1, 7589 s.K. m.10): önceki yılın 31 Aralık
          reeskont oranının %80'i; aynı 30 Haziran / 5 puan kuralı reeskont için uygulanır.
        """
        if hedef is None:
            hedef = datetime.now().date()
        elif isinstance(hedef, datetime):
            hedef = hedef.date()
        elif isinstance(hedef, str):
            hedef = datetime.strptime(hedef, "%d/%m/%Y").date()

        satirlar, tablo_kaynak = TCMB_API.faiz_tablosu_getir()
        anahtar = hedef.isoformat() + "|" + tablo_kaynak
        if anahtar in FaizSecici._oran_bellek:
            return FaizSecici._oran_bellek[anahtar]

        Y = hedef.year
        from datetime import date as _date
        onceki = FaizSecici._son_satir(satirlar, _date(Y - 1, 12, 31))
        if onceki is None:
            raise ValueError(f"{Y-1} yıl sonu için TCMB faiz satırı bulunamadı")

        ticari = onceki[2]
        reeskont = onceki[1]
        esas_ticari = onceki
        esas_kanuni = onceki
        if hedef >= _date(Y, 7, 1):
            haziran = FaizSecici._son_satir(satirlar, _date(Y, 6, 30))
            if haziran is not None:
                if abs(haziran[2] - onceki[2]) >= 5.0:
                    ticari = haziran[2]
                    esas_ticari = haziran
                if abs(haziran[1] - onceki[1]) >= 5.0:
                    reeskont = haziran[1]
                    esas_kanuni = haziran

        sonuc = {
            "ticari": round(ticari, 2),
            "kanuni": round(reeskont * 0.80, 2),
            "ticari_dayanak": f"avans %{esas_ticari[2]:.2f} ({esas_ticari[0].strftime('%d.%m.%Y')})",
            "kanuni_dayanak": f"reeskont %{esas_kanuni[1]:.2f} ({esas_kanuni[0].strftime('%d.%m.%Y')}) × %80",
            "tablo_kaynak": tablo_kaynak,
            "hedef": hedef,
        }
        FaizSecici._oran_bellek[anahtar] = sonuc
        return sonuc

    @staticmethod
    def sec(senet_tur: str, para: str, hedef: Optional[Any] = None) -> Tuple[float, str]:
        """
        Faiz oranı seç

        Kurallar:
        - Adi belge → 3095 Sayılı Kanun kanuni faiz / temerrüt faizi (m.1, m.2/1)
        - TL bono/çek → 3095 s.K. m.2/2 ticari temerrüt (TCMB avans faizi)
        - Döviz bono/çek → Kamu Bankaları Azami Mevduat Faizi
        """
        if senet_tur == "adi" or para == "TL":
            try:
                o = FaizSecici.oranlari_hesapla(hedef)
                if senet_tur == "adi":
                    faiz = o["kanuni"]
                    kaynak = f"3095 Sayılı Kanun Kanuni/Temerrüt Faizi, {o['kanuni_dayanak']} ({o['tablo_kaynak']})"
                else:
                    faiz = o["ticari"]
                    kaynak = f"3095 s.K. m.2/2 Ticari Temerrüt - TCMB Avans Faizi, {o['ticari_dayanak']} ({o['tablo_kaynak']})"
            except Exception as e:
                logger.error(f"❌ Otomatik faiz hesabı yapılamadı, yedek oran kullanılıyor: {e}")
                if senet_tur == "adi":
                    faiz, kaynak = VARSAYILAN_TEMERRUT_FAIZ, "3095 Sayılı Kanun Temerrüt Faizi (sabit yedek)"
                else:
                    faiz, kaynak = VARSAYILAN_REESKONT_FAIZ, "TCMB Reeskont Avans Faizi (sabit yedek)"
        else:
            faiz = VARSAYILAN_MEVDUAT_FAIZ.get(para, VARSAYILAN_MEVDUAT_FAIZ["EUR"])
            kaynak = f"Kamu Bankaları Azami Mevduat Faizi ({para})"

        logger.info(f"📊 Faiz seçildi: %{faiz} ({kaynak})")
        return faiz, kaynak

# ==================== KOMİSYON HESAPLAYICI ====================
class KomisyonHesaplayici:
    """Komisyon otomatik hesaplama"""
    
    @staticmethod
    def hesapla(tutar: float, oran: float = VARSAYILAN_KOMISYON_ORANI) -> float:
        """Komisyon = tutar × oran"""
        komisyon = round(max(0.0, tutar) * oran, 2)
        logger.info(f"💰 Komisyon hesaplandı: {tutar} × %{oran*100} = {komisyon}")
        return komisyon


class CekTazminatHesaplayici:
    """Çek tazminatı hesaplama (6102 s. TTK m. 783/3: karşılıksız kalan kısmın %10'u)"""

    @staticmethod
    def hesapla(karsiliksiz_tutar: float, oran: float = VARSAYILAN_CEK_TAZMINATI_ORANI) -> float:
        tazminat = round(max(0.0, karsiliksiz_tutar) * oran, 2)
        logger.info(f"💰 Çek tazminatı hesaplandı: {karsiliksiz_tutar} × %{oran*100} = {tazminat}")
        return tazminat

# ==================== TCMB ÇEK BANKA SORUMLULUK TUTARI ====================
_TR_AYLAR = {"ocak": 1, "şubat": 2, "subat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "mayis": 5, "haziran": 6,
             "temmuz": 7, "ağustos": 8, "agustos": 8, "eylül": 9, "eylul": 9, "ekim": 10, "kasım": 11, "kasim": 11,
             "aralık": 12, "aralik": 12}


def _pdf_metni(veri: bytes) -> str:
    try:
        try:
            import pymupdf as _fitz
        except ImportError:
            import fitz as _fitz
        with _fitz.open(stream=veri, filetype="pdf") as doc:
            return "\n".join(p.get_text() for p in doc)
    except Exception:
        pass
    import subprocess, tempfile
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(veri)
        yol = f.name
    try:
        out = subprocess.run(["pdftotext", "-layout", yol, "-"], capture_output=True, timeout=20)
        return out.stdout.decode("utf-8", errors="replace")
    finally:
        try:
            Path(yol).unlink()
        except Exception:
            pass


def _cek_liste_ayristir(metin: str) -> List[Dict[str, Any]]:
    """Tablo: '... 29 Ocak 2026 – 33152  30 Ocak 2026  16.350.- TL' (PDF metni satır satır da gelebilir) -> yürürlük + tutar."""
    duz = re.sub(r"\s+", " ", metin)
    ay = r"(Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)"
    tarih = r"(\d{1,2})\s+" + ay + r"\s+(\d{4})"
    satir_re = re.compile(tarih + r"\s*[–\-]?\s*[\d\.]+(?:\s*\(Mükerrer\))?\s+" + tarih + r"\s+(\d{1,3}(?:\.\d{3})*(?:,\d+)?)\s*\.?\s*-\s*TL", re.I)
    satirlar = []
    for m in satir_re.finditer(duz):
        g1, ay1, y1, g2, ay2, y2, tut = m.groups()
        ay_no = _TR_AYLAR.get(ay2.lower())
        if not ay_no:
            continue
        try:
            yururluk = datetime(int(y2), ay_no, int(g2)).date()
            tutar = float(tut.replace(".", "").replace(",", "."))
        except ValueError:
            continue
        if tutar <= 0:
            continue
        satirlar.append({"yururluk": yururluk.strftime("%d.%m.%Y"), "tutar": tutar, "rg": f"{int(g1)} {ay1} {y1}"})
    return satirlar


class CekBankaSorumluluk:
    """Yıllık TCMB karşılıksız çek yaprağı banka sorumluluk tutarı (her açılışta canlı kontrol + çevrimdışı önbellek + yedek)."""

    _bellek: Optional[Tuple[float, Dict[str, Any]]] = None

    @staticmethod
    def _sec(satirlar: List[Dict[str, Any]], gun) -> Optional[Dict[str, Any]]:
        uygun = []
        for s in satirlar:
            try:
                t = datetime.strptime(s["yururluk"], "%d.%m.%Y").date()
            except Exception:
                continue
            if t <= gun:
                uygun.append((t, s))
        if not uygun:
            return None
        return sorted(uygun, key=lambda x: x[0])[-1][1]

    @staticmethod
    def _canli() -> Tuple[List[Dict[str, Any]], str]:
        pdf_url = TCMB_CEK_LISTE_YEDEK_PDF
        try:
            r = requests.get(TCMB_CEK_LISTE_SAYFA, timeout=6, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            m = re.search(r'href="([^"]*5941_liste[^"]*\.pdf[^"]*)"', r.text, re.I)
            if m:
                href = m.group(1).replace("&amp;", "&")
                pdf_url = href if href.startswith("http") else "https://www.tcmb.gov.tr" + href
        except Exception as e:
            logger.warning(f"⚠️ TCMB çek listesi sayfası alınamadı: {e}")
        r = requests.get(pdf_url, timeout=6, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        satirlar = _cek_liste_ayristir(_pdf_metni(r.content))
        if not satirlar:
            raise ValueError("TCMB çek sorumluluk listesi ayrıştırılamadı")
        return satirlar, pdf_url

    @classmethod
    def getir(cls, yenile: bool = False) -> Dict[str, Any]:
        import time as _time
        bugun = datetime.now().date()
        # 7 günlük önbellek kapısı kaldırıldı: her açılışta canlı TCMB denenir;
        # 60 sn'lik kısa bellek süresi yalnızca art arda isteklerde TCMB'yi yormamak içindir.
        if cls._bellek and not yenile and (_time.time() - cls._bellek[0]) < TCMB_BELLEK_SANIYE:
            return cls._bellek[1]

        satirlar, kaynak, canli = None, "", False
        if satirlar is None:
            try:
                satirlar, kaynak = cls._canli()
                canli = True
                try:
                    TCMB_CEK_CACHE.parent.mkdir(exist_ok=True)
                    TCMB_CEK_CACHE.write_text(json.dumps({
                        "guncelleme": datetime.now().isoformat(timespec="seconds"),
                        "kaynak": kaynak, "satirlar": satirlar}, ensure_ascii=False, indent=1), encoding="utf-8")
                except Exception as e:
                    logger.warning(f"⚠️ TCMB çek sorumluluk önbelleği yazılamadı: {e}")
                logger.info(f"✅ TCMB çek banka sorumluluk listesi canlı çekildi: {len(satirlar)} satır")
            except Exception as e:
                logger.warning(f"⚠️ TCMB çek sorumluluk tutarı canlı alınamadı: {e}")
                try:
                    veri = json.loads(TCMB_CEK_CACHE.read_text(encoding="utf-8"))
                    if veri.get("satirlar"):
                        satirlar, kaynak, canli = veri["satirlar"], "Son kaydedilen TCMB listesi (önbellek; canlı erişim yok)", False
                except Exception:
                    pass
        if not satirlar:
            satirlar = [{"yururluk": y, "tutar": t, "rg": rg} for y, t, rg in TCMB_CEK_YEDEK_SATIRLAR]
            kaynak, canli = "Program içi doğrulanmış yedek (TCMB Tebliği 2026/4, RG 29.01.2026 / 33152)", False

        sec = cls._sec(satirlar, bugun) or {"yururluk": "30.01.2026", "tutar": BANKA_CEK_SORUMLULUK_2026, "rg": "29 Ocak 2026 – 33152"}
        yil = int(sec["yururluk"][-4:])
        sonuc = {
            "tutar": float(sec["tutar"]),
            "yil": yil,
            "yururluk": sec["yururluk"],
            "rg": sec.get("rg", ""),
            "canli": canli,
            "kaynak": kaynak,
            "etiket": f"{yil} TCMB Limiti: {tr_sayi(float(sec['tutar']))} TL",
            "guncel_yil_mi": yil == bugun.year,
        }
        cls._bellek = (_time.time(), sonuc)
        return sonuc


# ==================== DOĞRULAMA ====================
def tc_dogrula(tc: str) -> Tuple[bool, str]:
    if re.match(r'^\d{11}$', tc):
        return True, ""
    return False, "TC 11 haneli sayı olmalı"

def vkn_dogrula(vkn: str) -> Tuple[bool, str]:
    if re.match(r'^\d{10}$', vkn):
        return True, ""
    return False, "VKN 10 haneli sayı olmalı"

def tarih_dogrula(tarih: str) -> Tuple[bool, str]:
    try:
        datetime.strptime(tarih, "%d/%m/%Y")
        return True, ""
    except ValueError:
        return False, "GG/AA/YYYY formatında girin"

def tutar_dogrula(tutar_str: str) -> Tuple[bool, str]:
    try:
        tutar = float(tutar_str.replace(',', '.'))
        if tutar > 0:
            return True, ""
        return False, "Pozitif sayı olmalı"
    except ValueError:
        return False, "Geçersiz sayı"

def mersis_dogrula(mersis: str) -> Tuple[bool, str]:
    if not mersis:
        return True, ""
    if re.match(r'^\d{16}$', mersis):
        return True, ""
    return False, "MERSİS 16 haneli sayı olmalı"

# ==================== MANUEL GİRİŞ ====================
class ManuelGiris:
    @staticmethod
    def sor(alan_adi: str, ocr_oneri: Optional[OkumaSonucu] = None, 
            zorunlu: bool = True, validator=None) -> Any:
        print(f"\n{'='*70}")
        
        if ocr_oneri and not ocr_oneri.okunamadi:
            print(f"📖 {alan_adi}: OCR okudu (güven: {ocr_oneri.guven:.0%})")
            print(f"   Öneri: {ocr_oneri.deger}")
            secim = input("   Kabul ediyor musunuz? (E/h/yeni değer): ").strip().lower()
            
            if secim == 'e' or secim == '':
                return ocr_oneri.deger
            elif secim == 'h':
                pass
            else:
                return secim.upper() if isinstance(ocr_oneri.deger, str) else secim
        
        elif ocr_oneri and ocr_oneri.okunamadi:
            print(f"❌ {alan_adi}: OKUNAMADI ({ocr_oneri.neden})")
        
        while True:
            deger = input(f"   ➤ {alan_adi} girin: ").strip()
            
            if not deger:
                if zorunlu:
                    print(f"   ⚠️  Bu alan ZORUNLU!")
                    continue
                else:
                    return None
            
            if validator:
                try:
                    dogru, hata = validator(deger)
                    if dogru:
                        return deger
                    else:
                        print(f"   ❌ {hata}")
                        continue
                except Exception as e:
                    print(f"   ❌ Hata: {e}")
                    continue
            
            return deger

# ==================== OCR MOTORU ====================
class SefafOCR:
    """Şeffaf OCR - ASLA tahmin yapmaz"""
    
    def __init__(self):
        if not OCR_KURULU:
            raise RuntimeError("OCR kurulu değil!")
        self.ocr = PaddleOCR(use_angle_cls=True, lang='tr', show_log=False)
    
    def pdf_oku(self, pdf_yolu: str) -> Dict[str, OkumaSonucu]:
        try:
            doc = fitz.open(pdf_yolu)
            tum_metin = ""
            for sayfa in doc:
                tum_metin += sayfa.get_text() + "\n"
            doc.close()
        except Exception as e:
            logger.error(f"PDF okuma hatası: {e}")
            return self._hepsi_okunamadi("PDF açılamadı")
        
        try:
            ocr_sonuc = self.ocr.ocr(pdf_yolu, cls=True)
            ocr_metin = '\n'.join([satir[1][0] for sayfa in ocr_sonuc if sayfa for satir in sayfa])
        except Exception as e:
            logger.error(f"OCR hatası: {e}")
            return self._hepsi_okunamadi("OCR çalışmadı")
        
        birlesik = tum_metin + "\n" + ocr_metin
        sonuclar = {
            'tutar': self._tutar_oku(birlesik),
            'para': self._para_oku(birlesik),
            'vade': self._tarih_oku(birlesik, "vade"),
            'tanzim': self._tarih_oku(birlesik, "tanzim"),
            'tanzim_yeri': self._yer_oku(birlesik),
            'tur': self._tur_oku(birlesik),
            'borclu_firma': self._firma_oku(birlesik, "borçlu"),
            'lehtar_firma': self._firma_oku(birlesik, "lehtar"),
            'imza_sahipleri': self._imza_oku(birlesik),
            'vkn': self._vkn_oku(birlesik),
            'mersis': self._mersis_oku(birlesik),
        }
        return sonuclar
    
    def _hepsi_okunamadi(self, neden: str):
        alanlar = ['tutar', 'para', 'vade', 'tanzim', 'tanzim_yeri', 'tur',
                   'borclu_firma', 'lehtar_firma', 'imza_sahipleri', 'vkn', 'mersis']
        return {a: OkumaSonucu(okunamadi=True, neden=neden) for a in alanlar}
    
    def _tutar_oku(self, metin: str) -> OkumaSonucu:
        for p in [r'(\d{1,3}(?:\.\d{3})+|\d+)\s*(?:EUR|EURO|€)',
                  r'(?:EUR|EURO|€)\s*(\d{1,3}(?:\.\d{3})+|\d+)']:
            m = re.search(p, metin, re.IGNORECASE)
            if m:
                try:
                    t = float(m.group(1).replace('.', '').replace(',', ''))
                    if t > 0:
                        return OkumaSonucu(deger=t, guven=0.95, okunamadi=False)
                except: pass
        return OkumaSonucu(okunamadi=True, neden="Tutar bulunamadı")
    
    def _para_oku(self, metin: str) -> OkumaSonucu:
        para_map = {'EURO': 'EUR', 'EUR': 'EUR', '€': 'EUR', 'USD': 'USD',
                    'TL': 'TL', 'TRY': 'TL', 'GBP': 'GBP'}
        for k, v in para_map.items():
            if re.search(rf'\b{k}\b', metin, re.IGNORECASE):
                return OkumaSonucu(deger=v, guven=0.95, okunamadi=False)
        return OkumaSonucu(okunamadi=True, neden="Para birimi bulunamadı")
    
    def _tarih_oku(self, metin: str, tip: str) -> OkumaSonucu:
        keywords = ['vade', 'ödeme'] if tip == "vade" else ['tarih', 'düzenleme']
        for m in re.finditer(r'(\d{1,2})[./](\d{1,2})[./](\d{4})', metin):
            pos = m.start()
            once = metin[max(0, pos-50):pos].lower()
            if any(k in once for k in keywords):
                g, a, y = m.groups()
                return OkumaSonucu(
                    deger=f"{int(g):02d}/{int(a):02d}/{y}",
                    guven=0.90, okunamadi=False)
        return OkumaSonucu(okunamadi=True, neden=f"{tip} tarihi bulunamadı")
    
    def _yer_oku(self, metin: str) -> OkumaSonucu:
        for y in ['ALANYA', 'ANTALYA', 'İSTANBUL', 'ANKARA', 'İZMİR']:
            if re.search(rf'\b{y}\b', metin, re.IGNORECASE):
                return OkumaSonucu(deger=y, guven=0.85, okunamadi=False)
        return OkumaSonucu(okunamadi=True, neden="Yer bulunamadı")
    
    def _tur_oku(self, metin: str) -> OkumaSonucu:
        mu = metin.upper()
        if 'BONO' in mu: return OkumaSonucu(deger='bono', guven=0.95, okunamadi=False)
        if 'ÇEK' in mu: return OkumaSonucu(deger='cek', guven=0.95, okunamadi=False)
        return OkumaSonucu(okunamadi=True, neden="Tür bulunamadı")
    
    def _firma_oku(self, metin: str, tip: str) -> OkumaSonucu:
        p = r'Borçlu[:\s]+([^\n]+(?:Ltd|A\.?Ş|Şti)[^\n]*)' if tip == "borçlu" else r'Sayın[:\s]+([^\n]+(?:Ltd|A\.?Ş|Şti)[^\n]*)'
        m = re.search(p, metin, re.IGNORECASE)
        if m:
            f = re.sub(r'\s+', ' ', m.group(1).strip()).upper()
            if len(f) > 5:
                return OkumaSonucu(deger=f, guven=0.80, okunamadi=False)
        return OkumaSonucu(okunamadi=True, neden=f"{tip} firma bulunamadı")
    
    def _imza_oku(self, metin: str) -> OkumaSonucu:
        matches = re.findall(r'(?:İsim|Unvan)[:\s]+([A-ZÇĞİÖŞÜa-zçğıöşü\s]+?)\s*/\s*(\d{11})', metin)
        if matches:
            return OkumaSonucu(
                deger=[{'ad': i.strip().upper(), 'tc': t} for i, t in matches],
                guven=0.85, okunamadi=False)
        return OkumaSonucu(okunamadi=True, neden="İmza bulunamadı")
    
    def _vkn_oku(self, metin: str) -> OkumaSonucu:
        m = re.search(r'(?:Vergi No|VKN)[:\s/]+(\d{10})', metin, re.IGNORECASE)
        if m: return OkumaSonucu(deger=m.group(1), guven=0.95, okunamadi=False)
        return OkumaSonucu(okunamadi=True, neden="VKN bulunamadı")
    
    def _mersis_oku(self, metin: str) -> OkumaSonucu:
        m = re.search(r'(?:MERSİS|Mersis)[:\s/]+(\d{16})', metin, re.IGNORECASE)
        if m: return OkumaSonucu(deger=m.group(1), guven=0.95, okunamadi=False)
        return OkumaSonucu(okunamadi=True, neden="MERSİS bulunamadı")

# ==================== XML OLUŞTURUCU ====================
def tr_sayi(x: float, basamak: int = 2) -> str:
    """Türkçe sayı biçimi: 2124756.98 -> 2.124.756,98"""
    t = f"{x:,.{basamak}f}"
    return t.replace(",", "X").replace(".", ",").replace("X", ".")


def _tr_kucuk(s: str) -> str:
    return (s or "").replace("I", "ı").replace("İ", "i").lower()


def adres_ilce_il_temizle(adres: str, ilce: str, il: str) -> str:
    """Adresin sonundaki 'İlçe / İl' tekrarını siler; UYAP ilçe/il alanını kendisi eklediği için
    aksi halde 'Alanya / Antalya Alanya / ANTALYA' gibi iki kez görünür."""
    if not adres or not (ilce or il):
        return adres
    ek = r"(?:\s*&#xD;&#xA;PTT UETS:.*)?$"
    kaliplar = []
    if ilce and il:
        kaliplar.append(re.escape(ilce) + r"\s*[/\-]\s*" + re.escape(il))
    if ilce:
        kaliplar.append(re.escape(ilce))
    for kal in kaliplar:
        m = re.search(r"[\s,;/\-]+" + kal + r"\.?\s*" + ek, adres, flags=re.IGNORECASE)
        if m and _tr_kucuk(adres[:m.start()]).strip(" ,;/-"):
            yeni = adres[:m.start()].rstrip(" ,;/-")
            # UETS eki varsa koru
            uets = re.search(r"\s*&#xD;&#xA;PTT UETS:.*$", adres)
            if uets and uets.start() >= m.start():
                yeni = yeni + adres[uets.start():]
            return yeni
    return adres


class UyapXmlOlusturucu:
    def __init__(self):
        self.id_sayaci = 0
    
    def _yeni_id(self, prefix: str) -> str:
        self.id_sayaci += 1
        return f"{prefix}_{self.id_sayaci}"
    
    def olustur(self, vekil: Vekil, alacakli: Taraf, borclular: List[Taraf],
                senetler: List[Senet], doviz: Optional[DovizBilgisi] = None,
                takip_tarihi: Optional[str] = None) -> str:
        
        if not takip_tarihi:
            takip_tarihi = datetime.now().strftime("%d/%m/%Y")
        
        if not senetler:
            raise ValueError("En az bir senet girilmelidir.")
        paralar = {(x.para or "TL").upper() for x in senetler}
        if len(paralar) > 1:
            raise ValueError("Aynı takipteki senetlerin para birimi aynı olmalıdır; farklı para birimleri birlikte kullanılamaz (" + ", ".join(sorted(paralar)) + ").")
        senet = senetler[0]
        para_bilgi = PARA_BIRIMLERI.get(senet.para, PARA_BIRIMLERI["TL"])
        
        if senet.tur in ("bono", "cek"):
            takip_yolu, mahiyet, aciklama48 = "3", "1407", "KAMBİYO SENETLERİNE ÖZGÜ HACİZ"
        else:
            takip_yolu, mahiyet, aciklama48 = "0", "1407", "GENEL HACİZ YOLU"  # v1.27.0: 1401 DTD/KodluBilgiler'de yok; Diğer - Örnek 7 = 1407
        
        talep_metni = self._talep_metni(senet, doviz, senetler)
        try:
            import uyap_v137 as _V137
            talep_metni = (talep_metni or "") + _V137.serh_notu(senetler if senetler is not None else [senet])
        except Exception:
            pass
        
        root = ET.Element("exchangeData")
        header = ET.SubElement(root, "exchangeHeader")
        header.set("versiyon", "1.1")
        
        dosyalar = ET.SubElement(root, "dosyalar")
        dosya = ET.SubElement(dosyalar, "dosya")
        
        dosya.set("dosyaTuru", "0")
        dosya.set("takipTuru", "1")
        dosya.set("takipYolu", takip_yolu)
        dosya.set("takipSekli", "0")
        dosya.set("BK84MaddeUygulansin", "E")
        if senet.tur == "cek":
            dosya.set("BSMV5Uygulansin", "H")
            dosya.set("BSMV15Uygulansin", "H")
        else:
            dosya.set("BSMVUygulansin", "H")
        dosya.set("KKDFUygulansin", "H")
        dosya.set("dosyaTipi", "Genel İcra Dairesi")
        dosya.set("dosyaBelirleyicisi", borclular[0].ad)
        dosya.set("alacaklininTalepEttigiHak", talep_metni)
        dosya.set("mahiyetKodu", mahiyet)
        dosya.set("aciklama48e9", aciklama48)
        
        # Vekil
        vekil_var = bool(vekil and ((getattr(vekil, "ad", "") or "") + (getattr(vekil, "soyad", "") or "")).strip())
        if vekil_var:
            self._vekil_element(dosya, vekil)
        
        # Alacaklı
        alacakli_id = self._taraf_element(dosya, alacakli, "ALACAKLI", "21")
        alacakli_elem = dosya.find(f".//taraf[@id='{alacakli_id}']")
        if vekil_var:
            ref = ET.SubElement(alacakli_elem, "ref")
            ref.set("id", "VekilKisi_1")
            ref.set("to", "VekilKisi")
        
        # Borçlular
        taraf_idleri = [alacakli_id]
        borclu_rol_haritasi: Dict[str, str] = {}
        for borclu in borclular:
            bid = self._taraf_element(dosya, borclu, "BORÇLU", "22")
            taraf_idleri.append(bid)
            borclu_rol_haritasi[bid] = (borclu.borclu_rolu or "").strip().lower()
        
        # Senetler / Çekler: her bono ayrı <senet>, her çek ayrı <cek> olarak yazılır.
        for sn in senetler:
            pb = PARA_BIRIMLERI.get(sn.para, PARA_BIRIMLERI["TL"])
            if sn.tur == "cek":
                ibraz = sn.ibraz_tarihi or sn.vade
                faiz_bas = ibraz  # TTK m. 818/1-k yollamasıyla m. 725: ibraz gününden itibaren faiz
                faiz_bas = self._manuel_faiz_bas(sn, faiz_bas)
                asil_tutar = round(max(0.0, sn.tutar - sn.odeme_tutari), 2)
                if not faiz_bas:
                    gun, islemis_faiz = 0, 0.0
                    sn.faiz_dokum = []
                    faiz_bas = takip_tarihi
                else:
                    d1 = datetime.strptime(faiz_bas, "%d/%m/%Y")
                    d2 = datetime.strptime(takip_tarihi, "%d/%m/%Y")
                    gun = max(0, (d2 - d1).days)
                    islemis_faiz = self._donemsel_islemis(sn, asil_tutar, faiz_bas, takip_tarihi)
                self._cek_element(dosya, sn, pb, faiz_bas, takip_tarihi, islemis_faiz,
                                  taraf_idleri, alacakli_id, borclu_rol_haritasi)
            else:
                if sn.tur == "bono":
                    vade_dt = datetime.strptime(sn.vade, "%d/%m/%Y")
                    faiz_bas = (vade_dt + timedelta(days=1)).strftime("%d/%m/%Y")
                else:
                    faiz_bas = takip_tarihi
                faiz_bas = self._manuel_faiz_bas(sn, faiz_bas)
                if not faiz_bas:
                    gun, islemis_faiz = 0, 0.0
                    sn.faiz_dokum = []
                    faiz_bas = takip_tarihi
                else:
                    d1 = datetime.strptime(faiz_bas, "%d/%m/%Y")
                    d2 = datetime.strptime(takip_tarihi, "%d/%m/%Y")
                    gun = max(0, (d2 - d1).days)  # faiz vade+1 gününden başlar, takip günü dahil (Sinerji ile aynı)
                    islemis_faiz = self._donemsel_islemis(sn, sn.tutar, faiz_bas, takip_tarihi)
                self._senet_element(dosya, sn, pb, faiz_bas, takip_tarihi,
                                    islemis_faiz, taraf_idleri)
        
        rough = ET.tostring(root, encoding='unicode')
        reparsed = minidom.parseString(rough)
        _sonuc = reparsed.toprettyxml(indent="  ", encoding="utf-8").decode('utf-8')
        for _k in ("\u2014", "\u2013", "\u2012", "\u2015", "\u2212", "\u00b7", "\u2022", "\u2027", "\u2010", "\u2011"):
            _sonuc = _sonuc.replace(_k, "-")
        return _sonuc
    
    def _vekil_element(self, parent, vekil: Vekil):
        ve = ET.SubElement(parent, "VekilKisi")
        ve.set("id", "VekilKisi_1")
        
        v = ET.SubElement(ve, "vekil")
        v.set("kurumAvukatiMi", "H")
        v.set("avukatlikBuroAdi", vekil.buro)
        v.set("borcluVekiliMi", "H")
        v.set("vekilTipi", "S")
        v.set("sigortaliMi", "H")
        v.set("vergiNo", vekil.tc)
        
        k = ET.SubElement(ve, "kisiTumBilgileri")
        k.set("id", "kisiTumBilgileri_1")
        k.set("tcKimlikNo", vekil.tc)
        k.set("adi", vekil.ad)
        k.set("soyadi", vekil.soyad)
        k.set("cinsiyeti", "E")
        
        a = ET.SubElement(ve, "adres")
        a.set("id", "adres_1")
        a.set("adres", vekil.adres)
        a.set("adresTuruAciklama", "Yurt İçi İkametgah Adresi")
        a.set("adresTuru", "ADRTR00001")
        a.set("ilKodu", vekil.il_kodu)
        a.set("il", vekil.il)
        a.set("ilce", vekil.ilce)
        a.set("ilceKodu", vekil.ilce_kodu)
    
    def _taraf_element(self, parent, taraf: Taraf, rol: str, rol_id: str) -> str:
        te = ET.SubElement(parent, "taraf")
        tid = self._yeni_id("taraf")
        te.set("id", tid)
        
        kk = ET.SubElement(te, "kisiKurumBilgileri")
        kk.set("id", self._yeni_id("KisiKurumBilgileri"))
        kk.set("ad", taraf.ad)
        
        if taraf.tip == "kisi":
            k = ET.SubElement(kk, "kisiTumBilgileri")
            k.set("id", self._yeni_id("kisiTumBilgileri"))
            k.set("tcKimlikNo", taraf.kimlik)
            p = taraf.ad.split()
            k.set("adi", p[0] if p else taraf.ad)
            k.set("soyadi", ' '.join(p[1:]) if len(p) > 1 else "")
            k.set("cinsiyeti", taraf.cinsiyet or "E")
            
            a = ET.SubElement(kk, "adres")
            a.set("id", self._yeni_id("adres"))
            a.set("adres", ptt_uets_adres_birlestir(adres_ilce_il_temizle(taraf.adres, taraf.ilce, taraf.il), getattr(taraf, "uets", "")))
            a.set("adresTuruAciklama", "Yurt İçi İkametgah Adresi")
            a.set("adresTuru", "ADRTR00001")
            a.set("ilKodu", taraf.il_kodu)
            a.set("il", taraf.il)
            a.set("ilce", taraf.ilce)
            a.set("ilceKodu", taraf.ilce_kodu)
            if taraf.posta_kodu:
                a.set("postaKodu", taraf.posta_kodu)
        else:
            kurum = ET.SubElement(kk, "kurum")
            kurum.set("kurumAdi", taraf.ad)
            kurum.set("vergiNo", taraf.kimlik)
            kurum.set("vergiDairesi", taraf.vergi_dairesi or "ALANYA")
            kurum.set("kamuOzel", "O")
            kurum.set("harcDurumu", "1")
            if taraf.mersis:
                kurum.set("mersisNo", taraf.mersis)
            
            a = ET.SubElement(kk, "adres")
            a.set("id", self._yeni_id("adres"))
            adres_metin = ptt_uets_adres_birlestir(adres_ilce_il_temizle(taraf.adres, taraf.ilce, taraf.il), taraf.uets)
            a.set("adres", adres_metin)
            a.set("adresTuruAciklama", "Yurt İçi İşyeri Adresi")
            a.set("adresTuru", "ADRTR00002")
            a.set("ilKodu", taraf.il_kodu)
            a.set("il", taraf.il)
            a.set("ilce", taraf.ilce)
            a.set("ilceKodu", taraf.ilce_kodu)
            if taraf.posta_kodu:
                a.set("postaKodu", taraf.posta_kodu)
        
        # UYAP'a başarıyla yüklenmiş örnek XML (Sinerji) ile aynı sıra:
        # taraf -> kisiKurumBilgileri, iban, rolTur, ref
        # Alacaklıda <iban no="..."/> her zaman yazılır; IBAN girilmediyse no="" (örnekte de boş).
        # Bu eleman hiç yoksa UYAP "alacaklı taraf iban bilgisi bulunamadı" hatası verir.
        if rol == "ALACAKLI" or taraf.iban:
            iban = ET.SubElement(te, "iban")
            iban.set("no", (taraf.iban or "").replace(" ", "").upper())

        r = ET.SubElement(te, "rolTur")
        r.set("Rol", rol)
        r.set("rolID", rol_id)

        return tid
    
    # ---------- v1.17.0 manuel faiz başlangıcı ----------
    def _manuel_faiz_bas(self, senet: "Senet", varsayilan: str) -> str:
        """Manuel İşlemiş Faiz sekmesinde tarih girildiyse onu kullanır. Elle girilmiş ama boş/geçersizse
        '' döner (Okunamadı — faiz hesaplanmaz, tarih uydurulmaz)."""
        import uyap_donemsel_faiz as DF
        if not getattr(senet, "faiz_bas_elle", False):
            senet.faiz_okunamadi = not bool(DF.tarih_coz(varsayilan))
            return varsayilan
        d = DF.tarih_coz(getattr(senet, "faiz_baslangic", "") or "")
        if not d:
            senet.faiz_okunamadi = True
            return ""
        senet.faiz_okunamadi = False
        return DF.tarih_tr(d)

    # ---------- v1.16.0 dönemsel faiz ----------
    def _donemsel_islemis(self, senet: "Senet", anapara: float, faiz_bas: str, takip_tarihi: str) -> float:
        """TL bono/çek: 3095 m.2/2 ticari dönemleri; adi belge: kanuni faiz dönemleri; döviz veya elle girilen oran: sabit."""
        import uyap_donemsel_faiz as DF
        b = DF.tarih_coz(faiz_bas); t = DF.tarih_coz(takip_tarihi)
        sabit_mi = bool(getattr(senet, "faiz_sabit", False)) or (senet.faiz_kaynagi or "").startswith("Manuel") or (senet.para or "TL").upper() != "TL"
        m = DF.manuel_alanlari_oku({"faiz_secim": getattr(senet, "faiz_secim", ""), "manuel_oran": getattr(senet, "manuel_oran", None),
                                    "manuel_islemis_faiz": getattr(senet, "manuel_islemis_faiz", None)})
        secim = m["secim"]
        if secim == "yok":
            r = {"dokum": [], "faiz": 0.0, "son_oran": 0.0}
        elif secim == "sabit" and m["oran"] and m["oran"] > 0:
            sabit_mi = True
            senet.faiz_orani = float(m["oran"])
            r = DF.sabit(anapara, b, t, float(m["oran"]), "Sözleşmesel Sabit Faiz")
        elif secim in ("ticari", "ticari_avans", "yasal", "mevduat"):
            sabit_mi = False
            r = DF.hesapla(anapara, "ticari" if secim.startswith("ticari") else secim, b, t)
            if r.get("son_oran"):
                senet.faiz_orani = float(r["son_oran"])
        elif sabit_mi:
            r = DF.sabit(anapara, b, t, float(senet.faiz_orani or 0), "Sözleşmesel Sabit Faiz" if (senet.para or "TL").upper() == "TL" else "Sabit Oran")
        else:
            tur = "yasal" if senet.tur == "adi" else "ticari"
            r = DF.hesapla(anapara, tur, b, t)
            if r.get("son_oran"):
                senet.faiz_orani = float(r["son_oran"])  # takip tarihindeki güncel dönem oranı (işleyecek faiz için)
        dokum_m = r.get("dokum") or []
        faiz_m = float(r.get("faiz") or 0.0)
        if m["tutar"] is not None and m["tutar"] >= 0 and secim != "yok":
            # Elle girilen işlemiş faiz: dönem satırları korunur, toplam elle girilen tutara oranlanır
            if dokum_m:
                dokum_m = DF.dokum_olcekle(dokum_m, m["tutar"])
            elif m["tutar"] > 0:
                dokum_m = [{"bas": DF.tarih_tr(b) if b else faiz_bas, "son": DF.tarih_tr(t) if t else takip_tarihi, "gun": 0, "oran": float(senet.faiz_orani or 0), "faiz": m["tutar"]}]
            faiz_m = float(m["tutar"])
            senet.faiz_manuel_tutar = True
        senet.faiz_dokum = dokum_m
        senet.faiz_sabit_uygulandi = sabit_mi
        senet.faiz_dokum_metni = DF.dokum_metni(senet.faiz_dokum)
        return faiz_m

    def _donem_faiz_satirlari(self, parent, senet: "Senet", para_bilgi: Dict, faiz_bas: str, takip_tarihi: str,
                              islemis_faiz: float, taraf_idleri: List[str]):
        """Her faiz dönemi için AYRI 7182 Geçmiş Gün Faizi satırı."""
        import uyap_donemsel_faiz as DF
        dokum = [d for d in (getattr(senet, "faiz_dokum", None) or []) if float(d.get("faiz") or 0) > 0]
        if not dokum and islemis_faiz > 0:
            gun = 0
            try:
                gun = max(0, (datetime.strptime(takip_tarihi, "%d/%m/%Y") - datetime.strptime(faiz_bas, "%d/%m/%Y")).days)
            except Exception:
                pass
            dokum = [{"bas": faiz_bas, "son": takip_tarihi, "gun": gun, "oran": float(senet.faiz_orani or 0), "faiz": islemis_faiz}]
        ad = {"bono": "Bono", "cek": "Çek", "adi": "Alacak"}.get(senet.tur, "Alacak")
        for d in dokum:
            fk = ET.SubElement(parent, "alacakKalemi")
            fk.set("id", self._yeni_id("alacakKalem"))
            fk.set("alacakKalemAdi", "Geçmiş Gün Faizi")
            fk.set("alacakKalemKodTuru", "2")
            fk.set("alacakKalemKod", "7182")
            ack = DF.donem_aciklama(ad, d)
            if getattr(senet, "faiz_sabit_uygulandi", False) and (senet.para or "TL").upper() == "TL":
                ack += " · Sözleşmesel Sabit Faiz"
            fk.set("alacakKalemKodAciklama", ack[:300])
            fk.set("aciklama", ack[:300])
            fk.set("alacakKalemTutar", f"{float(d['faiz']):.2f}")
            fk.set("alacakKalemIlkTutar", f"{float(d['faiz']):.2f}")
            fk.set("tutarTur", para_bilgi["kod"])
            fk.set("tutarAdi", para_bilgi["adi"])
            fk.set("dovizKurCevrimi", "0")
            for tid in taraf_idleri:
                ref = ET.SubElement(fk, "ref")
                ref.set("id", tid)
                ref.set("to", "taraf")

    def _senet_element(self, parent, senet: Senet, para_bilgi: Dict,
                       faiz_bas: str, takip_tarihi: str, islemis_faiz: float,
                       taraf_idleri: List[str]):
        se = ET.SubElement(parent, "senet")
        se.set("id", self._yeni_id("senet"))
        se.set("islemlerBasladimi", "E")
        se.set("tutarTur", para_bilgi["kod"])
        se.set("tutarAdi", para_bilgi["adi"])
        se.set("belgeninTutari", f"{senet.tutar:.2f}")
        se.set("tanzimTarihi", senet.tanzim)
        se.set("vadeTarihi", senet.vade)
        se.set("olmasiGrknPulDegeri", "")
        se.set("uzerindekiPulunDegeri", "")
        se.set("tanzimYeri", senet.tanzim_yeri)
        
        kalem_bilgi = ALACAK_KODLARI.get(senet.tur, ALACAK_KODLARI["adi"])
        
        # Asıl Alacak
        asil = ET.SubElement(se, "alacakKalemi")
        asil.set("id", self._yeni_id("alacakKalem"))
        asil.set("alacakKalemAdi", "Asıl Alacak")
        asil.set("alacakKalemKodTuru", kalem_bilgi["kod_turu"])
        asil.set("alacakKalemKod", kalem_bilgi["kod"])
        asil.set("alacakKalemKodAciklama", kalem_bilgi["aciklama"])
        asil_tutar = senet.tutar - senet.odeme_tutari
        asil.set("alacakKalemTutar", f"{asil_tutar:.2f}")
        asil.set("alacakKalemIlkTutar", f"{senet.tutar:.2f}")
        asil.set("tutarTur", para_bilgi["kod"])
        asil.set("tutarAdi", para_bilgi["adi"])
        asil.set("dovizKurCevrimi", "0")
        
        faiz = ET.SubElement(asil, "faiz")
        faiz.set("id", self._yeni_id("faiz"))
        faiz.set("baslangicTarihi", takip_tarihi)
        faiz.set("faizOran", f"{senet.faiz_orani:.2f}")
        faiz.set("faizTipKod", "FAIZT00003")
        faiz.set("faizTipKodAciklama", "Diğer")
        faiz.set("faizSureTip", "2")
        
        for tid in taraf_idleri:
            ref = ET.SubElement(asil, "ref")
            ref.set("id", tid)
            ref.set("to", "taraf")
        
        # İşlemiş Faiz — v1.16.0: her dönem AYRI 7182 Geçmiş Gün Faizi satırı
        self._donem_faiz_satirlari(se, senet, para_bilgi, faiz_bas, takip_tarihi, islemis_faiz, taraf_idleri)
        # Komisyon
        if senet.komisyon_tutari > 0:
            kk = ET.SubElement(se, "alacakKalemi")
            kk.set("id", self._yeni_id("alacakKalem"))
            kk.set("alacakKalemAdi", "Komisyon")
            kk.set("alacakKalemKodTuru", "0")
            kk.set("alacakKalemKod", "7174")
            kk.set("alacakKalemKodAciklama", "Komisyon")
            kk.set("alacakKalemTutar", f"{senet.komisyon_tutari:.2f}")
            kk.set("alacakKalemIlkTutar", f"{senet.komisyon_tutari:.2f}")
            kk.set("tutarTur", para_bilgi["kod"])
            kk.set("tutarAdi", para_bilgi["adi"])
            kk.set("dovizKurCevrimi", "0")
            
            for tid in taraf_idleri:
                ref = ET.SubElement(kk, "ref")
                ref.set("id", tid)
                ref.set("to", "taraf")
    
    def _cek_element(self, parent, senet: Senet, para_bilgi: Dict,
                     faiz_bas: str, takip_tarihi: str, islemis_faiz: float,
                     taraf_idleri: List[str], alacakli_id: str,
                     borclu_rol_haritasi: Dict[str, str]):
        """UYAP 2026 exchange.dtd <cek> elemanı ve alacak kalemleri."""
        ce = ET.SubElement(parent, "cek")
        ce.set("id", self._yeni_id("cek"))
        ce.set("islemlerBasladimi", "E")
        ce.set("kocanNo", senet.hesap_no or "")
        ce.set("seriNo", __import__("uyap_v137").seri_no_yaz(senet.cek_no, getattr(senet, "seri_kodu", "")))
        ce.set("kesideTarihi", senet.tanzim or "")
        ce.set("kesideYeri", senet.tanzim_yeri or "")
        ce.set("tutar", f"{senet.tutar:.2f}")
        ce.set("tutarTur", para_bilgi["kod"])
        ce.set("tutarTurAciklama", para_bilgi["adi"])
        ce.set("odemeYeri", senet.odeme_yeri or senet.tanzim_yeri or "")
        ce.set("ibrazTarihi", senet.ibraz_tarihi or senet.vade or "")
        ce.set("bankaID", "")
        ce.set("bankaSubeKod", senet.banka_sube_kod or "")
        ce.set("bankaAdi", senet.banka_adi or "")
        ce.set("bankaSubeAdi", senet.banka_sube_adi or "")
        ce.set("bankaSubeIl", "")
        ce.set("bankaSubeIlce", "")
        ce.set("bankaSubeAdres", "")

        asil_tutar = round(max(0.0, senet.tutar - senet.odeme_tutari), 2)

        # 1) Asıl Alacak (karşılıksız kalan kısım) — alacakKalemKod=7168
        asil = ET.SubElement(ce, "alacakKalemi")
        asil.set("id", self._yeni_id("alacakKalem"))
        asil.set("alacakKalemAdi", "Asıl Alacak")
        asil.set("alacakKalemKodTuru", "1")
        asil.set("alacakKalemKod", "7168")
        asil.set("alacakKalemKodAciklama", "Çek")
        asil.set("alacakKalemTutar", f"{asil_tutar:.2f}")
        asil.set("alacakKalemIlkTutar", f"{senet.tutar:.2f}")
        asil.set("tutarTur", para_bilgi["kod"])
        asil.set("tutarAdi", para_bilgi["adi"])
        asil.set("dovizKurCevrimi", "0")

        # Takip tarihinden itibaren faiz YALNIZCA asıl alacağa işler (tazminat ve komisyona faiz yürütülmez)
        faiz = ET.SubElement(asil, "faiz")
        faiz.set("id", self._yeni_id("faiz"))
        faiz.set("baslangicTarihi", takip_tarihi)
        faiz.set("faizOran", f"{senet.faiz_orani:.2f}")
        faiz.set("faizTipKod", "FAIZT00003")
        faiz.set("faizTipKodAciklama", "Diğer")
        faiz.set("faizSureTip", "2")

        for tid in taraf_idleri:
            ref = ET.SubElement(asil, "ref")
            ref.set("id", tid)
            ref.set("to", "taraf")

        # İşlemiş Faiz — v1.16.0: her dönem AYRI 7182 Geçmiş Gün Faizi satırı
        self._donem_faiz_satirlari(ce, senet, para_bilgi, faiz_bas, takip_tarihi, islemis_faiz, taraf_idleri)
        # 3) %10 Çek Tazminatı (TTK m. 783/3) — alacakKalemKod=7176, FAİZ YÜRÜTÜLMEZ
        # Yargıtay 12. HD (E. 2022/8302, K. 2023/1095): yalnızca çeki düzenleyen (keşideci) sorumludur;
        # cirantalar çek tazminatından sorumlu tutulamaz.
        if senet.cek_tazminati_tutari > 0:
            tk = ET.SubElement(ce, "alacakKalemi")
            tk.set("id", self._yeni_id("alacakKalem"))
            tk.set("alacakKalemAdi", "Çek Tazminatı")
            tk.set("alacakKalemKodTuru", "0")
            tk.set("alacakKalemKod", "7176")
            tk.set("alacakKalemKodAciklama", "Çek Tazminatı")
            tk.set("alacakKalemTutar", f"{senet.cek_tazminati_tutari:.2f}")
            tk.set("alacakKalemIlkTutar", f"{senet.cek_tazminati_tutari:.2f}")
            tk.set("tutarTur", para_bilgi["kod"])
            tk.set("tutarAdi", para_bilgi["adi"])
            tk.set("dovizKurCevrimi", "0")

            if senet.cek_tazminati_ciranta_haric:
                kesideci_idleri = [tid for tid in taraf_idleri if tid != alacakli_id and borclu_rol_haritasi.get(tid) != "ciranta"]
                taz_taraflar = [alacakli_id] + (kesideci_idleri if kesideci_idleri else [tid for tid in taraf_idleri if tid != alacakli_id])
            else:
                taz_taraflar = taraf_idleri

            for tid in taz_taraflar:
                ref = ET.SubElement(tk, "ref")
                ref.set("id", tid)
                ref.set("to", "taraf")

        # 4) %0,3 Çek Komisyonu (TTK m. 818/1-k & m. 725) — alacakKalemKod=7174, FAİZ YÜRÜTÜLMEZ
        # Cirantalar da komisyondan sorumludur (Yargıtay 12. HD E. 2022/8302, K. 2023/1095).
        if senet.komisyon_tutari > 0:
            kk = ET.SubElement(ce, "alacakKalemi")
            kk.set("id", self._yeni_id("alacakKalem"))
            kk.set("alacakKalemAdi", "Komisyon")
            kk.set("alacakKalemKodTuru", "0")
            kk.set("alacakKalemKod", "7174")
            kk.set("alacakKalemKodAciklama", "Komisyon")
            kk.set("alacakKalemTutar", f"{senet.komisyon_tutari:.2f}")
            kk.set("alacakKalemIlkTutar", f"{senet.komisyon_tutari:.2f}")
            kk.set("tutarTur", para_bilgi["kod"])
            kk.set("tutarAdi", para_bilgi["adi"])
            kk.set("dovizKurCevrimi", "0")

            for tid in taraf_idleri:
                ref = ET.SubElement(kk, "ref")
                ref.set("id", tid)
                ref.set("to", "taraf")

    def _cek_kismi_notu(self, senetler: Optional[List[Senet]]) -> str:
        if not senetler:
            return ""
        parcalar = []
        coklu = len(senetler) > 1
        for i, sn in enumerate(senetler, 1):
            if sn.tur != "cek" or not sn.odeme_tutari or sn.odeme_tutari <= 0:
                continue
            kalan = round(sn.tutar - sn.odeme_tutari, 2)
            onek = f"{i}. çek ({sn.cek_no}): " if coklu and sn.cek_no else (f"{i}. çek: " if coklu else "")
            dusum = "banka yasal sorumluluk bedeli" if sn.odeme_turu == "yasal" else "kısmi ödeme"
            parcalar.append(
                f"{onek}Çek bedeli {tr_sayi(sn.tutar)} {sn.para} olup {tr_sayi(sn.odeme_tutari)} {sn.para} {dusum} düşülerek "
                f"{tr_sayi(kalan)} {sn.para} karşılıksız kalan kısım talep edilmiştir."
            )
        return (" " + " ".join(parcalar)) if parcalar else ""

    def _talep_metni(self, senet: Senet, doviz: Optional[DovizBilgisi], senetler: Optional[List[Senet]] = None) -> str:
        kismi_notu = self._cek_kismi_notu(senetler if senetler is not None else [senet])
        if senet.para == "TL" or not doviz:
            return (
                f"Tutarındaki toplam alacağın tahsilde tekerrür olmamak şartıyla, "
                f"takip tarihinden itibaren Asıl alacağa ({ALACAK_KODLARI.get(senet.tur, ALACAK_KODLARI['adi'])['aciklama']}) - YILLIK (%{tr_sayi(senet.faiz_orani)}) oranında "
                f"ve değişen oranlarda işleyecek {('Reeskont - Avans Faizi' if senet.tur in ('bono', 'cek') else 'Yasal Faiz')}, icra gideri ve vekalet ücreti ile birlikte tahsili talebidir. "
                f"(Fazlaya dair ve faiz oranlarındaki artıştan doğan talep hakkımız saklıdır) "
                f"TBK. 100.mad. gereğince kısmi ödemeler öncelikle varsa işlemiş faiz, masraf ve ferilere mahsup edilecektir." + kismi_notu
            )
        else:
            return (
                f"Tutarındaki toplam alacağın "
                f"(Takip tarihindeki karşılığı: '1 {senet.para} = {tr_sayi(doviz.kur, 4)} TL' "
                f"Harca Esas Değer {tr_sayi(doviz.harca_esas_deger_tl)} TL) "
                f"tahsilde tekerrür olmamak şartıyla, takip tarihinden itibaren "
                f"Asıl alacağa ({ALACAK_KODLARI[senet.tur]['aciklama']}) - "
                f"YILLIK (%{tr_sayi(senet.faiz_orani)}) oranında ve değişen oranlarda işleyecek "
                f"1 Yıla Kadar Vadeli Kamu Bankalarınca Fiilen Uygulanan Azami Mevduat Faiz Oranları ({senet.para}) - "
                f"fiili ödeme günündeki EFEKTİF SATIŞ kuru üzerinden - "
                f"icra gideri ve vekalet ücreti ile birlikte tahsili talebidir. "
                f"(Fazlaya dair ve faiz oranlarındaki artıştan doğan talep hakkımız saklıdır) "
                f"TBK. 100.mad. gereğince kısmi ödemeler öncelikle varsa işlemiş faiz, masraf ve ferilere mahsup edilecektir." + kismi_notu
            )

# ==================== ANA PROGRAM ====================
def main():
    print("=" * 70)
    print("  UYAP XML Üretici v5.0")
    print("=" * 70)
    print("\n📌 FAİZ KAYNAKLARI (Otomatik - TCMB tablosundan):")
    try:
        _o = FaizSecici.oranlari_hesapla()
        print(f"   • TL Bono/Çek    → Ticari temerrüt, TCMB avans faizi (%{_o['ticari']:g})")
        print("   • Döviz Bono/Çek → Kamu Bankaları Azami Mevduat Faizi")
        print(f"   • Adi Belge      → 3095 Sayılı Kanun kanuni faiz (%{_o['kanuni']:g})")
        print(f"   • Kaynak         → {_o['tablo_kaynak']}")
    except Exception as _e:
        print(f"   • TL Bono/Çek    → TCMB Reeskont Avans Faizi (%{VARSAYILAN_REESKONT_FAIZ})")
        print("   • Döviz Bono/Çek → Kamu Bankaları Azami Mevduat Faizi")
        print(f"   • Adi Belge      → 3095 Sayılı Kanun Temerrüt Faizi (%{VARSAYILAN_TEMERRUT_FAIZ})")
        print(f"   ⚠️ Otomatik faiz hesabı yapılamadı: {_e}")
    print("\n📌 KOMİSYON: Otomatik (%0.3)")
    print("📌 DÖVİZ KURU: TCMB'den otomatik\n")
    
    # PDF okuma seçimi
    print("\n📄 VERİ GİRİŞİ:")
    print("  1) PDF'den OCR ile oku")
    print("  2) Tamamen manuel giriş")
    mod = input("Seçim: ").strip()
    
    ocr_sonuclari = None
    
    if mod == "1":
        if not OCR_KURULU:
            print("\n❌ OCR kurulu değil! pip install pymupdf paddleocr")
            print("   Manuel girişe geçiliyor...\n")
            mod = "2"
        else:
            pdf_yolu = input("\n📄 PDF dosya yolu: ").strip()
            if not Path(pdf_yolu).exists():
                print(f"❌ Dosya bulunamadı: {pdf_yolu}")
                return
            
            print("\n⏳ PDF okunuyor...")
            try:
                ocr = SefafOCR()
                ocr_sonuclari = ocr.pdf_oku(pdf_yolu)
                
                print("\n" + "="*70)
                print("📊 OCR OKUMA ÖZETİ")
                print("="*70)
                ok, oku = 0, 0
                for alan, sonuc in ocr_sonuclari.items():
                    if sonuc.okunamadi:
                        print(f"  ❌ {alan:20s}: OKUNAMADI")
                        oku += 1
                    else:
                        print(f"  ✅ {alan:20s}: {str(sonuc.deger)[:40]}")
                        ok += 1
                print(f"\n📈 {ok} okundu, {oku} okunamadı\n")
            except Exception as e:
                print(f"\n❌ OCR hatası: {e}")
                mod = "2"
    
    # VEKİL SEÇİMİ
    print("\n" + "="*70)
    print("👤 VEKİL (AVUKAT) SEÇİMİ")
    print("="*70)
    for _k in sorted(VEKILLER, key=lambda x: (len(x), x)):
        print(f"  {_k}) Av. {VEKILLER[_k]['ad'].capitalize()} {VEKILLER[_k]['soyad']}")
    print("  4) Diğer (manuel giriş)")
    
    while True:
        secim = input("\nSeçiminiz (1-4): ").strip()
        if secim in VEKILLER:
            v = VEKILLER[secim]
            vekil = Vekil(**v)
            print(f"✅ Seçildi: Av. {v['ad']} {v['soyad']}")
            break
        elif secim == "4":
            print("\n📝 Manuel vekil bilgileri:")
            vekil = Vekil(
                ad=ManuelGiris.sor("Ad", zorunlu=True).upper(),
                soyad=ManuelGiris.sor("Soyad", zorunlu=True).upper(),
                tc=ManuelGiris.sor("TC (11 hane)", zorunlu=True, validator=tc_dogrula),
                buro=ManuelGiris.sor("Büro adı", zorunlu=True).upper(),
                adres=ManuelGiris.sor("Adres", zorunlu=True).upper(),
                il=ManuelGiris.sor("İl (varsayılan ANTALYA)", zorunlu=False).upper() or "ANTALYA",
                ilce=ManuelGiris.sor("İlçe (varsayılan ALANYA)", zorunlu=False).upper() or "ALANYA"
            )
            break
        print("❌ Geçersiz seçim! 1-4 arası girin.")
    
    # ALACAKLI
    print("\n" + "="*70)
    print("💰 ALACAKLI")
    print("="*70)
    print("  1) Kişi  2) Kurum")
    while True:
        tip = input("Tip: ").strip()
        if tip in ("1", "2"): break
    
    if tip == "1":
        alacakli = Taraf(
            tip="kisi",
            ad=ManuelGiris.sor("Ad Soyad", zorunlu=True).upper(),
            kimlik=ManuelGiris.sor("TC", zorunlu=True, validator=tc_dogrula),
            adres=ManuelGiris.sor("Adres", zorunlu=True).upper(),
            cinsiyet=ManuelGiris.sor("Cinsiyet (E/K)", zorunlu=True).upper(),
            iban=ManuelGiris.sor("IBAN (boş olabilir)", zorunlu=False)
        )
    else:
        alacakli = Taraf(
            tip="kurum",
            ad=ManuelGiris.sor("Kurum Unvanı", zorunlu=True).upper(),
            kimlik=ManuelGiris.sor("VKN", zorunlu=True, validator=vkn_dogrula),
            adres=ManuelGiris.sor("Adres", zorunlu=True).upper(),
            vergi_dairesi=ManuelGiris.sor("Vergi Dairesi", zorunlu=True).upper(),
            mersis=ManuelGiris.sor("MERSİS (boş olabilir)", zorunlu=False, validator=mersis_dogrula),
            uets=ManuelGiris.sor("UETS (boş olabilir)", zorunlu=False)
        )
    
    # BORÇLULAR
    print("\n" + "="*70)
    print("👥 BORÇLULAR (boş ad = bitir)")
    print("="*70)
    
    borclular = []
    i = 1
    while True:
        ad = input(f"\nBorçlu {i} adı (bitirmek için Enter): ").strip()
        if not ad:
            if not borclular:
                print("❌ En az bir borçlu gerekli!")
                continue
            break
        
        print("  1) Kişi  2) Kurum")
        while True:
            tip = input("Tip: ").strip()
            if tip in ("1", "2"): break
        
        if tip == "1":
            borclular.append(Taraf(
                tip="kisi",
                ad=ad.upper(),
                kimlik=ManuelGiris.sor("TC", zorunlu=True, validator=tc_dogrula),
                adres=ManuelGiris.sor("Adres", zorunlu=True).upper(),
                cinsiyet=ManuelGiris.sor("Cinsiyet (E/K)", zorunlu=True).upper(),
                posta_kodu=ManuelGiris.sor("Posta kodu (boş olabilir)", zorunlu=False) or ""
            ))
        else:
            borclular.append(Taraf(
                tip="kurum",
                ad=ad.upper(),
                kimlik=ManuelGiris.sor("VKN", zorunlu=True, validator=vkn_dogrula),
                adres=ManuelGiris.sor("Adres", zorunlu=True).upper(),
                vergi_dairesi=ManuelGiris.sor("Vergi Dairesi", zorunlu=True).upper(),
                mersis=ManuelGiris.sor("MERSİS (boş olabilir)", zorunlu=False, validator=mersis_dogrula) or "",
                posta_kodu=ManuelGiris.sor("Posta kodu (boş olabilir)", zorunlu=False) or "",
                uets=ManuelGiris.sor("UETS (boş olabilir)", zorunlu=False) or ""
            ))
        i += 1
    
    # SENET BİLGİLERİ
    print("\n" + "="*70)
    print("📄 SENET BİLGİLERİ")
    print("="*70)
    
    tur_oneri = ocr_sonuclari.get('tur') if ocr_sonuclari else None
    tutar_oneri = ocr_sonuclari.get('tutar') if ocr_sonuclari else None
    para_oneri = ocr_sonuclari.get('para') if ocr_sonuclari else None
    vade_oneri = ocr_sonuclari.get('vade') if ocr_sonuclari else None
    tanzim_oneri = ocr_sonuclari.get('tanzim') if ocr_sonuclari else None
    yer_oneri = ocr_sonuclari.get('tanzim_yeri') if ocr_sonuclari else None
    
    tur_str = ManuelGiris.sor("Senet türü (bono/cek/adi)", tur_oneri, zorunlu=True).lower()
    
    tutar_str = ManuelGiris.sor("Senet tutarı", tutar_oneri, zorunlu=True, validator=tutar_dogrula)
    tutar = float(tutar_str.replace(',', '.'))
    
    para = ManuelGiris.sor("Para birimi (TL/EUR/USD/GBP)", para_oneri, zorunlu=True).upper()
    while para not in PARA_BIRIMLERI:
        print("❌ Geçersiz!")
        para = ManuelGiris.sor("Para birimi", zorunlu=True).upper()
    
    vade = ManuelGiris.sor("Vade (GG/AA/YYYY)", vade_oneri, zorunlu=True, validator=tarih_dogrula)
    tanzim = ManuelGiris.sor("Tanzim (GG/AA/YYYY)", tanzim_oneri, zorunlu=True, validator=tarih_dogrula)
    tanzim_yeri = ManuelGiris.sor("Tanzim yeri", yer_oneri, zorunlu=True).upper()
    
    # FAİZ - OTOMATİK
    print("\n" + "="*70)
    print("📊 FAİZ ORANI (OTOMATİK)")
    print("="*70)
    
    faiz_orani, faiz_kaynagi = FaizSecici.sec(tur_str, para)
    print(f"✅ Otomatik seçildi: %{faiz_orani}")
    print(f"   Kaynak: {faiz_kaynagi}")
    
    degistir = input("\nFaiz oranını değiştirmek ister misiniz? (E/h): ").strip().lower()
    if degistir == 'e':
        faiz_str = ManuelGiris.sor("Yeni faiz oranı (%)", zorunlu=True, validator=tutar_dogrula)
        faiz_orani = float(faiz_str.replace(',', '.'))
        faiz_kaynagi = "Manuel girildi"
    
    # KOMİSYON - OTOMATİK
    print("\n" + "="*70)
    print("💰 KOMİSYON (OTOMATİK)")
    print("="*70)
    
    komisyon_orani = VARSAYILAN_KOMISYON_ORANI
    komisyon_tutari = 0.0
    
    if tur_str == "bono":
        komisyon_tutari = KomisyonHesaplayici.hesapla(tutar, komisyon_orani)
        print(f"✅ Otomatik hesaplandı: {tutar} × %{komisyon_orani*100} = {komisyon_tutari} {para}")
        
        degistir = input("\nKomisyonu değiştirmek ister misiniz? (E/h): ").strip().lower()
        if degistir == 'e':
            k_str = ManuelGiris.sor("Yeni komisyon tutarı", zorunlu=True, validator=tutar_dogrula)
            komisyon_tutari = float(k_str.replace(',', '.'))
    
    # Kısmi ödeme
    odeme_str = ManuelGiris.sor("Daha önce ödenen tutar (0 = yok)", zorunlu=False, validator=tutar_dogrula)
    odeme = float(odeme_str.replace(',', '.')) if odeme_str else 0.0
    
    senet = Senet(
        tur=tur_str,
        tutar=tutar,
        para=para,
        vade=vade,
        tanzim=tanzim,
        tanzim_yeri=tanzim_yeri,
        faiz_orani=faiz_orani,
        faiz_kaynagi=faiz_kaynagi,
        komisyon_orani=komisyon_orani,
        komisyon_tutari=komisyon_tutari,
        odeme_tutari=odeme
    )
    
    senetler = [senet]
    
    # DÖVİZ KURU - OTOMATİK
    doviz = None
    if para != "TL":
        print("\n" + "="*70)
        print(f"💱 DÖVİZ KURU ({para})")
        print("="*70)
        
        print("TCMB'den çekiliyor...")
        doviz = TCMB_API.doviz_kuru_cek(para)
        
        if doviz:
            print(f"✅ 1 {para} = {doviz.kur:.4f} TL ({doviz.tarih})")
        else:
            print("❌ TCMB'den çekilemedi!")
            kur_str = ManuelGiris.sor(f"1 {para} = ? TL (manuel)", zorunlu=True, validator=tutar_dogrula)
            doviz = DovizBilgisi(kur=float(kur_str.replace(',', '.')), harca_esas_deger_tl=0)
        
        # Harca esas hesapla
        d1 = datetime.strptime(senet.vade, "%d/%m/%Y")
        d2 = datetime.now()
        faiz_bas_dt = d1 + timedelta(days=1)
        gun = max(0, (d2 - faiz_bas_dt).days)
        islemis = round(senet.tutar * (senet.faiz_orani / 100.0) * gun / 365.0, 2)
        toplam = senet.tutar + komisyon_tutari + islemis
        doviz.harca_esas_deger_tl = round(toplam * doviz.kur, 2)
        
        print(f"\n📊 Harca Esas Değer: {doviz.harca_esas_deger_tl:,.2f} TL")
    
    # TAKİP TARİHİ
    print("\n" + "="*70)
    print("📅 TAKİP TARİHİ")
    print("="*70)
    bugun = datetime.now().strftime("%d/%m/%Y")
    takip = input(f"Takip tarihi (Enter = bugün: {bugun}): ").strip()
    if not takip:
        takip = bugun
    elif not tarih_dogrula(takip)[0]:
        print("❌ Geçersiz, bugün kullanılıyor")
        takip = bugun
    
    # ÖZET
    print("\n" + "="*70)
    print("📋 TAKİP ÖZETİ")
    print("="*70)
    print(f"Vekil:        Av. {vekil.ad} {vekil.soyad}")
    print(f"Alacaklı:     {alacakli.ad}")
    print(f"Borçlular:    {len(borclular)} adet")
    print(f"Senet Türü:   {senet.tur.upper()}")
    print(f"Tutar:        {senet.tutar:,.2f} {senet.para}")
    print(f"Vade:         {senet.vade}")
    print(f"Tanzim:       {senet.tanzim}")
    print(f"Faiz Oranı:   %{senet.faiz_orani} ({senet.faiz_kaynagi})")
    if senet.komisyon_tutari > 0:
        print(f"Komisyon:     {senet.komisyon_tutari:,.2f} {senet.para}")
    if doviz:
        print(f"Döviz Kuru:   1 {senet.para} = {doviz.kur:.4f} TL")
        print(f"Harca Esas:   {doviz.harca_esas_deger_tl:,.2f} TL")
    print(f"Takip Tarihi: {takip}")
    
    onay = input("\n✅ XML oluşturulsun mu? (E/h): ").strip().lower()
    if onay == 'h':
        print("❌ İptal edildi")
        return
    
    # XML ÜRET
    print("\n⚙️  XML üretiliyor...")
    try:
        olusturucu = UyapXmlOlusturucu()
        xml = olusturucu.olustur(vekil, alacakli, borclular, senetler, doviz, takip)
        
        dosya_adi = f"UYAP_{tur_str.upper()}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xml"
        with open(dosya_adi, "w", encoding="utf-8") as f:
            f.write(xml)
        
        # Yedekle
        yedek_dir = Path("yedekler") / datetime.now().strftime("%Y/%m")
        yedek_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy(dosya_adi, yedek_dir / dosya_adi)
        
        print(f"\n✅ BAŞARILI: {dosya_adi}")
        print(f"📁 Boyut: {len(xml):,} byte")
        print(f"💾 Yedek: {yedek_dir / dosya_adi}")
        
        print(f"\n📌 UYAP'A YÜKLEMEDEN ÖNCE:")
        print(f"   1. Vekil TC ({vekil.tc}) UYAP oturumunuzla eşleşiyor mu?")
        print(f"   2. Tüm bilgileri gözle kontrol edin")
        
        logger.info(f"XML oluşturuldu: {dosya_adi}")
        
    except Exception as e:
        print(f"\n❌ HATA: {e}")
        logger.exception("Detay:")

if __name__ == "__main__":
    main()


# ==================== v1.18.0: PTT UETS Adresi ====================
_UETS_KOD = re.compile(r"(\d{5})\s*-\s*(\d{5})\s*-\s*(\d{5})")
_UETS_PARCA = re.compile(
    r"[\s,;·/\-]*\[?\s*(?:(?:PTT\s*)?(?:UETS|KEP\s*/\s*UETS)(?:\s*Adres[i]?)?\s*[:\-]?\s*)?\[?\s*\d{5}\s*-\s*\d{5}\s*-\s*\d{5}\s*\]?(?:\s*UETS\b)?",
    re.IGNORECASE,
)


def uets_kod_bul(*degerler: Any) -> str:
    """Verilen metinlerden ilk geçerli XXXXX-XXXXX-XXXXX PTT UETS kodunu döndürür (tahmin yapmaz)."""
    for d in degerler:
        m = _UETS_KOD.search(str(d or ""))
        if m:
            return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return ""


def uets_adresten_ayir(adres: Any, uets: Any = "") -> Tuple[str, str]:
    """Adres metnine karışmış 'UETS: ...' / '[...]' kodunu ayıklar; (fiziksel adres, uets kodu) döner."""
    a = str(adres or "")
    kod = uets_kod_bul(uets)
    if _UETS_KOD.search(a):
        if not kod:
            kod = uets_kod_bul(a)
        a = _UETS_PARCA.sub(" ", a)
        a = re.sub(r"\s{2,}", " ", a).strip(" ,;·/-")
    return a.strip(), kod


def ptt_uets_adres_birlestir(adres: Any, uets: Any = "") -> str:
    """Fiziksel adres + UETS -> '<adres> · PTT UETS Adresi: XXXXX-XXXXX-XXXXX' (yalnız biri varsa yalnız o)."""
    fiz, kod = uets_adresten_ayir(adres, uets)
    if fiz and kod:
        return f"{fiz} · PTT UETS Adresi: {kod}"
    if kod:
        return f"PTT UETS Adresi: {kod}"
    return fiz


def uets_metinden_etiketli(metin: Any) -> str:
    """Metinde 'UETS' etiketiyle birlikte yazılmış kodu döndürür; etiketsiz kodları almaz."""
    t = str(metin or "")
    for m in re.finditer(r"UETS", t, re.IGNORECASE):
        cevre = t[max(0, m.start() - 40): m.end() + 60]
        k = uets_kod_bul(cevre)
        if k:
            return k
    return ""
