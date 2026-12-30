
# -*- coding: utf-8 -*-
"""v1.35.2: İİK 67, 170, 68/a, 72 ve dövizli ilamlar. Tüm veriler sentetiktir."""
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"tests"))
import uyap_v129 as V
import uyap_ilam_motor as IM
from test_v132 import make_udf, CASES as OLD, EXP

TEXT="""T.C.
ALANYA İCRA HUKUK MAHKEMESİ
ESAS NO: 2025/100
KARAR NO: 2026/200
KARAR TARİHİ: 20/12/2026
DAVACILAR: ORNEK TEST INSAAT LIMITED SIRKETI
VEKİLİ: Av. AYŞE BİRİNCİ
DAVALI: DENEME HOMES EMLAK INSAAT LIMITED SIRKETI
VEKİLİ: Av. KENAN KARSI
DAVA: İmzaya İtiraz
DELİLLERİN DEĞERLENDİRİLMESİ VE GEREKÇE:
Alanya İcra Dairesi'nin 2025/5422 Esas sayılı takip dosyasının uyaptan yapılan
incelenmesinde, alacaklı Deneme Homes Emlak İnşaat Turizm Ticaret Limited
Şirketi tarafından borçlu Örnek Test İnşaat Turizm Ticaret Limited Şirketi ve Ali
Deneme hakkında 14.02.2022 tanzim tarihli 15.06.2023 vade tarihli 150.000,00 EURO miktarlı
senedin tahsiline yönelik kambiyo senetlerine özgü haciz yolla örnek-10 icra takibi
başlatıldığı görülmüştür.
2004 sayılı İcra ve İflas Kanunu'nun 170. maddesine göre itirazın kabulüne karar verilmesi
hâlinde mahkeme, alacaklıyı takip konusu alacağın yüzde yirmisinden aşağı olmamak üzere
tazminata ve alacağın yüzde onu oranında para cezasına mahkûm eder.
HÜKÜM:
1- Davanın KABULÜNE, Alanya İcra Dairesi'nin 2025/5422 Esas sayılı takip dosyasındaki takibin durdurulmasına ve iptaline,
2- Davalı-alacaklının takip konusu alacağın yüzde yirmisinden aşağı olmamak üzere tazminata ve alacağın yüzde onu oranında para cezasına mahkûm edilmesine,
3- Davalıdan alınarak davacıya 10.000,00 TL vekalet ücreti verilmesine,
karar verildi.
"""

def pdf(text):
 import pymupdf
 d=pymupdf.open();p=d.new_page(width=900,height=1000)
 p.insert_font(fontname="dv",fontfile="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") if Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf").exists() else None
 if Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf").exists():
  p.insert_textbox(pymupdf.Rect(20,20,880,980),text,fontname="dv",fontsize=9)
 else:
  p.insert_htmlbox(pymupdf.Rect(20,20,880,980),"<br>".join(text.splitlines()))
 b=d.tobytes();d.close();return b

CASES={
 "imza":TEXT,
 "menfi":TEXT.replace("DAVA: İmzaya İtiraz","DAVA: Menfi Tespit"),
 "68a":TEXT.replace("DAVA: İmzaya İtiraz","DAVA: İİK 68/a İmzaya İtiraz"),
 "iptal":TEXT.replace("DAVA: İmzaya İtiraz","DAVA: İtirazın İptali").replace(
   "1- Davanın KABULÜNE","1- Davalının itirazının iptaline").replace(
   "2- Davalı-alacaklının takip konusu alacağın yüzde yirmisinden aşağı olmamak üzere tazminata ve alacağın yüzde onu oranında para cezasına mahkûm edilmesine,",
   "2- Davalıdan alınarak davacıya asıl alacağın %20'si oranında icra inkâr tazminatı verilmesine,"),
}
for c,name in [("USD","USD"),("GBP","GBP"),("CHF","CHF"),("TL","TL")]:
 CASES[name]=TEXT.replace("EURO",c)

