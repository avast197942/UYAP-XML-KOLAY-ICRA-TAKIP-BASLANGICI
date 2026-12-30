# -*- coding: utf-8 -*-
"""v1.30.0: UDF ve metin katmanlı PDF'lerde kişi/şirket adlarını yerelde maskeler.
Eşleme yalnızca bellekte tutulur. Fotoğraf ve metinsiz taramalar değiştirilmez."""
from __future__ import annotations
import re, hashlib, threading
from typing import Any, Dict, List, Optional, Tuple

# Uzunluğu koruyan katlama: bulunan indeksler özgün metinde aynen kullanılır.
_FOLD = str.maketrans({
 "İ":"i","I":"i","ı":"i","Ş":"s","ş":"s","Ğ":"g","ğ":"g","Ü":"u","ü":"u",
 "Ö":"o","ö":"o","Ç":"c","ç":"c","Â":"a","â":"a","Î":"i","î":"i","Û":"u","û":"u",
})
def fold(s: str) -> str:
    out=[]
    for c in str(s or ""):
        c=c.translate(_FOLD)
        l=c.lower()
        out.append(l if len(l)==1 else c)
    return "".join(out)

TOKEN_RE = re.compile(r"\[(?:(?:TC|VKN|MERSIS|IBAN|TEL|ADRES|DAVACI|DAVALI|ALACAKLI|BORCLU|AVUKAT|KISI|SIRKET)_\d+|KAYITLI_AVUKAT(?:_\d+)?)\]")

ISTEM = (
 "GİZLİLİK BELİRTEÇLERİ: Belgedeki kişi, şirket ve avukat adları ile kimlik/iletişim bilgileri "
 "[DAVACI_1], [DAVALI_1], [ALACAKLI_1], [BORCLU_1], [AVUKAT_1], [KAYITLI_AVUKAT], [KAYITLI_AVUKAT_2], "
 "[KISI_1], [SIRKET_1], [TC_1] gibi belirteçlerle değiştirilmiştir. Bu belirteçleri ilgili alanlara "
 "aynen ve köşeli parantezleriyle yazın; yeni belirteç üretmeyin, belirteci ad/soyad diye bölmeyin. "
 "Bir tarafın gerçek kişi veya tüzel kişi olduğunu metindeki diğer bağlamdan belirleyin; belirteçleri alanlara aynen aktarın. "
 "[KAYITLI_AVUKAT] uygulamada kayıtlı avukattır; hangi tarafın vekiliyse o tarafın vekil alanına yazın. "
 "İlamlarda lehine/aleyhine/taraf alanlarına yalnızca davaci, davali veya hazine yazın; "
 "hükmün kimin lehine olduğunu ilgili [DAVACI_n] / [DAVALI_n] belirteçlerinden belirleyin. "
 'İlamlarda, kayıtlı avukat belirteci davacı vekilindeyse "muvekkil_taraf": "davaci", '
 'davalı vekilindeyse "muvekkil_taraf": "davali" yazın; belirsizse boş bırakın.'
)

# folded label -> role
_LABELS = []
def _lab(role, *names):
    for n in names: _LABELS.append((n, role))
_lab("AVUKAT","davaci vekili","davacilar vekili","davaci vekilleri","davali vekili","davalilar vekili",
 "davali vekilleri","alacakli vekili","alacaklilar vekili","alacakli vekilleri","borclu vekili",
 "borclular vekili","borclu vekilleri","karsi vekil","karsi taraf vekili","vekil","vekili","vekilleri",
 "avukat","avukati","vekil ad soyad","vekil adi soyadi","hukuki temsilci")
_lab("DAVACI","davaci","davacilar","davaci-karsi davali","davaci / karsi davali","davaci/karsi davali",
 "karsi davaci","davaci adi soyadi","davaci adi soyadi/unvani","davaci unvani","davaci ad soyad")
_lab("DAVALI","davali","davalilar","davali-karsi davaci","davali / karsi davaci","davali/karsi davaci",
 "karsi davali","davali adi soyadi","davali adi soyadi/unvani","davali unvani","davali ad soyad")
