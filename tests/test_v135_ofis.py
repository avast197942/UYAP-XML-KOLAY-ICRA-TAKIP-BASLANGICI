
import os, sys, json, tempfile
from pathlib import Path
home = tempfile.mkdtemp(prefix="v135t-")
os.environ["HOME"] = home
sys.path.insert(0, "/workspace/uyap-github-release")
os.chdir("/workspace/uyap-github-release")
import uyap_xml_uretici as U
U.VEKILLER.clear()
import uyap_web as W
import uyap_v135 as V
ayar = W._ayar_dosyasi()
ayar.parent.mkdir(parents=True, exist_ok=True)
ayar.write_text(json.dumps({"gemini_api_key": "OFISKEY", "varsayilan_vekil": {"adsoyad": "Ayşe Birinci", "tc": "10000000146", "adres": "Konya"}, "kayitli_avukatlar": ["Mehmet İkinci"]}, ensure_ascii=False), encoding="utf-8")
sonuc = []
def kontrol(ad, kosul):
    sonuc.append((ad, bool(kosul)))
o = V.yukle()
adlar = [v["adsoyad"] for v in o["vekiller"]]
kontrol("v1.34 göçü: varsayılan vekil + kayıtlı avukat", len(adlar) == 2 and any("Birinci" in a or "BIRINCI" in a.upper() for a in adlar))
vars_id = o["varsayilan_id"]
kontrol("göçte tek varsayılan", sum(1 for v in o["vekiller"] if v["id"] == vars_id) == 1)
# tek vekil durumu
tek = V.secili_vekiller({"v135_secili": [vars_id]})
kontrol("1 vekil seçimi", len(tek) == 1)
r = V.kaydet({"adsoyad": "Zeynep Üçüncü", "baro": "Konya", "sicil": "55", "uets": "12345-12345-12345", "adres": "Konya", "gemini_api_key": "UCKEY"})
ids = {v["adsoyad"]: v["id"] for v in r["vekiller"]}
kontrol("vekil ekleme sınırsız listeye", len(r["vekiller"]) == 3)
uc = [v for v in r["vekiller"] if "zeynep" in v["adsoyad"].lower() or "ZEYNEP" in v["adsoyad"].upper()][0]
ikinci = [v for v in r["vekiller"] if "kinci" in v["adsoyad"].lower() or "IKINCI" in v["adsoyad"].upper()][0]
V.kaydet(dict(ikinci, gemini_api_key="IKIKEY"))
sira = [ad for _, ad in V.anahtar_sirasi([uc["id"], ikinci["id"]])]
kontrol("anahtar sırası: seçili vekillerin anahtarları, sonra ofis ortak anahtarı", sira[-1] == "Ofis Ortak Gemini Anahtarı" and any("Zeynep" in a.upper().title() or "ZEYNEP" in a.upper() for a in sira) and any("kinci" in a.lower() or "IKINCI" in a.upper() for a in sira))
sira2 = [ad for _, ad in V.anahtar_sirasi([vars_id, ikinci["id"]])]
kontrol("kaynak adı anahtarı göstermez", all("KEY" not in a for a in sira2))
d = V.disa_aktar(False)
kontrol("dışa aktarımda anahtar yok", all(not v.get("gemini_api_key") for v in d["vekiller"]))
d2 = V.disa_aktar(True)
kontrol("isteğe bağlı anahtar dahil", any(v.get("gemini_api_key") for v in d2["vekiller"]))
# sil varsayılan
s = V.sil(vars_id)
kontrol("varsayılan silinince başka vekil varsayılan", s["varsayilan_id"] and s["varsayilan_id"] != vars_id and len(s["vekiller"]) == 2)
imp = V.ice_aktar(d)
kontrol("içe aktarma turu", len(imp["vekiller"]) >= 3)
u = V.uets_eslestir("DAVACI: X\nVEKİLİ: Av. AYŞE BİRİNCİ - [11111-22222-33333]\nDAVALI: Y\nVEKİLİ: Av. DENİZ ARSLAN 44444-55555-66666", {})
kontrol("UETS yerel regex", [x["uets"] for x in u] == ["11111-22222-33333", "44444-55555-66666"])
for ad, ok in sonuc:
    print(("OK  " if ok else "FAIL"), ad)
print("toplam", sum(ok for _, ok in sonuc), "/", len(sonuc))
sys.exit(0 if all(ok for _, ok in sonuc) else 1)