def ai_mock(taz=False):
 return {
  "mahkeme":"ALANYA İCRA HUKUK MAHKEMESİ","karar_tarihi":"20/12/2026","dava_turu":"İmzaya İtiraz",
  "itirazin_iptali_mi":True,"tazminat_turu":"icra_inkar","tazminat_lehine":"davaci",
  "davaci":{"ad":"ORNEK TEST INSAAT LIMITED SIRKETI","tip":"kurum"},
  "davali":{"ad":"DENEME HOMES EMLAK INSAAT LIMITED SIRKETI","tip":"kurum"},
  "davaci_vekilleri":[{"ad_soyad":"AYŞE BİRİNCİ"}],"davali_vekilleri":[{"ad_soyad":"KENAN KARSI"}],
  "ozet_notlar":"İmzaya itiraz davasının kabulü ile takibin durdurulmasına karar verilmiştir.",
  "kalemler":[
   {"taraf":"davaci","tur_kodu":"10496","ad":"Para Cezası","tutar":15000},
   {"taraf":"davaci","tur_kodu":"9472","ad":"İcra İnkâr Tazminatı","tutar":1500}
  ]
 }

def main():
 import requests
 def blocked(*a,**kw): raise AssertionError("Beklenmeyen ağ isteği")
 requests.post=blocked
 original=IM.gemini_json_istek
 results={}
 try:
  for n,t in CASES.items():
   cur=n if n in ("USD","GBP","CHF","TL") else "EUR"
   code="9472" if n=="iptal" else "9227"
   typ={"imza":"170","menfi":"72","68a":"68a","iptal":"67"}.get(n,"170")
   r=IM.ilam_belge_oku(make_udf(t),n+".udf",kayitli_avukatlar=["Ayşe Birinci"],yapay_zekasiz=True)
   assert r["tazminat_ilam_turu"]==typ,(n,r.get("tazminat_ilam_turu"),r)
   assert r["takip_para_birimi"]==cur,(n,r)
   assert r["takip_asil_alacak"]==150000 and not r["odeme_emri_gerekli"],(n,r)
   assert (r["takip_icra_dairesi"],r["takip_dosya_no"])==("Alanya İcra Dairesi","2025/5422 E."),(n,r)
   assert r["takip_alacakli"].startswith("Deneme Homes"),r
   assert len(r["takip_borclular"])==2,r
   assert r["senet_tanzim_tarihi"]=="14/02/2022" and r["senet_vade_tarihi"]=="15/06/2023",r
   taz=[k for k in r["kalemler"] if k["tur_kodu"] in ("9472","9227")]
   assert len(taz)==1 and taz[0]["tur_kodu"]==code and taz[0]["tutar"]==30000,(n,taz)
   assert taz[0].get("para_birimi","TL")==cur,(n,taz)
   assert r["alacakli"]["ad"].startswith("ORNEK TEST"),r["alacakli"]
   assert r["borclular"][0]["ad"].startswith("DENEME HOMES"),r["borclular"]
   assert not any(k["tur_kodu"]=="7172" or "para ceza" in V._f132(k.get("ad")) for k in r["kalemler"]),r
   results[n]=r
  assert "%10" in results["imza"]["para_cezasi_bilgisi"]

  IM.gemini_anahtar_bul=lambda *a,**kw:"FAKE"
  IM.gemini_json_istek=lambda parts,*a,**kw:(ai_mock(),"gemini-flash-lite-latest","")
  b=pdf(TEXT)
  r=IM.ilam_belge_oku(b,"sentetik.pdf",kayitli_avukatlar=["Ayşe Birinci"])
  assert r["okuma_kaynak"].startswith("gemini_maskeli"),r["okuma_kaynak"]
  assert [(k["tur_kodu"],k["tutar"],k.get("para_birimi")) for k in r["kalemler"] if k["tur_kodu"] in ("9227","9472")]==[("9227",30000,"EUR")],r["kalemler"]
  assert all("para ceza" not in V._f132(k.get("ad")) for k in r["tum_kalemler"])
  other=IM.ilam_belge_oku(b,"sentetik.pdf",kayitli_avukatlar=["Kenan Karsi"])
  assert other["muvekkil_taraf"]=="davali"
  assert not any(k["tur_kodu"] in ("9227","9472") for k in other["kalemler"]),other["kalemler"]

  # Yalnızca görüntü: yapay zekânın döndürdüğü yeni alanlar korunur.
  import pymupdf
  doc=pymupdf.open(stream=b,filetype="pdf");png=doc[0].get_pixmap().tobytes("png");doc.close()
  ai=ai_mock()
  ai.update({k:results["imza"][k] for k in ("tazminat_ilam_turu","takip_para_birimi","takip_asil_alacak","takip_icra_dairesi","takip_dosya_no","takip_alacakli","takip_borclular","senet_tanzim_tarihi","senet_vade_tarihi")})
  ai["itirazin_iptali_mi"]=False
  ai["kalemler"]=ai["kalemler"][:1]
  IM.gemini_json_istek=lambda parts,*a,**kw:(dict(ai),"mock","")
  img=IM.ilam_belge_oku(png,"sentetik.png",kayitli_avukatlar=["Ayşe Birinci"])
  assert any(k.get("para_birimi")=="EUR" and k["tutar"]==30000 and k["tur_kodu"]=="9227" for k in img["kalemler"]),img

  # Önceki TL itirazın iptali davranışı değişmez.
  for n,(amount,code,side) in EXP.items():
   r=IM.ilam_belge_oku(make_udf(OLD[n]),"old.udf",kayitli_avukatlar=["Kemal Öztürk"],yapay_zekasiz=True)
   assert not r.get("tazminat_ilam_turu"),(n,r)
   taz=[k for k in r["kalemler"] if k["tur_kodu"] in ("9472","9227")]
   assert (taz[0]["tutar"] if taz else 0)==amount,n

  rejected=TEXT[:TEXT.index("2- Davalı-alacaklının")]+"2- Tazminat talebinin reddine,\nkarar verildi."
  r=IM.ilam_belge_oku(make_udf(rejected),"r.udf",kayitli_avukatlar=["Ayşe Birinci"],yapay_zekasiz=True)
  assert not any(k["tur_kodu"] in ("9472","9227") for k in r["kalemler"]),r["kalemler"]
 finally:
  IM.gemini_json_istek=original

 dtd=Path(sys.argv[1]) if len(sys.argv)>1 else Path("/workspace/uyap-iban/paket2026/etakipsetup 11122026/eTakipKurulum/exchange.dtd")
 from lxml import etree
 import uyap_xml_uretici as U
 for n,r in results.items():
  h=IM.ilam_hesapla(r["kalemler"],"30/12/2026")
  xml=IM.ilam_xml_uret(vekil=None,alacakli=U.Taraf(tip="kurum",ad="ORNEK TEST",kimlik="9876543210",adres="Konya"),
   borclular=[U.Taraf(tip="kurum",ad="DENEME HOMES",kimlik="1234567890",adres="Konya")],
   ilam_bilgi={"mahkeme":r["mahkeme"],"esas_no":r["esas_no"],"karar_no":r["karar_no"],"karar_tarihi":r["karar_tarihi"]},hesap=h)
  root=etree.fromstring(xml.encode())
  items=root.findall(".//alacakKalemi")
  p=r["takip_para_birimi"]
  taz=[x for x in items if x.get("alacakKalemKod") in ("9227","9472")]
  assert len(taz)==1 and taz[0].get("tutarTur")==U.PARA_BIRIMLERI[p]["kod"],(n,xml)
  fee=[x for x in items if x.get("alacakKalemKod")=="7188"]
  assert len(fee)==1 and fee[0].get("tutarTur")=="PRBRMTL",(n,xml)
  req=root.find(".//dosya").get("alacaklininTalepEttigiHak")
  if p!="TL":assert p in req and "10.000,00 TL" in req,(n,req)
  if dtd.exists():
   v=etree.DTD(str(dtd));v.validate(root)
   errors=[str(e) for e in v.error_log if "DTD_CONTENT_NOT_DETERMINIST" not in str(e)]
   assert not errors,(n,errors)
 print("v1.35.2: 8 ilam türü/para birimi, Gemini maskeli, görüntü, iki taraf, regresyon ve DTD PASS")