_lab("ALACAKLI","alacakli","alacaklilar","alacakli adi soyadi","alacakli adi soyadi/unvani","alacakli adi / unvani","alacakli unvani")
_lab("BORCLU","borclu","borclular","borclu adi soyadi","borclu adi soyadi/unvani","borclu adi / unvani","borclu unvani",
 "asli borclu","asla borclu")
_lab("KISI","kesideci","kesideciler","lehtar","lehtarlar","duzenleyen","duzenleyen kisi","ciranta","cirantalar",
 "ciro eden","ciro edilen","avalist","aval veren","kefil","kefiller","muteselsil kefil","muteselsil kefiller",
 "muteselsil borclu ve kefil","kiraci","kiracilar","kiraya veren","kiralayan","muvekkil","muvekkiller",
 "vekil eden","vekil edenler","veren", "musteri","alici","satici","satici firma","firma","ihbar olunan",
 "mudahil","katilan","musteki","supheli","sanik","tanik","taniklar","mirascisi","mirascilar","miras birakan",
 "hakim","katip","bilirkisi","odeme yapacak","odeyecek","alacakli temsilcisi","temsilci","temsilcisi",
 "yetkili","yetkilisi","imza sahibi","hesap sahibi","hesap sahibi adi","gonderen","karsi taraf")
_lab("GENEL","adi soyadi","ad soyad","ad soyadi","adi-soyadi","adi/soyadi","adi soyadi / unvani","adi soyadi/unvani",
 "ad soyad / unvan","ad soyad/unvan","adi soyadi / unvan","ad soyad / unvani","adi ve soyadi","unvani","unvan",
 "ticaret unvani","ticari unvani","firma unvani","firma adi","sirket adi","sirket unvani","ad-soyad",
 "adi, soyadi","adi soyadi / ticari unvani","adi soyadi/ticari unvani","adi, soyadi / unvani")
_LABEL_MAP={n:r for n,r in _LABELS}

_SUFFIX = re.compile(
 r"(?<![a-z0-9])(?:a\.\s?s\.?|as(?=\s*$)|anonim\s+sirketi|anonim\s+ortakligi|"
 r"ltd\.?\s*(?:sti\.?|sirketi)|limited\s+(?:sti\.?|sirketi)|ltd\.|"
 r"kooperatifi|kooperatif|koop\.?|kollektif\s+sirketi|komandit\s+sirketi|"
 r"kol\.?\s*sti\.?|kom\.?\s*sti\.?|ticaret\s+a\.o\.?)(?![a-z0-9])")

_STOP_COMPANY=set("""davaci davacilar davali davalilar alacakli alacaklilar borclu borclular vekili vekil vekilleri
kesideci lehtar duzenleyen ciranta avalist kefil muteselsil kiraci kiraya veren muvekkil ile ve'nin arasinda
tarafindan sirket sirketi firma unvani unvan adi soyadi lehine aleyhine hakkinda bugun isbu ise ancak
ayrica ayrica hem veya ve'nin a- the h- hukum mahkeme mahkemesi t.c. tc av avukat sayin
terafi tarafindan tarafi tarafinin mukabilinde ilgili sozlesme sozlesmesi imza imzasi""".split())

_COMMON=set("""ve ile veya de da den dan ten tan a e bir bu su o icin gibi ancak ayrica yok yoktur asildir
adres adresi tc kimlik no unvan unvani adi soyadi ad soyad mahkemesi mahkeme icra mudurlugu dairesi
davaci davali alacakli borclu vekil vekili av avukat hukum dava karar esas dosya
banka bankasi turkiye turkiye'si cumhuriyeti sanayi san tic ticaret insaat gida hizmetleri
konya ankara istanbul izmir antalya bursa adana mersin selcuklu
 tl usd eur asliye hukuk ticaret sulh
 asil bilinmiyor?. bilinmiyor belirsiz bos imza imzasi.
""".split())

_SECTOR=set("""san sanayi san. tic ticaret tic. ve insaat ins. ins ithalat ith. ihracat ihr. pazarlama paz.
 nakliyat lojistik turizm enerji gida hizmetleri hizmet sanayii imalat uretim dis ic limited ltd sti""".split())

