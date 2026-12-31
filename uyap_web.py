# -*- coding: utf-8 -*-
"""
UYAP e-İcra XML Üretici - PDF Öncelikli Yerel Web Uygulaması
=============================================================
PDF / JPG / PNG / WEBP senedi yükle -> sistem okunabilen alanları doldurur ->
tereddütlü / okunamayan alanlar SARI / KIRMIZI uyarıyla gösterilir (ASLA tahmin yapılmaz)
-> tek tıkla UYAP XML.

Çalıştırma:  python uyap_web.py        (tarayıcıda http://127.0.0.1:8765 açılır)
Yalnızca 127.0.0.1 dinler; dışarıya açılmaz. Ücretli servis kullanmaz.
"""
import base64
import json
import logging
import os
import re
import sys
import tempfile
import threading
import time
import webbrowser
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

BASE = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
os.chdir(BASE)
if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(BASE))

import requests  # noqa: E402
import uyap_xml_uretici as U  # noqa: E402
import uyap_ilam_motor as IM  # noqa: E402
import uyap_ek_takipler as EK  # noqa: E402
import uyap_rehin_motor as RM  # noqa: E402  v1.20.0 İpotek & Rehin
import uyap_v122 as V122  # noqa: E402  v1.22.0 TBK m.100, döviz, toplu takip, profiller
import uyap_coklu_evrak as CE  # noqa: E402  v1.24.0 tek sayfada birden fazla bono/çek
import uyap_v125 as V125  # noqa: E402  v1.25.0 uyuşmazlık, banka BSMV, ek borçlu
import uyap_v129 as V129  # noqa: E402  v1.29.0 ilam taraf, %20 tazminat, UDF, maskeleme, ihtiyati haciz
import uyap_v135 as V135  # noqa: E402  v1.35.0 çoklu vekil ve ofis modu
V135.requests_sar(requests)

# ==================== SÜRÜM VE GÜNCELLEME ====================
APP_VERSION = "1.40.1"
GITHUB_REPO = "avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI"
GITHUB_LATEST_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
GITHUB_RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"
EXE_ADI = "UYAP-XML-Kolay-Icra-Takip.exe"
_GUNCELLEME = {"zaman": 0.0, "bilgi": None}
_GUNCELLEME_KILIT = threading.Lock()


def _surum_demet(s):
    nums = re.findall(r"\d+", str(s or ""))
    return tuple(int(x) for x in nums[:3]) + (0,) * (3 - len(nums[:3]))


def guncelleme_kontrol(yenile=False):
    """GitHub'daki en son sürümü denetler (4 sn zaman aşımı, 60 sn kısa bellek). Çevrimdışıysa sessizce 'bilinmiyor' döner."""
    with _GUNCELLEME_KILIT:
        if _GUNCELLEME["bilgi"] is not None and not yenile and (time.time() - _GUNCELLEME["zaman"]) < 60:
            return _GUNCELLEME["bilgi"]
    bilgi = {"mevcut": APP_VERSION, "son": None, "yeni_var": False, "frozen": bool(getattr(sys, "frozen", False)),
             "sayfa": GITHUB_RELEASES_URL, "denetlendi": False}
    try:
        r = requests.get(GITHUB_LATEST_API, timeout=4, headers={"Accept": "application/vnd.github+json", "User-Agent": "UYAP-XML-Kolay-Icra-Takip"})
        r.raise_for_status()
        j = r.json()
        tag = str(j.get("tag_name") or "")
        bilgi["son"] = tag.lstrip("vV")
        bilgi["sayfa"] = j.get("html_url") or GITHUB_RELEASES_URL
        bilgi["yeni_var"] = bool(tag) and _surum_demet(tag) > _surum_demet(APP_VERSION)
        for a in j.get("assets") or []:
            if a.get("name") == EXE_ADI:
                bilgi["_exe_url"] = a.get("browser_download_url")
                bilgi["_exe_boyut"] = a.get("size")
        bilgi["denetlendi"] = True
    except Exception as e:
        log.info("Sürüm denetimi yapılamadı (çevrimdışı olabilir): %s", e)
    with _GUNCELLEME_KILIT:
        _GUNCELLEME["bilgi"] = bilgi
        _GUNCELLEME["zaman"] = time.time()
    return bilgi


def guncelleme_bilgisi_dis():
    """Sayfa acilisini bekletmez: son bilinen sonucu dondurur, eskiyse denetimi arka planda yeniler."""
    with _GUNCELLEME_KILIT:
        b0 = _GUNCELLEME["bilgi"]
        taze = b0 is not None and (time.time() - _GUNCELLEME["zaman"]) < 60
    if not taze:
        threading.Thread(target=lambda: guncelleme_kontrol(yenile=True), daemon=True).start()
    b = dict(b0) if b0 is not None else {"mevcut": APP_VERSION, "son": None, "yeni_var": False,
                                         "frozen": bool(getattr(sys, "frozen", False)), "sayfa": GITHUB_RELEASES_URL, "denetlendi": False}
    b.pop("_exe_url", None)
    b.pop("_exe_boyut", None)
    return b


def guncelleme_uygula():
    """Yalnızca Windows .exe (frozen) için: yeni .exe indirilir, doğrulanır ve yardımcı .bat ile değiştirilip yeniden başlatılır."""
    if not getattr(sys, "frozen", False):
        return {"ok": False, "hata": "Otomatik güncelleme yalnızca Windows .exe sürümünde yapılabilir.", "sayfa": GITHUB_RELEASES_URL}
    b = guncelleme_kontrol(yenile=True)
    if not b.get("yeni_var"):
        return {"ok": False, "hata": "Yeni sürüm bulunamadı." if b.get("denetlendi") else "GitHub'a ulaşılamadı; internet bağlantısını kontrol edin."}
    url = b.get("_exe_url")
    if not url or not str(url).startswith("https://github.com/" + GITHUB_REPO + "/releases/download/"):
        return {"ok": False, "hata": "Yeni sürümün .exe dosyası bulunamadı.", "sayfa": b.get("sayfa")}
    mevcut = Path(sys.executable).resolve()
    gecici = Path(tempfile.gettempdir())
    pid = os.getpid()
    yeni = gecici / f"UYAP-XML-update-{pid}.exe"
    bat = gecici / f"UYAP-XML-update-{pid}.bat"
    yerel = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")) / "UYAP-XML-Kolay-Icra"
    yedek = yerel / EXE_ADI
    try:
        with requests.get(url, stream=True, timeout=(6, 60), headers={"User-Agent": "UYAP-XML-Kolay-Icra-Takip"}) as r:
            r.raise_for_status()
            with open(yeni, "wb") as f:
                for parca in r.iter_content(chunk_size=1024 * 256):
                    if parca:
                        f.write(parca)
        boyut = yeni.stat().st_size
        with open(yeni, "rb") as f:
            bas = f.read(2)
        if bas != b"MZ" or boyut < 1024 * 1024 or (b.get("_exe_boyut") and int(b["_exe_boyut"]) != boyut):
            yeni.unlink(missing_ok=True)
            return {"ok": False, "hata": "İndirilen dosya doğrulanamadı; güncelleme yapılmadı."}
    except Exception as e:
        try:
            yeni.unlink(missing_ok=True)
        except Exception:
            pass
        return {"ok": False, "hata": f"İndirme başarısız: {e}"}

    satirlar = [
        "@echo off",
        "setlocal DisableDelayedExpansion",
        "set /a UYAP_DENEME=0",
        "set /a UYAP_BEKLE=0",
        "ping -n 3 127.0.0.1 >nul",
        ":bekle",
        f'powershell -NoProfile -NonInteractive -Command "if (Get-Process -Id {pid} -ErrorAction SilentlyContinue) {{ exit 0 }} else {{ exit 1 }}" >nul 2>&1',
        "if errorlevel 1 goto kopyala",
        "set /a UYAP_BEKLE+=1",
        "if %UYAP_BEKLE% GEQ 15 goto kopyala",
        "ping -n 2 127.0.0.1 >nul",
        "goto bekle",
        ":kopyala",
        "set /a UYAP_DENEME+=1",
        'copy /y "%UYAP_TEMP_EXE%" "%UYAP_TARGET_EXE%" >nul 2>&1',
        "if errorlevel 1 goto tekrar",
        'fc /b "%UYAP_TEMP_EXE%" "%UYAP_TARGET_EXE%" >nul 2>&1',
        "if errorlevel 1 goto tekrar",
        'set "UYAP_BASLAT=%UYAP_TARGET_EXE%"',
        "goto baslat",
        ":tekrar",
        "if %UYAP_DENEME% GEQ 5 goto yedek",
        "ping -n 2 127.0.0.1 >nul",
        "goto kopyala",
        ":yedek",
        'if not exist "%UYAP_FALLBACK_DIR%" mkdir "%UYAP_FALLBACK_DIR%" >nul 2>&1',
        'copy /y "%UYAP_TEMP_EXE%" "%UYAP_FALLBACK_EXE%" >nul 2>&1',
        "if errorlevel 1 goto basarisiz",
        'fc /b "%UYAP_TEMP_EXE%" "%UYAP_FALLBACK_EXE%" >nul 2>&1',
        "if errorlevel 1 goto basarisiz",
        'set "UYAP_BASLAT=%UYAP_FALLBACK_EXE%"',
        ":baslat",
        "set PYINSTALLER_RESET_ENVIRONMENT=1",
        'cd /d "%UYAP_UPDATE_DIR%"',
        'start "" "%UYAP_BASLAT%"',
        'del /q "%UYAP_TEMP_EXE%" >nul 2>&1',
        "goto bitir",
        ":basarisiz",
        "set PYINSTALLER_RESET_ENVIRONMENT=1",
        'start "" "%UYAP_TARGET_EXE%"',
        ":bitir",
        'del "%~f0"',
    ]
    try:
        with open(bat, "w", encoding="ascii", newline="") as f:
            f.write((chr(13) + chr(10)).join(satirlar) + chr(13) + chr(10))
        import subprocess
        flags = 0
        if os.name == "nt":
            flags = 0x00000008 | 0x00000200 | 0x08000000
        ortam = os.environ.copy()
        ortam.update({
            "UYAP_TEMP_EXE": str(yeni),
            "UYAP_TARGET_EXE": str(mevcut),
            "UYAP_FALLBACK_DIR": str(yerel),
            "UYAP_FALLBACK_EXE": str(yedek),
            "UYAP_UPDATE_DIR": str(gecici),
        })
        subprocess.Popen(["cmd", "/c", str(bat)], cwd=str(gecici), env=ortam, creationflags=flags, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        for dosya in (yeni, bat):
            try:
                dosya.unlink(missing_ok=True)
            except Exception:
                pass
        return {"ok": False, "hata": f"Güncelleme başlatılamadı: {e}", "sayfa": GITHUB_RELEASES_URL}
    threading.Timer(1.0, lambda: os._exit(0)).start()
    return {"ok": True, "mesaj": f"Yeni sürüm (v{b.get('son')}) indirildi; program yeniden başlatılıyor…", "son": b.get("son")}


try:
    import pymupdf as fitz  # noqa: E402
except ImportError:  # eski ad
    import fitz  # noqa: E402

HOST = "127.0.0.1"
PORT = int(os.environ.get("UYAP_PORT") or os.environ.get("UYAP_WEB_PORT") or "8765")
CIKTI = BASE / "cikti"
MAX_BOYUT = 30 * 1024 * 1024
MAX_SAYFA = 25
GEMINI_MODELLER = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest", "gemini-3-flash-preview"]

(BASE / "logs").mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.FileHandler(BASE / "logs" / "uyap_web.log", encoding="utf-8")],
)
log = logging.getLogger("uyap_web")

IZINLI_UZANTI = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
SENET_ALANLARI = ["tur", "tutar", "para", "vade", "tanzim", "tanzim_yeri", "cek_no", "banka_adi", "banka_sube_adi", "banka_sube_kod", "hesap_no", "ibraz_tarihi", "odeme_yeri", "seri_kodu", "serh_tarihi", "serh_turu"]
TARAF_ALANLARI = ["tip", "ad", "kimlik", "adres", "vergi_dairesi", "mersis", "il", "ilce", "iban"]


# =====================================================================
#  YEREL AYARLAR & ANAHTAR (asla yazdırılmaz / loglanmaz)
# =====================================================================
def _ayar_dosyasi() -> Path:
    if os.name == "nt":
        kok = Path(os.environ.get("APPDATA") or Path.home()) / "UYAP-XML-Kolay-Icra"
    else:
        kok = Path.home() / ".uyap-xml-kolay-icra"
    return kok / "ayarlar.json"


def _ayarlari_oku() -> dict:
    yol = _ayar_dosyasi()
    try:
        if yol.exists():
            d = json.loads(yol.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
    except Exception as e:
        log.warning("Yerel ayarlar okunamadı: %s", e)
    return {}


def _ayarlari_yaz(yeni: dict) -> dict:
    mevcut = _ayarlari_oku()
    if not isinstance(mevcut, dict):
        mevcut = {}
    mevcut.update(yeni)
    yol = _ayar_dosyasi()
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(mevcut, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        if os.name != "nt":
            os.chmod(yol, 0o600)
    except Exception:
        pass
    return mevcut


def _anahtar_maskele(k: str) -> str:
    k = (k or "").strip()
    if not k:
        return ""
    if len(k) <= 8:
        return "*" * len(k)
    return f"{k[:4]}…{k[-4:]}"


def _yapay_zekasiz_mi() -> bool:
    return bool(_ayarlari_oku().get("yapay_zekasiz", False))


def _kayitli_avukatlar() -> list:
    adlar = []
    try:
        for _v in V135.yukle().get("vekiller") or []:
            if str(_v.get("adsoyad") or "").strip():
                adlar.append(str(_v["adsoyad"]).strip())
    except Exception:
        pass
    for v in (U.VEKILLER or {}).values():
        if isinstance(v, dict):
            ad = f"{v.get('ad') or v.get('adi') or ''} {v.get('soyad') or v.get('soyadi') or ''}".strip() or str(v.get("ad_soyad") or "").strip()
            if ad:
                adlar.append(ad)
    ay = _ayarlari_oku()
    for k in ("vekil_ad_soyad", "avukat_ad_soyad"):
        if ay.get(k):
            adlar.append(str(ay[k]).strip())
    for extra in (ay.get("kayitli_avukatlar") or []):
        if isinstance(extra, str) and extra.strip():
            adlar.append(extra.strip())
    # v1.35.0: aynı avukat farklı büyük/küçük harfle iki kez gelmesin (maskeleme etiketleri tek kalsın)
    tekil, gorulen = [], set()
    for ad in adlar:
        k = " ".join(ad.replace("İ", "i").replace("I", "i").lower().replace("i̇", "i").replace("ı", "i").split())
        if k in gorulen:
            continue
        gorulen.add(k)
        tekil.append(ad)
    return tekil


def _gemini_anahtari():
    """v1.35.0: seçili vekilin kendi anahtarı, yoksa ofis ortak anahtarı (Yapay Zekâsız Mod her şeyi engeller)."""
    try:
        return V135.gemini_anahtari_yeni()
    except Exception:
        return _gemini_anahtari_v135_eski()


def _arsiv_yolu() -> Path:
    return _ayar_dosyasi().parent / "uyap_takip_arsivi.json"


def _gemini_anahtari_v135_eski():
    if _yapay_zekasiz_mi():
        return ""
    try:
        k_ayar = str(_ayarlari_oku().get("gemini_api_key") or "").strip()
        if k_ayar:
            return k_ayar
    except Exception:
        pass
    k = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if k:
        return k
    for p in (BASE / ".env", Path.home() / "kaya" / "futbol" / ".env"):
        try:
            if p.exists():
                for satir in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                    m = re.match(r"^\s*(?:export\s+)?GEMINI_API_KEY\s*=\s*(.+?)\s*$", satir)
                    if m:
                        v = m.group(1).strip().strip('"').strip("'")
                        if v:
                            return v
        except Exception:
            pass
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as hk:
                v, _ = winreg.QueryValueEx(hk, "GEMINI_API_KEY")
                if v and str(v).strip():
                    return str(v).strip()
        except Exception:
            pass
    return ""


# =====================================================================
#  DOĞRULAMA
# =====================================================================
def tc_gecerli(tc: str) -> bool:
    if not re.fullmatch(r"\d{11}", tc or "") or tc[0] == "0":
        return False
    d = [int(c) for c in tc]
    d10 = ((d[0] + d[2] + d[4] + d[6] + d[8]) * 7 - (d[1] + d[3] + d[5] + d[7])) % 10
    d11 = sum(d[:10]) % 10
    return d10 == d[9] and d11 == d[10]


def vkn_gecerli(v: str) -> bool:
    """10 haneli VKN kontrol basamağı (GİB algoritması)"""
    if not re.fullmatch(r"\d{10}", v or ""):
        return False
    d = [int(c) for c in v]
    toplam = 0
    for i in range(9):
        tmp = (d[i] + (9 - i)) % 10
        if tmp == 0:
            katki = 0
        else:
            katki = (tmp * (2 ** (9 - i))) % 9
            if katki == 0:
                katki = 9
        toplam += katki
    return (10 - (toplam % 10)) % 10 == d[9]


def tarih_normalize(s: str):
    s = (s or "").strip()
    m = re.fullmatch(r"(\d{1,2})[./\-\s](\d{1,2})[./\-\s](\d{4})", s)
    if m:
        g, a, y = m.groups()
    else:
        m2 = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
        if not m2:
            return None
        y, a, g = m2.groups()
    try:
        dt = datetime(int(y), int(a), int(g))
    except ValueError:
        return None
    return dt.strftime("%d/%m/%Y")


def tutar_normalize(v):
    """'25.000,00 TL' / '25000.00' / 25000 -> float veya None"""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if v > 0 else None
    s = str(v).strip()
    s = re.sub(r"(?i)(tl|try|eur|usd|gbp|₺|€|\$|£|euro|dolar)", "", s)
    s = re.sub(r"\s+", "", s)
    if not s or not re.fullmatch(r"[\d.,]+", s):
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parca = s.split(",")
        if len(parca) == 2 and len(parca[1]) in (1, 2):
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "." in s:
        parca = s.split(".")
        if len(parca) > 2 or (len(parca) == 2 and len(parca[1]) == 3):
            s = s.replace(".", "")
    try:
        f = float(s)
    except ValueError:
        return None
    return f if f > 0 else None


def _alan(deger=None, durum="okunamadi", neden=""):
    return {"deger": deger, "durum": durum, "neden": neden}


def _metin(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def _ham_alan(x):
    if isinstance(x, dict) and ("deger" in x or "durum" in x):
        durum = str(x.get("durum") or "").strip().lower()
        if durum not in ("kesin", "supheli", "okunamadi"):
            durum = "supheli" if _metin(x.get("deger")) else "okunamadi"
        return _alan(x.get("deger"), durum, _metin(x.get("neden")))
    if x is None or _metin(x) == "":
        return _alan(None, "okunamadi", "Belgede bulunamadı")
    return _alan(x, "supheli", "Okuma kesinliği bildirilmedi, kontrol edin")


BELIRSIZ_ISARET = re.compile(r"[*?]|…|\.{3}|[xX_]{3,}|okunam|silik|belirsiz", re.I)


def dogrula_alan(ad, a, taraf_tip=None):
    """Deterministik güvenlik ağı: 'kesin' denen alan doğrulamadan geçmezse düşürülür."""
    deger = a.get("deger")
    durum = a.get("durum", "okunamadi")
    neden = a.get("neden", "")
    s = _metin(deger)

    if durum != "okunamadi" and (s == "" or s.lower() in ("null", "none", "-", "yok")):
        return _alan(None, "okunamadi", neden or "Belgede bulunamadı")
    if durum == "okunamadi":
        ipucu = f" (kısmen görülen: {s})" if s and s.lower() not in ("null", "none") else ""
        return _alan(None, "okunamadi", (neden or "Okunamadı") + ipucu)

    if BELIRSIZ_ISARET.search(s):
        if ad in ("kimlik", "mersis"):
            return _alan(None, "okunamadi", "Numara eksik veya kısmen kapalı; belgeden bakıp elle girin")
        return _alan(s, "supheli", "Değer eksik veya kısmen kapalı; belgeden kontrol edin")

    def dusur(yeni_neden):
        return _alan(s, "supheli", yeni_neden)

    if ad == "tur":
        t = s.lower().replace("ç", "c").replace("â", "a")
        esle = {"bono": "bono", "cek": "cek", "adi": "adi", "adi senet": "adi", "senet": "adi"}
        if t in esle:
            return _alan(esle[t], durum, neden)
        return dusur("Senet türü anlaşılamadı (bono/çek/adi olmalı)")

    if ad == "para":
        p = s.upper().replace("₺", "TL").replace("TRY", "TL").replace("EURO", "EUR").replace("€", "EUR")
        p = p.replace("DOLAR", "USD").replace("$", "USD").replace("STERLİN", "GBP").replace("STERLIN", "GBP")
        if p in U.PARA_BIRIMLERI:
            return _alan(p, durum, neden)
        return dusur("Para birimi anlaşılamadı (TL/EUR/USD/GBP)")

    if ad == "tutar":
        f = tutar_normalize(deger)
        if f is None:
            return dusur("Tutar sayı olarak okunamadı")
        return _alan(f, durum, neden)

    if ad in ("vade", "tanzim", "ibraz_tarihi"):
        t = tarih_normalize(s)
        if not t:
            return dusur("Tarih GG/AA/YYYY biçiminde değil veya geçersiz")
        return _alan(t, durum, neden)

    if ad == "tip":
        t = s.lower().replace("ş", "s").replace("ı", "i")
        if t in ("kisi", "gercek", "gercek kisi", "sahis"):
            return _alan("kisi", durum, neden)
        if t in ("kurum", "tuzel", "tuzel kisi", "sirket", "firma"):
            return _alan("kurum", durum, neden)
        return dusur("Kişi mi kurum mu anlaşılamadı")

    if ad == "kimlik":
        rakam = re.sub(r"\s", "", s)
        if not rakam.isdigit():
            return _alan(None, "okunamadi", "Kimlik numarasında rakam dışı / okunamayan karakter var; elle girin")
        if len(rakam) == 11:
            if taraf_tip == "kurum":
                return _alan(rakam, "supheli", "Kurum için 11 haneli numara okundu (VKN 10 hane olmalı)")
            if not tc_gecerli(rakam):
                return dusur("TC kimlik no kontrol basamağı tutmuyor; rakam yanlış okunmuş olabilir")
            return _alan(rakam, durum, neden)
        if len(rakam) == 10:
            if taraf_tip == "kisi":
                return _alan(rakam, "supheli", "Kişi için 10 haneli numara okundu (TC 11 hane olmalı)")
            if not vkn_gecerli(rakam):
                return _alan(rakam, "supheli", "Vergi no kontrol basamağı tutmuyor; kontrol edin")
            return _alan(rakam, durum, neden)
        return _alan(None, "okunamadi", f"Kimlik numarası eksik okundu ({len(rakam)} hane; TC 11, VKN 10 hane olmalı); elle girin")

    if ad == "mersis":
        rakam = re.sub(r"\D", "", s)
        if len(rakam) != 16:
            return dusur("MERSİS 16 haneli olmalı")
        return _alan(rakam, durum, neden)

    if ad == "iban":
        ok, n, neden = iban_gecerli(s)
        if not ok:
            return _alan(n or s, "supheli", "IBAN okunamadı/hatalı: " + neden)
        return _alan(n, durum, neden)

    if ad == "ad":
        if len(s) < 3:
            return dusur("Ad çok kısa, kontrol edin")
        return _alan(s, durum, neden)

    return _alan(s, durum, neden)


def bos_taraf():
    return {k: _alan(None, "okunamadi", "Belgede bulunamadı") for k in TARAF_ALANLARI}


def sonuc_dogrula(ham):
    ham = ham if isinstance(ham, dict) else {}
    senet_h = ham.get("senet") if isinstance(ham.get("senet"), dict) else {}
    senet = {k: dogrula_alan(k, _ham_alan(senet_h.get(k))) for k in SENET_ALANLARI}

    def taraf_isle(th):
        th = th if isinstance(th, dict) else {}
        t = {k: _ham_alan(th.get(k)) for k in TARAF_ALANLARI}
        tip_a = dogrula_alan("tip", t["tip"])
        tip = tip_a["deger"] if tip_a["durum"] != "okunamadi" else None
        kim = re.sub(r"\D", "", _metin(t["kimlik"].get("deger")))
        if tip is None:
            if len(kim) == 11:
                tip_a, tip = _alan("kisi", "supheli", "Kişi/kurum belgede açık değil; TC uzunluğuna göre kişi varsayıldı"), "kisi"
            elif len(kim) == 10:
                tip_a, tip = _alan("kurum", "supheli", "Kişi/kurum belgede açık değil; VKN uzunluğuna göre kurum varsayıldı"), "kurum"
            else:
                ad_s = _metin(t["ad"].get("deger")).upper()
                if re.search(r"(LTD|A\.Ş|ŞTİ|STI|ANONİM|LİMİTED|TİC|SAN\.|KOOP|BANK|ŞİRKET)", ad_s):
                    tip_a, tip = _alan("kurum", "supheli", "Unvandan kurum olduğu anlaşıldı; kontrol edin"), "kurum"
                elif ad_s:
                    tip_a, tip = _alan("kisi", "supheli", "Kişi/kurum belgede açık değil; kontrol edin"), "kisi"
        t["tip"] = tip_a
        for k in TARAF_ALANLARI:
            if k != "tip":
                t[k] = dogrula_alan(k, t[k], tip)
        if tip == "kisi":
            for k in ("vergi_dairesi", "mersis"):
                if t[k]["durum"] == "okunamadi":
                    t[k] = _alan(None, "gerekmez", "")
        # Kurumda vergi no yoksa/okunamadıysa ve MERSİS geçerliyse VKN = MERSİS'in 2.-11. hanesi (sarı, kontrol edin)
        mer0 = re.sub(r"\D", "", _metin(t["mersis"].get("deger")))
        if tip == "kurum" and t["kimlik"]["durum"] == "okunamadi" and len(mer0) == 16 and mer0.startswith("0") and vkn_gecerli(mer0[1:11]):
            t["kimlik"] = _alan(mer0[1:11], "supheli", "Vergi no belgede net okunamadı; MERSİS numarasından alındı. Kontrol edin")
        # MERSİS = 0 + VKN(10) + 5 hane. VKN ile uyuşmuyorsa VKN'yi MERSİS'ten düzelt ama kesin sayma.
        mer = re.sub(r"\D", "", _metin(t["mersis"].get("deger")))
        if tip == "kurum" and len(mer) == 16 and mer.startswith("0"):
            mvkn = mer[1:11]
            kvkn = re.sub(r"\D", "", _metin(t["kimlik"].get("deger")))
            if kvkn != mvkn and vkn_gecerli(mvkn):
                t["kimlik"] = _alan(mvkn, "supheli",
                                    f"Vergi no MERSİS ile uyuşmuyor (okunan: {kvkn or 'yok'}); MERSİS'e göre {mvkn} olmalı. Kontrol edin")
            elif kvkn == mvkn and t["kimlik"]["durum"] == "supheli" and vkn_gecerli(mvkn) and "MERSİS numarasından alındı" not in (t["kimlik"].get("neden") or ""):
                t["kimlik"] = _alan(mvkn, "kesin" if t["mersis"]["durum"] == "kesin" else "supheli",
                                    "MERSİS numarası ile doğrulandı" if t["mersis"]["durum"] == "kesin" else "Kontrol edin")
        return t

    alacakli = taraf_isle(ham.get("alacakli"))
    if True:
        _taraflar = [("Alacaklı", alacakli)]
    if alacakli["iban"]["durum"] == "okunamadi":
        alacakli["iban"] = _alan(None, "okunamadi", "Belgede IBAN yok. İsterseniz girin veya kayıtlı IBAN'lardan seçin; boş bırakılırsa XML'e boş IBAN alanı yazılır")
    borclular_h = ham.get("borclular") if isinstance(ham.get("borclular"), list) else []
    borclular = []
    for b in borclular_h[:10]:
        if not isinstance(b, dict):
            continue
        t = taraf_isle(b)
        rol = b.get("rol")
        if isinstance(rol, dict):
            rol = rol.get("deger")
        t["rol"] = "kefil" if "kefil" in _metin(rol).lower() else "borclu"
        t["iban"] = _alan(None, "gerekmez", "")
        if all(t[k]["durum"] in ("okunamadi", "gerekmez") and not t[k].get("deger") for k in ("ad", "kimlik", "adres")):
            if not any("kısmen" in (t[k].get("neden") or "") for k in ("ad", "kimlik", "adres")):
                continue
        borclular.append(t)
    if not borclular:
        t = bos_taraf()
        t["rol"] = "borclu"
        t["iban"] = _alan(None, "gerekmez", "")
        for k in ("vergi_dairesi", "mersis"):
            t[k] = _alan(None, "gerekmez", "")
        t["tip"] = _alan("kisi", "supheli", "Borçlu okunamadı; elle girin")
        borclular.append(t)

    try:
        if senet["vade"]["deger"] and senet["tanzim"]["deger"] and senet["vade"]["durum"] != "okunamadi" and senet["tanzim"]["durum"] != "okunamadi":
            v = datetime.strptime(senet["vade"]["deger"], "%d/%m/%Y")
            tz = datetime.strptime(senet["tanzim"]["deger"], "%d/%m/%Y")
            if tz > v:
                for k in ("vade", "tanzim"):
                    if senet[k]["durum"] == "kesin":
                        senet[k]["durum"] = "supheli"
                    senet[k]["neden"] = "Tanzim tarihi vade tarihinden sonra görünüyor; kontrol edin"
    except Exception:
        pass
    # Aynı TC/VKN birden fazla tarafta ise (ör. borçlunun vergi nosu alacaklıya yazılmışsa) sarı uyar
    gorulen = {}
    for etiket, t in [("Alacaklı", alacakli)] + [(f"Borçlu {i+1}", b) for i, b in enumerate(borclular)]:
        kim = re.sub(r"\D", "", _metin(t["kimlik"].get("deger")))
        if kim:
            gorulen.setdefault(kim, []).append((etiket, t))
    for kim, lst in gorulen.items():
        if len(lst) > 1:
            adlar = ", ".join(e for e, _ in lst)
            for _, t in lst:
                t["kimlik"]["durum"] = "supheli"
                t["kimlik"]["neden"] = f"Aynı kimlik/vergi no birden fazla tarafta ({adlar}): {kim}. Karışmış olabilir, kontrol edin"
    # Kurumda MERSİS içindeki VKN ile vergi no uyuşmuyorsa MERSİS'i de sarı yap
    for _, t in [("Alacaklı", alacakli)] + [(f"Borçlu {i+1}", b) for i, b in enumerate(borclular)]:
        mer = re.sub(r"\D", "", _metin(t["mersis"].get("deger")))
        kim = re.sub(r"\D", "", _metin(t["kimlik"].get("deger")))
        if len(mer) == 16 and mer.startswith("0") and len(kim) == 10 and mer[1:11] != kim and t["mersis"]["durum"] != "gerekmez":
            t["mersis"]["durum"] = "supheli"
            t["mersis"]["neden"] = f"MERSİS içindeki vergi no ({mer[1:11]}) vergi no ({kim}) ile uyuşmuyor; kontrol edin"
    return {"senet": senet, "alacakli": alacakli, "borclular": borclular}


# =====================================================================
#  BELGE OKUYUCU
# =====================================================================
ISTEM = """Sen bir Türk icra hukuku belge okuma asistanısın. Ekteki görüntü bir kambiyo senedi (bono/çek) veya adi senet olabilir; birden fazla sayfa olabilir.
Görevin: belgede YAZAN bilgileri aşağıdaki JSON şemasına göre çıkarmak.

ÇOK ÖNEMLİ KURAL:
ASLA TAHMİN YAPMA. En ufak tereddüt, silik/bulanık yazı, okunaksız el yazısı, kesik rakam, yıldızla/karalanarak kapatılmış karakter veya eksik bilgi varsa kesinlikle "durum": "supheli" veya "okunamadi" işaretle ve kısa Türkçe nedenini yaz. Sadece %100 net, tartışmasız okuduğun alanlara "kesin" ver.
- Belgede hiç yazmayan bir bilgiyi başka bilgiden türetme (ör. adres yoksa il/ilçe yazma, TC yoksa uydurma). Böyle alanlar: {"deger": null, "durum": "okunamadi", "neden": "Belgede yazmıyor"}.
- Kısmen görünen değeri tamamlama; görünen kısmı "deger" olarak yaz, durum "supheli" veya "okunamadi" olsun.
- Rakamları tek tek kontrol et (TC 11 hane, tutar, tarihler).
- PTT UETS: tarafın 15 haneli UETS adresi (XXXXX-XXXXX-XXXXX; köşeli parantez içinde, "UETS:" / "PTT UETS:" / "KEP/UETS" yanında olabilir) yazıyorsa "uets" alanına yaz; UETS kodunu "adres" alanına yazma. Yoksa uets için deger null yaz.

TARAF KURALLARI:
- Bono: "alacakli" = lehtar (ödeme yapılacak kişi/kurum; "işbu bono mukabilinde ... ödeyeceğim" kısmındaki isim). "borclular" = bonoyu düzenleyen/imzalayan borçlu(lar) ve varsa kefil(ler) ("kefil", "müteselsil kefil", "aval").
- Çek: "alacakli" = lehtar/hamil (belgede yazılıysa), "borclular" = keşideci ve varsa cirantalar/aval.
- Adi senet: alacaklı = lehtar, borçlu = borçlanan.
- Borçlu ile alacaklıyı karıştırma. İmzaların yanındaki/altındaki isimler genellikle borçlu/kefildir.

JSON ŞEMASI (başka metin yazma, sadece JSON). Her alan {"deger": ..., "durum": "kesin" | "supheli" | "okunamadi", "neden": "..."} biçiminde olmalı:
{
  "sayfa_evrak_sayisi": 1,
  "senetler": [
    {"sayfa": 1, "senet_no": {"deger": null, "durum": "...", "neden": "..."}, "tur": {"deger": "bono", "durum": "...", "neden": "..."}, "tutar": {"deger": null, "durum": "...", "neden": "..."}, "tutar_rakam": {"deger": "rakamla yazan tutar" | null, "durum": "...", "neden": "..."}, "tutar_yazi": {"deger": "yazıyla yazan tutar, aynen" | null, "durum": "...", "neden": "..."}, "para": {"deger": "TL", "durum": "...", "neden": "..."}, "vade": {"deger": "GG/AA/YYYY", "durum": "...", "neden": "..."}, "tanzim": {"deger": "GG/AA/YYYY", "durum": "...", "neden": "..."}, "cek_no": {"deger": null, "durum": "...", "neden": "..."}, "ibraz_tarihi": {"deger": null, "durum": "...", "neden": "..."}}
  ],
  "senet": {
    "tur":        {"deger": "bono" | "cek" | "adi" | null, "durum": "...", "neden": "..."},
    "tutar":      {"deger": "rakam olarak, ör. 25000.00" | null, "durum": "...", "neden": "..."},
    "tutar_rakam":{"deger": "rakamla yazan tutar" | null, "durum": "...", "neden": "..."},
    "tutar_yazi": {"deger": "\"Yukarıda yazılı yalnız ...\" satırındaki yazıyla tutar, aynen" | null, "durum": "...", "neden": "..."},
    "para":       {"deger": "TL" | "EUR" | "USD" | "GBP" | null, "durum": "...", "neden": "..."},
    "vade":       {"deger": "GG/AA/YYYY" | null, "durum": "...", "neden": "..."},
    "tanzim":     {"deger": "GG/AA/YYYY" | null, "durum": "...", "neden": "..."},
    "tanzim_yeri":{"deger": null, "durum": "...", "neden": "..."},
    "cek_no":     {"deger": "Sadece çek ise çek numarası (seri kodu ayrı alana)" | null, "durum": "...", "neden": "..."},
    "seri_kodu":  {"deger": "Sadece çek ise seri kodu (harf kısmı)" | null, "durum": "...", "neden": "..."},
    "banka_adi":  {"deger": "Sadece çek ise muhatap banka adı" | null, "durum": "...", "neden": "..."},
    "banka_sube_adi": {"deger": "Sadece çek ise şube adı" | null, "durum": "...", "neden": "..."},
    "banka_sube_kod": {"deger": "Sadece çek ise şube kodu" | null, "durum": "...", "neden": "..."},
    "hesap_no":   {"deger": "Sadece çek ise hesap/koçan no" | null, "durum": "...", "neden": "..."},
    "ibraz_tarihi": {"deger": "Sadece çek ise ibraz tarihi GG/AA/YYYY" | null, "durum": "...", "neden": "..."},
    "serh_tarihi": {"deger": "Sadece çek ise karşılıksızdır şerhi tarihi GG/AA/YYYY; yoksa ibraz tarihi" | null, "durum": "...", "neden": "..."},
    "serh_turu": {"deger": "karsiliksiz | hesap_kapali | imza_farkli | diger | null. Arka yüz şerhi: karşılığı yoktur/karşılıksızdır, hesap kapalı, imza uyuşmazlığı/farklı" | null, "durum": "...", "neden": "..."},
    "kismi_odenen": {"deger": "Sadece çek ise bankanın ödediği kısmi tutar" | null, "durum": "...", "neden": "..."},
    "odeme_yeri": {"deger": "Sadece çek ise ödeme yeri" | null, "durum": "...", "neden": "..."}
  },
  "alacakli": {
    "tip": {"deger": "kisi" | "kurum" | null, "durum": "...", "neden": "..."}, "ad": {"deger": null, "durum": "...", "neden": "..."},
    "kimlik": {"deger": "TC veya VKN, sadece rakam", "durum": "...", "neden": "..."},
    "adres": {"deger": null, "durum": "...", "neden": "..."}, "vergi_dairesi": {"deger": null, "durum": "...", "neden": "..."},
    "mersis": {"deger": null, "durum": "...", "neden": "..."}, "il": {"deger": null, "durum": "...", "neden": "..."}, "ilce": {"deger": null, "durum": "...", "neden": "..."},
    "iban": {"deger": "TR ile başlayan IBAN, belgede yazıyorsa", "durum": "...", "neden": "..."},
    "uets": {"deger": "PTT UETS adresi XXXXX-XXXXX-XXXXX, belgede yazıyorsa", "durum": "...", "neden": "..."}
  },
  "borclular": [
    {"rol": "borclu" | "kefil", "tip": {"deger": null, "durum": "...", "neden": "..."}, "ad": {"deger": null, "durum": "...", "neden": "..."},
     "kimlik": {"deger": null, "durum": "...", "neden": "..."}, "adres": {"deger": null, "durum": "...", "neden": "..."},
     "vergi_dairesi": {"deger": null, "durum": "...", "neden": "..."}, "mersis": {"deger": null, "durum": "...", "neden": "..."},
     "il": {"deger": null, "durum": "...", "neden": "..."}, "ilce": {"deger": null, "durum": "...", "neden": "..."},
     "uets": {"deger": "PTT UETS adresi XXXXX-XXXXX-XXXXX, belgede yazıyorsa", "durum": "...", "neden": "..."}}
  ]
}
Vade "görüldüğünde" gibi bir ibare ise vade için durum "supheli" yaz ve nedenini belirt.
""" + CE.COKLU_EVRAK_KURALI




def _v123_senet_dogrula(it):
    it = it if isinstance(it, dict) else {}
    if isinstance(it.get("senet"), dict) and "vade" not in it and "tutar" not in it:
        it = it["senet"]
    d = {k: dogrula_alan(k, _ham_alan(it.get(k))) for k in SENET_ALANLARI}
    if "senet_no" in it:
        d["senet_no"] = _ham_alan(it.get("senet_no"))
    sf = CE.sayfa_no(it)
    if sf:
        d["sayfa"] = sf
    # v1.24.0: TTK m. 676 — yazıyla tutar rakamdan farklıysa YAZI esas alınır (deterministik)
    for _k in ("tutar_yazi", "tutar_rakam"):
        if _k in it:
            d[_k] = it[_k]
        elif isinstance(it.get("senet"), dict) and _k in it["senet"]:
            d[_k] = it["senet"][_k]
    try:
        CE.ttk676_uygula(d)
    except Exception as _e:
        log.warning("TTK m. 676 kontrolü başarısız: %s", _e)
    return d


def _v123_coklu_guvence(gorseller, ham, metin=""):
    """İlk okuma sayfa başına 2'den az evrak bulduysa sayfayı bantlara bölüp TEK ek Gemini çağrısıyla doğrular."""
    bilgi = {"bant_kontrolu": False}
    ilk = [_v123_senet_dogrula(x) for x in CE.ham_liste(ham)]
    if not ilk and isinstance(ham, dict) and isinstance(ham.get("senet"), dict):
        ilk = [_v123_senet_dogrula(ham["senet"])]
    ilk = [x for x in ilk if not CE.hayalet(x)] or ilk
    n = len(gorseller or [])
    if n == 0:
        return ilk, bilgi
    kontrol = CE.kontrol_sayfalari(ilk, n)
    if not kontrol:
        return ilk, bilgi
    gorsel_bant, aciklama = [], []
    for i in kontrol[:12]:
        if metin and i - 1 in (getattr(gorseller, "metinli_indeksler", set()) or set()):
            continue
        try:
            bl = CE.bantlar(gorseller[i - 1])
        except Exception as e:
            log.warning("Bant bölme başarısız: %s", e)
            continue
        for et, b in bl:
            gorsel_bant.append(b)
            aciklama.append("Görsel %d: %d. sayfanın %s" % (len(gorsel_bant), i, et))
    if not gorsel_bant and not (metin and getattr(gorseller, "metinli_indeksler", None)):
        return ilk, bilgi
    istem = CE.BANT_ISTEMI + chr(10) + "Görsel sırası:" + chr(10) + chr(10).join(aciklama)
    metinli = getattr(gorseller, "metinli_indeksler", set()) or set()
    if metin and metinli:
        ham2, model2 = BelgeOkuyucu.gemini_oku(gorsel_bant, metin, istem)
    else:
        ham2, model2 = BelgeOkuyucu.gemini_oku(gorsel_bant, "", istem)
    bilgi["bant_kontrolu"] = True
    if not isinstance(ham2, dict):
        bilgi["bant_hata"] = str(model2)
        return ilk, bilgi
    ek = [_v123_senet_dogrula(x) for x in CE.ham_liste(ham2)]
    if not ek and isinstance(ham2.get("senet"), dict):
        ek = [_v123_senet_dogrula(ham2["senet"])]
    if len(kontrol) == 1:
        for x in ek:
            x["sayfa"] = kontrol[0]
    bilgi["bant_bulunan"] = len([x for x in ek if not CE.hayalet(x)])
    return ilk + ek, bilgi


class BelgeOkuyucu:
    @staticmethod
    def sayfalari_hazirla(veri: bytes, dosya_adi: str):
        uz = Path(dosya_adi or "").suffix.lower()
        if uz == ".udf":
            r_udf = V129.udf_metin_cikar(veri)
            if not r_udf.get("ok"):
                raise ValueError(r_udf.get("hata") or "UDF okunamadı.")
            return {"onizleme": [], "gorseller": [], "metin": r_udf["metin"], "toplam_sayfa": 1}
        if uz not in IZINLI_UZANTI:
            raise ValueError("Desteklenmeyen dosya türü. PDF, JPG, PNG veya WEBP yükleyin.")
        tip = "pdf" if uz == ".pdf" else uz.lstrip(".")
        if tip == "jpg":
            tip = "jpeg"
        try:
            doc = fitz.open(stream=veri, filetype=tip)
        except Exception:
            raise ValueError("Dosya açılamadı; bozuk olabilir.")
        if doc.needs_pass:
            raise ValueError("PDF şifreli; şifresini kaldırıp tekrar yükleyin.")
        toplam = doc.page_count
        if toplam == 0:
            raise ValueError("Belgede sayfa yok.")
        import uyap_v130 as _V130
        onizleme, gorseller, metinler = [], _V130.GorselListesi(), []
        for i in range(min(toplam, MAX_SAYFA)):
            sayfa = doc.load_page(i)
            try:
                metinler.append(sayfa.get_text("text") or "")
            except Exception:
                metinler.append("")
            if tip == "pdf" and _V130.sayfa_metinli(metinler[-1]):
                gorseller.metinli_indeksler.add(i)
            gorseller.append(sayfa.get_pixmap(dpi=200, alpha=False).tobytes("png"))
            onizleme.append("data:image/png;base64," + base64.b64encode(
                sayfa.get_pixmap(dpi=130, alpha=False).tobytes("png")).decode("ascii"))
        doc.close()
        return {"onizleme": onizleme, "gorseller": gorseller, "metin": "\n".join(metinler), "toplam_sayfa": toplam}

    @staticmethod
    def gemini_oku(gorseller, metin, istem=None):
        anahtar = _gemini_anahtari()
        if not anahtar:
            return None, "Gemini anahtarı bulunamadı"
        import uyap_v130 as _V130
        parcalar = [{"text": istem or ISTEM}]
        harita = {}
        maskeli = bool(metin and len(metin.strip()) > 30)
        giden = gorseller
        if maskeli:
            mt, harita = _V130.maskele(metin)
            parcalar[0] = {"text": (istem or ISTEM) + "\n\n" + _V130.ISTEM}
            giden = _V130.gonderilecek_gorseller(gorseller)
            uzunluk = 24000 if not any(True for _ in giden) else 6000
            parcalar.append({"text": "Belgeden çıkarılan metin (maskeli; belirteçleri aynen koru):\n" + mt[:uzunluk]})
        for g in giden:
            parcalar.append({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(g).decode("ascii")}})
        govde = {"contents": [{"role": "user", "parts": parcalar}],
                 "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
        son_hata = ""
        for model in GEMINI_MODELLER:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            for _ in range(2):
                try:
                    r = requests.post(url, json=govde, headers={"x-goog-api-key": anahtar}, timeout=90)
                except requests.RequestException as e:
                    son_hata = f"bağlantı hatası: {type(e).__name__}"
                    time.sleep(1.5)
                    continue
                if r.status_code == 200:
                    try:
                        j = r.json()
                        txt = "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"]).strip()
                        cit = chr(96) * 3
                        if txt.startswith(cit):
                            txt = txt[3:]
                            txt = re.sub(r"^json\s*", "", txt)
                        if txt.endswith(cit):
                            txt = txt[:-3]
                        cozulmus = json.loads(txt.strip())
                        if maskeli:
                            cozulmus, eksik = _V130.coz(cozulmus, harita)
                            if eksik and isinstance(cozulmus, dict):
                                cozulmus["_maske_cozulmeyen"] = eksik
                        return cozulmus, model
                    except Exception:
                        son_hata = f"{model}: yanıt çözümlenemedi"
                        break
                if r.status_code in (429, 500, 503):
                    son_hata = f"{model}: HTTP {r.status_code}, kota veya yoğunluk"
                    time.sleep(2)
                    continue
                son_hata = f"{model}: HTTP {r.status_code}"
                break
        log.warning("Gemini okuma başarısız: %s", son_hata)
        return None, son_hata or "Gemini yanıt vermedi"

    @staticmethod
    def metin_yedek(metin):
        """Gemini yoksa PDF gömülü metninden basit okuma; bulunan her şey 'supheli'."""
        ham = {"senet": {}, "alacakli": {}, "borclular": []}
        t = metin or ""
        if len(t.strip()) < 20:
            return ham
        up = t.upper()

        def S(v):
            return _alan(v, "supheli", "PDF metin katmanından okundu; kontrol edin")

        if re.search(r"\bBONO\b", up):
            ham["senet"]["tur"] = S("bono")
        elif re.search(r"\bÇEK\b", up):
            ham["senet"]["tur"] = S("cek")
        m = list(re.finditer(r"#\s*([\d.,]+)\s*#", t)) or list(re.finditer(
            r"([\d]{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+(?:,\d{2}))\s*(TL|TRY|EUR|USD|GBP|EURO|DOLAR)", t, re.I))
        if len(m) == 1:
            ham["senet"]["tutar"] = S(m[0].group(1))
        elif len(m) > 1:
            ham["senet"]["tutar"] = _alan(None, "okunamadi", "Birden fazla tutar bulundu; elle girin")
        for p, kod in ((r"\bTL\b|TÜRK LİRASI|₺", "TL"), (r"\bEUR\b|EURO", "EUR"), (r"\bUSD\b|DOLAR", "USD"), (r"\bGBP\b|STERL", "GBP")):
            if re.search(p, up):
                ham["senet"]["para"] = S(kod)
                break
        for alan, etiket in (("vade", r"VADE(?:\s*TARİHİ)?"), ("tanzim", r"TANZ[İI]M(?:\s*TARİHİ)?")):
            mm = list(re.finditer(etiket + r"\s*[:\-]?\s*(\d{1,2}[./\-]\d{1,2}[./\-]\d{4})", t, re.I))
            if len(mm) == 1:
                ham["senet"][alan] = S(mm[0].group(1))
        mm = list(re.finditer(r"TANZ[İI]M\s*YER[İI]\s*[:\-]?\s*([^\n\d]{2,30})", t, re.I))
        if len(mm) == 1:
            ham["senet"]["tanzim_yeri"] = S(mm[0].group(1).strip())

        def taraf_metin(etiketler):
            out = {}
            for alan, desen in etiketler.items():
                bb = list(re.finditer(desen, t, re.I))
                if len(bb) == 1:
                    out[alan] = S(bb[0].group(1).strip())
            return out

        ham["alacakli"] = taraf_metin({
            "ad": r"(?:Lehtar\s*\(Alacakl[ıi]\)|Alacakl[ıi]|Lehtar)\s*[:\-]\s*([^\n]{3,80})",
            "kimlik": r"(?:Lehtar|Alacakl[ıi])\s*(?:TC\s*Kimlik\s*No|TC|VKN|Vergi\s*No)\s*[:\-]?\s*([0-9*xX ]{5,20})",
            "adres": r"(?:Lehtar|Alacakl[ıi])\s*Adres[i]?\s*[:\-]\s*([^\n]{5,160})",
            "uets": r"(?:Lehtar|Alacakl[ıi])[^\n]{0,40}?UETS[^\n]{0,20}?(\d{5}-\d{5}-\d{5})",
        })
        b = taraf_metin({
            "ad": r"(?:Ödeyecek\s*\(Borçlu\)|Borçlu|Keşideci)\s*[:\-]\s*([^\n]{3,80})",
            "kimlik": r"(?:Borçlu|Keşideci)\s*(?:TC\s*Kimlik\s*No|TC|VKN|Vergi\s*No)\s*[:\-]?\s*([0-9*xX ]{5,20})",
            "adres": r"(?:Borçlu|Keşideci)\s*Adres[i]?\s*[:\-]\s*([^\n]{5,160})",
            "uets": r"(?:Borçlu|Keşideci)[^\n]{0,40}?UETS[^\n]{0,20}?(\d{5}-\d{5}-\d{5})",
        })
        if b:
            b["rol"] = "borclu"
            ham["borclular"] = [b]
        return ham

    @classmethod
    def oku(cls, veri: bytes, dosya_adi: str):
        h = cls.sayfalari_hazirla(veri, dosya_adi)
        import uyap_v137 as _C137
        _yerel137 = _C137.cek_metin_cikar(h.get("metin") or "")
        _tam137 = bool(_yerel137 and h.get("toplam_sayfa", 1) == 1 and _C137.yerel_tam(_yerel137, cls.metin_yedek(h["metin"]), h["metin"]))
        if _yapay_zekasiz_mi():
            ham, model = None, "Yapay Zekâsız Mod açık"
        elif _tam137:
            ham, model = None, "yerel okuma tamamlandı"
        else:
            ham, model = cls.gemini_oku(h["gorseller"], h["metin"])
        mesaj = ""
        if ham is not None:
            sonuc = uets_sonuc_ayikla(sonuc_dogrula(ham), ham)
            kaynak = "gemini"
        else:
            _yedek = cls.metin_yedek(h["metin"])
            sonuc = uets_sonuc_ayikla(sonuc_dogrula(_yedek), _yedek)
            kaynak = "metin" if len(h["metin"].strip()) >= 20 else "yok"
            if kaynak == "metin" and (_tam137 or _yapay_zekasiz_mi()):
                mesaj = "Belge cihazınızda yerel olarak okundu. Okunamayan alanları elle girebilirsiniz; sarı alanları kontrol edin."
            elif kaynak == "metin":
                mesaj = (f"Görsel okuma yapılamadı ({model}). Yalnızca PDF'in metin katmanı okundu; "
                         "bulunan alanlar kontrol için SARI işaretlendi, diğerlerini elle girin.")
            else:
                mesaj = (f"Görsel okuma yapılamadı ({model}) ve belgede okunabilir metin yok. "
                         "Tüm alanları soldaki önizlemeye bakarak elle girin.")
        try:
            _liste, _bilgi = _v123_coklu_guvence(h["gorseller"], ham if ham is not None else {}, h.get("metin") or "")
            _liste = CE.tekillestir(_liste)
            _liste.sort(key=CE.sira)
            if _liste:
                sonuc["senetler"] = _liste
                _ilk = dict(_liste[0])
                _eski = sonuc.get("senet") if isinstance(sonuc.get("senet"), dict) else {}
                for _k in SENET_ALANLARI:
                    _dv = _ilk.get(_k)
                    _dv = _dv.get("deger") if isinstance(_dv, dict) else _dv
                    _ev = _eski.get(_k)
                    _ev = _ev.get("deger") if isinstance(_ev, dict) else _ev
                    if (_dv is None or str(_dv).strip() == "") and _ev not in (None, ""):
                        _ilk[_k] = _eski[_k]
                sonuc["senet"] = _ilk
            # v1.24.0: ilk okumadaki yazıyla tutar bilgisi çoklu listede yoksa oradan tamamla
            try:
                _hs = ham.get("senet") if isinstance(ham, dict) and isinstance(ham.get("senet"), dict) else {}
                if not CE._duz(_ilk.get("tutar_yazi")) and CE._duz(_hs.get("tutar_yazi")) and len(_liste) == 1:
                    _ilk["tutar_yazi"] = _hs.get("tutar_yazi")
                    if _hs.get("tutar_rakam"):
                        _ilk["tutar_rakam"] = _hs.get("tutar_rakam")
                    CE.ttk676_uygula(_ilk)
            except Exception as _e:
                log.warning("TTK m. 676 ilk senet kontrolü başarısız: %s", _e)
            sonuc["evrak_sayisi"] = len(_liste)
            _t0 = (sonuc.get("senet") or {}).get("tur")
            _t0 = _t0.get("deger") if isinstance(_t0, dict) else _t0
            sonuc["coklu_evrak_rozet"] = CE.rozet(len(_liste), len(h["gorseller"] or []), str(_t0 or ""))
            sonuc["bant_kontrolu"] = bool(_bilgi.get("bant_kontrolu"))
        except Exception as _e:
            log.warning("Çoklu evrak kontrolü başarısız: %s", _e)
        if isinstance(ham, dict) and ham.get("_maske_cozulmeyen"):
            sonuc["maske_cozulmeyen"] = list(ham["_maske_cozulmeyen"])
            mesaj = (mesaj + " " if mesaj else "") + "Okunamadı / Doğrula: bazı maskeli alanlar geri yerleştirilemedi."
        sonuc.update({"ok": True, "kaynak": kaynak, "model": model if kaynak == "gemini" else "",
                      "mesaj": mesaj, "onizleme": h["onizleme"], "toplam_sayfa": h["toplam_sayfa"],
                      "dosya_adi": dosya_adi})
        try:
            import uyap_v137 as _V137
            sonuc = _V137.sonuc_zenginlestir(sonuc, h.get("metin") or "")
        except Exception as _e:
            log.warning("v1.37 çek alanları tamamlanamadı: %s", _e)
        return sonuc


# =====================================================================
#  FAİZ / KUR / XML
# =====================================================================
_IL_PLAKA = {
    "ADANA": 1, "ADIYAMAN": 2, "AFYONKARAHİSAR": 3, "AFYON": 3, "AĞRI": 4, "AMASYA": 5, "ANKARA": 6,
    "ANTALYA": 7, "ARTVİN": 8, "AYDIN": 9, "BALIKESİR": 10, "BİLECİK": 11, "BİNGÖL": 12, "BİTLİS": 13,
    "BOLU": 14, "BURDUR": 15, "BURSA": 16, "ÇANAKKALE": 17, "ÇANKIRI": 18, "ÇORUM": 19, "DENİZLİ": 20,
    "DİYARBAKIR": 21, "EDİRNE": 22, "ELAZIĞ": 23, "ERZİNCAN": 24, "ERZURUM": 25, "ESKİŞEHİR": 26,
    "GAZİANTEP": 27, "GİRESUN": 28, "GÜMÜŞHANE": 29, "HAKKARİ": 30, "HATAY": 31, "ISPARTA": 32,
    "MERSİN": 33, "İÇEL": 33, "İSTANBUL": 34, "İZMİR": 35, "KARS": 36, "KASTAMONU": 37, "KAYSERİ": 38,
    "KIRKLARELİ": 39, "KIRŞEHİR": 40, "KOCAELİ": 41, "KONYA": 42, "KÜTAHYA": 43, "MALATYA": 44,
    "MANİSA": 45, "KAHRAMANMARAŞ": 46, "MARDİN": 47, "MUĞLA": 48, "MUŞ": 49, "NEVŞEHİR": 50,
    "NİĞDE": 51, "ORDU": 52, "RİZE": 53, "SAKARYA": 54, "SAMSUN": 55, "SİİRT": 56, "SİNOP": 57,
    "SİVAS": 58, "TEKİRDAĞ": 59, "TOKAT": 60, "TRABZON": 61, "TUNCELİ": 62, "ŞANLIURFA": 63,
    "UŞAK": 64, "VAN": 65, "YOZGAT": 66, "ZONGULDAK": 67, "AKSARAY": 68, "BAYBURT": 69, "KARAMAN": 70,
    "KIRIKKALE": 71, "BATMAN": 72, "ŞIRNAK": 73, "BARTIN": 74, "ARDAHAN": 75, "IĞDIR": 76,
    "YALOVA": 77, "KARABÜK": 78, "KİLİS": 79, "OSMANİYE": 80, "DÜZCE": 81,
}


def _buyuk(s):
    return (s or "").strip().replace("i", "İ").replace("ı", "I").upper()


def il_kodu_bul(il):
    return _IL_PLAKA.get(_buyuk(il))


def faiz_bilgisi():
    try:
        o = U.FaizSecici.oranlari_hesapla()
        return {"ticari": o["ticari"], "kanuni": o["kanuni"], "kaynak": o["tablo_kaynak"],
                "ticari_dayanak": o["ticari_dayanak"], "kanuni_dayanak": o["kanuni_dayanak"]}
    except Exception as e:
        log.warning("Faiz bilgisi alınamadı: %s", e)
        return {"ticari": None, "kanuni": None, "kaynak": "alınamadı"}


def _gunluk_kurlar():
    """Sayfa her açıldığında bugünün EUR/USD kurunu canlı kontrol eder (60 sn kısa bellek; çevrimdışıysa önbellek)."""
    try:
        return U.TCMB_API.gunluk_kurlari_kontrol()
    except Exception as e:
        log.warning("Günlük döviz kurları alınamadı: %s", e)
        return {}


def kur_bilgisi(para, takip=None):
    if para == "TL" or para not in U.PARA_BIRIMLERI:
        return {"kur": None}
    d = U.TCMB_API.doviz_kuru_cek(para, takip)
    if not d:
        return {"kur": None, "hata": "TCMB kuru alınamadı; elle girin"}
    return {"kur": d.kur, "tarih": d.tarih}


def _sayi(v, ad, zorunlu=True, sifir_olur=False):
    if v is None or str(v).strip() == "":
        if zorunlu:
            raise ValueError(f"{ad} boş")
        return 0.0
    s = re.sub(r"\s+", "", str(v))
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    elif "." in s:
        p = s.split(".")
        if len(p) > 2 or (len(p) == 2 and len(p[1]) == 3 and ad in ("Tutar", "Komisyon", "Kısmi ödeme")):
            s = s.replace(".", "")
    try:
        f = float(s)
    except ValueError:
        raise ValueError(f"{ad} sayı değil")
    if f < 0 or (f == 0 and not sifir_olur):
        raise ValueError(f"{ad} pozitif olmalı")
    return f



def _uets_alan_ayikla(t, ham_t):
    """v1.18.0: tarafın UETS kodunu (Gemini 'uets' alanı veya adres içindeki kod) 'uets' alanına alır,
    fiziksel adresten UETS parçasını çıkarır. Tahmin yapmaz."""
    if not isinstance(t, dict):
        return t
    def dg(x):
        return x.get("deger") if isinstance(x, dict) else x
    ham_t = ham_t if isinstance(ham_t, dict) else {}
    adr = t.get("adres")
    adr_s = _metin(dg(adr))
    kod = U.uets_kod_bul(dg(t.get("uets")), dg(ham_t.get("uets")), dg(ham_t.get("uets_adresi")), adr_s)
    fiz, _k = U.uets_adresten_ayir(adr_s, "")
    if isinstance(adr, dict) and fiz != adr_s.strip():
        adr["deger"] = fiz or None
    t["uets"] = _alan(kod or None, "kesin" if kod else "gerekmez", "")
    return t


def uets_sonuc_ayikla(sonuc, ham=None):
    if not isinstance(sonuc, dict):
        return sonuc
    ham = ham if isinstance(ham, dict) else {}
    if isinstance(sonuc.get("alacakli"), dict):
        _uets_alan_ayikla(sonuc["alacakli"], ham.get("alacakli"))
    bl = sonuc.get("borclular") if isinstance(sonuc.get("borclular"), list) else []
    hb = ham.get("borclular") if isinstance(ham.get("borclular"), list) else []
    for i, b in enumerate(bl):
        _uets_alan_ayikla(b, hb[i] if i < len(hb) else {})
    return sonuc


def _taraf_yap(d, etiket):
    ad = _metin(d.get("ad"))
    if not ad:
        raise ValueError(f"{etiket} adı boş")
    tip = d.get("tip") if d.get("tip") in ("kisi", "kurum") else "kisi"
    il, ilce = _buyuk(d.get("il")), _buyuk(d.get("ilce"))
    kod = il_kodu_bul(il)
    ilce_kodu = "3" if (il == "ANTALYA" and ilce == "ALANYA") else ""
    return U.Taraf(
        tip=tip, ad=ad, kimlik=re.sub(r"\s", "", _metin(d.get("kimlik"))), adres=_metin(d.get("adres")),
        il=il, ilce=ilce, il_kodu=str(kod) if kod else "", ilce_kodu=ilce_kodu,
        vergi_dairesi=_buyuk(d.get("vergi_dairesi")), mersis=re.sub(r"\s", "", _metin(d.get("mersis"))),
        borclu_rolu=_metin(d.get("rol")).lower(),
        uets=U.uets_kod_bul(d.get("uets"), d.get("adres")),
    )


# =====================================================================
#  IBAN (alacaklı) - UYAP takip açılışında alacaklı IBAN bilgisini arar
# =====================================================================
IBAN_KAYIT = BASE / "logs" / "kayitli_ibanlar.json"


def iban_normalize(v):
    s = re.sub(r"[\s\-\.]", "", str(v or "")).upper()
    if re.fullmatch(r"\d{24}", s):
        s = "TR" + s
    return s


def iban_gecerli(v):
    """TR + 24 rakam (26 karakter) ve ISO 13616 MOD-97 kontrolü. (gecerli, normalize, neden)"""
    s = iban_normalize(v)
    if not s:
        return False, "", "IBAN boş"
    if not s.startswith("TR"):
        return False, s, "IBAN 'TR' ile başlamalı"
    if len(s) != 26:
        return False, s, f"IBAN 26 karakter olmalı (TR + 24 rakam); şu an {len(s)} karakter"
    if not s[2:].isdigit():
        return False, s, "TR'den sonra yalnızca rakam olmalı"
    yeniden = s[4:] + s[:4]
    sayi = "".join(str(int(c, 36)) for c in yeniden)
    if int(sayi) % 97 != 1:
        return False, s, "IBAN kontrol basamakları tutmuyor; numarayı kontrol edin"
    return True, s, ""


def kayitli_ibanlar():
    try:
        if IBAN_KAYIT.exists():
            veri = json.loads(IBAN_KAYIT.read_text(encoding="utf-8"))
            return [x for x in veri if isinstance(x, dict) and x.get("iban")]
    except Exception:
        pass
    return []


def kayitli_iban_ekle(ad, iban):
    ok, s, neden = iban_gecerli(iban)
    if not ok:
        raise ValueError("Kaydedilemedi: " + neden)
    ad = (ad or "").strip() or s
    liste = [x for x in kayitli_ibanlar() if x.get("iban") != s]
    liste.append({"ad": ad, "iban": s})
    IBAN_KAYIT.parent.mkdir(exist_ok=True)
    IBAN_KAYIT.write_text(json.dumps(liste, ensure_ascii=False, indent=2), encoding="utf-8")
    return liste


def kayitli_iban_sil(iban):
    s = iban_normalize(iban)
    liste = [x for x in kayitli_ibanlar() if x.get("iban") != s]
    IBAN_KAYIT.parent.mkdir(exist_ok=True)
    IBAN_KAYIT.write_text(json.dumps(liste, ensure_ascii=False, indent=2), encoding="utf-8")
    return liste


def takip_talebi_pdf_uret(govde_html: str, css: str = "") -> bytes:
    """v1.18.0: Takip Talebi şablon önizlemesini gerçek PDF dosyasına dönüştürür (PyMuPDF Story, Türkçe karakter destekli yazı tipi)."""
    import io
    import fitz
    font_css = ""
    archive = None
    adaylar = [
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf"),
        ("/usr/share/fonts/dejavu", "DejaVuSans.ttf"),
        (os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"), "arial.ttf"),
        ("/System/Library/Fonts/Supplemental", "Arial.ttf"),
    ]
    for klasor, dosya in adaylar:
        try:
            if os.path.isfile(os.path.join(klasor, dosya)):
                archive = fitz.Archive(klasor)
                font_css = "@font-face{font-family:ttfont;src:url(" + dosya + ");} *{font-family:ttfont !important;}"
                break
        except Exception:
            pass
    html = "<html><head><meta charset='utf-8'></head><body>" + (govde_html or "") + "</body></html>"
    story = fitz.Story(html=html, user_css=font_css + (css or ""), archive=archive)
    buf = io.BytesIO()
    writer = fitz.DocumentWriter(buf)
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (45, 45, -45, -45)
    more = 1
    sayfa = 0
    while more and sayfa < 50:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
        sayfa += 1
    writer.close()
    return buf.getvalue()


def _alacakli_vekil_coz(form, varsayilan="4"):
    """Alacaklı vekili: kayıtlı vekil, elle girilen kendi vekili veya Vekilsiz / Asil Takip."""
    vs = str(form.get("vekil_secim") or varsayilan)
    vd = form.get("vekil_diger") or {}
    if not isinstance(vd, dict):
        vd = {}
    ad = _metin(vd.get("adsoyad"))
    if vs == "yok":
        return "yok"
    if vs in U.VEKILLER:
        return vs
    if ad:
        return "4"
    # Seçim belirtilmemiş veya artık bulunmayan kayıtlı vekil seçilmişse kayıtlı vekili kullan.
    if vs != "4" and U.VEKILLER:
        return next(iter(U.VEKILLER))
    return "yok"


def _vekil_yok():
    return U.Vekil(ad="", soyad="", tc="", buro="", adres="", il="", ilce="", il_kodu="", ilce_kodu="")


def xml_uret(form):
    uyarilar = []
    vs = _alacakli_vekil_coz(form, "2")
    if vs in U.VEKILLER:
        vekil = U.Vekil(**U.VEKILLER[vs])
    elif vs == "4":
        v = form.get("vekil_diger") or {}
        adsoyad = _metin(v.get("adsoyad"))
        if not adsoyad:
            raise ValueError("Alacaklı Vekili adı soyadı boş — Ayarlar'dan kendi vekil bilginizi ekleyin veya Vekilsiz devam edin")
        p = adsoyad.split()
        vekil = U.Vekil(ad=_buyuk(p[0]), soyad=_buyuk(" ".join(p[1:])), tc=re.sub(r"\D", "", _metin(v.get("tc"))),
                        buro=_buyuk(v.get("buro") or adsoyad), adres=_metin(v.get("adres")),
                        il=_buyuk(v.get("il") or "ANTALYA"), ilce=_buyuk(v.get("ilce") or "ALANYA"))
        if not (vekil.il == "ANTALYA" and vekil.ilce == "ALANYA"):
            kod = il_kodu_bul(vekil.il)
            vekil.il_kodu, vekil.ilce_kodu = (str(kod) if kod else ""), ""
    else:
        vekil = _vekil_yok()
        if str(form.get("vekil_secim") or "") != "yok":
            uyarilar.append("Alacaklı Vekili adı soyadı boş — Ayarlar'dan kendi vekil bilginizi ekleyin veya Vekilsiz devam edin. Bu XML Vekilsiz / Asil Takip olarak oluşturuldu.")

    s = form.get("senet") or {}
    tur = s.get("tur")
    if tur not in ("bono", "cek", "adi"):
        raise ValueError("Senet türü seçilmedi")
    para = (s.get("para") or "").upper()
    if para not in U.PARA_BIRIMLERI:
        raise ValueError("Para birimi seçilmedi")
    takip = tarih_normalize(_metin(form.get("takip_tarihi"))) or datetime.now().strftime("%d/%m/%Y")

    ek_senetler = form.get("senetler") or []
    if not isinstance(ek_senetler, list):
        raise ValueError("Ek bono listesi geçersiz")
    girdiler = [s] + [x for x in ek_senetler if isinstance(x, dict)]
    senetler = []
    belge_etiket = "çek" if tur == "cek" else "bono"
    for i, g in enumerate(girdiler):
        etk = "" if len(girdiler) == 1 else f"{i+1}. {belge_etiket}: "
        g_para = (g.get("para") or para).upper()
        if g_para != para:
            raise ValueError(f"{etk}para birimi ({g_para}) takipteki para biriminden ({para}) farklı. Aynı takipteki evrakların para birimi aynı olmalıdır.")
        tutar_i = _sayi(g.get("tutar"), etk + "Tutar")
        odeme_i = _sayi(g.get("odeme_tutari"), etk + "Kısmi ödeme", zorunlu=False, sifir_olur=True)
        if tur == "cek" and g.get("karsiliksiz_kalan") not in (None, ""):
            # Kullanıcı karşılıksız kalan miktarı doğrudan girdiyse ödenen = çek tutarı − karşılıksız kalan
            kalan_girilen = _sayi(g.get("karsiliksiz_kalan"), etk + "Karşılıksız kalan miktar", zorunlu=False, sifir_olur=True)
            if kalan_girilen <= 0:
                raise ValueError(etk + "Karşılıksız kalan miktar sıfırdan büyük olmalıdır")
            if kalan_girilen > tutar_i + 0.004:
                raise ValueError(etk + "Karşılıksız kalan miktar çek tutarından büyük olamaz")
            odeme_i = round(tutar_i - kalan_girilen, 2)
        if odeme_i < 0:
            raise ValueError(etk + "Ödenen tutar negatif olamaz")
        if odeme_i > tutar_i:
            raise ValueError(etk + "Kısmi ödeme tutardan büyük olamaz")
        karsiliksiz_i = round(max(0.0, tutar_i - odeme_i), 2)
        if tur == "cek" and karsiliksiz_i <= 0:
            raise ValueError(etk + "Karşılıksız kalan miktar sıfırdan büyük olmalıdır (ödenen tutar çek tutarından küçük olmalı)")

        if tur == "cek":
            ibraz_i = tarih_normalize(_metin(g.get("ibraz_tarihi") or g.get("vade")))
            tanzim_i = tarih_normalize(_metin(g.get("tanzim")))
            if not ibraz_i:
                raise ValueError(etk + "İbraz (karşılıksız) tarihi geçersiz (GG/AA/YYYY)")
            if not tanzim_i:
                raise ValueError(etk + "Düzenleme (keşide) tarihi geçersiz (GG/AA/YYYY)")
            vade_i = ibraz_i
            # 5941 Geçici m. 3/5 uyarısı (31.12.2028'e kadar ileri tarihli çekte erken ibraz geçersiz)
            try:
                if datetime.strptime(ibraz_i, "%d/%m/%Y") < datetime.strptime(tanzim_i, "%d/%m/%Y"):
                    uyarilar.append(f"{etk}İbraz tarihi ({ibraz_i}), düzenleme tarihinden ({tanzim_i}) önce! 5941 s. Çek K. Geçici m. 3/5 uyarınca 31/12/2028'e kadar düzenleme tarihinden önce ibraz geçersizdir.")
            except ValueError:
                pass
        else:
            vade_i = tarih_normalize(_metin(g.get("vade")))
            tanzim_i = tarih_normalize(_metin(g.get("tanzim")))
            ibraz_i = ""
            if not vade_i:
                raise ValueError(etk + "Vade tarihi geçersiz (GG/AA/YYYY)")
            if not tanzim_i:
                raise ValueError(etk + "Tanzim tarihi geçersiz (GG/AA/YYYY)")

        if g.get("faiz_orani") not in (None, ""):
            faiz_i, faiz_kaynak = _sayi(g.get("faiz_orani"), etk + "Faiz oranı", sifir_olur=True), "Formdan"
        else:
            faiz_i, faiz_kaynak = U.FaizSecici.sec(tur, para)

        if g.get("komisyon_tutari") not in (None, ""):
            komisyon_i = _sayi(g.get("komisyon_tutari"), etk + "Komisyon", zorunlu=False, sifir_olur=True)
        elif g.get("komisyon_var") is False:
            komisyon_i = 0.0
        elif tur == "cek":
            komisyon_i = U.KomisyonHesaplayici.hesapla(karsiliksiz_i)
        elif tur == "bono":
            komisyon_i = U.KomisyonHesaplayici.hesapla(tutar_i)
        else:
            komisyon_i = 0.0

        cek_taz_i = 0.0
        if tur == "cek":
            if g.get("cek_tazminati_tutari") not in (None, ""):
                cek_taz_i = _sayi(g.get("cek_tazminati_tutari"), etk + "Çek tazminatı", zorunlu=False, sifir_olur=True)
            elif g.get("cek_tazminati_var") is False:
                cek_taz_i = 0.0
            else:
                cek_taz_i = U.CekTazminatHesaplayici.hesapla(karsiliksiz_i)

        senetler.append(U.Senet(
            tur=tur, tutar=tutar_i, para=para, vade=vade_i, tanzim=tanzim_i,
            tanzim_yeri=_buyuk(g.get("tanzim_yeri") or s.get("tanzim_yeri")),
            faiz_orani=faiz_i, faiz_kaynagi=faiz_kaynak,
            faiz_sabit=bool(g.get("faiz_elle") or s.get("faiz_elle") or form.get("faiz_elle")),
            komisyon_tutari=komisyon_i, odeme_tutari=odeme_i,
            odeme_turu=(_metin(g.get("odeme_turu")).lower() if tur == "cek" else ""),
            cek_no=_metin(g.get("cek_no")),
            seri_kodu=_metin(g.get("seri_kodu")),
            serh_tarihi=_metin(g.get("serh_tarihi")),
            serh_turu=_metin(g.get("serh_turu")),
            banka_adi=_buyuk(g.get("banka_adi")),
            banka_sube_adi=_buyuk(g.get("banka_sube_adi")),
            banka_sube_kod=_metin(g.get("banka_sube_kod")),
            hesap_no=_metin(g.get("hesap_no")),
            ibraz_tarihi=ibraz_i,
            odeme_yeri=_buyuk(g.get("odeme_yeri") or g.get("tanzim_yeri") or s.get("tanzim_yeri")),
            cek_tazminati_orani=U.VARSAYILAN_CEK_TAZMINATI_ORANI if cek_taz_i > 0 else 0.0,
            cek_tazminati_tutari=cek_taz_i,
            cek_tazminati_ciranta_haric=bool(g.get("cek_tazminati_ciranta_haric", True)),
        ))
        # v1.17.0 Manuel İşlemiş Faiz sekmesi alanları
        _sn = senetler[-1]
        _sn.faiz_bas_elle = bool(g.get("faiz_bas_elle"))
        _sn.faiz_baslangic = tarih_normalize(_metin(g.get("faiz_baslangic"))) or ""
        if _sn.faiz_bas_elle and not _sn.faiz_baslangic:
            uyarilar.append(f"{etk or (belge_etiket.capitalize() + ': ')}Faiz başlangıç tarihi Okunamadı — Manuel İşlemiş Faiz sekmesinden tarih girin (işlemiş faiz hesaplanmadı).")
        _sn.faiz_secim = _metin(g.get("faiz_secim")).lower()
        try:
            _sn.manuel_oran = _sayi(g.get("manuel_oran"), etk + "Manuel sabit oran", zorunlu=False, sifir_olur=True) if g.get("manuel_oran") not in (None, "") else None
        except Exception:
            _sn.manuel_oran = None
        try:
            _sn.manuel_islemis_faiz = _sayi(g.get("manuel_islemis_faiz"), etk + "Manuel işlemiş faiz", zorunlu=False, sifir_olur=True) if g.get("manuel_islemis_faiz") not in (None, "") else None
        except Exception:
            _sn.manuel_islemis_faiz = None
    senet = senetler[0]
    tutar, vade, faiz, komisyon, odeme = senet.tutar, senet.vade, senet.faiz_orani, senet.komisyon_tutari, senet.odeme_tutari

    alacakli = _taraf_yap(form.get("alacakli") or {}, "Alacaklı")
    # IBAN boş olabilir (UYAP'a yüklenmiş örnek XML'de de no="" idi); girildiyse geçerli olmalı.
    iban_ham = (form.get("alacakli") or {}).get("iban")
    if str(iban_ham or "").strip():
        iban_ok, iban_norm, iban_neden = iban_gecerli(iban_ham)
        if not iban_ok:
            raise ValueError("Alacaklı IBAN hatalı: " + iban_neden)
        alacakli.iban = iban_norm
    else:
        alacakli.iban = ""
    bl = form.get("borclular") or []
    if not bl:
        raise ValueError("En az bir borçlu girin")
    borclular = [_taraf_yap(b, f"Borçlu {i+1}") for i, b in enumerate(bl)]

    # TC / VKN / MERSİS kesin kontrol: geçersiz numara UYAP'ta "Girilen TC Kimlik No Değeri Geçersizdir" hatası verir.
    kimlik_hatalari = []
    for etiket, t in [("Alacaklı", alacakli)] + [(f"Borçlu {i+1}", b) for i, b in enumerate(borclular)]:
        k = t.kimlik or ""
        if t.tip == "kisi":
            if not k:
                kimlik_hatalari.append(f"{etiket} ({t.ad}): TC Kimlik No boş")
            elif not re.fullmatch(r"\d+", k):
                kimlik_hatalari.append(f"{etiket} ({t.ad}): TC Kimlik No yalnızca 11 rakamdan oluşmalıdır; yazılan: '{k}'")
            elif not tc_gecerli(k):
                kimlik_hatalari.append(f"{etiket} ({t.ad}): Geçersiz TC Kimlik No ({k}); 11 rakam ve geçerli kontrol hanesi olmalı")
        else:
            if k and not re.fullmatch(r"\d+", k):
                kimlik_hatalari.append(f"{etiket} ({t.ad}): Vergi No yalnızca 10 rakamdan oluşmalıdır; yazılan: '{k}'")
            elif k and not vkn_gecerli(k):
                kimlik_hatalari.append(f"{etiket} ({t.ad}): Geçersiz Vergi No ({k}); 10 rakam ve geçerli kontrol hanesi olmalı")
            elif not k:
                uyarilar.append(f"{etiket} vergi no boş bırakıldı.")
            m = t.mersis or ""
            if m and not re.fullmatch(r"\d{16}", m):
                kimlik_hatalari.append(f"{etiket} ({t.ad}): MERSİS No 16 rakamdan oluşmalıdır; yazılan: '{m}'")
    if vs == "4":
        vtc = re.sub(r"\s", "", _metin((form.get("vekil_diger") or {}).get("tc")))
        if vtc and not tc_gecerli(vtc):
            kimlik_hatalari.append(f"Alacaklı Vekili: Geçersiz TC Kimlik No ({vtc}); 11 rakam ve geçerli kontrol hanesi olmalı")
    if kimlik_hatalari:
        raise ValueError("Kimlik/vergi numarası geçersiz, UYAP 'Girilen TC Kimlik No Değeri Geçersizdir' hatası verir: " + "; ".join(kimlik_hatalari) + ". Lütfen düzeltin.")
        if not t.il_kodu:
            uyarilar.append(f"{etiket} il kodu belirlenemedi (il: {t.il or 'boş'}); XML'de il kodu boş.")
        elif not t.ilce_kodu:
            uyarilar.append(f"{etiket} ilçe kodu yalnızca Alanya için biliniyor; XML'de ilçe kodu boş, UYAP/Sinerji'de kontrol edin.")

    # Kurum kimlik tutarlılığı: UYAP vergi no / MERSİS ile kurumu bulur; uyuşmazsa "Kurum bulunamadı" hatası verir.
    kurum_hatalari = []
    taraflar_k = [("Alacaklı", alacakli)] + [(f"Borçlu {i+1}", b) for i, b in enumerate(borclular)]
    for etiket, t in taraflar_k:
        if t.tip == "kurum" and t.mersis and len(t.mersis) == 16 and t.mersis.startswith("0") and t.kimlik and t.mersis[1:11] != t.kimlik:
            kurum_hatalari.append(f"{etiket} ({t.ad}): vergi no {t.kimlik}, MERSİS {t.mersis} içindeki vergi no {t.mersis[1:11]} ile uyuşmuyor")
    kimlik_sahibi = {}
    for etiket, t in taraflar_k:
        if t.kimlik:
            if t.kimlik in kimlik_sahibi:
                kurum_hatalari.append(f"{kimlik_sahibi[t.kimlik]} ile {etiket} aynı kimlik/vergi numarasını taşıyor ({t.kimlik})")
            else:
                kimlik_sahibi[t.kimlik] = etiket
    if kurum_hatalari and not form.get("kimlik_uyusmazligina_ragmen"):
        raise ValueError("Kurum bilgileri tutarsız, UYAP 'Kurum bulunamadı' hatası verebilir: " + "; ".join(kurum_hatalari) + ". Lütfen düzeltin.")

    if tur == "cek":
        ciranta_var = any(b.borclu_rolu == "ciranta" for b in borclular)
        taz_var = any(sn.cek_tazminati_tutari > 0 for sn in senetler)
        if ciranta_var and taz_var:
            uyarilar.append("Yargıtay 12. HD (E. 2022/8302, K. 2023/1095) gereği %10 çek tazminatından yalnızca çeki düzenleyen (keşideci) sorumludur; XML'de çek tazminatı kalemi cirantalara bağlanmadı (yalnızca keşideciye bağlandı).")

    doviz = None
    if para != "TL":
        kur = _sayi(s.get("kur"), "Döviz kuru")
        doviz = U.DovizBilgisi(kur=kur, harca_esas_deger_tl=0)
        toplam_doviz = 0.0
        for sn in senetler:
            if sn.tur == "cek":
                _fb = U.UyapXmlOlusturucu()._manuel_faiz_bas(sn, sn.ibraz_tarihi or sn.vade) or takip
                faiz_bas = datetime.strptime(_fb, "%d/%m/%Y")
                gun = max(0, (datetime.strptime(takip, "%d/%m/%Y") - faiz_bas).days)
                asil_i = round(max(0.0, sn.tutar - sn.odeme_tutari), 2)
                islemis = U.UyapXmlOlusturucu()._donemsel_islemis(sn, asil_i, faiz_bas.strftime("%d/%m/%Y"), takip)
                toplam_doviz += asil_i + sn.cek_tazminati_tutari + sn.komisyon_tutari + islemis
            else:
                _fb0 = ((datetime.strptime(sn.vade, "%d/%m/%Y") + timedelta(days=1)) if tur == "bono" else datetime.strptime(takip, "%d/%m/%Y")).strftime("%d/%m/%Y")
                faiz_bas = datetime.strptime(U.UyapXmlOlusturucu()._manuel_faiz_bas(sn, _fb0) or takip, "%d/%m/%Y")
                gun = max(0, (datetime.strptime(takip, "%d/%m/%Y") - faiz_bas).days)
                islemis = U.UyapXmlOlusturucu()._donemsel_islemis(sn, sn.tutar, faiz_bas.strftime("%d/%m/%Y"), takip)
                toplam_doviz += sn.tutar - sn.odeme_tutari + sn.komisyon_tutari + islemis
        doviz.harca_esas_deger_tl = round(toplam_doviz * kur, 2)

    xml = U.UyapXmlOlusturucu().olustur(vekil, alacakli, borclular, senetler, doviz, takip)
    if form.get("v140_kaydetme"):
        return {"ok": True, "xml": xml, "uyarilar": uyarilar}
    CIKTI.mkdir(exist_ok=True)
    ad = f"UYAP_{tur.upper()}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xml"
    yol = CIKTI / ad
    yol.write_text(xml, encoding="utf-8")
    yedek = BASE / "yedekler" / datetime.now().strftime("%Y") / datetime.now().strftime("%m")
    yedek.mkdir(parents=True, exist_ok=True)
    (yedek / ad).write_text(xml, encoding="utf-8")
    log.info("XML oluşturuldu: %s", yol)
    return {"ok": True, "xml": xml, "dosya_adi": ad, "yol": str(yol), "yedek": str(yedek / ad),
            "uyarilar": uyarilar, "faiz": faiz, "harca_esas": doviz.harca_esas_deger_tl if doviz else None}




# =====================================================================
#  HTTP SUNUCU
# =====================================================================

# =====================================================================
#  VEKALETNAME OKUMA (alacaklının vekaletnamesi)
# =====================================================================
VEKALETNAME_ISTEM = """Sen bir Türk noter vekaletnamesi okuma asistanısın. Ekteki görüntü (ve varsa metin) bir vekaletnamedir.

GÖREV: YALNIZCA VEKİL EDEN (müvekkil) bilgilerini çıkar. Bu kişi/kurum icra takibinde ALACAKLI olacaktır.
KESİN KURALLAR:
- VEKİL (atanan avukat/avukatlar) bilgilerini ASLA alma. Vekilin adı, T.C. kimlik no ve adresini kullanma.
- Noterin, noter çalışanının, tanıkların veya tercümanın bilgilerini alma.
- VEKİL EDEN bir gerçek kişi ise: tip "kisi", ad = adı soyadı, kimlik = 11 haneli T.C. Kimlik No.
- VEKİL EDEN bir şirket/kurum ise (ör. "... LİMİTED ŞİRKETİ adına ..." veya "... yetkilisi"): tip "kurum", ad = şirketin tam unvanı, kimlik = şirketin 10 haneli Vergi Kimlik No, mersis = 16 haneli MERSİS No (varsa). Şirket adına imza atan temsilcinin/yetkilinin kişisel T.C. kimlik numarası şirketin vergi numarası DEĞİLDİR; onu kimlik olarak yazma. Şirketin vergi no/MERSİS numarası belgede açıkça yoksa kimlik için durum "okunamadi" yaz.
- adres = VEKİL EDENİN adresi (ikametgah veya işyeri). Vekilin büro adresini veya noterin adresini yazma. il ve ilce adresin içindeki il ve ilçedir.
- TAHMİN YAPMA. Bir alan belgede açıkça ve tam okunamıyorsa (silik, kesik, kapalı, eksik hane) o alan için deger null, durum "okunamadi" yaz ve nedenini belirt. En ufak tereddütte durum "supheli" yaz.
- T.C. kimlik no 11 hane, vergi no 10 hane, MERSİS 16 hane olmalıdır; eksik veya fazla hane okunduysa okunamadi yaz.

JSON ŞEMASI (yalnızca JSON döndür):
{
  "tip": {"deger": "kisi" | "kurum" | null, "durum": "kesin" | "supheli" | "okunamadi", "neden": "..."},
  "ad": {"deger": "..." | null, "durum": "...", "neden": "..."},
  "kimlik": {"deger": "..." | null, "durum": "...", "neden": "..."},
  "mersis": {"deger": "..." | null, "durum": "...", "neden": "..."},
  "adres": {"deger": "..." | null, "durum": "...", "neden": "..."},
  "il": {"deger": "..." | null, "durum": "...", "neden": "..."},
  "ilce": {"deger": "..." | null, "durum": "...", "neden": "..."},
  "uets": {"deger": "VEKİL EDENİN PTT UETS adresi XXXXX-XXXXX-XXXXX, belgede yazıyorsa" | null, "durum": "...", "neden": "..."},
  "noter_ozet": "Noterlik adı, tarih ve yevmiye no özeti (okunabiliyorsa, yoksa null)",
  "vekil_eden_sayisi": 1
}
"""


def _vk_alan(ham, k):
    return _ham_alan(ham.get(k)) if isinstance(ham, dict) else _alan(None, "okunamadi", "Vekaletnameden okunamadı")


def _vk_tr_upper(s):
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def vekaletname_dogrula(ham):
    ham = ham if isinstance(ham, dict) else {}
    if isinstance(ham.get("vekil_eden"), dict):
        ham = ham["vekil_eden"]
    t = {k: _vk_alan(ham, k) for k in ("tip", "ad", "kimlik", "mersis", "adres", "il", "ilce")}

    def okunamadi(k, neden):
        t[k] = _alan(None, "okunamadi", neden)

    # tip
    tip = _metin(t["tip"]["deger"]).lower()
    tip = "kurum" if tip in ("kurum", "tuzel", "şirket", "sirket") else ("kisi" if tip in ("kisi", "kişi", "gerçek kişi") else "")
    kim_rakam = re.sub(r"\D", "", _metin(t["kimlik"]["deger"]))
    if not tip:
        if len(kim_rakam) == 11:
            tip = "kisi"
        elif len(kim_rakam) == 10:
            tip = "kurum"
        t["tip"] = _alan(tip or None, "supheli" if tip else "okunamadi", "Kişi/kurum vekaletnameden kesin anlaşılamadı; kontrol edin" if tip else "Kişi mi kurum mu anlaşılamadı")
    else:
        t["tip"] = _alan(tip, t["tip"]["durum"] if t["tip"]["durum"] in ("kesin", "supheli") else "supheli", t["tip"]["neden"])

    # ad
    ad = _metin(t["ad"]["deger"])
    if not ad or t["ad"]["durum"] == "okunamadi" or BELIRSIZ_ISARET.search(ad):
        okunamadi("ad", "Vekaletnameden okunamadı — lütfen elle doldurunuz")
    else:
        t["ad"] = _alan(ad, t["ad"]["durum"], t["ad"]["neden"])

    # kimlik
    if not kim_rakam or t["kimlik"]["durum"] == "okunamadi":
        okunamadi("kimlik", "Vekaletnameden okunamadı — lütfen elle doldurunuz")
    elif tip == "kisi" or (not tip and len(kim_rakam) == 11):
        if not tc_gecerli(kim_rakam):
            okunamadi("kimlik", f"Vekaletnameden okunan T.C. kimlik no doğrulanamadı ({len(kim_rakam)} hane veya kontrol basamağı tutmuyor) — lütfen elle doldurunuz")
        else:
            t["kimlik"] = _alan(kim_rakam, t["kimlik"]["durum"], t["kimlik"]["neden"])
    elif tip == "kurum":
        if len(kim_rakam) == 11 and tc_gecerli(kim_rakam):
            okunamadi("kimlik", "Okunan numara 11 haneli T.C. kimlik no; şirket temsilcisinin numarası olabilir. Şirketin 10 haneli vergi numarasını elle giriniz")
        elif not vkn_gecerli(kim_rakam):
            okunamadi("kimlik", f"Vekaletnameden okunan vergi no doğrulanamadı ({len(kim_rakam)} hane) — lütfen elle doldurunuz")
        else:
            t["kimlik"] = _alan(kim_rakam, t["kimlik"]["durum"], t["kimlik"]["neden"])
    else:
        okunamadi("kimlik", "Vekaletnameden okunamadı — lütfen elle doldurunuz")

    # mersis
    mer = re.sub(r"\D", "", _metin(t["mersis"]["deger"]))
    if tip != "kurum":
        t["mersis"] = _alan(None, "gerekmez", "")
    elif not mer or t["mersis"]["durum"] == "okunamadi":
        t["mersis"] = _alan(None, "okunamadi", "MERSİS vekaletnamede bulunamadı; varsa elle girin")
    elif len(mer) != 16:
        t["mersis"] = _alan(None, "okunamadi", f"MERSİS 16 haneli olmalı ({len(mer)} hane okundu); elle girin")
    else:
        if t["kimlik"]["deger"] and mer.startswith("0") and mer[1:11] != t["kimlik"]["deger"]:
            t["mersis"] = _alan(mer, "supheli", "MERSİS içindeki vergi no, okunan vergi no ile uyuşmuyor; kontrol edin")
        else:
            t["mersis"] = _alan(mer, t["mersis"]["durum"], t["mersis"]["neden"])

    # adres
    adres = re.sub(r"\s+", " ", _metin(t["adres"]["deger"])).strip()
    if not adres or t["adres"]["durum"] == "okunamadi" or BELIRSIZ_ISARET.search(adres) or len(adres) < 8:
        okunamadi("adres", "Vekaletnameden okunamadı — lütfen elle doldurunuz")
        adres = ""
    else:
        t["adres"] = _alan(adres, t["adres"]["durum"], t["adres"]["neden"])

    # il / ilce: yoksa adresten çıkar
    il = _metin(t["il"]["deger"])
    ilce = _metin(t["ilce"]["deger"])
    if adres:
        A = _vk_tr_upper(adres)
        if not il:
            bulunan = [(A.rfind(_vk_tr_upper(x)), x) for x in _IL_PLAKA if re.search(r"\b" + re.escape(_vk_tr_upper(x)) + r"\b", A)]
            if bulunan:
                il = max(bulunan)[1]
                t["il"] = _alan(il, "supheli", "Adresten alındı; kontrol edin")
        if not ilce:
            m = None
            if il:
                m = re.search(r"([A-ZÇĞİÖŞÜ]+)\s*[/\-]\s*" + re.escape(_vk_tr_upper(il)) + r"\b", A)
            if m:
                ilce = m.group(1)
                t["ilce"] = _alan(ilce, "supheli", "Adresten alındı; kontrol edin")
    for k, v in (("il", il), ("ilce", ilce)):
        if v and t[k]["durum"] != "okunamadi":
            t[k] = _alan(_vk_tr_upper(v), t[k]["durum"] if t[k]["durum"] in ("kesin", "supheli") else "supheli", t[k]["neden"])
        else:
            t[k] = _alan(None, "okunamadi", f"{k.capitalize()} vekaletnameden belirlenemedi; elle girin")
    if adres and t["il"]["deger"]:
        try:
            temiz = U.adres_ilce_il_temizle(adres, t["ilce"]["deger"] or "", t["il"]["deger"])
            if temiz:
                t["adres"]["deger"] = temiz
        except Exception:
            pass
    try:
        sayi = int(ham.get("vekil_eden_sayisi") or 1)
    except Exception:
        sayi = 1
    return t, sayi


def vekaletname_metin_yedek(metin):
    """Gemini yoksa PDF metin katmanından VEKİL EDEN bölümünü kaba olarak okur; bulunanlar supheli işaretlenir."""
    ham = {}
    if not metin:
        return ham
    M = metin
    bas = re.search(r"VEK[İI]L\s+EDEN(LER)?", M, re.I)
    if not bas:
        return ham
    bolum = M[bas.start():]
    son = re.search(r"\n\s*(VEK[İI]L\s*:|VEK[İI]LLER|VEK[İI]L[İI]N\b)", bolum[10:], re.I)
    if son:
        bolum = bolum[:son.start() + 10]
    tcs = re.findall(r"\b[1-9]\d{10}\b", bolum)
    tcs = [x for x in tcs if tc_gecerli(x)]
    vkns = [x for x in re.findall(r"\b\d{10}\b", bolum) if vkn_gecerli(x)]
    if len(set(tcs)) == 1:
        ham["tip"] = {"deger": "kisi", "durum": "supheli", "neden": "Metin katmanından"}
        ham["kimlik"] = {"deger": tcs[0], "durum": "supheli", "neden": "PDF metin katmanından okundu; kontrol edin"}
    elif len(set(vkns)) == 1:
        ham["tip"] = {"deger": "kurum", "durum": "supheli", "neden": "Metin katmanından"}
        ham["kimlik"] = {"deger": vkns[0], "durum": "supheli", "neden": "PDF metin katmanından okundu; kontrol edin"}
    m = re.search(r"(?:Adres|ADRES|adres)\s*[:\-]\s*(.{8,200})", bolum)
    if m:
        ham["adres"] = {"deger": m.group(1).split("\n")[0].strip(), "durum": "supheli", "neden": "PDF metin katmanından okundu; kontrol edin"}
    m = re.search(r"VEK[İI]L\s+EDEN(?:LER)?\s*[:\-]\s*([^,\n]{3,120})", bolum, re.I)
    if m:
        ham["ad"] = {"deger": m.group(1).strip(), "durum": "supheli", "neden": "PDF metin katmanından okundu; kontrol edin"}
    return ham


def vekaletname_oku(veri: bytes, dosya_adi: str):
    h = BelgeOkuyucu.sayfalari_hazirla(veri, dosya_adi)
    anahtar_var = bool(_gemini_anahtari())
    ham, model = (None, "Gemini anahtarı bulunamadı")
    if anahtar_var:
        eski = globals().get("ISTEM")
        ham, model = _gemini_istemli(h["gorseller"], h["metin"], VEKALETNAME_ISTEM)
    mesaj = ""
    if ham is not None:
        kaynak = "gemini"
    else:
        ham = vekaletname_metin_yedek(h["metin"])
        kaynak = "metin" if ham else "yok"
        mesaj = (f"Görsel okuma yapılamadı ({model}). " + ("Yalnızca PDF metin katmanı okundu; bulunan alanlar sarı işaretlendi. " if ham else "")
                 + "Okunamayan alanları elle doldurunuz.")
    alanlar, sayi = vekaletname_dogrula(ham)
    eksik = [ad for k, ad in (("kimlik", "TC/VKN"), ("adres", "adres")) if alanlar[k]["durum"] == "okunamadi"]
    if eksik:
        ozet = "Bazı alanlar okunamadı (" + ", ".join(eksik) + ") — kırmızı alanları elle doldurunuz."
    else:
        ozet = "Vekaletname okundu: TC/VKN ve adres dolduruldu. Kontrol ediniz."
    if sayi > 1:
        ozet += f" Vekaletnamede {sayi} vekil eden görünüyor; alacaklı olanı kontrol edin."
    noter_ozet = ""
    if isinstance(ham, dict):
        no_raw = ham.get("noter_ozet")
        if isinstance(no_raw, dict):
            noter_ozet = _metin(no_raw.get("deger"))
        elif isinstance(no_raw, str):
            noter_ozet = no_raw.strip()
    okunamayan_alanlar = [ad for k, ad in (("ad", "Ad/Unvan"), ("kimlik", "TC/VKN"), ("adres", "Adres"), ("il", "İl"), ("ilce", "İlçe")) if alanlar[k]["durum"] == "okunamadi"]
    _uets_alan_ayikla(alanlar, ham)
    sonuc = dict(alanlar)
    sonuc.update({"ok": True, "kaynak": kaynak, "model": model if kaynak == "gemini" else "", "mesaj": mesaj,
                  "okuma_ozeti": ozet, "noter_ozet": noter_ozet, "okunamayan_alanlar": okunamayan_alanlar,
                  "toplam_sayfa": h["toplam_sayfa"], "dosya_adi": dosya_adi})
    if isinstance(ham, dict) and ham.get("_maske_cozulmeyen"):
        sonuc["maske_cozulmeyen"] = list(ham["_maske_cozulmeyen"])
    return sonuc


def _gemini_istemli(gorseller, metin, istem):
    return BelgeOkuyucu.gemini_oku(gorseller, metin, istem)



def _tebligat_bv(form):
    """v1.19.0: 'Doğrudan Borçluya (Asile) Çıksın' seçildiyse borçlu vekili XML'e yazılmaz."""
    if "karsi_vekil" in (form or {}):
        # v1.29.0: karşı vekil, tüm takip türlerinde son işlemde tek yerden yazılır.
        return []
    if str((form or {}).get("tebligat_muhatabi") or "").strip().lower() in ("borclu", "asil", "dogrudan"):
        return []
    return (form or {}).get("borclu_vekilleri") or []


def ilam_xml_uret_web(form):
    ilam_b = form.get("ilam") or {}
    kes = IM.kesinlesme_kontrol(
        dava_turu=ilam_b.get("dava_turu") or "",
        mahkeme=ilam_b.get("mahkeme") or "",
        aciklama=ilam_b.get("aciklama") or "",
        kesinlesme_serhi_var=bool(ilam_b.get("kesinlesme_serhi_var")),
        kesinlesme_tarihi=ilam_b.get("kesinlesme_tarihi") or "",
        ai_gerektirir=bool(ilam_b.get("kesinlesme_gerektirir")),
        ai_neden=ilam_b.get("kesinlesme_nedeni") or "",
    )
    if kes["uyari_goster"] and not form.get("kesinlesme_onay"):
        raise ValueError("BU İLAM KESİNLEŞMELİ — Kesinleşmeden icraya konulamaz! Devam etmek için Kesinleşme Tarihi girin veya sorumluluk onay kutusunu işaretleyin.")

    kalemler = form.get("kalemler") or []
    if not isinstance(kalemler, list) or not kalemler:
        raise ValueError("En az bir alacak kalemi eklemelisiniz.")

    takip = tarih_normalize(form.get("takip_tarihi")) or datetime.now().strftime("%d/%m/%Y")
    hesap_modu = str(form.get("hesap_modu") or "brut").lower()
    mt = IM.TcmbMevduatFaizi.getir()
    hesap = IM.ilam_hesapla(kalemler, takip, hesap_modu, mt["oranlar"])
    if hesap["secili_toplam"] <= 0:
        raise ValueError("Geçerli tutara sahip en az bir alacak kalemi olmalıdır.")

    # Vekil
    v_secim = _alacakli_vekil_coz(form, "4")
    if v_secim in U.VEKILLER:
        vd = U.VEKILLER[v_secim]
        vekil = U.Vekil(**vd)
    elif v_secim == "4":
        vd = form.get("vekil_diger") or {}
        adsoyad = _metin(vd.get("adsoyad"))
        if not adsoyad:
            raise ValueError("Alacaklı Vekili adı soyadı boş — Ayarlar'dan kendi vekil bilginizi ekleyin veya Vekilsiz devam edin")
        p = adsoyad.split()
        tc = re.sub(r"\D", "", _metin(vd.get("tc")))
        if tc and not tc_gecerli(tc):
            raise ValueError("Vekil TC kimlik numarası geçersiz.")
        il = _buyuk(vd.get("il") or "ANTALYA")
        ilce = _buyuk(vd.get("ilce") or "")
        vekil = U.Vekil(
            ad=_buyuk(p[0]),
            soyad=_buyuk(" ".join(p[1:])),
            tc=tc,
            buro=_buyuk(vd.get("buro") or adsoyad),
            adres=_metin(vd.get("adres")),
            il=il,
            ilce=ilce,
            il_kodu=str(il_kodu_bul(il) or ""),
            ilce_kodu="3" if (il == "ANTALYA" and ilce == "ALANYA") else "",
        )
    else:
        vekil = _vekil_yok()
    alacakli = _taraf_yap(form.get("alacakli") or {}, "Alacaklı")
    borclular_raw = form.get("borclular") or []
    if not borclular_raw:
        raise ValueError("En az bir borçlu bilgisi girin.")
    borclular = [_taraf_yap(b, f"Borçlu {i+1}") for i, b in enumerate(borclular_raw)]

    xml_str = IM.ilam_xml_uret(vekil, alacakli, borclular, ilam_b, hesap, borclu_vekilleri=_tebligat_bv(form))
    zaman = datetime.now().strftime("%Y%m%d_%H%M%S")
    dosya_adi = f"UYAP_ILAM_{zaman}.xml"
    CIKTI.mkdir(parents=True, exist_ok=True)
    hedef = CIKTI / dosya_adi
    hedef.write_text(xml_str, encoding="utf-8")
    try:
        ym = BASE / "yedekler" / datetime.now().strftime("%Y") / datetime.now().strftime("%m")
        ym.mkdir(parents=True, exist_ok=True)
        (ym / dosya_adi).write_text(xml_str, encoding="utf-8")
    except Exception:
        pass
    return {"ok": True, "xml": xml_str, "dosya_adi": dosya_adi, "yol": str(hedef), "hesap": hesap, "kesinlesme": kes}




def _vekil_sec_ve_taraflar(form):
    v_secim = _alacakli_vekil_coz(form, "4")
    if v_secim in U.VEKILLER:
        vekil = U.Vekil(**U.VEKILLER[v_secim])
    elif v_secim == "4":
        vd = form.get("vekil_diger") or {}
        adsoyad = _metin(vd.get("adsoyad"))
        if not adsoyad:
            raise ValueError("Alacaklı Vekili adı soyadı boş — Ayarlar'dan kendi vekil bilginizi ekleyin veya Vekilsiz devam edin")
        p = adsoyad.split()
        tc = re.sub(r"\D", "", _metin(vd.get("tc")))
        if tc and not tc_gecerli(tc):
            raise ValueError("Vekil TC kimlik numarası geçersiz.")
        il = _buyuk(vd.get("il") or "ANTALYA")
        ilce = _buyuk(vd.get("ilce") or "")
        vekil = U.Vekil(
            ad=_buyuk(p[0]),
            soyad=_buyuk(" ".join(p[1:])),
            tc=tc,
            buro=_buyuk(vd.get("buro") or adsoyad),
            adres=_metin(vd.get("adres")),
            il=il,
            ilce=ilce,
            il_kodu=str(il_kodu_bul(il) or ""),
            ilce_kodu="3" if (il == "ANTALYA" and ilce == "ALANYA") else "",
        )
    else:
        vekil = _vekil_yok()
    alacakli = _taraf_yap(form.get("alacakli") or {}, "Alacaklı")
    borclular_raw = form.get("borclular") or []
    if not borclular_raw:
        raise ValueError("En az bir borçlu bilgisi girin.")
    borclular = [_taraf_yap(b, f"Borçlu {i+1}") for i, b in enumerate(borclular_raw)]
    return vekil, alacakli, borclular


def _xml_kaydet_ve_don(xml_str, onek, hesap):
    zaman = datetime.now().strftime("%Y%m%d_%H%M%S")
    dosya_adi = f"UYAP_{onek}_{zaman}.xml"
    CIKTI.mkdir(parents=True, exist_ok=True)
    hedef = CIKTI / dosya_adi
    hedef.write_text(xml_str, encoding="utf-8")
    try:
        ym = BASE / "yedekler" / datetime.now().strftime("%Y") / datetime.now().strftime("%m")
        ym.mkdir(parents=True, exist_ok=True)
        (ym / dosya_adi).write_text(xml_str, encoding="utf-8")
    except Exception:
        pass
    return {"ok": True, "xml": xml_str, "dosya_adi": dosya_adi, "yol": str(hedef), "hesap": hesap}


def _qwen_header_coz(headers):
    kayitli = (_ayarlari_oku().get("qwen") or {}) if isinstance(_ayarlari_oku().get("qwen"), dict) else {}
    qwen_h = headers.get("X-Qwen-Ayar") or ""
    hdr = None
    if qwen_h:
        try:
            hdr = json.loads(base64.b64decode(qwen_h).decode("utf-8"))
        except Exception:
            hdr = None
    if isinstance(hdr, dict):
        birlesik = dict(kayitli)
        for k, v in hdr.items():
            if v not in (None, ""):
                birlesik[k] = v
            elif k == "aktif":
                birlesik[k] = bool(v)
        return birlesik
    if kayitli.get("aktif") and kayitli.get("api_key"):
        return kayitli
    return None


def kira_xml_uret_web(form):
    kira_b = form.get("kira") or {}
    kalemler = form.get("kalemler") or []
    takip = tarih_normalize(form.get("takip_tarihi")) or datetime.now().strftime("%d/%m/%Y")
    uy = EK.kira_uyari_kontrol(kira_b, kalemler, takip)
    if uy["kirmizi_var"] and not form.get("uyari_onay"):
        raise ValueError("KIRMIZI HUKUKİ UYARI: " + " | ".join(uy["kirmizi"]) + " — Devam etmek için önizlemedeki onay kutusunu işaretleyin.")
    vekil, alacakli, borclular = _vekil_sec_ve_taraflar(form)
    res = EK.kira_xml_uret(vekil, alacakli, borclular, kira_b, kalemler, takip, borclu_vekilleri=_tebligat_bv(form))
    onek = {"ornek7": "KIRA_ORNEK7", "ornek13": "KIRA_ORNEK13", "ornek14": "TAHLIYE_ORNEK14"}.get(res["hesap"]["mod"], "KIRA")
    return _xml_kaydet_ve_don(res["xml"], onek, res["hesap"])


def nafaka_xml_uret_web(form):
    naf_b = form.get("nafaka") or {}
    kalemler = form.get("kalemler") or []
    takip = tarih_normalize(form.get("takip_tarihi")) or datetime.now().strftime("%d/%m/%Y")
    vekil, alacakli, borclular = _vekil_sec_ve_taraflar(form)
    res = EK.nafaka_xml_uret(vekil, alacakli, borclular, naf_b, kalemler, takip, borclu_vekilleri=_tebligat_bv(form))
    if res["hesap"]["uyarilar"]["kirmizi_var"] and not form.get("uyari_onay"):
        raise ValueError("KIRMIZI UYARI: " + " | ".join(res["hesap"]["uyarilar"]["kirmizi"]))
    onek = "NAFAKA_ORNEK7" if res["hesap"]["yol"] == "ara_karar" else "NAFAKA_ILAM"
    return _xml_kaydet_ve_don(res["xml"], onek, res["hesap"])


def rehin_xml_uret_web(form):
    rb = dict(form.get("rehin") or {})
    kalemler = form.get("kalemler") or []
    takip = tarih_normalize(form.get("takip_tarihi")) or datetime.now().strftime("%d/%m/%Y")
    vekil, alacakli, borclular = _vekil_sec_ve_taraflar(form)
    uc = None
    if rb.get("ucuncu_kisi_taraf") and str(rb.get("ucuncu_kisi_ad") or "").strip():
        uc = _taraf_yap({"ad": rb.get("ucuncu_kisi_ad"), "kimlik": rb.get("ucuncu_kisi_kimlik") or "", "adres": rb.get("ucuncu_kisi_adres") or ""}, "Üçüncü Kişi Malik")
    res = RM.rehin_xml_uret(vekil, alacakli, borclular, rb, kalemler, takip, borclu_vekilleri=_tebligat_bv(form), ucuncu_kisi_taraf=uc)
    if res["hesap"]["uyarilar"]["kirmizi_var"] and not form.get("uyari_onay"):
        raise ValueError("KIRMIZI UYARI: " + " | ".join(res["hesap"]["uyarilar"]["kirmizi"]))
    mod = str(rb.get("mod") or "ipotek_ilamsiz").upper()
    return _xml_kaydet_ve_don(res["xml"], "REHIN_" + mod, res["hesap"])


def genel_xml_uret_web(form):
    gen_b = form.get("genel") or {}
    kalemler = form.get("kalemler") or []
    takip = tarih_normalize(form.get("takip_tarihi")) or datetime.now().strftime("%d/%m/%Y")
    vekil, alacakli, borclular = _vekil_sec_ve_taraflar(form)
    res = EK.genel_xml_uret(vekil, alacakli, borclular, gen_b, kalemler, takip, borclu_vekilleri=_tebligat_bv(form))
    if res["hesap"]["uyarilar"]["kirmizi_var"] and not form.get("uyari_onay"):
        raise ValueError("KIRMIZI UYARI: " + " | ".join(res["hesap"]["uyarilar"]["kirmizi"]))
    return _xml_kaydet_ve_don(res["xml"], "GENEL_ORNEK7", res["hesap"])



def _coklu_dosyalari_birlestir(dosyalar: list) -> tuple:
    """Birden fazla PDF ve/veya görsel dosyasını tek çok-sayfalı PDF bytes olarak birleştirir."""
    if not dosyalar:
        raise ValueError("En az bir dosya ekleyin.")
    if len(dosyalar) == 1:
        d0 = dosyalar[0]
        ad0 = str(d0.get("ad") or "belge.pdf")
        veri0 = base64.b64decode(str(d0.get("b64") or ""))
        if not veri0:
            raise ValueError("Seçilen dosya 0 bayt (boş). Dosya indirme yarıda kesilmiş veya bozuk olabilir; PDF'yi yeniden indirip deneyin.")
        return veri0, ad0
    birlesik = fitz.open()
    adlar = []
    try:
        for idx, d in enumerate(dosyalar):
            ad = str(d.get("ad") or f"belge_{idx+1}.png")
            b64 = str(d.get("b64") or "")
            if not b64:
                continue
            veri = base64.b64decode(b64)
            uz = Path(ad).suffix.lower()
            tip = "pdf" if uz == ".pdf" else uz.lstrip(".")
            if tip == "jpg":
                tip = "jpeg"
            if tip not in ("pdf", "jpeg", "png", "webp"):
                tip = "pdf" if veri[:4] == b"%PDF" else "png"
            kaynak = fitz.open(stream=veri, filetype=tip)
            try:
                if kaynak.needs_pass:
                    raise ValueError(f"{ad}: PDF şifreli; şifresini kaldırıp tekrar yükleyin.")
                if tip == "pdf":
                    birlesik.insert_pdf(kaynak)
                else:
                    pdf_bytes = kaynak.convert_to_pdf()
                    img_pdf = fitz.open("pdf", pdf_bytes)
                    try:
                        birlesik.insert_pdf(img_pdf)
                    finally:
                        img_pdf.close()
                adlar.append(ad)
            finally:
                kaynak.close()
        if birlesik.page_count == 0:
            raise ValueError("Birleştirilecek geçerli sayfa bulunamadı.")
        cikti = birlesik.tobytes()
        ozet_ad = f"birlestirilmis_{len(adlar)}dosya.pdf"
        return cikti, ozet_ad
    finally:
        birlesik.close()


def _istekten_belge_al(handler, varsayilan_ad: str) -> tuple:
    ct = (handler.headers.get("Content-Type") or "").lower()
    raw = handler._govde()
    if not raw:
        raise ValueError("Seçilen dosya 0 bayt (boş). Dosya indirme yarıda kesilmiş veya bozuk olabilir; PDF'yi yeniden indirip deneyin.")
    if "application/json" in ct:
        payload = json.loads(raw.decode("utf-8") or "{}")
        dosyalar = payload.get("dosyalar") or []
        return _coklu_dosyalari_birlestir(dosyalar)
    ad = unquote(handler.headers.get("X-Dosya-Adi") or varsayilan_ad)
    return raw, ad


# ---------- v1.8.0: Takip Talebi Önizlemesi + Gemini XML / Örnek Şablonu Kontrolü ----------
GEMINI_KONTROL_MODELLER = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest", "gemini-3-flash-preview"]


def _gemini_json_coz(txt):
    txt = (txt or "").strip()
    cit = chr(96) * 3
    if txt.startswith(cit):
        txt = re.sub(r"^json\s*", "", txt[3:])
    if txt.endswith(cit):
        txt = txt[:-3]
    txt = txt.strip()
    try:
        return json.loads(txt)
    except Exception:
        a, b = txt.find("{"), txt.rfind("}")
        if a >= 0 and b > a:
            return json.loads(txt[a:b + 1])
        raise


def xml_gemini_kontrol(veri):
    """Takip talebi önizlemesi + UYAP XML'i Gemini ile denetler. Anahtar asla yanıta/loga yazılmaz."""
    anahtar = _gemini_anahtari()
    if not anahtar:
        return {"ok": True, "anahtar_yok": True}
    istem = str(veri.get("istem") or "")
    if not istem.strip():
        return {"ok": False, "hata": "Kontrol istemi boş"}
    istem = istem[:120000]
    import uyap_v130 as _V130
    istem, _xml_harita = _V130.maskele(istem)
    istem += "\n\n" + _V130.ISTEM
    govde = {"contents": [{"role": "user", "parts": [{"text": istem}]}],
             "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}
    son_hata = ""
    for model in GEMINI_KONTROL_MODELLER:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for _ in range(2):
            try:
                r = requests.post(url, json=govde, headers={"x-goog-api-key": anahtar}, timeout=90)
            except requests.RequestException as e:
                son_hata = f"bağlantı hatası: {type(e).__name__}"
                time.sleep(1.5)
                continue
            if r.status_code == 200:
                try:
                    j = r.json()
                    parts = (((j.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                    txt = "".join(p.get("text", "") for p in parts)
                    c = _gemini_json_coz(txt)
                    c, _xml_eksik = _V130.coz(c, _xml_harita)
                    if _xml_eksik and isinstance(c, dict):
                        uyar = c.get("uyarilar")
                        c["uyarilar"] = (uyar if isinstance(uyar, list) else []) + ["Okunamadı / Doğrula: " + x for x in _xml_eksik]
                except Exception:
                    son_hata = f"{model}: yanıt çözümlenemedi"
                    break
                def _b(x):
                    return x is True or str(x).strip().lower() == "true"
                lst = lambda x: [str(i) for i in x] if isinstance(x, list) else []
                return {"ok": True, "model": model, "onay": _b(c.get("onay")), "ornek_uyumlu": _b(c.get("ornek_uyumlu")),
                        "secilen_ornek": str(c.get("secilen_ornek") or ""), "onerilen_ornek": str(c.get("onerilen_ornek") or ""),
                        "ozet": str(c.get("ozet") or ""), "uyarilar": lst(c.get("uyarilar")), "kontroller": lst(c.get("kontroller"))}
            if r.status_code in (429, 500, 503):
                son_hata = f"{model}: HTTP {r.status_code} (kota veya yoğunluk)"
                time.sleep(2)
                continue
            son_hata = f"{model}: HTTP {r.status_code}"
            break
    log.warning("Gemini XML kontrolü başarısız: %s", son_hata.replace(anahtar, "***"))
    return {"ok": False, "hata": son_hata.replace(anahtar, "***") or "Gemini yanıt vermedi"}



_V135_OKU_YOLLARI = ("/api/oku", "/api/vekaletname-oku", "/api/ilam-oku", "/api/kira-oku", "/api/nafaka-oku",
                    "/api/genel-oku", "/api/rehin-oku", "/api/v129/odeme-emri-oku")


def _v135_uets_ekle(handler, govde):
    """v1.35.0: yüklenen belgedeki vekil UETS adreslerini yerel metinden çıkarır (Gemini'ye ek istek yok)."""
    yol = urlparse(handler.path).path
    if yol not in _V135_OKU_YOLLARI or govde.get("v135_uets"):
        return govde
    ham = getattr(handler, "_v135_govde", b"") or b""
    if not ham:
        return govde
    ct = (handler.headers.get("Content-Type") or "").lower()
    parcalar = []
    if "application/json" in ct:
        for d in (json.loads(ham.decode("utf-8") or "{}").get("dosyalar") or []):
            try:
                import base64
                parcalar.append((base64.b64decode(d.get("b64") or ""), d.get("ad") or d.get("adi") or ""))
            except Exception:
                pass
    else:
        parcalar.append((ham, unquote(handler.headers.get("X-Dosya-Adi") or "")))
    metinler = []
    for veri, ad in parcalar:
        try:
            m = V129.metin_cikar_genel(veri, ad)[0]
        except Exception:
            m = ""
        if m:
            metinler.append(m)
    bulunan = V135.uets_eslestir("\n".join(metinler), govde)
    if not bulunan and isinstance(govde.get("sonuc"), dict):
        bulunan = V135.uets_eslestir("\n".join(metinler), govde["sonuc"])
    if bulunan:
        govde = dict(govde)
        govde["v135_uets"] = bulunan
    return govde



class Istek(BaseHTTPRequestHandler):
    server_version = "UyapWeb/1.0"

    def log_message(self, fmt, *args):
        log.info("%s - %s", self.address_string(), fmt % args)

    def _gonder(self, kod, govde, tip="application/json; charset=utf-8"):
        if isinstance(govde, dict) and kod == 200:
            try:
                govde = _v135_uets_ekle(self, govde)
            except Exception:
                pass
        if isinstance(govde, (dict, list)):
            govde = json.dumps(govde, ensure_ascii=False).encode("utf-8")
        elif isinstance(govde, str):
            govde = govde.encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", tip)
        self.send_header("Content-Length", str(len(govde)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(govde)

    def _govde(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BOYUT:
            raise ValueError("Dosya çok büyük (en fazla 30 MB)")
        veri = self.rfile.read(n) if n > 0 else b""
        self._v135_govde = veri  # v1.35.0: yüklenen belgede vekil UETS araması için
        return veri

    def do_GET(self):
        u = urlparse(self.path)
        try:
            V135.istek_secimi_ayarla(self.headers.get("X-V135-Secili"))
        except Exception:
            pass
        q = parse_qs(u.query)
        try:
            if u.path == "/favicon.ico":
                self.send_response(204); self.end_headers(); return
            if u.path in ("/", "/index.html"):
                sayfa = SAYFA
                if _gemini_anahtari():
                    sayfa = sayfa.replace("data-kurulum-rehber open>", "data-kurulum-rehber>")
                return self._gonder(200, sayfa, "text/html; charset=utf-8")
            if u.path == "/api/profiller":
                return self._gonder(200, {"ok": True, "profiller": V122.profilleri_oku()})
            if u.path == "/api/toplu-sablon":
                bicim = (q.get("bicim") or ["xlsx"])[0]
                try:
                    veri = V122.sablon_xlsx() if bicim == "xlsx" else V122.sablon_csv()
                    tip = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if bicim == "xlsx" else "text/csv; charset=utf-8"
                    ad = "toplu_takip_sablon." + ("xlsx" if bicim == "xlsx" else "csv")
                except Exception:
                    veri, tip, ad = V122.sablon_csv(), "text/csv; charset=utf-8", "toplu_takip_sablon.csv"
                self.send_response(200)
                self.send_header("Content-Type", tip)
                self.send_header("Content-Disposition", 'attachment; filename="' + ad + '"')
                self.send_header("Content-Length", str(len(veri)))
                self.end_headers()
                self.wfile.write(veri)
                return
            if u.path == "/api/durum":
                from concurrent.futures import ThreadPoolExecutor
                vekiller = [{"secim": k, "ad": f"Av. {v['ad'].capitalize()} {v['soyad']}"} for k, v in U.VEKILLER.items()]
                def _g_cek():
                    try:
                        return U.CekBankaSorumluluk.getir()
                    except Exception as e:
                        log.warning("Çek banka sorumluluk tutarı alınamadı: %s", e)
                        return {"tutar": U.BANKA_CEK_SORUMLULUK_2026, "yil": 2026, "etiket": "2026 TCMB Limiti: 16.350 TL", "canli": False}
                def _g_mev():
                    try:
                        mt_info = IM.TcmbMevduatFaizi.getir()
                        return {"canli": mt_info["canli"], "son_ay": mt_info["son_ay"], "son_oran": mt_info["son_oran"], "kaynak": mt_info["kaynak"]}
                    except Exception:
                        return {"canli": False, "son_ay": "2026-10", "son_oran": 43.5, "kaynak": "Yedek"}
                with ThreadPoolExecutor(max_workers=4) as ex:
                    f_faiz = ex.submit(faiz_bilgisi)
                    f_cek = ex.submit(_g_cek)
                    f_mev = ex.submit(_g_mev)
                    f_kur = ex.submit(_gunluk_kurlar)
                    faiz_d = f_faiz.result()
                    cek_limit = f_cek.result()
                    mevduat_ozet = f_mev.result()
                    kurlar_d = f_kur.result()
                return self._gonder(200, {"ok": True, "faiz": faiz_d, "mevduat_faizi": mevduat_ozet, "vekiller": vekiller, "cek_banka_limiti": cek_limit, "doviz_kurlari": kurlar_d, "guncelleme": guncelleme_bilgisi_dis(), "surum": APP_VERSION,
                                          "gemini": bool(_gemini_anahtari()), "bugun": datetime.now().strftime("%d/%m/%Y")})
            if u.path in ("/donemsel_faiz.js", "/manuel_faiz.js", "/uets.js", "/v122.js", "/v125.js", "/v129.js", "/v130.js", "/v135.js", "/v136.js", "/v137.js", "/v138.js", "/v139.js", "/v140.js", "/pdfjs/pdf.min.js", "/pdfjs/pdf.worker.min.js"):
                try:
                    _p = BASE / "docs" / u.path.lstrip("/")
                    if not _p.exists() and getattr(sys, "frozen", False):
                        _p = Path(getattr(sys, "_MEIPASS", ".")) / "docs" / u.path.lstrip("/")
                    _b = _p.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/javascript; charset=utf-8")
                    self.send_header("Content-Length", str(len(_b)))
                    self.end_headers()
                    self.wfile.write(_b)
                except Exception as _e:
                    return self._gonder(404, {"ok": False, "hata": str(_e)})
                return
            if u.path == "/api/v135/vekiller":
                return self._gonder(200, V135.liste_yaniti())
            if u.path == "/api/v135/anahtar-kaynagi":
                return self._gonder(200, V135.son_kaynak())
            if u.path == "/api/v135/disa-aktar":
                return self._gonder(200, V135.disa_aktar((q.get("anahtarlar") or ["0"])[0] == "1"))
            if u.path == "/api/v130/kayitli-avukatlar":
                import uyap_v130 as _V130
                return self._gonder(200, {"ok": True, "avukatlar": _V130._lawyers()})
            if u.path == "/api/faiz":
                tur = (q.get("tur") or ["bono"])[0]
                para = (q.get("para") or ["TL"])[0].upper()
                f, k = U.FaizSecici.sec(tur if tur in ("bono", "cek", "adi") else "bono", para if para in U.PARA_BIRIMLERI else "TL")
                return self._gonder(200, {"oran": f, "kaynak": k})
            if u.path == "/api/kur":
                para = (q.get("para") or ["EUR"])[0].upper()
                return self._gonder(200, kur_bilgisi(para, tarih_normalize((q.get("takip") or [""])[0])))
            if u.path == "/api/ayarlar":
                ay = _ayarlari_oku()
                g_key = _gemini_anahtari()
                g_kaynak = "ayarlar" if str(ay.get("gemini_api_key") or "").strip() else ("ortam" if g_key else "yok")
                q = ay.get("qwen") if isinstance(ay.get("qwen"), dict) else {}
                qk = str(q.get("api_key") or "").strip()
                vv = ay.get("varsayilan_vekil") if isinstance(ay.get("varsayilan_vekil"), dict) else {}
                return self._gonder(200, {"yapay_zekasiz": bool(ay.get("yapay_zekasiz", False)), 
                    "ok": True,
                    "ayar_dosyasi": str(_ayar_dosyasi()),
                    "gemini_tanimli": bool(g_key),
                    "gemini_kaynak": g_kaynak,
                    "gemini_maskeli": _anahtar_maskele(g_key),
                    "qwen": {
                        "aktif": bool(q.get("aktif", False)),
                        "saglayici": str(q.get("saglayici") or "openrouter"),
                        "model": str(q.get("model") or "openrouter/free"),
                        "endpoint": str(q.get("endpoint") or "https://openrouter.ai/api/v1/chat/completions"),
                        "api_key_tanimli": bool(qk),
                        "api_key_maskeli": _anahtar_maskele(qk),
                    },
                    "varsayilan_vekil": vv,
                })
            if u.path == "/api/v136/yedek-veri":
                return self._gonder(200, {"ok": True, "vekiller": V135.disa_aktar(False), "arsiv": V129.arsiv_listele(_arsiv_yolu(), "")})
            if u.path == "/api/v136/yedekler":
                return self._gonder(200, {"ok": True, "yedekler": _v136_yedek_listesi()})
            if u.path == "/api/v136/yedek-oku":
                ad = (parse_qs(u.query).get("dosya") or [""])[0]
                return self._gonder(200, _v136_yedek_oku(ad))
            if u.path == "/api/v129/arsiv":
                q = (parse_qs(u.query).get("q") or [""])[0]
                return self._gonder(200, {"ok": True, "kayitlar": V129.arsiv_listele(_arsiv_yolu(), q), "mahkemeler": V129.MAHKEME_SECENEKLERI})
            if u.path == "/api/ibanlar":
                return self._gonder(200, {"ok": True, "liste": kayitli_ibanlar()})
            if u.path == "/api/kapat":
                self._gonder(200, {"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            return self._gonder(404, {"ok": False, "hata": "Bulunamadı"})
        except Exception as e:
            log.exception("GET hatası")
            return self._gonder(500, {"ok": False, "hata": str(e)})

    def do_POST(self):
        u = urlparse(self.path)
        try:
            V135.istek_secimi_ayarla(self.headers.get("X-V135-Secili"))
            if u.path in ("/api/v135/vekil-kaydet", "/api/v135/vekil-sil", "/api/v135/varsayilan", "/api/v135/ice-aktar"):
                veri = json.loads(self._govde().decode("utf-8") or "{}")
                if u.path == "/api/v135/vekil-kaydet":
                    return self._gonder(200, V135.kaydet(veri))
                if u.path == "/api/v135/vekil-sil":
                    return self._gonder(200, V135.sil(str(veri.get("id") or "")))
                if u.path == "/api/v135/varsayilan":
                    return self._gonder(200, V135.varsayilan_yap(str(veri.get("id") or "")))
                return self._gonder(200, V135.ice_aktar(veri))
            if u.path == "/api/v135/uets-kaydet":
                veri = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, V135.uets_kayda_isle(str(veri.get("id") or ""), str(veri.get("uets") or "")))
            if u.path == "/api/ayarlar":
                veri = json.loads(self._govde().decode("utf-8") or "{}")
                mevcut = _ayarlari_oku()
                guncel = {}
                if veri.get("gemini_temizle"):
                    guncel["gemini_api_key"] = ""
                elif "gemini_api_key" in veri and str(veri.get("gemini_api_key") or "").strip():
                    guncel["gemini_api_key"] = str(veri.get("gemini_api_key")).strip()
                if isinstance(veri.get("qwen"), dict):
                    qin = veri["qwen"]
                    q_eski = mevcut.get("qwen") if isinstance(mevcut.get("qwen"), dict) else {}
                    q_yeni = {
                        "aktif": bool(qin.get("aktif", False)),
                        "saglayici": str(qin.get("saglayici") or "openrouter").strip(),
                        "model": str(qin.get("model") or "openrouter/free").strip(),
                        "endpoint": str(qin.get("endpoint") or "https://openrouter.ai/api/v1/chat/completions").strip(),
                        "api_key": "" if qin.get("api_key_temizle") else (
                            str(qin.get("api_key") or "").strip() or str(q_eski.get("api_key") or "").strip()
                        ),
                    }
                    guncel["qwen"] = q_yeni
                if isinstance(veri.get("varsayilan_vekil"), dict):
                    vv = veri["varsayilan_vekil"]
                    vv_temiz = {k: _metin(vv.get(k)) for k in ("adsoyad", "tc", "baro", "baro_sicil", "buro", "adres", "il", "ilce", "telefon", "iban")}
                    tc_v = re.sub(r"\D", "", vv_temiz["tc"])
                    if tc_v and not tc_gecerli(tc_v):
                        raise ValueError("Vekil TC kimlik numarası geçersiz.")
                    vv_temiz["tc"] = tc_v
                    guncel["varsayilan_vekil"] = vv_temiz
                    if vv_temiz["adsoyad"]:
                        parcalar = vv_temiz["adsoyad"].split()
                        il_v = _buyuk(vv_temiz["il"] or "ANTALYA")
                        ilce_v = _buyuk(vv_temiz["ilce"] or "")
                        il_kodu_v = str(il_kodu_bul(il_v) or "")
                        ilce_kodu_v = "3" if (il_v == "ANTALYA" and ilce_v == "ALANYA") else ""
                        ad_v = _buyuk(parcalar[0])
                        soyad_v = _buyuk(" ".join(parcalar[1:]))
                        zaten_var = any(
                            (x.get("ad") == ad_v and x.get("soyad") == soyad_v) or (tc_v and x.get("tc") == tc_v)
                            for x in U.VEKILLER.values()
                        )
                        if not zaten_var:
                            U.vekil_kaydet({
                                "ad": ad_v, "soyad": soyad_v, "tc": tc_v,
                                "buro": _buyuk(vv_temiz["buro"] or vv_temiz["adsoyad"]),
                                "adres": vv_temiz["adres"], "il": il_v, "ilce": ilce_v,
                                "il_kodu": il_kodu_v, "ilce_kodu": ilce_kodu_v,
                            })
                            U.VEKILLER = U.vekilleri_yukle()
                _eski_ayar_key = str(mevcut.get("gemini_api_key") or "").strip() if isinstance(mevcut, dict) else ""
                _ayarlari_yaz(guncel)
                if veri.get("gemini_temizle"):
                    if _eski_ayar_key and (os.environ.get("GEMINI_API_KEY") or "").strip() == _eski_ayar_key:
                        os.environ.pop("GEMINI_API_KEY", None)
                _gemini_ortam_esitle()
                g_key = _gemini_anahtari()
                vekiller = [{"secim": k, "ad": f"Av. {x['ad'].capitalize()} {x['soyad']}"} for k, x in U.VEKILLER.items()]
                return self._gonder(200, {
                    "ok": True,
                    "gemini": bool(g_key),
                    "gemini_maskeli": _anahtar_maskele(g_key),
                    "vekiller": vekiller,
                    "ayar_dosyasi": str(_ayar_dosyasi()),
                })
            if u.path == "/api/vekil-kaydet":
                v = json.loads(self._govde().decode("utf-8") or "{}")
                adsoyad = _metin(v.get("adsoyad"))
                if not adsoyad:
                    raise ValueError("Vekil ad soyad girin")
                p = adsoyad.split()
                tc = re.sub(r"\D", "", _metin(v.get("tc")))
                if tc and not tc_gecerli(tc):
                    raise ValueError("Vekil TC kimlik numarası geçersiz")
                il = _buyuk(v.get("il") or "ANTALYA")
                ilce = _buyuk(v.get("ilce") or "")
                il_kodu = str(il_kodu_bul(il) or "")
                ilce_kodu = "3" if (il == "ANTALYA" and ilce == "ALANYA") else ""
                anahtar = U.vekil_kaydet({
                    "ad": _buyuk(p[0]),
                    "soyad": _buyuk(" ".join(p[1:])),
                    "tc": tc,
                    "buro": _buyuk(v.get("buro") or adsoyad),
                    "adres": _metin(v.get("adres")),
                    "il": il, "ilce": ilce,
                    "il_kodu": il_kodu, "ilce_kodu": ilce_kodu,
                })
                U.VEKILLER = U.vekilleri_yukle()
                vekiller = [{"secim": k, "ad": f"Av. {x['ad'].capitalize()} {x['soyad']}"} for k, x in U.VEKILLER.items()]
                return self._gonder(200, {"ok": True, "secim": anahtar, "vekiller": vekiller})
            if u.path == "/api/guncelle":
                return self._gonder(200, guncelleme_uygula())
            if u.path == "/api/onizleme":
                veri, ad = _istekten_belge_al(self, "belge.pdf")
                h = BelgeOkuyucu.sayfalari_hazirla(veri, ad)
                return self._gonder(200, {"ok": True, "onizleme": h["onizleme"], "toplam_sayfa": h["toplam_sayfa"]})
            if u.path == "/api/oku":
                veri, ad = _istekten_belge_al(self, "belge.pdf")
                return self._gonder(200, V125.ocr_etiketle(BelgeOkuyucu.oku(veri, ad), "/api/oku"))
            if u.path == "/api/vekaletname-oku":
                veri, ad = _istekten_belge_al(self, "vekaletname.pdf")
                return self._gonder(200, vekaletname_oku(veri, ad))
            if u.path == "/api/xml-gemini-kontrol":
                veri = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, xml_gemini_kontrol(veri))
            if u.path == "/api/takip-talebi-pdf":
                veri = json.loads(self._govde().decode("utf-8") or "{}")
                pdf = takip_talebi_pdf_uret(str(veri.get("html") or ""), str(veri.get("css") or ""))
                self.send_response(200)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Length", str(len(pdf)))
                self.send_header("Content-Disposition", 'attachment; filename="Takip_Talebi.pdf"')
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(pdf)
                return
            if u.path == "/api/profiller":
                veri = json.loads(self._govde().decode("utf-8") or "{}")
                if veri.get("islem") == "sil":
                    lst = V122.profil_sil(str(veri.get("ad") or ""), str(veri.get("kimlik") or ""))
                else:
                    lst = V122.profil_kaydet(veri.get("profil") or {})
                return self._gonder(200, {"ok": True, "profiller": lst})
            if u.path == "/api/toplu-xml":
                veri = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, V135.sonuc_uygula(toplu_xml_uret_web(V135.formu_hazirla(veri)), veri))
            if u.path == "/api/v140/aktarim":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                form["v140_kaydetme"] = True
                try:
                    form["vekil_secim"] = "yok"
                    return self._gonder(200, xml_uret(V135.formu_hazirla(form)))
                except Exception as _e140:
                    return self._gonder(400, {"ok": False, "hata": str(_e140)})
            if u.path == "/api/xml":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, V135.sonuc_uygula(xml_uret(V135.formu_hazirla(form)), form))
            if u.path == "/api/v129/yapay-zekasiz":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                ay = _ayarlari_yaz({"yapay_zekasiz": bool(form.get("yapay_zekasiz", False))})
                return self._gonder(200, {"ok": True, "yapay_zekasiz": bool(ay.get("yapay_zekasiz", False))})
            if u.path == "/api/v129/odeme-emri-oku":
                veri, ad = _istekten_belge_al(self, "odeme_emri.udf")
                yz = _yapay_zekasiz_mi() or (self.headers.get("X-Yapay-Zekasiz") == "1")
                return self._gonder(200, V129.odeme_emri_oku(veri, ad, None if yz else _gemini_anahtari(), yapay_zekasiz=yz))
            if u.path == "/api/v129/tazminat-hesapla":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, V129.itirazin_iptali_tazminat_hesapla(form.get("ilam") or {}, form.get("odeme_emri") or {}, str(form.get("muvekkil_taraf") or "")))
            if u.path == "/api/v129/ilam-taraf-sec":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, {"ok": True, **V129.ilam_taraf_tespit_ve_filtrele(form.get("ilam") or {}, _kayitli_avukatlar(), form.get("manuel_taraf"))})
            if u.path == "/api/v136/yedek":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, _v136_yedek_yaz(form))
            if u.path == "/api/v136/geri-yukle":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, _v136_geri_yukle(form))
            if u.path == "/api/v129/arsiv":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, {"ok": True, "kayit": V129.arsiv_ekle(_arsiv_yolu(), form)})
            if u.path == "/api/v129/arsiv-sil":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                if form.get("temizle"):
                    V129.arsiv_temizle(_arsiv_yolu())
                    return self._gonder(200, {"ok": True, "temizlendi": True})
                return self._gonder(200, {"ok": V129.arsiv_sil(_arsiv_yolu(), str(form.get("id") or ""))})
            if u.path == "/api/v129/ihtiyati-haciz-belge":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                fmt = str(form.get("format") or "docx").lower()
                if fmt == "pdf":
                    pdf_b = V129.ihtiyati_haciz_pdf(form)
                    self.send_response(200)
                    self.send_header("Content-Type", "application/pdf")
                    self.send_header("Content-Disposition", 'attachment; filename="Ihtiyati_Haciz_Talep_Dilekcesi.pdf"')
                    self.send_header("Content-Length", str(len(pdf_b)))
                    self.end_headers()
                    self.wfile.write(pdf_b)
                    return
                docx_b = V129.ihtiyati_haciz_docx(form)
                self.send_response(200)
                self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                self.send_header("Content-Disposition", 'attachment; filename="Ihtiyati_Haciz_Talep_Dilekcesi.docx"')
                self.send_header("Content-Length", str(len(docx_b)))
                self.end_headers()
                self.wfile.write(docx_b)
                return
            if u.path == "/api/ilam-oku":
                veri, ad = _istekten_belge_al(self, "ilam.pdf")
                return self._gonder(200, V125.ocr_etiketle({"ok": True, **IM.ilam_belge_oku(veri, ad, _gemini_anahtari(), qwen_ayar=_qwen_header_coz(self.headers), kayitli_avukatlar=_kayitli_avukatlar(), yapay_zekasiz=_yapay_zekasiz_mi() or (self.headers.get("X-Yapay-Zekasiz") == "1"))}, "/api/ilam-oku"))
            if u.path == "/api/ilam-hesapla":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                mt = IM.TcmbMevduatFaizi.getir()
                takip = tarih_normalize(form.get("takip_tarihi")) or datetime.now().strftime("%d/%m/%Y")
                hesap = IM.ilam_hesapla(form.get("kalemler") or [], takip, form.get("hesap_modu") or "brut", mt["oranlar"])
                ib = form.get("ilam") or {}
                kes = IM.kesinlesme_kontrol(
                    dava_turu=ib.get("dava_turu") or "", mahkeme=ib.get("mahkeme") or "",
                    aciklama=ib.get("aciklama") or "", kesinlesme_serhi_var=bool(ib.get("kesinlesme_serhi_var")),
                    kesinlesme_tarihi=ib.get("kesinlesme_tarihi") or "",
                    ai_gerektirir=bool(ib.get("kesinlesme_gerektirir")), ai_neden=ib.get("kesinlesme_nedeni") or "",
                )
                return self._gonder(200, {"ok": True, "hesap": hesap, "kesinlesme": kes, "mevduat_bilgi": {"canli": mt["canli"], "son_ay": mt["son_ay"], "son_oran": mt["son_oran"]}})
            if u.path == "/api/ilam-xml":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, V135.sonuc_uygula(ilam_xml_uret_web(V135.formu_hazirla(form)), form))
            if u.path == "/api/kira-oku":
                veri, ad = _istekten_belge_al(self, "kira.pdf")
                return self._gonder(200, V125.ocr_etiketle({"ok": True, **EK.kira_belge_oku(veri, ad, _gemini_anahtari(), qwen_ayar=_qwen_header_coz(self.headers))}, "/api/kira-oku"))
            if u.path == "/api/kira-hesapla":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                takip = tarih_normalize(form.get("takip_tarihi")) or datetime.now().strftime("%d/%m/%Y")
                return self._gonder(200, {"ok": True, "hesap": EK.kira_hesapla(form.get("kira") or {}, form.get("kalemler") or [], takip)})
            if u.path == "/api/kira-xml":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, V135.sonuc_uygula(kira_xml_uret_web(V135.formu_hazirla(form)), form))
            if u.path == "/api/nafaka-oku":
                veri, ad = _istekten_belge_al(self, "nafaka.pdf")
                return self._gonder(200, V125.ocr_etiketle({"ok": True, **EK.nafaka_belge_oku(veri, ad, _gemini_anahtari(), qwen_ayar=_qwen_header_coz(self.headers))}, "/api/nafaka-oku"))
            if u.path == "/api/nafaka-hesapla":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                takip = tarih_normalize(form.get("takip_tarihi")) or datetime.now().strftime("%d/%m/%Y")
                return self._gonder(200, {"ok": True, "hesap": EK.nafaka_hesapla(form.get("nafaka") or {}, form.get("kalemler") or [], takip)})
            if u.path == "/api/nafaka-xml":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, V135.sonuc_uygula(nafaka_xml_uret_web(V135.formu_hazirla(form)), form))
            if u.path == "/api/adm-ozet":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, EK.cocuk_teslimi_adm_ozet(form))
            if u.path == "/api/rehin-oku":
                veri, ad = _istekten_belge_al(self, "belge.pdf")
                return self._gonder(200, V125.ocr_etiketle({"ok": True, **RM.rehin_belge_oku(veri, ad, _gemini_anahtari(), qwen_ayar=_qwen_header_coz(self.headers))}, "/api/rehin-oku"))
            if u.path == "/api/rehin-hesapla":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                takip = tarih_normalize(form.get("takip_tarihi")) or datetime.now().strftime("%d/%m/%Y")
                return self._gonder(200, {"ok": True, "hesap": RM.rehin_hesapla(form.get("rehin") or {}, form.get("kalemler") or [], takip)})
            if u.path == "/api/rehin-xml":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, V135.sonuc_uygula(rehin_xml_uret_web(V135.formu_hazirla(form)), form))
            if u.path == "/api/genel-oku":
                veri, ad = _istekten_belge_al(self, "belge.pdf")
                return self._gonder(200, V125.ocr_etiketle({"ok": True, **EK.genel_belge_oku(veri, ad, _gemini_anahtari(), qwen_ayar=_qwen_header_coz(self.headers))}, "/api/genel-oku"))
            if u.path == "/api/genel-hesapla":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                takip = tarih_normalize(form.get("takip_tarihi")) or datetime.now().strftime("%d/%m/%Y")
                return self._gonder(200, {"ok": True, "hesap": EK.genel_hesapla(form.get("genel") or {}, form.get("kalemler") or [], takip)})
            if u.path == "/api/genel-xml":
                form = json.loads(self._govde().decode("utf-8") or "{}")
                return self._gonder(200, V135.sonuc_uygula(genel_xml_uret_web(V135.formu_hazirla(form)), form))
            if u.path == "/api/ibanlar":
                veri = json.loads(self._govde().decode("utf-8") or "{}")
                if veri.get("sil"):
                    liste = kayitli_iban_sil(veri.get("iban"))
                else:
                    liste = kayitli_iban_ekle(veri.get("ad"), veri.get("iban"))
                return self._gonder(200, {"ok": True, "liste": liste})
            if u.path == "/api/klasor":
                hedef = CIKTI if CIKTI.exists() else BASE
                try:
                    if os.name == "nt":
                        os.startfile(str(hedef))  # noqa
                    else:
                        import subprocess
                        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(hedef)])
                except Exception as e:
                    return self._gonder(200, {"ok": False, "hata": str(e)})
                return self._gonder(200, {"ok": True})
            return self._gonder(404, {"ok": False, "hata": "Bulunamadı"})
        except ValueError as e:
            return self._gonder(400, {"ok": False, "hata": str(e)})
        except Exception as e:
            log.exception("POST hatası")
            return self._gonder(500, {"ok": False, "hata": f"Beklenmeyen hata: {e}"})



# ==================== v1.36.0: otomatik yerel yedekleme ====================
def _v136_yedek_klasoru() -> Path:
    k = BASE / "yedekler"
    k.mkdir(parents=True, exist_ok=True)
    return k


def _v136_anahtar_ayikla(o):
    if isinstance(o, dict):
        return {k: _v136_anahtar_ayikla(v) for k, v in o.items() if k == "v136_anahtar" or not re.search(r"gemini|qwen|api_?key|anahtar|token", str(k), re.I) or k == "anahtarlar_dahil"}
    if isinstance(o, list):
        return [_v136_anahtar_ayikla(x) for x in o]
    return o


def _v136_yedek_listesi() -> list:
    out = []
    for p in sorted(_v136_yedek_klasoru().glob("uyap-yedek-*.json"), reverse=True):
        zaman = ""
        try:
            zaman = str(json.loads(p.read_text(encoding="utf-8")).get("zaman") or "")
        except Exception:
            pass
        out.append({"dosya": p.name, "zaman": zaman})
    return out


def _v136_yedek_oku(ad: str) -> dict:
    if not re.fullmatch(r"uyap-yedek-[\w\-]+\.json", ad or ""):
        return {"ok": False, "hata": "Geçersiz yedek adı"}
    p = _v136_yedek_klasoru() / ad
    if not p.exists():
        return {"ok": False, "hata": "Yedek bulunamadı"}
    return {"ok": True, "yedek": json.loads(p.read_text(encoding="utf-8"))}


def _v136_yedek_yaz(veri: dict) -> dict:
    try:
        veri = _v136_anahtar_ayikla(dict(veri or {}))
        veri["anahtarlar_dahil"] = False
        veri.setdefault("bicim", "uyap-yedek")
        veri["zaman"] = datetime.now().isoformat(timespec="seconds")
        if not isinstance(veri.get("arsiv"), list) or not veri["arsiv"]:
            sunucu = V129.arsiv_listele(_arsiv_yolu(), "")
            if sunucu:
                veri["arsiv"] = sunucu
        veri["vekiller"] = V135.disa_aktar(False)
        klasor = _v136_yedek_klasoru()
        mevcut = sorted(klasor.glob("uyap-yedek-*.json"), reverse=True)
        icerik = json.dumps(veri, ensure_ascii=False, indent=1, sort_keys=True)
        if veri.get("otomatik") and mevcut:
            try:
                onceki = json.loads(mevcut[0].read_text(encoding="utf-8"))
                kars = lambda d: json.dumps({k: v for k, v in d.items() if k not in ("zaman", "otomatik")}, ensure_ascii=False, sort_keys=True)
                if kars(onceki) == kars(veri):
                    return {"ok": True, "dosya": mevcut[0].name, "adet": len(mevcut), "degismedi": True}
            except Exception:
                pass
        ad = "uyap-yedek-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".json"
        (klasor / ad).write_text(icerik, encoding="utf-8")
        for eski in sorted(klasor.glob("uyap-yedek-*.json"), reverse=True)[10:]:
            try:
                eski.unlink()
            except Exception:
                pass
        return {"ok": True, "dosya": ad, "adet": len(list(klasor.glob("uyap-yedek-*.json")))}
    except Exception as e:
        return {"ok": False, "hata": str(e)}


def _v136_arsiv_imza(k: dict) -> str:
    b = "|".join(re.sub(r"\D", "", str(x.get("tc_vkn") or "")) or str(x.get("ad") or "").strip().upper() for x in (k.get("borclular") or []) if isinstance(x, dict))
    a = k.get("v136_anahtar")
    return "#".join([b, str(k.get("takip_turu") or "").strip().upper(), str(k.get("toplam_alacak") or ""), str(k.get("para_birimi") or ""),
                     json.dumps([a.get("senetler"), a.get("ilamlar")], sort_keys=True) if isinstance(a, dict) else "", str(k.get("tarih") or "")])


def _v136_geri_yukle(veri: dict) -> dict:
    try:
        yol = _arsiv_yolu()
        mevcut = V129._arsiv_oku(yol) if hasattr(V129, "_arsiv_oku") else []
        idler = {str(k.get("id")) for k in mevcut if isinstance(k, dict)}
        imzalar = {_v136_arsiv_imza(k) for k in mevcut if isinstance(k, dict)}
        eklenen = 0
        for k in (veri.get("arsiv") or []):
            if not isinstance(k, dict):
                continue
            if (k.get("id") and str(k.get("id")) in idler) or _v136_arsiv_imza(k) in imzalar:
                continue
            yeni = V129.arsiv_ekle(yol, k)
            eklenen += 1
            idler.add(str(yeni.get("id")))
            imzalar.add(_v136_arsiv_imza(k))
        vekil_eklenen = 0
        v = veri.get("vekiller")
        liste = v.get("vekiller") if isinstance(v, dict) else v
        if isinstance(liste, list) and liste:
            once = len(V135.yukle().get("vekiller") or [])
            V135.ice_aktar({"vekiller": [_v136_anahtar_ayikla(x) for x in liste if isinstance(x, dict)]})
            vekil_eklenen = max(0, len(V135.yukle().get("vekiller") or []) - once)
        return {"ok": True, "arsiv_eklenen": eklenen, "vekil_eklenen": vekil_eklenen}
    except Exception as e:
        return {"ok": False, "hata": str(e)}

def _port_acik_mi(port: int = None) -> bool:
    import socket
    hedef = PORT if port is None else int(port)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.35)
        return s.connect_ex((HOST, hedef)) == 0


def _bos_port_bul(baslangic: int, son: int = 8799) -> int:
    if os.environ.get("UYAP_PORT") or os.environ.get("UYAP_WEB_PORT"):
        return baslangic
    for aday in range(baslangic, son + 1):
        if not _port_acik_mi(aday):
            return aday
    return baslangic


def _tarayici_acilsin_mi():
    if "--no-browser" in sys.argv:
        return False
    return str(os.environ.get("UYAP_NO_BROWSER", "")).strip().lower() not in ("1", "true", "yes", "evet")


def _gemini_ortam_esitle():
    """Kayıtlı Gemini anahtarını os.environ ile eşitler (anahtar asla loglanmaz)."""
    try:
        k = _gemini_anahtari()
        if k:
            os.environ["GEMINI_API_KEY"] = k
    except Exception:
        pass


# ==================== v1.22.0: TBK m.100 mahsup, döviz notu, 2026 DTD normalizasyonu, toplu takip ====================
def _v122_son_isle(res, form, tur):
    if not isinstance(res, dict) or not res.get("xml"):
        return res
    xml = res["xml"]
    takip = tarih_normalize(str(form.get("takip_tarihi") or "")) or datetime.now().strftime("%d/%m/%Y")
    odemeler = form.get("tbk_odemeler") or []
    if odemeler:
        try:
            xml, rapor = V122.tbk100_uygula(xml, odemeler, takip)
            if rapor:
                res["tbk100"] = rapor
        except Exception as e:
            log.warning("TBK m.100 mahsup uygulanamadı: %s", e)
    para = str(form.get("v122_doviz") or "").upper()
    otomatikDoviz132 = tur == "ilam" and "<ilam" in xml and bool(
        __import__("re").search(r'tutarTur="PRBRM(?:EUR|USD|GBP|CHF)"', xml))
    if otomatikDoviz132:
        def ilam_kuru(p):
            if p == para and V122.sayi(form.get("v122_kur")) > 0:
                return V122.sayi(form.get("v122_kur"))
            return float(V122.tcmb_kur(p, takip).get("kur") or 0)
        xml = V122.ilam_doviz_notlari_ekle(xml, ilam_kuru)
    if not otomatikDoviz132 and para in V122.DOVIZLER and tur not in ("bono", "cek", "adi"):
        kur = V122.sayi(form.get("v122_kur"))
        if kur <= 0:
            k = V122.tcmb_kur(para, takip)
            kur = float(k.get("kur") or 0)
        if kur > 0:
            xml = V122.doviz_notu_ekle(xml, para, kur)
            res["v122_doviz"] = {"para": para, "kur": kur}
    xml = V122.dtd_normalize(xml)
    res["xml"] = xml
    res["dtd_2026"] = True
    for anahtar in ("yol", "yedek"):
        try:
            if res.get(anahtar) and Path(res[anahtar]).exists():
                Path(res[anahtar]).write_text(xml, encoding="utf-8")
        except Exception:
            pass
    return res


def _v122_sar(fn, tur):
    def sarili(form, *a, **k):
        res = fn(form, *a, **k)
        try:
            t = tur
            if tur == "senet":
                t = str(((form or {}).get("senet") or {}).get("tur") or "bono")
            return _v122_son_isle(res, form or {}, t)
        except Exception as e:
            log.warning("v1.22 son işlem hatası: %s", e)
            return res
    sarili.__name__ = getattr(fn, "__name__", "sarili")
    return sarili


def _v125_sar(fn, tur):
    def sarili(form, *a, **k):
        res = fn(form, *a, **k)
        try:
            t = tur
            if tur == "senet":
                t = str(((form or {}).get("senet") or {}).get("tur") or "bono")
            res = V125.v125_uygula(res, form or {}, t)
        except Exception as e:
            log.warning("v1.25 son islem hatasi: %s", e)
        if isinstance(form, dict) and "karsi_vekil" in form:
            res = V125.karsi_vekil_uygula(res, form)
        return res
    sarili.__name__ = getattr(fn, "__name__", "sarili")
    return sarili


xml_uret = _v125_sar(_v122_sar(xml_uret, "senet"), "senet")
ilam_xml_uret_web = _v125_sar(_v122_sar(ilam_xml_uret_web, "ilam"), "ilam")
kira_xml_uret_web = _v125_sar(_v122_sar(kira_xml_uret_web, "kira"), "kira")
nafaka_xml_uret_web = _v125_sar(_v122_sar(nafaka_xml_uret_web, "nafaka"), "nafaka")
rehin_xml_uret_web = _v125_sar(_v122_sar(rehin_xml_uret_web, "rehin"), "rehin")
genel_xml_uret_web = _v125_sar(_v122_sar(genel_xml_uret_web, "genel"), "genel")


def _v122_faiz_turu(s):
    s = str(s or "").lower()
    if "ticari" in s or "avans" in s or "reeskont" in s:
        return "ticari"
    if "mevduat" in s:
        return "mevduat"
    if "yok" in s:
        return "yok"
    return "yasal"


def toplu_xml_uret_web(veri):
    satirlar = veri.get("satirlar") or []
    if not satirlar:
        return {"ok": False, "hata": "Toplu takip için satır yok"}
    takip = tarih_normalize(str(veri.get("takip_tarihi") or "")) or datetime.now().strftime("%d/%m/%Y")
    alacakli = veri.get("alacakli") or {}
    vs = str(veri.get("vekil_secim") or "")
    ortak = {"takip_tarihi": takip, "alacakli": alacakli, "borclu_vekilleri": []}
    if vs == "yok":
        ortak["vekil_secim"] = "yok"
    elif vs in U.VEKILLER:
        ortak["vekil_secim"] = vs
    else:
        ortak["vekil_secim"] = "4"
        vd = veri.get("vekil_diger") or {}
        if not vd.get("adsoyad"):
            try:
                vk = vekilleri_yukle()
                ilk = next(iter(vk.values())) if vk else {}
                vd = {"adsoyad": ((ilk.get("ad") or "") + " " + (ilk.get("soyad") or "")).strip() or ilk.get("adsoyad") or "", "tc": ilk.get("tc") or "", "buro": ilk.get("buro") or "", "adres": ilk.get("adres") or "", "il": ilk.get("il") or "", "ilce": ilk.get("ilce") or ""}
            except Exception:
                vd = {}
        ortak["vekil_diger"] = vd
    xmller, hatalar = [], []
    for i, s in enumerate(satirlar):
        tur_m = str(s.get("tur") or "").lower()
        kim = re.sub(r"\D", "", str(s.get("kimlik") or ""))
        bo = {"tip": "kurum" if len(kim) == 10 or s.get("mersis") else "kisi", "ad": s.get("ad") or "", "kimlik": kim,
              "vergi_dairesi": s.get("vd") or "", "mersis": s.get("mersis") or "", "adres": s.get("adres") or "", "il": s.get("il") or "",
              "ilce": s.get("ilce") or "", "uets": s.get("uets") or "", "rol": "borclu"}
        ft = _v122_faiz_turu(s.get("faiz_turu"))
        para = str(s.get("para") or "TL").upper()
        try:
            if "kira" in tur_m:
                f = dict(ortak, borclular=[bo], kira={"mod": "ornek7", "kira_turu": "konut_catili", "tasinmaz_adresi": s.get("adres") or "", "sozlesme_sekli": "yazili"},
                         kalemler=[{"donem": s.get("aciklama") or "Kira", "aciklama": s.get("aciklama") or "Kira", "tutar": s.get("tutar"), "faiz_turu": ft, "faiz_baslangic": s.get("faiz_bas") or "", "secili": True}])
                r = kira_xml_uret_web(f)
            elif "bono" in tur_m or "senet" in tur_m or "cek" in tur_m or "çek" in tur_m:
                st = "cek" if ("cek" in tur_m or "çek" in tur_m) else "bono"
                kur_s = ""
                if para in V122.DOVIZLER:
                    kur_s = str((V122.tcmb_kur(para, takip) or {}).get("kur") or "")
                f = dict(ortak, borclular=[bo], senet={"tur": st, "tutar": s.get("tutar"), "para": para if para in U.PARA_BIRIMLERI else "TL", "kur": kur_s, "vade": s.get("faiz_bas") or takip, "tanzim": s.get("faiz_bas") or takip})
                r = xml_uret(f)
            else:
                f = dict(ortak, borclular=[bo], genel={"belge_turu": s.get("aciklama") or "Belge", "dayanak": s.get("aciklama") or ""},
                         kalemler=[{"aciklama": s.get("aciklama") or "Asıl Alacak", "tutar": s.get("tutar"), "faiz_turu": ft, "faiz_baslangic": s.get("faiz_bas") or "", "secili": True}])
                if para in V122.DOVIZLER:
                    f["v122_doviz"] = para
                r = genel_xml_uret_web(f)
            if not r.get("ok") or not r.get("xml"):
                raise ValueError(r.get("hata") or "XML üretilemedi")
            xmller.append(r["xml"])
        except Exception as e:
            hatalar.append(f"{i + 1}. satır: {e}")
    if not xmller:
        return {"ok": False, "hata": "; ".join(hatalar) or "XML üretilemedi"}
    xml = V122.toplu_birlestir(xmller)
    CIKTI.mkdir(exist_ok=True)
    ad = f"UYAP_TOPLU_TAKIP_{len(xmller)}_dosya_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xml"
    (CIKTI / ad).write_text(xml, encoding="utf-8")
    return {"ok": True, "xml": xml, "dosya_adi": ad, "dosya_sayisi": len(xmller), "hatalar": hatalar}



def main():
    _gemini_ortam_esitle()
    secili_port = _bos_port_bul(PORT, 8799)
    url = f"http://{HOST}:{secili_port}/"
    sunucu = ThreadingHTTPServer((HOST, secili_port), Istek)
    log.info("UYAP web başladı: %s", url)
    # Her açılışta TCMB çek banka sorumluluk tutarı ve faiz tablosu arka planda canlı kontrol edilir.
    def _tcmb_acilis_kontrol():
        try:
            U.CekBankaSorumluluk.getir(yenile=True)
        except Exception as e:
            log.warning("Açılış TCMB çek limiti kontrolü başarısız: %s", e)
        try:
            U.TCMB_API.faiz_tablosu_getir(yenile=True)
        except Exception as e:
            log.warning("Açılış TCMB faiz kontrolü başarısız: %s", e)
        try:
            U.TCMB_API.gunluk_kurlari_kontrol(yenile=True)
        except Exception as e:
            log.warning("Açılış TCMB döviz kuru kontrolü başarısız: %s", e)
        try:
            IM.TcmbMevduatFaizi.getir(yenile=True)
        except Exception as e:
            log.warning("Açılış TCMB mevduat faizi kontrolü başarısız: %s", e)
    threading.Thread(target=_tcmb_acilis_kontrol, daemon=True).start()
    threading.Thread(target=lambda: guncelleme_kontrol(yenile=True), daemon=True).start()
    if _tarayici_acilsin_mi():
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        sunucu.server_close()


SAYFA = r"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>UYAP e-İcra XML Üretici</title>
<style>
:root{--bg:#f2f6fb;--kart:#ffffff;--cizgi:#d6e4f2;--yazi:#1f2f40;--soluk:#5d7186;--ana:#326ca6;--ana2:#28598a;
--yesil:#1f7a4d;--yesilb:#e6f4ec;--sari:#9a6b00;--sarib:#fff4d1;--saric:#e0b040;--kirmizi:#b42318;--kirmizib:#fdecea;--kirmizic:#e58a80;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--yazi);font-family:"Segoe UI",Arial,sans-serif;font-size:15px}
header{display:flex;align-items:center;gap:8px;padding:9px 16px;background:#fff;border-bottom:1px solid var(--cizgi);position:sticky;top:0;z-index:20;flex-wrap:wrap}
header h1{font-size:18px;margin:0;color:var(--ana);flex:0 0 auto;display:flex;align-items:center;gap:7px}
.surumRozet{background:#eaf2fb;border:1px solid #b9d2ea;color:var(--ana);border-radius:999px;padding:2px 9px;font-size:12px;font-weight:700}
.rozet{background:#eaf2fb;border:1px solid var(--cizgi);border-radius:20px;padding:4px 10px;font-size:12px;color:#3b5068}
.rozetBtn{border-radius:20px;padding:4px 10px;font-size:12px;font-weight:600;cursor:pointer;border:1px solid var(--cizgi);background:#eaf2fb;color:#3b5068}
.rozetBtn.aktif{background:var(--yesilb);border-color:#7fbf9c;color:var(--yesil)}
.rozetBtn.kapali{background:var(--kirmizib);border-color:var(--kirmizic);color:var(--kirmizi)}
.ayarBtn{background:#eaf2fb;border:1.5px solid var(--ana);color:var(--ana);font-weight:600;padding:5px 10px;font-size:13px;border-radius:8px;cursor:pointer}
.ayarBtn:hover{background:#dceaf9}
.ustSekmeBar{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px;padding:10px 12px;background:#fff;border:1px solid var(--cizgi);border-radius:12px;box-shadow:0 1px 3px rgba(0,0,0,.04)}
.ustSekmeBar button{flex:1;min-width:145px;padding:9px 11px;font-weight:600;font-size:13.5px;border:2px solid var(--cizgi);background:#ffffff;border-radius:10px;cursor:pointer;transition:.12s;color:var(--yazi)}
.ustSekmeBar button:hover{border-color:var(--ana2);background:#eef5fc}
.ustSekmeBar button.aktif{border-color:var(--ana);background:#eaf2fb;color:var(--ana);box-shadow:0 0 0 1px rgba(50,108,166,.15)}
.bosluk{flex:1}
button{font:inherit;cursor:pointer;border-radius:8px;border:1px solid var(--cizgi);background:#fff;padding:7px 13px}
button:hover{background:#f3f8fd}
button.ana{background:var(--ana);color:#fff;border-color:var(--ana);font-size:17px;padding:13px 22px;font-weight:600}
button.ana:hover{background:var(--ana2)}
button.ana:disabled{opacity:.6;cursor:wait}
main{max-width:1500px;margin:0 auto;padding:18px 22px 60px}
#birak{border:3px dashed #b9d2ea;border-radius:16px;background:var(--kart);padding:34px;text-align:center;transition:.15s;cursor:pointer}
#birak.uzerinde{border-color:var(--ana);background:#eaf2fb}
#birak h2{margin:0 0 6px;font-size:22px}
#birak p{margin:4px 0;color:var(--soluk)}
#calisma{display:none;grid-template-columns:minmax(340px,44%) 1fr;gap:18px;margin-top:18px}
#sol{position:sticky;top:70px;align-self:start;background:var(--kart);border:1px solid var(--cizgi);border-radius:12px;padding:10px}
#sol .arac{display:flex;gap:8px;align-items:center;margin-bottom:8px;flex-wrap:wrap}
#sol.birakUzerinde{outline:3px dashed #1f6fb2;outline-offset:3px;background:#eaf2fb}
#onizlemeKutu{overflow:auto;max-height:calc(100vh - 140px);background:#eee;border-radius:8px;text-align:center}
#onizlemeKutu img{width:100%;display:block}
.kart{background:var(--kart);border:1px solid var(--cizgi);border-radius:12px;padding:14px 16px;margin-bottom:14px}
.kart h3{margin:0 0 10px;font-size:17px;color:var(--ana);display:flex;align-items:center;gap:8px}
.izgara{display:grid;grid-template-columns:repeat(3,1fr);gap:10px 12px}
.izgara .genis{grid-column:span 3}
.alan label{display:flex;justify-content:space-between;align-items:center;font-size:13px;color:#3b5068;margin-bottom:3px;gap:6px}
.alan input,.alan select{width:100%;font:inherit;padding:7px 9px;border:1.5px solid #c9dcf0;border-radius:7px;background:#fff}
.alan .neden{font-size:12px;margin-top:3px;display:none}
.alan.kesin input,.alan.kesin select{border-color:#7fbf9c;background:#fbfffc}
.alan.supheli input,.alan.supheli select{border-color:var(--saric);background:var(--sarib)}
.alan.supheli .neden{display:block;color:var(--sari)}
.alan.okunamadi input,.alan.okunamadi select{border-color:var(--kirmizic);background:var(--kirmizib)}
.alan.okunamadi .neden{display:block;color:var(--kirmizi);font-weight:600}
.alan.elle input,.alan.elle select{border-color:#7a9cc6;background:#f5f9ff}
.durum{font-size:11px;border-radius:10px;padding:1px 7px;white-space:nowrap}
.durum.kesin{background:var(--yesilb);color:var(--yesil)}
.durum.supheli{background:var(--sarib);color:var(--sari);border:1px solid var(--saric)}
.durum.okunamadi{background:var(--kirmizib);color:var(--kirmizi);border:1px solid var(--kirmizic)}
.durum.elle{background:#e8f0fb;color:#2d5586}
.onayla{font-size:11px;padding:1px 6px;margin-left:4px;cursor:pointer;border:1px solid #1f7a4d;background:#e6f4ec;color:#14532d;border-radius:6px;font-weight:700}
.durum.onaylandi{background:#e6f4ec;color:#14532d;border:1px solid #7fbf9c}
.alan.onaylandi input,.alan.onaylandi select{border-color:#7fbf9c;background:#fbfffc}
.alan-onaylandi input,.alan-onaylandi select{border-color:#7fbf9c !important;background:#fbfffc !important}
#uyariKutu{display:none;border-radius:10px;padding:11px 14px;margin-bottom:14px;border:1px solid}
#uyariKutu.kotu{display:block;background:var(--kirmizib);border-color:var(--kirmizic);color:#7a1a12}
#uyariKutu.orta{display:block;background:var(--sarib);border-color:var(--saric);color:#6b4a00}
#uyariKutu.iyi{display:block;background:var(--yesilb);border-color:#7fbf9c;color:#155c39}
#uyariKutu ul{margin:6px 0 0 18px;padding:0}
#uyariKutu a{color:inherit;cursor:pointer;text-decoration:underline}
.vekiller{display:flex;gap:8px;flex-wrap:wrap}
.vekiller label{border:1.5px solid var(--cizgi);border-radius:8px;padding:7px 12px;cursor:pointer;background:#fff}
.vekiller input{margin-right:6px}
.vekiller label.secili{border-color:var(--ana);background:#eaf2fb;font-weight:600}
.borcluKart{border:1px solid var(--cizgi);border-radius:10px;padding:10px 12px;margin-bottom:10px;background:#fff}
.borcluKart .bas{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;font-weight:600}
.kucuk{font-size:12px;color:var(--soluk)}
#sonuc{display:none;margin-top:12px;padding:12px 14px;border-radius:10px;background:var(--yesilb);border:1px solid #7fbf9c}
#sonuc.hata{background:var(--kirmizib);border-color:var(--kirmizic)}
#yukleniyor{display:none;position:fixed;inset:0;background:rgba(255,255,255,.7);z-index:50;align-items:center;justify-content:center;flex-direction:column;gap:14px;font-size:20px}
.donen{width:54px;height:54px;border:6px solid #d6e4f2;border-top-color:var(--ana);border-radius:50%;animation:d 1s linear infinite}
@keyframes d{to{transform:rotate(360deg)}}
#digerVekil{display:none;margin-top:10px}
.ipucu{font-size:12px;color:var(--soluk);margin-top:4px}
.ibanKutu{display:grid;grid-template-columns:1.2fr 1fr;gap:12px;margin-top:12px;padding-top:12px;border-top:1px dashed var(--cizgi)}
.ibanSatir{display:flex;gap:6px;align-items:center}
.ibanSatir select{flex:1;font:inherit;padding:7px 9px;border:1.5px solid #c9dcf0;border-radius:7px;background:#fff}
#ibanGiris{font-family:Consolas,"Courier New",monospace;letter-spacing:.5px}
.mersisUnvanUyari{display:none;margin-top:5px;padding:6px 8px;border:1px solid var(--saric);background:var(--sarib);color:var(--sari);border-radius:6px;font-size:12.5px;font-weight:600}
.mersisUnvanUyari button{margin-top:5px;font-size:12px;padding:3px 8px}
.toplamOzet{margin-top:10px;padding:8px 10px;border:1px solid #c9dcf0;border-radius:8px;background:#f5f9fd;font-size:13px}
.bonoKart{border:1px solid var(--cizgi);border-radius:10px;padding:10px 12px;margin-top:10px;background:#fff}
.bonoKart .bas{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;font-weight:600}
.evrakSekme{display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap}
.evrakSekme button{flex:1;min-width:160px;padding:10px 14px;font-weight:600;border:2px solid var(--cizgi);background:#fff;border-radius:10px;transition:.12s}
.evrakSekme button.aktif{border-color:var(--ana);background:#eaf2fb;color:var(--ana)}
.cekAlan{display:none}
.cekBankaPanel{display:none;border:1.5px solid #b9d2ea;border-radius:10px;background:#f7fbff;padding:10px 12px;margin:10px 0}
.cekBankaPanel .secenekler{display:flex;gap:8px;flex-wrap:wrap;margin:6px 0}
.cekBankaPanel .secenekler label{border:1.5px solid var(--cizgi);border-radius:18px;padding:5px 11px;background:#fff;cursor:pointer;font-size:13px}
.cekBankaPanel .secenekler label.secili{border-color:var(--ana);background:#eaf2fb;font-weight:600}
.cekBankaPanel .ikili{display:grid;grid-template-columns:repeat(3,1fr);gap:10px 12px;margin-top:6px}
.cekBankaHata{display:none;color:var(--kirmizi);font-weight:600;font-size:12.5px;margin-top:5px}
.cekBilgiKutu{display:none;background:#fff8eb;border:1px solid #e6c27a;border-radius:9px;padding:10px 12px;margin:10px 0;font-size:12.5px;color:#5a3e00;line-height:1.45}
.cekBilgiKutu b{color:#3d2800}
.cekCirantaUyari{display:none;background:#fdecea;border:1px solid #d98276;border-radius:8px;padding:8px 10px;margin-top:8px;font-size:12.5px;color:#7a1a12}
.sifatKutu{margin:4px 0 10px;padding:8px 10px;border:1px solid #c9dcf0;border-radius:8px;background:#f5f9fd;font-size:13px}
.sifatKutu label{margin-left:12px;cursor:pointer}
.hamilBanner{margin-top:8px;padding:7px 9px;border:1px solid #7a9cc6;background:#f5f9ff;border-radius:6px;font-weight:600}
.cirantaUyari{margin-top:8px;padding:7px 9px;border:1px solid var(--saric);background:var(--sarib);color:var(--sari);border-radius:6px;font-weight:600}
.sifatKutu button{margin-left:8px;font-size:12px;padding:3px 8px}
.vekaletKutu{margin:8px 0 10px;padding:8px 10px;border:1px dashed #7a9cc6;border-radius:8px;background:#f5f9ff;font-size:13px}
.vekaletKutu summary{cursor:pointer}
.vekaletSatir{display:flex;gap:8px;align-items:center;flex-wrap:wrap}

.ilamKesUyari{display:none;background:#fdecea;border:2px solid #b42318;border-radius:10px;padding:14px 16px;margin:10px 0;color:#7a1610}
.ilamKesUyari h4{margin:0 0 6px;font-size:16px;color:#b42318}
.ilamTarafSec{display:flex;gap:10px;flex-wrap:wrap;margin:10px 0}
.ilamTarafSec button{flex:1;min-width:210px;padding:10px 14px;font-weight:600;border:2px solid var(--cizgi)}
.ilamTarafSec button.aktif{background:var(--ana);color:#fff;border-color:var(--ana)}
.ilamTablo{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}
.ilamTablo th,.ilamTablo td{border:1px solid var(--cizgi);padding:6px;text-align:left;vertical-align:middle}
.ilamTablo th{background:#eaf2fb}
.ilamTablo input,.ilamTablo select{width:100%;padding:5px 6px;font-size:13px;border:1px solid var(--cizgi);border-radius:6px}
.ilamOzetKutu{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin:12px 0}
.ilamOzetKart{background:#f5f9fd;border:1px solid var(--cizgi);border-radius:8px;padding:10px 12px}
.ilamOzetKart.ana{background:#e6f4ec;border-color:#1f7a4d}
.ilamBilgiKutu{background:#f4f4f6;border:1px solid #d4d4d8;border-radius:8px;padding:10px 12px;margin-top:10px;font-size:13px;color:#3f3f46}
.ilamKarsiKutu{background:#fff8e6;border:1px solid #e0b040;border-radius:8px;padding:10px 12px;margin-top:10px;font-size:13px;color:#6b4e00}

.alan-okunamadi input, .alan-okunamadi select, .alan-okunamadi textarea{border:2px solid #b42318 !important;background:#fff5f5 !important}
.okunamadi-rozet{display:inline-block;margin-left:6px;padding:1px 6px;border-radius:4px;background:#fdecea;color:#b42318;font-size:11px;font-weight:700}
.eksikKutu{background:#fff8e6;border:2px solid #d97706;border-radius:10px;padding:10px 12px;margin:10px 0;font-size:13px;color:#78350f}
.eksikKutu h4{margin:0 0 6px 0;color:#b45309;font-size:14px}
.ekUyariKirmizi{background:#fdecea;border:2px solid #b42318;border-radius:10px;padding:10px 12px;margin:8px 0;color:#7a1610;font-size:13px}
.ekUyariSari{background:#fff8e6;border:1px solid #d97706;border-radius:8px;padding:8px 10px;margin:6px 0;color:#78350f;font-size:13px}
.ekUyariBilgi{background:#eef6ff;border:1px solid #2563eb;border-radius:8px;padding:8px 10px;margin:6px 0;color:#1e3a8a;font-size:13px}
.secimBar{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.secimBar button{padding:8px 12px;border:1px solid #c5dbf0;background:#fff;border-radius:8px;cursor:pointer;font-weight:600;font-size:13px}
.secimBar button.aktif{background:#1d4ed8;color:#fff;border-color:#1d4ed8}
.modalArka{position:fixed;inset:0;background:rgba(15,23,42,.62);z-index:9999;display:none;align-items:center;justify-content:center;padding:16px}
.modalKutu{background:#fff;border-radius:14px;max-width:860px;width:100%;max-height:90vh;overflow:auto;padding:20px;box-shadow:0 20px 50px rgba(0,0,0,.35)}
.modalBaslik{display:flex;align-items:center;justify-content:space-between;border-bottom:2px solid #e5e7eb;padding-bottom:10px;margin-bottom:14px}
.onizlemeBolum{border:1px solid #e5e7eb;border-radius:10px;padding:12px;margin-bottom:10px;background:#fafafa}
.onizlemeBolum h4{margin:0 0 8px 0;font-size:14px;color:#1e3a8a}
.onizlemeTablo{width:100%;border-collapse:collapse;font-size:13px}
.onizlemeTablo th,.onizlemeTablo td{border-bottom:1px solid #e5e7eb;padding:6px 8px;text-align:left}
.onizlemeTablo th{background:#f1f5f9;font-weight:700}


/* ===== v1.6.0: Yumuşak mavi tema ===== */
:root{--bg:#f2f6fb;--arka:#f2f6fb;--kart:#ffffff;--cizgi:#d6e4f2;--yazi:#1f2f40;--soluk:#5d7186;--ana:#326ca6;--ana2:#28598a;--anaAcik:#eaf2fb;--mavi1:#2c5d8f;--mavi2:#3d75ab;}
body{background:var(--bg);color:var(--yazi)}
header{background:linear-gradient(135deg,var(--mavi1) 0%,var(--mavi2) 100%);color:#fff;border-bottom:none;padding:12px 22px;gap:10px;flex-wrap:nowrap;box-shadow:0 2px 10px rgba(36,82,130,.18)}
.baslikBlok{display:flex;flex-direction:column;gap:2px;min-width:0;flex:0 1 auto}
header h1{color:#fff;font-size:20px;font-weight:700;letter-spacing:.1px;white-space:nowrap}
header .altBaslik{font-size:12px;color:rgba(255,255,255,.9);white-space:nowrap}
.surumRozet{background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.42);color:#fff;border-radius:999px;padding:2px 9px;font-size:12px;font-weight:700}
header .rozet{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.38);color:#fff;backdrop-filter:blur(6px);white-space:nowrap;max-width:360px;overflow:hidden;text-overflow:ellipsis}
header .rozetBtn{background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.42);color:#fff;backdrop-filter:blur(6px);white-space:nowrap}
header .rozetBtn.aktif{background:rgba(214,245,226,.92);border-color:#b8dfc8;color:#155c39}
header .rozetBtn.kapali{background:rgba(255,236,232,.92);border-color:#f0b4ac;color:#9b1c13}
header .ayarBtn,header .yeniBtn{background:rgba(255,255,255,.14);border:1.5px solid rgba(255,255,255,.6);color:#fff;font-weight:600;padding:7px 13px;font-size:13px;border-radius:10px;cursor:pointer;white-space:nowrap;transition:.15s;backdrop-filter:blur(6px)}
header .ayarBtn:hover,header .yeniBtn:hover{background:rgba(255,255,255,.28)}
.gizlilikSerit{max-width:1180px;margin:16px auto 0;background:#eaf6f4;color:#1b5e54;border:1px solid #b8e2dc;border-radius:12px;padding:9px 14px;font-size:13px;line-height:1.45}
main{max-width:1224px;padding:14px 22px 60px}
.sekmeKart{background:var(--kart);border:1px solid var(--cizgi);border-radius:16px;padding:14px 16px 16px;margin-bottom:16px;box-shadow:0 2px 8px rgba(36,82,130,.07)}
.sekmeKartBaslik{margin:0 0 10px;font-size:15px;color:#224b75;font-weight:700}
.ustSekmeBar{display:grid;grid-template-columns:repeat(7,1fr);gap:8px;margin:0;padding:0;background:transparent;border:none;border-radius:0;box-shadow:none}
.ustSekmeBar button{flex:none;min-width:0;min-height:46px;padding:10px 6px;font-weight:600;font-size:14px;border:1.5px solid #d0e0f0;background:#fff;color:var(--yazi);border-radius:11px;cursor:pointer;transition:transform .12s,box-shadow .12s,border-color .12s,background .12s;white-space:nowrap}
.ustSekmeBar button:hover{border-color:#8fb7de;background:#eef5fc;transform:translateY(-1px);box-shadow:0 3px 8px rgba(36,82,130,.10)}
.ustSekmeBar button.aktif,.ustSekmeBar button.aktif:hover{background:#326ca6;color:#fff;border-color:#326ca6;box-shadow:0 3px 10px rgba(50,108,166,.25);transform:none}
#birak{border:2.5px dashed #8fb7de;border-radius:16px;background:#f7fbff;padding:38px 28px 30px;text-align:center;box-shadow:0 2px 8px rgba(36,82,130,.07)}
#birak.uzerinde{border-color:#326ca6;background:#edf5fe}
#birak .birakIkon{font-size:40px;line-height:1;margin-bottom:10px}
#birak h2{margin:0 0 4px;font-size:22px;color:#224b75;font-weight:700}
#birak .birakAlt{color:#3b5878;font-size:14px;font-weight:600;margin-bottom:6px}
#birak p{margin:4px 0;color:var(--soluk);font-size:13.5px}
#birak .elleBaslik{margin-top:18px;padding-top:14px;border-top:1px dashed #c5dbf0;font-size:15px;color:#224b75;font-weight:700;letter-spacing:.2px}
#birak .elleBtnler button{background:#eaf2fb;border:1px solid #c5dbf0;color:#1f4973;border-radius:10px;padding:8px 14px;font-weight:600;font-size:13.5px;transition:.12s}
#birak .elleBtnler button:hover{background:#dceaf9;border-color:#8fb7de;color:#1a3f66}
.kart,#sol{background:var(--kart);border-color:var(--cizgi)}
.kart{border-radius:16px;box-shadow:0 2px 8px rgba(36,82,130,.07)}
#sol{border-radius:16px}
button{border-radius:10px;background:#ffffff;border-color:#d0e0f0}
button:hover{background:#eef5fc}
button.ana{background:var(--ana);color:#fff;border-color:var(--ana);border-radius:11px}
button.ana:hover{background:var(--ana2)}
#onizlemeOnaylaBtn{background:#1f7a4d!important;border-color:#1f7a4d!important;color:#fff!important}
#onizlemeOnaylaBtn:hover{background:#186640!important}
.alan label{color:#3b5068}
.alan input,.alan select,.ibanSatir select,.modalKutu input,.modalKutu select{border-color:#c9dcf0}
.alan input:focus,.alan select:focus,.modalKutu input:focus,.modalKutu select:focus,.modalKutu textarea:focus{outline:none;border-color:#326ca6;box-shadow:0 0 0 3px rgba(50,108,166,.18)}
.vekiller label.secili,.evrakSekme button.aktif,.cekBankaPanel .secenekler label.secili{border-color:var(--ana);background:#eaf2fb;color:#1f4973}
.evrakSekme button{border-color:#d0e0f0}
.cekBankaPanel{border-color:#c5dbf0;background:#f7fbff}
.toplamOzet,.sifatKutu{border-color:#d6e4f2;background:#f5f9fd}
.ilamTablo th{background:#eaf2fb;color:#1f4973}
.ilamOzetKart{background:#f5f9fd}
.secimBar button{border-color:#c5dbf0}
.donen{border-color:#d6e4f2;border-top-color:var(--ana)}
.modalArka{background:rgba(24,48,76,.5)}
.modalKutu{background:#ffffff;border:1px solid var(--cizgi);border-radius:16px;box-shadow:0 20px 50px rgba(24,48,76,.3)}
.modalBaslik{border-bottom:2px solid #d6e4f2;background:linear-gradient(135deg,#eaf2fb 0%,#f7fbff 100%);margin:-20px -20px 14px;padding:14px 20px 12px;border-radius:16px 16px 0 0}
.modalBaslik h3{color:#224b75!important}
.onizlemeBolum{border:1px solid var(--cizgi);border-radius:12px;background:#f7fbff}
.onizlemeBolum h4{color:#224b75}
.onizlemeTablo th{background:#eaf2fb;color:#1f4973}
.onizlemeTablo th,.onizlemeTablo td{border-bottom:1px solid var(--cizgi)}
.modalKutu input,.modalKutu select{border-radius:9px}

.yukleAksiyonSatir{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin:14px 0 8px}
.yukleAksiyonBtn{display:inline-flex;align-items:center;gap:7px;padding:10px 16px;border-radius:10px;border:1.5px solid #9ec2e6;background:#ffffff;color:#1f4973;font-size:14.5px;font-weight:700;cursor:pointer;box-shadow:0 1px 4px rgba(40,89,138,.08);transition:all .15s}
.yukleAksiyonBtn:hover{background:#eaf2fb;border-color:#326ca6;transform:translateY(-1px)}
.kuyrukPanel{margin:12px auto 6px;max-width:780px;background:#ffffff;border:1.5px solid #c5dbf0;border-radius:12px;padding:12px 14px;text-align:left}
.kuyrukUst{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px;font-size:13.5px;font-weight:700;color:#1f4973}
.kuyrukTemizleBtn{background:none;border:none;color:#b42318;font-size:12.5px;font-weight:700;cursor:pointer;text-decoration:underline;padding:2px 6px}
.kuyrukGrid{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:10px}
.kuyrukChip{display:flex;align-items:center;gap:8px;background:#f7fbff;border:1px solid #c5dbf0;border-radius:9px;padding:5px 8px 5px 5px;max-width:250px}
.kuyrukThumb{width:38px;height:38px;border-radius:6px;object-fit:cover;border:1px solid #d6e4f2;flex-shrink:0}
.kuyrukPdfRozet{width:38px;height:38px;border-radius:6px;background:#fdecea;color:#b42318;border:1px solid #f5c2be;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:11.5px;flex-shrink:0}
.kuyrukBilgi{min-width:0;overflow:hidden}
.kuyrukAd{font-size:12.5px;font-weight:700;color:#1f2f40;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:155px}
.kuyrukBoyut{font-size:11px;color:#5d7186}
.kuyrukSil{border:none;background:#fdecea;color:#b42318;width:24px;height:24px;border-radius:50%;font-weight:800;cursor:pointer;flex-shrink:0;font-size:12px}
.kuyrukOkuBtn{width:100%;padding:11px 16px;border:none;border-radius:10px;background:linear-gradient(135deg,#326ca6 0%,#28598a 100%);color:#fff;font-size:15px;font-weight:700;cursor:pointer;box-shadow:0 2px 8px rgba(40,89,138,.2)}
.kuyrukOkuBtn:hover{filter:brightness(1.06)}
.sekmeYukleKutu{border:2px dashed #8fb7de;border-radius:12px;padding:10px 12px;background:#f7fbff;margin:4px 0 10px;transition:background .15s,border-color .15s}
.sekmeYukleKutu.uzerinde{border-color:#1f6fb2;background:#e3effb;box-shadow:0 0 0 3px rgba(31,111,178,.18)}
.sekmeYukleBaslik{font-size:13.5px;font-weight:700;color:#224b75;text-align:center}
.sekmeYukleIpucu{font-size:12px;color:#3b5878;text-align:center;margin-top:2px}
.sekmeYukleKutu .yukleAksiyonSatir{margin:8px 0 4px}
.sekmeYukleKutu .yukleAksiyonBtn{padding:8px 13px;font-size:13.5px}
.sekmeKuyrukPanel{margin:8px 0 2px;max-width:none}

.vekaletUstKart{background:linear-gradient(180deg,#ffffff 0%,#f7fbff 100%);border:1.5px solid #b8d3ec;border-radius:14px;padding:12px 16px;margin-bottom:14px;box-shadow:0 2px 10px rgba(40,89,138,.06)}
.vekaletUstKart>summary{list-style:none;cursor:pointer;display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:15px;font-weight:700;color:#1f4973}
.vekaletUstKart>summary::-webkit-details-marker{display:none}
.vekDurumRozet{background:#eaf2fb;color:#28598a;border:1px solid #c5dbf0;border-radius:99px;padding:3px 10px;font-size:12px;font-weight:700}
.vekDurumRozet.ok{background:#e6f4ec;color:#1f7a4d;border-color:#b8dfc8}
.vekBannerOk{margin-top:10px;padding:10px 12px;border-radius:10px;background:#e6f4ec;border:1px solid #b8dfc8;color:#165b38;font-size:13.5px;line-height:1.45}
.vekBannerUyari{margin-top:8px;padding:9px 12px;border-radius:10px;background:#fff4d1;border:1px solid #e0b040;color:#7a5300;font-size:13px;line-height:1.45}
.vekBannerHata{margin-top:10px;padding:9px 12px;border-radius:10px;background:#fdecea;border:1px solid #e58a80;color:#b42318;font-size:13px}
#kameraModal .modalKutu{max-width:560px;text-align:center}
#kameraVideo{width:100%;max-height:360px;background:#0f1f30;border-radius:10px;object-fit:cover}

@media (max-width:1100px){header{flex-wrap:wrap}.ustSekmeBar{grid-template-columns:repeat(4,1fr)}}
</style>
<style>
.kurulumRehber{box-sizing:border-box;max-width:100%;margin:0 0 14px;padding:12px 14px;background:#eef6ff;border:1.5px solid #b9d3ee;border-left:5px solid #d9a441;border-radius:10px;color:#24364a;font-size:14px;line-height:1.5;text-align:left;overflow-wrap:anywhere}
.kurulumRehber>summary{display:list-item;list-style:disclosure-closed inside;cursor:pointer;font-weight:700;color:#204c78;font-size:15px}
.kurulumRehber[open]>summary{list-style-type:disclosure-open}
.kurulumRehber .kurulumBaslik{font-size:17px;font-weight:800;margin:12px 0 8px;color:#704600}
.kurulumRehber .kurulumUyari{background:#fff4d6;border:1px solid #e8cc8c;border-radius:7px;padding:9px 11px;color:#633f00}
.kurulumRehber .kurulumUyari p{margin:0 0 5px}
.kurulumRehber .kurulumUyari p:last-child{margin:0}
.kurulumRehber ol{margin:10px 0;padding-left:24px;list-style:decimal}
.kurulumRehber li{margin:5px 0;padding-left:3px}
.kurulumRehber a{color:#1559a6;text-decoration:underline;font-weight:700}
.kurulumRehber code{background:#fff;padding:1px 4px;border-radius:4px;color:#24364a}
.kurulumRehber .kurulumSon{margin:8px 0 0}
.kurulumRehberAyar{margin-top:10px;margin-bottom:0}
</style>
</head>
<body>
<header>
  <div class="baslikBlok">
    <h1>UYAP-XML Kolay İcra Takip <span class="surumRozet" id="surumRozet">v1.40.1</span></h1>
    <div class="altBaslik">Bono, Çek, İlam, Kira, Nafaka, Genel Haciz &amp; İpotek &amp; Rehin · 2026 UYAP Şeması · <span id="altSurum">v1.36.0</span></div>
  </div>
  <span class="bosluk"></span>
  <span class="rozet camRozet" id="faizRozet">TCMB faiz oranları yükleniyor…</span>
  <button type="button" class="rozetBtn kapali" id="geminiRozet" onclick="ayarlarAc()" title="Gemini ve Çapraz Teyit API anahtarlarını ayarla">Gemini kontrol ediliyor…</button>
  <button type="button" class="ayarBtn" id="ayarlarBtn" onclick="ayarlarAc()">⚙️ Ayarlar / Vekil / API</button>
  <button type="button" class="yeniBtn" id="yeniBelgeBtn" onclick="yeniBelge()">Yeni Belge</button>
</header>
<div class="gizlilikSerit" id="gizlilikSerit">🔒 <b>%100 Bilgisayarınızda Çalışır:</b> Müvekkil, TC/VKN, IBAN ve XML verileri hiçbir sunucuya gönderilmez; tamamen kendi cihazınızda işlenir.</div>
<div id="guncellemeBanner" style="display:none;background:#fff4d1;border-bottom:1px solid #e0b040;padding:10px 22px;font-size:15px;color:#5a4300"></div>
<main>
<details id="kurulumRehber" class="kurulumRehber" data-kurulum-rehber open>
<summary>📖 MUTLAKA BENİ OKU! İlk Kurulum ve Ücretsiz Gemini Anahtarı Nasıl Alınır?</summary>
<div class="kurulumBaslik">⚠️ MUTLAKA BENİ OKU!</div>
<div class="kurulumUyari"><p><strong>Gemini API anahtarı girilmeden İlam (Mahkeme Kararı), fotoğraf veya taranmış PDF belgelerinin okunması mümkün değildir!</strong></p><p>Program elle veri girişiyle de XML üretebilir; ancak fotoğraf/PDF'den otomatik okuma ve yapay zekâ XML kontrolü için ücretsiz Gemini anahtarı şarttır.</p></div>
<ol>
<li><strong>Siteyi aç:</strong> <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer">aistudio.google.com/apikey</a> adresine tıkla (tamamen Google'ın kendi resmi ve ücretsiz sayfasıdır, kredi kartı istemez).</li>
<li><strong>Gmail ile gir:</strong> Normal Gmail (Google) hesabınla giriş yap.</li>
<li><strong>Anahtar oluştur:</strong> Ekrandaki mavi <strong>"Create API key"</strong> (API anahtarı oluştur) düğmesine bas.</li>
<li><strong>Kopyala:</strong> Ekranda <strong><code>AIza...</code></strong> diye başlayan uzun bir şifre çıkacak. Yanındaki <strong>"Copy"</strong> (Kopyala) düğmesine bas.</li>
<li><strong>Programa yapıştır:</strong> Bu programda sağ üstteki <strong>⚙️ Ayarlar / Vekil / API</strong> (mobilde <strong>⚙️ Ayarlar</strong>) düğmesine bas → <strong>Gemini API Anahtarı</strong> kutusuna yapıştır → <strong>Kaydet</strong> de.</li>
</ol>
<p style="margin-top:8px;padding:8px 10px;background:#eef6ff;border-left:4px solid #1d4ed8;border-radius:6px;font-size:13px"><b>🛡️ Gizlilik, Maskeleme ve Yapay Zekâsız Mod (v1.30):</b> UDF ve metinli PDF belgeleri önce bilgisayarınızda yerelde okunur. UDF ve metinli PDF'lerde tespit edilen kişi, şirket ve avukat adları ile TC, VKN, MERSİS, IBAN, telefon ve adres bilgileri yapay zekâya gönderilmeden önce cihazda maskelenir; yanıt dönünce yerelde geri yüklenir. Metin katmanı bulunan PDF sayfalarının görüntüsü gönderilmez. Fotoğraf ve taranmış belgeler maskelenmeden görüntü olarak gönderilir. Metinde etiketsiz geçen veya tespit edilemeyen adlar maskelenemeyebilir. Hiçbir verinin dışarı gönderilmesini istemiyorsanız Ayarlar veya üst çubuktan <b>Yapay Zekâsız Mod</b>u açabilirsiniz.</p>
<p class="kurulumSon"><em>Hepsi bu kadar! Sadece 1 kez yaparsın, bilgisayarında/telefonunda saklanır ve yeni sürümlerde bile tekrar sormaz. Anahtarın kimseyle paylaşılmaz, sadece kendi cihazından doğrudan Google'a gider.</em></p>
</details>
  <section class="sekmeKart" id="sekmeKart">
  <h2 class="sekmeKartBaslik">1. Takip Türünü Seçin</h2>
  <nav class="ustSekmeBar" id="evrakSekme" aria-label="Takip Türleri">
    <button type="button" data-evrak="bono" class="aktif" onclick="ustSekmeSec('bono')">Bono</button>
    <button type="button" data-evrak="cek" onclick="ustSekmeSec('cek')">Çek</button>
    <button type="button" data-evrak="adi" onclick="ustSekmeSec('adi')">Adi Senet</button>
    <button type="button" data-evrak="ilam" onclick="ustSekmeSec('ilam')">⚖️ İlam</button>
    <button type="button" data-evrak="kira" onclick="ustSekmeSec('kira')">🏠 Kira &amp; Tahliye</button>
    <button type="button" data-evrak="nafaka" onclick="ustSekmeSec('nafaka')">👨‍👩‍👧 Nafaka / ADM</button>
    <button type="button" data-evrak="genel" onclick="ustSekmeSec('genel')">📄 Genel Haciz (7)</button>
    <button type="button" data-evrak="rehin" onclick="ustSekmeSec('rehin')">🏠 İpotek &amp; Rehin</button>
  </nav>
  </section>

  <details class="vekaletUstKart" id="ustVekaletKart">
    <summary>
      <span>📜 Vekaletname Ekle (Müvekkil / Alacaklı Bilgileri)</span>
      <span class="vekDurumRozet" id="ustVekRozet">İsteğe Bağlı · Tüm 7 Sekmede Geçerli</span>
    </summary>
    <div class="kucuk" style="margin:8px 0 6px;line-height:1.45">
      Vekaletnamenin 1 veya birden fazla sayfasını fotoğraf, anlık kamera veya PDF olarak ekleyin. Yalnızca <b>müvekkil (alacaklı)</b> bilgileri okunur ve seçtiğiniz tüm takip sekmelerindeki alacaklı alanlarına otomatik doldurulur; okunamayan yerler tahmin edilmeden uyarılır.
    </div>
    <div class="yukleAksiyonSatir" style="justify-content:flex-start;margin:8px 0">
      <button type="button" class="yukleAksiyonBtn" onclick="kameraAc('vekalet')">📷 Kamera ile Çek</button>
      <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('ustVekFoto').click()">🖼️ Fotoğraf Ekle</button>
      <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('ustVekPdf').click()">📄 PDF Ekle</button>
    </div>
    <input type="file" id="ustVekFoto" accept="image/*" multiple style="display:none">
    <input type="file" id="ustVekPdf" accept="application/pdf,.pdf" multiple style="display:none">
    <div class="kuyrukPanel" id="ustVekKuyrukPanel" style="display:none;max-width:100%">
      <div class="kuyrukUst">
        <span id="ustVekKuyrukSayi">Eklenen Vekaletname (0)</span>
        <button type="button" class="kuyrukTemizleBtn" onclick="kuyrukTemizleMasa('vekalet')">Listeyi Temizle</button>
      </div>
      <div class="kuyrukGrid" id="ustVekKuyrukGrid"></div>
      <button type="button" class="kuyrukOkuBtn" id="ustVekOkuBtn" onclick="ustVekaletnameOku()">📜 Vekaletnameden Müvekkil Bilgilerini Oku (0 dosya)</button>
    </div>
    <div id="ustVekDurum"></div>
  </details>

  <div id="birak">
    <div class="birakIkon" aria-hidden="true">📄</div>
    <h2>Çoklu Fotoğraf &amp; PDF Ekleyin veya Sürükleyin</h2>
    <div class="birakAlt">Bono, Çek, İlam, Kira Sözleşmesi, Nafaka Kararı veya Fatura · Birden fazla fotoğraf ve PDF birlikte eklenebilir · 25 sayfaya kadar fotoğraf veya PDF'yi toplu sürükleyip bırakabilirsiniz</div>
    <div class="yukleAksiyonSatir" onclick="event.stopPropagation()">
      <button type="button" class="yukleAksiyonBtn" onclick="kameraAc('ana')">📷 Kamera ile Çek</button>
      <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('dosyaFoto').click()">🖼️ Fotoğraf Ekle</button>
      <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('dosyaPdf').click()">📄 PDF Ekle</button>
    </div>
    <div class="kuyrukPanel" id="anaKuyrukPanel" style="display:none" onclick="event.stopPropagation()">
      <div class="kuyrukUst">
        <span id="anaKuyrukSayi">Eklenen Belgeler (0)</span>
        <button type="button" class="kuyrukTemizleBtn" onclick="kuyrukTemizleMasa('ana')">Listeyi Temizle</button>
      </div>
      <div class="kuyrukGrid" id="anaKuyrukGrid"></div>
      <button type="button" class="kuyrukOkuBtn" id="anaKuyrukOkuBtn" onclick="anaKuyruguOku()">🔍 Eklenen Belgeleri Oku (0 dosya)</button>
    </div>
    <p style="margin-top:8px">Dosyaları bu alana sürükleyip bırakarak da listeye ekleyebilirsiniz. Okunabilen alanlar otomatik dolar; en ufak tereddütte sistem tahmin yapmaz, sizi uyarır.</p>
    <div class="elleBaslik">Manuel Giriş</div>
    <p class="elleBtnler" style="margin-top:8px;display:flex;gap:8px;justify-content:center;flex-wrap:wrap">
      <button type="button" onclick="event.stopPropagation();belgesizBasla('bono')">📄 Bono</button>
      <button type="button" onclick="event.stopPropagation();belgesizBasla('cek')">🏦 Çek</button>
      <button type="button" onclick="event.stopPropagation();belgesizBasla('adi')">📝 Adi Senet</button>
      <button type="button" onclick="event.stopPropagation();belgesizBasla('ilam')">⚖️ İlam (Mahkeme Kararı)</button>
      <button type="button" onclick="event.stopPropagation();belgesizBasla('kira')">🏠 Kira &amp; Tahliye</button>
      <button type="button" onclick="event.stopPropagation();belgesizBasla('nafaka')">👨‍👩‍👧 Nafaka / ADM</button>
      <button type="button" onclick="event.stopPropagation();belgesizBasla('genel')">📄 Genel Haciz (7)</button>
      <button type="button" onclick="event.stopPropagation();belgesizBasla('rehin')">🏠 İpotek &amp; Rehin</button>
    </p>
    <input type="file" id="dosya" accept=".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/*" multiple style="display:none">
    <input type="file" id="dosyaFoto" accept="image/*" multiple style="display:none">
    <input type="file" id="dosyaPdf" accept="application/pdf,.pdf" multiple style="display:none">
    <input type="file" id="sayfaEkleDosya" accept=".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/*" multiple style="display:none">
    <input type="file" id="baskaBelgeDosya" accept=".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/*" multiple style="display:none">
  </div>

  <div id="calisma">
    <div id="sol">
      <div class="arac">
        <button onclick="sayfaDegis(-1)">‹</button><span id="sayfaBilgi">Sayfa 1/1</span><button onclick="sayfaDegis(1)">›</button>
        <span class="bosluk"></span>
        <button onclick="yakinlas(-0.25)">−</button><span id="zoomBilgi">100%</span><button onclick="yakinlas(0.25)">+</button>
        <button type="button" id="sayfaEkleBtn" title="Açık belgeye sayfa ekler ve tüm sayfaları birlikte yeniden okur" onclick="document.getElementById('sayfaEkleDosya').click()">➕ Sayfa Ekle</button>
        <button type="button" id="baskaBelgeBtn" title="Yeni belge seçer (açık belgenin yerine geçer)" onclick="document.getElementById('baskaBelgeDosya').click()">🔄 Başka belge / Yeni Belge</button>
      </div>
      <div id="onizlemeKutu"><img id="onizleme" alt="Belge önizleme"><div id="onizlemeYok" class="kucuk" style="padding:30px">Önizleme yok (belgesiz giriş)</div></div>
    </div>
    <div id="sag">
      <div id="uyariKutu"></div>



      <div class="kart">
        <h3>1. Alacaklı Vekili (Kendi Bilgileriniz)</h3>
        <div class="vekiller" id="vekiller"><label class="secili"><input type="radio" name="vekil" value="4" checked onchange="alacakliVekilBaslangicSec()">Alacaklı Vekili (Kendi Bilgileriniz)</label><label><input type="radio" name="vekil" value="yok" onchange="alacakliVekilBaslangicSec()">Vekilsiz / Asil Takip</label></div>
        <div class="kucuk" id="alacakliVekilBilgi" style="margin-top:6px">Kayıtlı Alacaklı Vekili otomatik seçilir. Vekil bilgisi girilmezse XML, Vekilsiz / Asil Takip olarak oluşturulur.</div>
        <div class="izgara" id="digerVekil" style="display:grid">
          <div class="alan"><label>Ad Soyad</label><input id="dv_adsoyad"></div>
          <div class="alan"><label>TC Kimlik No</label><input id="dv_tc"></div>
          <div class="alan"><label>Büro Adı</label><input id="dv_buro"></div>
          <div class="alan genis"><label>Adres</label><input id="dv_adres"></div>
          <div class="alan"><label>İl</label><input id="dv_il" value="ANTALYA"></div>
          <div class="alan"><label>İlçe</label><input id="dv_ilce" value=""></div><div class="alan" style="align-self:end"><button type="button" class="btn ikincil" id="vekil_kaydet_btn" onclick="vekilKaydet()">Bu Vekili Kaydet</button></div>
        </div>
      </div>


      <div class="kart" id="ilamAlani" style="display:none">
        <h3>⚖️ 2. İlam (Mahkeme Kararı) Bilgileri &amp; Kalem Hesabı
          <span class="bosluk"></span>
        </h3>
          <div class="sekmeYukleKutu" id="ilamYukleKutu" data-sekme="ilam">
            <div class="sekmeYukleBaslik">📥 Karar PDF / Fotoğraf — Çoklu Yükleme (25 sayfaya kadar)</div>
            <div class="sekmeYukleIpucu">Birden fazla fotoğraf ve PDF'yi birlikte seçin veya bu kutuya toplu sürükleyip bırakın; dosyalar listeye eklenir, sonra birlikte okunur.</div>
            <div class="yukleAksiyonSatir">
              <button type="button" class="yukleAksiyonBtn" onclick="kameraAc('ilam')">📷 Kamera ile Çek</button>
              <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('ilamFoto').click()">🖼️ Fotoğraf Ekle</button>
              <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('ilamPdf').click()">📄 PDF Ekle</button>
            </div>
            <input type="file" id="ilamDosya" accept=".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/*" multiple style="display:none">
            <input type="file" id="ilamFoto" accept="image/*" multiple style="display:none">
            <input type="file" id="ilamPdf" accept="application/pdf,.pdf" multiple style="display:none">
            <div class="kuyrukPanel sekmeKuyrukPanel" id="ilamKuyrukPanel" style="display:none">
              <div class="kuyrukUst">
                <span id="ilamKuyrukSayi">Eklenen Belgeler (0)</span>
                <button type="button" class="kuyrukTemizleBtn" onclick="kuyrukTemizleMasa('ilam')">Listeyi Temizle</button>
              </div>
              <div class="kuyrukGrid" id="ilamKuyrukGrid"></div>
              <button type="button" class="kuyrukOkuBtn" id="ilamKuyrukOkuBtn" onclick="sekmeKuyruguOku('ilam')">🔍 Eklenen Belgeleri Oku (0 dosya)</button>
            </div>
          </div>
        <div class="kucuk" id="ilamOkumaDurum" style="margin-bottom:8px">Mahkeme kararını (PDF/fotoğraf) yükleyin; hüküm kalemleri, faiz türleri, tarihler, karşı taraf vekilleri ve kesinleşme şartı otomatik okunur. İsterseniz elle de girebilirsiniz.</div>
        <div id="ilamTeyitKutu" style="display:none;padding:10px 12px;border-radius:8px;margin-bottom:10px;font-size:13px"></div>
        <details style="margin-bottom:10px;background:#f3f8fd;border:1px solid var(--cizgi);border-radius:8px;padding:8px 10px">
          <summary style="cursor:pointer;font-weight:600;font-size:13px">🤖 Opsiyonel: Qwen ile Çapraz Teyit Ayarları (Gemini + Qwen)</summary>
          <div class="izgara" style="margin-top:8px">
            <div class="alan genis"><label><input type="checkbox" id="qwenAktif" onchange="qwenAyarKaydet()" style="width:auto"> Gemini okumasına ek olarak Qwen ile bağımsız çapraz teyit yap</label></div>
            <div class="alan"><label>Sağlayıcı</label>
              <select id="qwenSaglayici" onchange="qwenSaglayiciSec()">
                <option value="openrouter">OpenRouter (Ücretsiz Qwen)</option>
                <option value="dashscope">Alibaba DashScope (Compatible Mode)</option>
                <option value="ozel">Özel (OpenAI-uyumlu)</option>
              </select>
            </div>
            <div class="alan"><label>Model</label><input id="qwenModel" value="openrouter/free" oninput="qwenAyarKaydet()"></div>
            <div class="alan genis"><label>Endpoint URL</label><input id="qwenEndpoint" value="https://openrouter.ai/api/v1/chat/completions" oninput="qwenAyarKaydet()"></div>
            <div class="alan genis"><label>Qwen / OpenRouter API Anahtarı (yalnızca bu tarayıcıda saklanır)</label><input type="password" id="qwenApiKey" placeholder="İsteğe bağlı — boşsa yalnız Gemini çalışır" oninput="qwenAyarKaydet()"></div>
          </div>
        </details>

        <div class="ilamKesUyari" id="ilamKesinlesmeUyari">
          <h4 id="ilamKesBaslik">⚠️ BU İLAM KESİNLEŞMELİ — Kesinleşmeden icraya konulamaz!</h4>
          <div id="ilamKesNeden" style="margin-bottom:6px"></div>
          <div class="kucuk" id="ilamKesDayanak" style="color:#7a1610;margin-bottom:8px"></div>
          <div style="display:flex;gap:12px;flex-wrap:wrap;align-items:center">
            <label style="font-weight:600">Kesinleşme Tarihi (GG/AA/YYYY): <input id="ilam_kesinlesme_tarihi_uyari" placeholder="GG/AA/YYYY" style="width:140px;padding:5px 8px;border:1px solid #b42318;border-radius:6px" oninput="$('#ilam_kesinlesme_tarihi').value=this.value;ilamHesaplaCanli()"></label>
            <label style="font-size:13px"><input type="checkbox" id="ilamKesinlesmeOnay"> Uyarıyı okudum, sorumluluk bende olarak yine de XML üret</label>
          </div>
        </div>

        <div class="ilamTarafSec">
          <button type="button" id="ilamBtnDavaci" class="aktif" onclick="ilamTarafSec('davaci')">👤 Davacı Lehine Takip</button>
          <button type="button" id="ilamBtnDavali" onclick="ilamTarafSec('davali')">🏛️ Davalı / Karşı Davacı Lehine Takip</button>
        </div>

        <div class="izgara">
          <div class="alan genis"><label>Mahkeme Adı</label><input id="ilam_mahkeme" placeholder="Örn: ALANYA 1. İŞ MAHKEMESİ" oninput="ilamHesaplaCanli()"></div>
          <div class="alan"><label>Esas No</label><input id="ilam_esas" placeholder="2023/20"></div>
          <div class="alan"><label>Karar No</label><input id="ilam_karar" placeholder="2026/9"></div>
          <div class="alan"><label>Karar Tarihi</label><input id="ilam_karar_tarihi" placeholder="GG/AA/YYYY"></div>
          <div class="alan"><label>Dava Tarihi</label><input id="ilam_dava_tarihi" placeholder="GG/AA/YYYY"></div>
          <div class="alan"><label>Islah Tarihi (varsa)</label><input id="ilam_islah_tarihi" placeholder="GG/AA/YYYY" oninput="ilamIslahTarihiDegisti()"></div>
          <div class="alan"><label>Kesinleşme Tarihi (varsa)</label><input id="ilam_kesinlesme_tarihi" placeholder="GG/AA/YYYY" oninput="$('#ilam_kesinlesme_tarihi_uyari').value=this.value;ilamHesaplaCanli()"></div>
          <div class="alan"><label>Takip Tarihi</label><input id="ilam_takip_tarihi" placeholder="GG/AA/YYYY" oninput="ilamHesaplaCanli()"></div>
          <div class="alan genis"><label>Dava Türü</label><input id="ilam_dava_turu" placeholder="Örn: İşçilik Alacağı / Menfi Tespitten Dönüşen İstirdat" oninput="ilamHesaplaCanli()"></div>
        </div>

        <div style="display:flex;gap:14px;flex-wrap:wrap;align-items:center;margin-top:12px;padding:8px 10px;background:#f3f8fd;border:1px solid var(--cizgi);border-radius:8px">
          <b>Hesaplama Modu:</b>
          <label><input type="radio" name="ilamHesapMod" value="brut" checked onchange="ilamHesaplaCanli()"> Brüt üzerinden hesapla (Standart)</label>
          <label><input type="radio" name="ilamHesapMod" value="net" onchange="ilamHesaplaCanli()"> Tahmini Net üzerinden hesapla (2026 SGK/GV/DV)</label>
          <span class="bosluk"></span>
          <span class="kucuk" id="ilamMevduatRozet"></span>
        </div>

        <div style="overflow-x:auto">
          <table class="ilamTablo">
            <thead>
              <tr>
                <th style="min-width:150px">Kalem Adı</th>
                <th style="min-width:130px">UYAP Kodu</th>
                <th style="width:105px">Tutar</th>
                <th style="width:78px">Para Birimi</th>
                <th style="width:90px">Açıklama</th>
                <th style="width:52px">Brüt</th>
                <th style="min-width:125px">Faiz Türü</th>
                <th style="width:110px">Faiz Başl.</th>
                <th style="width:105px">İşlemiş Faiz</th>
                <th style="width:110px">Toplam</th>
                <th style="width:42px"></th>
              </tr>
            </thead>
            <tbody id="ilamKalemGovde"></tbody>
          </table>
        </div>
        <div style="margin-top:8px"><button type="button" onclick="ilamKalemEkle()">+ Alacak Kalemi Ekle</button></div>

        <div id="ilamTebligatSecim" style="margin-top:12px;padding:10px 12px;background:#eef3ff;border:2px solid #1e3a8a;border-radius:8px"></div>
        <div style="margin-top:12px;padding:10px 12px;background:#f7f5f0;border:1px solid var(--cizgi);border-radius:8px">
          <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px">
            <b>⚖️ Borçlu Vekili (Tebligat K. m. 11 — Tebligat Çıkacak Karşı Taraf Vekili)</b>
            <span class="bosluk"></span>
            <button type="button" onclick="ilamBorcluVekilEkle()" style="font-size:12px;padding:4px 10px">+ Borçlu Vekili Ekle</button>
          </div>
          <div id="ilamBorcluVekilleri"></div>
        </div>

        <div class="ilamOzetKutu" id="ilamOzetKutu"></div>
        <div class="ilamKarsiKutu" id="ilamKarsiKutu" style="display:none"></div>
        <div class="ilamBilgiKutu" id="ilamHazineKutu" style="display:none"></div>
      </div>


      <!-- KİRA & TAHLİYE (ÖRNEK 7 / 13 / 14) -->
      <div class="kart" id="kiraAlani" style="display:none">
        <h3>🏠 2. Kira &amp; Tahliye (Örnek 7 / 13 / 14)
          <span class="bosluk"></span>
        </h3>
          <div class="sekmeYukleKutu" id="kiraYukleKutu" data-sekme="kira">
            <div class="sekmeYukleBaslik">📥 Sözleşme / Taahhüt — Çoklu Yükleme (25 sayfaya kadar)</div>
            <div class="sekmeYukleIpucu">Birden fazla fotoğraf ve PDF'yi birlikte seçin veya bu kutuya toplu sürükleyip bırakın; dosyalar listeye eklenir, sonra birlikte okunur.</div>
            <div class="yukleAksiyonSatir">
              <button type="button" class="yukleAksiyonBtn" onclick="kameraAc('kira')">📷 Kamera ile Çek</button>
              <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('kiraFoto').click()">🖼️ Fotoğraf Ekle</button>
              <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('kiraPdf').click()">📄 PDF Ekle</button>
            </div>
            <input type="file" id="kiraDosya" accept=".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/*" multiple style="display:none">
            <input type="file" id="kiraFoto" accept="image/*" multiple style="display:none">
            <input type="file" id="kiraPdf" accept="application/pdf,.pdf" multiple style="display:none">
            <div class="kuyrukPanel sekmeKuyrukPanel" id="kiraKuyrukPanel" style="display:none">
              <div class="kuyrukUst">
                <span id="kiraKuyrukSayi">Eklenen Belgeler (0)</span>
                <button type="button" class="kuyrukTemizleBtn" onclick="kuyrukTemizleMasa('kira')">Listeyi Temizle</button>
              </div>
              <div class="kuyrukGrid" id="kiraKuyrukGrid"></div>
              <button type="button" class="kuyrukOkuBtn" id="kiraKuyrukOkuBtn" onclick="sekmeKuyruguOku('kira')">🔍 Eklenen Belgeleri Oku (0 dosya)</button>
            </div>
          </div>
        <div class="kucuk" id="kiraOkumaDurum" style="margin-bottom:8px">Kira sözleşmesi veya yazılı tahliye taahhüdünü yükleyin; sistem otomatik algılar, okunamayan alanları ASLA tahmin etmez ve size sorar.</div>
        <div id="kiraTeyitKutu" style="display:none;padding:9px 12px;border-radius:8px;margin-bottom:8px;font-size:13px"></div>
        <div id="kiraEksikKutu" class="eksikKutu" style="display:none"></div>

        <div id="kiraTahliyeSoruKutu" style="background:#eef6ff;border:2px solid #2563eb;border-radius:10px;padding:10px 12px;margin-bottom:10px">
          <b>❓ Takip Türü Seçimi — Kira Sözleşmesinde Tahliye de İstiyor musunuz?</b>
          <div class="secimBar" style="margin-top:8px">
            <button type="button" id="kiraMod13" class="aktif" onclick="kiraModSec('ornek13')">✅ Evet → Haciz ve Tahliye (Örnek 13)</button>
            <button type="button" id="kiraMod7" onclick="kiraModSec('ornek7')">💰 Hayır → Sadece Haciz (Örnek 7)</button>
            <button type="button" id="kiraMod14" onclick="kiraModSec('ornek14')">📋 Yazılı Tahliye Taahhüdü (Örnek 14)</button>
          </div>
        </div>

        <div id="kiraSozlesmeEkleKutu" style="display:none;background:#f3f8fd;border:1px solid #d97706;border-radius:8px;padding:10px 12px;margin-bottom:10px">
          <b>📎 Örnek 14 — Kira Sözleşmesi Eklensin mi?</b>
          <div style="margin-top:6px;display:flex;gap:14px;flex-wrap:wrap;font-size:13px">
            <label><input type="radio" name="kiraSozEkle" value="evet" checked onchange="kiraHesaplaCanli()"> <b>Evet</b> — Kira sözleşmesini de ekle ve talep metninde belirt</label>
            <label><input type="radio" name="kiraSozEkle" value="hayir" onchange="kiraHesaplaCanli()"> <b>Hayır</b> — Yalnızca yazılı tahliye taahhüdüyle takip aç</label>
          </div>
        </div>

        <div id="kiraUyariAlani"></div>

        <div class="izgara">
          <div class="alan" id="f_kira_turu"><label>Kira Türü (TBK Süre)</label>
            <select id="kira_turu" onchange="kiraHesaplaCanli()">
              <option value="konut_catili">Konut / Çatılı İşyeri (30 gün — TBK m.315)</option>
              <option value="adi_10">Adi Kira (10 gün — TBK m.315)</option>
              <option value="hasilat_60">Hasılat / Ürün Kirası (60 gün — TBK m.362)</option>
            </select>
          </div>
          <div class="alan" id="f_sozlesme_sekli"><label>Sözleşme Şekli</label>
            <select id="kira_sozlesme_sekli" onchange="kiraHesaplaCanli()">
              <option value="yazili">Yazılı Sözleşme</option>
              <option value="sozlu">Sözlü Kira İlişkisi</option>
            </select>
          </div>
          <div class="alan" id="f_kira_baslangic"><label>Kira Başlangıç / Teslim Tarihi</label><input id="kira_baslangic" placeholder="GG/AA/YYYY" oninput="kiraHesaplaCanli()"></div>
          <div class="alan" id="f_kira_bitis"><label>Kira Bitiş Tarihi (varsa)</label><input id="kira_bitis" placeholder="GG/AA/YYYY" oninput="kiraHesaplaCanli()"></div>
          <div class="alan" id="f_aylik_kira"><label>Aylık Kira Bedeli (TL)</label><input id="kira_aylik" placeholder="Örn: 15000" oninput="kiraHesaplaCanli()"></div>
          <div class="alan" id="f_kira_takip"><label>Takip Tarihi</label><input id="kira_takip_tarihi" placeholder="GG/AA/YYYY" oninput="kiraHesaplaCanli()"></div>
          <div class="alan kira14Alan" id="f_taahhut_tarihi" style="display:none"><label>Taahhüt Düzenleme Tarihi</label><input id="kira_taahhut_tarihi" placeholder="GG/AA/YYYY" oninput="kiraHesaplaCanli()"></div>
          <div class="alan kira14Alan" id="f_tahliye_tarihi" style="display:none"><label>Taahhüt Edilen Tahliye Tarihi</label><input id="kira_tahliye_tarihi" placeholder="GG/AA/YYYY" oninput="kiraHesaplaCanli()"></div>
          <div class="alan genis" id="f_tasinmaz_adresi"><label>Kiralanan Taşınmazın Açık Adresi</label><input id="kira_tasinmaz_adresi" placeholder="Mahalle, Sokak, No, Daire, İlçe/İl" oninput="kiraHesaplaCanli()"></div>
        </div>
        <div style="display:flex;gap:14px;flex-wrap:wrap;margin:8px 0;font-size:13px">
          <label><input type="checkbox" id="kira_kefil_var" onchange="kiraHesaplaCanli()"> Kefil var (TBK m.583/584 kontrol)</label>
          <label><input type="checkbox" id="kira_isyeri_stopaj" onchange="kiraHesaplaCanli()"> İşyeri kirası (stopaj/brüt-net hatırlatma)</label>
        </div>

        <div id="kiraKalemBolum" style="margin-top:10px">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px">
            <b>Ödenmeyen Kira Ayları (Kod: 6913 Kira Alacağı)</b>
            <button type="button" onclick="kiraKalemEkle()">+ Ödenmeyen Ay Ekle</button>
          </div>
          <table class="onizlemeTablo">
            <thead><tr><th>Seç</th><th>Dönem / Açıklama</th><th>Tutar (TL)</th><th>Faiz Başlangıç</th><th>İşlemiş Faiz</th><th>Sil</th></tr></thead>
            <tbody id="kiraKalemGovde"></tbody>
          </table>
          <div id="kiraOzetSatir" style="margin-top:8px;font-weight:700;font-size:14px"></div>
        </div>

        <div id="kiraTebligatSecim" style="margin-top:12px;padding:10px 12px;background:#eef3ff;border:2px solid #1e3a8a;border-radius:8px"></div>
        <div style="margin-top:10px">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px">
            <b>Borçlu Vekili (varsa — Tebligat K. m.11)</b>
            <button type="button" onclick="ekBorcluVekilEkle('kira')">+ Borçlu Vekili Ekle</button>
          </div>
          <div id="kiraBorcluVekilleri"></div>
        </div>
      </div>

      <!-- NAFAKA & ÇOCUK TESLİMİ -->
      <div class="kart" id="nafakaAlani" style="display:none">
        <h3>👨‍👩‍👧 2. Nafaka &amp; Çocuk Teslimi (ADM)
          <span class="bosluk"></span>
        </h3>
          <div class="sekmeYukleKutu" id="nafakaYukleKutu" data-sekme="nafaka">
            <div class="sekmeYukleBaslik">📥 Karar / Ara Karar — Çoklu Yükleme (25 sayfaya kadar)</div>
            <div class="sekmeYukleIpucu">Birden fazla fotoğraf ve PDF'yi birlikte seçin veya bu kutuya toplu sürükleyip bırakın; dosyalar listeye eklenir, sonra birlikte okunur.</div>
            <div class="yukleAksiyonSatir">
              <button type="button" class="yukleAksiyonBtn" onclick="kameraAc('nafaka')">📷 Kamera ile Çek</button>
              <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('nafakaFoto').click()">🖼️ Fotoğraf Ekle</button>
              <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('nafakaPdf').click()">📄 PDF Ekle</button>
            </div>
            <input type="file" id="nafakaDosya" accept=".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/*" multiple style="display:none">
            <input type="file" id="nafakaFoto" accept="image/*" multiple style="display:none">
            <input type="file" id="nafakaPdf" accept="application/pdf,.pdf" multiple style="display:none">
            <div class="kuyrukPanel sekmeKuyrukPanel" id="nafakaKuyrukPanel" style="display:none">
              <div class="kuyrukUst">
                <span id="nafakaKuyrukSayi">Eklenen Belgeler (0)</span>
                <button type="button" class="kuyrukTemizleBtn" onclick="kuyrukTemizleMasa('nafaka')">Listeyi Temizle</button>
              </div>
              <div class="kuyrukGrid" id="nafakaKuyrukGrid"></div>
              <button type="button" class="kuyrukOkuBtn" id="nafakaKuyrukOkuBtn" onclick="sekmeKuyruguOku('nafaka')">🔍 Eklenen Belgeleri Oku (0 dosya)</button>
            </div>
          </div>
        <div class="kucuk" id="nafakaOkumaDurum" style="margin-bottom:8px">Mahkeme ilamı veya ara kararı yükleyin; sistem takip yolunu önerir, tereddütte ASLA yorum yapmaz ve size sorar.</div>
        <div id="nafakaTeyitKutu" style="display:none;padding:9px 12px;border-radius:8px;margin-bottom:8px;font-size:13px"></div>
        <div id="nafakaEksikKutu" class="eksikKutu" style="display:none"></div>

        <div class="secimBar">
          <button type="button" id="nafModIlam" class="aktif" onclick="nafakaYolSec('ilam')">⚖️ Nihai İlam Nafakası (İlamlı Örnek 4-5 · Kod 1045)</button>
          <button type="button" id="nafModAra" onclick="nafakaYolSec('ara_karar')">📝 Ara Karar Tedbir Nafakası (İlamsız Örnek 7 · Kod 9009)</button>
          <button type="button" id="nafModCocuk" onclick="nafakaYolSec('cocuk_teslimi')">🚸 Çocuk Teslimi / Kişisel İlişki (ADM)</button>
        </div>

        <div id="cocukTeslimiBolum" style="display:none">
          <div class="ekUyariKirmizi">
            <b>⚠️ Çocuk Teslimi ve Kişisel İlişki İcra Dairesinden (UYAP e-İcra XML ile) Yapılmaz!</b><br>
            <b>7343 sayılı Kanun</b> ve <b>5395 sayılı Çocuk Koruma Kanunu m. 41/A</b> uyarınca İİK m. 25, 25/a, 25/b yürürlükten kaldırılmıştır.
            Çocuk teslimi ve kişisel ilişki kararları icra dairelerince değil, <b>Adli Destek ve Mağdur Hizmetleri Müdürlüğü (ADM)</b> tarafından harçsız olarak yerine getirilir.
            Hatalı icra takibi açılmaması için bu sekmede UYAP XML üretilmez; yerine aşağıdan <b>ADM Başvuru Bilgi Özeti</b> oluşturabilirsiniz.
          </div>
          <div class="izgara">
            <div class="alan"><label>Başvurulacak Adliye (ADM)</label><input id="adm_adliye" placeholder="Örn: ALANYA"></div>
            <div class="alan"><label>Kararı Veren Mahkeme</label><input id="adm_mahkeme" placeholder="Örn: ALANYA 1. AİLE MAHKEMESİ"></div>
            <div class="alan"><label>Esas No</label><input id="adm_esas" placeholder="2025/120"></div>
            <div class="alan"><label>Karar No</label><input id="adm_karar" placeholder="2026/45"></div>
            <div class="alan"><label>Karar Tarihi</label><input id="adm_karar_tarihi" placeholder="GG/AA/YYYY"></div>
            <div class="alan"><label>Talep Eden (Hak Sahibi)</label><input id="adm_talep_eden"></div>
            <div class="alan"><label>Yükümlü (Karşı Taraf)</label><input id="adm_karsi_taraf"></div>
            <div class="alan"><label>Çocuk(lar)</label><input id="adm_cocuklar" placeholder="Ad Soyad, Doğum Yılı"></div>
            <div class="alan genis"><label>Karardaki Teslim / Kişisel İlişki Düzenlemesi</label><textarea id="adm_duzenleme" rows="3"></textarea></div>
          </div>
          <div style="margin-top:8px;display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="ana" onclick="admOzetOlustur()">📋 ADM Başvuru Bilgi Özeti Oluştur</button>
            <button type="button" onclick="admOzetKopyala()">📎 Özeti Kopyala</button>
            <button type="button" onclick="admOzetYazdir()">🖨️ Yazdır</button>
          </div>
          <pre id="admOzetCikti" style="display:none;margin-top:10px;padding:12px;background:#f8fafc;border:1px solid #cbd5e1;border-radius:8px;white-space:pre-wrap;font-size:13px"></pre>
        </div>

        <div id="nafakaTakipBolum">
          <div id="nafakaUyariAlani"></div>
          <div class="izgara">
            <div class="alan" id="f_naf_turu"><label>Nafaka Türü</label>
              <select id="naf_turu" onchange="nafakaHesaplaCanli()">
                <option value="istirak">İştirak Nafakası</option>
                <option value="yoksulluk">Yoksulluk Nafakası</option>
                <option value="tedbir">Tedbir Nafakası</option>
              </select>
            </div>
            <div class="alan" id="f_naf_mahkeme"><label>Mahkeme</label><input id="naf_mahkeme" placeholder="Örn: ALANYA 1. AİLE MAHKEMESİ" oninput="nafakaHesaplaCanli()"></div>
            <div class="alan" id="f_naf_esas"><label>Esas No</label><input id="naf_esas" placeholder="2025/400" oninput="nafakaHesaplaCanli()"></div>
            <div class="alan" id="f_naf_karar"><label>Karar No (İlamda)</label><input id="naf_karar" placeholder="2026/85" oninput="nafakaHesaplaCanli()"></div>
            <div class="alan" id="f_naf_karar_tarihi"><label>Karar / Ara Karar Tarihi</label><input id="naf_karar_tarihi" placeholder="GG/AA/YYYY" oninput="nafakaHesaplaCanli()"></div>
            <div class="alan" id="f_naf_kesinlesme"><label>Kesinleşme Tarihi (varsa)</label><input id="naf_kesinlesme" placeholder="GG/AA/YYYY" oninput="nafakaHesaplaCanli()"></div>
            <div class="alan" id="f_naf_aylik"><label>Aylık Nafaka Tutarı (TL)</label><input id="naf_aylik" placeholder="Örn: 10000" oninput="nafakaHesaplaCanli()"></div>
            <div class="alan" id="f_naf_baslangic"><label>Nafaka Başlangıç Tarihi</label><input id="naf_baslangic" placeholder="GG/AA/YYYY" oninput="nafakaHesaplaCanli()"></div>
            <div class="alan" id="f_naf_artis"><label>Artış Oranı (varsa)</label><input id="naf_artis" placeholder="Örn: ÜFE / TÜFE" oninput="nafakaHesaplaCanli()"></div>
            <div class="alan"><label>Takip Tarihi</label><input id="naf_takip_tarihi" placeholder="GG/AA/YYYY" oninput="nafakaHesaplaCanli()"></div>
          </div>
          <div style="margin:8px 0;font-size:13px">
            <label><input type="checkbox" id="naf_isleyecek" checked onchange="nafakaHesaplaCanli()"> <b>İşleyecek Aylık Nafaka</b> talep edilsin (takip tarihinden itibaren her ay)</label>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;margin:8px 0 6px 0">
            <b>Birikmiş Nafaka Kalemleri (boşsa aylık tutar × başlangıç tarihinden otomatik hesaplanır)</b>
            <button type="button" onclick="nafakaKalemEkle()">+ Birikmiş Kalem Ekle</button>
          </div>
          <table class="onizlemeTablo">
            <thead><tr><th>Seç</th><th>Açıklama</th><th>Tutar (TL)</th><th>Faiz Başlangıç</th><th>İşlemiş Faiz</th><th>Sil</th></tr></thead>
            <tbody id="nafakaKalemGovde"></tbody>
          </table>
          <div id="nafakaOzetSatir" style="margin-top:8px;font-weight:700;font-size:14px"></div>
        <div id="nafakaTebligatSecim" style="margin-top:12px;padding:10px 12px;background:#eef3ff;border:2px solid #1e3a8a;border-radius:8px"></div>
          <div style="margin-top:10px">
            <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px">
              <b>Borçlu Vekili (varsa)</b>
              <button type="button" onclick="ekBorcluVekilEkle('nafaka')">+ Borçlu Vekili Ekle</button>
            </div>
            <div id="nafakaBorcluVekilleri"></div>
          </div>
        </div>
      </div>

      <!-- GENEL HACİZ (ÖRNEK 7) -->
      <div class="kart" id="genelAlani" style="display:none">
        <h3>📄 2. Genel Haciz — İlamsız Takip (Örnek 7 · Kod 1407)
          <span class="bosluk"></span>
        </h3>
          <div class="sekmeYukleKutu" id="genelYukleKutu" data-sekme="genel">
            <div class="sekmeYukleBaslik">📥 Sözleşme / Fatura / Dekont — Çoklu Yükleme (25 sayfaya kadar)</div>
            <div class="sekmeYukleIpucu">Birden fazla fotoğraf ve PDF'yi birlikte seçin veya bu kutuya toplu sürükleyip bırakın; dosyalar listeye eklenir, sonra birlikte okunur.</div>
            <div class="yukleAksiyonSatir">
              <button type="button" class="yukleAksiyonBtn" onclick="kameraAc('genel')">📷 Kamera ile Çek</button>
              <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('genelFoto').click()">🖼️ Fotoğraf Ekle</button>
              <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('genelPdf').click()">📄 PDF Ekle</button>
            </div>
            <input type="file" id="genelDosya" accept=".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/*" multiple style="display:none">
            <input type="file" id="genelFoto" accept="image/*" multiple style="display:none">
            <input type="file" id="genelPdf" accept="application/pdf,.pdf" multiple style="display:none">
            <div class="kuyrukPanel sekmeKuyrukPanel" id="genelKuyrukPanel" style="display:none">
              <div class="kuyrukUst">
                <span id="genelKuyrukSayi">Eklenen Belgeler (0)</span>
                <button type="button" class="kuyrukTemizleBtn" onclick="kuyrukTemizleMasa('genel')">Listeyi Temizle</button>
              </div>
              <div class="kuyrukGrid" id="genelKuyrukGrid"></div>
              <button type="button" class="kuyrukOkuBtn" id="genelKuyrukOkuBtn" onclick="sekmeKuyruguOku('genel')">🔍 Eklenen Belgeleri Oku (0 dosya)</button>
            </div>
          </div>
        <div class="kucuk" id="genelOkumaDurum" style="margin-bottom:8px">Sözleşme, fatura, makbuz, banka dekontu veya cari hesap özeti yükleyin; Gemini + Qwen en uygun takip yolunu önerir, okunamayanları size sorar.</div>
        <div id="genelTeyitKutu" style="display:none;padding:9px 12px;border-radius:8px;margin-bottom:8px;font-size:13px"></div>
        <div id="genelOneriKutu" style="display:none" class="ekUyariBilgi"></div>
        <div id="genelEksikKutu" class="eksikKutu" style="display:none"></div>
        <div id="genelUyariAlani"></div>

        <div class="izgara">
          <div class="alan" id="f_genel_belge_turu"><label>Dayanak Belge Türü</label>
            <select id="genel_belge_turu" onchange="genelHesaplaCanli()">
              <option value="Fatura">Fatura</option>
              <option value="Sözleşme">Sözleşme</option>
              <option value="Banka Dekontu">Banka Dekontu</option>
              <option value="Makbuz">Makbuz</option>
              <option value="Cari Hesap">Cari Hesap Özeti</option>
              <option value="Diğer">Diğer</option>
            </select>
          </div>
          <div class="alan" id="f_genel_belge_tarihi"><label>Belge Tarihi</label><input id="genel_belge_tarihi" placeholder="GG/AA/YYYY" oninput="genelHesaplaCanli()"></div>
          <div class="alan" id="f_genel_belge_no"><label>Belge / Fatura No</label><input id="genel_belge_no" placeholder="Örn: 2026-001" oninput="genelHesaplaCanli()"></div>
          <div class="alan"><label>Takip Tarihi</label><input id="genel_takip_tarihi" placeholder="GG/AA/YYYY" oninput="genelHesaplaCanli()"></div>
          <div class="alan genis" id="f_genel_dayanak"><label>Dayanak Açıklaması</label><input id="genel_dayanak" placeholder="Örn: 15/10/2026 tarihli mal satış faturası / banka havale dekontu" oninput="genelHesaplaCanli()"></div>
        </div>

        <div style="margin-top:10px">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px">
            <b>Alacak Kalemleri (Kod: 7168 Asıl Alacak)</b>
            <button type="button" onclick="genelKalemEkle()">+ Alacak Kalemi Ekle</button>
          </div>
          <table class="onizlemeTablo">
            <thead><tr><th>Seç</th><th>Açıklama</th><th>Tutar</th><th>Para Birimi</th><th>Faiz Türü</th><th>Faiz Başlangıç</th><th>İşlemiş Faiz</th><th>Sil</th></tr></thead>
            <tbody id="genelKalemGovde"></tbody>
          </table>
          <div id="genelOzetSatir" style="margin-top:8px;font-weight:700;font-size:14px"></div>
        </div>

        <div id="genelTebligatSecim" style="margin-top:12px;padding:10px 12px;background:#eef3ff;border:2px solid #1e3a8a;border-radius:8px"></div>
        <div style="margin-top:10px">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px">
            <b>Borçlu Vekili (varsa)</b>
            <button type="button" onclick="ekBorcluVekilEkle('genel')">+ Borçlu Vekili Ekle</button>
          </div>
          <div id="genelBorcluVekilleri"></div>
        </div>
      </div>


      <!-- İPOTEK & REHİN (v1.20.0) -->
      <div class="kart" id="rehinAlani" style="display:none">
        <h3>🏠 2. İpotek &amp; Rehin - Rehnin Paraya Çevrilmesi Yoluyla Takip</h3>
        <div class="sekmeYukleKutu" id="rehinYukleKutu" data-sekme="rehin">
          <div class="sekmeYukleBaslik">📥 İpotek Akit Tablosu / Tapu Kaydı / Hesap Özeti / Araç Rehin Sözleşmesi - Çoklu Yükleme (25 sayfaya kadar)</div>
          <div class="sekmeYukleIpucu">Birden fazla fotoğraf ve PDF'yi birlikte seçin veya bu kutuya toplu sürükleyip bırakın; dosyalar listeye eklenir, sonra birlikte okunur.</div>
          <div class="yukleAksiyonSatir">
            <button type="button" class="yukleAksiyonBtn" onclick="kameraAc('rehin')">📷 Kamera ile Çek</button>
            <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('rehinFoto').click()">🖼️ Fotoğraf Ekle</button>
            <button type="button" class="yukleAksiyonBtn" onclick="document.getElementById('rehinPdf').click()">📄 PDF Ekle</button>
          </div>
          <input type="file" id="rehinDosya" accept=".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/*" multiple style="display:none">
          <input type="file" id="rehinFoto" accept="image/*" multiple style="display:none">
          <input type="file" id="rehinPdf" accept="application/pdf,.pdf" multiple style="display:none">
          <div class="kuyrukPanel sekmeKuyrukPanel" id="rehinKuyrukPanel" style="display:none">
            <div class="kuyrukUst">
              <span id="rehinKuyrukSayi">Eklenen Belgeler (0)</span>
              <button type="button" class="kuyrukTemizleBtn" onclick="kuyrukTemizleMasa('rehin')">Listeyi Temizle</button>
            </div>
            <div class="kuyrukGrid" id="rehinKuyrukGrid"></div>
            <button type="button" class="kuyrukOkuBtn" id="rehinKuyrukOkuBtn" onclick="sekmeKuyruguOku('rehin')">🔍 Eklenen Belgeleri Oku (0 dosya)</button>
          </div>
        </div>
        <div class="kucuk" id="rehinOkumaDurum" style="margin-bottom:8px">İpotek akit tablosu, tapu kaydı, ihtarname, hesap özeti veya taşınır rehin belgesi yükleyin ya da bilgileri elle girin. Okunamayan alanlar işaretlenir, tahmin yapılmaz.</div>
        <div id="rehinTeyitKutu" style="display:none;padding:9px 12px;border-radius:8px;margin-bottom:8px;font-size:13px"></div>
        <div id="rehinEksikKutu" class="eksikKutu" style="display:none"></div>

        <div style="margin:8px 0"><b>Takip Yolu / Şekli</b>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:4px">
            <button type="button" class="yukleAksiyonBtn" data-rehin-mod="ipotek_ilamli" onclick="rehinModSec('ipotek_ilamli')">İpoteğin Paraya Çevrilmesi - İlamlı (Örnek 6 / İİK m. 149-150/ı)</button>
            <button type="button" class="yukleAksiyonBtn aktif" data-rehin-mod="ipotek_ilamsiz" onclick="rehinModSec('ipotek_ilamsiz')">İpoteğin Paraya Çevrilmesi - İlamsız (Örnek 9 / İİK m. 148)</button>
            <button type="button" class="yukleAksiyonBtn" data-rehin-mod="tasinir_ilamsiz" onclick="rehinModSec('tasinir_ilamsiz')">Taşınır Rehninin Paraya Çevrilmesi - İlamsız (Örnek 8 / İİK m. 145)</button>
            <button type="button" class="yukleAksiyonBtn" data-rehin-mod="tasinir_ilamli" onclick="rehinModSec('tasinir_ilamli')">Taşınır Rehninin Paraya Çevrilmesi - İlamlı (Örnek 6 / İİK m. 150/h)</button>
          </div>
        </div>
        <div class="ekUyariBilgi" id="rehinHukukiUyari" style="display:block;margin-bottom:8px">⚖️ <b>İİK m. 45:</b> Rehinle temin edilmiş alacakta önce rehnin paraya çevrilmesi yoluyla takip yapılır. <b>Üst sınır (limit) ipoteği:</b> toplam talep ipotek limitini aşamaz; İİK m. 150/ı hesap özeti ihtarı varsa ekleyin.</div>
        <div id="rehinUyariAlani"></div>

        <div style="margin-top:8px"><b>Rehin / İpotek Konusu Bilgileri</b></div>
        <div class="izgara" id="rehinIpotekAlanlari">
          <div class="alan" id="f_rehin_il"><label>İl</label><input id="rehin_il" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_ilce"><label>İlçe</label><input id="rehin_ilce" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_mahalle"><label>Mahalle / Köy</label><input id="rehin_mahalle" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_ada"><label>Ada</label><input id="rehin_ada" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_parsel"><label>Parsel</label><input id="rehin_parsel" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_bagimsiz_bolum"><label>Bağımsız Bölüm</label><input id="rehin_bagimsiz_bolum" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_tapu_mudurlugu"><label>Tapu Müdürlüğü</label><input id="rehin_tapu_mudurlugu" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_ipotek_tarihi"><label>İpotek Tarihi</label><input id="rehin_ipotek_tarihi" placeholder="GG/AA/YYYY" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_yevmiye_no"><label>Yevmiye No</label><input id="rehin_yevmiye_no" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_ipotek_derecesi"><label>İpotek Derecesi / Sırası</label><input id="rehin_ipotek_derecesi" placeholder="Örn: 1. derece" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_ipotek_turu"><label>İpotek Türü</label>
            <select id="rehin_ipotek_turu" onchange="rehinHesaplaCanli()"><option value="">Seçiniz</option><option value="Anapara İpoteği">Anapara İpoteği</option><option value="Üst Sınır (Limit) İpoteği">Üst Sınır (Limit) İpoteği</option></select></div>
          <div class="alan" id="f_rehin_ipotek_bedeli"><label>İpotek Bedeli (TL)</label><input id="rehin_ipotek_bedeli" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_hesap_ozeti_tarihi"><label>Hesap Özeti / İhtar Tarihi (İİK m. 150/ı)</label><input id="rehin_hesap_ozeti_tarihi" placeholder="GG/AA/YYYY" oninput="rehinHesaplaCanli()"></div>
        </div>
        <div class="izgara" id="rehinTasinirAlanlari" style="display:none">
          <div class="alan" id="f_rehin_rehin_turu"><label>Rehin Türü</label>
            <select id="rehin_rehin_turu" onchange="rehinHesaplaCanli()"><option value="Araç Rehni">Araç Rehni</option><option value="Ticari İşletme Rehni">Ticari İşletme Rehni</option><option value="Diğer Menkul">Diğer Menkul</option></select></div>
          <div class="alan" id="f_rehin_plaka"><label>Plaka</label><input id="rehin_plaka" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_sasi_no"><label>Şasi No</label><input id="rehin_sasi_no" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_motor_no"><label>Motor No</label><input id="rehin_motor_no" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_tescil_no"><label>Rehin Sicil / Noter / TARES Tescil No</label><input id="rehin_tescil_no" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_rehin_tarihi"><label>Rehin Tarihi</label><input id="rehin_rehin_tarihi" placeholder="GG/AA/YYYY" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_rehin_bedeli"><label>Rehin Bedeli (TL)</label><input id="rehin_rehin_bedeli" oninput="rehinHesaplaCanli()"></div>
          <div class="alan genis" id="f_rehin_rehin_aciklama"><label>Rehinli Malın Açıklaması</label><input id="rehin_rehin_aciklama" oninput="rehinHesaplaCanli()"></div>
        </div>
        <div class="izgara">
          <div class="alan" id="f_rehin_ucuncu_kisi_ad"><label>Üçüncü Kişi İpotek/Rehin Veren (varsa)</label><input id="rehin_ucuncu_kisi_ad" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_ucuncu_kisi_kimlik"><label>Üçüncü Kişi T.C. / VKN</label><input id="rehin_ucuncu_kisi_kimlik" oninput="rehinHesaplaCanli()"></div>
          <div class="alan" id="f_rehin_ucuncu_kisi_adres"><label>Üçüncü Kişi Adresi</label><input id="rehin_ucuncu_kisi_adres"></div>
          <div class="alan" id="f_rehin_sonraki_rehin_hakki"><label>Sonra Gelen Rehin Hakkı Sahibi (varsa)</label><input id="rehin_sonraki_rehin_hakki" oninput="rehinHesaplaCanli()"></div>
          <div class="alan genis"><label><input type="checkbox" id="rehin_ucuncu_taraf" onchange="rehinHesaplaCanli()"> Üçüncü kişi maliki borçlu olarak XML'e taraf ekle (İİK m. 146/149: malike de ödeme/icra emri gönderilir)</label></div>
          <div class="alan genis" id="f_rehin_dayanak_aciklama"><label>Dayanak Açıklaması</label><input id="rehin_dayanak_aciklama" placeholder="Örn: 01/02/2020 tarih, 1234 yevmiye nolu ipotek akit tablosu" oninput="rehinHesaplaCanli()"></div>
          <div class="alan"><label>Takip Tarihi</label><input id="rehin_takip_tarihi" placeholder="GG/AA/YYYY" oninput="rehinHesaplaCanli()"></div>
        </div>
        <div class="kucuk" id="rehinKonuOnizleme" style="margin-top:6px"></div>

        <div style="margin-top:10px">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px">
            <b>Alacak Kalemleri</b>
            <button type="button" onclick="rehinKalemEkle()">+ Alacak Kalemi Ekle</button>
          </div>
          <table class="onizlemeTablo">
            <thead><tr><th>Seç</th><th>Açıklama</th><th>Tutar (TL)</th><th>Faiz Türü</th><th>Faiz Başlangıç</th><th>İşlemiş Faiz</th><th>Sil</th></tr></thead>
            <tbody id="rehinKalemGovde"></tbody>
          </table>
          <div id="rehinOzetSatir" style="margin-top:8px;font-weight:700;font-size:14px"></div>
        </div>

        <div id="rehinTebligatSecim" style="margin-top:12px;padding:10px 12px;background:#eef3ff;border:2px solid #1e3a8a;border-radius:8px"></div>
        <div style="margin-top:10px">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px">
            <b>Borçlu Vekili (varsa)</b>
            <button type="button" onclick="ekBorcluVekilEkle('rehin')">+ Borçlu Vekili Ekle</button>
          </div>
          <div id="rehinBorcluVekilleri"></div>
        </div>
      </div>

      <div class="kart" id="sec2Kart">
        <h3><span id="sec2Baslik">2. Senetler (Bonolar)</span> <span class="bosluk"></span><button type="button" id="btnYeniEvrak" onclick="bonoEkle()">+ Yeni Bono Ekle</button> <button type="button" id="btnPdfEvrak" onclick="pdfBonoSec()">+ PDF'ten Bono Ekle</button></h3>
        <div class="cekBilgiKutu" id="cekBilgiKutu">
          <b>Çek İcra Takibi Mevzuat Hatırlatması (TTK & 5941 s.K.):</b><br>
          • <b>%10 Çek Tazminatı (TTK m. 783/3):</b> Karşılıksız kalan kısım üzerinden hesaplanır ve <b>yalnızca çeki düzenleyenden (keşideciden)</b> istenebilir; cirantalar sorumlu değildir (Yargıtay 12. HD, E. 2022/8302, K. 2023/1095). Tazminata ve komisyona faiz yürütülemez.<br>
          • <b>%0,3 Komisyon & Faiz (TTK m. 818/1-k, m. 725):</b> Bankanın ödediği kısmi tutar (2026 TCMB sorumluluk sınırı: <b>16.350 TL</b>) düşüldükten sonra kalan karşılıksız kısım üzerinden hesaplanır; faiz <b>ibraz tarihinden</b> başlar.<br>
          • <b>İleri Tarihli Çek (5941 Geçici m. 3/5):</b> 31/12/2028'e kadar düzenleme tarihinden önce bankaya ibraz geçersizdir.
          <div class="cekCirantaUyari" id="cekCirantaUyari">⚠️ Borçlular arasında <b>ciranta</b> bulunuyor. Yargıtay 12. HD içtihadı gereği %10 çek tazminatı XML'de yalnızca keşideciye bağlanacak, cirantalara yansıtılmayacaktır.</div>
        </div>
        <div class="kucuk" id="bono1Bas" style="font-weight:600;margin-bottom:6px;display:none">Bono 1</div>
        <div class="izgara">
          <div class="alan" id="a_senet_tur"><label>Evrak Türü <span></span></label><select data-alan="senet.tur"><option value="">— seçin —</option><option value="bono">Bono</option><option value="cek">Çek</option><option value="adi">Adi Senet</option></select><div class="neden"></div></div>
          <div class="alan" id="a_senet_tutar"><label id="lblTutar">Tutar <span></span></label><input data-alan="senet.tutar" inputmode="decimal"><div class="neden"></div></div>
          <div class="alan" id="a_senet_para"><label>Para Birimi <span></span></label><select data-alan="senet.para"><option value="">— seçin —</option><option>TL</option><option>EUR</option><option>USD</option><option>GBP</option><option>CHF</option></select><div class="neden"></div></div>
          <div class="alan" id="a_senet_vade"><label id="lblVade">Vade (GG/AA/YYYY) <span></span></label><input data-alan="senet.vade" placeholder="GG/AA/YYYY"><div class="neden"></div></div>
          <div class="alan" id="a_senet_tanzim"><label id="lblTanzim">Tanzim (GG/AA/YYYY) <span></span></label><input data-alan="senet.tanzim" placeholder="GG/AA/YYYY"><div class="neden"></div></div>
          <div class="alan" id="a_senet_tanzim_yeri"><label id="lblTanzimYeri">Tanzim Yeri <span></span></label><input data-alan="senet.tanzim_yeri"><div class="neden"></div></div>
          <div class="alan cekAlan" id="a_senet_cek_no"><label>Çek Numarası * <span></span></label><input data-alan="senet.cek_no" placeholder="Örn. 1234567"><div class="neden"></div></div>
          <div class="alan cekAlan" id="a_senet_seri_kodu"><label>Seri Kodu * <span></span></label><input data-alan="senet.seri_kodu" placeholder="Örn. AB"><div class="neden"></div></div>
          <div class="alan cekAlan" id="a_senet_banka_adi"><label>Düzenleyen Banka * <span></span></label><input data-alan="senet.banka_adi" placeholder="Örn. T.C. ZİRAAT BANKASI A.Ş."><div class="neden"></div></div>
          <div class="alan cekAlan" id="a_senet_banka_sube_adi"><label>Şube * <span></span></label><input data-alan="senet.banka_sube_adi" placeholder="Örn. ALANYA ŞUBESİ"><div class="neden"></div></div>
          <div class="alan cekAlan" id="a_senet_banka_sube_kod"><label>Şube Kodu <span></span></label><input data-alan="senet.banka_sube_kod" placeholder="Örn. 0123"><div class="neden"></div></div>
          <div class="alan cekAlan" id="a_senet_hesap_no"><label>Hesap / Koçan No <span></span></label><input data-alan="senet.hesap_no" placeholder="İsteğe bağlı"><div class="neden"></div></div>
          <div class="alan cekAlan" id="a_senet_odeme_yeri"><label>Ödeme Yeri <span></span></label><input data-alan="senet.odeme_yeri" placeholder="Örn. ALANYA"><div class="neden"></div></div>
          <div class="alan cekAlan" id="a_senet_serh_tarihi"><label>Karşılıksızdır Şerhi Tarihi * <span></span></label><input data-alan="senet.serh_tarihi" placeholder="GG/AA/YYYY"><div class="neden"></div></div>
          <div class="alan cekAlan" id="a_senet_serh_turu"><label>Şerh Türü <span></span></label><select data-alan="senet.serh_turu"><option value="">— seçin —</option><option value="karsiliksiz">Karşılıksız (para yetersizliği)</option><option value="hesap_kapali">Hesap kapalı</option><option value="imza_farkli">İmza farklı</option><option value="diger">Diğer</option></select><div class="neden"></div><div class="ipucu" id="v137ImzaNotu" style="display:none;color:#92400e;background:#fffbeb;border-left:4px solid #d97706;padding:6px 8px;margin-top:4px">İmza farklılığı bir karşılıksızlık şerhi değildir. %10 çek tazminatı ve karşılıksız çek kuralları ayrıca kontrol edilmelidir.</div></div>
          <div class="alan"><label>Faiz Oranı (%)</label><input id="faiz" inputmode="decimal"><div class="ipucu" id="faizKaynak">TCMB'den otomatik; değiştirebilirsiniz.</div></div>
          <div class="alan"><label id="lblOdeme">Kısmi Ödeme</label><input id="odeme" inputmode="decimal" value="0"></div>
          <div class="alan cekAlan"><label>Karşılıksız Kalan Tutar</label><input id="karsiliksizKalan" readonly><div class="ipucu">Çek tutarı − bankanın ödediği kısmi tutar</div></div>
          <div class="alan cekAlan"><label><input type="checkbox" id="cekTazminatVar" checked style="width:auto;margin-right:4px"> %10 Çek Tazminatı (TTK 783/3)</label><input id="cekTazminat" inputmode="decimal"></div>
          <div class="alan"><label><input type="checkbox" id="komisyonVar" checked style="width:auto;margin-right:4px"> <span id="lblKomisyon">Komisyon (%0,3)</span></label><input id="komisyon" inputmode="decimal"></div>
          <div class="alan"><label>Takip Tarihi (GG/AA/YYYY)</label><input id="takip" placeholder="GG/AA/YYYY"></div>
          <div class="alan doviz" style="display:none"><label>TCMB Döviz Kuru (1 birim = TL)</label><input id="kur" inputmode="decimal"><div class="ipucu" id="kurBilgi"></div></div>
          <div class="alan doviz" style="display:none"><label>Harca Esas Değer (TL, yaklaşık)</label><input id="harca" readonly></div>
        </div>
        <div class="cekBankaPanel cekAlan" id="cekBankaPanel">
          <b>Banka Yasal Bedeli &amp; Karşılıksız Kalan Miktar</b> <span class="kucuk" id="cekBankaLimitEtiket">2026 TCMB Limiti: 16.350 TL</span>
          <div class="kucuk" style="margin-top:3px"><b>Bankadan Yasal Sorumluluk Bedeli Alındı mı?</b></div>
          <div class="secenekler" id="cekBankaSecim">
            <label class="secili"><input type="radio" name="cekBankaSecim" value="hayir" checked onchange="cekBankaSecimUygula('hayir')"> Hayır (Ödeme yapılmadı)</label>
            <label><input type="radio" name="cekBankaSecim" value="yasal" onchange="cekBankaSecimUygula('yasal')"> Evet — Banka Yasal Bedeli (<span class="cekLimitYazi">16.350 TL</span>) Alındı</label>
            <label><input type="radio" name="cekBankaSecim" value="farkli" onchange="cekBankaSecimUygula('farkli')"> Kısmi Ödeme / Farklı Tutar Var</label>
          </div>
          <div class="ikili">
            <div class="alan"><label>Ödenen Tutar</label><input id="cekOdenen" inputmode="decimal" value="0"></div>
            <div class="alan"><label>Karşılıksız Kalan Miktar</label><input id="cekKalan" inputmode="decimal"><div class="ipucu">Ödenen veya karşılıksız kalan miktardan hangisini yazarsanız diğeri otomatik hesaplanır.</div></div>
            <div class="alan"><label>Banka Yasal Sorumluluk Bedeli (TL) <span class="kucuk">elle değiştirilebilir</span></label><input id="cekBankaLimit" inputmode="decimal"></div>
          </div>
          <div class="ipucu" id="cekBankaNot"></div>
          <div class="cekBankaHata" id="cekBankaHata"></div>
        </div>
        <div id="ekBonolar"></div>
        <div id="toplamOzet" class="toplamOzet"></div>
        <input type="file" id="ekDosya" accept=".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/*" multiple style="display:none">
      </div>

      <div class="kart">
        <h3>3. Alacaklı (Lehtar)</h3>
        <div class="sifatKutu" id="sifatKutu">
          <b>Alacaklı Sıfatı:</b>
          <label><input type="radio" name="alacakliSifat" value="lehdar" checked onchange="sifatSec('lehdar')"> Lehdar (Senetteki Alacaklı)</label>
          <label><input type="radio" name="alacakliSifat" value="hamil" onchange="sifatSec('hamil')"> Hamil (Ciro ile Devralan — Alacaklıyı Elle Gir)</label>
          <div class="hamilBanner" id="hamilBanner" style="display:none">Hamil seçildi: Alacaklı (hamil) bilgilerini aşağıya elle giriniz.
            <button type="button" onclick="lehdariCirantaEkle(false)">+ Lehdarı Ciranta Olarak Borçlulara Ekle</button>
            <div class="ipucu" id="cirantaNot"></div>
          </div>
        </div>
        <details class="vekaletKutu" id="vekaletKutu">
          <summary><b>Vekaletname (İsteğe Bağlı — Alacaklı TC/VKN ve Adresini Otomatik Al)</b></summary>
          <div class="kucuk" style="margin:6px 0">Vekaletname var ise yüklemek isterseniz: alacaklının vekaletnamesini buraya PDF veya fotoğraf olarak yükleyebilirsiniz; vekil edenin (alacaklının) TC/VKN ve adres bilgileri otomatik doldurulur. Okunamayan alanlar kırmızı işaretlenir, elle doldurabilirsiniz.</div>
          <div class="vekaletSatir">
            <input type="file" id="vekaletDosya" accept=".pdf,.jpg,.jpeg,.png,.webp,application/pdf,image/*" multiple>
            <button type="button" id="vekaletBtn" onclick="vekaletnameYukle()">Vekaletnameyi Oku</button>
          </div>
          <div id="vekaletDurum" class="ipucu" style="margin-top:6px"></div>
        </details>
        <div class="izgara" id="alacakliAlan"></div>
        <div class="ibanKutu" id="ibanKutu">
          <div class="alan" id="a_alacakli_iban">
            <label>Alacaklı IBAN <span class="kucuk">(isteğe bağlı — boş bırakılırsa XML'e boş IBAN alanı yazılır)</span> <span></span></label>
            <input data-alan="alacakli.iban" id="ibanGiris" placeholder="TR__ ____ ____ ____ ____ ____ __" autocomplete="off" spellcheck="false">
            <div class="neden"></div>
          </div>
          <div class="ibanYardim">
            <label class="kucuk">Kayıtlı IBAN'lar</label>
            <div class="ibanSatir">
              <select id="ibanKayitli"><option value="">— kayıtlı IBAN seç —</option></select>
              <button type="button" onclick="ibanKaydet()">Bu IBAN'ı kaydet</button>
              <button type="button" onclick="ibanSil()">Seçileni sil</button>
            </div>
            <div class="ipucu">Sık kullandığınız alacaklı/büro IBAN'larını bir kez kaydedin, sonra tek tıkla seçin.</div>
          </div>
        </div>
      </div>

      <div class="kart">
        <div id="ekAlacaklilar"></div>
        <div style="margin-top:8px"><button type="button" id="alacakliEkleBtn" onclick="alacakliEkle()">➕ Alacaklı Ekle</button></div>
        <h3>4. Borçlular (ve Kefiller) <span class="bosluk"></span><button type="button" onclick="borcluEkle()">+ Borçlu Ekle</button></h3>
        <div class="sifatKutu" id="cirantaSoru">
          <b>Bonoda / çekte başka ciranta var mı?</b>
          <label><input type="radio" name="baskaCiranta" value="hayir" checked onchange="cirantaSorusu('hayir')"> Hayır</label>
          <label><input type="radio" name="baskaCiranta" value="evet" onchange="cirantaSorusu('evet')"> Evet</label>
          <div class="cirantaUyari" id="cirantaUyari" style="display:none">⚠ Uyarı: Bonoda/çekte yer alan diğer cirantaları borçlu olarak aşağıya elle giriniz.
            <button type="button" onclick="cirantaEkle()">+ Ciranta (Borçlu) Ekle</button>
          </div>
        </div>
        <div id="borclular"></div>
      </div>

      <div id="tarafKimlikKontrol" style="margin:12px 0;padding:10px 12px;background:#f8faff;border:2px solid #1e3a8a;border-radius:8px"></div>
      <div style="display:flex;gap:12px;align-items:center;flex-wrap:wrap">
        <button class="ana" id="xmlBtn" onclick="onizlemeAc()">👁️ Takip Talebini Önizle &amp; UYAP XML Oluştur</button>
        <button class="ana" id="ilamXmlBtn" style="display:none" onclick="onizlemeAc()">👁️ İlam Takip Talebini Önizle &amp; XML Oluştur</button>
        <button class="ana" id="ekXmlBtn" style="display:none" onclick="onizlemeAc()">👁️ Takip Talebini Önizle &amp; UYAP XML Oluştur</button>
        <span class="kucuk">Önizlemede tüm kalemleri ve uyarıları kontrol edip tek tuşla XML indirebilirsiniz.</span>
      </div>
      <div id="sonuc"></div>
    </div>
  </div>
</main>
<!-- GLOBAL TAKİP TALEBİ ÖNİZLEME & KONTROL MODALI (TÜM SEKMELER) -->
<div class="modalArka" id="onizlemeModal">
  <div class="modalKutu">
    <div class="modalBaslik">
      <h3 style="margin:0">👁️ Takip Talebi Önizleme &amp; Son Kontrol</h3>
      <button type="button" onclick="onizlemeKapat()">✕ Kapat</button>
    </div>
    <div id="onizlemeIcerik"></div>
    <div id="onizlemeKirmiziOnayKutu" style="display:none;margin:10px 0;padding:10px 12px;background:#fdecea;border:2px solid #b42318;border-radius:8px;color:#7a1610;font-size:13px">
      <label><input type="checkbox" id="onizlemeKirmiziOnay"> <b>Yukarıdaki KIRMIZI hukuki uyarıları okudum; sorumluluk tarafıma ait olmak üzere UYAP XML dosyasını yine de oluşturmak istiyorum.</b></label>
    </div>
    <div style="display:flex;gap:10px;justify-content:flex-end;margin-top:14px;flex-wrap:wrap">
      <button type="button" onclick="onizlemeKapat()" style="padding:10px 16px">✏️ Düzenlemeye Dön</button>
      <button type="button" class="ana" id="onizlemeOnaylaBtn" onclick="onizlemeOnaylaVeIndir()">✅ Onayla ve UYAP XML İndir</button>
    </div>
  </div>
</div>
<div id="ayarlarModal" class="modalArka" onclick="if(event.target===this)ayarlarKapat()">
  <div class="modalKutu" style="max-width:720px">
    <div class="modalBaslik">
      <h3 style="margin:0;color:var(--ana)">⚙️ Ayarlar — Vekil &amp; API Anahtarları</h3>
      <button type="button" onclick="ayarlarKapat()">✕ Kapat</button>
    </div>
    <div id="ayarDurumMesaj" style="display:none;margin-bottom:10px;padding:9px 12px;border-radius:8px;font-size:13.5px;font-weight:600"></div>

    <div class="onizlemeBolum">
      <h4>1. Ofis Ortak Gemini Anahtarı (Fotoğraf / PDF Otomatik Okuma)</h4>
      <div class="kucuk" style="margin-bottom:8px">Anahtarınız yalnızca bu bilgisayarda yerel ayar dosyasında saklanır, internete veya GitHub'a gönderilmez. Ücretsiz anahtar: <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">aistudio.google.com/apikey</a></div>
      <div id="ayarGeminiDurum" class="kucuk" style="margin-bottom:6px;font-weight:600"></div>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <input type="password" id="ayarGeminiKey" placeholder="AIza... (mevcut anahtarı korumak için boş bırakın)" style="flex:1;min-width:240px;padding:8px 10px;border:1.5px solid #c9dcf0;border-radius:7px;font:inherit">
        <button type="button" onclick="const e=$('#ayarGeminiKey');e.type=e.type==='password'?'text':'password'">👁 Göster</button>
        <label style="font-size:12.5px;cursor:pointer"><input type="checkbox" id="ayarGeminiTemizle" style="width:auto"> Anahtarı sil</label>
      </div>
<details id="kurulumRehberAyar" class="kurulumRehber kurulumRehberAyar" data-kurulum-rehber open>
<summary>📖 MUTLAKA BENİ OKU! İlk Kurulum ve Ücretsiz Gemini Anahtarı Nasıl Alınır?</summary>
<div class="kurulumBaslik">⚠️ MUTLAKA BENİ OKU!</div>
<div class="kurulumUyari"><p><strong>Gemini API anahtarı girilmeden İlam (Mahkeme Kararı), fotoğraf veya taranmış PDF belgelerinin okunması mümkün değildir!</strong></p><p>Program elle veri girişiyle de XML üretebilir; ancak fotoğraf/PDF'den otomatik okuma ve yapay zekâ XML kontrolü için ücretsiz Gemini anahtarı şarttır.</p></div>
<ol>
<li><strong>Siteyi aç:</strong> <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer">aistudio.google.com/apikey</a> adresine tıkla (tamamen Google'ın kendi resmi ve ücretsiz sayfasıdır, kredi kartı istemez).</li>
<li><strong>Gmail ile gir:</strong> Normal Gmail (Google) hesabınla giriş yap.</li>
<li><strong>Anahtar oluştur:</strong> Ekrandaki mavi <strong>"Create API key"</strong> (API anahtarı oluştur) düğmesine bas.</li>
<li><strong>Kopyala:</strong> Ekranda <strong><code>AIza...</code></strong> diye başlayan uzun bir şifre çıkacak. Yanındaki <strong>"Copy"</strong> (Kopyala) düğmesine bas.</li>
<li><strong>Programa yapıştır:</strong> Bu programda sağ üstteki <strong>⚙️ Ayarlar / Vekil / API</strong> (mobilde <strong>⚙️ Ayarlar</strong>) düğmesine bas → <strong>Gemini API Anahtarı</strong> kutusuna yapıştır → <strong>Kaydet</strong> de.</li>
</ol>
<p style="margin-top:8px;padding:8px 10px;background:#eef6ff;border-left:4px solid #1d4ed8;border-radius:6px;font-size:13px"><b>🛡️ Gizlilik, Maskeleme ve Yapay Zekâsız Mod (v1.30):</b> UDF ve metinli PDF belgeleri önce bilgisayarınızda yerelde okunur. UDF ve metinli PDF'lerde tespit edilen kişi, şirket ve avukat adları ile TC, VKN, MERSİS, IBAN, telefon ve adres bilgileri yapay zekâya gönderilmeden önce cihazda maskelenir; yanıt dönünce yerelde geri yüklenir. Metin katmanı bulunan PDF sayfalarının görüntüsü gönderilmez. Fotoğraf ve taranmış belgeler maskelenmeden görüntü olarak gönderilir. Metinde etiketsiz geçen veya tespit edilemeyen adlar maskelenemeyebilir. Hiçbir verinin dışarı gönderilmesini istemiyorsanız Ayarlar veya üst çubuktan <b>Yapay Zekâsız Mod</b>u açabilirsiniz.</p>
<p class="kurulumSon"><em>Hepsi bu kadar! Sadece 1 kez yaparsın, bilgisayarında/telefonunda saklanır ve yeni sürümlerde bile tekrar sormaz. Anahtarın kimseyle paylaşılmaz, sadece kendi cihazından doğrudan Google'a gider.</em></p>
</details>
    </div>

    <div class="onizlemeBolum">
      <h4>2. Çapraz Teyit (OpenRouter Ücretsiz / Alibaba DashScope)</h4>
      <div class="kucuk" style="margin-bottom:8px">İsteğe bağlıdır. Açık olduğunda ikinci bir yapay zekâ modeli Gemini okumasını bağımsız olarak teyit eder.</div>
      <div style="margin-bottom:8px"><label style="cursor:pointer;font-weight:600"><input type="checkbox" id="ayarQwenAktif" style="width:auto"> Çapraz teyidi etkinleştir</label></div>
      <div class="izgara">
        <div class="alan"><label>Sağlayıcı</label>
          <select id="ayarQwenSaglayici" onchange="ayarQwenSaglayiciSec()">
            <option value="openrouter">OpenRouter (Ücretsiz — openrouter/free)</option>
            <option value="dashscope">Alibaba DashScope (Qwen)</option>
            <option value="custom">Özel OpenAI Uyumlu Endpoint</option>
          </select>
        </div>
        <div class="alan"><label>Model</label><input id="ayarQwenModel" value="openrouter/free"></div>
        <div class="alan genis"><label>Endpoint URL</label><input id="ayarQwenEndpoint" value="https://openrouter.ai/api/v1/chat/completions"></div>
        <div class="alan genis"><label>OpenRouter / Qwen API Anahtarı <span id="ayarQwenKeyDurum" class="kucuk"></span></label>
          <input type="password" id="ayarQwenApiKey" placeholder="sk-or-v1-... (mevcut anahtarı korumak için boş bırakın)">
        </div>
      </div>
    </div>

    <div class="onizlemeBolum">
      <h4>3. Varsayılan Vekil Bilgileri (İsteğe Bağlı — Bir Kez Kaydedin)</h4>
      <div class="kucuk" style="margin-bottom:8px">Kaydedilen vekil bilgileri bu bilgisayarda saklanır ve takip formlarında doğrudan seçilebilir hale gelir.</div>
      <div class="izgara">
        <div class="alan"><label>Ad Soyad</label><input id="ayarVekilAd" placeholder="Av. Ad Soyad"></div>
        <div class="alan"><label>TC Kimlik No</label><input id="ayarVekilTc" placeholder="11 haneli TC"></div>
        <div class="alan"><label>Baro</label><input id="ayarVekilBaro" placeholder="Örn: Antalya Barosu"></div>
        <div class="alan"><label>Baro Sicil No</label><input id="ayarVekilSicil" placeholder="Sicil No"></div>
        <div class="alan"><label>Büro Adı</label><input id="ayarVekilBuro" placeholder="Hukuk Bürosu Adı"></div>
        <div class="alan"><label>Telefon</label><input id="ayarVekilTel" placeholder="05xx xxx xx xx"></div>
        <div class="alan genis"><label>Adres</label><input id="ayarVekilAdres" placeholder="Açık büro adresi"></div>
        <div class="alan"><label>İl</label><input id="ayarVekilIl" placeholder="Örn: ANTALYA"></div>
        <div class="alan"><label>İlçe</label><input id="ayarVekilIlce" placeholder="Örn: ALANYA"></div>
        <div class="alan genis"><label>IBAN (Varsayılan)</label><input id="ayarVekilIban" placeholder="TR00 0000 ..."></div>
      </div>
    </div>

    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:12px;flex-wrap:wrap">
      <span id="ayarDosyaYolu" class="kucuk"></span>
      <div style="display:flex;gap:8px">
        <button type="button" onclick="ayarlarKapat()">Vazgeç</button>
        <button type="button" class="ana" id="ayarKaydetBtn" onclick="ayarlarKaydet()">💾 Ayarları Kaydet</button>
      </div>
    </div>
  </div>
</div>

<div id="yukleniyor"><div class="donen"></div><div>Belge okunuyor…</div><div class="kucuk">Genellikle 10–30 saniye sürer.</div></div>

<div class="modalArka" id="kameraModal" onclick="if(event.target===this)kameraKapat()">
  <div class="modalKutu">
    <div class="modalBaslik">
      <h3 style="margin:0">📷 Anlık Kamera ile Belge Çek</h3>
      <button type="button" onclick="kameraKapat()" style="background:none;border:none;font-size:22px;cursor:pointer;color:#1f4973">✕</button>
    </div>
    <div id="kameraHata" class="vekBannerUyari" style="display:none;margin-bottom:10px"></div>
    <video id="kameraVideo" autoplay playsinline muted></video>
    <canvas id="kameraCanvas" style="display:none"></canvas>
    <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:12px">
      <button type="button" class="kuyrukOkuBtn" id="kameraCekBtn" style="width:auto;padding:10px 20px" onclick="kameraFotoCek()">📸 Fotoğraf Çek ve Listeye Ekle</button>
      <button type="button" class="yukleAksiyonBtn" onclick="kameraKapat()">Kapat</button>
    </div>
  </div>
</div>

<script src="/donemsel_faiz.js"></script>
<script src="/uets.js"></script>
<script src="/manuel_faiz.js"></script>
<script src="/v122.js"></script>
<script src="/v125.js"></script>
<script src="/v130.js"></script>
<script src="/v129.js"></script>
<script src="/v135.js"></script>
<script src="/v136.js"></script>
<script src="/v138.js"></script>
<script src="/v139.js"></script>
<script src="/v137.js"></script>
<script src="/v140.js"></script>
<script>
const $ = s => document.querySelector(s);
let durum = {onizleme:[], sayfa:0, zoom:1, faizElle:false, komisyonElle:false, kurElle:false, mesaj:"", kaynak:""};
let borcluVeri = [];
const TARAF_ALAN = [["iban","IBAN"],["tip","Kişi / Kurum"],["ad","Ad / Unvan"],["kimlik","TC / Vergi No"],["adres","Adres"],["il","İl"],["ilce","İlçe"],["vergi_dairesi","Vergi Dairesi"],["mersis","MERSİS"]];
const ZORUNLU = ["senet.tur","senet.tutar","senet.para","senet.vade","senet.tanzim"];

function esc(s){ return String(s==null?"":s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }
function trSayi(x, b){ if(b===undefined) b=2; if(x===null||x===undefined||x==="") return ""; return Number(x).toLocaleString("tr-TR",{minimumFractionDigits:b,maximumFractionDigits:b}); }
function sayiOku(s){ if(s===null||s===undefined) return null; s=String(s).trim().replace(/\s/g,""); if(!s) return null;
  if(s.includes(",")&&s.includes(".")){ s = s.lastIndexOf(",")>s.lastIndexOf(".") ? s.replace(/\./g,"").replace(",",".") : s.replace(/,/g,""); }
  else if(s.includes(",")) s=s.replace(",",".");
  else if(s.includes(".")){ const p=s.split("."); if(p.length>2||(p.length===2&&p[1].length===3)) s=s.replace(/\./g,""); }
  const f=parseFloat(s); return isNaN(f)?null:f; }


function guncellemeBannerGoster(g){
  const b=document.getElementById("guncellemeBanner"); if(!b) return;
  if(!g || !g.yeni_var){ b.style.display="none"; return; }
  const v="v"+String(g.son||"").replace(/^v/i,"");
  if(g.frozen){
    b.innerHTML='<b>Yeni sürüm hazır ('+esc(v)+')</b> — şu an kullandığınız sürüm v'+esc(g.mevcut)+'. <button class="ana" style="font-size:14px;padding:6px 14px;margin-left:10px" id="guncelleBtn" onclick="simdiGuncelle()">Şimdi Güncelle</button> <a href="https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/latest/download/UYAP-XML-Kolay-Icra-Takip.exe" target="_blank" rel="noopener noreferrer" style="display:inline-block;margin-left:10px;padding:6px 12px;border:1px solid #c9a64b;border-radius:6px;background:#fff;color:#204c78;font-size:14px;font-weight:600;text-decoration:none">📥 Manuel İndir</a> <span id="guncelleDurum"></span>';
  }else{
    b.innerHTML='<b>Yeni sürüm hazır ('+esc(v)+')</b> — şu an kullandığınız sürüm v'+esc(g.mevcut)+'. <a href="'+esc(g.sayfa||"https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/latest")+'" target="_blank" rel="noopener">Yeni sürümü indir</a> <a href="https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI/releases/latest/download/UYAP-XML-Kolay-Icra-Takip.exe" target="_blank" rel="noopener noreferrer" style="display:inline-block;margin-left:10px;padding:6px 12px;border:1px solid #c9a64b;border-radius:6px;background:#fff;color:#204c78;font-size:14px;font-weight:600;text-decoration:none">📥 Manuel İndir</a>';
  }
  b.style.display="block";
}
async function simdiGuncelle(){
  const btn=document.getElementById("guncelleBtn"), d=document.getElementById("guncelleDurum");
  if(btn) btn.disabled=true; if(d) d.textContent="İndiriliyor, lütfen bekleyin…";
  try{
    const r=await fetch("/api/guncelle",{method:"POST"}); const j=await r.json();
    if(!j.ok){ if(d) d.textContent=j.hata||"Güncelleme yapılamadı"; if(btn) btn.disabled=false; return; }
    if(d) d.textContent=j.mesaj||"Yeniden başlatılıyor…";
    let n=0; const t=setInterval(async()=>{ n++; try{ const x=await fetch("/",{cache:"no-store"}); if(x.ok && n>3){ clearInterval(t); location.reload(); } }catch(e){} if(n>60){ clearInterval(t); if(d) d.textContent="Program yeniden açılmadıysa masaüstündeki/klasördeki .exe dosyasını tekrar açın."; } }, 1500);
  }catch(e){
    if(d) d.textContent="Program yeniden başlatılıyor…";
    setTimeout(()=>location.reload(), 8000);
  }
}

async function baslangic(){
  try{
    const r = await fetch("/api/durum"); const j = await r.json();
    const f=j.faiz;
    if(j.surum && $("#surumRozet")) $("#surumRozet").textContent = "v" + j.surum; if(j.surum && $("#altSurum")) $("#altSurum").textContent = "v" + j.surum;
    const kaynakTemiz = String((f && f.kaynak) || "").trim().replace(/^\(+/, "").replace(/\)+$/, "");
    $("#faizRozet").textContent = (f && f.ticari!=null) ? ("TCMB: Ticari (TL bono/çek) %" + trSayi(f.ticari) + " · Adi %" + trSayi(f.kanuni) + (kaynakTemiz ? " (" + kaynakTemiz + ")" : "")) : "TCMB faiz oranları alınamadı";
    $("#faizRozet").title = ((f && f.ticari_dayanak)||"") + " | " + ((f && f.kanuni_dayanak)||"");
    geminiRozetGuncelle(!!j.gemini);
    $("#takip").value = j.bugun;
    if(j.cek_banka_limiti && j.cek_banka_limiti.tutar){ cekBankaLimitiAyarla(j.cek_banka_limiti); }
    guncellemeBannerGoster(j.guncelleme); if(j.guncelleme && !j.guncelleme.denetlendi){ setTimeout(async()=>{ try{ const r2=await fetch("/api/durum"); const j2=await r2.json(); guncellemeBannerGoster(j2.guncelleme);}catch(e){} }, 6000); }
    const v=$("#vekiller"); v.innerHTML="";
    const liste = (j.vekiller || []).concat([{secim:"4",ad:"Alacaklı Vekili (Kendi Bilgileriniz)"},{secim:"yok",ad:"Vekilsiz / Asil Takip"}]);
    const varsayilan = liste[0].secim;
    liste.forEach(x=>{ const l=document.createElement("label"); l.innerHTML='<input type="radio" name="vekil" value="'+x.secim+'">'+esc(x.ad); if(x.secim===varsayilan){l.classList.add("secili"); l.querySelector("input").checked=true;} v.appendChild(l); });
    $("#digerVekil").style.display = (varsayilan==="4")?"grid":"none";
    v.querySelectorAll("input").forEach(i=>i.onchange=()=>{ v.querySelectorAll("label").forEach(l=>l.classList.toggle("secili", l.querySelector("input").checked)); $("#digerVekil").style.display = (vekilSecim()==="4")?"grid":"none"; });
  }catch(e){ $("#faizRozet").textContent="Sunucuya ulaşılamadı"; }
}
function alacakliVekilBaslangicSec(){ document.querySelectorAll('#vekiller label').forEach(l=>l.classList.toggle("secili",l.querySelector("input").checked)); document.getElementById("digerVekil").style.display=vekilSecim()==="4"?"grid":"none"; }
function vekilSecim(){ const s=document.querySelector("input[name=vekil]:checked"); return s?s.value:"yok"; }
async function vekilKaydet(){
  const r = await fetch("/api/vekil-kaydet",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({adsoyad:$("#dv_adsoyad").value,tc:$("#dv_tc").value,buro:$("#dv_buro").value,adres:$("#dv_adres").value,il:$("#dv_il").value,ilce:$("#dv_ilce").value})});
  const j = await r.json();
  if(!j.ok){ alert(j.hata||"Kaydedilemedi"); return; }
  location.reload();
}

const birak=$("#birak"), dosya=$("#dosya");
const anaKuyruk=[], ustVekKuyruk=[];
// v1.12.0: İlam / Kira / Nafaka / Genel Haciz kartlarının kendi çoklu dosya listeleri
const sekmeKuyruklari = {ilam:[], kira:[], nafaka:[], genel:[], rehin:[]};
function kuyrukBulMasa(hedef){ if(hedef==="vekalet") return ustVekKuyruk; if(sekmeKuyruklari[hedef]) return sekmeKuyruklari[hedef]; return anaKuyruk; }
let sonVekaletnameMuvekkil=null, aktifKameraHedef="ana", kameraStream=null;


// ---------- v1.9.0: dosyayı input sıfırlanmadan ÖNCE belleğe kopyala + 0 bayt kontrolü ----------
const BOS_DOSYA_MESAJ = "Seçilen dosya 0 bayt (boş). Dosya indirme yarıda kesilmiş veya bozuk olabilir; PDF'yi yeniden indirip deneyin.";
async function dosyalariBellegeAlMasa(fileList){
  const out = [];
  for(const f of Array.from(fileList || [])){
    if(!f) continue;
    let buf;
    try { buf = await f.arrayBuffer(); } catch(e) { buf = new ArrayBuffer(0); }
    out.push(new File([buf], f.name || "belge", {type: f.type || "", lastModified: f.lastModified || Date.now()}));
  }
  return out;
}
function bosDosyalariAyiklaMasa(files){
  const bos = files.filter(f => !f || !f.size);
  if(bos.length) alert(BOS_DOSYA_MESAJ + (bos.length && bos[0] && bos[0].name ? "\n(" + bos[0].name + ")" : ""));
  return files.filter(f => f && f.size);
}
function calismaAcikMiMasa(){ const cal = $("#calisma"); return !!(cal && getComputedStyle(cal).display !== "none"); }
async function calismaBelgeYukleMasa(files){
  files = bosDosyalariAyiklaMasa(files);
  if(!files.length) return;
  const tur = (typeof durum !== "undefined" && durum.aktifSekme) || aktifUstSekmeBul();
  if(tur === "ilam") return ilamDosyaYukle(files);
  if(tur === "kira") return kiraDosyaYukle(files);
  if(tur === "nafaka") return nafakaDosyaYukle(files);
  if(tur === "genel") return genelDosyaYukle(files);
  if(tur === "rehin") return rehinDosyaYukle(files);
  return dosyalariYukle(files);
}
async function masaGirdiSecildi(hedef, input){
  const fs = Array.from(input.files || []);
  let kopya = [];
  try { kopya = await dosyalariBellegeAlMasa(fs); } finally { input.value = ""; }
  if(!kopya.length) return;
  if(hedef === "ana" && calismaAcikMiMasa()){ kopya = bosDosyalariAyiklaMasa(kopya); if(kopya.length) await calismaDosyalariUygulaMasa(kopya, false); return; }
  kopya = bosDosyalariAyiklaMasa(kopya);
  if(kopya.length) kuyrugaEkleMasa(hedef, kopya);
}

// ---------- v1.9.0: çalışma ekranında ➕ Sayfa Ekle / 🔄 Başka belge + toplu sürükle-bırak (25 sayfaya kadar) ----------
const MAX_SAYFA_JS = 25;
const MAX_DOSYA_TOPLU = 25;
let calismaBelgeDosyalari = [];
function topluSinirlaMasa(files){
  if(files.length > MAX_DOSYA_TOPLU){ alert("Tek seferde en fazla " + MAX_DOSYA_TOPLU + " dosya/sayfa eklenebilir. İlk " + MAX_DOSYA_TOPLU + " dosya alındı."); return files.slice(0, MAX_DOSYA_TOPLU); }
  return files;
}
async function calismaOnizlemeYenileMasa(){
  if(!calismaBelgeDosyalari.length) return;
  try{
    const r = await fetch("/api/onizleme", {method:"POST", headers:{"Content-Type":"application/json"}, body: await dosyalarJsonGovde(calismaBelgeDosyalari)});
    const j = await r.json();
    if(j && j.ok && Array.isArray(j.onizleme) && j.onizleme.length){ durum.onizleme = j.onizleme; durum.sayfa = 0; durum.zoom = durum.zoom || 1; onizlemeGoster(); }
  }catch(e){}
}
async function bonoTopluOkuMasa(files){
  $("#yukleniyor").style.display="flex";
  try{
    const r = await fetch("/api/oku", {method:"POST", headers:{"Content-Type":"application/json"}, body: await dosyalarJsonGovde(files)});
    const j = await r.json();
    if(!r.ok || !j.ok) throw new Error(j.hata || "Okuma başarısız");
    formuDoldur(j);
  }catch(e){ alert("Belge okunamadı: " + e.message); }
  finally{ $("#yukleniyor").style.display="none"; }
}
async function calismaBelgeleriOkuMasa(){
  const tur = (typeof durum !== "undefined" && durum.aktifSekme) || aktifUstSekmeBul();
  const files = calismaBelgeDosyalari.slice();
  if(!files.length) return;
  if(tur === "ilam") await ilamDosyaYukle(files);
  else if(tur === "kira") await kiraDosyaYukle(files);
  else if(tur === "nafaka") await nafakaDosyaYukle(files);
  else if(tur === "genel") await genelDosyaYukle(files);
  else if(tur === "rehin") await rehinDosyaYukle(files);
  else await bonoTopluOkuMasa(files);
  if(sonVekaletnameMuvekkil) vekaletnameyiFormBossaUygula(sonVekaletnameMuvekkil, true);
  if(["ilam","kira","nafaka","genel","rehin"].includes(tur) || !durum.onizleme || !durum.onizleme.length) await calismaOnizlemeYenileMasa();
}
async function calismaDosyaSecildiMasa(input, ekle){
  const fs = Array.from(input.files || []);
  let kopya = [];
  try { kopya = await dosyalariBellegeAlMasa(fs); } finally { input.value = ""; }
  kopya = bosDosyalariAyiklaMasa(kopya);
  if(!kopya.length) return;
  await calismaDosyalariUygulaMasa(kopya, ekle);
}
async function calismaDosyalariUygulaMasa(kopya, ekle){
  kopya = topluSinirlaMasa(kopya);
  if(ekle && calismaBelgeDosyalari.length) calismaBelgeDosyalari = topluSinirlaMasa(calismaBelgeDosyalari.concat(kopya));
  else calismaBelgeDosyalari = kopya;
  await calismaBelgeleriOkuMasa();
}
function dosyaBoyutMasa(b){ if(!b||b<1024) return (b||0)+" B"; if(b<1048576) return (b/1024).toFixed(0)+" KB"; return (b/1048576).toFixed(1)+" MB"; }
function pdfMiMasa(f){ return !!(f && (f.type==="application/pdf" || /\.pdf$/i.test(f.name||""))); }
function dosyaBase64Masa(f){
  return new Promise((res,rej)=>{ const fr=new FileReader(); fr.onload=()=>res(String(fr.result||"").split(",")[1]||""); fr.onerror=rej; fr.readAsDataURL(f); });
}
async function dosyalarJsonGovde(files){
  const out=[];
  for(const f of files){
    const b64 = await dosyaBase64Masa(f);
    if(!b64) throw new Error(BOS_DOSYA_MESAJ);
    out.push({ad: f.name || "belge.png", b64: b64});
  }
  if(!out.length) throw new Error("En az bir dosya ekleyin.");
  return JSON.stringify({dosyalar: out});
}

function kuyrukCizMasa(hedef){
  const k = kuyrukBulMasa(hedef);
  const sekme = !!sekmeKuyruklari[hedef];
  const panel = $(sekme ? "#"+hedef+"KuyrukPanel" : (hedef==="vekalet" ? "#ustVekKuyrukPanel" : "#anaKuyrukPanel"));
  const grid = $(sekme ? "#"+hedef+"KuyrukGrid" : (hedef==="vekalet" ? "#ustVekKuyrukGrid" : "#anaKuyrukGrid"));
  const sayi = $(sekme ? "#"+hedef+"KuyrukSayi" : (hedef==="vekalet" ? "#ustVekKuyrukSayi" : "#anaKuyrukSayi"));
  const btn = $(sekme ? "#"+hedef+"KuyrukOkuBtn" : (hedef==="vekalet" ? "#ustVekOkuBtn" : "#anaKuyrukOkuBtn"));
  if(!panel || !grid) return;
  if(!k.length){ panel.style.display="none"; grid.innerHTML=""; return; }
  panel.style.display="block";
  if(sayi) sayi.textContent = (hedef==="vekalet" ? "Eklenen Vekaletname (" : "Eklenen Belgeler (") + k.length + ")";
  if(btn) btn.textContent = (hedef==="vekalet" ? "📜 Vekaletnameden Müvekkil Bilgilerini Oku (" : "🔍 Eklenen Belgeleri Oku (") + k.length + " dosya)";
  grid.innerHTML="";
  k.forEach((o, idx)=>{
    const chip=document.createElement("div"); chip.className="kuyrukChip";
    if(o.pdf){ chip.innerHTML='<div class="kuyrukPdfRozet">PDF</div>'; }
    else { const img=document.createElement("img"); img.className="kuyrukThumb"; img.src=o.url||""; img.alt=o.file.name||"Fotoğraf"; chip.appendChild(img); }
    const b=document.createElement("div"); b.className="kuyrukBilgi";
    const adEl=document.createElement("div"); adEl.className="kuyrukAd"; adEl.textContent=o.file.name||("Belge "+(idx+1));
    const boyEl=document.createElement("div"); boyEl.className="kuyrukBoyut"; boyEl.textContent=dosyaBoyutMasa(o.file.size);
    b.appendChild(adEl); b.appendChild(boyEl); chip.appendChild(b);
    const sil=document.createElement("button"); sil.type="button"; sil.className="kuyrukSil"; sil.textContent="✕"; sil.title="Kaldır";
    sil.onclick=(ev)=>{ ev.stopPropagation(); if(o.url){ try{URL.revokeObjectURL(o.url);}catch(e){} } k.splice(idx,1); kuyrukCizMasa(hedef); };
    chip.appendChild(sil);
    grid.appendChild(chip);
  });
}

function kuyrugaEkleMasa(hedef, fileList){
  const k = kuyrukBulMasa(hedef);
  for(const f of Array.from(fileList||[])){
    if(!f) continue;
    if(k.length >= MAX_DOSYA_TOPLU){ alert("Listeye en fazla " + MAX_DOSYA_TOPLU + " dosya/sayfa eklenebilir."); break; }
    const pdf=pdfMiMasa(f);
    let url="";
    if(!pdf){ try{url=URL.createObjectURL(f);}catch(e){} }
    k.push({file:f, pdf:pdf, url:url});
  }
  kuyrukCizMasa(hedef);
}

function kuyrukTemizleMasa(hedef){
  const k = kuyrukBulMasa(hedef);
  k.forEach(o=>{ if(o.url){ try{URL.revokeObjectURL(o.url);}catch(e){} } });
  k.length=0;
  kuyrukCizMasa(hedef);
}

async function kameraAc(hedef){
  aktifKameraHedef = hedef || "ana";
  const modal = $("#kameraModal"), video = $("#kameraVideo"), hata = $("#kameraHata"), cekBtn = $("#kameraCekBtn");
  if(!modal) return;
  modal.style.display="flex";
  if(hata){ hata.style.display="none"; hata.textContent=""; }
  if(cekBtn) cekBtn.disabled=true;
  try{
    if(!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) throw new Error("Bu tarayıcıda kamera erişimi desteklenmiyor.");
    kameraStream = await navigator.mediaDevices.getUserMedia({video: {facingMode: "environment"}, audio: false});
    video.srcObject = kameraStream;
    if(cekBtn) cekBtn.disabled=false;
  }catch(e){
    if(hata){
      hata.style.display="block";
      hata.innerHTML = "⚠️ Kamera açılamadı (" + (e.message||"izin yok") + "). Bunun yerine bilgisayarınızdan fotoğraf seçebilirsiniz: "
        + '<button type="button" class="yukleAksiyonBtn" style="padding:4px 10px;font-size:12.5px;margin-left:6px" onclick="kameraKapat();document.getElementById(\'' + (aktifKameraHedef==="vekalet"?"ustVekFoto":(sekmeKuyruklari[aktifKameraHedef]?aktifKameraHedef+"Foto":"dosyaFoto")) + '\').click()">🖼️ Fotoğraf Seç</button>';
    }
  }
}

function kameraKapat(){
  const modal = $("#kameraModal"), video = $("#kameraVideo");
  if(kameraStream){ kameraStream.getTracks().forEach(t=>t.stop()); kameraStream=null; }
  if(video) video.srcObject=null;
  if(modal) modal.style.display="none";
}

function kameraFotoCek(){
  const video = $("#kameraVideo"), canvas = $("#kameraCanvas");
  if(!video || !video.videoWidth) return;
  canvas.width = video.videoWidth; canvas.height = video.videoHeight;
  canvas.getContext("2d").drawImage(video, 0, 0);
  canvas.toBlob(blob=>{
    if(!blob) return;
    const ad = "kamera_" + new Date().toISOString().replace(/[:.T-]/g,"").slice(0,14) + ".jpg";
    const file = new File([blob], ad, {type:"image/jpeg"});
    kuyrugaEkleMasa(aktifKameraHedef, [file]);
    kameraKapat();
  }, "image/jpeg", 0.9);
}

function aktifUstSekmeBul(){
  const b = document.querySelector("#evrakSekme button.aktif");
  return b ? (b.dataset.evrak || "bono") : "bono";
}

async function anaKuyruguOku(){
  if(!anaKuyruk.length) return;
  const files = anaKuyruk.map(o=>o.file);
  calismaBelgeDosyalari = files.slice();
  const tur = aktifUstSekmeBul();
  if(tur==="ilam"){ belgesizBasla("ilam"); await ilamDosyaYukle(files); }
  else if(tur==="kira"){ belgesizBasla("kira"); await kiraDosyaYukle(files); }
  else if(tur==="nafaka"){ belgesizBasla("nafaka"); await nafakaDosyaYukle(files); }
  else if(tur==="genel"){ belgesizBasla("genel"); await genelDosyaYukle(files); }
  else if(tur==="rehin"){ belgesizBasla("rehin"); await rehinDosyaYukle(files); }
  else {
    $("#yukleniyor").style.display="flex";
    try{
      const body = await dosyalarJsonGovde(files);
      const r = await fetch("/api/oku", {method:"POST", headers:{"Content-Type":"application/json"}, body:body});
      const j = await r.json();
      if(!r.ok || !j.ok) throw new Error(j.hata||"Okuma başarısız");
      formuDoldur(j);
    }catch(e){ alert("Belgeler okunamadı: " + e.message); }
    finally{ $("#yukleniyor").style.display="none"; }
  }
  if(sonVekaletnameMuvekkil) vekaletnameyiFormBossaUygula(sonVekaletnameMuvekkil, true);
}

function vekaletnameyiFormBossaUygula(j, sadeceBossa){
  if(!j || !girdiBul("alacakli.ad")) return;
  if(sadeceBossa){
    const doluAd = (girdiBul("alacakli.ad").value||"").trim();
    const doluKim = (girdiBul("alacakli.kimlik") ? girdiBul("alacakli.kimlik").value||"" : "").trim();
    if(doluAd || doluKim) return;
  }
  vekaletnameUygula(j);
}

async function ustVekaletnameOku(){
  const d = $("#ustVekDurum"), rozet = $("#ustVekRozet");
  if(!ustVekKuyruk.length){ if(d) d.innerHTML='<div class="vekBannerUyari">Önce vekaletname dosyası ekleyin.</div>'; return; }
  const btn = $("#ustVekOkuBtn");
  $("#yukleniyor").style.display="flex";
  if(btn) btn.disabled=true;
  if(d) d.innerHTML='<div class="vekBannerUyari">Vekaletname okunuyor ('+ustVekKuyruk.length+' dosya)…</div>';
  try{
    const body = await dosyalarJsonGovde(ustVekKuyruk.map(o=>o.file));
    const r = await fetch("/api/vekaletname-oku", {method:"POST", headers:{"Content-Type":"application/json"}, body:body});
    const j = await r.json();
    if(!r.ok || !j.ok) throw new Error(j.hata || "Vekaletname okunamadı");
    sonVekaletnameMuvekkil = j;
    if(girdiBul("alacakli.ad")) vekaletnameUygula(j);
    const ad = (j.ad && j.ad.deger) ? j.ad.deger : "—";
    const kim = (j.kimlik && j.kimlik.deger) ? j.kimlik.deger : "";
    if(rozet){ rozet.textContent = "✓ Müvekkil Hazır: " + String(ad).slice(0,26); rozet.classList.add("ok"); }
    let html = '<div class="vekBannerOk"><b>✅ Müvekkil (Alacaklı) bilgileri okundu:</b> ' + String(ad).replace(/</g,"&lt;")
      + (kim ? ' · <b>' + String(kim).replace(/</g,"&lt;") + '</b>' : '')
      + (j.noter_ozet ? '<div style="margin-top:4px;font-size:12.5px">📜 ' + String(j.noter_ozet).replace(/</g,"&lt;") + '</div>' : '')
      + '<div style="margin-top:4px;font-size:12.5px">Tüm takip sekmelerinde Alacaklı alanlarına otomatik uygulanır.</div></div>';
    if(Array.isArray(j.okunamayan_alanlar) && j.okunamayan_alanlar.length){
      html += '<div class="vekBannerUyari"><b>⚠️ Okunamadı — elle doldurun:</b> ' + j.okunamayan_alanlar.join(", ").replace(/</g,"&lt;") + '</div>';
    }
    if(d) d.innerHTML = html;
  }catch(e){
    if(d) d.innerHTML = '<div class="vekBannerHata">Vekaletname okunamadı: ' + String(e.message||e).replace(/</g,"&lt;") + '</div>';
  }finally{
    $("#yukleniyor").style.display="none";
    if(btn) btn.disabled=false;
  }
}

dosya.onchange=()=>masaGirdiSecildi("ana", dosya);
if($("#dosyaFoto")) $("#dosyaFoto").onchange=e=>masaGirdiSecildi("ana", e.target);
if($("#dosyaPdf")) $("#dosyaPdf").onchange=e=>masaGirdiSecildi("ana", e.target);
if($("#ustVekFoto")) $("#ustVekFoto").onchange=e=>masaGirdiSecildi("vekalet", e.target);
if($("#ustVekPdf")) $("#ustVekPdf").onchange=e=>masaGirdiSecildi("vekalet", e.target);
["dragenter","dragover"].forEach(e=>{ document.addEventListener(e, ev=>{ev.preventDefault(); birak.classList.add("uzerinde");}); });
document.addEventListener("dragleave", ev=>{ev.preventDefault(); birak.classList.remove("uzerinde");});
document.addEventListener("drop", ev=>{ ev.preventDefault(); birak.classList.remove("uzerinde"); const sol=$("#sol"); if(sol) sol.classList.remove("birakUzerinde"); const fs=Array.from((ev.dataTransfer && ev.dataTransfer.files) || []); if(!fs.length) return; dosyalariBellegeAlMasa(fs).then(async k=>{ k = bosDosyalariAyiklaMasa(k); if(!k.length) return; if(!calismaAcikMiMasa()){ kuyrugaEkleMasa("ana", topluSinirlaMasa(k)); } else { const solUstu = !!(sol && ev.target && sol.contains(ev.target)); await calismaDosyalariUygulaMasa(k, solUstu); } }).catch(e=>alert("Belge okunamadı: " + e.message)); });
["dragenter","dragover"].forEach(e=>document.addEventListener(e, ev=>{ const sol=$("#sol"); if(sol && calismaAcikMiMasa() && ev.target && sol.contains(ev.target)) sol.classList.add("birakUzerinde"); }));
document.addEventListener("dragleave", ev=>{ const sol=$("#sol"); if(sol && (!ev.relatedTarget || !sol.contains(ev.relatedTarget))) sol.classList.remove("birakUzerinde"); });

// ---------- v1.12.0: İlam / Kira / Nafaka / Genel Haciz kartlarında çoklu dosya + toplu sürükle-bırak + kamera ----------
async function sekmeGirdiSecildiMasa(tur, input){
  const fs = Array.from(input.files || []);
  let kopya = [];
  try { kopya = await dosyalariBellegeAlMasa(fs); } finally { input.value = ""; }
  if(!kopya.length) return;
  kopya = bosDosyalariAyiklaMasa(kopya);
  if(kopya.length) kuyrugaEkleMasa(tur, kopya);
}
async function sekmeKuyruguOku(tur){
  const k = sekmeKuyruklari[tur];
  if(!k || !k.length){ alert("Önce belge/sayfa ekleyin."); return; }
  const files = k.map(o=>o.file);
  calismaBelgeDosyalari = files.slice();
  if(tur === "ilam") await ilamDosyaYukle(files);
  else if(tur === "kira") await kiraDosyaYukle(files);
  else if(tur === "nafaka") await nafakaDosyaYukle(files);
  else if(tur === "genel") await genelDosyaYukle(files);
  else if(tur === "rehin") await rehinDosyaYukle(files);
  if(sonVekaletnameMuvekkil) vekaletnameyiFormBossaUygula(sonVekaletnameMuvekkil, true);
  await calismaOnizlemeYenileMasa();
}
["ilam","kira","nafaka","genel","rehin"].forEach(tur=>{
  [tur+"Dosya", tur+"Foto", tur+"Pdf"].forEach(id=>{ const el = document.getElementById(id); if(el) el.addEventListener("change", e=>sekmeGirdiSecildiMasa(tur, e.target)); });
  const kutu = document.getElementById(tur+"Alani");
  if(!kutu) return;
  ["dragenter","dragover"].forEach(t=>kutu.addEventListener(t, ev=>{ ev.preventDefault(); ev.stopPropagation(); kutu.classList.add("uzerinde"); }));
  kutu.addEventListener("dragleave", ev=>{ if(!ev.relatedTarget || !kutu.contains(ev.relatedTarget)) kutu.classList.remove("uzerinde"); });
  kutu.addEventListener("drop", ev=>{
    ev.preventDefault(); ev.stopPropagation(); kutu.classList.remove("uzerinde");
    const fs = Array.from((ev.dataTransfer && ev.dataTransfer.files) || []);
    if(!fs.length) return;
    dosyalariBellegeAlMasa(fs).then(k=>{ k = bosDosyalariAyiklaMasa(k); if(k.length) kuyrugaEkleMasa(tur, k); }).catch(e=>alert("Belge eklenemedi: " + e.message));
  });
});

if($("#sayfaEkleDosya")) $("#sayfaEkleDosya").onchange = e => calismaDosyaSecildiMasa(e.target, true);
if($("#baskaBelgeDosya")) $("#baskaBelgeDosya").onchange = e => calismaDosyaSecildiMasa(e.target, false);

async function yukle(f){
  if(!f || !f.size){ alert(BOS_DOSYA_MESAJ); return; }
  $("#yukleniyor").style.display="flex";
  try{
    const r = await fetch("/api/oku",{method:"POST", headers:{"X-Dosya-Adi":encodeURIComponent(f.name),"Content-Type":"application/octet-stream"}, body:f});
    const j = await r.json();
    if(!r.ok || !j.ok) throw new Error(j.hata||"Okuma başarısız");
    formuDoldur(j);
  }catch(e){ alert("Belge okunamadı: "+e.message); }
  finally{ $("#yukleniyor").style.display="none"; }
}

function geminiRozetGuncelle(aktif){
  if(window.kurulumRehberSon !== !!aktif){
    document.querySelectorAll("[data-kurulum-rehber]").forEach(function(d){ d.open = !aktif; });
    window.kurulumRehberSon = !!aktif;
  }
  const g = $("#geminiRozet");
  if(!g) return;
  g.style.display = "";
  g.classList.toggle("aktif", !!aktif);
  g.classList.toggle("kapali", !aktif);
  g.textContent = aktif ? "✅ Gemini OCR aktif" : "⚙️ Gemini anahtarı yok (Ayarla)";
}

function ustSekmeSec(tur){
  const cal = $("#calisma");
  if(!cal || getComputedStyle(cal).display === "none"){
    belgesizBasla(tur);
  }else{
    evrakTuruSec(tur);
  }
}

async function ayarlarAc(){
  const modal = $("#ayarlarModal");
  if(!modal) return;
  const msg = $("#ayarDurumMesaj");
  if(msg) msg.style.display = "none";
  if($("#ayarGeminiKey")) $("#ayarGeminiKey").value = "";
  if($("#ayarGeminiTemizle")) $("#ayarGeminiTemizle").checked = false;
  if($("#ayarQwenApiKey")) $("#ayarQwenApiKey").value = "";
  try{
    const r = await fetch("/api/ayarlar");
    const j = await r.json();
    if(j.ok){
      const gd = $("#ayarGeminiDurum");
      if(gd){
        gd.textContent = j.gemini_tanimli
          ? ("Durum: ✅ Aktif (" + (j.gemini_kaynak==="ayarlar" ? "Yerel ayarlar" : "Ortam değişkeni") + ": " + j.gemini_maskeli + ")")
          : "Durum: ❌ Henüz Gemini API anahtarı girilmemiş";
        gd.style.color = j.gemini_tanimli ? "var(--yesil)" : "var(--kirmizi)";
      }
      const q = j.qwen || {};
      const lq = qwenAyarOku();
      if($("#ayarQwenAktif")) $("#ayarQwenAktif").checked = !!(q.aktif || lq.aktif);
      if($("#ayarQwenSaglayici")) $("#ayarQwenSaglayici").value = q.saglayici || lq.saglayici || "openrouter";
      if($("#ayarQwenModel")) $("#ayarQwenModel").value = q.model || lq.model || QWEN_VARSAYILAN_MODEL;
      if($("#ayarQwenEndpoint")) $("#ayarQwenEndpoint").value = q.endpoint || lq.endpoint || "https://openrouter.ai/api/v1/chat/completions";
      const qkd = $("#ayarQwenKeyDurum");
      if(qkd) qkd.textContent = q.api_key_tanimli ? ("(Kayıtlı: " + q.api_key_maskeli + ")") : "(Kayıtlı anahtar yok)";
      const vv = j.varsayilan_vekil || {};
      if($("#ayarVekilAd")) $("#ayarVekilAd").value = vv.adsoyad || "";
      if($("#ayarVekilTc")) $("#ayarVekilTc").value = vv.tc || "";
      if($("#ayarVekilBaro")) $("#ayarVekilBaro").value = vv.baro || "";
      if($("#ayarVekilSicil")) $("#ayarVekilSicil").value = vv.baro_sicil || "";
      if($("#ayarVekilBuro")) $("#ayarVekilBuro").value = vv.buro || "";
      if($("#ayarVekilTel")) $("#ayarVekilTel").value = vv.telefon || "";
      if($("#ayarVekilAdres")) $("#ayarVekilAdres").value = vv.adres || "";
      if($("#ayarVekilIl")) $("#ayarVekilIl").value = vv.il || "";
      if($("#ayarVekilIlce")) $("#ayarVekilIlce").value = vv.ilce || "";
      if($("#ayarVekilIban")) $("#ayarVekilIban").value = vv.iban || "";
      if($("#ayarDosyaYolu")) $("#ayarDosyaYolu").textContent = "Ayar dosyası: " + (j.ayar_dosyasi || "");
    }
  }catch(e){}
  modal.style.display = "flex";
}

function ayarlarKapat(){
  const modal = $("#ayarlarModal");
  if(modal) modal.style.display = "none";
}

function ayarQwenSaglayiciSec(){
  const s = $("#ayarQwenSaglayici").value;
  if(s === "openrouter"){
    $("#ayarQwenEndpoint").value = "https://openrouter.ai/api/v1/chat/completions";
    $("#ayarQwenModel").value = QWEN_VARSAYILAN_MODEL;
  }else if(s === "dashscope"){
    $("#ayarQwenEndpoint").value = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions";
    $("#ayarQwenModel").value = "qwen-plus";
  }
}

async function ayarlarKaydet(){
  const btn = $("#ayarKaydetBtn"), msg = $("#ayarDurumMesaj");
  if(btn) btn.disabled = true;
  try{
    const payload = {
      gemini_api_key: ($("#ayarGeminiKey").value || "").trim(),
      gemini_temizle: !!($("#ayarGeminiTemizle") && $("#ayarGeminiTemizle").checked),
      qwen: {
        aktif: !!($("#ayarQwenAktif") && $("#ayarQwenAktif").checked),
        saglayici: $("#ayarQwenSaglayici").value,
        model: ($("#ayarQwenModel").value || "").trim() || QWEN_VARSAYILAN_MODEL,
        endpoint: ($("#ayarQwenEndpoint").value || "").trim(),
        api_key: ($("#ayarQwenApiKey").value || "").trim(),
      },
      varsayilan_vekil: {
        adsoyad: ($("#ayarVekilAd").value || "").trim(),
        tc: ($("#ayarVekilTc").value || "").trim(),
        baro: ($("#ayarVekilBaro").value || "").trim(),
        baro_sicil: ($("#ayarVekilSicil").value || "").trim(),
        buro: ($("#ayarVekilBuro").value || "").trim(),
        telefon: ($("#ayarVekilTel").value || "").trim(),
        adres: ($("#ayarVekilAdres").value || "").trim(),
        il: ($("#ayarVekilIl").value || "").trim(),
        ilce: ($("#ayarVekilIlce").value || "").trim(),
        iban: ($("#ayarVekilIban").value || "").trim(),
      }
    };
    const r = await fetch("/api/ayarlar", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
    const j = await r.json();
    if(!r.ok || !j.ok) throw new Error(j.hata || "Ayarlar kaydedilemedi");
    geminiRozetGuncelle(!!j.gemini);
    // Sync inline Qwen controls & localStorage
    const qSync = Object.assign(qwenAyarOku(), {
      aktif: payload.qwen.aktif,
      saglayici: payload.qwen.saglayici,
      model: payload.qwen.model,
      endpoint: payload.qwen.endpoint,
    });
    if(payload.qwen.api_key) qSync.api_key = payload.qwen.api_key;
    try{ localStorage.setItem("uyap_web_qwen_v1", JSON.stringify(qSync)); }catch(e){}
    qwenAyarYukle();
    // Refresh vekil radio list if updated
    if(Array.isArray(j.vekiller)){
      const v = $("#vekiller");
      if(v){
        v.innerHTML = "";
        const liste = j.vekiller.concat([{secim:"4",ad:"Alacaklı Vekili (Kendi Bilgileriniz)"},{secim:"yok",ad:"Vekilsiz / Asil Takip"}]);
        const varsayilan = liste[0].secim;
        liste.forEach(x=>{ const l=document.createElement("label"); l.innerHTML='<input type="radio" name="vekil" value="'+x.secim+'">'+esc(x.ad); if(x.secim===varsayilan){l.classList.add("secili"); l.querySelector("input").checked=true;} v.appendChild(l); });
        $("#digerVekil").style.display = (varsayilan==="4")?"grid":"none";
        v.querySelectorAll("input").forEach(i=>i.onchange=()=>{ v.querySelectorAll("label").forEach(l=>l.classList.toggle("secili", l.querySelector("input").checked)); $("#digerVekil").style.display = (vekilSecim()==="4")?"grid":"none"; });
      }
    }
    if(msg){
      msg.style.display = "block";
      msg.style.background = "var(--yesilb)";
      msg.style.border = "1px solid #7fbf9c";
      msg.style.color = "var(--yesil)";
      msg.textContent = "✅ Ayarlar kaydedildi ve hemen etkinleştirildi.";
    }
    setTimeout(()=>ayarlarKapat(), 700);
  }catch(e){
    if(msg){
      msg.style.display = "block";
      msg.style.background = "var(--kirmizib)";
      msg.style.border = "1px solid var(--kirmizic)";
      msg.style.color = "var(--kirmizi)";
      msg.textContent = "Hata: " + e.message;
    }
  }finally{
    if(btn) btn.disabled = false;
  }
}

function belgesizBasla(baslangicTur){
  const tur = baslangicTur || "bono";
  const senetTur = ["bono","cek","adi"].includes(tur) ? tur : "bono";
  const bos = () => ({deger:null,durum:"okunamadi",neden:"Elle girin"});
  const istege = () => ({deger:null,durum:"elle",neden:""});
  const t = (rol) => ({tip:{deger:"kisi",durum:"elle",neden:""},ad:bos(),kimlik:bos(),adres:bos(),il:bos(),ilce:bos(),vergi_dairesi:{deger:null,durum:"gerekmez"},mersis:{deger:null,durum:"gerekmez"},rol:rol||"borclu"});
  formuDoldur({senet:{tur:{deger:senetTur,durum:"elle",neden:""},tutar:bos(),para:{deger:"TL",durum:"elle",neden:""},vade:bos(),tanzim:bos(),tanzim_yeri:bos(),
    cek_no:istege(), banka_adi:istege(), banka_sube_adi:istege(), banka_sube_kod:istege(), hesap_no:istege(), odeme_yeri:istege()},
    alacakli:t("alacakli"), borclular:[t(tur==="cek"?"kesideci":"borclu")], onizleme:[], kaynak:"elle", mesaj:"Belgesiz giriş: ilgili alanları elle doldurun veya belge yükleyin."});
  evrakTuruSec(tur);
  if(sonVekaletnameMuvekkil) vekaletnameyiFormBossaUygula(sonVekaletnameMuvekkil, true);
}
function yeniBelge(){ location.reload(); }

function alanHtml(yol, etiket, tip){
  const id = "a_" + yol.replace(/\./g,"_");
  const girdi = (tip==="tip") ? '<select data-alan="'+yol+'"><option value="kisi">Kişi</option><option value="kurum">Kurum</option></select>' : '<input data-alan="'+yol+'">';
  const ek = (tip==="ad") ? '<div class="mersisUnvanUyari">⚠ Uyarı: UYAP için MERSİS\'teki tam tanımlama (tam resmi unvan, büyük harf, kısaltmasız — örn. LİMİTED ŞİRKETİ / ANONİM ŞİRKETİ) yazılması gerekmektedir.<br><button type="button" onclick="mersisUnvanDuzelt(\''+yol+'\')">Büyük Harf + Tam Açılım</button></div>' : "";
  return '<div class="alan '+(tip==="adres"||tip==="iban"||tip==="ad"?"genis":"")+'" id="'+id+'"><label>'+etiket+' <span></span></label>'+girdi+'<div class="neden"></div>'+ek+'</div>';
}
function tarafHtml(onek){ return TARAF_ALAN.map(x=>alanHtml(onek+"."+x[0], x[1], x[0])).join("")
  + '<div class="alan genis uetsAlan" id="a_'+onek+'_uets"><label>PTT UETS Adresi <span></span></label><input data-alan="'+onek+'.uets" data-uets="1" maxlength="25" placeholder="Örn: 25999-92965-34901"><div class="neden kucuk">Belgede UETS (XXXXX-XXXXX-XXXXX) yazıyorsa buraya yazılır; XML ve önizlemede "PTT UETS Adresi: ..." olarak geçer.</div></div>'; }
function uetsDeger(v){ if(v && typeof v === "object") v = v.deger; return (window.UYAP_UETS ? UYAP_UETS.kodBul(v) : String(v||"").trim()); }
function uetsAlaniDoldur(onek, t){
  const el = girdiBul(onek+".uets"); if(!el) return;
  const adrEl = girdiBul(onek+".adres");
  let kod = t ? uetsDeger(t.uets) : "";
  if(adrEl && window.UYAP_UETS){ const p = UYAP_UETS.ayir(adrEl.value, kod); if(p.uets){ kod = p.uets; adrEl.value = p.adres; } }
  if(kod || !el.value) el.value = kod || "";
}
function uetsAlaniOku(onek){ const el = girdiBul(onek+".uets"); return el ? el.value.trim() : ""; }
// Adres kutusuna "UETS: ..." yazılırsa kodu PTT UETS Adresi kutusuna taşı
document.addEventListener("change", ev=>{
  const el = ev.target; if(!el || !el.dataset || !window.UYAP_UETS) return;
  const yol = el.dataset.alan || "";
  if(/\.(adres)$/.test(yol) && /\d{5}\s*-\s*\d{5}\s*-\s*\d{5}/.test(el.value)){
    const onek = yol.slice(0, -6); const u = girdiBul(onek+".uets");
    const p = UYAP_UETS.ayir(el.value, u ? u.value : "");
    el.value = p.adres; if(u && p.uets) u.value = p.uets;
  }
});
function girdiBul(yol){ return document.querySelector('[data-alan="'+yol+'"]'); }

function alanAyarla(yol, a, etiket){
  const el = girdiBul(yol); if(!el) return;
  const kap = el.closest(".alan");
  let d = a ? a.durum : "okunamadi";
  let v = a && a.deger!==null && a.deger!==undefined ? a.deger : "";
  if(yol.endsWith(".tutar") && v!=="") v = trSayi(v);
  if(el.tagName==="SELECT" && d!=="okunamadi" && v==="") v = el.value;
  el.value = v;
  if(el.tagName==="SELECT" && el.selectedIndex < 0) el.selectedIndex = 0;
  kap.style.display = (d==="gerekmez") ? "none" : "";
  kap.dataset.durum = d;
  kap.dataset.etiket = etiket || yol;
  durumGoster(kap, d, a ? a.neden : "");
}
function durumGoster(kap, d, neden){
  kap.classList.remove("kesin","supheli","okunamadi","elle","onaylandi");
  const sp = kap.querySelector("label span");
  const nd = kap.querySelector(".neden");
  if(!sp || !nd) return;
  if(d==="gerekmez"){ sp.innerHTML=""; nd.textContent=""; return; }
  const el = kap.querySelector("input,select");
  const dolu = !!(el && String(el.value||"").trim());
  // v1.18.0: dolu bir alan "Okunamadı — elle girin" olarak kalmaz; kontrol edilmesi gereken alan olarak gösterilir
  if(d==="okunamadi" && dolu){ d = "supheli"; kap.dataset.durum = "supheli"; if(!neden || /elle girin|doldurunuz/i.test(neden)) neden = "Okunan değeri kontrol edin; doğruysa ✓ Doğrudur'a basın"; }
  kap.classList.add(d);
  const ad = {kesin:"Net okundu", supheli:"Tereddütlü — kontrol edin", okunamadi:"Okunamadı — elle girin", elle:"Kontrol edildi / elle girildi", onaylandi:"✓ Onaylandı"}[d] || "";
  const btn = ((d==="supheli" || d==="okunamadi") && dolu) ? '<button type="button" class="onayla" onclick="onayla(this)" title="Değer doğruysa onaylayın; yanlışsa alanı doğrudan düzeltin">✓ Doğrudur</button>' : "";
  sp.innerHTML = ad ? ('<span class="durum '+d+'">'+ad+'</span>' + btn) : "";
  nd.textContent = (d==="supheli"||d==="okunamadi") ? (neden || (d==="okunamadi"?"Belgede okunamadı; elle girin":"Kontrol edin")) : "";
}
function onayla(btn){ const kap=btn.closest(".alan") || btn.closest(".alan-okunamadi") || btn.parentElement; if(!kap.classList.contains("alan")){ kap.classList.remove("alan-okunamadi"); kap.classList.add("alan-onaylandi"); const rz=kap.querySelector(".okunamadi-rozet"); if(rz){ rz.className="durum onaylandi"; rz.textContent="✓ Onaylandı"; } btn.remove(); return; } kap.dataset.durum="onaylandi"; durumGoster(kap,"onaylandi",""); ozetGuncelle(); }

document.addEventListener("input", ev=>{
  const el = ev.target; const yol = el.dataset ? el.dataset.alan : null;
  if(yol){
    const kap = el.closest(".alan");
    if(kap && kap.dataset.durum!=="gerekmez"){
      if(el.value.trim()){ kap.dataset.durum="elle"; durumGoster(kap,"elle",""); }
      else { kap.dataset.durum="okunamadi"; durumGoster(kap,"okunamadi","Boş bırakıldı; elle girin"); }
    }
    if(yol.endsWith(".tip")) tipDegisti(yol);
    if(yol==="senet.tur"||yol==="senet.para"){ evrakTuruUygula(); faizGuncelle(); kurGuncelle(); komisyonGuncelle(); ekBonolariCiz(); }
    if(yol==="senet.tutar") komisyonGuncelle();
    ozetGuncelle();
  }
  if(el.id==="faiz") durum.faizElle=true;
  if(el.id==="komisyon") durum.komisyonElle=true;
  if(el.id==="kur") durum.kurElle=true;
  if(["odeme","faiz","komisyon","kur"].includes(el.id)) harcaHesapla();
});
document.addEventListener("change", ev=>{ if(ev.target.id==="takip"){ durum.kurElle=false; kurGuncelle(); } });

function tipDegisti(yol){
  const onek = yol.slice(0,-4); const tip = girdiBul(yol).value;
  ["vergi_dairesi","mersis"].forEach(k=>{
    const el=girdiBul(onek+"."+k); if(!el) return; const kap=el.closest(".alan");
    if(tip==="kurum"){ if(kap.dataset.durum==="gerekmez"){ kap.style.display=""; kap.dataset.durum = el.value.trim()?"elle":"okunamadi"; durumGoster(kap, kap.dataset.durum, "Belgede okunamadı; varsa elle girin"); } }
    else { if(!el.value.trim()){ kap.style.display="none"; kap.dataset.durum="gerekmez"; } }
  });
  mersisUnvanGoster();
  ozetGuncelle();
}

function borcluCiz(t, i){
  const d=document.createElement("div"); d.className="borcluKart"; d.dataset.i=i;
  const kefil = t && t.rol==="kefil";
  const ciranta = t && t.rol==="ciranta";
  const ilamBorcluAd = (typeof aktifUstSekmeBul === "function" && aktifUstSekmeBul() === "ilam" && typeof ilamDurum !== "undefined") ? (ilamDurum.taraf === "davali" ? "Borçlu (Davacı) " : "Borçlu (Davalı) ") : null;
  d.innerHTML = '<div class="bas"><span>'+(ilamBorcluAd && !kefil && !ciranta ? ilamBorcluAd+(i+1) : (kefil?"Kefil":"Borçlu")+" "+(i+1))+(kefil?' <span class="durum supheli">kefil olarak okundu</span>':"")+(ciranta?' <span class="durum elle">'+esc(t.cirantaEtiket||"Ciranta")+'</span>':"")+'</span><button type="button" onclick="borcluSil('+i+')">Sil</button></div><div class="izgara">'+tarafHtml("borclu"+i)+"</div>";
  $("#borclular").appendChild(d);
  TARAF_ALAN.forEach(x=>alanAyarla("borclu"+i+"."+x[0], t?t[x[0]]:null, (kefil?"Kefil ":"Borçlu ")+(i+1)+" "+x[1]));
  uetsAlaniDoldur("borclu"+i, t);
}

// v1.38.0 — çoklu alacaklı
let ekAlacakliVeri = [];
function ekAlacakliTopla(){
  return ekAlacakliVeri.map((b,i)=>{ const o={}; TARAF_ALAN.forEach(x=>{ const el=girdiBul("alacakliEk"+i+"."+x[0]); if(el) o[x[0]]=el.value.trim(); }); o.uets=uetsAlaniOku("alacakliEk"+i); return o; });
}
function ekAlacaklilariCiz(){
  const kap=$("#ekAlacaklilar"); if(!kap) return;
  kap.innerHTML = ekAlacakliVeri.map((b,i)=>'<div class="borcluKart" data-ek-alacakli="'+i+'"><div class="bas"><span>Alacaklı '+(i+2)+'</span><button type="button" onclick="alacakliSil('+i+')">Sil</button></div><div class="izgara">'+tarafHtml("alacakliEk"+i)+'</div></div>').join("");
  ekAlacakliVeri.forEach((b,i)=>{ TARAF_ALAN.forEach(x=>{ const v=b[x[0]]; const a=(v && typeof v==="object") ? v : {deger: v||"", durum: String(v||"").trim() ? "okundu" : "okunamadi"}; alanAyarla("alacakliEk"+i+"."+x[0], a, "Alacaklı "+(i+2)+" "+x[1]); }); uetsAlaniDoldur("alacakliEk"+i, b); });
}
function alacakliEkle(veri){
  ekAlacakliVeri = ekAlacakliTopla();
  ekAlacakliVeri.push(Object.assign({tip:"kisi", ad:"", kimlik:"", adres:"", il:"", ilce:"", iban:"", mersis:"", vergi_dairesi:"", uets:""}, (veri && veri.ad!==undefined) ? veri : {}));
  ekAlacaklilariCiz();
}
function alacakliSil(i){ ekAlacakliVeri = ekAlacakliTopla(); ekAlacakliVeri.splice(i,1); ekAlacaklilariCiz(); }
function ekAlacaklilariAyarla(liste){
  ekAlacakliVeri = (liste||[]).map(t=>({tip:t.tip||"kisi", ad:t.ad||"", kimlik:t.kimlik||t.tc_vkn||"", adres:t.adres||"", il:t.il||"", ilce:t.ilce||"", iban:t.iban||"", mersis:t.mersis||"", vergi_dairesi:t.vergi_dairesi||"", uets:(typeof t.uets==="string"?t.uets:"")}));
  ekAlacaklilariCiz();
}
function alacaklilarTopla(){
  return [tarafTopla("alacakli")].concat(ekAlacakliTopla().filter(a=>String(a.ad||"").trim()));
}

function borclulariCiz(){ $("#borclular").innerHTML=""; borcluVeri.forEach((t,i)=>borcluCiz(t,i)); }
function borcluDegerleriTopla(){ return borcluVeri.map((b,i)=>{ const o={rol:b.rol||"borclu", cirantaEtiket:b.cirantaEtiket||""}; TARAF_ALAN.forEach(x=>{ const k=x[0]; const el=girdiBul("borclu"+i+"."+k); const kap=el.closest(".alan"); o[k]={deger:el.value, durum:kap.dataset.durum, neden:kap.querySelector(".neden").textContent}; }); o.uets = {deger: uetsAlaniOku("borclu"+i), durum: "elle", neden: ""}; return o; }); }
function borcluEkle(){ borcluVeri = borcluDegerleriTopla(); const bos={deger:null,durum:"okunamadi",neden:"Elle girin"};
  borcluVeri.push({rol:"borclu",tip:{deger:"kisi",durum:"elle"},ad:bos,kimlik:bos,adres:bos,il:bos,ilce:bos,vergi_dairesi:{durum:"gerekmez"},mersis:{durum:"gerekmez"}}); borclulariCiz(); ozetGuncelle(); }
function borcluSil(i){ borcluVeri = borcluDegerleriTopla(); if(borcluVeri.length<=1){alert("En az bir borçlu olmalı");return;} borcluVeri.splice(i,1); borclulariCiz(); ozetGuncelle(); }


// ---------- v1.24.0: tek sayfada birden fazla bono/çek ----------
function cokluEvrakDeger(a){ if(a && typeof a === "object") return (a.deger===null||a.deger===undefined) ? "" : a.deger; return (a===null||a===undefined) ? "" : a; }
// v1.24.0: ek bonolarda Faiz Oranı asla boş kalmaz — Bono 1'deki aktif TCMB oranı kullanılır
function ekBonoFaizVarsayilan(){
  const f = $("#faiz") ? String($("#faiz").value||"").trim() : "";
  if(f) return f;
  const paraEl = girdiBul("senet.para");
  const para = paraEl ? (paraEl.value||"TL") : "TL";
  return para==="TL" ? "39,75" : "";
}
function ekBonoFaizDoldur(){
  const f = ekBonoFaizVarsayilan();
  if(!f) return;
  let degisti = false;
  ekBonolar.forEach((b,i)=>{
    if(!String(b.faiz||"").trim()){
      b.faiz = f; degisti = true;
      const el = document.querySelector('[data-ekalan="faiz"][data-i="'+i+'"]');
      if(el && !String(el.value||"").trim()) el.value = f;
    }
  });
  return degisti;
}
// v1.24.0: Bono 1 tutarındaki TTK m. 676 uyarısında "Tereddütlü" rozeti ve ✓ Doğrudur düğmesi korunur
function ttk676RozetKoruma(){
  const el = girdiBul("senet.tutar"); if(!el) return;
  const kap = el.closest(".alan"); if(!kap) return;
  const nd = kap.querySelector(".neden");
  const metin = nd ? String(nd.textContent||"") : "";
  if(/TTK m\. 676/.test(metin) && String(el.value||"").trim() && !kap.querySelector(".onayla")){
    kap.dataset.durum = "supheli";
    durumGoster(kap, "supheli", metin);
  }
}
function ekTutarOnayla(i){ if(ekBonolar[i]){ ekBonolar[i].not = ""; ekBonolariCiz(); } }
function cokluEvrakUygula(j){
  const liste = Array.isArray(j && j.senetler) ? j.senetler : [];
  const rozet = (j && j.coklu_evrak_rozet) || "";
  if(liste.length > 1){
    const ilk = liste[0];
    [["tutar","Tutar"],["vade","Vade / İbraz tarihi"],["tanzim","Tanzim / Düzenleme tarihi"],["cek_no","Çek No"],["banka_adi","Banka Adı"],["banka_sube_adi","Şube Adı"]].forEach(x=>{
      const v = cokluEvrakDeger(ilk[x[0]]);
      if(v !== "" && girdiBul("senet."+x[0])) alanAyarla("senet."+x[0], (ilk[x[0]] && typeof ilk[x[0]]==="object") ? ilk[x[0]] : {deger:v,durum:"supheli",neden:"Çoklu evrak okumasından"}, "Evrak: "+x[1]);
    });
    for(let i=1;i<liste.length;i++){
      const e = liste[i] || {};
      const t = cokluEvrakDeger(e.tutar);
      let vade = cokluEvrakDeger(e.vade);
      if(!vade) vade = cokluEvrakDeger(e.ibraz_tarihi);
      ekBonolar.push({tutar: t==="" ? "" : trSayi(t), tanzim: String(cokluEvrakDeger(e.tanzim)||""), vade: String(vade||""),
        cek_no: String(cokluEvrakDeger(e.cek_no)||""), seri_kodu: String(cokluEvrakDeger(e.seri_kodu)||""), serh_tarihi: String(cokluEvrakDeger(e.serh_tarihi)||""), serh_turu: String(cokluEvrakDeger(e.serh_turu)||""), banka_adi: String(cokluEvrakDeger(e.banka_adi)||""), banka_sube_adi: String(cokluEvrakDeger(e.banka_sube_adi)||""),
        tanzim_yeri: String(cokluEvrakDeger(e.tanzim_yeri)||""),
        faiz: ekBonoFaizVarsayilan(), komisyon: true, tazminat: true, odeme: "0", bankaSecim: "hayir", kaynak: "OCR",
        not: String((e.tutar && typeof e.tutar==="object" && e.tutar.durum==="supheli" && e.tutar.neden) || e.tutar_not || ""), tutarOnay: false});
    }
  }
  // v1.24.0: ek bonoda tanzim yeri okunamadıysa ve Bono 1 ile aynı sayfadaki sıralı bono ise Bono 1'in tanzim yeri yazılır
  const yer1 = girdiBul("senet.tanzim_yeri") ? String(girdiBul("senet.tanzim_yeri").value||"").trim() : "";
  if(yer1) ekBonolar.forEach(b=>{ if(b.kaynak==="OCR" && !String(b.tanzim_yeri||"").trim()) b.tanzim_yeri = yer1; });
  ekBonoFaizDoldur();
  cokluEvrakRozetGoster(liste.length > 1 ? rozet : "");
}
function cokluEvrakRozetGoster(metin){
  let el = document.getElementById("cokluEvrakRozet");
  const kap = document.getElementById("ekBonolar");
  if(!el && kap){ el = document.createElement("div"); el.id = "cokluEvrakRozet"; el.style.cssText = "display:none;margin:8px 0;padding:10px 12px;border-radius:10px;background:#e8f6ec;border:2px solid #2e8b57;color:#1d5c38;font-weight:700"; kap.parentElement.insertBefore(el, kap); }
  if(!el) return;
  el.textContent = metin || "";
  el.style.display = metin ? "block" : "none";
}

function formuDoldur(j){
  $("#calisma").style.display="grid"; birak.style.display = "none";
  $("#sonuc").style.display="none";
  durum.onizleme = j.onizleme||[]; durum.sayfa=0; durum.zoom=1; durum.faizElle=false; durum.komisyonElle=false; durum.kurElle=false;
  onizlemeGoster();
  if(j.toplam_sayfa>2) alert("Belge "+j.toplam_sayfa+" sayfa; ilk "+MAX_SAYFA_JS+" sayfa okundu.");
  const s=j.senet||{};
  if(s.tur && s.tur.deger==="cek" && s.ibraz_tarihi && s.ibraz_tarihi.deger && (!s.vade || !s.vade.deger)){ s.vade = s.ibraz_tarihi; }
  [["tur","Evrak türü"],["tutar","Tutar"],["para","Para birimi"],["vade","Vade / İbraz tarihi"],["tanzim","Tanzim / Düzenleme tarihi"],["tanzim_yeri","Tanzim / Düzenleme yeri"],
   ["cek_no","Çek Numarası"],["seri_kodu","Seri Kodu"],["banka_adi","Düzenleyen Banka"],["banka_sube_adi","Şube"],["banka_sube_kod","Şube Kodu"],["hesap_no","Hesap No"],["odeme_yeri","Ödeme Yeri"],["serh_tarihi","Karşılıksızdır Şerhi Tarihi"],["serh_turu","Şerh Türü"]
  ].forEach(x=>{ if(girdiBul("senet."+x[0])) alanAyarla("senet."+x[0], s[x[0]]||{deger:null,durum:"elle",neden:""}, "Evrak: "+x[1]); });
  $("#alacakliAlan").innerHTML = tarafHtml("alacakli");
  TARAF_ALAN.forEach(x=>alanAyarla("alacakli."+x[0], (j.alacakli||{})[x[0]], "Alacaklı "+x[1]));
  uetsAlaniDoldur("alacakli", j.alacakli || {});
  borcluVeri = (j.borclular && j.borclular.length) ? j.borclular : []; borclulariCiz();
  ekBonolar = [];
  try{ cokluEvrakUygula(j); }catch(e){ console.warn("çoklu evrak", e); }
  ekBonolariCiz();
  ciroSifirla();
  mersisUnvanGoster();
  $("#komisyon").value=""; $("#odeme").value="0";
  if(j.v137_kismi_odenen){
    cekBankaSecimUygula("farkli");
    const rd=document.querySelector('input[name=cekBankaSecim][value=farkli]'); if(rd) rd.checked=true;
    $("#odeme").value=String(j.v137_kismi_odenen); cekPanelSenkron("okuma");
  } else if(s.tur && s.tur.deger==="cek"){
    cekBankaSecimUygula("hayir");
    const rd=document.querySelector('input[name=cekBankaSecim][value=hayir]'); if(rd) rd.checked=true;
  }
  durum.tazminatElle=false;
  durum.mesaj = j.mesaj||""; durum.kaynak = j.kaynak;
  evrakTuruUygula();
  faizGuncelle(); komisyonGuncelle(); kurGuncelle();
  if(window.UYAP_V137 && window.UYAP_V137.okundu) window.UYAP_V137.okundu(s);
  ozetGuncelle();
  window.scrollTo(0,0);
}

function onizlemeGoster(){
  const img=$("#onizleme");
  if(!durum.onizleme.length){ img.style.display="none"; $("#onizlemeYok").style.display=""; $("#sayfaBilgi").textContent="—"; return; }
  img.style.display=""; $("#onizlemeYok").style.display="none";
  img.src = durum.onizleme[durum.sayfa];
  img.style.width = (durum.zoom*100)+"%";
  $("#sayfaBilgi").textContent = "Sayfa "+(durum.sayfa+1)+"/"+durum.onizleme.length;
  $("#zoomBilgi").textContent = Math.round(durum.zoom*100)+"%";
}
function sayfaDegis(d){ const n=durum.sayfa+d; if(n>=0&&n<durum.onizleme.length){durum.sayfa=n; onizlemeGoster();} }
function yakinlas(d){ durum.zoom=Math.min(4, Math.max(0.5, durum.zoom+d)); onizlemeGoster(); }

async function faizGuncelle(){
  if(durum.faizElle){ try{ ekBonoFaizDoldur(); }catch(e){} return; }
  const tur=girdiBul("senet.tur").value||"bono", para=girdiBul("senet.para").value||"TL";
  try{ const r=await fetch("/api/faiz?tur="+tur+"&para="+para); const j=await r.json(); $("#faiz").value=trSayi(j.oran); $("#faizKaynak").textContent = j.kaynak || "TCMB'den otomatik"; $("#faizKaynak").title=j.kaynak||""; }catch(e){}
  try{ ekBonoFaizDoldur(); }catch(e){}
  try{ ttk676RozetKoruma(); }catch(e){}
  harcaHesapla();
}
function evrakTuruSec(tur){
  durum.aktifSekme = tur;
  const el = girdiBul("senet.tur");
  if(el && !["ilam","kira","nafaka","genel","rehin"].includes(tur)){ el.value = tur; }
  durum.komisyonElle = false;
  durum.tazminatElle = false;
  evrakTuruUygula();
  faizGuncelle(); kurGuncelle(); komisyonGuncelle(); ekBonolariCiz(); ozetGuncelle();
}
function evrakTuruUygula(){
  const turEl = girdiBul("senet.tur");
  const tur = durum.aktifSekme || (turEl ? (turEl.value || "bono") : "bono");
  const ilamMi = tur === "ilam";
  const kiraMi = tur === "kira";
  const nafakaMi = tur === "nafaka";
  const genelMi = tur === "genel";
  const rehinMi = tur === "rehin";
  const ekMi = kiraMi || nafakaMi || genelMi || rehinMi;
  const ozelMi = ilamMi || ekMi;
  const cekMi = tur === "cek";
  document.querySelectorAll("#evrakSekme button").forEach(b=>b.classList.toggle("aktif", b.dataset.evrak===tur));
  const ia = $("#ilamAlani"), ka = $("#kiraAlani"), na = $("#nafakaAlani"), ga = $("#genelAlani"), ra = $("#rehinAlani");
  const s2 = $("#sec2Kart"), xb = $("#xmlBtn"), ixb = $("#ilamXmlBtn"), exb = $("#ekXmlBtn"), cs = $("#cirantaSoru");
  if(ia) ia.style.display = ilamMi ? "block" : "none";
  if(ka) ka.style.display = kiraMi ? "block" : "none";
  if(na) na.style.display = nafakaMi ? "block" : "none";
  if(ga) ga.style.display = genelMi ? "block" : "none";
  if(ra) ra.style.display = rehinMi ? "block" : "none";
  if(s2) s2.style.display = ozelMi ? "none" : "block";
  if(xb) xb.style.display = ozelMi ? "none" : "";
  if(ixb) ixb.style.display = ilamMi ? "" : "none";
  if(exb) exb.style.display = (ekMi && !(nafakaMi && ekDurum.nafakaYol === "cocuk_teslimi")) ? "" : "none";
  if(cs) cs.style.display = ozelMi ? "none" : "";
  if(kiraMi){ if(!$("#kira_takip_tarihi").value && $("#takip").value) $("#kira_takip_tarihi").value = $("#takip").value; kiraKalemCiz(); kiraHesaplaCanli(); }
  if(nafakaMi){ if(!$("#naf_takip_tarihi").value && $("#takip").value) $("#naf_takip_tarihi").value = $("#takip").value; nafakaKalemCiz(); nafakaHesaplaCanli(); }
  if(genelMi){ if(!$("#genel_takip_tarihi").value && $("#takip").value) $("#genel_takip_tarihi").value = $("#takip").value; genelKalemCiz(); genelHesaplaCanli(); }
  if(rehinMi){ if(!$("#rehin_takip_tarihi").value && $("#takip").value) $("#rehin_takip_tarihi").value = $("#takip").value; rehinKalemCiz(); rehinModSec(ekDurum.rehinMod); }
  if(ilamMi && !$("#ilam_takip_tarihi").value && $("#takip").value){ $("#ilam_takip_tarihi").value = $("#takip").value; }
  if(ilamMi){ ilamKalemCiz(); ilamHesaplaCanli(); }
  document.querySelectorAll(".cekAlan").forEach(e=>{
    if(e.querySelector("#karsiliksizKalan")){e.style.display="none";return;}
    e.style.display = cekMi ? "block" : "none";
  });
  const cbk = $("#cekBilgiKutu"); if(cbk) cbk.style.display = cekMi ? "block" : "none";
  const bas = $("#sec2Baslik"); if(bas) bas.textContent = cekMi ? "2. Çekler" : (tur==="adi" ? "2. Adi Senet" : "2. Senetler (Bonolar)");
  const b1 = $("#btnYeniEvrak"); if(b1) b1.textContent = cekMi ? "+ Yeni Çek Ekle" : "+ Yeni Bono Ekle";
  const b2 = $("#btnPdfEvrak"); if(b2) b2.textContent = cekMi ? "+ PDF'ten Çek Ekle" : "+ PDF'ten Bono Ekle";
  const lv = $("#lblVade"); if(lv) lv.innerHTML = (cekMi ? "İbraz Tarihi (GG/AA/YYYY)" : "Vade (GG/AA/YYYY)") + " <span></span>";
  const lt = $("#lblTanzim"); if(lt) lt.innerHTML = (cekMi ? "Düzenleme (Keşide) Tarihi (GG/AA/YYYY)" : "Tanzim (GG/AA/YYYY)") + " <span></span>";
  const ly = $("#lblTanzimYeri"); if(ly) ly.innerHTML = (cekMi ? "Düzenleme (Keşide) Yeri" : "Tanzim Yeri") + " <span></span>";
  const lo = $("#lblOdeme"); if(lo) lo.textContent = cekMi ? "Bankanın Ödediği Kısmi Tutar (2026: 16.350 TL)" : "Kısmi Ödeme";
  const lk = $("#lblKomisyon"); if(lk) lk.textContent = cekMi ? "Çek Komisyonu (%0,3)" : "Komisyon (bonoda %0,3)";
  const ltu = $("#lblTutar"); if(ltu) ltu.innerHTML = (cekMi ? "Çek Tutarı" : "Tutar") + " <span></span>";
  const b1b = $("#bono1Bas"); if(b1b) b1b.textContent = cekMi ? "Çek 1" : "Bono 1";
  const ccu = $("#cekCirantaUyari");
  if(ccu){
    const cirantaVar = borcluVeri.some(b=>b && b.rol==="ciranta");
    const tazAcik = $("#cekTazminatVar") ? $("#cekTazminatVar").checked : false;
    ccu.style.display = (cekMi && cirantaVar && tazAcik) ? "block" : "none";
  }
  if(typeof ciroGorunurluk==="function") ciroGorunurluk();
  if(typeof cekPanelGorunum==="function") cekPanelGorunum();
}

// ---------- Çek: Banka yasal bedeli & karşılıksız kalan miktar ----------
let cekBankaLimiti = {tutar:16350, yil:2026, etiket:"2026 TCMB Limiti: 16.350 TL"};
let cekBankaSecim = "hayir";
function cekLimitTutar(){ const el=$("#cekBankaLimit"); const v=el?sayiOku(el.value):null; return (v&&v>0)?v:cekBankaLimiti.tutar; }
function cekLimitYazi(){ return trSayi(cekLimitTutar(), 0) + " TL"; }
function cekLimitEtiketleri(){
  const yil = cekBankaLimiti.yil;
  document.querySelectorAll(".cekLimitYazi").forEach(e=>e.textContent = cekLimitYazi());
  const et=$("#cekBankaLimitEtiket"); if(et) et.textContent = yil + " TCMB Limiti: " + cekLimitYazi() + (cekBankaLimiti.canli===false ? " (yedek değer)" : "");
  const lo=$("#lblOdeme"); const turEl=girdiBul("senet.tur");
  if(lo && turEl && turEl.value==="cek") lo.textContent = "Bankanın Ödediği Kısmi Tutar (" + yil + ": " + cekLimitYazi() + ")";
}
function cekBankaLimitiAyarla(b){
  cekBankaLimiti = b;
  const el=$("#cekBankaLimit"); if(el && !el.dataset.elle) el.value = trSayi(b.tutar);
  cekLimitEtiketleri();
}
function cekParaTL(){ const p=girdiBul("senet.para"); return !p || !p.value || p.value==="TL"; }
function cekPanelGorunum(){
  const turEl=girdiBul("senet.tur"); const cekMi = turEl && turEl.value==="cek";
  const p=$("#cekBankaPanel"); if(p) p.style.display = cekMi ? "block" : "none";
  // Çekte eski "kısmi ödeme" ve salt-okunur "karşılıksız kalan" alanları panelin içinde yönetilir (değerleri korunur).
  const od=$("#odeme"); if(od){ const k=od.closest(".alan"); if(k) k.style.display = cekMi ? "none" : ""; }
  const kk=$("#karsiliksizKalan"); if(kk){ const k=kk.closest(".alan"); if(k) k.style.display = "none"; }
  document.querySelectorAll("#cekBankaSecim label").forEach(l=>{ const r=l.querySelector("input"); l.classList.toggle("secili", r && r.value===cekBankaSecim); });
  const farkli = cekBankaSecim==="farkli";
  ["cekOdenen","cekKalan"].forEach(id=>{ const e=$("#"+id); if(e) e.readOnly = !farkli; });
  cekLimitEtiketleri();
}
function cekHataGoster(msg){ const h=$("#cekBankaHata"); if(!h) return; h.textContent = msg||""; h.style.display = msg ? "block" : "none"; }
function cekPanelSenkron(kaynak){
  const t = sayiOku(girdiBul("senet.tutar").value) || 0;
  const odEl=$("#cekOdenen"), klEl=$("#cekKalan"), od=$("#odeme");
  if(!odEl || !klEl || !od) return;
  let odenen = sayiOku(od.value) || 0;
  if(kaynak==="kalan"){
    const kl = sayiOku(klEl.value);
    if(kl!==null){ odenen = Math.round((t - kl)*100)/100; odEl.value = trSayi(odenen); }
  } else if(kaynak==="odenen"){
    const o = sayiOku(odEl.value); odenen = o===null ? 0 : o;
  }
  od.value = String(odenen).replace(".", ",");
  if(kaynak!=="kalan"){ klEl.value = t ? trSayi(Math.round((t - odenen)*100)/100) : ""; }
  if(kaynak!=="odenen" && kaynak!=="kalan"){ odEl.value = trSayi(odenen); }
  let hata="";
  const kalan = Math.round((t - odenen)*100)/100;
  if(odenen < 0) hata = "Ödenen tutar negatif olamaz.";
  else if(t && odenen > t) hata = "Ödenen tutar çek tutarından büyük olamaz.";
  else if(t && kalan <= 0) hata = "Karşılıksız kalan miktar sıfırdan büyük olmalıdır.";
  cekHataGoster(hata);
  komisyonGuncelle(); harcaHesapla(); toplamOzetGuncelle();
}
function cekBankaSecimUygula(v){
  cekBankaSecim = v;
  const t = sayiOku(girdiBul("senet.tutar").value) || 0;
  const not=$("#cekBankaNot");
  if(v==="hayir"){
    $("#odeme").value = "0";
    if(not) not.textContent = "Banka ödeme yapmadı: karşılıksız kalan miktar çek tutarının tamamıdır.";
  } else if(v==="yasal"){
    if(cekParaTL()){
      const lim = cekLimitTutar();
      const odenen = t ? Math.min(t, lim) : lim;
      $("#odeme").value = String(Math.round(odenen*100)/100).replace(".", ",");
      if(not) not.textContent = "Banka yasal sorumluluk bedeli (" + cekLimitYazi() + ") ödenmiş kabul edildi: ödenen = " + (t && t < lim ? "çek tutarı (limitin altında)" : cekLimitYazi()) + ".";
    } else {
      if(not) not.textContent = "Banka yasal sorumluluk bedeli (" + cekLimitYazi() + ") TL olarak belirlenmiştir. Yabancı para çekte bankanın ödediği tutarı çekin para birimi cinsinden 'Kısmi Ödeme / Farklı Tutar Var' seçeneğiyle giriniz.";
      cekBankaSecim = "farkli";
      const r=document.querySelector('input[name=cekBankaSecim][value=farkli]'); if(r) r.checked=true;
    }
  } else {
    if(not) not.textContent = "Ödenen tutarı veya karşılıksız kalan miktarı giriniz; diğeri otomatik hesaplanır.";
  }
  cekPanelGorunum();
  cekPanelSenkron("secim");
}
document.addEventListener("input", ev=>{
  const id = ev.target && ev.target.id;
  if(id==="cekOdenen"){ cekPanelSenkron("odenen"); }
  else if(id==="cekKalan"){ cekPanelSenkron("kalan"); }
  else if(id==="cekBankaLimit"){ ev.target.dataset.elle="1"; cekLimitEtiketleri(); if(cekBankaSecim==="yasal") cekBankaSecimUygula("yasal"); }
  else if(ev.target && ev.target.dataset && ev.target.dataset.alan==="senet.tutar"){
    const turEl=girdiBul("senet.tur");
    if(turEl && turEl.value==="cek"){ if(cekBankaSecim==="yasal" && cekParaTL()) cekBankaSecimUygula("yasal"); else cekPanelSenkron("tutar"); }
  }
});
document.addEventListener("change", ev=>{
  if(ev.target && ev.target.dataset && ev.target.dataset.alan==="senet.para"){
    const turEl=girdiBul("senet.tur"); if(turEl && turEl.value==="cek") cekPanelGorunum();
  }
});

function komisyonGuncelle(){
  const turEl = girdiBul("senet.tur");
  const tur = turEl ? turEl.value : "bono";
  const t = sayiOku(girdiBul("senet.tutar").value) || 0;
  const od = sayiOku($("#odeme").value) || 0;
  const kalan = Math.max(0, t - od);
  const kkEl = $("#karsiliksizKalan");
  if(kkEl) kkEl.value = t ? trSayi(kalan) : "";
  const aktif = document.activeElement;
  const co=$("#cekOdenen"), ck=$("#cekKalan");
  if(co && aktif!==co) co.value = trSayi(od);
  if(ck && aktif!==ck) ck.value = t ? trSayi(Math.round((t - od)*100)/100) : "";
  const komVar = $("#komisyonVar") ? $("#komisyonVar").checked : true;
  if(!durum.komisyonElle){
    if(!komVar){ $("#komisyon").value = "0,00"; }
    else if(tur==="cek"){ $("#komisyon").value = kalan ? trSayi(Math.round(kalan*0.003*100)/100) : "0,00"; }
    else if(tur==="bono"){ $("#komisyon").value = t ? trSayi(Math.round(t*0.003*100)/100) : "0,00"; }
    else { $("#komisyon").value = "0,00"; }
  }
  const tazEl = $("#cekTazminat");
  const tazVar = $("#cekTazminatVar") ? $("#cekTazminatVar").checked : true;
  if(tazEl && !durum.tazminatElle){
    tazEl.value = (tur==="cek" && tazVar && kalan) ? trSayi(Math.round(kalan*0.10*100)/100) : "0,00";
  }
}
async function kurGuncelle(){
  const para=girdiBul("senet.para").value;
  const doviz = para && para!=="TL";
  document.querySelectorAll(".doviz").forEach(e=>e.style.display = doviz?"":"none");
  if(!doviz || durum.kurElle) { harcaHesapla(); return; }
  $("#kurBilgi").textContent="TCMB'den çekiliyor…";
  try{ const r=await fetch("/api/kur?para="+para+"&takip="+encodeURIComponent($("#takip").value)); const j=await r.json();
    if(j.kur){ $("#kur").value=String(j.kur).replace(".",","); $("#kurBilgi").textContent="TCMB efektif satış ("+j.tarih+")"; }
    else { $("#kur").value=""; $("#kurBilgi").textContent=j.hata||"Kur alınamadı; elle girin"; }
  }catch(e){ $("#kurBilgi").textContent="Kur alınamadı; elle girin"; }
  harcaHesapla();
}
function harcaHesapla(){
  const pe=girdiBul("senet.para"); const para= pe ? pe.value : "TL"; if(!para || para==="TL") return;
  const turEl=girdiBul("senet.tur"); const cekMi = turEl && turEl.value==="cek";
  const t=sayiOku(girdiBul("senet.tutar").value)||0, k=sayiOku($("#kur").value)||0, kom=sayiOku($("#komisyon").value)||0, od=sayiOku($("#odeme").value)||0;
  const taz = cekMi ? (sayiOku($("#cekTazminat")?$("#cekTazminat").value:"0")||0) : 0;
  $("#harca").value = (t&&k) ? trSayi((t-od+kom+taz)*k) : "";
}
document.addEventListener("input", ev=>{
  if(!ev.target) return;
  if(ev.target.id==="cekTazminat"){ durum.tazminatElle=true; harcaHesapla(); toplamOzetGuncelle(); }
  else if(ev.target.id==="odeme"){ komisyonGuncelle(); harcaHesapla(); toplamOzetGuncelle(); }
});
document.addEventListener("change", ev=>{
  if(!ev.target) return;
  if(ev.target.id==="cekTazminatVar"){ durum.tazminatElle=false; komisyonGuncelle(); evrakTuruUygula(); harcaHesapla(); toplamOzetGuncelle(); }
  else if(ev.target.id==="komisyonVar"){ durum.komisyonElle=false; komisyonGuncelle(); harcaHesapla(); toplamOzetGuncelle(); }
});

function sorunluAlanlar(){
  const liste=[];
  const _cekZorunlu=["senet.vade","senet.cek_no","senet.seri_kodu","senet.banka_adi","senet.banka_sube_adi","senet.serh_tarihi"];
  const _cekAktif=window.UYAP_V137 ? (girdiBul("senet.tur")||{}).value==="cek" && (!durum.aktifSekme || durum.aktifSekme==="cek") : false;
  document.querySelectorAll("#sag .alan").forEach(kap=>{
    if(kap.closest("#digerVekil")) return;
    const d=kap.dataset.durum;
    const _e=kap.querySelector("input,select");
    if(_cekAktif && _e && _cekZorunlu.includes(_e.dataset.alan) && !String(_e.value||"").trim()){
      if(!kap.dataset.etiket) kap.dataset.etiket=(kap.querySelector("label")||{}).textContent||_e.dataset.alan;
      liste.push({kap, tip:"kirmizi"}); return;
    }
    if(!d || d==="gerekmez") return;
    const el=kap.querySelector("input,select");
    if(!el || !el.dataset.alan) return;
    const bos = !String(el.value||"").trim();
    const yol = el.dataset.alan;
    if(yol==="alacakli.iban" && !bos && !ibanGecerliJs(el.value)){ liste.push({kap, tip:"kirmizi"}); }
    else if(yol==="alacakli.iban" && bos) { /* IBAN isteğe bağlı */ }
    else if(d==="okunamadi" && (bos || ZORUNLU.includes(yol) || /\.ad$/.test(yol))) liste.push({kap, tip:"kirmizi"});
    else if(bos && (ZORUNLU.includes(yol) || /\.ad$/.test(yol))) liste.push({kap, tip:"kirmizi"});
    else if(d==="supheli") liste.push({kap, tip:"sari"});
  });
  return liste;
}
function ozetGuncelle(){
  const k=$("#uyariKutu"); const l=sorunluAlanlar();
  const kir=l.filter(x=>x.tip==="kirmizi"), sar=l.filter(x=>x.tip==="sari");
  const link = x => '<li><a onclick="git(\''+x.kap.id+'\')">'+esc(x.kap.dataset.etiket||"")+'</a></li>';
  let html = durum.mesaj ? ("<div><b>"+esc(durum.mesaj)+"</b></div>") : "";
  k.className = kir.length ? "kotu" : (sar.length ? "orta" : "iyi");
  if(kir.length) html += "<b>⛔ "+kir.length+" alan okunamadı veya boş — elle girin:</b><ul>"+kir.map(link).join("")+"</ul>";
  if(sar.length) html += "<b>⚠️ "+sar.length+' alan tereddütlü okundu — soldaki belgeyle karşılaştırıp kontrol edin (doğruysa "Doğru ✓"):</b><ul>'+sar.map(link).join("")+"</ul>";
  if(!kir.length && !sar.length) html += "<b>✅ Kontrol bekleyen alan yok.</b> Yine de bilgileri soldaki belgeyle karşılaştırın.";
  k.innerHTML = html;
  toplamOzetGuncelle();
}
function git(id){ const e=document.getElementById(id); if(!e) return; e.scrollIntoView({behavior:"smooth",block:"center"}); const g=e.querySelector("input,select"); if(g) g.focus(); }

function tarafTopla(onek){ const o={}; TARAF_ALAN.forEach(x=>{ const el=girdiBul(onek+"."+x[0]); o[x[0]]= el ? el.value.trim() : ""; }); o.uets = uetsAlaniOku(onek); if(window.UYAP_UETS){ const p = UYAP_UETS.ayir(o.adres, o.uets); o.adres = p.adres; o.uets = p.uets; } return o; }

window.v140MasaustuForm = function(){
  const form = {
    vekil_secim: vekilSecim(),
    vekil_diger: {adsoyad:$("#dv_adsoyad").value, tc:$("#dv_tc").value, buro:$("#dv_buro").value, adres:$("#dv_adres").value, il:$("#dv_il").value, ilce:$("#dv_ilce").value},
    senet: {tur:girdiBul("senet.tur").value, tutar:girdiBul("senet.tutar").value, para:girdiBul("senet.para").value,
            vade:girdiBul("senet.vade").value, ibraz_tarihi:girdiBul("senet.vade").value, tanzim:girdiBul("senet.tanzim").value, tanzim_yeri:girdiBul("senet.tanzim_yeri").value,
            cek_no:(girdiBul("senet.cek_no")||{value:""}).value, seri_kodu:(girdiBul("senet.seri_kodu")||{value:""}).value,
            serh_tarihi:(girdiBul("senet.serh_tarihi")||{value:""}).value, serh_turu:(girdiBul("senet.serh_turu")||{value:""}).value,
            banka_adi:(girdiBul("senet.banka_adi")||{value:""}).value,
            banka_sube_adi:(girdiBul("senet.banka_sube_adi")||{value:""}).value, banka_sube_kod:(girdiBul("senet.banka_sube_kod")||{value:""}).value,
            hesap_no:(girdiBul("senet.hesap_no")||{value:""}).value, odeme_yeri:(girdiBul("senet.odeme_yeri")||{value:""}).value,
            faiz_orani:$("#faiz").value, faiz_elle: !!durum.faizElle, komisyon_tutari:$("#komisyon").value, komisyon_var:$("#komisyonVar")?$("#komisyonVar").checked:true,
            cek_tazminati_tutari:$("#cekTazminat")?$("#cekTazminat").value:"0", cek_tazminati_var:$("#cekTazminatVar")?$("#cekTazminatVar").checked:false,
            odeme_tutari:$("#odeme").value, odeme_turu:(girdiBul("senet.tur").value==="cek"?cekBankaSecim:""), kur:$("#kur").value,
            ...mfSenetAlanlari(0)},
    senetler: ekBonoTopla(),
    takip_tarihi: $("#takip").value,
    alacakli: tarafTopla("alacakli"), alacaklilar: alacaklilarTopla(),
    borclular: borcluVeri.map((b,i)=>Object.assign(tarafTopla("borclu"+i), {rol:(b&&b.rol)||"borclu"}))
  };
  return form;
};
async function xmlOlustur(){
  const _v140tur=durum.aktifSekme||(girdiBul("senet.tur")||{}).value;
  if(window.UYAP_V140 && ["bono","cek"].includes(_v140tur) && !(await window.UYAP_V140.kontrol())) return;
  if(window.UYAP_V137 && _v140tur==="cek" && typeof ekBonolar!=="undefined" && ekBonolar.length){
     const _ek=window.UYAP_V137.eksikler().filter(x=>/[0-9]+[.] çek:/.test(x));
     if(_ek.length && !confirm(_ek.length+" ek çek alanı okunamadı/boş. Yine de XML oluşturulsun mu?\n\n- "+_ek.join("\n- "))) return;
  }
  const ibanEl = girdiBul("alacakli.iban");
  if(ibanEl && ibanEl.value.trim() && !ibanGecerliJs(ibanEl.value)){
    const kap = ibanEl.closest(".alan");
    kap.dataset.durum="okunamadi"; durumGoster(kap, "okunamadi", "IBAN geçersiz: TR + 24 rakam olmalı ve kontrol basamakları tutmalı");
    ozetGuncelle();
    alert("Alacaklı IBAN geçersiz. TR + 24 rakam olmalı ve kontrol basamakları tutmalı. Düzeltin veya boş bırakın.");
    git(kap.id);
    return;
  }
  const kimlikSorun = kimlikKontrol();
  if(kimlikSorun.length){
    ozetGuncelle();
    alert("Kimlik/vergi numarası geçersiz. UYAP bu durumda 'Girilen TC Kimlik No Değeri Geçersizdir' hatası verir:\n\n- " + kimlikSorun.join("\n- ") + "\n\nLütfen kırmızı işaretli alanları düzeltin.");
    if(kimlikSorun[0].id) git(kimlikSorun[0].id);
    return;
  }
  const kurumSorun = kurumTutarlilik();
  if(kurumSorun.length){
    ozetGuncelle();
    alert("Kurum bilgileri tutarsız. UYAP bu durumda 'Kurum bulunamadı' hatası verir:\n\n- " + kurumSorun.join("\n- ") + "\n\nLütfen vergi no ve MERSİS numaralarını düzeltin.");
    return;
  }
  const unvanSorun = mersisUnvanKontrol();
  if(unvanSorun.length){
    ozetGuncelle();
    if(!confirm("Kurum unvanı MERSİS'teki tam tanımlama ile aynı olmayabilir. UYAP, MERSİS'teki tam tanımlama (tam resmi unvan, büyük harf, kısaltmasız) yazılmasını ister:\n\n- " + unvanSorun.join("\n- ") + "\n\nUnvanları MERSİS ile karşılaştırdınız mı? Yine de XML oluşturulsun mu?")) return;
  }
  const l=sorunluAlanlar(); const kir=l.filter(x=>x.tip==="kirmizi"), sar=l.filter(x=>x.tip==="sari");
  if(kir.length){ ozetGuncelle(); if(!confirm(kir.length+" alan okunamadı/boş. Yine de XML oluşturulsun mu?")) { git(kir[0].kap.id); return; } }
  if(sar.length){ if(!confirm(sar.length+" tereddütlü (sarı) alan var. Belgeyle karşılaştırıp kontrol ettiniz mi?")) { git(sar[0].kap.id); return; } }
  const form = window.v140MasaustuForm();
  const btn=$("#xmlBtn"); btn.disabled=true;
  const s=$("#sonuc");
  try{
    const r=await fetch("/api/xml",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(form)});
    const j=await r.json();
    s.style.display="block";
    if(!r.ok||!j.ok){ s.className="hata"; s.innerHTML="<b>❌ XML oluşturulamadı:</b> "+esc(j.hata||""); return; }
    const blob=new Blob([j.xml],{type:"application/xml"}); const a=document.createElement("a"); a.href=URL.createObjectURL(blob); a.download=j.dosya_adi; document.body.appendChild(a); a.click(); a.remove();
    s.className="";
    s.innerHTML = "<b>✅ XML oluşturuldu ve indirildi.</b><br>Kaydedilen yer: <code>"+esc(j.yol)+"</code><br>Yedek: <code>"+esc(j.yedek)+"</code><br>Faiz oranı: %"+trSayi(j.faiz) +
      (j.harca_esas ? ("<br>Harca esas değer: "+trSayi(j.harca_esas)+" TL") : "") +
      (j.uyarilar && j.uyarilar.length ? ("<ul>"+j.uyarilar.map(u=>"<li>⚠️ "+esc(u)+"</li>").join("")+"</ul>") : "") +
      '<div style="margin-top:8px"><button onclick="fetch(\'/api/klasor\',{method:\'POST\'})">Klasörü Aç</button></div>';
    if(window.TTOnizleme) TTOnizleme.goster(j.xml, form.senet.tur, s);
    s.scrollIntoView({behavior:"smooth"});
  }catch(e){ s.style.display="block"; s.className="hata"; s.textContent="Hata: "+e.message; }
  finally{ btn.disabled=false; }
}


// ---------- MERSİS tam unvan uyarısı ----------
function mersisTaraflar(){ return [["Alacaklı","alacakli"]].concat(borcluVeri.map((_,i)=>["Borçlu "+(i+1),"borclu"+i])); }
function mersisUnvanGoster(){
  for(const [,onek] of mersisTaraflar()){
    const adEl=girdiBul(onek+".ad"), tipEl=girdiBul(onek+".tip");
    if(!adEl) continue;
    const u=adEl.closest(".alan").querySelector(".mersisUnvanUyari");
    if(u) u.style.display = (tipEl && tipEl.value==="kurum") ? "block" : "none";
  }
}
const TR_KELIME = new Set("TURİZM TİCARET LİMİTED ŞİRKETİ ŞİRKET ANONİM SANAYİ YATÇILIK İNŞAAT PAZARLAMA HİZMETLERİ HİZMET OTOMOTİV GIDA TEKSTİL ENERJİ LOJİSTİK İTHALAT İHRACAT DIŞ İÇ VE NAKLİYAT TURİZMİ TİCARETİ SANAYİİ LİMİTEDİ İŞLETMECİLİK DANIŞMANLIK MÜHENDİSLİK MİMARLIK EMLAK GAYRİMENKUL SİGORTA BANKASI HOLDİNG GRUP PETROL MADENCİLİK TARIM HAYVANCILIK ELEKTRİK ELEKTRONİK BİLİŞİM YAZILIM İLETİŞİM MEDİKAL SAĞLIK EĞİTİM OTELCİLİK RESTORAN GIDA İMALAT ÜRETİM DAĞITIM TAŞIMACILIK KİMYA PLASTİK AMBALAJ MOBİLYA METAL MAKİNA MAKİNE".split(" "));
function trBuyuk(v){
  return String(v||"").split(/(\s+)/).map(w=>{
    if(/^\s*$/.test(w)) return w;
    const tr = w.toLocaleUpperCase("tr-TR");
    if(/[çğıöşüÇĞİÖŞÜ]/.test(w) || TR_KELIME.has(tr)) return tr;
    return w.toUpperCase();
  }).join("");
}
function mersisUnvanAcilim(v){
  let s = trBuyuk(v).replace(/\s+/g," ").trim();
  s = s.replace(/\bL[İI]M[İI]TED\s+Ş[İI]RKET[İI]\b/g, "LİMİTED ŞİRKETİ");
  s = s.replace(/\bLTD\.?\s*ŞT[İI]\.?(?=\s|$|,)/g, "LİMİTED ŞİRKETİ");
  s = s.replace(/\bLTD\.?(?=\s|$)/g, "LİMİTED");
  s = s.replace(/\bŞT[İI]\.?(?=\s|$)/g, "ŞİRKETİ");
  s = s.replace(/\bANON[İI]M\s+Ş[İI]RKET[İI]\b/g, "ANONİM ŞİRKETİ");
  s = s.replace(/\bA\.\s*Ş\.?(?=\s|$|,)/g, "ANONİM ŞİRKETİ");
  s = s.replace(/\bT[İI]C\.?(?=\s|$)/g, "TİCARET");
  s = s.replace(/\bSAN\.?(?=\s|$)/g, "SANAYİ");
  s = s.replace(/\bLİMİTED\s+ŞİRKET(?!İ)/g, "LİMİTED ŞİRKETİ");
  return s.replace(/\s+/g," ").trim();
}
function mersisUnvanDuzelt(yol){
  const el=girdiBul(yol); if(!el) return;
  el.value = mersisUnvanAcilim(el.value);
  const kap=el.closest(".alan");
  if(el.value.trim()){ kap.dataset.durum="elle"; durumGoster(kap,"elle",""); }
  ozetGuncelle();
}
function mersisUnvanKontrol(){
  const sorun=[];
  for(const [ad,onek] of mersisTaraflar()){
    const tipEl=girdiBul(onek+".tip"), adEl=girdiBul(onek+".ad");
    if(!adEl || !tipEl || tipEl.value!=="kurum") continue;
    const v=adEl.value.trim(); if(!v) continue;
    const neden=[];
    if(/\bLTD\b|\bŞT[İI]\b|\bSTI\b|\bA\.\s*Ş\b|\bA\.\s*S\b|\bT[İI]C\.|\bSAN\./i.test(v)) neden.push("kısaltma içeriyor (Ltd. / Şti. / A.Ş. / Tic. / San.)");
    if(/L[İI]M[İI]TED\s+Ş[İI]RKET$/i.test(v.replace(/\.$/,""))) neden.push("sonunda 'ŞİRKETİ' yerine 'ŞİRKET' yazıyor");
    if(v !== trBuyuk(v)) neden.push("büyük harfle yazılmamış");
    if(neden.length){
      sorun.push(ad+" ("+v+"): "+neden.join("; "));
      const kap=adEl.closest(".alan"); kap.dataset.durum="supheli"; durumGoster(kap,"supheli","MERSİS'teki tam tanımlama yazılmalı: "+neden.join("; "));
    }
  }
  return sorun;
}

// ---------- Kurum vergi no / MERSİS tutarlılığı ----------
function kurumTutarlilik(){
  const sorun=[]; const taraflar=[["Alacaklı","alacakli"]].concat(borcluVeri.map((_,i)=>["Borçlu "+(i+1),"borclu"+i]));
  const sahip={};
  for(const [ad,onek] of taraflar){
    const tipEl=girdiBul(onek+".tip"), kimEl=girdiBul(onek+".kimlik"), merEl=girdiBul(onek+".mersis");
    const tip=tipEl?tipEl.value:"kisi";
    const kim=kimEl?kimEl.value.replace(/\D/g,""):"";
    const mer=merEl?merEl.value.replace(/\D/g,""):"";
    if(tip==="kurum" && mer.length===16 && mer[0]==="0" && kim && mer.slice(1,11)!==kim){
      sorun.push(ad+": vergi no "+kim+", MERSİS "+mer+" içindeki vergi no "+mer.slice(1,11)+" ile uyuşmuyor");
      if(kimEl){ const k=kimEl.closest(".alan"); k.dataset.durum="supheli"; durumGoster(k,"supheli","MERSİS içindeki vergi no ile uyuşmuyor"); }
    }
    if(kim){
      if(sahip[kim]) sorun.push(sahip[kim]+" ile "+ad+" aynı kimlik/vergi numarasını taşıyor ("+kim+")");
      else sahip[kim]=ad;
    }
  }
  return sorun;
}

// ---------- Çoklu bono ----------
let ekBonolar = [];
function bonoTarih(v){ const m=String(v||"").trim().match(/^(\d{1,2})[\/.\-](\d{1,2})[\/.\-](\d{4})$/); if(!m) return null; return new Date(+m[3], +m[2]-1, +m[1]); }

// ===== v1.16.0: dönemsel faiz dökümü (özet + önizleme) =====
function donemFaizSatirlariHtml(dokum, para){
  const D = window.UYAP_DONEMSEL; if(!D || !dokum || !dokum.length) return "";
  return '<ul class="donemFaizListe" style="margin:4px 0 4px 16px;padding:0;font-size:12.5px">' + dokum.map(d =>
    '<li>' + esc(d.bas) + ' - ' + esc(d.son) + ' arası <b>' + D.oranTr(d.oran) + '</b> — işlemiş faiz: <b>' + trSayi(d.faiz) + ' ' + esc(para||"TL") + '</b> (' + d.gun + ' gün)</li>').join("") + '</ul>';
}
function donemFaizOzetHtml(){
  const D = window.UYAP_DONEMSEL; const L = window.__sonDonemFaiz || [];
  if(!D || !L.length) return "";
  return L.map((x,i) => '<div class="kucuk" style="margin-top:6px"><b>' + (L.length>1 ? (i+1) + ". belge — " : "") + 'Dönemsel Faiz Dökümü' + (x.sabit ? ' (Sözleşmesel Sabit Faiz)' : '') + ':</b>'
    + donemFaizSatirlariHtml(x.dokum) + '<div>Takip tarihinden itibaren işleyecek faiz: <b>' + esc(D.isleyecekMetni(x.sabit ? (x.dokum[0] ? x.dokum[0].oran : x.son_oran) : x.son_oran, x.sabit)) + '</b></div></div>').join("");
}
function donemFaizKalemDokumHtml(k){
  const dk = k.faiz_dokum || k.dokum || [];
  if(!dk.length) return "";
  return donemFaizSatirlariHtml(dk,k.para_birimi);
}
function paraErken(){ const e = girdiBul("senet.para"); return e ? (e.value || "TL") : "TL"; }
function islemisFaizHesap(tutar, oran, vade, takip, tur, odeme, mfIdx){
  const t2 = bonoTarih(takip) || new Date();
  let bas, matrah = tutar;
  const mfK = (mfIdx !== undefined && mfIdx !== null && typeof mfSenetKayit === "function") ? mfSenetKayit(mfIdx) : null;
  const mfPush0 = () => { if(mfIdx !== undefined && mfIdx !== null){ window.__sonDonemFaiz = window.__sonDonemFaiz || []; window.__sonDonemFaiz.push({tur, anapara: matrah, sabit:false, dokum: [], faiz: 0, son_oran: 0}); } return 0; };
  if(tur==="cek"){
    const v=bonoTarih(vade);
    matrah = Math.max(0, tutar - (odeme||0));
    if(!v && !(mfK && mfK.faiz_bas_elle)) return mfPush0();
    bas = v || t2; // TTK m. 818/1-k yollamasıyla m. 725: ibraz gününden itibaren
  } else if(tur==="bono"){
    const v=bonoTarih(vade);
    if(!v && !(mfK && mfK.faiz_bas_elle)) return mfPush0();
    bas = v ? new Date(v.getTime()+86400000) : t2; // Sinerji uyumu: vade+1
  } else {
    bas = t2;
  }
  // v1.17.0: Manuel İşlemiş Faiz sekmesi — elle girilen faiz başlangıcı / tür / oran / TL tutar
  if(mfK && mfK.faiz_bas_elle){
    const mb = bonoTarih(mfK.faiz_baslangic);
    if(!mb) return mfPush0(); // Okunamadı: tarih uydurulmaz, faiz hesaplanmaz
    bas = mb;
  }
  const gun = Math.max(0, Math.round((t2 - bas)/86400000));
  if(mfK && (mfK.faiz_bas_elle || mfK.faiz_secim || String(mfK.manuel_islemis_faiz||"") !== "")){
    const p2m = n => String(n).padStart(2,"0");
    const trm = d => p2m(d.getDate())+"/"+p2m(d.getMonth()+1)+"/"+d.getFullYear();
    const rm = mfSenetHesap(matrah, trm(bas), trm(t2), tur, paraErken(), oran, mfK);
    window.__sonDonemFaiz = window.__sonDonemFaiz || [];
    window.__sonDonemFaiz.push({tur, anapara: matrah, sabit: rm.sabit, dokum: rm.dokum, faiz: rm.faiz, son_oran: rm.son_oran, bas: trm(bas), takip: trm(t2)});
    return rm.faiz;
  }
  // v1.16.0: dönemsel (kademeli) basit faiz — elle girilen oran "Sözleşmesel Sabit Faiz" olarak sabit kalır
  const D = window.UYAP_DONEMSEL;
  const paraEl = girdiBul("senet.para"); const para = paraEl ? (paraEl.value || "TL") : "TL";
  if(D && tur !== "adi" && bas < t2){
    const p2n = n => String(n).padStart(2,"0");
    const tr = d => p2n(d.getDate())+"/"+p2n(d.getMonth()+1)+"/"+d.getFullYear();
    const sabitMi = !!durum.faizElle || para !== "TL";
    const r = D.hesapla(matrah, tur === "adi" ? "yasal" : "ticari", tr(bas), tr(t2), sabitMi ? {sabitOran: oran} : {});
    window.__sonDonemFaiz = window.__sonDonemFaiz || [];
    window.__sonDonemFaiz.push({tur, anapara: matrah, sabit: sabitMi, dokum: r.dokum, faiz: r.faiz, son_oran: r.son_oran, bas: tr(bas), takip: tr(t2)});
    return r.faiz;
  }
  const sonF = Math.round(matrah * (oran/100) * gun / 365 * 100) / 100;
  if(mfIdx !== undefined && mfIdx !== null){ window.__sonDonemFaiz = window.__sonDonemFaiz || []; window.__sonDonemFaiz.push({tur, anapara: matrah, sabit:false, dokum: [], faiz: sonF, son_oran: oran}); }
  return sonF;
}
function ekBonolariCiz(){
  const kap = $("#ekBonolar"); if(!kap) return;
  const turEl = girdiBul("senet.tur");
  const cekMi = turEl && turEl.value==="cek";
  const ad = cekMi ? "Çek" : "Bono";
  kap.innerHTML = ekBonolar.map((b,i)=>'<div class="bonoKart" data-ek="'+i+'"><div class="bas"><span>'+ad+' '+(i+2)+(b.kaynak?' <span class="kucuk">('+esc(b.kaynak)+')</span>':"")+'</span><button type="button" onclick="bonoSil('+i+')">Sil</button></div><div class="izgara">'
    + '<div class="alan"><label>'+(cekMi?'Çek Tutarı':'Tutar')+'</label><input data-ekalan="tutar" data-i="'+i+'" inputmode="decimal" value="'+esc(b.tutar||"")+'"></div>'
    + '<div class="alan"><label>'+(cekMi?'Düzenleme Tarihi':'Tanzim')+' (GG/AA/YYYY)</label><input data-ekalan="tanzim" data-i="'+i+'" placeholder="GG/AA/YYYY" value="'+esc(b.tanzim||"")+'"></div>'
    + '<div class="alan"><label>'+(cekMi?'İbraz Tarihi':'Vade')+' (GG/AA/YYYY)</label><input data-ekalan="vade" data-i="'+i+'" placeholder="GG/AA/YYYY" value="'+esc(b.vade||"")+'"></div>'
    + (cekMi ? "" : ('<div class="alan"><label>Tanzim Yeri</label><input data-ekalan="tanzim_yeri" data-i="'+i+'" placeholder="Örn. ALANYA" value="'+esc(b.tanzim_yeri||"")+'"></div>'))
      + (cekMi ? ('<div class="alan"><label>Çek Numarası *</label><input data-ekalan="cek_no" data-i="'+i+'" value="'+esc((b.seri_kodu||!window.UYAP_V137)?(b.cek_no||""):(window.UYAP_V137.ayirEk(b),b.cek_no||""))+'"></div>'
      + '<div class="alan"><label>Seri Kodu *</label><input data-ekalan="seri_kodu" data-i="'+i+'" value="'+esc(b.seri_kodu||"")+'"></div>'
      + '<div class="alan"><label>Karşılıksızdır Şerhi Tarihi *</label><input data-ekalan="serh_tarihi" data-i="'+i+'" placeholder="GG/AA/YYYY" value="'+esc(b.serh_tarihi||b.vade||"")+'"></div>'
      + '<div class="alan"><label>Şerh Türü</label><select data-ekalan="serh_turu" data-i="'+i+'">'+[["","— seçin —"],["karsiliksiz","Karşılıksız (para yetersizliği)"],["hesap_kapali","Hesap kapalı"],["imza_farkli","İmza farklı"],["diger","Diğer"]].map(o=>'<option value="'+o[0]+'"'+((b.serh_turu||"")===o[0]?" selected":"")+'>'+o[1]+'</option>').join("")+'</select><div class="v137EkImza" style="color:#92400e;background:#fffbeb;'+((b.serh_turu==="imza_farkli")?"":"display:none")+'">İmza farklılığı bir karşılıksızlık şerhi değildir. %10 çek tazminatı ayrıca kontrol edilmelidir.</div></div>'
      + '<div class="alan"><label>Banka Adı</label><input data-ekalan="banka_adi" data-i="'+i+'" value="'+esc(b.banka_adi||"")+'"></div>'
      + '<div class="alan"><label>Şube Adı</label><input data-ekalan="banka_sube_adi" data-i="'+i+'" value="'+esc(b.banka_sube_adi||"")+'"></div>') : "")
    + '<div class="alan"><label>Faiz Oranı (%)</label><input data-ekalan="faiz" data-i="'+i+'" inputmode="decimal" value="'+esc(b.faiz||"")+'"></div>'
    + (cekMi ? "" : ('<div class="alan"><label>Kısmi Ödeme</label><input data-ekalan="odeme" data-i="'+i+'" inputmode="decimal" value="'+esc(b.odeme||"0")+'"></div>'))
    + (cekMi ? ('<div class="alan genis cekBankaPanel" style="display:block"><b>Banka Yasal Bedeli &amp; Karşılıksız Kalan Miktar</b> <span class="kucuk">'+(cekBankaLimiti.yil||"")+' TCMB Limiti: '+cekLimitYazi()+'</span>'
        + '<div class="secenekler"><label class="'+((b.bankaSecim||"hayir")==="hayir"?"secili":"")+'"><input type="radio" name="ekCekSecim'+i+'" data-eksecim="hayir" data-i="'+i+'" '+((b.bankaSecim||"hayir")==="hayir"?"checked":"")+'> Hayır (Ödeme yapılmadı)</label>'
        + '<label class="'+(b.bankaSecim==="yasal"?"secili":"")+'"><input type="radio" name="ekCekSecim'+i+'" data-eksecim="yasal" data-i="'+i+'" '+(b.bankaSecim==="yasal"?"checked":"")+'> Evet — Banka Yasal Bedeli ('+cekLimitYazi()+') Alındı</label>'
        + '<label class="'+(b.bankaSecim==="farkli"?"secili":"")+'"><input type="radio" name="ekCekSecim'+i+'" data-eksecim="farkli" data-i="'+i+'" '+(b.bankaSecim==="farkli"?"checked":"")+'> Kısmi Ödeme / Farklı Tutar Var</label></div>'
        + '<div class="ikili"><div class="alan"><label>Ödenen Tutar</label><input data-ekalan="odeme" data-i="'+i+'" inputmode="decimal" value="'+esc(b.odeme||"0")+'" '+(b.bankaSecim==="farkli"?"":"readonly")+'></div>'
        + '<div class="alan"><label>Karşılıksız Kalan Miktar</label><input data-ekalan="kalan" data-i="'+i+'" inputmode="decimal" value="'+esc(trSayi(Math.max(0,(sayiOku(b.tutar)||0)-(sayiOku(b.odeme)||0))))+'" '+(b.bankaSecim==="farkli"?"":"readonly")+'></div></div>'
        + '<div class="ipucu">Ödenen veya karşılıksız kalan miktardan hangisini yazarsanız diğeri otomatik hesaplanır.</div><div class="cekBankaHata" id="ekCekHata'+i+'"></div></div>') : "")

    + (cekMi ? ('<div class="alan"><label>%10 Çek Tazminatı</label><label style="justify-content:flex-start"><input type="checkbox" data-ekalan="tazminat" data-i="'+i+'" '+(b.tazminat!==false?"checked":"")+' style="width:auto"> %10 tazminat eklensin</label><div class="ipucu" id="ekTaz'+i+'"></div></div>') : "")
    + '<div class="alan"><label>Binde 3 Komisyon</label><label style="justify-content:flex-start"><input type="checkbox" data-ekalan="komisyon" data-i="'+i+'" '+(b.komisyon?"checked":"")+' style="width:auto"> %0,3 komisyon eklensin</label><div class="ipucu" id="ekKom'+i+'"></div></div>'
    + (b.not ? '<div class="alan genis ekTutarNot" data-durum="supheli"><label>Tutar <span><span class="durum supheli">Tereddütlü — kontrol edin</span> <button type="button" class="onayla" onclick="ekTutarOnayla('+i+')" title="Değer doğruysa onaylayın; yanlışsa alanı doğrudan düzeltin">✓ Doğrudur</button></span></label><div class="neden" style="display:block;color:var(--sari)">⚠️ '+esc(b.not)+'</div></div>' : "")
    + '</div></div>').join("");
  const bas=$("#bono1Bas"); if(bas){ bas.style.display = ekBonolar.length ? "" : "none"; bas.textContent = cekMi ? "Çek 1" : "Bono 1"; }
  toplamOzetGuncelle();
}
function bonoEkle(veri){
  const turEl=girdiBul("senet.tur");
  const tur = turEl ? turEl.value : "bono";
  ekBonolar.push(Object.assign({tutar:"", tanzim:"", vade:"", cek_no:"", banka_adi:"", banka_sube_adi:"", faiz:ekBonoFaizVarsayilan(), komisyon: tur!=="adi", tazminat: tur==="cek", odeme:"0", bankaSecim:"hayir", kaynak:"", not:""}, veri||{}));
  ekBonolariCiz();
}
function bonoSil(i){ ekBonolar.splice(i,1); ekBonolariCiz(); ozetGuncelle(); }
document.addEventListener("input", ev=>{
  const el=ev.target; if(!el.dataset || el.dataset.ekalan===undefined) return;
  const i=+el.dataset.i, k=el.dataset.ekalan; if(!ekBonolar[i]) return;
  ekBonolar[i][k] = (k==="komisyon"||k==="tazminat") ? el.checked : el.value;
  if(girdiBul("senet.tur") && girdiBul("senet.tur").value==="cek"){
    const bb=ekBonolar[i], kk=el.closest(".bonoKart");
    if(k==="serh_tarihi") bb.serh_elle=true;
    if(k==="vade" && !bb.serh_elle){bb.serh_tarihi=el.value; const ss=kk&&kk.querySelector('[data-ekalan="serh_tarihi"]'); if(ss)ss.value=el.value;}
    if(k==="serh_turu" && kk){const nn=kk.querySelector(".v137EkImza"); if(nn)nn.style.display=el.value==="imza_farkli"?"":"none";}
  }
  if(k==="kalan" || k==="odeme" || k==="tutar"){
    const t=sayiOku(ekBonolar[i].tutar)||0;
    if(k==="kalan"){ const kl=sayiOku(el.value); if(kl!==null) ekBonolar[i].odeme = String(Math.round((t-kl)*100)/100).replace(".", ","); }
    const kart=el.closest(".bonoKart");
    if(kart){
      const od=sayiOku(ekBonolar[i].odeme)||0;
      const odEl=kart.querySelector('[data-ekalan="odeme"]'), klEl=kart.querySelector('[data-ekalan="kalan"]');
      if(odEl && odEl!==el) odEl.value = ekBonolar[i].odeme;
      if(klEl && klEl!==el) klEl.value = t ? trSayi(Math.round((t-od)*100)/100) : "";
      const h=$("#ekCekHata"+i);
      if(h){ let m=""; if(od<0) m="Ödenen tutar negatif olamaz."; else if(t && od>=t) m="Karşılıksız kalan miktar sıfırdan büyük olmalıdır."; h.textContent=m; h.style.display=m?"block":"none"; }
    }
  }
  toplamOzetGuncelle();
});
document.addEventListener("change", ev=>{
  const el=ev.target; if(!el.dataset || el.dataset.eksecim===undefined) return;
  const i=+el.dataset.i, b=ekBonolar[i]; if(!b) return;
  const v=el.dataset.eksecim; b.bankaSecim=v;
  const t=sayiOku(b.tutar)||0;
  if(v==="hayir") b.odeme="0";
  else if(v==="yasal"){
    if(cekParaTL()){ const lim=cekLimitTutar(); b.odeme=String(Math.round((t?Math.min(t,lim):lim)*100)/100).replace(".", ","); }
    else { b.bankaSecim="farkli"; alert("Banka yasal sorumluluk bedeli (" + cekLimitYazi() + ") TL olarak belirlenmiştir. Yabancı para çekte bankanın ödediği tutarı çekin para birimi cinsinden giriniz."); }
  }
  ekBonolariCiz(); ozetGuncelle();
});
document.addEventListener("change", ev=>{
  const el=ev.target; if(!el.dataset || (el.dataset.ekalan!=="komisyon" && el.dataset.ekalan!=="tazminat")) return;
  const i=+el.dataset.i; if(ekBonolar[i]) ekBonolar[i][el.dataset.ekalan] = el.checked;
  toplamOzetGuncelle();
});
function ekBonoTopla(){
  const turEl=girdiBul("senet.tur"); const cekMi = turEl && turEl.value==="cek";
  return ekBonolar.map((b,i)=>{
    const t=sayiOku(b.tutar)||0, od=sayiOku(b.odeme)||0;
    const matrah = cekMi ? Math.max(0, t - od) : t;
    const kom = b.komisyon ? Math.round(matrah*0.003*100)/100 : 0;
    const taz = (cekMi && b.tazminat!==false) ? Math.round(matrah*0.10*100)/100 : 0;
    const obj = Object.assign({tutar:b.tutar, tanzim:b.tanzim, vade:b.vade, faiz_orani:b.faiz, komisyon_tutari:String(kom).replace(".",","), odeme_tutari:b.odeme||"0", para:girdiBul("senet.para").value}, mfSenetAlanlari(i+1));
    if(cekMi){
      obj.ibraz_tarihi = b.vade;
      obj.cek_no = b.cek_no||""; obj.seri_kodu=b.seri_kodu||""; obj.serh_tarihi=b.serh_tarihi||b.vade||""; obj.serh_turu=b.serh_turu||"";
      obj.banka_adi = b.banka_adi||""; obj.banka_sube_adi = b.banka_sube_adi||"";
      obj.cek_tazminati_tutari = String(taz).replace(".",",");
      obj.cek_tazminati_var = b.tazminat!==false;
      obj.odeme_turu = b.bankaSecim||"hayir";
    }
    return obj;
  });
}
function toplamOzetGuncelle(){
  const k=$("#toplamOzet"); if(!k) return;
  const turEl=girdiBul("senet.tur"); if(!turEl){ k.innerHTML=""; return; }
  const tur=turEl.value||"bono", para=girdiBul("senet.para").value||"TL", takip=$("#takip").value;
  const cekMi = tur==="cek";
  const liste=[{mfIdx:0, tutar:sayiOku(girdiBul("senet.tutar").value)||0, vade:girdiBul("senet.vade").value, faiz:sayiOku($("#faiz").value)||0,
    kom:sayiOku($("#komisyon").value)||0, taz:cekMi?(sayiOku($("#cekTazminat").value)||0):0, od:sayiOku($("#odeme").value)||0}];
  ekBonolar.forEach((b,bi)=>{
    const t=sayiOku(b.tutar)||0, od=sayiOku(b.odeme)||0, m=cekMi?Math.max(0,t-od):t;
    liste.push({mfIdx:bi+1, tutar:t, vade:b.vade, faiz:sayiOku(b.faiz)||0, kom:b.komisyon?Math.round(m*0.003*100)/100:0,
      taz:(cekMi && b.tazminat!==false)?Math.round(m*0.10*100)/100:0, od:od});
  });
  let asil=0, faiz=0, kom=0, taz=0, od=0;
  window.__sonDonemFaiz = [];
  liste.forEach(x=>{ asil+=x.tutar; od+=x.od; kom+=x.kom; taz+=x.taz; faiz+=islemisFaizHesap(x.tutar, x.faiz, x.vade, takip, tur, x.od, x.mfIdx); });
  const genel = (asil - od) + faiz + taz + kom;
  let html = "<b>Toplam Özet:</b> "+liste.length+(cekMi?" çek":" senet")
    +" · "+(cekMi?"Karşılıksız asıl alacak":"Asıl alacak")+": <b>"+trSayi(cekMi?(asil-od):asil)+" "+para+"</b>"
    +" · İşlemiş faiz: <b>"+trSayi(faiz)+" "+para+"</b>"
    +(cekMi ? (" · %10 Çek tazminatı: <b>"+trSayi(taz)+" "+para+"</b>") : "")
    +" · Komisyon: <b>"+trSayi(kom)+" "+para+"</b>"
    +(od?" · Kısmi ödeme: <b>"+trSayi(od)+" "+para+"</b>":"")
    +" · Genel toplam: <b>"+trSayi(genel)+" "+para+"</b>";
  if(para!=="TL"){ const kur=sayiOku($("#kur").value)||0; if(kur) html += " · TL karşılığı (harca esas): <b>"+trSayi(genel*kur)+" TL</b>"; }
  html += donemFaizOzetHtml();
  k.innerHTML = html;
  ekBonolar.forEach((b,i)=>{
    const t=sayiOku(b.tutar)||0, od=sayiOku(b.odeme)||0, m=cekMi?Math.max(0,t-od):t;
    const e=$("#ekKom"+i); if(e){ e.textContent = b.komisyon ? ("Komisyon: "+trSayi(Math.round(m*0.003*100)/100)) : "Komisyon yok"; }
    const et=$("#ekTaz"+i); if(et){ et.textContent = (b.tazminat!==false) ? ("Tazminat: "+trSayi(Math.round(m*0.10*100)/100)) : "Tazminat yok"; }
  });
}
function pdfBonoSec(){ $("#ekDosya").click(); }
document.addEventListener("change", ev=>{ if(ev.target.id==="ekDosya"){ const el=ev.target; dosyalariBellegeAlMasa(el.files).then(k=>{ el.value=""; const ok=bosDosyalariAyiklaMasa(k); if(ok.length) ekDosyalariOku(ok); }); } });
async function dosyalariYukle(fs){
  await yukle(fs[0]);
  if(fs.length>1) await ekDosyalariOku(fs.slice(1));
}
function alanDeger(a){ return a && a.deger!==null && a.deger!==undefined ? String(a.deger) : ""; }
async function ekDosyalariOku(fs){
  $("#yukleniyor").style.display="flex";
  const notlar=[];
  try{
    for(const f of fs){
      const r = await fetch("/api/oku",{method:"POST", headers:{"X-Dosya-Adi":encodeURIComponent(f.name),"Content-Type":"application/octet-stream"}, body:f});
      const j = await r.json();
      if(!r.ok || !j.ok){ notlar.push(f.name+": okunamadı ("+(j.hata||"")+")"); continue; }
      const sn=j.senet||{};
      const para=alanDeger(sn.para).toUpperCase(), mevcutPara=(girdiBul("senet.para").value||"").toUpperCase();
      const sorun=[];
      ["tutar","vade","tanzim"].forEach(x=>{ if(!sn[x] || sn[x].durum!=="kesin") sorun.push(x+" kontrol edin"); });
      if(para && mevcutPara && para!==mevcutPara) sorun.push("para birimi "+para+" okundu, takipteki para birimi "+mevcutPara+"; aynı takipte farklı para birimi kullanılamaz");
      const mevcutBorclu = borcluVeri.length ? (girdiBul("borclu0.ad")||{value:""}).value.toLocaleUpperCase("tr-TR").trim() : "";
      const yeniBorclu = j.borclular && j.borclular.length ? alanDeger(j.borclular[0].ad).toLocaleUpperCase("tr-TR").replace(/\s+/g," ").trim() : "";
      if(yeniBorclu && mevcutBorclu && yeniBorclu!==mevcutBorclu) sorun.push("bu belgedeki borçlu ("+yeniBorclu+") mevcut borçludan farklı görünüyor; tarafları kontrol edin");
      let tv = "";
      if(sn.tutar && sn.tutar.deger!==null && sn.tutar.deger!==undefined){ const n = typeof sn.tutar.deger==="number" ? sn.tutar.deger : sayiOku(String(sn.tutar.deger)); tv = n===null ? String(sn.tutar.deger) : trSayi(n); }
      bonoEkle({tutar: tv, tanzim: alanDeger(sn.tanzim), vade: alanDeger(sn.vade), kaynak:f.name, not: sorun.join("; ")});
      if(j.toplam_sayfa>2) notlar.push(f.name+": belge "+j.toplam_sayfa+" sayfa; ilk 2 sayfa okundu. Aynı PDF içinde başka bono varsa + Yeni Bono Ekle ile elle ekleyin.");
    }
  }catch(e){ notlar.push("Hata: "+e.message); }
  finally{ $("#yukleniyor").style.display="none"; }
  ekBonolariCiz(); ozetGuncelle();
  if(notlar.length) alert(notlar.join("\n"));
}

// ---------- Ciro: Lehdar / Hamil ve cirantalar ----------
let lehdarKayit = null;
let alacakliSifat = "lehdar";
function alacakliAnlik(){
  const o={};
  TARAF_ALAN.forEach(x=>{ const k=x[0]; const el=girdiBul("alacakli."+k); if(!el) return; const kap=el.closest(".alan"); o[k]={deger:el.value, durum:kap.dataset.durum, neden:kap.querySelector(".neden").textContent, gizli:kap.style.display==="none"}; });
  const ib=girdiBul("alacakli.iban"); o.iban = ib ? ib.value : "";
  o.uets = {deger: uetsAlaniOku("alacakli")};
  return o;
}
function alacakliYukle(o){
  TARAF_ALAN.forEach(x=>{ const k=x[0]; const el=girdiBul("alacakli."+k); if(!el || !o[k]) return; const kap=el.closest(".alan");
    el.value = o[k].deger || ""; kap.style.display = o[k].gizli ? "none" : ""; kap.dataset.durum = o[k].durum || "elle"; durumGoster(kap, kap.dataset.durum, o[k].neden || ""); });
  const ib=girdiBul("alacakli.iban"); if(ib) ib.value = o.iban || "";
  uetsAlaniDoldur("alacakli", o);
  tipDegisti("alacakli.tip"); mersisUnvanGoster();
}
function alacakliBosalt(){
  TARAF_ALAN.forEach(x=>{ const k=x[0]; if(k==="iban") return; const el=girdiBul("alacakli."+k); if(!el) return; const kap=el.closest(".alan");
    if(k==="tip"){ el.value="kisi"; kap.dataset.durum="elle"; durumGoster(kap,"elle",""); return; }
    el.value="";
    if(k==="vergi_dairesi" || k==="mersis"){ kap.style.display="none"; kap.dataset.durum="gerekmez"; durumGoster(kap,"gerekmez",""); return; }
    kap.style.display=""; kap.dataset.durum="okunamadi"; durumGoster(kap,"okunamadi","Hamil (alacaklı) bilgisini elle giriniz"); });
  const ib=girdiBul("alacakli.iban"); if(ib) ib.value="";
  mersisUnvanGoster();
}
function ciroSifirla(){
  lehdarKayit=null; alacakliSifat="lehdar";
  const r=document.querySelector('input[name="alacakliSifat"][value="lehdar"]'); if(r) r.checked=true;
  const h=$("#hamilBanner"); if(h) h.style.display="none";
  const n=$("#cirantaNot"); if(n) n.textContent="";
  const c=document.querySelector('input[name="baskaCiranta"][value="hayir"]'); if(c) c.checked=true;
  const u=$("#cirantaUyari"); if(u) u.style.display="none";
  ciroGorunurluk();
}
function ciroGorunurluk(){
  const t=girdiBul("senet.tur"); const adi = t && t.value==="adi";
  ["sifatKutu","cirantaSoru"].forEach(id=>{ const e=document.getElementById(id); if(e) e.style.display = adi ? "none" : ""; });
}
document.addEventListener("change", ev=>{ if(ev.target.dataset && ev.target.dataset.alan==="senet.tur") ciroGorunurluk(); });
function normAd(v){ return String(v||"").toLocaleUpperCase("tr-TR").replace(/[^0-9A-ZÇĞİÖŞÜ ]/g," ").replace(/\b(LTD|ŞTİ|STI|LİMİTED|ŞİRKETİ|SIRKETI|A|Ş|TİC|TIC)\b/g," ").replace(/\s+/g," ").trim(); }
function sifatSec(v){
  if(v===alacakliSifat) return;
  if(v==="hamil"){
    lehdarKayit = alacakliAnlik();
    alacakliSifat="hamil";
    alacakliBosalt();
    $("#hamilBanner").style.display="";
    lehdariCirantaEkle(true);
  } else {
    alacakliSifat="lehdar";
    if(lehdarKayit) alacakliYukle(lehdarKayit);
    $("#hamilBanner").style.display="none";
  }
  ozetGuncelle();
}
function lehdariCirantaEkle(otomatik){
  const not=$("#cirantaNot");
  const L = lehdarKayit;
  if(!L || !L.ad || !String(L.ad.deger||"").trim()){ if(not) not.textContent="Senetteki lehdar bilgisi yok; cirantayı + Ciranta (Borçlu) Ekle ile elle girebilirsiniz."; return; }
  borcluVeri = borcluDegerleriTopla();
  const lad=normAd(L.ad.deger), lkim=String((L.kimlik&&L.kimlik.deger)||"").replace(/\D/g,"");
  const var_ = borcluVeri.some(b=>{ const bad=normAd(b.ad&&b.ad.deger), bkim=String((b.kimlik&&b.kimlik.deger)||"").replace(/\D/g,""); return (lkim && bkim && lkim===bkim) || (lad && bad && lad===bad); });
  if(var_){ if(not) not.textContent="Lehdar zaten borçlular arasında; tekrar eklenmedi."; return; }
  const kopya={rol:"ciranta", cirantaEtiket:"Ciranta (Lehdar)"};
  TARAF_ALAN.forEach(x=>{ const k=x[0]; if(k==="iban") return; const a=L[k]; kopya[k] = a ? {deger:a.deger, durum:(a.deger?"elle":(a.durum||"okunamadi")), neden:a.neden||""} : {deger:null,durum:"okunamadi",neden:"Elle girin"}; });
  borcluVeri.push(kopya);
  borclulariCiz(); mersisUnvanGoster(); evrakTuruUygula(); ozetGuncelle();
  if(not) not.textContent = otomatik ? "Lehdar otomatik olarak borçlulara (ciranta) eklendi; istemiyorsanız silebilirsiniz." : "Lehdar, ciranta olarak borçlulara eklendi; istemiyorsanız silebilirsiniz.";
}
function bosKartMi(b){ return !["ad","kimlik","adres"].some(k=>b[k] && String(b[k].deger||"").trim()); }
function cirantaEkle(){
  borcluVeri = borcluDegerleriTopla();
  const bos={deger:null,durum:"okunamadi",neden:"Ciranta bilgisini elle giriniz"};
  borcluVeri.push({rol:"ciranta", cirantaEtiket:"Ciranta", tip:{deger:"kisi",durum:"elle"},ad:bos,kimlik:bos,adres:bos,il:bos,ilce:bos,vergi_dairesi:{durum:"gerekmez"},mersis:{durum:"gerekmez"}});
  borclulariCiz(); evrakTuruUygula(); ozetGuncelle();
}
function cirantaSorusu(v){
  const u=$("#cirantaUyari");
  if(v==="evet"){
    u.style.display="";
    borcluVeri = borcluDegerleriTopla();
    if(!borcluVeri.some(bosKartMi)) cirantaEkle();
  } else u.style.display="none";
}

// ---------- Vekaletname (alacaklı TC/adres) ----------
async function vekaletnameYukle(){
  const inp=$("#vekaletDosya"); const vf=bosDosyalariAyiklaMasa(await dosyalariBellegeAlMasa(inp.files)); const f=vf[0];
  const d=$("#vekaletDurum");
  if(!f){ d.textContent="Önce vekaletname dosyasını seçin."; return; }
  if(!girdiBul("alacakli.ad")){ d.textContent="Önce senedi yükleyin veya elle giriş başlatın."; return; }
  $("#yukleniyor").style.display="flex";
  $("#vekaletBtn").disabled=true;
  d.textContent="Vekaletname okunuyor…";
  try{
    const r=await fetch("/api/vekaletname-oku",{method:"POST",headers:{"Content-Type":"application/json"},body:await dosyalarJsonGovde(vf)});
    const j=await r.json();
    if(!r.ok || !j.ok) throw new Error(j.hata||"Okuma başarısız");
    d.textContent = vekaletnameUygula(j);
  }catch(e){ d.textContent="Vekaletname okunamadı: "+e.message+". Alacaklı bilgilerini elle doldurunuz."; }
  finally{ $("#yukleniyor").style.display="none"; $("#vekaletBtn").disabled=false; }
}
function vkYaz(k, a, etiket){
  const el=girdiBul("alacakli."+k); if(!el || !a) return;
  const kap=el.closest(".alan");
  if(a.durum==="gerekmez") return;
  kap.style.display="";
  el.value = (a.deger===null || a.deger===undefined) ? "" : a.deger;
  let durum=a.durum;
  if(!el.value.trim()) durum="okunamadi";
  kap.dataset.durum=durum;
  durumGoster(kap, durum, durum==="okunamadi" ? (a.neden || "Vekaletnameden okunamadı — lütfen elle doldurunuz") : ("Vekaletnameden alındı" + (a.neden ? ": "+a.neden : "") + "; kontrol edin"));
  if(durum==="kesin"){ kap.dataset.durum="supheli"; durumGoster(kap,"supheli","Vekaletnameden alındı; kontrol edin"); }
}
function vekaletnameUygula(j){
  const hamil = (typeof alacakliSifat!=="undefined") && alacakliSifat==="hamil";
  const tipEl=girdiBul("alacakli.tip");
  const tip = j.tip && j.tip.deger;
  if(tip==="kisi" || tip==="kurum"){
    if(hamil || !tipEl.value || tipEl.value!==tip){ tipEl.value=tip; }
    tipDegisti("alacakli.tip");
  }
  // kimlik ve adres: vekaletnameden alınır; okunamadıysa kırmızı işaretlenir
  ["kimlik","adres","il","ilce"].forEach(k=>vkYaz(k, j[k]));
  uetsAlaniDoldur("alacakli", {uets: j.uets});
  if(tip==="kurum") vkYaz("mersis", j.mersis);
  // ad: boşsa, hamil modunda ya da vekaletname daha tam unvan veriyorsa
  const adEl=girdiBul("alacakli.ad");
  if(j.ad && j.ad.deger){
    const mevcut=adEl.value.trim();
    if(!mevcut || hamil || (j.ad.durum==="kesin" && String(j.ad.deger).trim().length>mevcut.length && mevcut.toLocaleUpperCase("tr-TR").split(" ")[0]===String(j.ad.deger).trim().toLocaleUpperCase("tr-TR").split(" ")[0])){
      vkYaz("ad", j.ad);
    }
  } else if(!adEl.value.trim()){
    vkYaz("ad", j.ad || {deger:null,durum:"okunamadi"});
  }
  mersisUnvanGoster();
  ozetGuncelle();
  let m = j.okuma_ozeti || "";
  if(j.mesaj) m += " " + j.mesaj;
  const kim=j.kimlik||{}, adr=j.adres||{};
  if(kim.deger || adr.deger) m = (m || "Vekaletname okundu.") + " Alacaklı " + (hamil ? "(hamil) " : "") + "bilgilerine yazıldı.";
  return m;
}

// ---------- TC / VKN / MERSİS kesin kontrol ----------
function tcGecerliJs(v){
  if(!/^[1-9]\d{10}$/.test(v)) return false;
  const d = v.split("").map(Number);
  const d10 = ((d[0]+d[2]+d[4]+d[6]+d[8])*7 - (d[1]+d[3]+d[5]+d[7])) % 10;
  const d11 = d.slice(0,10).reduce((a,b)=>a+b,0) % 10;
  return ((d10+10)%10)===d[9] && d11===d[10];
}
function vknGecerliJs(v){
  if(!/^\d{10}$/.test(v)) return false;
  const d = v.split("").map(Number);
  let toplam=0;
  for(let i=0;i<9;i++){ const tmp=(d[i]+(9-i))%10; let katki=0; if(tmp!==0){ katki=(tmp*Math.pow(2,9-i))%9; if(katki===0) katki=9; } toplam+=katki; }
  return (10-(toplam%10))%10===d[9];
}
function kimlikKontrol(){
  const sorun=[];
  const isaretle=(el, neden)=>{ if(!el) return; const kap=el.closest(".alan"); if(!kap) return; kap.dataset.durum="okunamadi"; durumGoster(kap,"okunamadi",neden); if(!sorun.id) sorun.id = kap.id; };
  const taraflar=[["Alacaklı","alacakli"]].concat(borcluVeri.map((_,i)=>["Borçlu "+(i+1),"borclu"+i]));
  for(const [ad,onek] of taraflar){
    const tipEl=girdiBul(onek+".tip"), kimEl=girdiBul(onek+".kimlik"), merEl=girdiBul(onek+".mersis");
    const tip=tipEl?tipEl.value:"kisi";
    const ham=kimEl?kimEl.value.replace(/\s/g,""):"";
    const adDeger=(girdiBul(onek+".ad")||{value:""}).value.trim();
    const etiket=ad+(adDeger?" ("+adDeger+")":"");
    let hata="";
    if(tip==="kisi"){
      if(!ham) hata="TC Kimlik No boş";
      else if(!/^\d+$/.test(ham)) hata="TC Kimlik No yalnızca 11 rakamdan oluşmalıdır; yazılan: '"+ham+"'";
      else if(!tcGecerliJs(ham)) hata="Geçersiz TC Kimlik No ("+ham+"); 11 rakam ve geçerli kontrol hanesi olmalı";
    } else {
      if(ham && !/^\d+$/.test(ham)) hata="Vergi No yalnızca 10 rakamdan oluşmalıdır; yazılan: '"+ham+"'";
      else if(ham && !vknGecerliJs(ham)) hata="Geçersiz Vergi No ("+ham+"); 10 rakam ve geçerli kontrol hanesi olmalı";
      const mer=merEl?merEl.value.replace(/\s/g,""):"";
      if(mer && !/^\d{16}$/.test(mer)){
        const mh="MERSİS No 16 rakamdan oluşmalıdır; yazılan: '"+mer+"'";
        sorun.push(etiket+": "+mh); isaretle(merEl, mh);
      }
    }
    if(hata){ sorun.push(etiket+": "+hata); isaretle(kimEl, hata); }
  }
  if(typeof vekilSecim==="function" && vekilSecim()==="4"){
    const v=$("#dv_tc"); const vt=v?v.value.replace(/\s/g,""):"";
    if(vt && !tcGecerliJs(vt)){ sorun.push("Alacaklı Vekili: Geçersiz TC Kimlik No ("+vt+"); 11 rakam ve geçerli kontrol hanesi olmalı"); if(v){ v.style.borderColor="#c0392b"; } }
  }
  return sorun;
}


// ---------- Alacaklı IBAN ----------
function ibanNormJs(v){ let s=String(v||"").replace(/[\s\-\.]/g,"").toUpperCase(); if(/^[0-9]{24}$/.test(s)) s="TR"+s; return s; }
function ibanGecerliJs(v){
  const s=ibanNormJs(v);
  if(!/^TR[0-9]{24}$/.test(s)) return false;
  const y=s.slice(4)+s.slice(0,4);
  let kalan=0;
  for(const ch of y){ const d=parseInt(ch,36); const parca = d>9 ? String(d) : String(d); for(const c of parca){ kalan=(kalan*10+Number(c))%97; } }
  return kalan===1;
}
function ibanBicimle(s){ s=ibanNormJs(s); return s.replace(/(.{4})/g,"$1 ").trim(); }
let ibanKayitlari=[];
function ibanListeCiz(){
  const sel=document.getElementById("ibanKayitli"); if(!sel) return;
  sel.innerHTML='<option value="">— kayıtlı IBAN seç —</option>'+ibanKayitlari.map((x,i)=>'<option value="'+i+'">'+esc(x.ad)+' — '+esc(ibanBicimle(x.iban))+'</option>').join("");
}
async function ibanlariYukle(){ try{ const r=await fetch("/api/ibanlar"); const j=await r.json(); ibanKayitlari=j.liste||[]; ibanListeCiz(); }catch(e){} }
async function ibanKaydet(){
  const el=girdiBul("alacakli.iban");
  if(!el || !ibanGecerliJs(el.value)){ alert("Önce geçerli bir IBAN girin."); return; }
  const adEl=girdiBul("alacakli.ad");
  const ad=prompt("Bu IBAN için kayıt adı:", adEl ? adEl.value : "");
  if(ad===null) return;
  const r=await fetch("/api/ibanlar",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({ad:ad, iban:ibanNormJs(el.value)})});
  const j=await r.json();
  if(!j.ok){ alert(j.hata||"Kaydedilemedi"); return; }
  ibanKayitlari=j.liste||[]; ibanListeCiz();
}
async function ibanSil(){
  const sel=document.getElementById("ibanKayitli");
  if(sel.value===""){ alert("Silmek için kayıtlı IBAN seçin."); return; }
  const x=ibanKayitlari[Number(sel.value)];
  if(!confirm(x.ad+" kaydı silinsin mi?")) return;
  const r=await fetch("/api/ibanlar",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({sil:true, iban:x.iban})});
  const j=await r.json(); ibanKayitlari=j.liste||[]; ibanListeCiz();
}
document.addEventListener("change", ev=>{
  if(ev.target && ev.target.id==="ibanKayitli" && ev.target.value!==""){
    const x=ibanKayitlari[Number(ev.target.value)];
    const el=girdiBul("alacakli.iban");
    if(x && el){ el.value=ibanBicimle(x.iban); const kap=el.closest(".alan"); kap.dataset.durum="elle"; durumGoster(kap,"elle",""); ozetGuncelle(); }
  }
});
document.addEventListener("focusout", ev=>{
  const el=ev.target;
  if(el && el.dataset && el.dataset.alan==="alacakli.iban" && el.value.trim()){
    const kap=el.closest(".alan");
    if(ibanGecerliJs(el.value)){ el.value=ibanBicimle(el.value); if(kap.dataset.durum!=="kesin"){ kap.dataset.durum="elle"; durumGoster(kap,"elle",""); } }
    else { kap.dataset.durum="okunamadi"; durumGoster(kap,"okunamadi","IBAN geçersiz: TR + 24 rakam olmalı ve kontrol basamakları tutmalı"); }
    ozetGuncelle();
  }
});

// ==================== İLAM (MAHKEME KARARI) MODÜLÜ ====================
const ILAM_KOD_SECENEK = [
  ["7172","7172 - Asıl Alacak"], ["8719","8719 - Kıdem Tazminatı"], ["6664","6664 - İhbar Tazminatı"],
  ["8723","8723 - Fazla Mesai"], ["9220","9220 - UBGT Ücreti"], ["8721","8721 - Yıllık İzin Ücreti"],
  ["9984","9984 - İşçi Ücret Alacağı"], ["12800","12800 - Maddi Tazminat"], ["12032","12032 - Manevi Tazminat"],
  ["7188","7188 - Mahkeme Vekalet Ücreti"], ["8709","8709 - Yargı Giderleri"], ["8732","8732 - Harç"], ["10496","10496 - Diğer Alacaklar"], ["9472","9472 - İcra İnkâr Tazminatı"], ["9227","9227 - Kötü Niyet Tazminatı"]
];
let ilamDurum = {
  taraf: "davaci",
  davaci: {}, davali: {},
  davaci_vekilleri: [], davali_vekilleri: [], borclu_vekilleri: [],
  tumKalemler: [],
  kalemler: [],
  kesinlesme_serhi_var: false,
  kesinlesme_gerektirir: false,
  kesinlesme_nedeni: "",
  ozet_notlar: "",
  sonHesap: null,
  sonKesinlesme: null,
};


// ==================== v1.19.0: Tebligat Muhatabı (Karşı Taraf Avukatı — Tebligat K. m. 11) ====================
const TEBLIGAT_TURLER = ["ilam", "kira", "nafaka", "genel", "rehin"];
const tebligatDurum = { ilam: "vekil", kira: "vekil", nafaka: "vekil", genel: "vekil", rehin: "vekil" };
const tebligatOcrVekil = { ilam: false, kira: false, nafaka: false, genel: false, rehin: false };
function tebligatBvListesi(tur){
  let l = tur === "ilam" ? (ilamDurum.borclu_vekilleri || []) : (ekDurum[tur + "BorcluVekilleri"] || []);
  return l.filter(v => v && String(v.ad_soyad || v.ad || "").trim());
}
function tebligatMuhatabi(tur){ return tebligatDurum[tur] === "borclu" ? "borclu" : "vekil"; }
function tebligatBvGonder(tur){
  if(window.UYAP_KV) return window.UYAP_KV.etkin(tur);
  const l = tur === "ilam" ? (ilamDurum.borclu_vekilleri || []) : (ekDurum[tur + "BorcluVekilleri"] || []);
  return tebligatMuhatabi(tur) === "borclu" ? [] : l.map(v => bvUetsAyir(Object.assign({}, v)));
}
function tebligatSec(tur, deger){
  tebligatDurum[tur] = deger === "borclu" ? "borclu" : "vekil";
  tebligatCiz(tur);
}
function tebligatCiz(tur){
  const kap = document.getElementById(tur + "TebligatSecim"); if(!kap) return;
  const bv = tebligatBvListesi(tur), sec = tebligatMuhatabi(tur);
  const adlar = bv.map(v => "Av. " + esc(String(v.ad_soyad || v.ad || "").replace(/^Av\.?\s*/i, ""))).join(", ");
  const opt = (val, baslik, alt) => '<label style="display:flex;gap:8px;align-items:flex-start;padding:8px 10px;margin:4px 0;border-radius:8px;cursor:pointer;border:2px solid '+(sec===val?'#1e3a8a':'#d6d3cb')+';background:'+(sec===val?'#e8eefc':'#fff')+'">'
    + '<input type="radio" name="'+tur+'TebligatMuhatabi" value="'+val+'" '+(sec===val?'checked':'')+' onchange="tebligatSec(\''+tur+'\',\''+val+'\')" style="margin-top:3px">'
    + '<span><b>'+baslik+'</b><br><span class="kucuk">'+alt+'</span></span></label>';
  let h = '<div style="font-weight:700;color:#1e3a8a;margin-bottom:4px">📬 Tebligat Muhatabı (Karşı Taraf Avukatı — Tebligat K. m. 11)</div>'
    + '<div style="margin-bottom:4px"><b>Karşı tarafta avukat (Borçlu Vekili) var mı? Tebligat kime çıksın?</b></div>'
    + opt("vekil", "⚖️ Avukata (Borçlu Vekiline) Çıksın — Tebligat K. m. 11 (Zorunlu / Önerilen)", "Avukatlı ilamlarda tebligat vekile yapılmazsa takip iptal edilebilir — Tebligat K. m. 11.")
    + opt("borclu", "👤 Doğrudan Borçluya (Asile) Çıksın", "Borçlu vekili XML'e ve tebligata yazılmaz.");
  if(sec === "vekil"){
    h += bv.length ? '<div class="kucuk" style="color:#1f7a4d;margin-top:4px">Tebligat Muhatabı: <b>Borçlu Vekili '+adlar+'</b> (Tebligat K. m. 11) — aşağıdaki borçlu vekili bilgileri XML\'e yazılır.</div>'
      : '<div class="kucuk" style="color:#7a5200;margin-top:4px">Borçlu vekili girilmedi. Karşı tarafın avukatı varsa aşağıya "+ Borçlu Vekili Ekle" ile ekleyin; yoksa "Doğrudan Borçluya" seçin.</div>';
  } else {
    h += (bv.length || tebligatOcrVekil[tur]) ? '<div style="margin-top:6px;padding:8px 10px;background:#fff4d1;border:1px solid #e0b040;border-radius:8px;color:#7a5200"><b>⚠️ Dikkat:</b> '+(bv.length ? 'Karşı taraf vekili ('+adlar+') girilmiş görünüyor. ' : 'Belgede karşı taraf vekili tespit edilmişti. ')+'Avukatla takip edilen işlerde tebligatın asile yapılması Tebligat K. m. 11 uyarınca geçersiz sayılabilir ve takip iptal edilebilir.</div>'
      : '<div class="kucuk" style="margin-top:4px">Tebligat Muhatabı: <b>Doğrudan Borçlu</b></div>';
  }
  h += '<div class="kucuk" style="margin-top:4px;color:#555">ℹ️ Borçlu vekili XML\'de borçlu tarafına bağlı ayrı bir &lt;VekilKisi borcluVekiliMi="E"&gt; kaydı olarak yazılır. UYAP\'a yükledikten sonra "Tamamlanmayan Dosyalarım"da borçlu vekilinin göründüğünü kontrol edin.</div>';
  kap.innerHTML = h;
  const alan = document.getElementById(tur === "ilam" ? "ilamBorcluVekilleri" : tur + "BorcluVekilleri");
  if(alan && alan.parentElement) alan.parentElement.style.display = sec === "borclu" ? "none" : "";
}
function tebligatHepsiCiz(){ TEBLIGAT_TURLER.forEach(tebligatCiz); }
function tebligatOcrIsaretle(tur, varMi){
  if(window.UYAP_KV){
    const bulunan = tebligatBvListesi(tur);
    if(bulunan.length) window.UYAP_KV.ocr(tur, bulunan);
    else if(tur === "ilam") window.UYAP_KV.sifirla(tur);
  }
  tebligatOcrVekil[tur] = !!varMi;
  if(varMi) tebligatDurum[tur] = "vekil";
  tebligatCiz(tur);
}
// v1.18.0: Borçlu vekili satırında fiziksel adres ve PTT UETS Adresi ayrı kutular
function bvUetsAyir(v){
  v = v || {};
  if(window.UYAP_UETS){ const p = UYAP_UETS.ayir(v.adres, v.uets); v.adres = p.adres; v.uets = p.uets; }
  return v;
}
function bvUetsGoster(v){ return window.UYAP_UETS ? UYAP_UETS.birlestir(v.adres, v.uets) : (v.adres || (v.uets ? "PTT UETS Adresi: " + v.uets : "")); }
function tarafUetsGoster(t){ return window.UYAP_UETS ? UYAP_UETS.birlestir(t.adres, t.uets) : (t.adres || ""); }

function ilamTarafFormDoldur(onek, t){
  if(!t) return;
  ["tip","ad","kimlik","adres","il","ilce"].forEach(k=>{
    const el = girdiBul(onek+"."+k);
    if(el && t[k] !== undefined && t[k] !== null){ el.value = t[k]; }
    if(el){ const kap = el.closest(".alan"); if(kap && kap.dataset.durum !== "gerekmez"){ const dolu = String(el.value||"").trim(); kap.dataset.durum = dolu ? "supheli" : "okunamadi"; durumGoster(kap, kap.dataset.durum, dolu ? "İlamdan okundu; kontrol edin, doğruysa ✓ Doğrudur'a basın" : "Kararda okunamadı; elle girin"); } }
  });
}

function ilamTarafSec(taraf){
  ilamDurum.taraf = taraf;
  $("#ilamBtnDavaci").classList.toggle("aktif", taraf === "davaci");
  $("#ilamBtnDavali").classList.toggle("aktif", taraf === "davali");
  const al = taraf === "davaci" ? ilamDurum.davaci : ilamDurum.davali;
  const bo = taraf === "davaci" ? ilamDurum.davali : ilamDurum.davaci;
  if(al && al.ad){ ilamTarafFormDoldur("alacakli", al); uetsAlaniDoldur("alacakli", al); }
  if(bo && bo.ad){
    // v1.15.0: borcluVeri alanları {deger, durum} nesnesidir; düz metin yazılırsa alanAyarla boş gösterir (Borçlu 1 boş kalıyordu).
    if(borcluVeri.length) borcluVeri = borcluDegerleriTopla();
    const alan = (v) => { v = (v===null||v===undefined) ? "" : String(v).trim(); return {deger: v, durum: v ? "okundu" : "okunamadi", neden: v ? "" : "Kararda okunamadı; elle girin"}; };
    const kim = String(bo.kimlik||"").replace(/\D/g, "");
    const mer = String(bo.mersis||"").replace(/\D/g, "") || (kim.length === 16 ? kim : "");
    const tip = (bo.tip === "kurum" || bo.tip === "sirket" || mer.length === 16) ? "kurum" : "kisi";
    let adres = String(bo.adres||"").trim();
    // v1.18.0: UETS fiziksel adres kutusuna yazılmaz; ayrı "PTT UETS Adresi" alanına gider
    const boUetsP = window.UYAP_UETS ? UYAP_UETS.ayir(adres, bo.uets) : {adres: adres, uets: bo.uets || ""};
    adres = boUetsP.adres;
    const onceki = borcluVeri[0] || {};
    borcluVeri[0] = Object.assign({}, onceki, {rol: onceki.rol || "borclu", tip: {deger: tip, durum: "okundu"}, ad: alan(bo.ad), kimlik: alan(kim), adres: alan(adres), il: alan(bo.il), ilce: alan(bo.ilce),
      mersis: tip === "kurum" ? alan(mer) : {deger:"", durum:"gerekmez"}, vergi_dairesi: tip === "kurum" ? alan(bo.vergi_dairesi) : {deger:"", durum:"gerekmez"},
      uets: {deger: boUetsP.uets || "", durum: "elle", neden: ""}});
    borclulariCiz();
  }
  if(ilamDurum.tumKalemler.length){
    ilamDurum.kalemler = ilamDurum.tumKalemler.filter(k => k.taraf === taraf).map(k => Object.assign({}, k));
  }
  const karsiV = taraf === "davaci" ? (ilamDurum.davali_vekilleri || []) : (ilamDurum.davaci_vekilleri || []);
  ilamDurum.borclu_vekilleri = karsiV.map(v => bvUetsAyir(Object.assign({ad_soyad:"", baro_sicil:"", adres:"", uets:""}, v)));
  if(window.UYAP_KV){ const kvIl = tebligatBvListesi("ilam"); if(kvIl.length) window.UYAP_KV.ocr("ilam", kvIl); else window.UYAP_KV.sifirla("ilam"); }
  ilamBorcluVekilleriCiz();
  try {
    const alListe = (taraf === "davaci" ? ilamDurum.davacilar : ilamDurum.davalilar) || [];
    const boListe = (taraf === "davaci" ? ilamDurum.davalilar : ilamDurum.davacilar) || [];
    const adNorm = (x) => String(x||"").toLocaleUpperCase("tr-TR").replace(/\s+/g," ").trim();
    const ilkAl = alListe.length ? alListe[0] : al;
    ekAlacaklilariAyarla(alListe.slice(1).filter(x => x && x.ad && adNorm(x.ad) !== adNorm(ilkAl && ilkAl.ad)));
    // v1.38.0: taraf seçimi değişince karşı tarafa geçen isimler borçlu listesinden çıkarılır
    borcluVeri = borcluDegerleriTopla();
    const oncekiSayi = borcluVeri.length;
    borcluVeri = borcluVeri.filter((x, i) => i === 0 || x.rol === "kefil" || !(x.ad && x.ad.deger && alListe.some(a => a && a.ad && adNorm(a.ad) === adNorm(x.ad.deger)) && !boListe.some(b => b && b.ad && adNorm(b.ad) === adNorm(x.ad.deger))));
    if (borcluVeri.length !== oncekiSayi) borclulariCiz();
    if (boListe.length > 1) {
      borcluVeri = borcluDegerleriTopla();
      const alan2 = (v) => { v = (v===null||v===undefined) ? "" : String(v).trim(); return {deger: v, durum: v ? "okundu" : "okunamadi", neden: v ? "" : "Kararda okunamadı; elle girin"}; };
      boListe.slice(1).forEach(b => {
        if (!b || !b.ad || borcluVeri.some(x => adNorm(x.ad && x.ad.deger) === adNorm(b.ad))) return;
        const kim = String(b.kimlik||"").replace(/\D/g, "");
        const tip = (b.tip === "kurum" || kim.length === 10 || kim.length === 16) ? "kurum" : "kisi";
        borcluVeri.push({rol:"borclu", tip:{deger:tip,durum:"okundu"}, ad:alan2(b.ad), kimlik:alan2(kim), adres:alan2(b.adres), il:alan2(b.il), ilce:alan2(b.ilce),
          mersis: tip==="kurum" ? alan2(b.mersis) : {deger:"",durum:"gerekmez"}, vergi_dairesi:{deger:"",durum: tip==="kurum" ? "okunamadi" : "gerekmez"}});
      });
      borclulariCiz();
    }
  } catch(e) { console.warn("çoklu taraf", e); }
  ilamKalemCiz();
  ilamYanBilgileriCiz();
  ilamHesaplaCanli();
}

function ilamBorcluVekilEkle(){
  ilamDurum.borclu_vekilleri.push({ad_soyad:"", baro_sicil:"", adres:""});
  ilamBorcluVekilleriCiz();
}
function ilamBorcluVekilSil(i){
  ilamDurum.borclu_vekilleri.splice(i, 1);
  ilamBorcluVekilleriCiz();
}
function ilamBorcluVekilleriCiz(){
  const box = $("#ilamBorcluVekilleri"); if(!box) return;
  setTimeout(() => tebligatCiz("ilam"), 0);
  if(!ilamDurum.borclu_vekilleri.length){
    box.innerHTML = '<div class="kucuk">Kararda karşı taraf vekili tespit edilmedi (veya borçlu asile tebligat çıkacak). Varsa "+ Borçlu Vekili Ekle" ile ekleyebilirsiniz.</div>';
    return;
  }
  box.innerHTML = ilamDurum.borclu_vekilleri.map((v, i) =>
    '<div style="display:grid;grid-template-columns:1.3fr 0.7fr 0.8fr 1.4fr 1fr auto;gap:6px;margin-bottom:6px;align-items:center">'
    + '<input placeholder="Av. Ad Soyad" value="'+esc(v.ad_soyad||"")+'" oninput="ilamDurum.borclu_vekilleri['+i+'].ad_soyad=this.value;tebligatCiz(\'ilam\')">'
    + '<input placeholder="Baro/Sicil No" value="'+esc(v.baro_sicil||"")+'" oninput="ilamDurum.borclu_vekilleri['+i+'].baro_sicil=this.value">'
    + '<input placeholder="TC / VKN (varsa)" maxlength="11" value="'+esc(v.tc||v.kimlik||"")+'" oninput="ilamDurum.borclu_vekilleri['+i+'].tc=this.value">'
    + (function(){ bvUetsAyir(v); return ""; })()
    + '<input placeholder="Adres" value="'+esc(v.adres || "")+'" oninput="ilamDurum.borclu_vekilleri['+i+'].adres=this.value">'
    + '<input placeholder="PTT UETS Adresi" title="PTT UETS Adresi" maxlength="25" value="'+esc(v.uets || "")+'" oninput="ilamDurum.borclu_vekilleri['+i+'].uets=this.value">'
    + '<button type="button" onclick="ilamBorcluVekilSil('+i+')" style="padding:4px 8px">✕</button>'
    + '</div>'
  ).join("");
}

const QWEN_VARSAYILAN_MODEL = "openrouter/free";
const QWEN_OLU_MODELLER = ["qwen/qwen3-235b-a22b:free", "qwen/qwen-2.5-72b-instruct:free", "qwen/qwen3-235b-a22b"];
function qwenModelGocur(q){
  q = q || {};
  const sag = String(q.saglayici || "").toLowerCase(), ep = String(q.endpoint || "");
  const dash = sag === "dashscope" || /dashscope/i.test(ep);
  const or = !dash && (sag === "openrouter" || /openrouter\.ai/i.test(ep) || (!sag && !ep));
  const m = String(q.model || "").trim();
  if(or && (!m || QWEN_OLU_MODELLER.includes(m))) q.model = QWEN_VARSAYILAN_MODEL;
  return q;
}
function qwenAyarOku(){
  let q = {};
  try{ q = JSON.parse(localStorage.getItem("uyap_web_qwen_v1") || "null") || {}; }catch(e){ q = {}; }
  const once = q.model;
  q = qwenModelGocur(q);
  if(once !== undefined && q.model !== once){ try{ localStorage.setItem("uyap_web_qwen_v1", JSON.stringify(q)); }catch(e){} }
  try{
    const ekHam = localStorage.getItem("uyap_qwen_ayar");
    if(ekHam){ const ek = JSON.parse(ekHam) || {}; const e0 = ek.model; const e1 = qwenModelGocur(ek); if(e0 !== undefined && e1.model !== e0) localStorage.setItem("uyap_qwen_ayar", JSON.stringify(e1)); }
  }catch(e){}
  return q;
}
function qwenAyarYukle(){
  const q = qwenAyarOku();
  if($("#qwenAktif")) $("#qwenAktif").checked = !!q.aktif;
  if($("#qwenSaglayici") && q.saglayici) $("#qwenSaglayici").value = q.saglayici;
  if($("#qwenEndpoint") && q.endpoint) $("#qwenEndpoint").value = q.endpoint;
  if($("#qwenModel") && q.model) $("#qwenModel").value = q.model;
  if($("#qwenApiKey") && q.api_key) $("#qwenApiKey").value = q.api_key;
}
function qwenSaglayiciSec(){
  const s = $("#qwenSaglayici").value;
  if(s === "openrouter"){ $("#qwenEndpoint").value = "https://openrouter.ai/api/v1/chat/completions"; $("#qwenModel").value = QWEN_VARSAYILAN_MODEL; }
  else if(s === "dashscope"){ $("#qwenEndpoint").value = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"; $("#qwenModel").value = "qwen-plus"; }
  qwenAyarKaydet();
}
function qwenAyarKaydet(){
  const obj = {
    aktif: !!($("#qwenAktif") && $("#qwenAktif").checked),
    saglayici: $("#qwenSaglayici") ? $("#qwenSaglayici").value : "openrouter",
    endpoint: $("#qwenEndpoint") ? $("#qwenEndpoint").value.trim() : "",
    model: $("#qwenModel") ? $("#qwenModel").value.trim() : "",
    api_key: $("#qwenApiKey") ? $("#qwenApiKey").value.trim() : "",
  };
  try{ localStorage.setItem("uyap_web_qwen_v1", JSON.stringify(obj)); }catch(e){}
  return obj;
}

function ilamYanBilgileriCiz(){
  const karsiTaraf = ilamDurum.taraf === "davaci" ? "davali" : "davaci";
  const karsilar = ilamDurum.tumKalemler.filter(k => k.taraf === karsiTaraf);
  const hazineler = ilamDurum.tumKalemler.filter(k => k.taraf === "hazine");
  const kk = $("#ilamKarsiKutu"), hk = $("#ilamHazineKutu");
  if(karsilar.length){
    kk.style.display = "block";
    kk.innerHTML = "<b>Karşı Taraf Lehine Hükmedilen Kalemler (Av. K. m. 164/son — Takibinizden Düşülmez):</b><br>" +
      karsilar.map(k => "• " + esc(k.ad) + ": <b>" + trSayi(k.tutar) + " " + esc(k.para_birimi||"TL") + "</b>").join("<br>") +
      "<div class='kucuk' style='margin-top:4px'>Karşı vekâlet ücreti avukata aittir, müvekkil alacağıyla resen takas/mahsup edilemez; karşı taraf isterse ayrı ilamlı takip açabilir.</div>";
  } else { kk.style.display = "none"; }
  if(hazineler.length){
    hk.style.display = "block";
    hk.innerHTML = "<b>Hazine Lehine Kalemler (XML'e Dahil Edilmez):</b><br>" +
      hazineler.map(k => "• " + esc(k.ad) + ": " + trSayi(k.tutar) + " TL").join("<br>");
  } else { hk.style.display = "none"; }
}


function ilamAciklamaOn(k){
  const kod = String((k && (k.tur_kodu || k.kod)) || "");
  return kod === "9472" || kod === "9227" || !!(k && k.v132_tazminat);
}
function ilamAciklamaDeger(k){
  if (!k) return "";
  if (k.aciklama) return k.aciklama;
  if (ilamAciklamaOn(k)) return "Mahkeme ilamı ile hükmedilen İİK m. 170/3 tazminatı";
  return "";
}
function ilamAciklamaAc(i){
  const k = ilamDurum.kalemler[i]; if (!k) return;
  if (!k.aciklama && ilamAciklamaOn(k)) k.aciklama = ilamAciklamaDeger(k);
  k._ackAcik = !k._ackAcik;
  ilamKalemCiz();
}
function ilamKalemEkle(yeni){
  ilamDurum.kalemler.push(Object.assign({taraf: ilamDurum.taraf, tur_kodu:"7172", ad:"Asıl Alacak", tutar:0, brut_mu:false, faiz_turu:"yasal", faiz_baslangic:$("#ilam_karar_tarihi").value||"", aciklama:""}, yeni||{}));
  ilamKalemCiz();
  ilamHesaplaCanli();
}

function ilamKalemSil(i){
  ilamDurum.kalemler.splice(i, 1);
  ilamKalemCiz();
  ilamHesaplaCanli();
}

function ilamKalemCiz(){
  const tb = $("#ilamKalemGovde"); if(!tb) return;
  if(!ilamDurum.kalemler.length){
    tb.innerHTML = '<tr><td colspan="9" style="text-align:center;color:#5d7186;padding:12px">Henüz kalem yok — yukarıdan karar PDF yükleyin veya "+ Alacak Kalemi Ekle" butonuna tıklayın.</td></tr>';
    return;
  }
  const hKalem = (ilamDurum.sonHesap && ilamDurum.sonHesap.kalemler) || [];
  ilamDurum.kalemler.forEach(k => { if (k && !k.aciklama && !k._ackElle && ilamAciklamaOn(k)) k.aciklama = ilamAciklamaDeger(k); });
  tb.innerHTML = ilamDurum.kalemler.map((k, i) => {
    const hk = hKalem[i] || {};
    const kodOpts = ILAM_KOD_SECENEK.map(x => '<option value="'+x[0]+'"'+(k.tur_kodu===x[0]?' selected':'')+'>'+esc(x[1])+'</option>').join("");
    const ftOpts = [["mevduat","En Yüksek Mevduat"],["yasal","Yasal Faiz"],["ticari_avans","Ticari Avans"],["yok","Faiz Yok"]].map(x => '<option value="'+x[0]+'"'+(k.faiz_turu===x[0]?' selected':'')+'>'+x[1]+'</option>').join("");
    return '<tr>'
      + '<td><input value="'+esc(k.ad)+'" oninput="ilamDurum.kalemler['+i+'].ad=this.value"></td>'
      + '<td><select onchange="ilamDurum.kalemler['+i+'].tur_kodu=this.value;ilamHesaplaCanli()">'+kodOpts+'</select></td>'
      + '<td><input inputmode="decimal" value="'+esc(k.tutar)+'" oninput="ilamDurum.kalemler['+i+'].tutar=sayiOku(this.value)||0;ilamHesaplaCanli()"></td>'
      + '<td><select data-ilam-para="'+i+'" onchange="ilamDurum.kalemler['+i+'].para_birimi=this.value;ilamKalemCiz();ilamHesaplaCanli()">'+["TL","EUR","USD","GBP","CHF"].map(pb=>'<option value="'+pb+'"'+((k.para_birimi||"TL")===pb?" selected":"")+'>'+pb+'</option>').join("")+'</select></td>'
      + '<td><button type="button" onclick="ilamAciklamaAc('+i+')" style="padding:3px 6px;font-size:11px">Açıklama</button></td>'
      + '<td style="text-align:center"><input type="checkbox" '+(k.brut_mu?'checked':'')+' onchange="ilamDurum.kalemler['+i+'].brut_mu=this.checked;ilamHesaplaCanli()" style="width:auto"></td>'
      + '<td><select onchange="ilamDurum.kalemler['+i+'].faiz_turu=this.value;ilamHesaplaCanli()">'+ftOpts+'</select></td>'
      + '<td><input value="'+esc(k.faiz_baslangic||"")+'" placeholder="GG/AA/YYYY" oninput="ilamDurum.kalemler['+i+'].faiz_baslangic=this.value;ilamHesaplaCanli()"></td>'
      + '<td style="text-align:right;font-weight:600" id="ilamFaiz_'+i+'">'+(hk.islemis_faiz!=null ? trSayi(hk.islemis_faiz)+" "+esc((k.para_birimi||"TL")) : "—")+'</td>'
      + '<td style="text-align:right;font-weight:700" id="ilamTop_'+i+'">'+(hk.toplam!=null ? trSayi(hk.toplam)+" "+esc((k.para_birimi||"TL")) : "—")+'</td>'
      + '<td style="text-align:center;white-space:nowrap"><button type="button" title="Bu kalemi dava/temerrüt tarihinden ve ıslah tarihinden işleyen iki ayrı satıra böl" onclick="ilamDavaIslahBol('+i+')" style="padding:3px 6px;font-size:11px">✂️ Dava/Islah Böl</button> <button type="button" onclick="ilamKalemSil('+i+')" style="padding:3px 8px">✕</button></td>'
      + '</tr>'
      + ((k._ackAcik || ilamAciklamaOn(k)) ? '<tr><td colspan="11"><textarea rows="2" style="width:98%" placeholder="Açıklama (XML açıklamasına yazılır)" oninput="ilamDurum.kalemler['+i+'].aciklama=this.value;ilamDurum.kalemler['+i+']._ackElle=true">'+esc(ilamAciklamaDeger(k))+'</textarea></td></tr>' : '');
  }).join("");
}

let _ilamHesapTimer = null;
function ilamHesaplaCanli(){
  clearTimeout(_ilamHesapTimer);
  _ilamHesapTimer = setTimeout(_ilamHesaplaIstek, 180);
}

async function _ilamHesaplaIstek(){
  const modEl = document.querySelector('input[name="ilamHesapMod"]:checked');
  const hesap_modu = modEl ? modEl.value : "brut";
  const body = {
    takip_tarihi: $("#ilam_takip_tarihi").value || $("#takip").value,
    hesap_modu,
    kalemler: ilamDurum.kalemler,
    ilam: {
      mahkeme: $("#ilam_mahkeme").value,
      dava_turu: $("#ilam_dava_turu").value,
      aciklama: ilamDurum.ozet_notlar,
      kesinlesme_serhi_var: ilamDurum.kesinlesme_serhi_var,
      kesinlesme_tarihi: $("#ilam_kesinlesme_tarihi").value,
      kesinlesme_gerektirir: ilamDurum.kesinlesme_gerektirir,
      kesinlesme_nedeni: ilamDurum.kesinlesme_nedeni,
    },
  };
  try{
    const r = await fetch("/api/ilam-hesapla", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
    const j = await r.json();
    if(!j.ok) return;
    ilamDurum.sonHesap = j.hesap;
    ilamDurum.sonKesinlesme = j.kesinlesme;
    if(j.mevduat_bilgi){
      $("#ilamMevduatRozet").textContent = "TCMB Mevduat (MT04): %" + trSayi(j.mevduat_bilgi.son_oran) + " (" + j.mevduat_bilgi.son_ay + ", " + (j.mevduat_bilgi.canli ? "Canlı" : "Yedek") + ")";
    }
    const kes = j.kesinlesme || {};
    const ku = $("#ilamKesinlesmeUyari");
    if(kes.uyari_goster){
      ku.style.display = "block";
      $("#ilamKesBaslik").textContent = kes.baslik;
      $("#ilamKesNeden").textContent = kes.neden;
      $("#ilamKesDayanak").textContent = "Dayanak: " + (kes.dayanak || "");
    } else { ku.style.display = "none"; }

    (j.hesap.kalemler || []).forEach((hk, i) => {
      const fEl = $("#ilamFaiz_"+i), tEl = $("#ilamTop_"+i);
      if(fEl) fEl.textContent = trSayi(hk.islemis_faiz) + " " + (hk.para_birimi||"TL");
      if(tEl) tEl.textContent = trSayi(hk.toplam) + " " + (hk.para_birimi||"TL");
    });
    const h = j.hesap;
    $("#ilamOzetKutu").innerHTML =
      '<div class="ilamOzetKart '+(h.hesap_modu==="brut"?'ana':'')+'"><div class="kucuk">GENEL TOPLAM (BRÜT)</div><div style="font-size:20px;font-weight:700">'+trSayi(h.genel_toplam_brut)+' TL</div><div class="kucuk">Anapara: '+trSayi(h.brut_anapara)+' + Faiz: '+trSayi(h.brut_faiz)+'</div></div>'
      + '<div class="ilamOzetKart '+(h.hesap_modu==="net"?'ana':'')+'"><div class="kucuk">TAHMİNİ GENEL TOPLAM (NET · 2026)</div><div style="font-size:20px;font-weight:700">'+trSayi(h.genel_toplam_net)+' TL</div><div class="kucuk">Net Anapara: '+trSayi(h.net_anapara)+' + Faiz: '+trSayi(h.net_faiz)+'</div></div>'
      + '<div class="ilamOzetKart"><div class="kucuk">SEÇİLİ MOD ('+(h.hesap_modu==="net"?"TAHMİNİ NET":"BRÜT")+')</div><div style="font-size:20px;font-weight:700">'+trSayi(h.secili_toplam)+' TL</div><div class="kucuk">Takip Tarihi: '+esc(h.takip_tarihi)+' · Peşin Harç: 0 TL (Harçlar K. m.29)</div></div>';
    if(window.UYAP_ILAM_PARA && UYAP_ILAM_PARA.varMi(h)){
      const b=UYAP_ILAM_PARA.metin(h,"brut"), n=UYAP_ILAM_PARA.metin(h,"net"), z=UYAP_ILAM_PARA.metin(h);
      $("#ilamOzetKutu").innerHTML =
        '<div class="ilamOzetKart"><div class="kucuk">GENEL TOPLAM (BRÜT)</div><div style="font-size:20px;font-weight:700">'+esc(b.toplam)+'</div><div class="kucuk">Anapara: '+esc(b.ana)+' · Faiz: '+esc(b.faiz)+'</div></div>'
        +'<div class="ilamOzetKart"><div class="kucuk">TAHMİNİ GENEL TOPLAM (NET · 2026)</div><div style="font-size:20px;font-weight:700">'+esc(n.toplam)+'</div><div class="kucuk">Net Anapara: '+esc(n.ana)+' · Faiz: '+esc(n.faiz)+'</div></div>'
        +'<div class="ilamOzetKart ana"><div class="kucuk">SEÇİLİ MOD ('+(h.hesap_modu==="net"?"TAHMİNİ NET":"BRÜT")+')</div><div style="font-size:20px;font-weight:700">'+esc(z.toplam)+'</div><div class="kucuk">Takip Tarihi: '+esc(h.takip_tarihi)+' · Peşin Harç: 0 TL (Harçlar K. m.29)</div></div>';
    }
  }catch(e){}
}

// ===== v1.15.0: Dava/Islah ayrımı yardımcıları =====
function ilamIslahTarihiDegisti(){
  const it = ($("#ilam_islah_tarihi")||{}).value || "";
  if(!/^\d{2}\/\d{2}\/\d{4}$/.test(it.trim())) return;
  let degisti = false;
  (ilamDurum.kalemler||[]).forEach(k => { if(/\(Islah Tarihinden\)/i.test(k.ad||"") && !String(k.faiz_baslangic||"").trim()){ k.faiz_baslangic = it.trim(); degisti = true; } });
  if(degisti) ilamKalemCiz();
  ilamHesaplaCanli();
}
function ilamDavaIslahBol(i){
  const k = ilamDurum.kalemler[i]; if(!k) return;
  const toplam = Number(k.tutar)||0;
  const davaT = (($("#ilam_dava_tarihi")||{}).value||"").trim();
  const islT = (($("#ilam_islah_tarihi")||{}).value||"").trim();
  const a = prompt("Dava / temerrüt tarihinden faiz işleyecek kısım (TL):\n(Kalem toplamı: " + trSayi(toplam) + " TL)", "");
  if(a === null) return;
  const aT = sayiOku(a)||0;
  if(aT <= 0 || aT >= toplam){ alert("Kısım tutarı 0 ile kalem toplamı arasında olmalı."); return; }
  const d1 = prompt("Dava / temerrüt tarihi (GG/AA/YYYY):", k.faiz_baslangic || davaT);
  if(d1 === null) return;
  const d2 = prompt("Islah tarihi (GG/AA/YYYY) — kararda yoksa boş bırakın:", islT);
  if(d2 === null) return;
  const temel = String(k.ad||"Alacak").replace(/\s*\((?:Dava|Islah|Temerrüt) Tarihinden\)\s*/ig, "").trim();
  const r1 = Object.assign({}, k, {ad: temel + " (Dava Tarihinden)", tutar: Math.round(aT*100)/100, faiz_baslangic: d1.trim(), faiz_donem_notu: "Dava tarihinden itibaren"});
  const r2 = Object.assign({}, k, {ad: temel + " (Islah Tarihinden)", tutar: Math.round((toplam-aT)*100)/100, faiz_baslangic: d2.trim(), faiz_donem_notu: "Islah tarihinden itibaren"});
  ilamDurum.kalemler.splice(i, 1, r1, r2);
  ilamDurum.sonHesap = null;
  ilamKalemCiz(); ilamHesaplaCanli();
}
function ilamOnizlemeSatirlari(){
  const h = ilamDurum.sonHesap;
  const kalemler = (ilamDurum.kalemler||[]);
  const takipT = ($("#ilam_takip_tarihi")||{}).value || ($("#takip")||{}).value || "";
  const ftAd = {mevduat:"En yüksek mevduat faizi", yasal:"Yasal faiz", ticari_avans:"Ticari avans faizi", yok:"Faiz yok"};
  const rows = [], sari = [];
  let ana = 0, faiz = 0;
  kalemler.forEach((k, i) => {
    if(k.secili === false) return;
    const hk = (h && h.kalemler && h.kalemler[i]) || null;
    const anapara = hk ? Number(hk.esas_tutar)||0 : (Number(k.tutar)||0);
    const isl = hk ? Number(hk.islemis_faiz)||0 : 0;
    const ft = k.faiz_turu || "yasal";
    const bas = String(k.faiz_baslangic||"").trim();
    let donem = "";
    if(/Islah/i.test(k.ad||"") || /ıslah|islah/i.test(k.faiz_donem_notu||"")) donem = "Islah tarihinden · ";
    else if(/Dava Tarihinden|Temerrüt Tarihinden/i.test(k.ad||"")) donem = "Dava/temerrüt tarihinden · ";
    let faizBilgi = donem + (ftAd[ft]||ft) + (hk && hk.son_oran ? " %" + trSayi(hk.son_oran) : "") + " · " + (bas || "—") + " → " + (takipT || "—");
    const pb=(k.para_birimi||"TL");
    let islTxt = trSayi(isl) + " " + pb;
    if(ft !== "yok" && !bas){ islTxt = "0,00 " + pb + " ⚠️ Faiz başlangıç tarihi eksik"; sari.push((k.ad||"Kalem") + ": Faiz başlangıç tarihi eksik — işlemiş faiz 0,00 " + pb + " hesaplandı."); }
    if(!hk){ islTxt = "Hesaplanıyor…"; }
    ana += anapara; faiz += isl;
    let onizlemeAd = k.ad||k.aciklama||"Kalem";
    if(h && h.hesap_modu === "net" && hk && hk.brut_net_turu){
      onizlemeAd = String(onizlemeAd).replace(/\(?\s*netten\s+hesaplanmıştır\s*\)?/gi, "").replace(/[ \t]{2,}/g, " ").trim();
      onizlemeAd = (onizlemeAd + " (netten hesaplanmıştır)").trim();
    }
    rows.push([onizlemeAd, trSayi(anapara)+" "+pb, faizBilgi, islTxt, trSayi(anapara + isl)+" "+pb]);
  });
  const gt = h ? Number(h.secili_toplam)||0 : ana + faiz;
  const toplam = "Genel Toplam: Anapara " + trSayi(h ? h.secili_anapara : ana) + " TL + İşlemiş Faiz " + trSayi(h ? h.secili_faiz : faiz) + " TL = <b>" + trSayi(gt) + " TL</b>";
  if(window.UYAP_ILAM_PARA && UYAP_ILAM_PARA.varMi(h)){const z=UYAP_ILAM_PARA.metin(h);return {rows,toplam:"Genel Toplam: Anapara "+z.ana+" + İşlemiş Faiz "+z.faiz+" = <b>"+z.toplam+"</b>",sari};}
  return {rows, toplam, sari};
}

async function ilamDosyaYukle(fileOrFiles){
  const liste = Array.isArray(fileOrFiles) ? fileOrFiles : (fileOrFiles ? [fileOrFiles] : []);
  if(!liste.length) return;
  $("#yukleniyor").style.display = "flex";
  $("#ilamOkumaDurum").textContent = "Mahkeme kararı okunuyor ("+liste.length+" dosya)…";
  try{
    const qAyar = qwenAyarKaydet();
    const hdrs = {"Content-Type": "application/json"};
    if(qAyar.aktif && qAyar.api_key){ hdrs["X-Qwen-Ayar"] = btoa(unescape(encodeURIComponent(JSON.stringify(qAyar)))); }
    const r = await fetch("/api/ilam-oku", {method:"POST", headers:hdrs, body: await dosyalarJsonGovde(liste)});
    const j = await r.json();
    if(!j.ok) throw new Error(j.hata || "Okunamadı");
    $("#ilam_mahkeme").value = j.mahkeme || "";
    $("#ilam_esas").value = j.esas_no || "";
    $("#ilam_karar").value = j.karar_no || "";
    $("#ilam_karar_tarihi").value = j.karar_tarihi || "";
    $("#ilam_dava_tarihi").value = j.dava_tarihi || "";
    if($("#ilam_islah_tarihi")) $("#ilam_islah_tarihi").value = j.islah_tarihi || "";
    ilamDurum.okunamayan = Array.isArray(j.okunamayan_alanlar) ? j.okunamayan_alanlar : [];
    $("#ilam_kesinlesme_tarihi").value = j.kesinlesme_tarihi || "";
    $("#ilam_kesinlesme_tarihi_uyari").value = j.kesinlesme_tarihi || "";
    $("#ilam_dava_turu").value = j.dava_turu || "";
    ilamDurum.davaci = j.davaci || {};
    ilamDurum.davali = j.davali || {};
    ilamDurum.davacilar = Array.isArray(j.davacilar) ? j.davacilar : [];
    ilamDurum.davalilar = Array.isArray(j.davalilar) ? j.davalilar : [];
    ilamDurum.davaci_vekilleri = j.davaci_vekilleri || [];
    ilamDurum.davali_vekilleri = j.davali_vekilleri || [];
    ilamDurum._ocrDavaciV = j.davaci_vekilleri || [];
    const tk = $("#ilamTeyitKutu");
    if(tk && j.capraz_teyit && j.capraz_teyit.durum && j.capraz_teyit.durum !== "kapali"){
      const ct = j.capraz_teyit;
      tk.style.display = "block";
      if(ct.durum === "mutabik"){
        tk.style.background = "#e6f4ec"; tk.style.border = "1px solid #1f7a4d"; tk.style.color = "#1f7a4d";
        tk.innerHTML = "<b>" + esc(ct.rozet) + "</b> (" + esc(ct.model||"Qwen") + ")";
      } else {
        tk.style.background = "#fff4d1"; tk.style.border = "1px solid #e0b040"; tk.style.color = "#7a5200";
        tk.innerHTML = "<b>" + esc(ct.rozet) + "</b>" + (ct.farklar && ct.farklar.length ? "<ul style='margin:6px 0 0 18px'>" + ct.farklar.map(x => "<li>" + esc(x) + "</li>").join("") + "</ul>" : "");
      }
    } else if(tk){ tk.style.display = "none"; }
    ilamDurum.tumKalemler = j.kalemler || [];
    if(j.itirazin_iptali_mi && Array.isArray(j.tum_kalemler)) ilamDurum.tumKalemler = j.tum_kalemler;
    ilamDurum.kesinlesme_serhi_var = !!j.kesinlesme_serhi_var;
    ilamDurum.kesinlesme_gerektirir = !!(j.kesinlesme && j.kesinlesme.gerektirir);
    ilamDurum.kesinlesme_nedeni = (j.kesinlesme && j.kesinlesme.neden) || "";
    ilamDurum.ozet_notlar = j.ozet_notlar || "";
    const davaciVar = ilamDurum.tumKalemler.some(k => k.taraf === "davaci");
    const davaliVar = ilamDurum.tumKalemler.some(k => k.taraf === "davali");
    const basTaraf = (j.itirazin_iptali_mi && ["davaci","davali"].includes(j.muvekkil_taraf)) ? j.muvekkil_taraf : ((!davaciVar && davaliVar) ? "davali" : "davaci");
    ilamTarafSec(basTaraf);
    if(window.UYAP_V129 && window.UYAP_V129.v132YeniIlam){
      if(j.itirazin_iptali_mi || (window.UYAP_V129.v132OncekiIlam && window.UYAP_V129.v132OncekiIlam())){
        window.UYAP_V129.v132YeniIlam(j);
        window.UYAP_V129.ilamTarafGoster(j);
      }
    }
    try { if(window.UYAP_V139) window.UYAP_V139.okumaTamam(liste, "", j); } catch(_e139) { console.warn("v139", _e139); }
    tebligatOcrIsaretle("ilam", tebligatBvListesi("ilam").length > 0);
    $("#ilamOkumaDurum").innerHTML = "<b>Karar okundu</b> (" + esc(j.okuma_kaynak || "") + "). " + esc(j.ozet_notlar || "Kalemleri kontrol edip XML üretebilirsiniz.")
      + ((j.okunamayan_alanlar||[]).length ? '<div style="margin-top:6px;padding:6px;background:#fff4d1;border:1px solid #e0b040;border-radius:6px;color:#7a5200">⚠️ ' + j.okunamayan_alanlar.map(esc).join("<br>⚠️ ") + '</div>' : "")
      + (!(j.davali && j.davali.ad) && !(j.davaci && j.davaci.ad) ? '<div style="margin-top:6px;color:#b42318">⚠️ Taraf bilgileri karardan okunamadı; Borçlu (Davalı) alanını elle girin.</div>' : "");
  }catch(e){
    $("#ilamOkumaDurum").innerHTML = '<span style="color:#b42318">Hata: ' + esc(e.message) + '</span>';
  }finally{
    $("#yukleniyor").style.display = "none";
  }
}

(function(){
  function kaydet132(){
    if(window.UYAP_V129 && window.UYAP_V129.v132Kaydet){
      window.UYAP_V129.v132Kaydet({
        tazminatYaz:function(k){
          var temiz=function(l){return (l||[]).filter(function(x){return !x.v132_tazminat;});};
          ilamDurum.tumKalemler=temiz(ilamDurum.tumKalemler);
          ilamDurum.tumKalemler.unshift(Object.assign({},k));
          ilamDurum.kalemler=temiz(ilamDurum.kalemler);
          if(k.taraf===ilamDurum.taraf)ilamDurum.kalemler.unshift(Object.assign({},k));
          ilamKalemCiz();ilamYanBilgileriCiz();ilamHesaplaCanli();
        }
      });
    }
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",kaydet132);else kaydet132();
  window.addEventListener("load",kaydet132);
})();

async function ilamXmlOlustur(){
  if(ilamDurum.sonKesinlesme && ilamDurum.sonKesinlesme.uyari_goster && !$("#ilamKesinlesmeOnay").checked){
    alert("⚠️ BU İLAM KESİNLEŞMELİ — Kesinleşmeden icraya konulamaz!\n\nDevam etmek için Kesinleşme Tarihi girin veya uyarı kutusundaki sorumluluk onayını işaretleyin.");
    $("#ilamKesinlesmeUyari").scrollIntoView({behavior:"smooth", block:"center"});
    return;
  }
  const modEl = document.querySelector('input[name="ilamHesapMod"]:checked');
  const payload = {
    vekil_secim: vekilSecim(),
    vekil_diger: {adsoyad:$("#dv_adsoyad").value, tc:$("#dv_tc").value, buro:$("#dv_buro").value, adres:$("#dv_adres").value, il:$("#dv_il").value, ilce:$("#dv_ilce").value},
    takip_tarihi: $("#ilam_takip_tarihi").value || $("#takip").value,
    hesap_modu: modEl ? modEl.value : "brut",
    kesinlesme_onay: $("#ilamKesinlesmeOnay").checked,
    ilam: {
      mahkeme: $("#ilam_mahkeme").value,
      esas_no: $("#ilam_esas").value,
      karar_no: $("#ilam_karar").value,
      karar_tarihi: $("#ilam_karar_tarihi").value,
      dava_tarihi: $("#ilam_dava_tarihi").value,
      kesinlesme_tarihi: $("#ilam_kesinlesme_tarihi").value,
      dava_turu: $("#ilam_dava_turu").value,
      aciklama: ilamDurum.ozet_notlar,
      kesinlesme_serhi_var: ilamDurum.kesinlesme_serhi_var,
      kesinlesme_gerektirir: ilamDurum.kesinlesme_gerektirir,
      kesinlesme_nedeni: ilamDurum.kesinlesme_nedeni,
    },
    alacakli: tarafTopla("alacakli"), alacaklilar: alacaklilarTopla(),
    borclular: borcluVeri.map((_, i) => tarafTopla("borclu"+i)),
    borclu_vekilleri: tebligatBvGonder("ilam"),
    tebligat_muhatabi: tebligatMuhatabi("ilam"),
    kalemler: ilamDurum.kalemler,
  };
  try{
    const r = await fetch("/api/ilam-xml", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
    const j = await r.json();
    if(!j.ok){ $("#sonuc").innerHTML = '<div class="uyari-kutu kirmizi" style="margin-top:12px;padding:12px;background:#fdecea;border:1px solid #b42318;border-radius:8px;color:#b42318"><b>Hata:</b> '+esc(j.hata)+'</div>'; return; }
    const blob = new Blob([j.xml], {type:"application/xml;charset=utf-8"});
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = j.dosya_adi; a.click();
    $("#sonuc").innerHTML = '<div style="margin-top:12px;padding:12px;background:#e6f4ec;border:1px solid #1f7a4d;border-radius:8px;color:#1f7a4d"><b>İlamlı İcra XML oluşturuldu:</b> '+esc(j.dosya_adi)+' · Toplam: <b>'+((window.UYAP_ILAM_PARA && UYAP_ILAM_PARA.varMi(j.hesap))?esc(UYAP_ILAM_PARA.metin(j.hesap).toplam):trSayi(j.hesap.secili_toplam)+' TL')+'</b> ('+esc(j.yol)+')</div>';
    if(window.TTOnizleme) TTOnizleme.goster(j.xml, "ilam", "#sonuc");
  }catch(e){
    alert("XML oluşturulamadı: " + e.message);
  }
}

// ==================== EK TAKİPLER (KİRA / NAFAKA / GENEL) + GLOBAL ÖNİZLEME ====================
const ekDurum = {
  kiraMod: "ornek13",
  kiraKalemler: [{donem: "Ekim 2026 Kira Bedeli", tutar: "", faiz_turu: "yasal", faiz_baslangic: "", secili: true}],
  kiraBorcluVekilleri: [],
  kiraSonHesap: null,
  nafakaYol: "ilam",
  nafakaKalemler: [],
  nafakaBorcluVekilleri: [],
  nafakaSonHesap: null,
  genelKalemler: [{aciklama: "Asıl Alacak", tutar: "", faiz_turu: "yasal", faiz_baslangic: "", secili: true}],
  genelBorcluVekilleri: [],
  genelSonHesap: null,
};

// v1.18.0: ek takip alanlarındaki "Okunamadı" rozetinin yanına ✓ Doğrudur onay düğmesi
function ekRozetDogrudurEkle(kap){
  if(!kap) return;
  const lbl = kap.querySelector("label"); const rz = lbl && lbl.querySelector(".okunamadi-rozet");
  if(!rz) return;
  const inp = kap.querySelector("input,select,textarea");
  const dolu = !!(inp && String(inp.value||"").trim());
  if(dolu) rz.textContent = "⚠️ Tereddütlü — kontrol edin";
  if(dolu && !lbl.querySelector(".onayla")){ const b = document.createElement("button"); b.type="button"; b.className="onayla"; b.textContent="✓ Doğrudur"; b.title="Değer doğruysa onaylayın; yanlışsa alanı doğrudan düzeltin"; b.onclick=function(){ onayla(b); }; lbl.appendChild(b); }
}
document.addEventListener("input", function(ev){ const kap = ev.target && ev.target.closest ? ev.target.closest(".alan-okunamadi") : null; if(kap) ekRozetDogrudurEkle(kap); });

function ekOkunamadiIsaretle(alanMap, okunamayanlar, sorular, kutuId){
  Object.values(alanMap).forEach(elId => {
    const el = document.getElementById(elId);
    if(el){
      el.classList.remove("alan-okunamadi");
      const old = el.querySelector(".okunamadi-rozet");
      if(old) old.remove();
    }
  });
  const okList = Array.isArray(okunamayanlar) ? okunamayanlar : [];
  okList.forEach(item => {
    const k = typeof item === "string" ? item : (item.alan || "");
    const elId = alanMap[k];
    if(elId){
      const el = document.getElementById(elId);
      if(el){
        el.classList.add("alan-okunamadi");
        const lbl = el.querySelector("label");
        if(lbl && !lbl.querySelector(".okunamadi-rozet")){
          const sp = document.createElement("span");
          sp.className = "okunamadi-rozet";
          sp.textContent = "⚠️ Okunamadı — elle doldurun";
          lbl.appendChild(sp);
        }
        el.classList.remove("alan-onaylandi");
        const eskiBtn = lbl && lbl.querySelector(".onayla"); if(eskiBtn) eskiBtn.remove();
        ekRozetDogrudurEkle(el);
      }
    }
  });
  const kutu = document.getElementById(kutuId);
  if(!kutu) return;
  const sList = (Array.isArray(sorular) ? sorular : []).filter(Boolean);
  if(!okList.length && !sList.length){ kutu.style.display = "none"; return; }
  let html = "<h4>❓ Okunamayan / Tereddütlü Alanlar — Lütfen Kontrol Edip Elle Doldurun</h4>";
  if(okList.length){
    html += "<ul style='margin:4px 0 6px 18px'>" + okList.map(x => "<li><b>"+esc(typeof x==="string"?x:(x.etiket||x.alan||"Alan"))+"</b>: "+esc(typeof x==="string"?"Okunamadı":(x.neden||"Okunamadı — elle doldurun"))+"</li>").join("") + "</ul>";
  }
  if(sList.length){
    html += "<div><b>Sorular:</b><ul style='margin:4px 0 0 18px'>" + sList.map(q => "<li>"+esc(q)+"</li>").join("") + "</ul></div>";
  }
  kutu.innerHTML = html;
  kutu.style.display = "block";
}

function ekUyariCiz(kutuId, uy){
  const el = document.getElementById(kutuId);
  if(!el || !uy) return;
  let html = "";
  (uy.kirmizi || []).forEach(m => { html += '<div class="ekUyariKirmizi"><b>🚨 KIRMIZI UYARI:</b> '+esc(m)+'</div>'; });
  (uy.sari || []).forEach(m => { html += '<div class="ekUyariSari"><b>⚠️ Dikkat:</b> '+esc(m)+'</div>'; });
  (uy.bilgi || []).forEach(m => { html += '<div class="ekUyariBilgi">ℹ️ '+esc(m)+'</div>'; });
  el.innerHTML = html;
}

function ekQwenHeader(){
  try{
    const qa = JSON.parse(localStorage.getItem("uyap_qwen_ayar") || "{}");
    if(qa && qa.aktif && qa.api_key) return btoa(unescape(encodeURIComponent(JSON.stringify(qa))));
  }catch(e){}
  return "";
}

function ekBorcluVekilEkle(tur){
  const lst = tur==="kira" ? ekDurum.kiraBorcluVekilleri : (tur==="nafaka" ? ekDurum.nafakaBorcluVekilleri : (tur==="rehin" ? ekDurum.rehinBorcluVekilleri : ekDurum.genelBorcluVekilleri));
  lst.push({ad_soyad:"", baro_sicil:"", adres:""});
  ekBorcluVekilCiz(tur);
}
function ekBorcluVekilCiz(tur){
  setTimeout(() => tebligatCiz(tur), 0);
  const lst = tur==="kira" ? ekDurum.kiraBorcluVekilleri : (tur==="nafaka" ? ekDurum.nafakaBorcluVekilleri : (tur==="rehin" ? ekDurum.rehinBorcluVekilleri : ekDurum.genelBorcluVekilleri));
  const el = document.getElementById(tur==="kira" ? "kiraBorcluVekilleri" : (tur==="nafaka" ? "nafakaBorcluVekilleri" : (tur==="rehin" ? "rehinBorcluVekilleri" : "genelBorcluVekilleri")));
  if(!el) return;
  if(!lst.length){ el.innerHTML = '<div class="kucuk">Borçlu vekili yok (varsa + Borçlu Vekili Ekle ile ekleyebilirsiniz).</div>'; return; }
  el.innerHTML = lst.map((v,i) => '<div style="display:flex;gap:6px;margin-bottom:6px;flex-wrap:wrap">'
    + '<input placeholder="Av. Ad Soyad" value="'+esc(v.ad_soyad||"")+'" oninput="ekDurum.'+tur+'BorcluVekilleri['+i+'].ad_soyad=this.value;tebligatCiz(\''+tur+'\')" style="flex:1;min-width:150px">'
    + '<input placeholder="Baro Sicil" value="'+esc(v.baro_sicil||"")+'" oninput="ekDurum.'+tur+'BorcluVekilleri['+i+'].baro_sicil=this.value" style="width:110px">'
    + '<input placeholder="TC / VKN (varsa)" maxlength="11" value="'+esc(v.tc||v.kimlik||"")+'" oninput="ekDurum.'+tur+'BorcluVekilleri['+i+'].tc=this.value" style="width:130px">'
    + (function(){ bvUetsAyir(v); return ""; })()
    + '<input placeholder="Adres" value="'+esc(v.adres||"")+'" oninput="ekDurum.'+tur+'BorcluVekilleri['+i+'].adres=this.value" style="flex:1;min-width:160px">'
    + '<input placeholder="PTT UETS Adresi" title="PTT UETS Adresi" maxlength="25" value="'+esc(v.uets||"")+'" oninput="ekDurum.'+tur+'BorcluVekilleri['+i+'].uets=this.value" style="width:190px">'
    + '<button type="button" onclick="ekDurum.'+tur+'BorcluVekilleri.splice('+i+',1);ekBorcluVekilCiz(\''+tur+'\')">✕</button></div>').join("");
}

// --- KİRA ---
function kiraModSec(mod){
  ekDurum.kiraMod = mod;
  ["13","7","14"].forEach(k => { const b = $("#kiraMod"+k); if(b) b.classList.toggle("aktif", mod==="ornek"+k); });
  const o14 = mod === "ornek14";
  document.querySelectorAll(".kira14Alan").forEach(e => e.style.display = o14 ? "" : "none");
  if($("#kiraSozlesmeEkleKutu")) $("#kiraSozlesmeEkleKutu").style.display = o14 ? "block" : "none";
  if($("#kiraKalemBolum")) $("#kiraKalemBolum").style.display = o14 ? "none" : "block";
  kiraHesaplaCanli();
}
function kiraKalemEkle(){
  ekDurum.kiraKalemler.push({donem: "Kira Bedeli " + (ekDurum.kiraKalemler.length+1), tutar: $("#kira_aylik").value || "", faiz_turu: "yasal", faiz_baslangic: "", secili: true});
  kiraKalemCiz(); kiraHesaplaCanli();
}
function kiraKalemCiz(){
  const tb = $("#kiraKalemGovde"); if(!tb) return;
  tb.innerHTML = ekDurum.kiraKalemler.map((k,i) => '<tr>'
    + '<td><input type="checkbox" '+(k.secili!==false?"checked":"")+' onchange="ekDurum.kiraKalemler['+i+'].secili=this.checked;kiraHesaplaCanli()"></td>'
    + '<td><input value="'+esc(k.donem||"")+'" oninput="ekDurum.kiraKalemler['+i+'].donem=this.value" style="width:100%"></td>'
    + '<td><input value="'+esc(k.tutar||"")+'" oninput="ekDurum.kiraKalemler['+i+'].tutar=this.value;kiraHesaplaCanli()" style="width:95px"></td>'
    + '<td><input value="'+esc(k.faiz_baslangic||"")+'" placeholder="GG/AA/YYYY" oninput="ekDurum.kiraKalemler['+i+'].faiz_baslangic=this.value;kiraHesaplaCanli()" style="width:105px"></td>'
    + '<td id="kiraFaiz_'+i+'">—</td>'
    + '<td><button type="button" onclick="ekDurum.kiraKalemler.splice('+i+',1);kiraKalemCiz();kiraHesaplaCanli()">✕</button></td></tr>').join("");
  ekBorcluVekilCiz("kira");
}
function kiraPayloadTopla(){
  const sozEkleEl = document.querySelector('input[name="kiraSozEkle"]:checked');
  return {
    vekil_secim: vekilSecim(),
    vekil_diger: {adsoyad:$("#dv_adsoyad").value, tc:$("#dv_tc").value, buro:$("#dv_buro").value, adres:$("#dv_adres").value, il:$("#dv_il").value, ilce:$("#dv_ilce").value},
    takip_tarihi: $("#kira_takip_tarihi").value || $("#takip").value,
    kira: {
      mod: ekDurum.kiraMod,
      kira_turu: $("#kira_turu").value,
      sozlesme_sekli: $("#kira_sozlesme_sekli").value,
      kira_baslangic: $("#kira_baslangic").value,
      kira_bitis: $("#kira_bitis").value,
      aylik_kira: $("#kira_aylik").value,
      taahhut_tarihi: $("#kira_taahhut_tarihi").value,
      tahliye_tarihi: $("#kira_tahliye_tarihi").value,
      tasinmaz_adresi: $("#kira_tasinmaz_adresi").value,
      kefil_var: $("#kira_kefil_var").checked,
      isyeri_stopaj: $("#kira_isyeri_stopaj").checked,
      kira_sozlesmesi_ekle: sozEkleEl ? sozEkleEl.value === "evet" : true,
    },
    kalemler: ekDurum.kiraKalemler,
    alacakli: tarafTopla("alacakli"), alacaklilar: alacaklilarTopla(),
    borclular: borcluVeri.map((_,i) => tarafTopla("borclu"+i)),
    borclu_vekilleri: tebligatBvGonder("kira"),
    tebligat_muhatabi: tebligatMuhatabi("kira"),
  };
}
async function kiraHesaplaCanli(){
  try{
    const r = await fetch("/api/kira-hesapla", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(kiraPayloadTopla())});
    const j = await r.json();
    if(!j.ok) return;
    ekDurum.kiraSonHesap = j.hesap;
    ekUyariCiz("kiraUyariAlani", j.hesap.uyarilar);
    (j.hesap.kalemler || []).forEach((k,i) => { const c = $("#kiraFaiz_"+i); if(c) c.textContent = trSayi(k.islemis_faiz) + " TL"; });
    if($("#kiraOzetSatir")) $("#kiraOzetSatir").innerHTML = "Asıl Alacak: " + trSayi(j.hesap.toplam_anapara) + " TL · İşlemiş Faiz: " + trSayi(j.hesap.toplam_faiz) + " TL · <b>Genel Toplam: " + trSayi(j.hesap.genel_toplam) + " TL</b>";
  }catch(e){}
}
async function kiraDosyaYukle(fileOrFiles){
  const liste = Array.isArray(fileOrFiles) ? fileOrFiles : (fileOrFiles ? [fileOrFiles] : []);
  if(!liste.length) return;
  $("#yukleniyor").style.display = "flex";
  try{
    const headers = {"Content-Type": "application/json"};
    const qh = ekQwenHeader(); if(qh) headers["X-Qwen-Ayar"] = qh;
    const r = await fetch("/api/kira-oku", {method:"POST", headers, body: await dosyalarJsonGovde(liste)});
    const j = await r.json();
    if(!j.ok) throw new Error(j.hata || "Okunamadı");
    const v = j.veri || {};
    if(v.onerilen_mod) kiraModSec(v.onerilen_mod);
    if(v.kira_turu) $("#kira_turu").value = v.kira_turu;
    if(v.sozlesme_sekli) $("#kira_sozlesme_sekli").value = v.sozlesme_sekli;
    if(v.kira_baslangic) $("#kira_baslangic").value = v.kira_baslangic;
    if(v.kira_bitis) $("#kira_bitis").value = v.kira_bitis;
    if(v.aylik_kira) $("#kira_aylik").value = v.aylik_kira;
    if(v.taahhut_tarihi) $("#kira_taahhut_tarihi").value = v.taahhut_tarihi;
    if(v.tahliye_tarihi) $("#kira_tahliye_tarihi").value = v.tahliye_tarihi;
    if(v.tasinmaz_adresi) $("#kira_tasinmaz_adresi").value = v.tasinmaz_adresi;
    if(Array.isArray(v.odenmeyen_aylar) && v.odenmeyen_aylar.length){
      ekDurum.kiraKalemler = v.odenmeyen_aylar.map(x => ({donem:x.donem||"Kira", tutar:x.tutar||"", faiz_turu:"yasal", faiz_baslangic:x.faiz_baslangic||"", secili:true}));
      kiraKalemCiz();
    }
    if(Array.isArray(v.borclu_vekilleri) && v.borclu_vekilleri.length){ ekDurum.kiraBorcluVekilleri = v.borclu_vekilleri; ekBorcluVekilCiz("kira"); } tebligatOcrIsaretle("kira", true);
    $("#kiraOkumaDurum").textContent = "Okundu (" + (j.kaynak||"") + "): " + (v.ozet || v.belge_turu || "");
    const qt = j.qwen_teyit || {};
    if(qt.aktif){ $("#kiraTeyitKutu").style.display="block"; $("#kiraTeyitKutu").style.background = qt.uyumlu ? "#e6f4ec" : "#fff8e6"; $("#kiraTeyitKutu").innerHTML = "<b>Qwen Çapraz Teyit:</b> " + esc(qt.ozet||"") + (qt.farklar && qt.farklar.length ? "<br>"+qt.farklar.map(esc).join("<br>") : ""); }
    ekOkunamadiIsaretle({kira_baslangic:"f_kira_baslangic", kira_bitis:"f_kira_bitis", aylik_kira:"f_aylik_kira", taahhut_tarihi:"f_taahhut_tarihi", tahliye_tarihi:"f_tahliye_tarihi", tasinmaz_adresi:"f_tasinmaz_adresi"}, v.okunamayan_alanlar, (v.tereddut_sorulari||[]).concat(v.eksik_sorular||[]), "kiraEksikKutu");
    kiraHesaplaCanli();
  }catch(e){ alert("Belge okuma hatası: " + e.message); }
  finally{ $("#yukleniyor").style.display = "none"; }
}

// --- NAFAKA & ÇOCUK TESLİMİ ---
function nafakaYolSec(yol){
  ekDurum.nafakaYol = yol;
  $("#nafModIlam").classList.toggle("aktif", yol==="ilam");
  $("#nafModAra").classList.toggle("aktif", yol==="ara_karar");
  $("#nafModCocuk").classList.toggle("aktif", yol==="cocuk_teslimi");
  $("#cocukTeslimiBolum").style.display = yol==="cocuk_teslimi" ? "block" : "none";
  $("#nafakaTakipBolum").style.display = yol==="cocuk_teslimi" ? "none" : "block";
  if($("#ekXmlBtn")) $("#ekXmlBtn").style.display = yol==="cocuk_teslimi" ? "none" : "";
  if(yol==="ara_karar") $("#naf_turu").value = "tedbir";
  if(yol!=="cocuk_teslimi") nafakaHesaplaCanli();
}
function nafakaKalemEkle(){
  ekDurum.nafakaKalemler.push({aciklama: "Birikmiş Nafaka", tutar: $("#naf_aylik").value || "", faiz_turu: "yasal", faiz_baslangic: "", secili: true});
  nafakaKalemCiz(); nafakaHesaplaCanli();
}
function nafakaKalemCiz(){
  const tb = $("#nafakaKalemGovde"); if(!tb) return;
  tb.innerHTML = ekDurum.nafakaKalemler.map((k,i) => '<tr>'
    + '<td><input type="checkbox" '+(k.secili!==false?"checked":"")+' onchange="ekDurum.nafakaKalemler['+i+'].secili=this.checked;nafakaHesaplaCanli()"></td>'
    + '<td><input value="'+esc(k.aciklama||"")+'" oninput="ekDurum.nafakaKalemler['+i+'].aciklama=this.value" style="width:100%"></td>'
    + '<td><input value="'+esc(k.tutar||"")+'" oninput="ekDurum.nafakaKalemler['+i+'].tutar=this.value;nafakaHesaplaCanli()" style="width:95px"></td>'
    + '<td><input value="'+esc(k.faiz_baslangic||"")+'" placeholder="GG/AA/YYYY" oninput="ekDurum.nafakaKalemler['+i+'].faiz_baslangic=this.value;nafakaHesaplaCanli()" style="width:105px"></td>'
    + '<td id="nafFaiz_'+i+'">—</td>'
    + '<td><button type="button" onclick="ekDurum.nafakaKalemler.splice('+i+',1);nafakaKalemCiz();nafakaHesaplaCanli()">✕</button></td></tr>').join("");
  ekBorcluVekilCiz("nafaka");
}
function nafakaPayloadTopla(){
  return {
    vekil_secim: vekilSecim(),
    vekil_diger: {adsoyad:$("#dv_adsoyad").value, tc:$("#dv_tc").value, buro:$("#dv_buro").value, adres:$("#dv_adres").value, il:$("#dv_il").value, ilce:$("#dv_ilce").value},
    takip_tarihi: $("#naf_takip_tarihi").value || $("#takip").value,
    nafaka: {
      yol: ekDurum.nafakaYol,
      nafaka_turu: $("#naf_turu").value,
      mahkeme: $("#naf_mahkeme").value,
      esas_no: $("#naf_esas").value,
      karar_no: $("#naf_karar").value,
      karar_tarihi: $("#naf_karar_tarihi").value,
      kesinlesme_tarihi: $("#naf_kesinlesme").value,
      aylik_nafaka: $("#naf_aylik").value,
      baslangic_tarihi: $("#naf_baslangic").value,
      artis_orani: $("#naf_artis").value,
      isleyecek_talep: $("#naf_isleyecek").checked,
    },
    kalemler: ekDurum.nafakaKalemler,
    alacakli: tarafTopla("alacakli"), alacaklilar: alacaklilarTopla(),
    borclular: borcluVeri.map((_,i) => tarafTopla("borclu"+i)),
    borclu_vekilleri: tebligatBvGonder("nafaka"),
    tebligat_muhatabi: tebligatMuhatabi("nafaka"),
  };
}
async function nafakaHesaplaCanli(){
  if(ekDurum.nafakaYol === "cocuk_teslimi") return;
  try{
    const r = await fetch("/api/nafaka-hesapla", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(nafakaPayloadTopla())});
    const j = await r.json();
    if(!j.ok) return;
    ekDurum.nafakaSonHesap = j.hesap;
    ekUyariCiz("nafakaUyariAlani", j.hesap.uyarilar);
    (j.hesap.kalemler || []).forEach((k,i) => { const c = $("#nafFaiz_"+i); if(c) c.textContent = trSayi(k.islemis_faiz) + " TL"; });
    if($("#nafakaOzetSatir")) $("#nafakaOzetSatir").innerHTML = "Birikmiş Nafaka: " + trSayi(j.hesap.toplam_anapara) + " TL · İşlemiş Faiz: " + trSayi(j.hesap.toplam_faiz) + " TL · <b>Genel Toplam: " + trSayi(j.hesap.genel_toplam) + " TL</b>" + (j.hesap.isleyecek_talep && j.hesap.aylik_nafaka > 0 ? " (+ İşleyecek Aylık "+trSayi(j.hesap.aylik_nafaka)+" TL)" : "");
  }catch(e){}
}
async function nafakaDosyaYukle(fileOrFiles){
  const liste = Array.isArray(fileOrFiles) ? fileOrFiles : (fileOrFiles ? [fileOrFiles] : []);
  if(!liste.length) return;
  $("#yukleniyor").style.display = "flex";
  try{
    const headers = {"Content-Type": "application/json"};
    const qh = ekQwenHeader(); if(qh) headers["X-Qwen-Ayar"] = qh;
    const r = await fetch("/api/nafaka-oku", {method:"POST", headers, body: await dosyalarJsonGovde(liste)});
    const j = await r.json();
    if(!j.ok) throw new Error(j.hata || "Okunamadı");
    const v = j.veri || {};
    if(v.onerilen_yol) nafakaYolSec(v.onerilen_yol);
    if(v.nafaka_turu) $("#naf_turu").value = v.nafaka_turu;
    if(v.mahkeme){ $("#naf_mahkeme").value = v.mahkeme; $("#adm_mahkeme").value = v.mahkeme; }
    if(v.esas_no){ $("#naf_esas").value = v.esas_no; $("#adm_esas").value = v.esas_no; }
    if(v.karar_no){ $("#naf_karar").value = v.karar_no; $("#adm_karar").value = v.karar_no; }
    if(v.karar_tarihi){ $("#naf_karar_tarihi").value = v.karar_tarihi; $("#adm_karar_tarihi").value = v.karar_tarihi; }
    if(v.kesinlesme_tarihi) $("#naf_kesinlesme").value = v.kesinlesme_tarihi;
    if(v.aylik_nafaka) $("#naf_aylik").value = v.aylik_nafaka;
    if(v.baslangic_tarihi) $("#naf_baslangic").value = v.baslangic_tarihi;
    if(v.artis_orani) $("#naf_artis").value = v.artis_orani;
    if(v.cocuklar) $("#adm_cocuklar").value = v.cocuklar;
    if(v.kisisel_iliski_duzenlemesi) $("#adm_duzenleme").value = v.kisisel_iliski_duzenlemesi;
    if(Array.isArray(v.borclu_vekilleri) && v.borclu_vekilleri.length){ ekDurum.nafakaBorcluVekilleri = v.borclu_vekilleri; ekBorcluVekilCiz("nafaka"); } tebligatOcrIsaretle("nafaka", true);
    $("#nafakaOkumaDurum").textContent = "Okundu (" + (j.kaynak||"") + "): Önerilen yol → " + (v.onerilen_yol || "ilam");
    const qt = j.qwen_teyit || {};
    if(qt.aktif){ $("#nafakaTeyitKutu").style.display="block"; $("#nafakaTeyitKutu").style.background = qt.uyumlu ? "#e6f4ec" : "#fff8e6"; $("#nafakaTeyitKutu").innerHTML = "<b>Qwen Çapraz Teyit:</b> " + esc(qt.ozet||"") + (qt.farklar && qt.farklar.length ? "<br>"+qt.farklar.map(esc).join("<br>") : ""); }
    ekOkunamadiIsaretle({mahkeme:"f_naf_mahkeme", esas_no:"f_naf_esas", karar_no:"f_naf_karar", karar_tarihi:"f_naf_karar_tarihi", aylik_nafaka:"f_naf_aylik", baslangic_tarihi:"f_naf_baslangic"}, v.okunamayan_alanlar, (v.tereddut_sorulari||[]).concat(v.tereddutler||[]).concat(v.eksik_sorular||[]), "nafakaEksikKutu");
    nafakaHesaplaCanli();
  }catch(e){ alert("Belge okuma hatası: " + e.message); }
  finally{ $("#yukleniyor").style.display = "none"; }
}
async function admOzetOlustur(){
  const r = await fetch("/api/adm-ozet", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({
    adliye: $("#adm_adliye").value, mahkeme: $("#adm_mahkeme").value, esas_no: $("#adm_esas").value,
    karar_no: $("#adm_karar").value, karar_tarihi: $("#adm_karar_tarihi").value, talep_eden: $("#adm_talep_eden").value,
    karsi_taraf: $("#adm_karsi_taraf").value, cocuklar: $("#adm_cocuklar").value, kisisel_iliski_duzenlemesi: $("#adm_duzenleme").value
  })});
  const j = await r.json();
  if(j.ok){ const el = $("#admOzetCikti"); el.textContent = j.adm_ozet; el.style.display = "block"; }
}
function admOzetKopyala(){ const t = $("#admOzetCikti").textContent; if(t && navigator.clipboard) navigator.clipboard.writeText(t).then(()=>alert("ADM özeti kopyalandı.")); }
function admOzetYazdir(){ const t = $("#admOzetCikti").textContent; if(!t) return; const w = window.open("","_blank"); w.document.write("<pre style='font-family:sans-serif;white-space:pre-wrap;padding:20px'>"+esc(t)+"</pre>"); w.print(); }

// --- GENEL HACİZ (ÖRNEK 7) ---
function genelKalemEkle(){
  ekDurum.genelKalemler.push({aciklama: "Alacak Kalemi " + (ekDurum.genelKalemler.length+1), tutar: "", faiz_turu: "yasal", faiz_baslangic: "", secili: true});
  genelKalemCiz(); genelHesaplaCanli();
}
function genelKalemCiz(){
  const tb = $("#genelKalemGovde"); if(!tb) return;
  tb.innerHTML = ekDurum.genelKalemler.map((k,i) => '<tr>'
    + '<td><input type="checkbox" '+(k.secili!==false?"checked":"")+' onchange="ekDurum.genelKalemler['+i+'].secili=this.checked;genelHesaplaCanli()"></td>'
    + '<td><input value="'+esc(k.aciklama||"")+'" oninput="ekDurum.genelKalemler['+i+'].aciklama=this.value" style="width:100%"></td>'
    + '<td><input value="'+esc(k.tutar||"")+'" oninput="ekDurum.genelKalemler['+i+'].tutar=this.value;genelHesaplaCanli()" style="width:95px"></td>'
    + '<td><select onchange="ekDurum.genelKalemler['+i+'].para_birimi=this.value;genelKalemCiz();genelHesaplaCanli()">'+["TL","EUR","USD","GBP","CHF"].map(pb=>'<option value="'+pb+'"'+((k.para_birimi||"TL")===pb?" selected":"")+'>'+pb+'</option>').join("")+'</select></td>'
    + '<td><select onchange="ekDurum.genelKalemler['+i+'].faiz_turu=this.value;genelHesaplaCanli()"><option value="yasal" '+(k.faiz_turu==="yasal"?"selected":"")+'>Yasal</option><option value="ticari" '+(k.faiz_turu==="ticari"?"selected":"")+'>Ticari Avans</option><option value="yok" '+(k.faiz_turu==="yok"?"selected":"")+'>Faizsiz</option></select></td>'
    + '<td><input value="'+esc(k.faiz_baslangic||"")+'" placeholder="GG/AA/YYYY" oninput="ekDurum.genelKalemler['+i+'].faiz_baslangic=this.value;genelHesaplaCanli()" style="width:105px"></td>'
    + '<td id="genelFaiz_'+i+'">—</td>'
    + '<td><button type="button" onclick="ekDurum.genelKalemler.splice('+i+',1);genelKalemCiz();genelHesaplaCanli()">✕</button></td></tr>').join("");
  ekBorcluVekilCiz("genel");
}
function genelPayloadTopla(){
  return {
    vekil_secim: vekilSecim(),
    vekil_diger: {adsoyad:$("#dv_adsoyad").value, tc:$("#dv_tc").value, buro:$("#dv_buro").value, adres:$("#dv_adres").value, il:$("#dv_il").value, ilce:$("#dv_ilce").value},
    takip_tarihi: $("#genel_takip_tarihi").value || $("#takip").value,
    genel: {
      belge_turu: $("#genel_belge_turu").value,
      belge_tarihi: $("#genel_belge_tarihi").value,
      belge_no: $("#genel_belge_no").value,
      dayanak_aciklama: $("#genel_dayanak").value,
    },
    kalemler: ekDurum.genelKalemler,
    alacakli: tarafTopla("alacakli"), alacaklilar: alacaklilarTopla(),
    borclular: borcluVeri.map((_,i) => tarafTopla("borclu"+i)),
    borclu_vekilleri: tebligatBvGonder("genel"),
    tebligat_muhatabi: tebligatMuhatabi("genel"),
  };
}
async function genelHesaplaCanli(){
  try{
    const r = await fetch("/api/genel-hesapla", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(genelPayloadTopla())});
    const j = await r.json();
    if(!j.ok) return;
    ekDurum.genelSonHesap = j.hesap;
    ekUyariCiz("genelUyariAlani", j.hesap.uyarilar);
    (j.hesap.kalemler || []).forEach((k,i) => { const c = $("#genelFaiz_"+i); if(c) c.textContent = trSayi(k.islemis_faiz) + " " + (k.para_birimi || "TL"); });
    if($("#genelOzetSatir") && (j.hesap.kalemler||[]).some(k=>k.secili && k.para_birimi && k.para_birimi!=="TL")){
       const g={};(j.hesap.kalemler||[]).filter(k=>k.secili).forEach(k=>{const p=k.para_birimi||"TL";if(!g[p])g[p]=[0,0];g[p][0]+=Number(k.tutar)||0;g[p][1]+=Number(k.islemis_faiz)||0;});
       $("#genelOzetSatir").innerHTML=Object.keys(g).map(p=>"Asıl Alacak: "+trSayi(g[p][0])+" "+p+" · İşlemiş Faiz: "+trSayi(g[p][1])+" "+p+" · <b>Toplam: "+trSayi(g[p][0]+g[p][1])+" "+p+"</b>").join("<br>");
       return;
    }
    if($("#genelOzetSatir")) $("#genelOzetSatir").innerHTML = "Asıl Alacak: " + trSayi(j.hesap.toplam_anapara) + " TL · İşlemiş Faiz: " + trSayi(j.hesap.toplam_faiz) + " TL · <b>Genel Toplam: " + trSayi(j.hesap.genel_toplam) + " TL</b>";
  }catch(e){}
}
async function genelDosyaYukle(fileOrFiles){
  const liste = Array.isArray(fileOrFiles) ? fileOrFiles : (fileOrFiles ? [fileOrFiles] : []);
  if(!liste.length) return;
  $("#yukleniyor").style.display = "flex";
  try{
    const headers = {"Content-Type": "application/json"};
    const qh = ekQwenHeader(); if(qh) headers["X-Qwen-Ayar"] = qh;
    const r = await fetch("/api/genel-oku", {method:"POST", headers, body: await dosyalarJsonGovde(liste)});
    const j = await r.json();
    if(!j.ok) throw new Error(j.hata || "Okunamadı");
    const v = j.veri || {};
    if(v.belge_turu) $("#genel_belge_turu").value = v.belge_turu;
    if(v.belge_tarihi) $("#genel_belge_tarihi").value = v.belge_tarihi;
    if(v.belge_no) $("#genel_belge_no").value = v.belge_no;
    if(v.dayanak_aciklama) $("#genel_dayanak").value = v.dayanak_aciklama;
    if(Array.isArray(v.kalemler) && v.kalemler.length){
      ekDurum.genelKalemler = v.kalemler.map(x => ({aciklama:x.aciklama||"Asıl Alacak", tutar:x.tutar||"", faiz_turu:x.faiz_turu||"yasal", faiz_baslangic:x.faiz_baslangic||"", secili:true}));
      genelKalemCiz();
    }
    if(Array.isArray(v.borclu_vekilleri) && v.borclu_vekilleri.length){ ekDurum.genelBorcluVekilleri = v.borclu_vekilleri; ekBorcluVekilCiz("genel"); } tebligatOcrIsaretle("genel", true);
    if(v.onerilen_sekme && v.onerilen_sekme !== "genel"){
      $("#genelOneriKutu").style.display = "block";
      $("#genelOneriKutu").innerHTML = "💡 <b>Takip Yolu Önerisi:</b> Bu belge <b>" + esc(v.onerilen_sekme.toUpperCase()) + "</b> sekmesine daha uygun görünüyor (" + esc(v.oneri_nedeni||"") + "). "
        + '<button type="button" onclick="evrakTuruSec(\''+esc(v.onerilen_sekme)+'\')">O Sekmeye Geç</button>';
    } else { $("#genelOneriKutu").style.display = "none"; }
    $("#genelOkumaDurum").textContent = "Okundu (" + (j.kaynak||"") + "): " + (v.belge_turu || "Örnek 7");
    const qt = j.qwen_teyit || {};
    if(qt.aktif){ $("#genelTeyitKutu").style.display="block"; $("#genelTeyitKutu").style.background = qt.uyumlu ? "#e6f4ec" : "#fff8e6"; $("#genelTeyitKutu").innerHTML = "<b>Qwen Çapraz Teyit:</b> " + esc(qt.ozet||"") + (qt.farklar && qt.farklar.length ? "<br>"+qt.farklar.map(esc).join("<br>") : ""); }
    ekOkunamadiIsaretle({belge_tarihi:"f_genel_belge_tarihi", belge_no:"f_genel_belge_no", dayanak_aciklama:"f_genel_dayanak"}, v.okunamayan_alanlar, (v.tereddut_sorulari||[]).concat(v.tereddutler||[]).concat(v.eksik_sorular||[]), "genelEksikKutu");
    genelHesaplaCanli();
  }catch(e){ alert("Belge okuma hatası: " + e.message); }
  finally{ $("#yukleniyor").style.display = "none"; }
}


// ==================== v1.20.0: İpotek & Rehin Takibi (Masaüstü) ====================
const REHIN_MODLAR = {
  ipotek_ilamli:   {ad:"İpoteğin Paraya Çevrilmesi - İlamlı (Örnek 6 / İİK m. 149-150/ı)", tur:"ipotek", kod:"takipTuru=0, takipYolu=3, takipSekli=0"},
  ipotek_ilamsiz:  {ad:"İpoteğin Paraya Çevrilmesi - İlamsız (Örnek 9 / İİK m. 148)", tur:"ipotek", kod:"takipTuru=1, takipYolu=2, takipSekli=0"},
  tasinir_ilamsiz: {ad:"Taşınır Rehninin Paraya Çevrilmesi - İlamsız (Örnek 8 / İİK m. 145)", tur:"tasinir", kod:"takipTuru=1, takipYolu=2, takipSekli=1"},
  tasinir_ilamli:  {ad:"Taşınır Rehninin Paraya Çevrilmesi - İlamlı (Örnek 6 / İİK m. 150/h)", tur:"tasinir", kod:"takipTuru=0, takipYolu=3, takipSekli=0"}
};
const REHIN_ALANLAR = ["il","ilce","mahalle","ada","parsel","bagimsiz_bolum","tapu_mudurlugu","ipotek_tarihi","yevmiye_no","ipotek_derecesi","ipotek_turu","ipotek_bedeli","hesap_ozeti_tarihi",
  "rehin_turu","plaka","sasi_no","motor_no","tescil_no","rehin_tarihi","rehin_bedeli","rehin_aciklama","ucuncu_kisi_ad","ucuncu_kisi_kimlik","ucuncu_kisi_adres","sonraki_rehin_hakki","dayanak_aciklama"];
ekDurum.rehinKalemler = [{aciklama:"Rehin/İpotek Asıl Alacağı", tutar:"", faiz_turu:"yasal", faiz_baslangic:"", secili:true}];
ekDurum.rehinBorcluVekilleri = [];
ekDurum.rehinSonHesap = null;
ekDurum.rehinMod = "ipotek_ilamsiz";
function rehinModSec(m){
  ekDurum.rehinMod = m;
  document.querySelectorAll("#rehinAlani [data-rehin-mod]").forEach(b => b.classList.toggle("aktif", b.dataset.rehinMod === m));
  const ip = REHIN_MODLAR[m].tur === "ipotek";
  if($("#rehinIpotekAlanlari")) $("#rehinIpotekAlanlari").style.display = ip ? "" : "none";
  if($("#rehinTasinirAlanlari")) $("#rehinTasinirAlanlari").style.display = ip ? "none" : "";
  rehinHesaplaCanli();
}
function rehinBilgiTopla(){
  const o = {mod: ekDurum.rehinMod};
  REHIN_ALANLAR.forEach(a => { const el = $("#rehin_" + a); o[a] = el ? el.value.trim() : ""; });
  o.ucuncu_kisi_taraf = !!($("#rehin_ucuncu_taraf") && $("#rehin_ucuncu_taraf").checked);
  return o;
}
function rehinKalemEkle(){
  ekDurum.rehinKalemler.push({aciklama:"Alacak Kalemi " + (ekDurum.rehinKalemler.length+1), tutar:"", faiz_turu:"yasal", faiz_baslangic:"", secili:true});
  rehinKalemCiz(); rehinHesaplaCanli();
}
function rehinKalemCiz(){
  const tb = $("#rehinKalemGovde"); if(!tb) return;
  tb.innerHTML = ekDurum.rehinKalemler.map((k,i) => '<tr>'
    + '<td><input type="checkbox" '+(k.secili!==false?"checked":"")+' onchange="ekDurum.rehinKalemler['+i+'].secili=this.checked;rehinHesaplaCanli()"></td>'
    + '<td><input value="'+esc(k.aciklama||"")+'" oninput="ekDurum.rehinKalemler['+i+'].aciklama=this.value" style="width:100%"></td>'
    + '<td><input value="'+esc(k.tutar||"")+'" oninput="ekDurum.rehinKalemler['+i+'].tutar=this.value;rehinHesaplaCanli()" style="width:95px"></td>'
    + '<td><select onchange="ekDurum.rehinKalemler['+i+'].faiz_turu=this.value;rehinHesaplaCanli()"><option value="yasal" '+(k.faiz_turu==="yasal"?"selected":"")+'>Yasal</option><option value="ticari" '+(k.faiz_turu==="ticari"?"selected":"")+'>Ticari Avans</option><option value="mevduat" '+(k.faiz_turu==="mevduat"?"selected":"")+'>Mevduat</option><option value="yok" '+(k.faiz_turu==="yok"?"selected":"")+'>Faizsiz</option></select></td>'
    + '<td><input value="'+esc(k.faiz_baslangic||"")+'" placeholder="GG/AA/YYYY" oninput="ekDurum.rehinKalemler['+i+'].faiz_baslangic=this.value;rehinHesaplaCanli()" style="width:105px"></td>'
    + '<td id="rehinFaiz_'+i+'">-</td>'
    + '<td><button type="button" onclick="ekDurum.rehinKalemler.splice('+i+',1);rehinKalemCiz();rehinHesaplaCanli()">✕</button></td></tr>').join("");
  ekBorcluVekilCiz("rehin");
}
function rehinPayloadTopla(){
  return {
    vekil_secim: vekilSecim(),
    vekil_diger: {adsoyad:$("#dv_adsoyad").value, tc:$("#dv_tc").value, buro:$("#dv_buro").value, adres:$("#dv_adres").value, il:$("#dv_il").value, ilce:$("#dv_ilce").value},
    takip_tarihi: $("#rehin_takip_tarihi").value || $("#takip").value,
    rehin: rehinBilgiTopla(),
    kalemler: ekDurum.rehinKalemler,
    alacakli: tarafTopla("alacakli"), alacaklilar: alacaklilarTopla(),
    borclular: borcluVeri.map((_,i) => tarafTopla("borclu"+i)),
    borclu_vekilleri: tebligatBvGonder("rehin"),
    tebligat_muhatabi: tebligatMuhatabi("rehin"),
  };
}
async function rehinHesaplaCanli(){
  try{
    const r = await fetch("/api/rehin-hesapla", {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(rehinPayloadTopla())});
    const j = await r.json();
    if(!j.ok) return;
    ekDurum.rehinSonHesap = j.hesap;
    ekUyariCiz("rehinUyariAlani", j.hesap.uyarilar);
    (j.hesap.kalemler || []).forEach((k,i) => { const c = $("#rehinFaiz_"+i); if(c) c.textContent = trSayi(k.islemis_faiz) + " TL"; });
    if($("#rehinOzetSatir")) $("#rehinOzetSatir").innerHTML = "Asıl Alacak: " + trSayi(j.hesap.toplam_anapara) + " TL · İşlemiş Faiz: " + trSayi(j.hesap.toplam_faiz) + " TL · <b>Genel Toplam: " + trSayi(j.hesap.genel_toplam) + " TL</b>";
    if($("#rehinKonuOnizleme")) $("#rehinKonuOnizleme").textContent = "Takip talebi 5 nolu alan (rehinIpotek15Aciklama): " + (j.hesap.konu || "");
  }catch(e){}
}
function rehinTarafDoldur(onek, t){
  if(!t || typeof t !== "object") return;
  const yaz = (alan, v) => { if(!v) return; const el = girdiBul(onek + "." + alan); if(el && !String(el.value||"").trim()){ el.value = v; el.dispatchEvent(new Event("input", {bubbles:true})); } };
  yaz("ad", t.ad); yaz("kimlik", t.tc_vkn); yaz("adres", t.adres); yaz("uets", t.uets);
  if(t.tip === "tuzel" || t.tip === "kurum"){ const el = girdiBul(onek + ".tip"); if(el){ el.value = "kurum"; el.dispatchEvent(new Event("change", {bubbles:true})); } }
}
async function rehinDosyaYukle(fileOrFiles){
  const liste = Array.isArray(fileOrFiles) ? fileOrFiles : (fileOrFiles ? [fileOrFiles] : []);
  if(!liste.length) return;
  $("#yukleniyor").style.display = "flex";
  try{
    const headers = {"Content-Type": "application/json"};
    const qh = ekQwenHeader(); if(qh) headers["X-Qwen-Ayar"] = qh;
    const r = await fetch("/api/rehin-oku", {method:"POST", headers, body: await dosyalarJsonGovde(liste)});
    const j = await r.json();
    if(!j.ok) throw new Error(j.hata || "Okunamadı");
    const v = j.veri || {};
    if(v.onerilen_mod && REHIN_MODLAR[v.onerilen_mod]) rehinModSec(v.onerilen_mod);
    REHIN_ALANLAR.forEach(a => { const el = $("#rehin_" + a); if(el && v[a] !== undefined && v[a] !== null && String(v[a]).trim() !== "" && !(typeof v[a] === "number" && v[a] === 0)) el.value = v[a]; });
    if(Array.isArray(v.kalemler) && v.kalemler.length){
      ekDurum.rehinKalemler = v.kalemler.map(x => ({aciklama:x.aciklama||"Rehin/İpotek Asıl Alacağı", tutar:x.tutar||"", faiz_turu:x.faiz_turu||"yasal", faiz_baslangic:x.faiz_baslangic||"", secili:true}));
      rehinKalemCiz();
    }
    rehinTarafDoldur("alacakli", v.alacakli);
    rehinTarafDoldur("borclu0", v.borclu);
    if(Array.isArray(v.borclu_vekilleri) && v.borclu_vekilleri.length){ ekDurum.rehinBorcluVekilleri = v.borclu_vekilleri; ekBorcluVekilCiz("rehin"); }
    tebligatOcrIsaretle("rehin", Array.isArray(v.borclu_vekilleri) && v.borclu_vekilleri.length > 0);
    $("#rehinOkumaDurum").textContent = "Okundu (" + (j.kaynak||"") + "): " + (v.belge_turu || "İpotek/Rehin belgesi") + ". Okunamayan ve tereddütlü alanları kontrol edin.";
    const qt = j.qwen_teyit || {};
    if(qt.aktif){ $("#rehinTeyitKutu").style.display="block"; $("#rehinTeyitKutu").style.background = qt.uyumlu ? "#e6f4ec" : "#fff8e6"; $("#rehinTeyitKutu").innerHTML = "<b>Qwen Çapraz Teyit:</b> " + esc(qt.ozet||""); }
    const harita = {}; REHIN_ALANLAR.forEach(a => harita[a] = "f_rehin_" + a);
    ekOkunamadiIsaretle(harita, v.okunamayan_alanlar, (v.tereddut_sorulari||[]).concat(v.tereddutler||[]).concat(v.eksik_sorular||[]), "rehinEksikKutu");
    rehinHesaplaCanli();
  }catch(e){ alert("Belge okuma hatası: " + e.message); }
  finally{ $("#yukleniyor").style.display = "none"; }
}

// --- GLOBAL TAKİP TALEBİ ÖNİZLEME & KONTROL MODALI (TÜM SEKMELER) ---
function onizlemeKapat(){ $("#onizlemeModal").style.display = "none"; }

async function onizlemeAc(){
  const _v140t=durum.aktifSekme||aktifUstSekmeBul();
  if(window.UYAP_V140 && ["bono","cek"].includes(_v140t) && !(await window.UYAP_V140.kontrol())) return;
  if((durum.aktifSekme || aktifUstSekmeBul()) === "ilam"){ try{ await _ilamHesaplaIstek(); }catch(e){} }
  const tur = durum.aktifSekme || aktifUstSekmeBul() || (girdiBul("senet.tur") ? girdiBul("senet.tur").value : "bono");
  const _tur_eski = durum.aktifSekme || (girdiBul("senet.tur") ? girdiBul("senet.tur").value : "bono");
  const alacakli = tarafTopla("alacakli");
  const borclular = borcluVeri.map((_,i) => tarafTopla("borclu"+i));
  const vSec = vekilSecim();
  const vekilAd = vSec === "yok" ? "Vekilsiz / Asil Takip" : (vSec === "4" ? ($("#dv_adsoyad").value.trim() || "Vekilsiz / Asil Takip") : ((document.querySelector("input[name=vekil]:checked") || {}).parentElement ? document.querySelector("input[name=vekil]:checked").parentElement.textContent.trim() : "Kayıtlı Alacaklı Vekili"));

  let takipBaslik = "", dayanakOzet = "", bvList = [], kalemRows = [], toplamHtml = "", kirmizi = [], sari = [];
  let tebligatTurOnz = tur;

  if(tur === "kira"){
    const m = ekDurum.kiraMod;
    takipBaslik = m==="ornek14" ? "Yazılı Tahliye Taahhüdü — Örnek 14 (İİK m.272)" : (m==="ornek13" ? "Kira Temerrüdü — Haciz ve Tahliye (Örnek 13, İİK m.269)" : "Kira Alacağı — Sadece Haciz (Örnek 7, mahiyetKodu=1407)");
    dayanakOzet = "Taşınmaz: " + ($("#kira_tasinmaz_adresi").value || "—") + (m==="ornek14" ? " · Taahhüt: "+($("#kira_taahhut_tarihi").value||"—")+" · Tahliye: "+($("#kira_tahliye_tarihi").value||"—") : " · Başlangıç: "+($("#kira_baslangic").value||"—"));
    bvList = tebligatMuhatabi("kira") === "borclu" ? [] : (ekDurum.kiraBorcluVekilleri);
    const h = ekDurum.kiraSonHesap || {kalemler:[], toplam_anapara:0, toplam_faiz:0, genel_toplam:0, uyarilar:{kirmizi:[], sari:[]}};
    kalemRows = (h.kalemler||[]).filter(k=>k.secili).map(k => [k.donem, trSayi(k.tutar)+" TL", k.faiz_baslangic||"—", trSayi(k.islemis_faiz)+" TL", trSayi(k.toplam)+" TL"]).map((r, ri) => { r._dokum = donemFaizKalemDokumHtml((h.kalemler||[]).filter(k=>k.secili)[ri] || {}); return r; });
    toplamHtml = m==="ornek14" ? "Sadece Tahliye Talebi (Para alacağı yok)" : ("Asıl: " + trSayi(h.toplam_anapara) + " TL + Faiz: " + trSayi(h.toplam_faiz) + " TL = <b>" + trSayi(h.genel_toplam) + " TL</b>");
    kirmizi = (h.uyarilar&&h.uyarilar.kirmizi)||[]; sari = (h.uyarilar&&h.uyarilar.sari)||[];
  } else if(tur === "nafaka"){
    if(ekDurum.nafakaYol === "cocuk_teslimi"){ alert("Çocuk teslimi için UYAP XML üretilmez; ADM Başvuru Bilgi Özeti kullanın."); return; }
    takipBaslik = ekDurum.nafakaYol==="ara_karar" ? "Tedbir Nafakası (Ara Karar) — İlamsız Örnek 7 (Kod 9009)" : "Nafaka İlamı — İlamlı Örnek 4-5 (Kod 1045)";
    dayanakOzet = ($("#naf_mahkeme").value||"—") + " · " + ($("#naf_esas").value||"—") + " E. " + ($("#naf_karar").value ? $("#naf_karar").value+" K." : "");
    bvList = tebligatMuhatabi("nafaka") === "borclu" ? [] : (ekDurum.nafakaBorcluVekilleri);
    const h = ekDurum.nafakaSonHesap || {kalemler:[], toplam_anapara:0, toplam_faiz:0, genel_toplam:0, uyarilar:{kirmizi:[], sari:[]}};
    kalemRows = (h.kalemler||[]).filter(k=>k.secili).map(k => [k.aciklama, trSayi(k.tutar)+" TL", k.faiz_baslangic||"—", trSayi(k.islemis_faiz)+" TL", trSayi(k.toplam)+" TL"]).map((r, ri) => { r._dokum = donemFaizKalemDokumHtml((h.kalemler||[]).filter(k=>k.secili)[ri] || {}); return r; });
    toplamHtml = "Birikmiş: " + trSayi(h.toplam_anapara) + " TL + Faiz: " + trSayi(h.toplam_faiz) + " TL = <b>" + trSayi(h.genel_toplam) + " TL</b>" + ($("#naf_isleyecek").checked ? " + İşleyecek Aylık "+($("#naf_aylik").value||"0")+" TL" : "");
    kirmizi = (h.uyarilar&&h.uyarilar.kirmizi)||[]; sari = (h.uyarilar&&h.uyarilar.sari)||[];
  } else if(tur === "rehin"){
    const rm = REHIN_MODLAR[ekDurum.rehinMod] || REHIN_MODLAR.ipotek_ilamsiz;
    takipBaslik = rm.ad + " (" + rm.kod + ")";
    const rb = rehinBilgiTopla();
    dayanakOzet = (ekDurum.rehinSonHesap && ekDurum.rehinSonHesap.konu) || (rb.dayanak_aciklama || "Rehin / İpotek");
    bvList = tebligatMuhatabi("rehin") === "borclu" ? [] : (ekDurum.rehinBorcluVekilleri || []);
    const rh = ekDurum.rehinSonHesap || {};
    kalemRows = (rh.kalemler || []).filter(k => k.secili && k.tutar > 0).map(k => { const rr = [k.aciklama, trSayi(k.tutar) + " TL", k.faiz_turu, k.faiz_baslangic || "-", trSayi(k.islemis_faiz) + " TL"]; rr._dokum = (typeof donemFaizKalemDokumHtml === "function") ? donemFaizKalemDokumHtml(k) : ""; return rr; });
    toplamHtml = "Asıl: " + trSayi(rh.toplam_anapara||0) + " TL + Faiz: " + trSayi(rh.toplam_faiz||0) + " TL = <b>" + trSayi(rh.genel_toplam||0) + " TL</b>";
    ((rh.uyarilar||{}).kirmizi||[]).forEach(m => kirmizi.push(m));
    ((rh.uyarilar||{}).sari||[]).forEach(m => sari.push(m));
  } else if(tur === "genel"){
    takipBaslik = "Genel Haciz Yoluyla İlamsız Takip — Örnek 7 (mahiyetKodu=1407)";
    dayanakOzet = ($("#genel_belge_turu").value||"") + " · " + ($("#genel_dayanak").value||"—") + " (" + ($("#genel_belge_tarihi").value||"—") + ")";
    bvList = tebligatMuhatabi("genel") === "borclu" ? [] : (ekDurum.genelBorcluVekilleri);
    const h = ekDurum.genelSonHesap || {kalemler:[], toplam_anapara:0, toplam_faiz:0, genel_toplam:0, uyarilar:{kirmizi:[], sari:[]}};
    kalemRows = (h.kalemler||[]).filter(k=>k.secili).map(k => {const pb=k.para_birimi||"TL";return [k.aciklama, trSayi(k.tutar)+" "+pb, (k.faiz_turu||"yasal")+" / "+(k.faiz_baslangic||"—"), trSayi(k.islemis_faiz)+" "+pb, trSayi(k.toplam)+" "+pb];}).map((r, ri) => { r._dokum = donemFaizKalemDokumHtml((h.kalemler||[]).filter(k=>k.secili)[ri] || {}); return r; });
    toplamHtml = "Asıl: " + trSayi(h.toplam_anapara) + " TL + Faiz: " + trSayi(h.toplam_faiz) + " TL = <b>" + trSayi(h.genel_toplam) + " TL</b>";
    if((h.kalemler||[]).some(k=>k.secili && k.para_birimi && k.para_birimi!=="TL")){
      const g={};h.kalemler.filter(k=>k.secili).forEach(k=>{const p=k.para_birimi||"TL";g[p]=(g[p]||0)+Number(k.toplam||0);});
      toplamHtml=Object.keys(g).map(p=>"<b>"+trSayi(g[p])+" "+p+"</b>").join(" + ");
    }
    kirmizi = (h.uyarilar&&h.uyarilar.kirmizi)||[]; sari = (h.uyarilar&&h.uyarilar.sari)||[];
  } else if(tur === "ilam"){
    takipBaslik = "İlamlı İcra Takibi — Örnek 4-5 (mahiyetKodu=4045)";
    dayanakOzet = ($("#ilam_mahkeme").value||"—") + " · " + ($("#ilam_esas").value||"—") + " E. / " + ($("#ilam_karar").value||"—") + " K. (" + ($("#ilam_karar_tarihi").value||"—") + ")";
    bvList = tebligatMuhatabi("ilam") === "borclu" ? [] : (ilamDurum.borclu_vekilleri || []);
    const io = ilamOnizlemeSatirlari();
    kalemRows = io.rows.map((r, ri) => { const rr = r.slice(); rr._dokum = donemFaizKalemDokumHtml(((ilamDurum.sonHesap||{}).kalemler||[])[ri] || {}); return rr; });
    toplamHtml = io.toplam;
    io.sari.forEach(m => sari.push(m));
    (ilamDurum.okunamayan||[]).forEach(m => { if(!sari.includes(m)) sari.push(m); });
    if(ilamDurum.sonKesinlesme && ilamDurum.sonKesinlesme.uyari_goster){
      kirmizi.push("BU İLAM KESİNLEŞMELİ — Kesinleşmeden icraya konulamaz! (" + (ilamDurum.sonKesinlesme.neden||"") + ")");
    }
  } else {
    takipBaslik = tur==="cek" ? "Kambiyo Senetlerine Mahsus Takip — Çek (Örnek 10)" : (tur==="adi" ? "Adi Senet — Genel Haciz (Örnek 7)" : "Kambiyo Senetlerine Mahsus Takip — Bono (Örnek 10)");
    const tEl = girdiBul("senet.tutar"), vEl = girdiBul("senet.vade"), pEl = girdiBul("senet.para");
    dayanakOzet = "Tutar: " + (tEl?tEl.value:"—") + " " + (pEl?pEl.value:"TL") + " · Vade/İbraz: " + (vEl?vEl.value:"—") + " · Takip Tarihi: " + ($("#takip").value||"—");
    toplamOzetGuncelle();
    const DL = window.__sonDonemFaiz || [];
    kalemRows = [];
    DL.forEach((x, xi) => {
      (x.dokum||[]).forEach(d => { kalemRows.push([(DL.length>1 ? (xi+1) + ". belge · " : "") + "Geçmiş Gün Faizi (7182)", d.bas + " - " + d.son, window.UYAP_DONEMSEL.oranTr(d.oran) + " · " + d.gun + " gün" + (x.sabit ? " · Sözleşmesel Sabit Faiz" : ""), trSayi(d.faiz) + " TL", ""]); });
    });
    if(!kalemRows.length) kalemRows = [[takipBaslik, (tEl?tEl.value:"—")+" "+(pEl?pEl.value:"TL"), ($("#faiz").value||"—")+"%", "—", "Takip Talebi"]];
    if(DL.length && window.UYAP_DONEMSEL){ const x0 = DL[0]; toplamHtml = ($("#toplamOzet") ? $("#toplamOzet").textContent.slice(0, 300) : "") + " · Takip tarihinden itibaren işleyecek faiz: " + window.UYAP_DONEMSEL.isleyecekMetni(x0.sabit ? (x0.dokum[0] ? x0.dokum[0].oran : x0.son_oran) : x0.son_oran, x0.sabit); }
    if(DL.length && window.UYAP_DONEMSEL){
      const anaSatir = [];
      DL.forEach((x, xi) => { if(x.anapara != null) anaSatir.push([(DL.length>1 ? (xi+1) + ". belge · " : "") + "Asıl Alacak", trSayi(x.anapara) + " TL", "", "", ""]); });
      kalemRows = anaSatir.concat(kalemRows);
      const x0 = DL[0];
      toplamHtml = ($("#ozet") ? $("#ozet").textContent.slice(0, 260) : "Hesap özeti") + " · Takip tarihinden itibaren işleyecek faiz: " + window.UYAP_DONEMSEL.isleyecekMetni(x0.sabit ? (x0.dokum[0] ? x0.dokum[0].oran : x0.son_oran) : x0.son_oran, x0.sabit);
    } else {
      toplamHtml = $("#ozet") ? $("#ozet").textContent.slice(0, 260) : "Hesap özeti";
    }
  }

  let html = '<div class="onizlemeBolum"><h4>1. Takip Türü ve Dayanak Belge</h4><div><b>'+esc(takipBaslik)+'</b></div><div class="kucuk" style="margin-top:4px">'+esc(dayanakOzet)+'</div></div>';
  html += '<div class="onizlemeBolum"><h4>2. Alacaklı &amp; Vekil</h4><div><b>Alacaklı:</b> '+esc(alacakli.ad||"—") + ((window.UYAP_V138 && window.UYAP_V138.ekAdlar().length) ? " ve " + window.UYAP_V138.ekAdlar().map(esc).join(" ve ") : "")+' ('+esc(alacakli.kimlik||"TC/VKN yok")+')'+(tarafUetsGoster(alacakli) ? ' — '+esc(tarafUetsGoster(alacakli)) : '')+'</div><div><b>Vekil:</b> '+esc(vekilAd)+'</div></div>';
  if(window.UYAP_KV) bvList = window.UYAP_KV.etkin(tur);
  html += '<div class="onizlemeBolum"><h4>3. Borçlu(lar) &amp; Borçlu Vekili</h4>'
    + borclular.map((b,i) => '<div><b>'+(tur==="ilam" ? (ilamDurum.taraf==="davali" ? "Borçlu (Davacı)" : "Borçlu (Davalı)") : "Borçlu "+(i+1))+(tur==="ilam" && borclular.length>1 ? " "+(i+1) : "")+':</b> '+esc(b.ad||"—")+' ('+esc(b.kimlik||"TC/VKN yok")+(b.mersis && b.mersis!==b.kimlik ? " · MERSİS: "+esc(b.mersis) : "")+') — '+esc(tarafUetsGoster(b)||"Adres yok")+'</div>').join("")
    + bvList.filter(v=>String(v.ad_soyad||v.ad||"").trim()).map(v=>{ bvUetsAyir(v); return "<div style=\"margin-top:2px;color:#1e3a8a\"><b>" + "Vekili: Av. " + esc(String(v.ad_soyad||v.ad).replace(/^Av\\.?\\s*/i,"")) + (v.uets ? " - PTT UETS: " + esc(v.uets) : "") + (v.adres ? " - " + esc(v.adres) : "") + " (Tebligat K. m.11)</b></div>"; }).join("")
    + (bvList.length ? '<div style="margin-top:6px;color:#1e3a8a"><b>Borçlu Vekili (Tebligat K. m. 11 — Tebligat Vekile Çıkar):</b> '+bvList.map(v=>esc(v.ad_soyad||v.ad||"") + (bvUetsGoster(v) ? " — " + esc(bvUetsGoster(v)) : "")).join(", ")+'</div>' : (tur==="ilam" ? '<div class="kucuk" style="margin-top:6px">Borçlu vekili tespit edilmedi (tebligat borçlu asile çıkar).</div>' : ''))
    + (["bono","cek","adi","ilam","kira","nafaka","genel","rehin"].indexOf(tebligatTurOnz) >= 0 ? '<div style="margin-top:6px;padding:6px 8px;background:#e8eefc;border-left:4px solid #1e3a8a"><b>Tebligat Muhatabı: ' + (bvList.filter(v=>String(v.ad_soyad||v.ad||"").trim()).length ? 'Borçlu Vekili ' + bvList.filter(v=>String(v.ad_soyad||v.ad||"").trim()).map(v=>'Av. '+esc(String(v.ad_soyad||v.ad).replace(/^Av\.?\s*/i,""))).join(", ") + ' (Tebligat K. m. 11)' : 'Doğrudan Borçlu') + '</b></div>' : '')
    + '</div>';
  html += '<div class="onizlemeBolum"><h4>4. Alacak Kalemleri ve Toplam</h4>'
    + (kalemRows.length ? '<table class="onizlemeTablo"><thead><tr><th>Kalem</th><th>Anapara</th><th>Faiz</th><th>İşlemiş Faiz</th><th>Toplam</th></tr></thead><tbody>'
      + kalemRows.map(r => '<tr>'+r.map((c,ci)=>'<td>'+(ci===2 && r._dokum ? esc(c) + r._dokum : esc(c))+'</td>').join("")+'</tr>').join("") + '</tbody></table>' : '<div class="kucuk">Para alacağı kalemi yok (sadece tahliye).</div>')
    
    + '<div style="margin-top:8px;font-size:14px">'+toplamHtml+'</div></div>';

  if(kirmizi.length || sari.length){
    html += '<div class="onizlemeBolum"><h4>5. Hukuki Uyarılar ve Kontrol</h4>'
      + kirmizi.map(m => '<div class="ekUyariKirmizi"><b>🚨 KIRMIZI:</b> '+esc(m)+'</div>').join("")
      + sari.map(m => '<div class="ekUyariSari"><b>⚠️ DİKKAT:</b> '+esc(m)+'</div>').join("")
      + '</div>';
  }

  $("#onizlemeIcerik").innerHTML = html;
  $("#onizlemeKirmiziOnay").checked = false;
  $("#onizlemeKirmiziOnayKutu").style.display = kirmizi.length ? "block" : "none";
  $("#onizlemeModal").style.display = "flex";
}

async function onizlemeOnaylaVeIndir(){
  const _v140t=durum.aktifSekme||aktifUstSekmeBul();
  if(window.UYAP_V140 && ["bono","cek"].includes(_v140t) && !(await window.UYAP_V140.kontrol())){onizlemeKapat();return;}
  if(!(await kimlikTeyitGerekliyse())) return;
  const kirmiziKutu = $("#onizlemeKirmiziOnayKutu");
  if(kirmiziKutu && kirmiziKutu.style.display === "block" && !$("#onizlemeKirmiziOnay").checked){
    alert("Kırmızı hukuki uyarıları onaylamadan XML oluşturulamaz. Düzeltmek için 'Düzenlemeye Dön' butonunu kullanabilirsiniz.");
    return;
  }
  const onay = $("#onizlemeKirmiziOnay").checked;
  onizlemeKapat();
  const tur = durum.aktifSekme || (girdiBul("senet.tur") ? girdiBul("senet.tur").value : "bono");
  if(tur === "ilam"){
    if(onay && $("#ilamKesinlesmeOnay")) $("#ilamKesinlesmeOnay").checked = true;
    return ilamXmlOlustur();
  }
  if(tur === "kira" || tur === "nafaka" || tur === "genel" || tur === "rehin"){
    const ep = tur==="kira" ? "/api/kira-xml" : (tur==="nafaka" ? "/api/nafaka-xml" : (tur==="rehin" ? "/api/rehin-xml" : "/api/genel-xml"));
    const payload = tur==="kira" ? kiraPayloadTopla() : (tur==="nafaka" ? nafakaPayloadTopla() : (tur==="rehin" ? rehinPayloadTopla() : genelPayloadTopla()));
    payload.uyari_onay = onay;
    if(window.UYAP_V140) window.UYAP_V140.masaustuPayload(tur,payload);
    try{
      const r = await fetch(ep, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(payload)});
      const j = await r.json();
      if(!j.ok){ $("#sonuc").innerHTML = '<div class="ekUyariKirmizi"><b>Hata:</b> '+esc(j.hata)+'</div>'; return; }
      const blob = new Blob([j.xml], {type:"application/xml;charset=utf-8"});
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = j.dosya_adi; a.click();
      $("#sonuc").innerHTML = '<div style="margin-top:12px;padding:12px;background:#e6f4ec;border:1px solid #1f7a4d;border-radius:8px;color:#1f7a4d"><b>UYAP XML oluşturuldu:</b> '+esc(j.dosya_adi)+' · Toplam: <b>'+(tur==="genel" && window.UYAP_V140 && window.UYAP_V140.xmlToplam(j.xml) ? esc(window.UYAP_V140.xmlToplam(j.xml)) : trSayi(j.hesap.genel_toplam||0)+' TL')+'</b> ('+esc(j.yol)+')</div>';
      if(window.TTOnizleme) TTOnizleme.goster(j.xml, tur, "#sonuc");
    }catch(e){ alert("XML oluşturulamadı: " + e.message); }
    return;
  }
  return xmlOlustur();
}

// Tüm sabit ve modüller tanımlandıktan sonra başlat
baslangic();
ibanlariYukle();
qwenAyarYukle();
ilamBorcluVekilleriCiz();
try{ tebligatHepsiCiz(); }catch(e){}

// ==================== v1.17.0: ✍️ Manuel İşlemiş Faiz sekmesi (6 takip türü) ====================
const mfSenet0 = {faiz_bas_elle:false, faiz_baslangic:"", faiz_secim:"", manuel_oran:"", manuel_islemis_faiz:""};
function mfTarihGecerli(s){ return !!(window.UYAP_MANUEL_FAIZ && window.UYAP_MANUEL_FAIZ.tarihGecerli(s)); }
function mfSayi(v){ const n = window.UYAP_MANUEL_FAIZ ? window.UYAP_MANUEL_FAIZ.sayi(v) : NaN; return n; }
function mfGunEkle(s, n){ const d = bonoTarih(s); if(!d) return ""; d.setDate(d.getDate()+n); const p=x=>String(x).padStart(2,"0"); return p(d.getDate())+"/"+p(d.getMonth()+1)+"/"+d.getFullYear(); }
function mfAktifTur(){ try { return durum.aktifSekme || aktifUstSekmeBul() || "bono"; } catch(e){ return "bono"; } }
function mfSenetTur(){ const t = girdiBul("senet.tur"); return (t && t.value) || "bono"; }
function mfSenetKayit(i){
  if(i === 0) return mfSenet0;
  if(!ekBonolar[i-1]) return {};
  const b = ekBonolar[i-1];
  if(b.faiz_bas_elle === undefined) b.faiz_bas_elle = false;
  return b;
}
function mfSenetVarsayilanBas(i, tur){
  let vade = "";
  if(i === 0){ const v = girdiBul("senet.vade"); vade = v ? v.value : ""; }
  else vade = (ekBonolar[i-1] || {}).vade || "";
  if(!bonoTarih(vade)) return "";
  if(tur === "cek") return vade;           // ibraz gününden itibaren
  if(tur === "bono") return mfGunEkle(vade, 1); // vade + 1
  return $("#takip") ? $("#takip").value : "";
}
function mfSenetEtkinBas(i, tur){
  const k = mfSenetKayit(i);
  if(k.faiz_bas_elle) return mfTarihGecerli(k.faiz_baslangic) ? k.faiz_baslangic : "";
  return mfSenetVarsayilanBas(i, tur);
}
function mfSenetAlanlari(i){
  const k = mfSenetKayit(i);
  const o = {};
  if(k.faiz_bas_elle){ o.faiz_bas_elle = true; o.faiz_baslangic = mfTarihGecerli(k.faiz_baslangic) ? k.faiz_baslangic : ""; }
  if(k.faiz_secim) o.faiz_secim = k.faiz_secim;
  if(k.manuel_oran !== undefined && k.manuel_oran !== "") o.manuel_oran = k.manuel_oran;
  if(k.manuel_islemis_faiz !== undefined && k.manuel_islemis_faiz !== "") o.manuel_islemis_faiz = k.manuel_islemis_faiz;
  return o;
}
function mfSenetHesap(anapara, bas, takip, tur, para, oran, k){
  const D = window.UYAP_DONEMSEL;
  const secim = (k && k.faiz_secim) || "";
  let sabitMi = !!durum.faizElle || para !== "TL";
  let r, kullanilanOran = oran;
  if(!D || !bas) r = {faiz:0, dokum:[], son_oran: oran};
  else if(secim === "yok") r = {faiz:0, dokum:[], son_oran:0};
  else if(secim === "sabit" && mfSayi(k.manuel_oran) > 0){ sabitMi = true; kullanilanOran = mfSayi(k.manuel_oran); r = D.hesapla(anapara, "ticari", bas, takip, {sabitOran: kullanilanOran}); }
  else if(["ticari","yasal","mevduat"].includes(secim)){ sabitMi = false; r = D.hesapla(anapara, secim, bas, takip, {}); if(r.son_oran) kullanilanOran = r.son_oran; }
  else if(sabitMi || tur === "adi"){ r = D.hesapla(anapara, tur === "adi" ? "yasal" : "ticari", bas, takip, {sabitOran: oran}); sabitMi = true; }
  else { r = D.hesapla(anapara, "ticari", bas, takip, {}); if(r.son_oran) kullanilanOran = r.son_oran; }
  let dokum = r.dokum || [], faiz = Number(r.faiz) || 0, elle = false;
  const mt = k ? mfSayi(k.manuel_islemis_faiz) : NaN;
  if(isFinite(mt) && mt >= 0 && secim !== "yok" && bas){
    dokum = dokum.length ? window.UYAP_MANUEL_FAIZ.dokumOlcekle(dokum, mt) : (mt > 0 ? [{bas: bas, son: takip, gun: 0, oran: kullanilanOran, faiz: mt}] : []);
    faiz = mt; elle = true;
  }
  return {faiz: Math.round(faiz*100)/100, dokum, son_oran: r.son_oran || kullanilanOran, sabit: sabitMi, elle};
}

// --- İlam / Kira / Nafaka / Genel kalem yardımcıları ---
function mfKalemEtkinTur(k, vars){
  const s = k.faiz_secim || "";
  if(s === "ticari") return vars === "ticari" ? "ticari" : "ticari_avans";
  if(["yasal","mevduat","yok"].includes(s)) return s;
  return k.faiz_turu || vars;
}
function mfKalemHesapYerel(k, anapara, takip, varsTur){
  const D = window.UYAP_DONEMSEL;
  const bas = mfTarihGecerli(k.faiz_baslangic) ? k.faiz_baslangic : "";
  const ft = mfKalemEtkinTur(k, varsTur);
  let r = {faiz:0, dokum:[], son_oran:0};
  if(D && bas && anapara > 0 && ft !== "yok"){
    if(k.faiz_secim === "sabit" && mfSayi(k.manuel_oran) > 0) r = D.hesapla(anapara, ft, bas, takip, {sabitOran: mfSayi(k.manuel_oran)});
    else if(varsTur === "genel" && k.ozel_oran && !k.faiz_secim) r = D.hesapla(anapara, ft, bas, takip, {sabitOran: mfSayi(k.ozel_oran)});
    else r = D.hesapla(anapara, ft === "ticari_avans" ? "ticari" : ft, bas, takip, {});
  }
  let dokum = r.dokum || [], faiz = Number(r.faiz) || 0, elle = false;
  const mt = mfSayi(k.manuel_islemis_faiz);
  if(isFinite(mt) && mt >= 0 && ft !== "yok" && bas){
    dokum = dokum.length ? window.UYAP_MANUEL_FAIZ.dokumOlcekle(dokum, mt) : (mt > 0 ? [{bas, son: takip, gun: 0, oran: r.son_oran || 0, faiz: mt}] : []);
    faiz = mt; elle = true;
  }
  return {faiz, dokum, elle, okunamadi: !bas && ft !== "yok"};
}
function mfNafakaKaynak(){
  if(ekDurum.nafakaKalemler.length) return ekDurum.nafakaKalemler;
  const h = ekDurum.nafakaSonHesap;
  return (h && h.kalemler) ? h.kalemler : [];
}
function mfNafakaDuzenlenebilir(){
  // Otomatik üretilen birikmiş aylar ilk düzenlemede kalem listesine alınır (hesap aynı kalır)
  if(!ekDurum.nafakaKalemler.length){
    const h = ekDurum.nafakaSonHesap;
    if(h && h.kalemler && h.kalemler.length){
      ekDurum.nafakaKalemler = h.kalemler.map(k => ({aciklama: k.aciklama || "Birikmiş Nafaka", tutar: String(k.tutar ?? ""), faiz_turu: k.faiz_turu || "yasal", faiz_baslangic: k.faiz_baslangic || "", secili: k.secili !== false}));
      nafakaKalemCiz();
    }
  }
  return ekDurum.nafakaKalemler;
}
function mfKalemDegistir(liste, i, alan, v, yenidenCiz, hesapla){
  const k = liste[i]; if(!k) return;
  if(alan === "bas") k.faiz_baslangic = v;
  else if(alan === "secim") k.faiz_secim = v;
  else if(alan === "oran") k.manuel_oran = v;
  else if(alan === "tutar") k.manuel_islemis_faiz = v;
  if(alan === "bas" && yenidenCiz) yenidenCiz();
  hesapla();
}
function mfKalemSatir(k, hk, ad, takip, varsTur){
  const tutar = sayiOku(k.tutar) || 0;
  const bas = String(k.faiz_baslangic || "").trim();
  const ft = mfKalemEtkinTur(k, varsTur === "genel" ? "yasal" : varsTur);
  let dokum = [], faiz = 0, elle = false;
  if(hk){
    dokum = hk.faiz_dokum || hk.dokum || [];
    faiz = Number(hk.islemis_faiz) || 0;
    elle = isFinite(mfSayi(k.manuel_islemis_faiz)) && mfSayi(k.manuel_islemis_faiz) >= 0;
  } else {
    const y = mfKalemHesapYerel(k, tutar, takip, varsTur);
    dokum = y.dokum; faiz = y.faiz; elle = y.elle;
  }
  const okunamadi = !mfTarihGecerli(bas) && ft !== "yok";
  const otoAd = {yasal:"Dönemsel Yasal", ticari:"Dönemsel Ticari Avans", ticari_avans:"Dönemsel Ticari Avans", mevduat:"Dönemsel Mevduat", yok:"Faizsiz"}[k.faiz_turu || "yasal"] || "Dönemsel Yasal";
  return {ad, tutar, para:k.para_birimi||"TL", ilamKalemi: varsTur !== "genel" && !!k, basGoster: mfTarihGecerli(bas) ? bas : (bas ? bas : ""), okunamadi, secim: k.faiz_secim || "", oran: k.manuel_oran || "",
    elleTutarGiris: k.manuel_islemis_faiz || "", elleTutar: elle, dokum: okunamadi ? [] : dokum, faiz: okunamadi ? 0 : faiz, secili: k.secili !== false, otoEtiket: otoAd};
}

function mfAdaptorleriKur(){
  const M = window.UYAP_MANUEL_FAIZ; if(!M) return;
  // Bono / Çek
  M.kaydet("senet", {
    kapId: "mfPanelSenet", sonra: "#toplamOzet",
    gorunur: () => ["bono","cek","adi"].includes(mfAktifTur()) && !!$("#sec2Kart") && $("#sec2Kart").style.display !== "none",
    satirlar: () => {
      const tur = mfSenetTur(), para = (girdiBul("senet.para") || {}).value || "TL", takip = $("#takip").value;
      const ad = tur === "cek" ? "Çek" : (tur === "adi" ? "Senet" : "Bono");
      const L = window.__sonDonemFaiz || [];
      const n = 1 + ekBonolar.length;
      const out = [];
      for(let i=0;i<n;i++){
        const k = mfSenetKayit(i);
        let tutar = 0, od = 0;
        if(i === 0){ tutar = sayiOku(girdiBul("senet.tutar").value) || 0; od = sayiOku($("#odeme").value) || 0; }
        else { tutar = sayiOku(ekBonolar[i-1].tutar) || 0; od = sayiOku(ekBonolar[i-1].odeme) || 0; }
        const anapara = tur === "cek" ? Math.max(0, tutar - od) : tutar;
        const etkin = mfSenetEtkinBas(i, tur);
        const x = L[i] || {};
        const ok = !etkin && (k.faiz_secim !== "yok");
        out.push({ad: ad + " " + (i+1), tutar: anapara, para, basGoster: k.faiz_bas_elle ? (k.faiz_baslangic || "") : etkin, okunamadi: ok,
          basNot: tur === "cek" ? "Varsayılan: ibraz tarihi" : (tur === "bono" ? "Varsayılan: vade + 1 gün" : ""),
          secim: k.faiz_secim || "", oran: k.manuel_oran || "", elleTutarGiris: k.manuel_islemis_faiz || "",
          elleTutar: isFinite(mfSayi(k.manuel_islemis_faiz)) && String(k.manuel_islemis_faiz||"") !== "",
          dokum: ok ? [] : (x.dokum || []), faiz: ok ? 0 : (Number(x.faiz) || 0),
          otoEtiket: tur === "adi" ? "Dönemsel Yasal" : (durum.faizElle ? "Sözleşmesel Sabit Faiz" : "Dönemsel Ticari Avans")});
      }
      return out;
    },
    degistir: (i, alan, v) => {
      const k = mfSenetKayit(i); if(!k) return;
      if(alan === "bas"){ k.faiz_bas_elle = true; k.faiz_baslangic = v; }
      else if(alan === "secim") k.faiz_secim = v;
      else if(alan === "oran") k.manuel_oran = v;
      else if(alan === "tutar") k.manuel_islemis_faiz = v;
      toplamOzetGuncelle();
    }
  });
  M.kaydet("ilam", {
    kapId: "mfPanelIlam", sonra: () => { const t = $("#ilamKalemGovde"); return t ? t.closest("div[style*='overflow']") || t.parentNode : null; },
    gorunur: () => mfAktifTur() === "ilam",
    satirlar: () => {
      const hk = (ilamDurum.sonHesap && ilamDurum.sonHesap.kalemler) || [];
      const takip = $("#ilam_takip_tarihi").value || $("#takip").value;
      return ilamDurum.kalemler.map((k,i) => mfKalemSatir(k, hk[i], k.ad || "Kalem", takip, "yasal"));
    },
    degistir: (i, alan, v) => mfKalemDegistir(ilamDurum.kalemler, i, alan, v, ilamKalemCiz, ilamHesaplaCanli)
  });
  M.kaydet("kira", {
    kapId: "mfPanelKira", sonra: () => { const t = $("#kiraKalemGovde"); return t ? (t.closest("table") || t) : null; },
    gorunur: () => mfAktifTur() === "kira",
    satirlar: () => {
      const hk = (ekDurum.kiraSonHesap && ekDurum.kiraSonHesap.kalemler) || [];
      const takip = $("#kira_takip_tarihi").value || $("#takip").value;
      return ekDurum.kiraKalemler.map((k,i) => mfKalemSatir(k, hk[i], k.donem || "Kira", takip, "yasal"));
    },
    degistir: (i, alan, v) => mfKalemDegistir(ekDurum.kiraKalemler, i, alan, v, kiraKalemCiz, kiraHesaplaCanli)
  });
  M.kaydet("nafaka", {
    kapId: "mfPanelNafaka", sonra: () => { const t = $("#nafakaKalemGovde"); return t ? (t.closest("table") || t) : null; },
    gorunur: () => mfAktifTur() === "nafaka",
    satirlar: () => {
      const liste = mfNafakaKaynak();
      const hk = (ekDurum.nafakaSonHesap && ekDurum.nafakaSonHesap.kalemler) || [];
      const takip = $("#naf_takip_tarihi").value || $("#takip").value;
      return liste.map((k,i) => mfKalemSatir(k, hk[i], k.aciklama || "Birikmiş Nafaka", takip, "yasal"));
    },
    degistir: (i, alan, v) => mfKalemDegistir(mfNafakaDuzenlenebilir(), i, alan, v, nafakaKalemCiz, nafakaHesaplaCanli)
  });
  M.kaydet("genel", {
    kapId: "mfPanelGenel", sonra: () => { const t = $("#genelKalemGovde"); return t ? (t.closest("table") || t) : null; },
    gorunur: () => mfAktifTur() === "genel",
    satirlar: () => {
      const hk = (ekDurum.genelSonHesap && ekDurum.genelSonHesap.kalemler) || [];
      const takip = $("#genel_takip_tarihi").value || $("#takip").value;
      return ekDurum.genelKalemler.map((k,i) => mfKalemSatir(k, hk[i], k.aciklama || "Alacak", takip, "genel"));
    },
    degistir: (i, alan, v) => mfKalemDegistir(ekDurum.genelKalemler, i, alan, v, genelKalemCiz, genelHesaplaCanli)
  });
  M.kaydet("rehin", {
    kapId: "mfPanelRehin", sonra: () => { const t = $("#rehinKalemGovde"); return t ? (t.closest("table") || t) : null; },
    gorunur: () => mfAktifTur() === "rehin",
    satirlar: () => {
      const hk = (ekDurum.rehinSonHesap && ekDurum.rehinSonHesap.kalemler) || [];
      const takip = $("#rehin_takip_tarihi").value || $("#takip").value;
      return ekDurum.rehinKalemler.map((k,i) => mfKalemSatir(k, hk[i], k.aciklama || "Alacak", takip, "genel"));
    },
    degistir: (i, alan, v) => mfKalemDegistir(ekDurum.rehinKalemler, i, alan, v, rehinKalemCiz, rehinHesaplaCanli)
  });
}
setTimeout(mfAdaptorleriKur, 300);
setInterval(() => { if(window.UYAP_MANUEL_FAIZ) window.UYAP_MANUEL_FAIZ.yenile(); }, 1200);

</script>
<script>
window.TT_ORTAM = "masaustu";
/* Takip Talebi Şablon Önizlemesi + Gemini XML / Örnek Şablonu Kontrolü (Masaüstü v1.8.0 & Mobil PWA v10) */
(function (root) {
  "use strict";
  var ORTAM = root.TT_ORTAM === "masaustu" ? "masaustu" : "mobil";
  var LS_GEMINI = "uyap_pwa_gemini_key_v1";
  var MODELLER = ["gemini-flash-lite-latest", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-latest", "gemini-3-flash-preview"];
  var son = null; // {xml, tur, veri}
  var sayac = 0;

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function tl(n) { n = Number(n) || 0; return n.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function attr(el, a) { return el ? (el.getAttribute(a) || "") : ""; }
  function ilk(el, sel) { return el ? el.querySelector(sel) : null; }

  var ORNEKLER = {
    "10": "Örnek No: 10 (Kambiyo Senetlerine Mahsus Haciz Yoluyla Takip Talebi)",
    "7": "Örnek No: 7 (İlamsız Takipte Ödeme Emri — Genel Haciz Yoluyla Takip Talebi)",
    "4-5": "Örnek No: 4-5 (İlamlı İcra Takip Talebi)",
    "13": "Örnek No: 13 (Adi Kira ve Hasılat Kiraları İçin Takip Talebi — Haciz ve Tahliye)",
    "14": "Örnek No: 14 (Yazılı Sözleşme İle Kiralanan Taşınmazların Tahliyesi İçin Takip Talebi)",
    "6": "Örnek No: 6 (Rehnin / İpoteğin Paraya Çevrilmesi Yolu İle İlamlı Takipte İcra Emri)",
    "9": "Örnek No: 9 (İpoteğin Paraya Çevrilmesi Yolu İle Takipte Ödeme Emri)",
    "8": "Örnek No: 8 (Taşınır Rehninin Paraya Çevrilmesi Yolu İle Takipte Ödeme Emri)"
  };
  var YOLLAR = {
    "10": "Kambiyo senetlerine mahsus haciz yolu (İİK m.167 vd.)",
    "7": "İlamsız icra — genel haciz yolu (İİK m.42 vd.)",
    "4-5": "İlamlı icra — ilamların icrası (İİK m.32 vd.)",
    "13": "Adi kira / hasılat kirası — haciz ve tahliye (İİK m.269 vd.)",
    "14": "Yazılı tahliye taahhüdüne dayalı tahliye (İİK m.272 vd.)",
    "6": "Rehnin paraya çevrilmesi yolu ile ilamlı takip (İİK m.149, 150/h)",
    "9": "İpoteğin paraya çevrilmesi yolu ile ilamsız takip (İİK m.148 vd.)",
    "8": "Taşınır rehninin paraya çevrilmesi yolu ile ilamsız takip (İİK m.145 vd.)"
  };

  function ornekBelirle(d) {
    var tt = attr(d, "takipTuru"), ty = attr(d, "takipYolu"), ts = attr(d, "takipSekli");
    if (tt === "0" && ty === "3") return "6";
    if (tt === "0") return "4-5";
    if (ty === "2") return ts === "1" ? "8" : "9";
    if (ty === "3") return "10";
    if (ty === "4") return ts === "1" ? "13" : "14";
    if (ty === "0") return "7";
    return "?";
  }

  function tarafBilgi(t) {
    var kk = ilk(t, "kisiKurumBilgileri");
    var kisi = kk ? ilk(kk, "kisiTumBilgileri") : null;
    var kurum = kk ? ilk(kk, "kurum") : null;
    var adr = kk ? kk.querySelector("adres") : null;
    var kimlik = attr(kisi, "tcKimlikNo") || attr(kurum, "vergiNo") || "";
    var adres = [attr(adr, "adres"), attr(adr, "ilce"), attr(adr, "il")].filter(Boolean).join(" ");
    return { ad: attr(kk, "ad") || [attr(kisi, "adi"), attr(kisi, "soyadi")].filter(Boolean).join(" "), kimlik: kimlik, kurum: !!kurum, adres: adres, iban: attr(ilk(t, "iban"), "no") };
  }

  function cozumle(xml, tur) {
    var doc = new DOMParser().parseFromString(xml, "application/xml");
    if (doc.querySelector("parsererror")) throw new Error("XML çözümlenemedi");
    var d = doc.querySelector("dosya");
    if (!d) throw new Error("XML içinde <dosya> yok");
    var v = { tur: tur || "", kodlar: { takipTuru: attr(d, "takipTuru"), takipYolu: attr(d, "takipYolu"), takipSekli: attr(d, "takipSekli"), mahiyetKodu: attr(d, "mahiyetKodu") },
      talep: attr(d, "alacaklininTalepEttigiHak"), aciklama48: attr(d, "aciklama48e9"), belirleyici: attr(d, "dosyaBelirleyicisi"), rehinKonu: attr(d, "rehinIpotek15Aciklama") };
    v.ornek = ornekBelirle(d);
    v.ornekBaslik = ORNEKLER[v.ornek] || "Örnek belirlenemedi";
    var vekiller = [], bvekiller = [];
    Array.prototype.forEach.call(d.children, function (c) {
      if (c.tagName !== "VekilKisi") return;
      var vk = ilk(c, "vekil"), k = ilk(c, "kisiTumBilgileri"), a = ilk(c, "adres");
      var o = { ad: [attr(k, "adi"), attr(k, "soyadi")].filter(Boolean).join(" "), tc: attr(k, "tcKimlikNo"), buro: attr(vk, "avukatlikBuroAdi"), adres: [attr(a, "adres"), attr(a, "ilce"), attr(a, "il")].filter(Boolean).join(" ") };
      if (attr(vk, "borcluVekiliMi") === "E") bvekiller.push(o); else vekiller.push(o);
    });
    v.vekiller = vekiller; v.borcluVekilleri = bvekiller;
    v.alacaklilar = []; v.borclular = []; v.digerTaraflar = [];
    Array.prototype.forEach.call(d.querySelectorAll(":scope > taraf"), function (t) {
      var rol = (attr(ilk(t, "rolTur"), "Rol") || "").toLocaleUpperCase("tr-TR");
      var b = tarafBilgi(t);
      if (rol.indexOf("ALACAKLI") >= 0) v.alacaklilar.push(b);
      else if (rol.indexOf("BOR") === 0) v.borclular.push(b);
      else { b.rol = rol; v.digerTaraflar.push(b); }
    });
    v.kalemler = [];
    Array.prototype.forEach.call(d.querySelectorAll("alacakKalemi"), function (k) {
      var f = ilk(k, "faiz");
      v.kalemler.push({ ad: attr(k, "alacakKalemAdi"), aciklama: attr(k, "alacakKalemKodAciklama"), kod: attr(k, "alacakKalemKod"), kodTuru: attr(k, "alacakKalemKodTuru"),
        tutar: parseFloat(attr(k, "alacakKalemTutar")) || 0, para: attr(k, "tutarAdi") || "TL",
        faizOran: attr(f, "faizOran"), faizTip: attr(f, "faizTipKodAciklama"), faizBaslangic: attr(f, "baslangicTarihi") });
    });
    v.toplam = v.kalemler.reduce(function (s, k) { return s + k.tutar; }, 0);
    if (d.querySelector("ilam")) {
      var paraKodlari132 = {PRBRMTL:"TL",PRBRMEUR:"EUR",PRBRMUSD:"USD",PRBRMGBP:"GBP",PRBRMCHF:"CHF"};
      var xmlKalem132 = d.querySelectorAll("alacakKalemi");
      var grup132 = {}, varDoviz132 = false;
      Array.prototype.forEach.call(xmlKalem132, function (k, i) {
        var p = paraKodlari132[attr(k,"tutarTur")] || (attr(k,"tutarAdi") || "TL").split(" ")[0];
        if (["EUR","USD","GBP","CHF"].indexOf(p)>=0) varDoviz132 = true;
        if (!grup132[p]) grup132[p] = {ana:0,faiz:0,toplam:0};
        var miktar = parseFloat(attr(k,"alacakKalemTutar")) || 0;
        grup132[p][attr(k,"alacakKalemKod")==="7182" ? "faiz" : "ana"] += miktar;
        grup132[p].toplam += miktar;
        v.kalemler[i].para = attr(k,"tutarAdi") || p;
      });
      if (varDoviz132) {
        v.paraGruplari = grup132;
        var anahtar132 = Object.keys(grup132);
        var yaz132 = function(alan){return anahtar132.map(function(p){return tl(grup132[p][alan])+" "+p;}).join(" + ");};
        v.paraToplamlari = {ana:yaz132("ana"),faiz:yaz132("faiz"),toplam:yaz132("toplam")};
      }
    }
    var dayanak = [], senet = ilk(d, "senet"), cekEl = ilk(d, "cek"), ilam = ilk(d, "ilam"), kontrat = ilk(d, "kontrat"), diger = ilk(d, "digerAlacak");
    v.dayanakTuru = "";
    if (cekEl) {
      v.dayanakTuru = "cek";
      dayanak.push("Çek" + (attr(cekEl, "seriNo") ? " Seri No: " + attr(cekEl, "seriNo") : "") + " · Keşide: " + (attr(cekEl, "kesideTarihi") || "—") + " · İbraz: " + (attr(cekEl, "ibrazTarihi") || "—")
        + " · Çek tutarı: " + tl(attr(cekEl, "tutar")) + " " + (attr(cekEl, "tutarTurAciklama") || "TL").split(" ")[0] + (attr(cekEl, "bankaAdi") ? " · Banka: " + attr(cekEl, "bankaAdi") : ""));
    }
    if (senet) {
      var acik = v.kalemler.map(function (k) { return k.aciklama; }).join(" ");
      var cek = tur === "cek" || /çek/i.test(acik);
      v.dayanakTuru = cek ? "cek" : "bono";
      dayanak.push((cek ? "Çek" : (tur === "adi" ? "Adi Senet" : "Bono")) + " · Tanzim: " + (attr(senet, "tanzimTarihi") || "—") + " · Vade: " + (attr(senet, "vadeTarihi") || "—")
        + " · Senet tutarı: " + tl(attr(senet, "belgeninTutari")) + " " + (attr(senet, "tutarAdi") || "TL").split(" ")[0]);
    }
    if (ilam) {
      v.dayanakTuru = "ilam";
      dayanak.push("İlam: " + (attr(ilam, "ilamiVerenMahkeme") || "—") + " · " + attr(ilam, "ilamDosyaNoYil") + "/" + attr(ilam, "ilamDosyaSira") + " E. · "
        + attr(ilam, "ilamKararNoYil") + "/" + attr(ilam, "ilamKararSira") + " K. · İlam tarihi: " + (attr(ilam, "ilamTarihi") || "—")
        + (attr(ilam, "ilamAciklama") ? " · " + attr(ilam, "ilamAciklama") : ""));
    }
    if (kontrat) {
      v.dayanakTuru = "kira";
      var tas = ilk(d, "kontratKefil > adres");
      dayanak.push("Kira sözleşmesi: " + (attr(kontrat, "aciklama") || "—") + (attr(tas, "adres") ? " · Kiralanan: " + attr(tas, "adres") : ""));
    }
    if (diger) {
      v.dayanakTuru = v.dayanakTuru || "diger";
      dayanak.push((attr(diger, "digerAlacakAciklama") || "Dayanak belge") + (attr(diger, "alacakNo") ? " No: " + attr(diger, "alacakNo") : "") + " · Tarih: " + (attr(diger, "tarih") || "—") + " · Tutar: " + tl(attr(diger, "tutar")) + " TL");
    }
    if (!dayanak.length && v.talep) dayanak.push(v.talep);
    v.dayanak = dayanak;
    if (v.ornek === "4-5" && /nafaka/i.test(v.belirleyici + v.aciklama48 + v.talep)) v.altTur = "Nafaka İlamı";
    if (v.ornek === "7" && (v.kodlar.mahiyetKodu === "9009" || /nafaka/i.test(v.belirleyici + v.aciklama48))) v.altTur = "Nafaka Ara Karar (İlamsız)";
    if (v.ornek === "7" && /kira/i.test(v.belirleyici)) v.altTur = "Kira Alacağı — Sadece Haciz";
    if (v.ornek === "7" && tur === "adi") v.altTur = "Adi Senet";
    if (v.ornek === "10") v.altTur = v.dayanakTuru === "cek" ? "Çek" : "Bono";
    return v;
  }

  function tarafSatir(b, i, etiket) {
    return "<div><b>" + etiket + (i != null ? " " + (i + 1) : "") + ":</b> <span class=\"ttIsim\" style=\"font-weight:800;font-size:1.16em;color:#0f2a52\">" + esc(b.ad || "—") + "</span>" + " · " + (b.kurum ? "VKN" : "T.C.") + ": " + esc(b.kimlik || "—") + "<br><span class=\"ttAdres\">Adres: " + esc(b.adres || "—") + "</span></div>";
  }

  function bentler(v) {
    var al = v.alacaklilar.map(function (b, i) { return tarafSatir(b, v.alacaklilar.length > 1 ? i : null, "Alacaklı"); }).join("");
    al += v.vekiller.map(function (w) { return "<div><b>Vekili:</b> <span class=\"ttIsim\" style=\"font-weight:800;font-size:1.14em;color:#0f2a52\">Av. " + esc(w.ad || "—") + "</span>" + (w.tc ? " · T.C.: " + esc(w.tc) : "") + (w.buro ? " · " + esc(w.buro) : "") + "<br><span class=\"ttAdres\">Adres: " + esc(w.adres || "—") + "</span></div>"; }).join("");
    var boEtiket = (v.kodlar && v.kodlar.mahiyetKodu === "4045") ? "Borçlu (Davalı)" : "Borçlu";
    var bo = v.borclular.map(function (b, i) { return tarafSatir(b, v.borclular.length > 1 ? i : null, boEtiket); }).join("");
    bo += v.borcluVekilleri.map(function (w) { return "<div><b>Borçlu Vekili (Tebligat K. m. 11 — Tebligat Vekile Çıkar):</b> <span class=\"ttIsim\" style=\"font-weight:800;font-size:1.14em;color:#0f2a52\">Av. " + esc(w.ad || "—") + "</span>" + (w.adres ? "<br><span class=\'ttAdres\'>Adres: " + esc(w.adres) + "</span>" : "") + "</div>"; }).join("");
    bo += v.digerTaraflar.map(function (b) { return tarafSatir(b, null, b.rol || "Diğer Taraf"); }).join("");
    bo += v.borcluVekilleri.length
      ? "<div style=\"margin-top:4px;padding:4px 8px;background:#e8eefc;border-left:4px solid #1e3a8a\"><b>Tebligat Muhatabı: Borçlu Vekili Av. " + v.borcluVekilleri.map(function (w) { return esc(String(w.ad || "—").replace(/^Av\.?\s*/i, "")); }).join(", Av. ") + " (Tebligat K. m. 11)</b></div>"
      : "<div style=\"margin-top:4px;padding:4px 8px;background:#f7f5f0;border-left:4px solid #888\"><b>Tebligat Muhatabı: Doğrudan Borçlu</b></div>";
    var kal = v.kalemler.length ? "<table class=\"ttKalem\"><thead><tr><th>Alacak Kalemi</th><th>Kod</th><th>Tutar</th><th>Faiz / Başlangıç</th></tr></thead><tbody>"
      + v.kalemler.map(function (k) { return "<tr><td>" + esc(k.ad) + (function () {
        var ac = k.aciklama || "";
        if (ac.indexOf("(netten hesaplanmıştır)") >= 0) {
          var kalan = ac.split("(netten hesaplanmıştır)").join("").trim();
          return (kalan && kalan !== k.ad ? " <small>(" + esc(kalan) + ")</small>" : "") + " <b>(netten hesaplanmıştır)</b>";
        }
        return ac && ac !== k.ad ? " <small>(" + esc(ac) + ")</small>" : "";
      })() + "</td><td>" + esc(k.kod) + "</td><td class=\"ttSag\">" + tl(k.tutar) + " " + esc((k.para || "TL").split(" ")[0]) + "</td><td>" + esc([k.faizTip, k.faizOran ? "%" + k.faizOran : "", k.faizBaslangic].filter(Boolean).join(" · ") || "—") + "</td></tr>"; }).join("")
      + (v.paraToplamlari ? ('</tbody><tfoot>' + Object.keys(v.paraGruplari).map(function(p){var g=v.paraGruplari[p];return '<tr data-para="'+esc(p)+'"><td colspan="2"><b>'+esc(p)+' toplamı</b> · Anapara: '+tl(g.ana)+' '+esc(p)+' · İşlemiş Faiz: '+tl(g.faiz)+' '+esc(p)+'</td><td class="ttSag"><b>'+tl(g.toplam)+' '+esc(p)+'</b></td><td></td></tr>';}).join('')) : ("</tbody><tfoot><tr><td colspan=\"2\"><b>Kalemler Toplamı (Anapara + İşlemiş Faiz)</b></td><td class=\"ttSag\"><b>" + tl(v.toplam) + "</b></td><td></td></tr>" + (function () { var fz = v.kalemler.filter(function (k) { return k.kod === "7182"; }).reduce(function (s, k) { return s + k.tutar; }, 0); return "<tr><td colspan=\"2\">Anapara: " + tl(v.toplam - fz) + " TL · İşlemiş Faiz: " + tl(fz) + " TL</td><td class=\"ttSag\"><b>Genel Toplam: " + tl(v.toplam) + " TL</b></td><td></td></tr>"; })()))
      + "</tfoot></table>"
      : "<div>Para alacağı kalemi bulunmamaktadır" + (v.ornek === "14" ? " (yalnızca tahliye talebi)." : ".") + "</div>";
    var ibanlar = v.alacaklilar.map(function (b) { return b.iban; }).filter(Boolean);
    var kod = "takipTuru=" + v.kodlar.takipTuru + ", takipYolu=" + v.kodlar.takipYolu + ", takipSekli=" + v.kodlar.takipSekli + (v.kodlar.mahiyetKodu ? ", mahiyetKodu=" + v.kodlar.mahiyetKodu : "");
    return [
      ["1", "Alacaklının ve varsa kanuni temsilcisinin ve vekilinin adı, soyadı, T.C./vergi kimlik numarası ve adresi", al || "—"],
      ["2", "Borçlunun ve varsa kanuni temsilcisinin adı, soyadı, T.C./vergi kimlik numarası ve adresi", bo || "—"],
      ["3", "Alacağın veya istenen teminatın Türk parasıyla tutarı ve faizli alacaklarda faizin miktarı ile işlemeye başladığı gün", kal],
      ["4", "Senet, senet yoksa borcun sebebi", v.dayanak.map(esc).join("<br>") || "—"],
      ["5", "Rehin / ipotek konusu ve takip yollarından hangisinin seçildiği", (v.rehinKonu ? "<div style='margin-bottom:4px;padding:4px 8px;background:#eef6ff;border-left:4px solid #1e3a8a'><b>Rehin / İpotek Konusu:</b> " + esc(v.rehinKonu) + "</div>" : "") + "<b>" + esc(v.ornekBaslik) + "</b><br>" + esc(YOLLAR[v.ornek] || "") + (v.altTur ? " · " + esc(v.altTur) : "")],
      ["6", "Alacaklının tahsilatta kullanılacak banka hesap numarası (IBAN)", ibanlar.length ? ibanlar.map(esc).join("<br>") : "XML'de IBAN belirtilmemiş"],
      ["7", "Alacaklının talep ettiği hak", esc(v.talep || "—")],
      ["8", "Takip şekline ilişkin açıklama (48/9)", esc(v.aciklama48 || "—")],
      ["9", "UYAP XML teknik kodları", "<code>" + esc(kod) + "</code>"]
    ];
  }

  function kartHtml(v) {
    var rows = bentler(v).map(function (r) { return "<tr><td class=\"ttNo\">" + r[0] + "</td><td class=\"ttBent\">" + r[1] + "</td><td class=\"ttIcerik\">" + r[2] + "</td></tr>"; }).join("");
    return "<div class=\"ttKart\" id=\"ttKart\">"
      + "<div class=\"ttUst\"><div><div class=\"ttKucukBaslik\">İCRA TAKİP TALEBİ — RESMÎ ŞABLON ÖNİZLEMESİ</div><div class=\"ttOrnek\">" + esc(v.ornekBaslik) + "</div></div>"
      + "<div class=\"ttDugmeler\"><button type=\"button\" class=\"ttBtn\" onclick=\"TTOnizleme.yazdir()\">🖨️ Yazdır / PDF</button>"
      + "<button type=\"button\" class=\"ttBtn\" onclick=\"TTOnizleme.wordIndir()\">📄 Word İndir</button>"
      + "<button type=\"button\" class=\"ttBtn\" onclick=\"TTOnizleme.pdfIndir()\">📕 PDF İndir</button>"
      + "<button type=\"button\" class=\"ttBtn\" onclick=\"TTOnizleme.tekrarKontrol()\">🤖 Gemini ile Tekrar Kontrol Et</button></div></div>"
      + "<div class=\"ttKodlar\">UYAP: takipTuru=" + esc(v.kodlar.takipTuru) + " · takipYolu=" + esc(v.kodlar.takipYolu) + " · takipSekli=" + esc(v.kodlar.takipSekli) + (v.kodlar.mahiyetKodu ? " · mahiyetKodu=" + esc(v.kodlar.mahiyetKodu) : "") + "</div>"
      + "<div class=\"ttTabloSar\"><table class=\"ttTablo\"><tbody>" + rows + "</tbody></table></div>"
      + "<div class=\"ttNot\">Bu önizleme, oluşturulan UYAP XML içeriğinden üretilmiştir. UYAP'a yüklemeden önce bilgileri kontrol ediniz.</div>"
      + "<div class=\"ttGemini\" id=\"ttGemini\"></div></div>";
  }

  var CSS = ".ttKart{margin:14px 0;background:#f2f6fb;border:1.5px solid #d6e4f2;border-radius:12px;padding:14px;color:#1f2d3d;font-size:13.5px}"
    + ".ttUst{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:flex-start;border-bottom:2px solid #2c5d8f;padding-bottom:8px}"
    + ".ttKucukBaslik{font-size:11.5px;letter-spacing:.06em;color:#2c5d8f;font-weight:700}.ttOrnek{font-size:16px;font-weight:800;color:#224b75;margin-top:2px}"
    + ".ttDugmeler{display:flex;gap:6px;flex-wrap:wrap}.ttBtn{background:#fff;border:1.5px solid #2c5d8f;color:#2c5d8f;border-radius:8px;padding:7px 11px;font:inherit;font-weight:600;cursor:pointer}"
    + ".ttKodlar{font-size:12px;color:#4a6278;margin:6px 0}.ttTabloSar{overflow-x:auto}.ttTablo{width:100%;border-collapse:collapse;background:#fff}"
    + ".ttTablo td{border:1px solid #d6e4f2;padding:7px 8px;vertical-align:top}.ttNo{width:26px;text-align:center;font-weight:800;color:#2c5d8f;background:#eaf2fb}"
    + ".ttBent{width:30%;font-weight:600;color:#224b75;background:#f7fbff}.ttAdres{color:#4a6278}"
    + ".ttKalem{width:100%;border-collapse:collapse;font-size:12.5px}.ttKalem th{background:#eaf2fb;color:#1f4973;text-align:left}.ttKalem th,.ttKalem td{border:1px solid #d6e4f2;padding:4px 6px}.ttSag{text-align:right;white-space:nowrap}"
    + ".ttNot{font-size:11.5px;color:#5b7186;margin-top:6px}.ttGemini{margin-top:10px}"
    + ".ttBan{border-radius:10px;padding:12px 14px;font-size:13.5px;border:2px solid}.ttBan b.ttBas{display:block;font-size:15px;margin-bottom:4px}.ttBan ul{margin:6px 0 0 18px;padding:0}"
    + ".ttBekle{background:#eaf2fb;border-color:#9fc0e0;color:#224b75}.ttOk{background:#e6f4ec;border-color:#1f7a4d;color:#14532d}.ttKotu{background:#fdecea;border-color:#b42318;color:#7a1610}"
    + ".ttBilgi{background:#fff7e6;border-color:#e0a526;color:#7a4b00}"
    + ".ttSpin{display:inline-block;width:13px;height:13px;border:2px solid #9fc0e0;border-top-color:#2c5d8f;border-radius:50%;animation:ttDon .8s linear infinite;vertical-align:-2px;margin-right:6px}@keyframes ttDon{to{transform:rotate(360deg)}}"
    + "@media (max-width:600px){.ttOrnek{font-size:14.5px}.ttKart{padding:10px}.ttTablo,.ttTablo>tbody,.ttTablo>tbody>tr,.ttTablo>tbody>tr>td{display:block;width:auto!important}.ttTablo>tbody>tr{border:1px solid #d6e4f2;margin-bottom:6px;background:#fff}.ttTablo>tbody>tr>td{border:none}.ttNo{text-align:left;padding-bottom:0!important}.ttBent{padding-top:2px!important;padding-bottom:4px!important}.ttKalem{font-size:11.5px}.ttKalem th,.ttKalem td{padding:3px 4px}.ttSag{white-space:normal}}"
    + "@media print{body *{visibility:hidden}.ttKart,.ttKart *{visibility:visible}.ttKart{position:absolute;left:0;top:0;width:100%}.ttDugmeler,.ttGemini{display:none!important}}";

  function cssEkle() { if (document.getElementById("ttStil")) return; var s = document.createElement("style"); s.id = "ttStil"; s.textContent = CSS; document.head.appendChild(s); }

  function hedefKap(hedef) {
    if (hedef && typeof hedef !== "string") return hedef;
    return document.querySelector(hedef || (ORTAM === "mobil" ? "#sonucAlani" : "#sonuc"));
  }

  function goster(xml, tur, hedef) {
    try {
      cssEkle();
      var kap = hedefKap(hedef);
      if (!kap || !xml) return null;
      var v = cozumle(xml, tur);
      son = { xml: xml, tur: tur || "", veri: v };
      try {
        if (window.UYAP_V129 && v && v.alacaklilar && v.alacaklilar.length) {
          window.UYAP_V129.arsivEkle({
            takip_turu: tur || v.ornek || "",
            alacakli: { ad: v.alacaklilar[0].ad || "", tc_vkn: v.alacaklilar[0].kimlik || "", adres: v.alacaklilar[0].adres || "" },
            alacaklilar: v.alacaklilar.map(function (a) { return { ad: a.ad || "", tc_vkn: a.kimlik || "", adres: a.adres || "" }; }),
            alacakli_vekili: (v.vekiller && v.vekiller[0] && v.vekiller[0].ad) || "",
            borclular: (v.borclular || []).map(function (b) { return { ad: b.ad || "", tc_vkn: b.kimlik || "", adres: b.adres || "" }; }),
            borclu_vekili: (v.borcluVekilleri && v.borcluVekilleri[0] && v.borcluVekilleri[0].ad) || "",
            toplam_alacak: v.paraToplamlari ? v.paraGruplari[Object.keys(v.paraGruplari)[0]].toplam : (v.toplam || 0),
            para_birimi: v.paraToplamlari ? Object.keys(v.paraGruplari)[0] : "TL",
            para_toplamlari: v.paraToplamlari ? v.paraToplamlari.toplam : "",
            dayanak: (function () {
              var dd = new DOMParser().parseFromString(xml, "application/xml");
              var cc = dd.getElementsByTagName("cek"), bb = dd.getElementsByTagName("bono");
              if (cc.length && window.UYAP_V137) return window.UYAP_V137.mevcutCekler(xml).map(function(c){return (c.seri_kodu?c.seri_kodu+" ":"")+c.cek_no;}).join(", ");
              return "";
            })(),
            cekler: (new DOMParser().parseFromString(xml, "application/xml")).getElementsByTagName("cek").length && window.UYAP_V137 ? window.UYAP_V137.mevcutCekler(xml) : [],
            zamanasimi_karari: window.UYAP_V140 ? window.UYAP_V140.arsivKarari(String(tur || "")) : null,
            ilama_dayali: /ilam/i.test(String(tur || "")),
            kalemler: Array.prototype.map.call((new DOMParser().parseFromString(xml, "application/xml")).getElementsByTagName("alacakKalemi"), function (a) {
              return { kod: a.getAttribute("alacakKalemKod") || "", kod_turu: a.getAttribute("alacakKalemKodTuru") || "", ad: a.getAttribute("alacakKalemAdi") || "", tutar: a.getAttribute("alacakKalemTutar") || "", para: a.getAttribute("tutarAdi") || "", aciklama: a.getAttribute("alacakKalemKodAciklama") || "" };
            }),
            ihtiyati_haciz_talebi: window.UYAP_V129.ihtiyatiHacizSecimi()
          });
        }
      } catch (_e) {}
      kap.style.display = "block";
      var eski = kap.querySelector(".ttKart"); if (eski) eski.remove();
      kap.insertAdjacentHTML("beforeend", kartHtml(v));
      kontrol(++sayac);
      return v;
    } catch (e) { try { console.warn("Takip talebi önizleme:", e.message); } catch (_) {} return null; }
  }

  function banner(html) { var g = document.getElementById("ttGemini"); if (g) g.innerHTML = html; }
  function liste(a) { return (a && a.length) ? "<ul>" + a.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>" : ""; }

  function istem(v, xml) {
    var xmlMetin = xml.length <= 30000 ? xml : xml.slice(0, 30000) + "\n<!-- (XML 30 KB üzeri; kısaltıldı) -->";
    var ozet = {
      secilen_ornek: "Örnek " + v.ornek, resmi_baslik: v.ornekBaslik, alt_tur: v.altTur || "", aktif_sekme: v.tur, uyap_kodlari: v.kodlar,
      alacaklilar: v.alacaklilar, vekiller: v.vekiller, borclular: v.borclular, borclu_vekilleri: v.borcluVekilleri,
      alacak_kalemleri: v.kalemler, kalemler_toplami: v.paraToplamlari ? v.paraToplamlari.toplam : v.toplam, dayanak: v.dayanak, talep_metni: v.talep, aciklama48e9: v.aciklama48
    };
    return "Sen Türk icra hukuku (İİK) ve UYAP XML konusunda uzman bir denetçisin. Aşağıda bir icra takibinin 'Takip Talebi Önizlemesi' (yapılandırılmış) ve oluşturulan UYAP XML verilmiştir.\n"
      + "GÖREV 1 — TAKİP TALEBİ ŞABLONU / ÖRNEK NUMARASI KONTROLÜ (EN ÖNEMLİ): Seçilen Örnek şablonunun dayanak belgeye ve alacağa hukuken uygun olup olmadığını denetle; yanlış takip talebi şablonuyla UYAP'a gitmesini önle.\n"
      + "Kurallar: Bono/Çek (kambiyo senedi) => Örnek 10 (takipTuru=1, takipYolu=3, takipSekli=0). Adi senet, fatura, sözleşme, genel alacak, kira alacağı sadece haciz, tedbir nafakası ara kararı (ilamsız) => Örnek 7 (takipTuru=1, takipYolu=0, takipSekli=0). Mahkeme ilamı, nafaka ilamı => Örnek 4-5 ilamlı icra (takipTuru=0, takipYolu=1, takipSekli=0). Kira temerrüdü nedeniyle haciz VE tahliye => Örnek 13 (takipTuru=1, takipYolu=4, takipSekli=1). Yazılı tahliye taahhüdüne dayalı sadece tahliye => Örnek 14 (takipTuru=1, takipYolu=4, takipSekli=0).\n"
      + "Örnekler: Bono/Çek Örnek 7 olarak gönderilmişse; ilam ilamsız Örnek 7 olarak gönderilmişse; haciz+tahliye istenen kira Örnek 13 yerine başka şablonla gönderilmişse; önizlemedeki seçilen Örnek ile XML kodlarının gösterdiği Örnek farklıysa => ornek_uyumlu=false ve onay=false.\n"
      + "GÖREV 2 — UYAP XML TEKNİK KOD VE TUTAR UYUMU: takipTuru, takipYolu, takipSekli, alacakKalemKod, taraf rolleri (alacaklı/borçlu/vekil), tutarlar, para birimi ve faiz türü önizleme ile uyumlu mu?\n"
      + "GÖREV 3 — EKSİK / KRİTİK ALAN: Zorunlu alan eksiklerini bildir (TC/VKN, ilamda mahkeme/esas/karar, vade, tutar vb.). Küçük/önemsiz eksikler tek başına onayı engellemesin; bunları uyarilar listesine yaz.\n"
      + "Not: Test/örnek kimlik numaraları sorun değildir. Yalnızca JSON döndür, şu şemada:\n"
      + '{"onay": true, "secilen_ornek": "Örnek 10", "onerilen_ornek": "Örnek 10", "ornek_uyumlu": true, "ozet": "...", "uyarilar": ["..."], "kontroller": ["..."]}\n\n'
      + "TAKİP TALEBİ ÖNİZLEMESİ:\n" + JSON.stringify(ozet, null, 1) + "\n\nUYAP XML:\n" + xmlMetin;
  }

  function jsonCoz(txt) {
    txt = String(txt || "").trim();
    var cit = String.fromCharCode(96).repeat(3);
    if (txt.indexOf(cit) === 0) txt = txt.slice(3).replace(/^json\s*/i, "");
    if (txt.lastIndexOf(cit) === txt.length - 3) txt = txt.slice(0, -3);
    try { return JSON.parse(txt.trim()); } catch (e) {
      var a = txt.indexOf("{"), b = txt.lastIndexOf("}");
      if (a >= 0 && b > a) return JSON.parse(txt.slice(a, b + 1));
      throw e;
    }
  }

  function dogrula(j) {
    j = j || {};
    var b = function (x) { return x === true || x === "true"; };
    return { onay: b(j.onay), ornek_uyumlu: b(j.ornek_uyumlu), secilen_ornek: String(j.secilen_ornek || ""), onerilen_ornek: String(j.onerilen_ornek || ""),
      ozet: String(j.ozet || ""), uyarilar: Array.isArray(j.uyarilar) ? j.uyarilar.map(String) : [], kontroller: Array.isArray(j.kontroller) ? j.kontroller.map(String) : [] };
  }

  async function geminiDogrudan(v, xml) {
    var key = ""; try { key = (localStorage.getItem(LS_GEMINI) || "").trim(); } catch (e) {}
    if (!key) return { ok: true, anahtar_yok: true };
    var govde = { contents: [{ role: "user", parts: [{ text: istem(v, xml) }] }], generationConfig: { temperature: 0, responseMimeType: "application/json" } };
    var sonHata = "";
    for (var i = 0; i < MODELLER.length; i++) {
      var m = MODELLER[i];
      try {
        var r = await fetch("https://generativelanguage.googleapis.com/v1beta/models/" + m + ":generateContent", { method: "POST", headers: { "Content-Type": "application/json", "x-goog-api-key": key }, body: JSON.stringify(govde) });
        if (r.status === 200) {
          var j = await r.json();
          var txt = ((((j.candidates || [])[0] || {}).content || {}).parts || []).map(function (p) { return p.text || ""; }).join("");
          var s = dogrula(jsonCoz(txt)); s.ok = true; s.model = m; return s;
        }
        sonHata = "HTTP " + r.status;
        if (r.status === 400 || r.status === 401 || r.status === 403) break;
      } catch (e) { sonHata = "bağlantı hatası"; }
    }
    return { ok: false, hata: "Gemini yanıt vermedi (" + sonHata + ")" };
  }

  async function geminiMasaustu(v, xml) {
    var r = await fetch("/api/xml-gemini-kontrol", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ xml: xml, tur: v.tur, onizleme: v, istem: istem(v, xml) }) });
    return await r.json();
  }

  function sonucCiz(s, v) {
    var orn = "Örnek " + v.ornek;
    if (s && s.anahtar_yok) {
      banner('<div class="ttBan ttBilgi">ℹ️ Yapay zekâ (Gemini) XML kontrolü için Ayarlar\'dan Gemini API anahtarı ekleyebilirsiniz. XML indirmeye hazırdır.</div>'); return;
    }
    if (!s || s.ok === false) {
      banner('<div class="ttBan ttBilgi">ℹ️ Yapay zekâ (Gemini) kontrolü şu an yapılamadı: ' + esc((s && s.hata) || "bilinmeyen hata") + '. XML indirmeye hazırdır. <button type="button" class="ttBtn" onclick="TTOnizleme.tekrarKontrol()">🤖 Tekrar Dene</button></div>'); return;
    }
    if (s.onay && s.ornek_uyumlu) {
      banner('<div class="ttBan ttOk" id="ttGeminiSonuc" data-durum="onay"><b class="ttBas">✅ XML ve Takip Talebi (' + esc(orn) + ') Kontrol Edilmiştir (Yapay Zekâ)</b>'
        + (s.ozet ? "<div>" + esc(s.ozet) + "</div>" : "") + liste(s.kontroller)
        + (s.uyarilar.length ? '<div style="margin-top:6px"><b>Notlar:</b>' + liste(s.uyarilar) + "</div>" : "")
        + (s.model ? '<div style="font-size:11px;margin-top:4px;opacity:.75">Model: ' + esc(s.model) + "</div>" : "") + "</div>");
    } else {
      banner('<div class="ttBan ttKotu" id="ttGeminiSonuc" data-durum="uyari"><b class="ttBas">⚠️ Yanlış Takip Talebi Şablonu / XML Uyumsuzluğu Uyarısı (Yapay Zekâ)</b>'
        + "<div><b>Seçilen:</b> " + esc(s.secilen_ornek || orn) + " &nbsp;·&nbsp; <b>Önerilen:</b> " + esc(s.onerilen_ornek || "—") + " &nbsp;·&nbsp; <b>Örnek uyumu:</b> " + (s.ornek_uyumlu ? "Uyumlu" : "UYUMSUZ") + "</div>"
        + (s.ozet ? "<div>" + esc(s.ozet) + "</div>" : "") + liste(s.uyarilar) + liste(s.kontroller) + "</div>");
    }
  }

  async function kontrol(no) {
    if (!son) return;
    var benim = no || ++sayac;
    banner('<div class="ttBan ttBekle"><span class="ttSpin"></span>⏳ Takip Talebi şablonu ve XML, Yapay Zekâ (Gemini) ile kontrol ediliyor...</div>');
    var s;
    try { s = ORTAM === "masaustu" ? await geminiMasaustu(son.veri, son.xml) : await geminiDogrudan(son.veri, son.xml); }
    catch (e) { s = { ok: false, hata: e.message }; }
    if (benim !== sayac) return;
    sonucCiz(s, son.veri);
    root.TTOnizleme.sonGemini = s;
  }


  // ==================== v1.18.0 / Mobil v18: Takip Talebi şablonunu Word / PDF olarak indir ====================
  function ttDosyaAdi(uzanti) {
    var v = (son && son.veri) || {};
    var no = String(v.ornek || "X").replace(/[^0-9A-Za-z\-]/g, "");
    var d = new Date();
    var t = String(d.getDate()).padStart(2, "0") + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + d.getFullYear();
    return "Takip_Talebi_Ornek_" + no + "_" + t + "." + uzanti;
  }
  function ttIndirBlob(blob, ad) {
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url; a.download = ad; a.style.display = "none";
    document.body.appendChild(a); a.click();
    setTimeout(function () { try { document.body.removeChild(a); } catch (e) {} URL.revokeObjectURL(url); }, 4000);
  }
  function ttBelgeGovde() {
    var k = document.getElementById("ttKart"); if (!k) return "";
    var c = k.cloneNode(true);
    [".ttDugmeler", ".ttGemini"].forEach(function (s) { var e = c.querySelector(s); if (e) e.remove(); });
    return c.outerHTML;
  }
  var TT_BELGE_CSS = "body{font-family:'Times New Roman',Times,serif;font-size:11pt;color:#000}"
    + "h1{font-size:14pt;text-align:center;margin:0 0 4pt}h2{font-size:12pt;text-align:center;margin:0 0 8pt}"
    + "table{border-collapse:collapse;width:100%}td,th{border:1px solid #000;padding:4pt 5pt;vertical-align:top;font-size:10.5pt}"
    + ".ttNo{width:24pt;text-align:center;font-weight:bold}.ttBent{width:30%;font-weight:bold}.ttSag{text-align:right}"
    + ".ttKodlar,.ttNot,.ttKucukBaslik{font-size:9pt;color:#333}.ttOrnek{font-size:12pt;font-weight:bold;text-align:center}"
    + ".ttTabloSar{margin-top:6pt}.ttKalem th{background:#eeeeee}";
  function wordIndir() {
    var govde = ttBelgeGovde(); if (!govde) return;
    var html = "<html xmlns:o='urn:schemas-microsoft-com:office:office' xmlns:w='urn:schemas-microsoft-com:office:word' xmlns='http://www.w3.org/TR/REC-html40'>"
      + "<head><meta charset='utf-8'><title>Takip Talebi</title>"
      + "<!--[if gte mso 9]><xml><w:WordDocument><w:View>Print</w:View><w:Zoom>100</w:Zoom></w:WordDocument></xml><![endif]-->"
      + "<style>@page { size: A4; margin: 1.8cm 1.6cm 1.8cm 1.6cm; } " + TT_BELGE_CSS + "</style></head><body>" + govde + "</body></html>";
    ttIndirBlob(new Blob(["\ufeff", html], { type: "application/msword;charset=utf-8" }), ttDosyaAdi("doc"));
  }
  function pdfYazdirPenceresi() {
    var govde = ttBelgeGovde(); if (!govde) return;
    var w = window.open("", "_blank");
    if (!w) { window.print(); return; }
    w.document.write("<!doctype html><html lang='tr'><head><meta charset='utf-8'><title>" + ttDosyaAdi("pdf").replace(/\.pdf$/, "") + "</title><style>@page{size:A4;margin:1.6cm}" + TT_BELGE_CSS + "</style></head><body>" + govde + "<p style='font-size:9pt;color:#555'>PDF olarak kaydetmek için yazdırma ekranında hedef olarak <b>PDF olarak kaydet</b> seçiniz.</p></body></html>");
    w.document.close();
    setTimeout(function () { try { w.focus(); w.print(); } catch (e) {} }, 400);
  }
  function pdfIndir() {
    var govde = ttBelgeGovde(); if (!govde) return;
    if (ORTAM === "masaustu") {
      fetch("/api/takip-talebi-pdf", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ html: govde, css: TT_BELGE_CSS, ad: ttDosyaAdi("pdf") }) })
        .then(function (r) { if (!r.ok) throw new Error("PDF " + r.status); return r.blob(); })
        .then(function (b) { ttIndirBlob(b, ttDosyaAdi("pdf")); })
        .catch(function () { pdfYazdirPenceresi(); });
      return;
    }
    pdfYazdirPenceresi();
  }

  function yazdir() {
    var k = document.getElementById("ttKart"); if (!k) return;
    var w = window.open("", "_blank");
    if (!w) { window.print(); return; }
    w.document.write("<!doctype html><html lang=\"tr\"><head><meta charset=\"utf-8\"><title>Takip Talebi Önizlemesi</title><style>" + CSS.replace(/@media print\{[\s\S]*$/, "") + "body{font-family:Arial,sans-serif;padding:16px}.ttDugmeler,.ttGemini{display:none}</style></head><body>" + k.outerHTML + "</body></html>");
    w.document.close();
    setTimeout(function () { try { w.focus(); w.print(); } catch (e) {} }, 300);
  }

  root.TTOnizleme = { goster: goster, cozumle: cozumle, tekrarKontrol: function () { kontrol(); }, yazdir: yazdir, wordIndir: wordIndir, pdfIndir: pdfIndir, istem: istem, sonGemini: null, ortam: ORTAM };
})(typeof window !== "undefined" ? window : globalThis);
</script>
<script>
(function(){
  var b=document.getElementById("birak"), k=document.getElementById("kurulumRehber");
  if(b&&k){
    var sync=function(){k.style.display=b.style.display==="none"?"none":"";};
    new MutationObserver(sync).observe(b,{attributes:true,attributeFilter:["style"]});
    sync();
  }
})();


// ==================== v1.19.0: Taraf Kimlik / MERSİS / VKN Kontrolü (tüm takip türleri) ====================
const kimlikOnayDurum = {};
const KIMLIK_KURUM_KELIME = /(LİMİTED|LIMITED|LTD|A\.?\s?Ş\.?|ANONİM|ŞTİ|ŞİRKET|KOOPERATİF|VAKFI|DERNE[KĞ]|BANKASI|HOLDİNG|SİGORTA|BELEDİYE|BAKANLI[KĞ]|MÜDÜRLÜ[KĞ]|ÜNİVERSİTE|KURUMU|TİCARET)/i;
function kimlikAlanDeger(onek, alan){ const el = girdiBul(onek + "." + alan); return el ? String(el.value || "").trim() : ""; }
function kimlikTaraflari(){
  const liste = [{onek: "alacakli", etiket: "Alacaklı"}];
  (borcluVeri || []).forEach((_, i) => liste.push({onek: "borclu" + i, etiket: "Borçlu " + (i + 1)}));
  return liste.map(t => {
    const tip = kimlikAlanDeger(t.onek, "tip") || "kisi";
    const ad = kimlikAlanDeger(t.onek, "ad");
    const kimlik = kimlikAlanDeger(t.onek, "kimlik").replace(/\s/g, "");
    const mersis = kimlikAlanDeger(t.onek, "mersis").replace(/\s/g, "");
    const kurum = tip === "kurum" || tip === "tuzel" || KIMLIK_KURUM_KELIME.test(ad) || mersis.length === 16 || (kimlik.length === 10 && tip !== "kisi");
    return Object.assign(t, {tip, ad, kimlik, mersis, vd: kimlikAlanDeger(t.onek, "vergi_dairesi"), adres: kimlikAlanDeger(t.onek, "adres"), kurum});
  });
}
function kimlikImza(t){ return [t.kurum ? "K" : "G", t.ad, t.kimlik, t.mersis, t.vd].join("|"); }
function kimlikOnayli(t){ return kimlikOnayDurum[t.onek] === kimlikImza(t); }
function kimlikRozet(t){
  if(!t.kurum){
    if(!t.kimlik) return '<span style="color:#b42318"><b>✖ T.C. Kimlik No girilmemiş</b></span>';
    return tcGecerliJs(t.kimlik) ? '<span style="color:#1f7a4d"><b>✔ T.C. Kimlik No geçerli (kontrol hanesi doğru)</b></span>' : '<span style="color:#b42318"><b>✖ T.C. Kimlik No geçersiz (11 hane ve kontrol hanesi tutmalı)</b></span>';
  }
  let r = [];
  if(!t.kimlik) r.push('<span style="color:#7a5200"><b>⚠ Vergi No girilmemiş</b></span>');
  else r.push(/^\d{10}$/.test(t.kimlik) && vknGecerliJs(t.kimlik) ? '<span style="color:#1f7a4d"><b>✔ Vergi No geçerli</b></span>' : '<span style="color:#b42318"><b>✖ Vergi No geçersiz (10 hane)</b></span>');
  if(!t.vd) r.push('<span style="color:#7a5200"><b>⚠ Vergi Dairesi girilmemiş</b></span>');
  if(!t.mersis) r.push('<span style="color:#7a5200"><b>⚠ MERSİS No girilmemiş</b></span>');
  else if(!/^\d{16}$/.test(t.mersis)) r.push('<span style="color:#b42318"><b>✖ MERSİS No 16 hane olmalı</b></span>');
  else if(t.kimlik && t.mersis.startsWith("0") && t.mersis.slice(1, 11) !== t.kimlik) r.push('<span style="color:#b42318"><b>✖ MERSİS içindeki VKN, Vergi No ile uyuşmuyor</b></span>');
  else r.push('<span style="color:#1f7a4d"><b>✔ MERSİS No 16 hane</b></span>');
  return r.join(" · ");
}
function kimlikKontrolCiz(){
  const kap = document.getElementById("tarafKimlikKontrol"); if(!kap) return;
  const aktif = document.activeElement;
  const aktifKey = aktif && aktif.dataset ? aktif.dataset.kimlikOnay : null;
  const ts = kimlikTaraflari();
  let h = '<div style="font-weight:700;color:#1e3a8a;font-size:15px;margin-bottom:4px">🔍 Taraf Kimlik / MERSİS / VKN Kontrolü</div>'
    + '<div class="kucuk" style="margin-bottom:6px">Sistem numarayı doğru okumuş olsa bile her taraf için kontrol edip teyit kutusunu işaretleyin. XML oluştururken eksik teyit varsa tekrar sorulur.</div>';
  ts.forEach(t => {
    const onay = kimlikOnayli(t);
    h += '<div style="border:1px solid '+(onay ? '#1f7a4d' : '#e0b040')+';background:'+(onay ? '#f1faf4' : '#fffdf5')+';border-radius:8px;padding:8px 10px;margin-bottom:6px">'
      + '<div><b>' + esc(t.etiket) + ':</b> ' + esc(t.ad || "—") + ' <span class="kucuk">(' + (t.kurum ? "Şirket / Tüzel Kişi" : "Gerçek Kişi") + ')</span></div>';
    if(t.kurum){
      h += '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:4px">'
        + '<label class="kucuk">Vergi No<br><input data-kimlik-alan="kimlik" data-onek="'+t.onek+'" value="'+esc(t.kimlik)+'" maxlength="11" style="width:130px"></label>'
        + '<label class="kucuk">Vergi Dairesi<br><input data-kimlik-alan="vergi_dairesi" data-onek="'+t.onek+'" value="'+esc(t.vd)+'" style="width:150px"></label>'
        + '<label class="kucuk">MERSİS No<br><input data-kimlik-alan="mersis" data-onek="'+t.onek+'" value="'+esc(t.mersis)+'" maxlength="16" style="width:170px"></label>'
        + '</div>';
    } else {
      h += '<div style="margin-top:4px"><label class="kucuk">T.C. Kimlik No<br><input data-kimlik-alan="kimlik" data-onek="'+t.onek+'" value="'+esc(t.kimlik)+'" maxlength="11" style="width:150px"></label></div>';
    }
    h += '<div class="kucuk" style="margin-top:4px">' + kimlikRozet(t) + '</div>'
      + '<label style="display:flex;gap:6px;align-items:center;margin-top:6px;font-weight:600"><input type="checkbox" data-kimlik-onay="'+t.onek+'" '+(onay ? 'checked' : '')+'> '
      + (t.kurum ? '☐ Şirketin Vergi No, Vergi Dairesi ve MERSİS bilgilerini kontrol ettim, doğrudur' : '☐ T.C. Kimlik Numarasını kontrol ettim, doğrudur').replace('☐ ', '') + '</label>'
      + '</div>';
  });
  kap.innerHTML = h;
  if(aktifKey){ const c = kap.querySelector('[data-kimlik-onay="'+aktifKey+'"]'); if(c) c.focus(); }
}
function kimlikAlanYaz(onek, alan, deger){
  const el = girdiBul(onek + "." + alan); if(!el) return;
  el.value = deger;
  el.dispatchEvent(new Event("input", {bubbles: true}));
  el.dispatchEvent(new Event("change", {bubbles: true}));
}
document.addEventListener("change", function(e){
  const t = e.target; if(!t || !t.dataset) return;
  if(t.dataset.kimlikOnay){
    const taraf = kimlikTaraflari().find(x => x.onek === t.dataset.kimlikOnay);
    if(t.checked && taraf) kimlikOnayDurum[t.dataset.kimlikOnay] = kimlikImza(taraf); else delete kimlikOnayDurum[t.dataset.kimlikOnay];
    kimlikKontrolCiz();
  }
  if(t.dataset.kimlikAlan){ kimlikAlanYaz(t.dataset.onek, t.dataset.kimlikAlan, t.value); kimlikKontrolCiz(); }
});
document.addEventListener("input", function(e){
  const t = e.target; if(!t) return;
  if(t.dataset && t.dataset.kimlikAlan) return;
  clearTimeout(window.__kimlikZaman);
  window.__kimlikZaman = setTimeout(kimlikKontrolCiz, 250);
});
document.addEventListener("change", function(e){ if(!(e.target && e.target.dataset && (e.target.dataset.kimlikOnay || e.target.dataset.kimlikAlan))) setTimeout(kimlikKontrolCiz, 100); });
function kimlikEksikTaraflar(){ return kimlikTaraflari().filter(t => !kimlikOnayli(t)); }
function kimlikTeyitModal(){
  return new Promise(resolve => {
    let m = document.getElementById("kimlikTeyitModal");
    if(!m){ m = document.createElement("div"); m.id = "kimlikTeyitModal"; document.body.appendChild(m); }
    m.style.cssText = "position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:99999;display:flex;align-items:center;justify-content:center;padding:12px";
    const satir = kimlikTaraflari().map(t => '<li style="margin:4px 0"><b>' + esc(t.etiket) + ':</b> ' + esc(t.ad || "—") + (t.kurum
      ? ' · Vergi No: <b>' + esc(t.kimlik || "—") + '</b> · Vergi Dairesi: <b>' + esc(t.vd || "—") + '</b> · MERSİS No: <b>' + esc(t.mersis || "—") + '</b>'
      : ' · T.C. Kimlik No: <b>' + esc(t.kimlik || "—") + '</b>') + (kimlikOnayli(t) ? ' <span style="color:#1f7a4d">✔ teyit edildi</span>' : ' <span style="color:#b42318">✖ teyit bekliyor</span>') + '<br><span class="kucuk">' + kimlikRozet(t) + '</span></li>').join("");
    m.innerHTML = '<div style="background:#fff;border-radius:10px;max-width:640px;width:100%;padding:16px 18px;max-height:90vh;overflow:auto;box-shadow:0 8px 30px rgba(0,0,0,.3)">'
      + '<h3 style="margin-top:0;color:#1e3a8a">🔍 Taraf Kimlik Kontrolü</h3>'
      + '<p><b>Şirketler için MERSİS / Vergi No / Vergi Dairesi, gerçek kişiler için T.C. Kimlik Numarası kontrol edildi mi?</b></p>'
      + '<ul style="padding-left:18px">' + satir + '</ul>'
      + '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px">'
      + '<button type="button" id="kimlikTeyitEvet" class="ana" style="flex:1">✓ Evet, Kontrol Ettim — XML Oluştur</button>'
      + '<button type="button" id="kimlikTeyitGeri" style="flex:1">← Geri Dön ve Düzenle</button></div></div>';
    const kapat = (sonuc) => { m.style.display = "none"; resolve(sonuc); };
    m.querySelector("#kimlikTeyitEvet").onclick = () => { kimlikTaraflari().forEach(t => kimlikOnayDurum[t.onek] = kimlikImza(t)); kimlikKontrolCiz(); kapat(true); };
    m.querySelector("#kimlikTeyitGeri").onclick = () => { kapat(false); const k = document.getElementById("tarafKimlikKontrol"); if(k) k.scrollIntoView({behavior: "smooth", block: "center"}); };
  });
}
async function kimlikTeyitGerekliyse(){
  if(!document.getElementById("tarafKimlikKontrol")) return true;
  kimlikKontrolCiz();
  if(!kimlikEksikTaraflar().length) return true;
  return await kimlikTeyitModal();
}
document.addEventListener("DOMContentLoaded", () => setTimeout(kimlikKontrolCiz, 600));
setTimeout(kimlikKontrolCiz, 1500);

</script>
<footer class="uyapAltbilgi" id="uyapAltbilgi" style="text-align:center;margin:22px 8px 14px;padding:12px 8px;border-top:1px solid #c9dcf0;color:#5b7a99;font-size:13px;line-height:1.7">
  <div>© Her hakkı saklıdır · Av. MEHMET ÜNVER</div>
  <div class="sorumlulukReddi" id="sorumlulukReddi" role="note" style="margin:10px auto 4px;max-width:980px;padding:12px 16px;border:3px solid #b42318;border-radius:10px;background:#fff1f0;color:#8a1109;font-weight:800;font-size:16px;line-height:1.5;text-align:center;box-shadow:0 2px 8px rgba(180,35,24,.18)">UYARI — SORUMLULUK REDDİ: İşbu uygulama tamamen ücretsiz olup hiçbir ticari amaç güdülmemektedir. Lisans sahibi, uygulamanın kullanımından doğabilecek hiçbir hukuki veya mali sorumluluğu kabul etmemektedir. Sistemdeki tüm işlem ve veri girişleri münhasıran icra takibini başlatan avukat tarafından gerçekleştirilir. Lisans sahibinin bu işlemler ve UYAP üzerinden kullanıcı avukat tarafından başlatılan takipler nedeniyle herhangi bir hukuki veya mali sorumluluğu bulunmamaktadır. Gerekli hukuki ve teknik kontroller yapılmadan UYAP'a yükleme yapılması tamamen kullanıcının kendi risk ve sorumluluğundadır.</div>
<div class="kvkkBilgi" id="kvkkBilgi" role="note" style="margin:8px auto 4px;max-width:980px;padding:12px 16px;background:#fff5f5;border:2px solid #b91c1c;border-radius:10px;color:#7f1d1d;font-size:14.5px;font-weight:800;line-height:1.5;text-align:center;box-shadow:0 2px 6px rgba(185,28,28,.12)">KVKK BİLGİLENDİRMESİ: UDF ve metinli PDF'lerde tespit edilen kişi, şirket ve avukat adları ile TC, VKN, MERSİS, IBAN, telefon ve adres bilgileri yapay zekâya gönderilmeden önce cihazda maskelenir; yanıt dönünce yerelde geri yüklenir. Metin katmanı bulunan PDF sayfalarının görüntüsü gönderilmez. Fotoğraf ve taranmış belgeler maskelenmeden görüntü olarak gönderilir. Metinde etiketsiz geçen veya tespit edilemeyen adlar maskelenemeyebilir. Yapay zekâ destekli okuma kullanıldığında belge içeriği Google Gemini hizmetine (yurt dışı) gönderilir; ücretsiz kullanımda Google bu içeriği hizmetlerini geliştirmek için kullanabilir ve insan incelemeciler okuyabilir. 6698 sayılı Kişisel Verilerin Korunması Kanunu gereğince yapay zekâ destekli sistemi kullanmak istemeyenler, Yapay Zekâsız Mod ile bu işlemlerin tamamını manuel olarak girebilir.</div>
  <div><a href="https://github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI" target="_blank" rel="noopener" style="color:#3d6f9f;text-decoration:none">github.com/avast197942/UYAP-XML-KOLAY-ICRA-TAKIP-BASLANGICI</a></div>
</footer>
</body>
</html>
"""

if __name__ == "__main__":
    main()