GENEL="""T.C.
KONYA 1. ASLİYE TİCARET MAHKEMESİ
ESAS NO: 2026/10
KARAR NO: 2026/20
KARAR TARİHİ: 20/12/2026
DAVACI: ORNEK TEST INSAAT LIMITED SIRKETI
VEKİLİ: Av. AYŞE BİRİNCİ
DAVALI: DENEME HOMES EMLAK INSAAT LIMITED SIRKETI
VEKİLİ: Av. KENAN KARSI
DAVA: Alacak
HÜKÜM:
1- 10.000,00 {P} asıl alacağın davalıdan alınarak davacıya verilmesine,
2- 1.000,00 TL vekalet ücretinin davalıdan alınarak davacıya verilmesine,
karar verildi.
"""

def genel_ai(cur=None):
 d=ai_mock()
 d.update({"dava_turu":"Alacak","itirazin_iptali_mi":False,"tazminat_turu":"","tazminat_lehine":"",
   "kalemler":[
    {"taraf":"davaci","tur_kodu":"7172","ad":"Asıl Alacak","tutar":10000},
    {"taraf":"davaci","tur_kodu":"7188","ad":"Mahkeme Vekalet Ücreti","tutar":1000}
   ]})
 if cur:d["kalemler"][0]["para_birimi"]=cur
 return d