def _clean_name(name: str) -> str:
    n=name.strip(" \t\r\n:;,.-–—\"'“”[]")
    n=re.sub(r"^\s*(?:\d+\s*[\)./-]\s*)","",n)
    return n.strip(" \t\r\n:;,.-–—\"'“”[]")

def _is_company(name: str) -> bool:
    f=fold(name)
    return bool(_SUFFIX.search(f))

def _company_short(name: str) -> List[str]:
    f=fold(name)
    ms=list(_SUFFIX.finditer(f))
    if not ms: return []
    end=ms[-1].start()
    short=name[:end].strip(" ,.-")
    out=[]
    if len(short)>=3: out.append(short)
    words=short.split()
    while len(words)>1 and fold(words[-1]).strip(".") in _SECTOR | {"ve","&"}:
        words.pop()
    core=" ".join(words).strip(" ,.-")
    if len(core)>=3 and fold(core)!=fold(short) and fold(core) not in _COMMON:
        out.append(core)
    return out

def _lawyers(kayitli=None) -> List[str]:
    vals=[]
    if kayitli is not None:
        vals=list(kayitli)
    try:
        import uyap_v135 as _V135
        vals.extend(str(x.get("adsoyad") or "") for x in _V135.yukle().get("vekiller") or [])
    except Exception:
        pass
    else:
        try:
            import uyap_xml_uretici as U
            for v in (U.VEKILLER or {}).values():
                if isinstance(v,dict):
                    a=(str(v.get("ad") or v.get("adi") or "")+" "+str(v.get("soyad") or v.get("soyadi") or "")).strip()
                    a=a or str(v.get("ad_soyad") or v.get("adsoyad") or "").strip()
                    if a: vals.append(a)
        except Exception:
            pass
        try:
            import json, os
            from pathlib import Path
            kok=Path(os.environ.get("APPDATA") or Path.home())/"UYAP-XML-Kolay-Icra" if os.name=="nt" else Path.home()/".uyap-xml-kolay-icra"
            ay=json.loads((kok/"ayarlar.json").read_text(encoding="utf-8"))
            for k in ("vekil_ad_soyad","avukat_ad_soyad"):
                if isinstance(ay.get(k),str): vals.append(ay[k])
            for x in ay.get("kayitli_avukatlar") or []:
                if isinstance(x,str): vals.append(x)
        except Exception:
            pass
    out=[]; seen=set()
    for v in vals:
        if isinstance(v,dict):
            v=v.get("ad_soyad") or v.get("adsoyad") or ((str(v.get("ad") or "")+" "+str(v.get("soyad") or "")).strip())
        n=re.sub(r"^\s*(?:Av\.?|Avukat|AV\.?|AVUKAT)\s+","",str(v or "").strip(),flags=re.I).strip()
        k=re.sub(r"\s+"," ",fold(n))
        if k and k not in seen:
            seen.add(k);out.append(n)
    return out

def _upper_start(w: str) -> bool:
    return bool(w) and (w[0].isupper() or w[0].isdigit())

def _cut_value(v: str) -> str:
    # Kes: parantez içi kimlik, TC/VKN, adres, bir sonraki etiket vb.
    f=fold(v)
    pats=[
      r"\s*[\[\(]",
      r"\s+[-–—]\s+",
      r"\s*[|]\s*",
      r"[,;]?\s+(?:t\.?\s?c\.?(?:\s+kimlik)?|tckn|vkn|v\.\s?k\.\s?n|vergi|mersis|mers[ıi]s|adres|adresi|tel|telefon|gsm|iban|baro|sicil|uets|dogum|baba|anna|ana adi)\b",
      r"\s+\d{10,16}\b",
      r"\s{3,}(?=[a-z])",
    ]
    cut=len(v)
    for p in pats:
        m=re.search(p,f)
        if m and m.start()<cut:
            # şirket adının başındaki parantez değilse
            cut=m.start()
    return v[:cut].strip()

def _split_people(v: str) -> List[str]:
    f=fold(v)
    if _is_company(v):
        # birden çok şirket noktalı virgülle ayrılabilir
        return [x.strip() for x in re.split(r"\s*;\s*|\s*,\s*(?=\d+\s*[\).])",v) if x.strip()]
    return [x.strip() for x in re.split(r"\s*(?:;|,|\s+/\s+|(?<!\w)ve(?!\w)|(?<!\w)VE(?!\w))\s*",_protect_split(v)) if x.strip()]

