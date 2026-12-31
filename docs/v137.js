(function (root) {
  "use strict";
  var MASAUSTU = !!document.querySelector('[data-alan="senet.tur"]');
  var SERH = { karsiliksiz: "Karşılıksız (para yetersizliği)", hesap_kapali: "Hesap kapalı", imza_farkli: "İmza farklı", diger: "Diğer" };
  var yerelSon = null;

  function seriAyir(cekNo, seri) {
    var no = String(cekNo || "").trim();
    var s = String(seri || "").trim();
    if (s || !no) return { cek_no: no, seri_kodu: s };
    var m = no.match(/^([A-Za-zÇĞİÖŞÜçğıöşü]{1,6})\s*[-\/]?\s*(\d{3,})$/);
    if (m) return { cek_no: m[2], seri_kodu: m[1].toLocaleUpperCase("tr-TR") };
    return { cek_no: no, seri_kodu: "" };
  }
  function duz(a) {
    if (a && typeof a === "object") return a.deger == null ? "" : String(a.deger).trim();
    return a == null ? "" : String(a).trim();
  }
  function turkceDesen(d) {
    var m = { "İ":"İIıi", "ı":"İIıi", "Ş":"Şş", "ş":"Şş", "Ç":"Çç", "ç":"Çç", "Ğ":"Ğğ", "ğ":"Ğğ", "Ö":"Öö", "ö":"Öö", "Ü":"Üü", "ü":"Üü", "I":"İIıi", "i":"İIıi" };
    var out="", cls=false;
    for(var i=0;i<d.length;i++){
      var c=d[i];
      if(c===String.fromCharCode(92)){out+=c+(d[i+1]||"");i++;continue;}
      if(c==="[")cls=true;
      if(c==="]")cls=false;
      out+=m[c]?(cls?m[c]:"["+m[c]+"]"):c;
    }
    return out;
  }
  function tek(t, desen) {
    var re = new RegExp(turkceDesen(desen), "gi"), m, out = [];
    while ((m = re.exec(t))) { out.push(m[1].trim()); if (!re.global) break; }
    return out.length === 1 ? out[0] : "";
  }
  function tarihDuz(s) { return String(s || "").replace(/[.\-]/g, "/"); }
  function serhTuruBul(t) {
    t = String(t || "").replace(/İ/g,"i").replace(/I/g,"ı").toLowerCase();
    if (/hesap\s+kapal[ıiİI]/i.test(t)) return "hesap_kapali";
    if (/imza\s*(uyu[Şş]mazl[ıiİI][ğgĞ][ıiİI]|farkl[ıiİI]|benzemiyor)|imzalar\s+farkl[ıiİI]/i.test(t)) return "imza_farkli";
    if (/kar[Şş][ıiİI]l[ıiİI][ğgĞ][ıiİI]\s+yoktur|kar[Şş][ıiİI]l[ıiİI]ks[ıiİI]zd[ıiİI]r|kar[Şş][ıiİI]l[ıiİI]ks[ıiİI]z/i.test(t)) return "karsiliksiz";
    return "";
  }
  function cekMetinCikar(metin) {
    var t = String(metin || ""), out = {}, up = t.toLocaleUpperCase("tr-TR");
    if (t.replace(/\s/g, "").length < 8) return out;
    if (!/(^|[^\p{L}\p{N}_])(ÇEK|CEK)(?=$|[^\p{L}\p{N}_])|KEŞİDE|KESİDE|MUHATAP|KARŞILIKSIZ|KARSILIKSIZ/u.test(up)) return out;
    if (/BONO/.test(up) && !/ÇEK|CEK/.test(up)) return out;
    var tarih = "(\\d{1,2}[./\\-]\\d{1,2}[./\\-]\\d{4})";
    var tutar = tek(t, "(?:ÇEK\\s+BEDEL[İI]|TUTAR|BEDEL)\\s*[:\\-]?\\s*#?\\s*([\\d]{1,3}(?:\\.\\d{3})+(?:,\\d{2})?|\\d+(?:,\\d{2})?)");
    if (tutar) out.tutar = tutar;
    var paralar = [[/\bCHF\b|FRANK/, "CHF"], [/\bGBP\b|STERL/, "GBP"], [/\bUSD\b|DOLAR/, "USD"], [/\bEUR\b|EURO/, "EUR"], [/\bTL\b|TRY|TÜRK LİRASI|₺/, "TL"]];
    for (var i = 0; i < paralar.length; i++) if (paralar[i][0].test(up)) { out.para = paralar[i][1]; break; }
    var tz = tek(t, "(?:TANZ[İI]M|KEŞ[İI]DE|KESIDE|DÜZENLEME)\\s*(?:TAR[İI]H[İI])?\\s*[:\\-]?\\s*" + tarih);
    if (tz) out.tanzim = tarihDuz(tz);
    var ib = tek(t, "İBRAZ\\s*(?:TAR[İI]H[İI])?\\s*[:\\-]?\\s*" + tarih) || tek(t, "IBRAZ\\s*(?:TAR[İI]H[İI])?\\s*[:\\-]?\\s*" + tarih);
    if (ib) { out.ibraz_tarihi = tarihDuz(ib); out.vade = out.ibraz_tarihi; }
    var sh = tek(t, "(?:KARŞILIKSIZDIR\\s+ŞERH[İIiı]|ŞERH[İIiı]?\\s+TAR[İIiı]H[İIiı])\\s*[:\\-]?\\s*" + tarih);
    if (sh) out.serh_tarihi = tarihDuz(sh);
    else if (out.ibraz_tarihi) out.serh_tarihi = out.ibraz_tarihi;
    var yer = tek(t, "(?:TANZ[İI]M|KEŞ[İI]DE|KESIDE)\\s+YER[İI]\\s*[:\\-]?\\s*([^\\n\\d]{2,40})");
    if (yer) out.tanzim_yeri = yer;
    var oy = tek(t, "ÖDEME\\s+YER[İI]\\s*[:\\-]?\\s*([^\\n\\d]{2,40})");
    if (oy) out.odeme_yeri = oy;
    var seri = tek(t, "SER[İI]\\s*KODU\\s*[:\\-]?\\s*([A-Za-zÇĞİÖŞÜçğıöşü0-9]{1,8})");
    var no = tek(t, "(?:ÇEK\\s*(?:NO|NUMARASI)|CEK\\s*(?:NO|NUMARASI))\\s*[:\\-]?\\s*([A-Za-zÇĞİÖŞÜçğıöşü]{0,6}\\s*\\d{3,})");
    if (no) { var ay = seriAyir(no, seri); out.cek_no = ay.cek_no; if (ay.seri_kodu) seri = ay.seri_kodu; }
    if (seri) out.seri_kodu = seri.toLocaleUpperCase("tr-TR");
    var banka = tek(t, "(?:DÜZENLEYEN\\s+BANKA|MUHATAP\\s+BANKA|BANKA(?:\\s+ADI)?)\\s*[:\\-]?\\s*([^\\n]{3,60})");
    if (banka) out.banka_adi = banka;
    var sube = tek(t, "ŞUBE(?:\\s+ADI)?\\s*[:\\-]\\s*([^\\n]{2,40})");
    if (sube) out.banka_sube_adi = sube;
    var kod = tek(t, "ŞUBE\\s+KODU\\s*[:\\-]?\\s*(\\d{2,6})");
    if (kod) out.banka_sube_kod = kod;
    var hesap = tek(t, "(?:HESAP|KOÇAN|KOCAN)\\s*(?:NO|NUMARASI)\\s*[:\\-]?\\s*([A-Za-z0-9\\-]{3,30})");
    if (hesap) out.hesap_no = hesap;
    var st = serhTuruBul(t);
    if (st) out.serh_turu = st;
    var kismi = tek(t, "(?:KISM[İI]\\s+ÖDENEN|ÖDENEN\\s+TUTAR|KISM[İI]\\s+ÖDEME)\\s*[:\\-]?\\s*([\\d]{1,3}(?:\\.\\d{3})+(?:,\\d{2})?|\\d+(?:,\\d{2})?)");
    if (kismi) out.kismi_odenen = kismi;
    out.tur = "cek";
    return out;
  }

  function alan(yol) { return document.querySelector('[data-alan="' + yol + '"]'); }
  function setVal(el, v) {
    if (!el || v == null || v === "") return;
    el.value = v;
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }
  function cekMi() {
    if (MASAUSTU) { var t = alan("senet.tur"); return t && t.value === "cek"; }
    var b = document.querySelector(".sekme-btn.aktif");
    return !!(b && b.dataset.tur === "cek") || !!document.querySelector(".ev-ibraz");
  }

  function masaustuMigrasyon() {
    if (!MASAUSTU) return;
    if (!alan("senet.tur") || alan("senet.tur").value !== "cek") return;
    var no = alan("senet.cek_no"), seri = alan("senet.seri_kodu");
    if (no && seri && !String(seri.value || "").trim()) {
      var a = seriAyir(no.value, "");
      if (a.seri_kodu) { no.value = a.cek_no; seri.value = a.seri_kodu; }
    }
  }
  var serhElle = false;
  function serhEsitle() {
    if (!MASAUSTU || serhElle) return;
    var ib = alan("senet.vade"), sh = alan("senet.serh_tarihi");
    if (!cekMi() || !ib || !sh) return;
    if (!String(sh.value || "").trim() || sh.dataset.v137oto === "1") {
      sh.value = ib.value || "";
      sh.dataset.v137oto = "1";
    }
  }
  function mobilEvrak(idx) {
    try {
      var b = root.UYAP_BRIDGE && root.UYAP_BRIDGE.v140;
      if (b) return b.state.evraklar[idx];
    } catch (e) {}
    return null;
  }

  function imzaNotu() {
    var sel = MASAUSTU ? alan("senet.serh_turu") : null;
    if (!sel) return;
    var not = document.getElementById("v137ImzaNotu");
    if (!not) {
      not = document.createElement("div");
      not.id = "v137ImzaNotu";
      not.style.cssText = "display:none;color:#92400e;background:#fffbeb;border-left:4px solid #d97706;padding:6px 8px;margin-top:4px";
      not.textContent = "İmza farklılığı bir karşılıksızlık şerhi değildir. %10 çek tazminatı ve karşılıksız çek kuralları ayrıca kontrol edilmelidir.";
      sel.parentNode.appendChild(not);
    }
    not.style.display = sel.value === "imza_farkli" ? "block" : "none";
  }

  function mobilKartlariHazirla() {
    if (MASAUSTU) return;
    document.querySelectorAll("#evrakListesi .alt-kart").forEach(function (kart, idx) {
      var sel = kart.querySelector(".ev-serh-turu");
      if (!sel) return;
      var n = kart.querySelector(".v137MobilImza");
      if (!n) {
        n = document.createElement("div");
        n.className = "v137MobilImza";
        n.style.cssText = "display:none;color:#92400e;background:#fffbeb;border-left:4px solid #d97706;padding:6px 8px;margin-top:4px;font-size:13px";
        n.textContent = "İmza farklılığı bir karşılıksızlık şerhi değildir. %10 çek tazminatı ve karşılıksız çek kuralları ayrıca kontrol edilmelidir.";
        sel.parentNode.appendChild(n);
      }
      n.style.display = sel.value === "imza_farkli" ? "block" : "none";
    });
  }

  function yerelTaraflar(t) {
    var out = {};
    function al(re) { var m = String(t || "").match(re); return m ? m[1].trim() : ""; }
    var akt = [["alacakli", "(?:Alacaklı|Lehtar)"], ["borclu", "(?:Borçlu|Keşideci|Düzenleyen)"]];
    akt.forEach(function (x) {
      var ad = "";
      String(t || "").split(/\r?\n/).forEach(function (l) {
        var m = l.match(new RegExp("^\\s*" + x[1] + "\\s*:\\s*(.+)$", "i"));
        if (m && !ad) ad = m[1].trim();
      });
      var kim = al(new RegExp("^\\s*" + x[1] + "\\s+(?:TC(?:\\s*Kimlik)?(?:\\s*No)?|VKN|Vergi\\s*No)\\s*:\\s*(\\d{10,11})\\s*$", "im"));
      var adr = al(new RegExp("^\\s*" + x[1] + "\\s+Adres(?:i)?\\s*:\\s*([^\\n]+)$", "im"));
      if (ad || kim) {
        out[x[0]] = { ad: ad, kimlik: kim, adres: adr, tip: kim.length === 10 || /limited|ltd|anonim|şirket|a\.ş/i.test(ad) ? "kurum" : "kisi" };
      }
    });
    return out;
  }

  function eksikler() {
    var out = [];
    function ekle(no, alanAd, v) {
      if (!String(v == null ? "" : v).trim()) out.push((no || "") + alanAd);
    }
    if (MASAUSTU) {
      if (!alan("senet.tur") || alan("senet.tur").value !== "cek") return out;
      [["vade","İbraz Tarihi"],["cek_no","Çek Numarası"],["seri_kodu","Seri Kodu"],["banka_adi","Düzenleyen Banka"],["banka_sube_adi","Şube"],["serh_tarihi","Karşılıksızdır Şerhi Tarihi"]].forEach(function (x) {
        var e=alan("senet."+x[0]); ekle("",x[1],e && e.value);
      });
      if (typeof ekBonolar !== "undefined") ekBonolar.forEach(function (b,i) {
        [["vade","İbraz Tarihi"],["cek_no","Çek Numarası"],["seri_kodu","Seri Kodu"],["banka_adi","Düzenleyen Banka"],["banka_sube_adi","Şube"],["serh_tarihi","Karşılıksızdır Şerhi Tarihi"]].forEach(function(x){
          ekle((i+2)+". çek: ",x[1],x[0]==="serh_tarihi"?(b.serh_tarihi||b.vade):b[x[0]]);
        });
      });
    } else {
      var b=root.UYAP_BRIDGE && root.UYAP_BRIDGE.v140;
      if (!b || b.state.tur!=="cek") return out;
      b.state.evraklar.forEach(function(ev,i){
        [["ibraz_tarihi","İbraz Tarihi"],["cek_no","Çek Numarası"],["seri_kodu","Seri Kodu"],["banka_adi","Düzenleyen Banka"],["banka_sube_adi","Şube"],["serh_tarihi","Karşılıksızdır Şerhi Tarihi"]].forEach(function(x){
          ekle(b.state.evraklar.length>1?(i+1)+". çek: ":"",x[1],x[0]==="serh_tarihi"?(ev.serh_tarihi||ev.ibraz_tarihi):ev[x[0]]);
        });
      });
    }
    return out;
  }

  function raporEkle() {
    if (!root.UYAP_V136 || root.UYAP_V136.__v137) return;
    var eski = root.UYAP_V136.raporOlustur;
    if (typeof eski !== "function") return;
    root.UYAP_V136.raporOlustur = function () {
      var r = eski.apply(this, arguments);
      try {
        if (!r || r.tur !== "cek") return r;
        eksikler().forEach(function (ad) { r.bulgular.push({ seviye: "kirmizi", metin: ad + " boş veya Okunamadı — elle girin." }); });
        var farkli = false;
        document.querySelectorAll('[data-alan="senet.serh_turu"], .ev-serh-turu, [data-ekalan="serh_turu"]').forEach(function (s) { if (s.value === "imza_farkli") farkli = true; });
        if (farkli) r.bulgular.push({ seviye: "sari", metin: "Şerh türü İmza farklı: bu bir karşılıksızlık şerhi değildir. %10 çek tazminatı ve karşılıksız çek kuralları kontrol edilmelidir." });
      } catch (e) {}
      return r;
    };
    root.UYAP_V136.__v137 = true;
  }

  function xmlDenKayit(xml) {
    var doc = new DOMParser().parseFromString(xml, "application/xml");
    return Array.prototype.map.call(doc.getElementsByTagName("cek"), function (c) {
      var a = seriAyir(c.getAttribute("seriNo") || "", "");
      var ib = c.getAttribute("ibrazTarihi") || "";
      return { cek_no:a.cek_no, seri_kodu:a.seri_kodu, ibraz_tarihi:ib, serh_tarihi:ib, serh_turu:"" };
    });
  }

  function mevcutCekler(xml) {
    var cekler=[];
    if (MASAUSTU) {
      if (alan("senet.tur") && alan("senet.tur").value==="cek") {
        var v=function(k){var e=alan("senet."+k);return e?String(e.value||"").trim():"";};
        cekler.push({cek_no:v("cek_no"),seri_kodu:v("seri_kodu"),ibraz_tarihi:v("vade"),serh_tarihi:v("serh_tarihi")||v("vade"),serh_turu:v("serh_turu")});
        if(typeof ekBonolar!=="undefined") ekBonolar.forEach(function(b){cekler.push({cek_no:b.cek_no||"",seri_kodu:b.seri_kodu||"",ibraz_tarihi:b.vade||"",serh_tarihi:b.serh_tarihi||b.vade||"",serh_turu:b.serh_turu||""});});
      }
    } else {
      var b=root.UYAP_BRIDGE&&root.UYAP_BRIDGE.v140;
      if(b&&b.state.tur==="cek") b.state.evraklar.forEach(function(e){cekler.push({cek_no:e.cek_no||"",seri_kodu:e.seri_kodu||"",ibraz_tarihi:e.ibraz_tarihi||"",serh_tarihi:e.serh_tarihi||e.ibraz_tarihi||"",serh_turu:e.serh_turu||""});});
    }
    return cekler.length ? cekler : xmlDenKayit(xml||"<x/>");
  }

  function cekMetni(c) {
    return [c.seri_kodu?"Seri Kodu: "+c.seri_kodu:"",c.cek_no?"Çek No: "+c.cek_no:"",c.ibraz_tarihi?"İbraz: "+c.ibraz_tarihi:"",c.serh_tarihi?"Şerh tarihi: "+c.serh_tarihi:"",c.serh_turu?"Şerh türü: "+(SERH[c.serh_turu]||c.serh_turu):""].filter(Boolean).join(" · ");
  }
  function arsivGoster() {
    Array.prototype.forEach.call(document.querySelectorAll("#v129ArsivListe .v129DilAc"),function(btn){
      var k=btn.__v135arsiv, row=btn.parentNode&&btn.parentNode.parentNode;
      if(!k||!row||row.querySelector(".v137ArsivCek"))return;
      var list=Array.isArray(k.cekler)&&k.cekler.length?k.cekler:[];
      if(!list.length||!row.firstElementChild)return;
      var d=document.createElement("div");d.className="v137ArsivCek";
      d.style.cssText="font-size:12px;color:#475569;margin-top:3px";
      d.textContent=list.map(cekMetni).join(" | ");
      row.firstElementChild.appendChild(d);
    });
  }

  function taslakKaydet() {
    if(MASAUSTU){
      return {serh_elle:serhElle, ek:typeof ekBonolar!=="undefined"?JSON.parse(JSON.stringify(ekBonolar)):[], kambiyo:windowAktif()};
    }
    var b=root.UYAP_BRIDGE&&root.UYAP_BRIDGE.v140;
    return b?{evraklar:JSON.parse(JSON.stringify(b.state.evraklar)),para:b.state.para}:null;
  }
  function windowAktif(){try{return typeof durum!=="undefined"?(durum.aktifSekme||""):"";}catch(e){return "";}}

  function taslakYukle(t) {
    if(!t)return;
    var yeni=t.v140_cek;
    var cek=t.mod==="cek" || (MASAUSTU&&alan("senet.tur")&&alan("senet.tur").value==="cek");
    if(MASAUSTU){
      if(yeni&&Array.isArray(yeni.ek)){ekBonolar=yeni.ek;ekBonolariCiz();}
      if(!cek)return;
      var no=alan("senet.cek_no"),sr=alan("senet.seri_kodu"),ib=alan("senet.vade"),sh=alan("senet.serh_tarihi");
      var keys=(t.alanlar||[]).map(function(x){return x.k;});
      var eski=!keys.some(function(k){return k.indexOf("alan:senet.seri_kodu:")===0;});
      if(eski){
        if(sr)sr.value="";
        if(sh)sh.value="";
        if(alan("senet.serh_turu"))alan("senet.serh_turu").value="";
      }
      masaustuMigrasyon();
      if(typeof ekBonolar!=="undefined"){ekBonolar.forEach(ayirEk);ekBonolariCiz();}
      if(sh&&ib){
        if(!sh.value){sh.value=ib.value||"";serhElle=false;}
        else serhElle=yeni?!!yeni.serh_elle:sh.value!==ib.value;
        sh.dataset.v137oto=serhElle?"0":"1";
      }
      imzaNotu();
      try{ozetGuncelle();}catch(e){}
    }else{
      var b=root.UYAP_BRIDGE&&root.UYAP_BRIDGE.v140;if(!b)return;
      if(yeni&&Array.isArray(yeni.evraklar)){
        b.state.evraklar=yeni.evraklar;
      }
      if(t.mod==="cek"||b.state.tur==="cek"){
        b.state.evraklar.forEach(function(ev,i){
          if(!yeni){
            var alanMap={};
            (t.alanlar||[]).forEach(function(x){alanMap[x.k]=x.v;});
            var eskiSeri=alanMap["cls:ev-seri:"+i];
            var eskiNo=alanMap["cls:ev-cekno:"+i];
            if(eskiNo!==undefined)ev.cek_no=String(eskiNo||"");
            if(!Object.prototype.hasOwnProperty.call(alanMap,"cls:ev-seri:"+i))ev.seri_kodu="";
            else ev.seri_kodu=String(eskiSeri||"");
            ev.serh_tarihi=String(alanMap["cls:ev-serh:"+i]||"");
            ev.serh_turu=String(alanMap["cls:ev-serh-turu:"+i]||"");
          }
          ayirEk(ev);
          if(!ev.serh_tarihi)ev.serh_tarihi=ev.ibraz_tarihi||ev.vade||"";
          if(!yeni||ev.serh_elle===undefined)ev.serh_elle=!!(ev.serh_tarihi&&ev.ibraz_tarihi&&ev.serh_tarihi!==ev.ibraz_tarihi);
        });
      }
      b.yenile();
    }
  }

  function ayirEk(b) {
    if(!b)return;
    var x=seriAyir(b.cek_no,b.seri_kodu);
    if(x.seri_kodu&&!b.seri_kodu){b.cek_no=x.cek_no;b.seri_kodu=x.seri_kodu;}
  }

  function onayEksik() {
    var e=eksikler();
    if(!e.length)return true;
    return root.confirm(e.length+" alan okunamadı/boş. Yine de XML oluşturulsun mu?\n\n- "+e.join("\n- "));
  }

  function baslat() {
    if(MASAUSTU){
      var ib=alan("senet.vade"),sh=alan("senet.serh_tarihi"),st=alan("senet.serh_turu");
      if(sh)sh.addEventListener("input",function(){serhElle=true;sh.dataset.v137oto="0";});
      if(ib)ib.addEventListener("input",serhEsitle);
      if(st)st.addEventListener("change",imzaNotu);
      masaustuMigrasyon();serhEsitle();imzaNotu();
      var no=alan("senet.cek_no");if(no)no.addEventListener("change",masaustuMigrasyon);
    }else{
      mobilKartlariHazirla();
      document.addEventListener("change",function(e){if(e.target&&e.target.classList&&e.target.classList.contains("ev-serh-turu"))mobilKartlariHazirla();});
      var kap=document.getElementById("evrakListesi");
      if(kap)new MutationObserver(mobilKartlariHazirla).observe(kap,{childList:true,subtree:true});
    }
    raporEkle();
  }
  document.addEventListener("v135ArsivCizildi",arsivGoster);
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",function(){setTimeout(baslat,700);});
  else setTimeout(baslat,700);
  setInterval(function(){raporEkle();if(!MASAUSTU)mobilKartlariHazirla();else{masaustuMigrasyon();serhEsitle();imzaNotu();}},1500);

  var ilkCikar=cekMetinCikar;
  cekMetinCikar=function(metin){
    var y=ilkCikar(metin);
    if(!y||!y.tur)return y||{};
    var t=String(metin||"");
    if(!y.tutar){
      var m=listTutar(t);if(m)y.tutar=m;
    }
    var p=yerelTaraflar(t);
    if(p.alacakli)y.alacakli=p.alacakli;
    if(p.borclu)y.borclu=p.borclu;
    return y;
  };
  function listTutar(t){
    var m=tek(t,"#\\s*([\\d.,]+)\\s*#");
    if(m)return m;
    return tek(t,"(?:^|\\n)\\s*([\\d]{1,3}(?:\\.[\\d]{3})+(?:,[\\d]{2})?|[\\d]+(?:,[\\d]{2})?)\\s*(?:TL|TRY|EUR|USD|GBP|CHF|EURO)\\b");
  }
  function tamMi(y){
    if(!y||y.tur!=="cek")return false;
    var ls=y._liste||[y];
    return ls.every(function(x){
      var ok=["tutar","para","tanzim","ibraz_tarihi","cek_no","seri_kodu","banka_adi","banka_sube_adi"].every(function(k){return !!x[k];});
      var a=x.alacakli||y.alacakli||{},b=x.borclu||y.borclu||{};
      return ok&&a.ad&&a.kimlik&&b.ad&&b.kimlik;
    });
  }

  root.UYAP_V137 = {
    seriAyir:seriAyir,cekMetinCikar:function(t){return cekMetinCikar(t);},serhTuruBul:serhTuruBul,
    dosyalardanOku:true,tamMi:tamMi,taslakKaydet:taslakKaydet,taslakYukle:taslakYukle,
    ayirEk:ayirEk,eksikler:eksikler,onayEksik:onayEksik,mevcutCekler:mevcutCekler,xmlDenKayit:xmlDenKayit,
    okundu:function(s){
      if(!MASAUSTU)return;
      var sh=alan("senet.serh_tarihi"),ib=alan("senet.vade");
      if(sh&&ib){
        serhElle=!!(sh.value&&ib.value&&sh.value!==ib.value);
        sh.dataset.v137oto=serhElle?"0":"1";
        if(!sh.value&&alan("senet.tur").value==="cek"){sh.value=ib.value;sh.dataset.v137oto="1";}
      }
      if(alan("senet.tur")&&alan("senet.tur").value==="cek")masaustuMigrasyon();
      imzaNotu();
    }
  };
})(window);