def genel_test():
 original=IM.gemini_json_istek
 find=IM.gemini_anahtar_bul
 import uyap_xml_uretici as U
 from lxml import etree
 dtd=Path("/workspace/uyap-iban/paket2026/etakipsetup 11122026/eTakipKurulum/exchange.dtd")
 count=0
 try:
  for phrase,cur in [("TL","TL"),("EURO","EUR"),("€","EUR"),("EUR","EUR"),("USD","USD"),("ABD Doları","USD"),("$","USD"),("GBP","GBP"),("Sterlin","GBP"),("CHF","CHF")]:
   t=GENEL.replace("{P}",phrase)
   results=[IM.ilam_belge_oku(make_udf(t),"g.udf",kayitli_avukatlar=["Ayşe Birinci"],yapay_zekasiz=True)]
   IM.gemini_anahtar_bul=lambda *a,**kw:"FAKE"
   IM.gemini_json_istek=lambda parts,*a,**kw:(genel_ai(),"mock","")
   results.append(IM.ilam_belge_oku(pdf(t),"g.pdf",kayitli_avukatlar=["Ayşe Birinci"]))
   for ri,r in enumerate(results):
    assert not r.get("itirazin_iptali_mi"),(phrase,r)
    ana=[k for k in r["kalemler"] if k.get("ad")=="Asıl Alacak"]
    assert len(ana)==1 and ana[0]["tutar"]==10000 and ana[0].get("para_birimi","TL")==cur,(phrase,ri,r["kalemler"])
    fee=[k for k in r["kalemler"] if k.get("tutar")==1000]
    assert len(fee)<=1 and all(k.get("para_birimi","TL")=="TL" for k in fee),(phrase,ri,r["kalemler"])
    if ri==1:assert len(fee)==1,(phrase,r["kalemler"])
    import xml.etree.ElementTree as ET
    h=IM.ilam_hesapla(r["kalemler"],"30/12/2026")
    xml=IM.ilam_xml_uret(vekil=None,alacakli=U.Taraf(tip="kurum",ad="ORNEK TEST",kimlik="9876543210",adres="Konya"),
      borclular=[U.Taraf(tip="kurum",ad="DENEME HOMES",kimlik="1234567890",adres="Konya")],
      ilam_bilgi={"mahkeme":r["mahkeme"],"esas_no":"2026/10","karar_no":"2026/20","karar_tarihi":"20/12/2026"},hesap=h)
    root=ET.fromstring(xml.encode())
    item=next(x for x in root.iter("alacakKalemi") if x.get("alacakKalemKod")=="7172")
    assert item.get("tutarTur")=="PRBRM"+cur and item.get("alacakKalemTutar")=="10000.00",(phrase,item.attrib)
    if dtd.exists():
     v=etree.DTD(str(dtd));v.validate(etree.fromstring(xml.encode()))
     assert not [e for e in v.error_log if "DTD_CONTENT_NOT_DETERMINIST" not in str(e)]
    count+=1
  # Tazminat ilamlarında farklı para birimi yazımları
  for phrase,cur in [("€","EUR"),("$","USD"),("Dolar","USD"),("Sterlin","GBP")]:
   l=V.yerel_ilam_cikar(TEXT.replace("EURO",phrase))
   assert l.get("takip_para_birimi")==cur and l.get("takip_asil_alacak")==150000,(phrase,l)
  for phrase,cur in [("€","EUR"),("$","USD")]:
   l=V.yerel_ilam_cikar(TEXT.replace("150.000,00 EURO",phrase+"150.000,00"))
   assert l.get("takip_para_birimi")==cur and l.get("takip_asil_alacak")==150000,(phrase,l)
 finally:
  IM.gemini_json_istek=original
  IM.gemini_anahtar_bul=find
 print(f"v1.35.2 genel ilam: {count} okuma/XML (TL, EUR, USD, GBP, CHF) PASS")