def _protect_split(v):
    return v

def _label_parts(line: str):
    """Satır başındaki etiketi ve değeri döndürür."""
    f=fold(line)
    m=re.match(r"^\s*(?:(?:\d+\s*[\).\]]|[-*•])\s*)?([a-z][a-z0-9 ./,\-()]{1,48}?)\s*(?::|=|\s[-–—]\s|\t)\s*(.*)$",f)
    if not m:
        t=f.strip()
        if t in _LABEL_MAP: return t, "", True
        return None
    lab=re.sub(r"\s+"," ",m.group(1).strip())
    lab=re.sub(r"\s*\(\s*(?:ler|lar|i|leri)\s*\)$","",lab)
    lab=re.sub(r"\s+\d+$","",lab)
    if lab not in _LABEL_MAP:
        # "Davacı Vekili Av." gibi etiketler
        return None
    start=m.start(2)
    return lab,line[start:],True

_CAPS_WORD=r"[A-ZÇĞİÖŞÜÂÎÛ][A-Za-zÇĞİÖŞÜçğıöşüÂâÎîÛû']*"

def _extract_names(metin: str) -> List[Tuple[str,str]]:
    found=[]
    current_role=""
    lines=metin.splitlines()
    for i,line in enumerate(lines):
        # Aynı satırda birden fazla etiket olabilir: "Davacı: X  Davalı: Y"
        segments=[line]
        f=fold(line)
        cuts=[]
        for m in re.finditer(r"(?:\s{2,}|\t+|\s*[|;]\s*)(?=(?:davaci|davali|alacakli|borclu|vekil|kefil|muteselsil kefil|kesideci|lehtar|adi soyadi)[a-z /-]{0,18}\s*:)",f):
            cuts.append((m.start(),m.end()))
        if cuts:
            segments=[];p=0
            for a,b in cuts:
                segments.append(line[p:a]);p=b
            segments.append(line[p:])
        for seg in segments:
            lp=_label_parts(seg)
            if not lp:
                continue
            lab,val,_=lp
            role=_LABEL_MAP[lab]
            if role=="GENEL":
                role=current_role if current_role in ("DAVACI","DAVALI","ALACAKLI","BORCLU","AVUKAT") else "KISI"
            elif role!="AVUKAT":
                current_role=role
            if not val.strip() and i+1<len(lines):
                nxt=lines[i+1].strip()
                if nxt and not _label_parts(nxt):
                    val=nxt
            val=_cut_value(val)
            if not val: continue
            for part in _split_people(val):
                part=re.sub(r"^\s*\d+\s*[\).]\s*","",part).strip()
                p_role=role
                m_av=re.match(r"^(?:stj\.?\s*)?(?:av\.?|avukat)\s+",fold(part))
                if m_av:
                    part=part[m_av.end():]
                    p_role="AVUKAT"
                part=_clean_name(part) if not _is_company(part) else part.strip(" \t,;")
                if not part or len(part)<3 or len(part)>150: continue
                fp=fold(part)
                if fp in ("yok","yoktur","asil","asilen","kendisi","bos","-","bulunmuyor") or fp in _COMMON: continue
                if re.fullmatch(r"[\d\s./-]+",part): continue
                # Etiket sonrası cümle/karar metni olmamalı
                words=part.split()
                if len(words)>10: continue
                if _is_company(part):
                    if p_role in ("KISI","AVUKAT") and p_role!="AVUKAT":
                        p_role="SIRKET"
                    elif p_role=="AVUKAT":
                        p_role="SIRKET"
                else:
                    # Çok kelimeli normal cümleleri ele: ilk iki kelime büyük harfle başlamalı,
                    # tamamı küçük harfli kısa isim de (2-4 kelime) kabul edilir.
                    if len(words)>5: continue
                    if not all(_upper_start(w) or fold(w) in ("ve","bin","ibn") for w in words):
                        if not (part==part.lower() and 2<=len(words)<=4):
                            continue
                found.append((part,p_role))

    # Av. / Avukat ile başlayan adlar
    f=fold(metin)
    for m in re.finditer(r"(?<![a-z0-9])(?:stj\.?\s*)?(?:av\.|avukat\b|av\b)\s*",f):
        # "av" tek başına yalnızca nokta veya boşlukla
        rest=metin[m.end():m.end()+100]
        wm=list(re.finditer(r"[^\W\d_]+(?:'[^\W\d_]+)?\.?",rest.split("\n")[0],flags=re.U))
        got=[]
        pos=0
        line=rest.split("\n")[0]
        for w in re.finditer(r"\S+",line):
            word=w.group(0)
            core=word.rstrip(",;:")
            if not core or not core[0].isalpha() or not core[0].isupper(): break
            if fold(core).strip(".,") in ("baro","barosu","tck","tc","ve","ile","tarafindan","adres","uets","sicil"): 
                break
            got.append(core)
            if w.group(0)!=core or len(got)>=4: 
                if len(got)>=4: pass
                break
            # İki kelimeden sonra küçük harfli bağlaç vb. doğal olarak durur.
            if len(got)==3:
                break
        while len(got)>0 and fold(got[-1]).strip(".") in ("davaci","davali","alacakli","borclu"):
            got.pop()
        # Avukat adları çoğunlukla 2 kelime; 3. kelime cümle başı değilse... 
        if len(got)==3:
            # Eğer üçüncü kelime hukuki bir terimse at
            if fold(got[-1]).strip(".") in ("konya","ankara","istanbul","mahkemesi","asil","imza","imzasi"):
                got.pop()
        if len(got)>=2:
            found.append((" ".join(got).strip(" .") if not got[-1].endswith(".") else " ".join(got), "AVUKAT"))
        elif len(got)==1 and len(got[0])>=3:
            found.append((got[0],"AVUKAT"))

    # Etiketsiz şirket adları
    for lm in re.finditer(r"[^\n]+",metin):
        line=lm.group(0); fl=fold(line)
        for sm in _SUFFIX.finditer(fl):
            prefix=line[:sm.start()]
            # geriye doğru kelimeleri topla
            words=list(re.finditer(r"\S+",prefix))
            start=sm.start()
            count=0
            for w in reversed(words):
                word=w.group(0)
                fw=fold(word)
                if word.endswith(( ":",",",";")):
                    break
                if ":" in word:
                    # "Davacı:ALFA"
                    idx=word.rfind(":")
                    tail=word[idx+1:]
                    if tail and _upper_start(tail):
                        start=w.start()+idx+1
                    break
                clean=fw.strip("([{\"'“”")
                if clean in _STOP_COMPANY or clean in ("ve'nin",):
                    break
                if re.fullmatch(r"\d+\.",word): break
                if not (_upper_start(word.lstrip("([{\"'“”")) or fw in ("ve","&","-")):
                    break
                st=w.start()
                if word[0] in "([{\"'“”":
                    start=w.start()+1
                    count+=1
                    break
                start=st;count+=1
                if count>=10: break
            if count:
                name=line[start:sm.end()].strip(" \t,;:-–—")
                # şirket adının başındaki 've' gibi bağlaçları at
                while re.match(r"^(?:ve|VE|&|-)\s+",name):
                    name=name.split(None,1)[1]
                if len(name.split())>=2 or (len(name.split())==1 and not _SUFFIX.fullmatch(fold(name))):
                    found.append((name,"SIRKET"))
    return found

