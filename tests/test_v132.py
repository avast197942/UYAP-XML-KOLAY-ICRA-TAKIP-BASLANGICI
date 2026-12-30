
# -*- coding: utf-8 -*-
"""v1.32.0 sentetik itirazın iptali testleri. Gerçek kişi verisi içermez."""
import io, json, sys, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import uyap_v129 as V
import uyap_ilam_motor as IM

def make_udf(text):
 b=io.BytesIO()
 with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
  z.writestr("content.xml",'<?xml version="1.0" encoding="UTF-8"?><template><content><![CDATA['+text+']]></content></template>')
 return b.getvalue()

MASRAF="4- 30.000,00 TL vekalet ücretinin davalıdan alınarak davacıya verilmesine,\n5- 4.500,00 TL yargılama giderinin davalıdan alınarak davacıya verilmesine,\n6- 8.000,00 TL manevi tazminatın davalıdan alınarak davacıya verilmesine,"
GIRIS="Davacı, Konya 3. İcra Müdürlüğünün 2025/1234 E. sayılı dosyasında 250.000,00 TL asıl alacak için icra takibi başlatmıştır."
BAS="1- Konya 3. İcra Müdürlüğü 2025/1234 E. sayılı dosyasına yapılan itirazın iptaline ve takibin devamına,"

def ilam(giris,hukum,davali=False):
 dv,dl=("DENİZ ARSLAN","KEMAL ÖZTÜRK") if davali else ("KEMAL ÖZTÜRK","DENİZ ARSLAN")
 return f"""T.C.
KONYA 1. ASLİYE TİCARET MAHKEMESİ
ESAS NO : 2026/700
KARAR NO : 2026/301
KARAR TARİHİ : 20/12/2026
DAVA : İtirazın İptali
DAVACI : ALFA A.Ş.
VEKİLİ : Av. {dv}
DAVALI : BETA LTD. ŞTİ.
VEKİLİ : Av. {dl}
{giris}
HÜKÜM:
{hukum}
"""

CASES={
"asil":ilam(GIRIS,BAS+"\n2- Asıl alacağın %20 oranında icra inkar tazminatının davalıdan alınarak davacıya verilmesine,\n"+MASRAF),
"acik":ilam(GIRIS,BAS+"\n2- 250.000,00 TL asıl alacağın %20 oranında hesaplanan 48.000,00 TL icra inkâr tazminatının davalıdan alınarak davacıya verilmesine,\n"+MASRAF),
"kismi":ilam(GIRIS,"1- Davanın KISMEN KABULÜNE,\n2- Konya 3. İcra Müdürlüğü 2025/1234 E. sayılı dosyasına yapılan itirazın 150.000,00 TL yönünden iptaline ve takibin devamına,\n3- Kabul edilen 150.000,00 TL üzerinden %20 icra inkâr tazminatının davalıdan alınarak davacıya verilmesine,\n"+MASRAF),
"yok":ilam("",BAS+"\n2- Asıl alacağın %20 oranında icra inkar tazminatının davalıdan alınarak davacıya verilmesine,\n"+MASRAF),
"ret":ilam("Davacı, Konya 3. İcra Müdürlüğünün 2025/1234 E. sayılı dosyasında takip başlatmıştır. Takip çıkışı: 275.000,00 TL.",
"1- Konya 3. İcra Müdürlüğü 2025/1234 E. sayılı dosyaya ilişkin itirazın iptali davasının reddine,\n2- Takip çıkışının %20 oranında kötü niyet tazminatının davacıdan alınarak davalıya verilmesine,\n3- Davalı kendisini vekille temsil ettirdiğinden 30.000,00 TL vekalet ücretinin davacıdan alınarak davalıya verilmesine,",True),
}
OE="""T.C.
KONYA 3. İCRA MÜDÜRLÜĞÜ
Dosya No: 2025/1234 E.
ALACAKLI : ALFA A.Ş.
BORÇLU : BETA LTD. ŞTİ.
Asıl Alacak : 250.000,00 TL
Toplam Alacak : 275.000,00 TL
"""
EXP={"asil":(50000,"9472","davaci"),"acik":(48000,"9472","davaci"),"kismi":(30000,"9472","davaci"),"yok":(0,"", "davaci"),"ret":(55000,"9227","davali")}

