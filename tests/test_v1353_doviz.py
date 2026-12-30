
# -*- coding: utf-8 -*-
"""v1.35.3: Dövizli ilam takip talebine para birimi başına kur açıklaması."""
import copy, os, sys, tempfile, unittest
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

KURLAR = {"EUR": 55.0, "USD": 50.0, "GBP": 65.0, "CHF": 60.0}

def ilam(kalemler):
    out = []
    for i, (p, t, ad) in enumerate(kalemler):
        out.append(
            '<alacakKalemi id="kalem_%d" alacakKalemKod="7172" alacakKalemKodTuru="1" '
            'alacakKalemAdi="%s" alacakKalemTutar="%.2f" tutarTur="PRBRM%s">'
            '<faiz faizOran="3.75"/></alacakKalemi>' % (i + 1, ad, t, p)
        )
    return ('<?xml version="1.0" encoding="utf-8"?>\n<exchangeData><dosyalar>'
            '<dosya id="dosya_1" alacaklininTalepEttigiHak="İlam gereğince tahsil talebidir.">'
            '<ilam id="ilam_1">' + "".join(out) + '</ilam></dosya></dosyalar></exchangeData>')

def talep(x):
    return ET.fromstring(x.encode()).find(".//dosya").get("alacaklininTalepEttigiHak")

def kalemler(x):
    return [ET.tostring(k, encoding="unicode") for k in ET.fromstring(x.encode()).iter("alacakKalemi")]

class IlamDovizTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import uyap_web as W
        cls.W = W

    def setUp(self):
        self.V = self.W.V122
        self.old = self.V.tcmb_kur
        self.calls = []
        def kur(p, t=""):
            self.calls.append((p, t))
            return {"kur": KURLAR[p]}
        self.V.tcmb_kur = kur

    def tearDown(self):
        self.V.tcmb_kur = self.old

    def isle(self, x, tur="ilam", **kw):
        f = {"takip_tarihi": "28/12/2026"}
        f.update(kw)
        return self.W._v122_son_isle({"xml": x}, f, tur)["xml"]

    def test_eur_ve_tl(self):
        x = ilam([("EUR", 1000, "Asıl Alacak"), ("EUR", 20, "İşlemiş Faiz"), ("TL", 10000, "Vekalet Ücreti")])
        for ek in ({}, {"v122_doviz": "EUR", "v122_kur": 55}):
            y = self.isle(x, kalemler=[{"para_birimi": "EUR"}, {"para_birimi": "TL"}], **ek)
            t = talep(y)
            self.assertIn("Takip tarihindeki karşılığı: '1 EUR = 55,0000 TL' Harca Esas Değer 56.100,00 TL", t)
            self.assertIn("TCMB efektif satış kuru", t)
            self.assertIn("fiili ödeme günündeki efektif satış kuru üzerinden tahsili", t)
            self.assertIn("Vekalet Ücreti: 10.000,00 TL", t)
            self.assertNotIn("3095", t)
            self.assertEqual(kalemler(y), kalemler(self.V.dtd_normalize(x)))
            self.assertEqual(self.isle(y), y)
        self.assertIn(("EUR", "28/12/2026"), self.calls)

    def test_coklu_doviz(self):
        x = ilam([("EUR", 100, "Asıl Alacak"), ("USD", 200, "Asıl Alacak"), ("GBP", 10, "Tazminat"), ("TL", 300, "Yargılama Gideri")])
        y = self.isle(x, v122_doviz="EUR", v122_kur=56)
        t = talep(y)
        self.assertEqual(t.count("Harca Esas Değer"), 3)
        self.assertIn("1 EUR = 56,0000 TL", t)
        self.assertIn("1 USD = 50,0000 TL' Harca Esas Değer 10.000,00 TL", t)
        self.assertIn("1 GBP = 65,0000 TL' Harca Esas Değer 650,00 TL", t)
        self.assertEqual(self.isle(y), y)
        kismi = x.replace('İlam gereğince tahsil talebidir.', "İlam. (Takip tarihindeki karşılığı: '1 EUR = 55,0000 TL' Harca Esas Değer 5.500,00 TL)")
        t2 = talep(self.isle(kismi))
        self.assertEqual(t2.count("1 EUR ="), 1)
        self.assertEqual(t2.count("1 USD ="), 1)

    def test_tl_ve_bono(self):
        x = ilam([("TL", 1000, "Asıl Alacak"), ("TL", 300, "Vekalet Ücreti")])
        self.assertEqual(self.isle(x), self.V.dtd_normalize(x))
        self.assertEqual(self.calls, [])
        b = x.replace("<ilam id=\"ilam_1\">", '<senet id="senet_1">').replace("</ilam>", "</senet>").replace('PRBRMTL', 'PRBRMEUR')
        self.assertEqual(self.isle(b, tur="bono", v122_doviz="EUR", v122_kur=55), self.V.dtd_normalize(b))

if __name__ == "__main__":
    unittest.main(verbosity=2)