def _word_pattern(variant: str) -> str:
    words=fold(variant).split()
    return r"(?<![a-z0-9_])"+r"\s+".join(re.escape(w) for w in words)+r"(?![a-z0-9_])"


def _structured_names(metin: str) -> List[Tuple[str,str]]:
    """XML kontrolüne verilen JSON önizlemesi ve XML alanlarından adları çıkarır."""
    out=[]
    if "TAKİP TALEBİ ÖNİZLEMESİ:" not in metin and "<dosya" not in metin:
        return out
    import json, html
    role=""
    for line in metin.splitlines():
        m=re.match(r'\s*"(alacaklilar|borclular|vekiller|borclu_vekilleri|alacak_kalemleri)"\s*:',line)
        if m:
            role={"alacaklilar":"ALACAKLI","borclular":"BORCLU","vekiller":"AVUKAT","borclu_vekilleri":"AVUKAT"}.get(m.group(1),"")
        if role:
            m=re.match(r'\s*"(ad|adi|ad_soyad|adsoyad|unvan|isim)"\s*:\s*("(?:[^"\\]|\\.)*")',line)
            if m:
                try: n=json.loads(m.group(2)).strip()
                except Exception: n=""
                if len(n)>=3: out.append((n,role))
    for tag in re.finditer(r"<([A-Za-z][\w]*)\b([^<>]*)>",metin):
        attrs=dict((k,html.unescape(v)) for k,v in re.findall(r'([\w]+)\s*=\s*"([^"]*)"',tag.group(2)))
        ad=attrs.get("adi") or attrs.get("ad") or attrs.get("kurumAdi") or ""
        soy=attrs.get("soyadi") or attrs.get("soyad") or ""
        n=(ad+" "+soy).strip()
        if len(n)>=3:
            out.append((n,"AVUKAT" if "vekil" in tag.group(1).lower() else ("SIRKET" if _is_company(n) else "KISI")))
    for m in re.finditer(r"<(adi|ad|adSoyad|ad_soyad|unvan|unvani)>([^<>]{3,150})</\1>",metin,re.I):
        out.append((html.unescape(m.group(2)).strip(),"KISI"))
    # Ayrı XML öğelerindeki ad ve soyadı birleştir.
    for m in re.finditer(r"<adi>([^<>]+)</adi>\s*<soyadi>([^<>]+)</soyadi>",metin,re.I):
        out.append((html.unescape(m.group(1)+" "+m.group(2)).strip(),"KISI"))
    return out