def read(n,text=None):
 return IM.ilam_belge_oku(make_udf(text or CASES[n]),n+".udf",gemini_anahtar=None,kayitli_avukatlar=["Kemal Öztürk"],yapay_zekasiz=True)

def main():
 import requests
 sent=[]
 def blocked(*a,**kw):raise AssertionError("Beklenmeyen ağ isteği")
 requests.post=blocked
 results={}
 for n,(amount,code,side) in EXP.items():
  r=read(n)
  assert r["muvekkil_taraf"]==side,(n,r)
  assert r["takip_dosya_no"]=="2025/1234 E." and r["takip_icra_dairesi"]=="Konya 3. İcra Müdürlüğü",(n,r)
  assert r["odeme_emri_gerekli"]==(n=="yok"),n
  taz=[k for k in r["kalemler"] if k["tur_kodu"] in ("9472","9227")]
  if amount:
   assert len(taz)==1 and (taz[0]["tutar"],taz[0]["tur_kodu"],taz[0]["taraf"])==(amount,code,side),(n,taz)
   assert not r["itiraz_tazminat_hesabi"]["dosya_no_uyusmazlik"]
  else:assert not taz
  allk=r.get("tum_kalemler") or r["kalemler"]
  assert all(k["tur_kodu"]!="7172" for k in allk),n
  if n!="ret":
   assert {"7188","8709","12032"} <= {k["tur_kodu"] for k in r["kalemler"]},(n,r["kalemler"])
  results[n]=r

 oe=V.yerel_odeme_emri_cikar(OE)
 fallback=V.itirazin_iptali_tazminat_hesapla(results["yok"],oe,"davaci")
 assert fallback["tazminat_tutar"]==50000 and fallback["matrah_kaynak"]=="odeme_emri",fallback
 good=V.itirazin_iptali_tazminat_hesapla(results["asil"],oe,"davaci")
 assert not good["dosya_no_uyusmazlik"] and not good["tutar_uyusmazlik"],good
 different=V.yerel_odeme_emri_cikar(OE.replace("2025/1234","2025/9999").replace("250.000,00","260.000,00"))
 bad=V.itirazin_iptali_tazminat_hesapla(results["asil"],different,"davaci")
 assert bad["dosya_no_uyusmazlik"] and bad["tutar_uyusmazlik"] and bad["tazminat_tutar"]==50000,bad

 # Belirsiz değerler ve reddedilen tazminat
 doubt=read("asil",CASES["asil"].replace("250.000,00 TL","250.???,00 TL"))
 assert any("Okunamadı / Doğrula" in x for x in doubt["okunamayan_alanlar"]),doubt
 rejected=read("asil",CASES["asil"].replace("2- Asıl alacağın %20 oranında icra inkar tazminatının davalıdan alınarak davacıya verilmesine,","2- İcra inkâr tazminatı talebinin reddine,"))
 assert not any(k["tur_kodu"] in ("9472","9227") for k in rejected["kalemler"]),rejected
 kes=IM.ilam_sonuc_normalize(dict(V.yerel_ilam_cikar(CASES["asil"]),dava_turu="Menfi Tespit",kesinlesme_gerektirir=True))
 assert kes["kesinlesme"]["uyari_goster"]

 original=IM.gemini_json_istek
 try:
  for n,(amount,code,side) in EXP.items():
   local=V.yerel_ilam_cikar(CASES[n])
   def fake(parts,*a,**kw):
    sent.append(parts)
    data={"mahkeme":"KONYA 1. ASLİYE TİCARET MAHKEMESİ","karar_tarihi":"20/12/2026","itirazin_iptali_mi":True,
          "hukum_sonucu":local["hukum_sonucu"],"davaci":{"ad":"ALPHA"},"kalemler":[{"tur_kodu":"7172","taraf":"davaci","ad":"Asıl Alacak","tutar":250000}]}
    text="\n".join(p.get("text","") for p in parts)
    if "maskeli" not in text.lower() or any("inline_data" in p for p in parts):
     data.update({k:v for k,v in local.items() if k not in ("kalemler","davaci","davali","davaci_vekilleri","davali_vekilleri","davacilar","davalilar")})
    else:
     data["davaci"]={"ad":"[DAVACI_1]","tip":"kurum"}
    return data,"mock",""
   IM.gemini_json_istek=fake
   r=IM.ilam_belge_oku(make_udf(CASES[n]),n+".udf",gemini_anahtar="FAKE",kayitli_avukatlar=["Kemal Öztürk"])
   allk=r.get("tum_kalemler") or r["kalemler"]
   assert all(k["tur_kodu"]!="7172" for k in allk)
   taz=[k for k in r["kalemler"] if k["tur_kodu"] in ("9472","9227")]
   assert (taz[0]["tutar"] if taz else 0)==amount,(n,r)
   assert r["okuma_kaynak"].startswith("gemini"),r["okuma_kaynak"]
   outgoing=json.dumps(sent[-1],ensure_ascii=False)
   assert "takip_asil_alacak" in outgoing and "ALFA A.Ş." not in outgoing and "KEMAL ÖZTÜRK" not in outgoing,outgoing[:500]
   assert r["davaci"]["ad"]=="ALFA A.Ş.",r["davaci"]

  # PDF ve fotoğraf yolları
  try:
   import fitz
  except ImportError:
   fitz=None
  if fitz:
   doc=fitz.open();page=doc.new_page()
   font="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
   page.insert_font(fontname="dv",fontfile=font)
   page.insert_textbox(fitz.Rect(35,35,560,800),CASES["asil"],fontname="dv",fontsize=10)
   pdf=doc.tobytes()
   r=IM.ilam_belge_oku(pdf,"karar.pdf",gemini_anahtar=None,kayitli_avukatlar=["Kemal Öztürk"],yapay_zekasiz=True)
   assert any(k["tur_kodu"]=="9472" and k["tutar"]==50000 for k in r["kalemler"]),r
   png=page.get_pixmap().tobytes("png")
   IM.gemini_json_istek=lambda parts,*a,**kw:({"itirazin_iptali_mi":True,"takip_asil_alacak":250000,"tazminat_orani":20,"kalemler":[]},"mock","")
   r=IM.ilam_belge_oku(png,"karar.png",gemini_anahtar="FAKE")
   assert any(k["tur_kodu"]=="9472" and k["tutar"]==50000 for k in r["kalemler"]),r
 finally:
  IM.gemini_json_istek=original

 dtd=Path("/workspace/uyap-iban/paket2026/etakipsetup 11122026/eTakipKurulum/exchange.dtd")
 if len(sys.argv)>1:dtd=Path(sys.argv[1])
 if dtd.exists():
  from lxml import etree
  import uyap_xml_uretici as U
  vk=U.Vekil(ad="KEMAL",soyad="OZTURK",tc="10000000146",buro="Konya Barosu",adres="Konya",il="KONYA",ilce="SELCUKLU")
  al=U.Taraf(tip="kurum",ad="ALFA A S",kimlik="9876543210",adres="Konya")
  bo=U.Taraf(tip="kurum",ad="BETA TICARET",kimlik="1234567890",adres="Konya")
  meta={"mahkeme":"KONYA 1. ASLIYE TICARET MAHKEMESI","esas_no":"2026/700","karar_no":"2026/301","karar_tarihi":"20/12/2026"}
  count=0
  for n in ("asil","acik","kismi","ret"):
   hesap=IM.ilam_hesapla(results[n]["kalemler"],"30/12/2026")
   xml=IM.ilam_xml_uret(vekil=vk,alacakli=al if n!="ret" else bo,borclular=[bo if n!="ret" else al],ilam_bilgi=meta,hesap=hesap)
   validator=etree.DTD(str(dtd));validator.validate(etree.fromstring(xml.encode("utf-8")))
   errors=[str(e) for e in validator.error_log if "DTD_CONTENT_NOT_DETERMINIST" not in str(e)]
   assert not errors,(n,errors)
   count+=1
  print(f"DTD: {count} XML, 0 hata")
 print("v1.32.0: tüm sentetik testler PASS")

if __name__=="__main__":main()