KARMA=TEXT.replace(
 "3- Davalıdan alınarak davacıya 10.000,00 TL vekalet ücreti verilmesine,",
 "3- Davalıdan alınarak davacıya 10.000,00 TL karşı vekalet ücreti verilmesine,\n"
 "4- Davalıdan alınarak davacıya 2.500,00 TL yargılama gideri verilmesine,")

def karma_ai():
 d=ai_mock()
 d["kalemler"] += [
  {"taraf":"davaci","tur_kodu":"7188","ad":"Karşı Vekalet Ücreti","tutar":10000,"para_birimi":"TL"},
  {"taraf":"davaci","tur_kodu":"8709","ad":"Yargılama Gideri","tutar":2500,"para_birimi":"TL"}]
 return d

def karma_test():
 import copy, uyap_xml_uretici as U, uyap_donemsel_faiz as DF
 from lxml import etree
 original=IM.gemini_json_istek;find=IM.gemini_anahtar_bul
 try:
  results=[IM.ilam_belge_oku(make_udf(KARMA),"karma.udf",kayitli_avukatlar=["Ayşe Birinci"],yapay_zekasiz=True)]
  IM.gemini_anahtar_bul=lambda *a,**kw:"FAKE"
  IM.gemini_json_istek=lambda *a,**kw:(copy.deepcopy(karma_ai()),"mock","")
  results.append(IM.ilam_belge_oku(pdf(KARMA),"karma.pdf",kayitli_avukatlar=["Ayşe Birinci"]))
 finally:
  IM.gemini_json_istek=original;IM.gemini_anahtar_bul=find
 dtd=Path("/workspace/uyap-iban/paket2026/etakipsetup 11122026/eTakipKurulum/exchange.dtd")
 for r in results:
  got=sorted((k["tur_kodu"],float(k["tutar"]),k.get("para_birimi") or "TL") for k in r["kalemler"])
  assert got==[("7188",10000.0,"TL"),("8709",2500.0,"TL"),("9227",30000.0,"EUR")],(got,r["kalemler"])
  h=IM.ilam_hesapla(r["kalemler"],"30/12/2026")
  for k in h["kalemler"]:
   if k.get("para_birimi")=="EUR":assert k["son_oran"]==U.VARSAYILAN_MEVDUAT_FAIZ["EUR"],k
   else:
    tl=IM.ilam_hesapla([{**k,"tutar":k["brut_tutar"]}],"30/12/2026")["kalemler"][0]
    assert k["islemis_faiz"]==tl["islemis_faiz"] and k["son_oran"]==tl["son_oran"],(k,tl)
  g=IM.ilam_doviz_gruplari(h)
  assert g["EUR"]["ana"]==30000 and g["TL"]["ana"]==12500,g
  xml=IM.ilam_xml_uret(vekil=None,alacakli=U.Taraf(tip="kurum",ad="ORNEK TEST",kimlik="9876543210",adres="Konya"),
   borclular=[U.Taraf(tip="kurum",ad="DENEME HOMES",kimlik="1234567890",adres="Konya")],
   ilam_bilgi={"mahkeme":r["mahkeme"],"esas_no":"2025/100","karar_no":"2026/200","karar_tarihi":"20/12/2026"},hesap=h)
  root=etree.fromstring(xml.encode())
  items=root.findall(".//alacakKalemi")
  got=sorted((x.get("alacakKalemKod"),float(x.get("alacakKalemTutar")),x.get("tutarTur")) for x in items if x.get("alacakKalemKod")!="7182")
  assert got==[("7188",10000,"PRBRMTL"),("8709",2500,"PRBRMTL"),("9227",30000,"PRBRMEUR")],got
  for p in ("EUR","TL"):
   faiz=sum(float(x.get("alacakKalemTutar")) for x in items if x.get("alacakKalemKod")=="7182" and x.get("tutarTur")=="PRBRM"+p)
   assert abs(faiz-g[p]["faiz"])<0.02,(p,faiz,g)
  if dtd.exists():
   v=etree.DTD(str(dtd));v.validate(root)
   assert not [e for e in v.error_log if "DTD_CONTENT_NOT_DETERMINIST" not in str(e)]
 print("v1.35.2 karma: EURO tazminat + TL vekalet ücreti + TL yargılama gideri, faiz, XML ve DTD PASS")


if __name__=="__main__":
 main()
 genel_test()
 karma_test()