class Maske:
    """Birden çok metin parçası arasında tek, tutarlı eşleme."""
    def __init__(self, texts: List[str], kayitli=None):
        import uyap_v129 as V
        self.V=V
        full="\n".join(t for t in texts if t)
        self.base_texts=[]
        self.harita: Dict[str,str]={}
        # Unlabeled address fallback: mahalle + cadde/sokak içeren satır bölümleri
        prepared=[self._ek_adresler(t) for t in texts]
        # Sayı ve adres maskeleme: tek metin gibi ortak numaralandırma
        joined="\n\u241e\n".join(prepared)
        masked, base=V.maskele(joined)
        parts=masked.split("\n\u241e\n")
        if len(parts)!=len(texts):
            parts=[];base={}
            # Son derece seyrek: ayraç etkilenirse parça parça ve ortak hizalama
            parts=[]; base={}
            for t in prepared:
                m,h=V.maskele(t)
                rev={v:k for k,v in base.items()}
                for tok,val in h.items():
                    if val in rev:
                        m=m.replace(tok,"\u241d"+rev[val]+"\u241c")
                    else:
                        typ=tok[1:].rsplit("_",1)[0]
                        n=1
                        while f"[{typ}_{n}]" in base: n+=1
                        nt=f"[{typ}_{n}]";base[nt]=val;rev[val]=nt
                        m=m.replace(tok,"\u241d"+nt+"\u241c")
                parts.append(m.replace("\u241d","").replace("\u241c",""))
        self.harita.update(base)
        self.harita.update(self._extra)
        self._entities=[]
        self._build(full,kayitli)
        self.texts=[self._replace(p) for p in parts]

    def _ek_adresler(self,t: str)->str:
        if not hasattr(self,"_extra"): self._extra={}
        if not t: return t
        # Etiketsiz, mahalle + sokak/cadde içeren adresler
        pat=re.compile(r"(?:[^\s,;:]+\s+){0,2}[^\s,;:]+\s+(?:Mahallesi|Mah\.|MAHALLESİ|MAH\.|Mh\.|MH\.)\s*,?\s*[^\n;]{3,160}",re.U)
        def rep(m):
            s=m.group(0)
            if not re.search(r"(?:cad|cadde|sok|sokak|bulvar|blv|sk\.|cd\.)",fold(s)):
                return s
            # "Adres:" etiketi zaten varsa mevcut maskelemeye bırak
            before=t[t.rfind("\n",0,m.start())+1:m.start()]
            if re.search(r"adres(?:i)?\s*[:\-]",fold(before+s)):
                return s
            prefix=""
            # Mahalle sözcüğünden önceki "Davacı:" etiketi ve ayırıcıları koru.
            mah=re.search(r"(?:Mahallesi|Mah\.|MAHALLESİ|MAH\.|Mh\.|MH\.)",s,re.I)
            head=s[:mah.start()] if mah else s
            seps=list(re.finditer(r":\s*|\s[-–—]\s",head))
            if seps:
                prefix=s[:seps[-1].end()];s=s[len(prefix):]
            for k,v in self._extra.items():
                if v==s.strip(): return prefix+k
            n=101+len(self._extra)
            tok=f"[ADRES_{n}]"
            self._extra[tok]=s.strip()
            return prefix+tok
        return pat.sub(rep,t)

    def _build(self,full: str,kayitli):
        entities=[]
        index={}
        lawyers=_lawyers(kayitli)
        ff=fold(full)
        for i,l in enumerate(lawyers,1):
            tok="[KAYITLI_AVUKAT]" if i==1 else f"[KAYITLI_AVUKAT_{i}]"
            # Birden fazla kayıtlı avukatta ilk avukatın belirteci sabittir.
            if re.search(_word_pattern(l),ff) or any(
                len(w)>=3 for w in fold(l).split()[-1:] if re.search(_word_pattern(w),ff)
            ):
                e={"name":l,"role":"AVUKAT","token":tok,"saved":True,"aliases":[]}
                entities.append(e); index[re.sub(r"\s+"," ",fold(l))]=e
            else:
                # bulanık eşleşme için sakla
                pass

        counters={}
        structured=_structured_names(full)
        extracted=_extract_names(full)
        # Yapılandırılmış alanda rol varsa öncelik ver; aynı adın tam hâli korunsun.
        extracted=structured+extracted if structured else extracted
        for name,role in extracted:
            key=re.sub(r"\s+"," ",fold(name)).strip()
            if not key: continue
            ex=index.get(key)
            if ex is None:
                # şirket kısa adı / şirket tam adı
                for e in entities:
                    if e.get("saved"):
                        if role=="AVUKAT" and self.V.avukat_eslesir_mi(e["name"],name):
                            ex=e;e["aliases"].append(name);break
                    elif (_is_company(e["name"]) or _is_company(name)):
                        a={re.sub(r"\s+"," ",fold(e["name"]))} | {fold(x) for x in _company_short(e["name"])}
                        b={key} | {fold(x) for x in _company_short(name)}
                        if a & b:
                            ex=e
                            if len(name)>len(e["name"]):
                                e["aliases"].append(e["name"]);e["name"]=name
                            else:e["aliases"].append(name)
                            if e["role"]=="SIRKET" and role in ("DAVACI","DAVALI","ALACAKLI","BORCLU"):
                                e["role"]=role
                            break
            if ex is None and role=="AVUKAT":
                # İlk kayıtlı avukat yalnızca bulanık biçimde geçiyorsa
                for i,l in enumerate(lawyers,1):
                    if self.V.avukat_eslesir_mi(l,name):
                        tok="[KAYITLI_AVUKAT]" if i==1 else f"[KAYITLI_AVUKAT_{i}]"
                        ex=next((e for e in entities if e["token"]==tok),None)
                        if ex is None:
                            ex={"name":l,"role":"AVUKAT","token":tok,"saved":True,"aliases":[name]}
                            entities.append(ex)
                        else: ex["aliases"].append(name)
                        break
            if ex is not None:
                index[key]=ex
                # Kişi önce genel KISI olarak bulunduysa daha belirgin rolü kullan
                if not ex.get("saved") and ex["role"] in ("KISI",) and role in ("DAVACI","DAVALI","ALACAKLI","BORCLU","AVUKAT"):
                    ex["role"]=role
                continue
            e={"name":name,"role":role,"token":"","saved":False,"aliases":[]}
            entities.append(e);index[key]=e

        for e in entities:
            if not e["token"]:
                r=e["role"];counters[r]=counters.get(r,0)+1
                e["token"]=f"[{r}_{counters[r]}]"
            self.harita[e["token"]]=e["name"]

        variants={}
        def add(v,e,priority):
            v=v.strip()
            if len(v)<3: return
            k=re.sub(r"\s+"," ",fold(v))
            old=variants.get(k)
            if old is None or priority>old[1]:
                variants[k]=(e["token"],priority)

        for e in entities:
            names=[e["name"]]+e["aliases"]
            pri=3 if e.get("saved") else 2
            for n in names:
                add(n,e,pri+2)
                if _is_company(n):
                    for sh in _company_short(n):
                        add(sh,e,pri)
                else:
                    ws=[w.strip(".,") for w in n.split() if w.strip(".,")]
                    if len(ws)>=2:
                        sur=ws[-1]
                        if len(sur)>=3 and fold(sur) not in _COMMON:
                            add(sur,e,pri)
                        for first in ws[:-1]:
                            if len(first)>=3 and fold(first) not in _COMMON:
                                add(first,e,pri-1)
        self.variants=variants
        keys=sorted(variants,key=len,reverse=True)
        if keys:
            self.pattern=re.compile(r"(?<![a-z0-9_])(?:"+"|".join(
                r"\s+".join(re.escape(w) for w in k.split()) for k in keys)+r")(?![a-z0-9_])")
        else:
            self.pattern=None

    def _replace(self,t: str)->str:
        if not t or self.pattern is None: return t
        out=[]
        last=0
        for m in TOKEN_RE.finditer(t):
            out.append(self._replace_seg(t[last:m.start()]))
            out.append(m.group(0));last=m.end()
        out.append(self._replace_seg(t[last:]))
        return "".join(out)

    def _replace_seg(self,s: str)->str:
        f=fold(s)
        out=[];last=0
        for m in self.pattern.finditer(f):
            k=re.sub(r"\s+"," ",f[m.start():m.end()])
            tok,pri=self.variants[k]
            orig=s[m.start():m.end()]
            # Tek kelimelik ad parçası küçük harfli sıradan kelimeyse metni bozma.
            if pri<4 and " " not in k and orig and orig[0].islower():
                # yine de soyadı küçük harfle yazılmış olabilir; tam küçük harfli belgede maskele
                if not s.islower():
                    continue
            out.append(s[last:m.start()]);out.append(tok);last=m.end()
        out.append(s[last:])
        return "".join(out)


