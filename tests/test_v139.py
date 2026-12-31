# -*- coding: utf-8 -*-
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uyap_v139 as V
import uyap_v138 as T

class TazminatKodu(unittest.TestCase):
    def kod(self, metin, tur, para="EUR", elle=False):
        k = {"tur_kodu": "9472", "ad": "İcra İnkâr Tazminatı", "tutar": 30000, "para_birimi": para, "v132_tazminat": True}
        if elle:
            k["kod_elle"] = True
        s = {"tazminat_ilam_turu": tur, "kalemler": [k]}
        V.tazminat_kodu_uygula(s, metin)
        return k

    def test_kurallar(self):
        for para in ("TL", "EUR", "USD", "GBP", "CHF"):
            for metin in ("İİK 170 imzaya itiraz. %20 tazminatın davalıdan alınmasına.",
                          "İİK 170 imzaya itiraz. Kötü niyet tazminatına hükmedilmesine."):
                k = self.kod(metin, "170", para)
                self.assertEqual((k["tur_kodu"], k["tutar"], k["para_birimi"]), ("9227", 30000, para))
                self.assertNotIn("tazminat_kod_notu", k)
            self.assertEqual(self.kod("İcra inkâr tazminatına hükmedilmesine.", "170", para)["tur_kodu"], "9472")
            self.assertEqual(self.kod("İtirazın iptali. %20 tazminata hükmedilmesine.", "67", para)["tur_kodu"], "9472")
            self.assertEqual(self.kod("İtirazın iptali reddi nedeniyle kötü niyet tazminatına.", "67", para)["tur_kodu"], "9227")
            k = self.kod("İcra inkâr tazminatı ve kötü niyet tazminatı.", "170", para)
            self.assertEqual(k["tur_kodu"], "9227")
            self.assertEqual(k["tazminat_kod_notu"], V.NOT)
        self.assertEqual(self.kod("İİK 170 imzaya itiraz. Tazminat.", "170", elle=True)["tur_kodu"], "9472")

    def test_alt_satirli_taraflar(self):
        metin = chr(10).join(["DAVACI", ": 1- ÖRNEK İNŞAAT TİCARET", "LİMİTED ŞİRKETİ", "DAVACI", ": 2- Ayşe Kaya", "DAVALI", ": DENEME ALANYA", "TİCARET LİMİTED ŞİRKETİ", "VEKİLİ", ": Av. Test"])
        s = {"davaci": {"ad": "ÖRNEK İNŞAAT TİCARET LİMİTED ŞİRKETİ"}, "davali": {"ad": "DENEME ALANYA TİCARET LİMİTED ŞİRKETİ"}}
        T.coklu_taraflar(s, {}, {}, metin)
        self.assertEqual([(x["ad"], x["tip"]) for x in s["davacilar"]], [
            ("ÖRNEK İNŞAAT TİCARET LİMİTED ŞİRKETİ", "kurum"), ("Ayşe Kaya", "kisi")])
        self.assertEqual([(x["ad"], x["tip"]) for x in s["davalilar"]], [("DENEME ALANYA TİCARET LİMİTED ŞİRKETİ", "kurum")])

if __name__ == "__main__":
    unittest.main()