def maskele(metin: str, kayitli=None) -> Tuple[str,Dict[str,str]]:
    if not metin: return "",{}
    m=Maske([metin],kayitli)
    return m.texts[0],m.harita


def coz(veri: Any,harita: Dict[str,str]) -> Tuple[Any,List[str]]:
    missing=[]
    def walk(o,path):
        if isinstance(o,str):
            def rep(m):
                tok=m.group(0)
                if tok in (harita or {}): return harita[tok]
                missing.append(path or tok)
                return tok
            return TOKEN_RE.sub(rep,o)
        if isinstance(o,list): return [walk(v,f"{path}[{i}]") for i,v in enumerate(o)]
        if isinstance(o,dict): return {k:walk(v,f"{path}.{k}" if path else str(k)) for k,v in o.items()}
        return o
    return walk(veri,""),list(dict.fromkeys(missing))


def sayfa_metinli(text: str)->bool:
    return len(re.sub(r"\s+","",text or ""))>=20


class GorselListesi(list):
    """Metin katmanı olan PDF sayfalarının görüntülerini işaretler; yerel önizleme korunur."""
    def __init__(self,items=(),metinli=()):
        super().__init__(items)
        self.metinli_indeksler=set(metinli)

    def __getitem__(self,key):
        r=super().__getitem__(key)
        if isinstance(key,slice):
            idx=range(*key.indices(len(self)))
            return GorselListesi(r,[j for j,i in enumerate(idx) if i in self.metinli_indeksler])
        return r


def gonderilecek_gorseller(gorseller):
    idx=getattr(gorseller,"metinli_indeksler",None)
    if not idx: return gorseller
    return [g for i,g in enumerate(gorseller) if i not in idx]


def metin_mi(metin: str)->bool:
    return bool(metin and len(metin.strip())>30)
