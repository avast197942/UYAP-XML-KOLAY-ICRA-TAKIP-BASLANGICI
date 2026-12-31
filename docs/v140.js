(function(root){
"use strict";
if(typeof document==="undefined")return;
var D=!!document.querySelector('[data-alan="senet.tur"]');
var GUN=86400000;
var ayar=bosAyar(), onay=null, genelKarar=null, korunan=null;
function bosAyar(){return {yer:"",borclular:{}};}
function $(s,k){return (k||document).querySelector(s);}
function $$(s,k){return Array.prototype.slice.call((k||document).querySelectorAll(s));}
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
function clone(x){return x==null?x:JSON.parse(JSON.stringify(x));}
function val(e){return e?String(e.value||"").trim():"";}
function dz(v){if(v&&typeof v==="object")v=v.deger;return v==null?"":String(v).trim();}
function kat(s){return String(s||"").replace(/İ/g,"i").replace(/I/g,"ı").toLowerCase().replace(/ı/g,"i").replace(/ş/g,"s").replace(/ğ/g,"g").replace(/ü/g,"u").replace(/ö/g,"o").replace(/ç/g,"c").replace(/[^a-z0-9]+/g," ").trim();}
function tarih(s){
 if(s instanceof Date)return isNaN(s)?null:new Date(Date.UTC(s.getFullYear(),s.getMonth(),s.getDate()));
 s=String(s||"").trim();var m=s.match(/^([0-9]{1,2})[.\/-]([0-9]{1,2})[.\/-]([0-9]{4})$/),y,a,g;
 if(m){g=+m[1];a=+m[2];y=+m[3];}else{m=s.match(/^([0-9]{4})-([0-9]{2})-([0-9]{2})$/);if(!m)return null;y=+m[1];a=+m[2];g=+m[3];}
 var d=new Date(Date.UTC(y,a-1,g));return d.getUTCFullYear()===y&&d.getUTCMonth()===a-1&&d.getUTCDate()===g?d:null;
}
function tr(d){if(!d)return "";return String(d.getUTCDate()).padStart(2,"0")+"/"+String(d.getUTCMonth()+1).padStart(2,"0")+"/"+d.getUTCFullYear();}
function gun(d,n){return d?new Date(d.getTime()+n*GUN):null;}
function ay(d,n){if(!d)return null;var t=new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+n,1));var son=new Date(Date.UTC(t.getUTCFullYear(),t.getUTCMonth()+1,0)).getUTCDate();t.setUTCDate(Math.min(d.getUTCDate(),son));return t;}
function tatil(d){var k=(d.getUTCMonth()+1)+"-"+d.getUTCDate();return d.getUTCDay()===0||["1-1","4-23","5-1","5-19","7-15","8-30","10-29"].indexOf(k)>=0;}
function isGunu(d){if(!d)return d;while(tatil(d))d=gun(d,1);return d;}
function bugun(){var d=new Date();return new Date(Date.UTC(d.getFullYear(),d.getMonth(),d.getDate()));}
function num(v){if(typeof v==="number")return v;var s=String(v==null?"":v).trim();if(s.indexOf(",")>=0)s=s.split(".").join("").replace(",",".");else if(/^[0-9]{1,3}([.][0-9]{3})+$/.test(s))s=s.split(".").join("");return Number(s)||0;}
function fmt(n){return Number(n||0).toFixed(2).replace(".",",").replace(/^(-?[0-9]+)/,function(x){return x.replace(/([0-9])(?=([0-9]{3})+(?![0-9]))/g,"$1.");});}

var AVRUPA_AKDENIZ=["italya","fransa","ispanya","yunanistan","hirtistan","hirvatistan","slovenya","arnavutluk","montenegro","karadag","monaco","monako","malta","kktc","kibris"].join("|");
function ulke(p){
 var t=" "+kat(p)+" ";
 var liste=[
 ["tr","turkiye","avr-med"],
 ["almanya","almanya germany berlin munih münchen frankfurt hamburg koln","avrupa"],
 ["fransa","fransa france paris marsilya nice","avr-med"],
 ["italya","italya italy roma milano","avr-med"],
 ["ispanya","ispanya espana madrid barselona","avr-med"],
 ["yunanistan","yunanistan greece atina","avr-med"],
 ["ingiltere","ingiltere birlesik krallik london londra united kingdom","avrupa"],
 ["hollanda","hollanda amsterdam rotterdam","avrupa"],
 ["belcika","belcika bruksel","avrupa"],
 ["avusturya","avusturya viyana","avrupa"],
 ["isvicre","isvicre zurih zürich cenevre","avrupa"],
 ["rusya","rusya moskova","avrupa"],
 ["bulgaristan","bulgaristan sofiya","avrupa"],
 ["romanya","romanya bukres","avrupa"],
 ["polonya","polonya varsova","avrupa"],
 ["isvec","isvec stockholm","avrupa"],
 ["norvec","norvec oslo","avrupa"],
 ["danimarka","danimarka kopenhagen","avrupa"],
 ["ukrayna","ukrayna kiev","avrupa"],
 ["hirvatistan","hirvatistan zagreb","avr-med"],
 ["kibris","kktc kibris lefkos","avr-med"],
 ["misir","misir kahire iskenderiye","afrika-med"],
 ["tunus","tunus","afrika-med"],
 ["cezayir","cezayir","afrika-med"],
 ["fas","fas kazablanka","afrika-med"],
 ["libya","libya trablus","afrika-med"],
 ["israil","israil tel aviv","asya-med"],
 ["lubnan","lubnan beyrut","asya-med"],
 ["suriye","suriye sam halep","asya-med"],
 ["iran","iran tahran","asya"],
 ["irak","irak bagdat","asya"],
 ["azerbaycan","azerbaycan baku","asya"],
 ["gurcistan","gurcistan tiflis","asya"],
 ["bae","bae dubai abu dhabi","asya"],
 ["katar","katar doha","asya"],
 ["suudi","suudi riyad","asya"],
 ["cin","cin beijing pekin sanghay shanghai","asya"],
 ["japonya","japonya tokyo tokio","asya"],
 ["hindistan","hindistan delhi","asya"],
 ["abd","abd amerika usa new york los angeles chicago","amerika"],
 ["kanada","kanada toronto","amerika"],
 ["avustralya","avustralya sydney","avustralya"],
 ["guney afrika","guney afrika","afrika"],
 ["yurtdisi","yurtdisi yurt disi","bilinmiyor"]
 ];
 for(var i=0;i<liste.length;i++){
   var l=liste[i];
   // multiword tokens are checked together with single words below
   var words=l[1].split(" ");
   for(var j=0;j<words.length;j++)if(["south"].indexOf(words[j])<0&&t.indexOf(" "+words[j]+" ")>=0){
      if(l[0]==="guney afrika"&&t.indexOf(" guney afrika ")<0)continue;
      return {ad:l[0],kita:l[2].split("-")[0],avrupa:l[0]==="tr"||l[2].indexOf("avr")===0,akdeniz:l[0]==="tr"||l[2].indexOf("-med")>=0};
   }
 }
 return {ad:"tr",kita:"turkiye",avrupa:true,akdeniz:true};
}
function yerTuru(s,sec){
 if(sec&&sec!=="oto")return {tur:sec,not:""};
 var a=kat(s.tanzim_yeri),b=kat(s.odeme_yeri);
 if(!a||!b)return {tur:"farkli",not:"Düzenlenme yeri veya ödeme yeri bilinmiyor; ibraz süresi 1 ay kabul edildi. Biliniyorsa elle seçiniz."};
 var x=ulke(a),y=ulke(b);
 if(x.ad!==y.ad){
   if(x.kita==="bilinmiyor"||y.kita==="bilinmiyor")return {tur:"kita",not:"Yurt dışındaki yerin kıtası belirtilmedi; farklı kıtalar için 3 ay uygulandı. Gerekirse elle değiştiriniz."};
   var ayni=x.kita===y.kita || (x.avrupa&&y.avrupa) || (x.avrupa&&y.akdeniz&&y.ad!=="tr") || (y.avrupa&&x.akdeniz&&x.ad!=="tr");
   if(x.ad==="tr"||y.ad==="tr"){
      var o=x.ad==="tr"?y:x;
      // Türkiye farklı kıtalarla bağlantılıdır; açıkça farklı kıtada olan ülkeler için ayrıca sınıflandırma.
      ayni=o.avrupa||o.akdeniz||o.kita==="asya";
   }
   return {tur:ayni?"yurtdisi_ayni":"kita",not:""};
 }
 return {tur:a===b?"ayni":"farkli",not:""};
}
var YER_AD={ayni:"Aynı yer — 10 gün",farkli:"Farklı yer — 1 ay",yurtdisi_ayni:"Yurt dışı, aynı kıta / Akdeniz — 1 ay",kita:"Yurt dışı, farklı kıta — 3 ay"};
function ibrazHesap(s,sec){
 var kes=tarih(s.tanzim),y=yerTuru(s,sec==null?ayar.yer:sec),bit=null;
 if(kes){bit=y.tur==="ayni"?gun(kes,10):ay(kes,y.tur==="kita"?3:1);bit=isGunu(bit);}
 return {tur:y.tur,ad:YER_AD[y.tur],not:y.not,bitis:bit};
}
function aktif(){
 if(D){try{var t=durum.aktifSekme;if(t)return t;}catch(e){}return val($('[data-alan="senet.tur"]'))||"bono";}
 return root.UYAP_BRIDGE&&root.UYAP_BRIDGE.v140?root.UYAP_BRIDGE.v140.state.tur:"";
}
function topla(){
 var tur=aktif(),o={tur:tur,takip:"",para:"TL",senetler:[],borclular:[]};
 if(tur!=="bono"&&tur!=="cek")return o;
 if(D){
   var v=function(k){return val($('[data-alan="senet.'+k+'"]'));};
   o.takip=val($("#takip"));o.para=v("para")||"TL";
   var ilk={};["tutar","vade","tanzim","tanzim_yeri","odeme_yeri","cek_no","seri_kodu","serh_tarihi","serh_turu"].forEach(function(k){ilk[k]=v(k);});
   o.senetler.push(ilk);
   if(typeof ekBonolar!=="undefined")ekBonolar.forEach(function(b){
      var z=Object.assign({},b);z.tanzim_yeri=z.tanzim_yeri||ilk.tanzim_yeri;o.senetler.push(z);
   });
   if(typeof borcluVeri!=="undefined")borcluVeri.forEach(function(b,i){o.borclular.push({ad:val($('[data-alan="borclu'+i+'.ad"]'))||dz(b.ad),rol:b.rol==="ciranta"?"ciranta":b.rol==="avalist"?"avalist":"duzenleyen"});});
 }else{
   var st=root.UYAP_BRIDGE.v140.state;o.takip=val($("#takipTarihi"));o.para=st.para||"TL";
   o.senetler=st.evraklar.map(function(e){var z=Object.assign({},e);if(tur==="cek")z.vade=e.ibraz_tarihi||e.vade||"";return z;});
   o.borclular=st.borclular.map(function(b){return {ad:b.ad||"",rol:b.borclu_rolu==="ciranta"?"ciranta":"duzenleyen"};});
 }
 return o;
}
var ROL={duzenleyen:"Düzenleyen / Keşideci",ciranta:"Ciranta — hamilin başvurusu",rucu:"Rücu — ödeyen ciranta / çek borçlusu",avalist:"Avalist — düzenleyen lehine",avalist_ciranta:"Avalist — ciranta lehine"};
function hesapla(o,a){
 a=a||ayar;var sonuc={tur:o.tur,satirlar:[],senetler:[],doldu:false};
 if(o.tur!=="bono"&&o.tur!=="cek")return sonuc;
 var takip=tarih(o.takip)||bugun();
 o.senetler.forEach(function(s,si){
   var ib=o.tur==="cek"?ibrazHesap(s,(a.senetYer&&a.senetYer[si])||a.yer):null;
   if(ib)sonuc.senetler.push({index:si,ibraz:ib,gec:!!(ib.bitis&&tarih(s.vade)&&tarih(s.vade)>ib.bitis)});
   var bl=o.borclular.length?o.borclular:[{ad:"Borçlu 1",rol:"duzenleyen"}];
   bl.forEach(function(b,bi){
      var ayarB=a.borclular[bi]||{};
      if(ayarB.ad&&b.ad&&ayarB.ad!==b.ad)ayarB={};
      var rol=ayarB.rol||b.rol||"duzenleyen",bas=null,bit=null,day="",not=[],sure="";
      if(o.tur==="cek"){
         if(rol==="rucu"){bas=tarih(ayarB.tarih);sure="3 yıl";day="TTK m. 814/2";bit=ay(bas,36);if(!bas)not.push("Ödeme veya davanın ileri sürüldüğü tarihi GG/AA/YYYY olarak giriniz.");}
         else{bas=ib&&ib.bitis;sure="3 yıl";day="TTK m. 814/1";bit=ay(bas,36);if(ib&&ib.not)not.push(ib.not);}
      }else{
         var vade=tarih(s.vade);
         if(rol==="rucu"){bas=tarih(ayarB.tarih);sure="6 ay";day="TTK m. 778/1-h, 749/3";bit=ay(bas,6);if(!bas)not.push("Cirantanın ödeme veya senedin kendisine dava yoluyla ileri sürüldüğü tarihi giriniz.");}
         else if(rol==="ciranta"||rol==="avalist_ciranta"){
            bas=tarih(ayarB.tarih);
            if(!bas){bas=vade;not.push("Protesto tarihi girilmedi; süre vadeden itibaren hesaplandı (gidersiz iade).");}
            sure="1 yıl";day="TTK m. 778/1-h, 749/2";bit=ay(bas,12);
         }else{bas=vade;sure="3 yıl";day="TTK m. 778/1-h, 749/1, 779/1";bit=ay(bas,36);}
      }
      bit=isGunu(bit);
      var doldu=!!(bit&&takip>bit);
      var z=null;
      if(bit&&rol!=="ciranta"&&rol!=="avalist_ciranta"&&rol!=="rucu")z=ay(gun(bit,1),12);
      var r={senet:si,borclu:bi,ad:b.ad||("Borçlu "+(bi+1)),rol:rol,bas:tr(bas),bitis:tr(bit),sure:sure,dayanak:day,doldu:doldu,not:not.join(" "),zenginlesme:tr(z)};
      if(doldu)sonuc.doldu=true;
      sonuc.satirlar.push(r);
   });
 });
 return sonuc;
}
function rapor(){try{return hesapla(topla());}catch(e){console.warn("v140",e);return {tur:"",satirlar:[],senetler:[],doldu:false};}}
function satirMetni(r,o){
 var cok=o&&o.senetler&&o.senetler.length>1;
 return (cok?(r.senet+1)+". senet — ":"")+r.ad+" ("+ROL[r.rol]+"): "+(r.bitis?((r.doldu?"zamanaşımı dolmuş görünüyor":"zamanaşımı son günü")+" — "+r.bitis):"tarih hesaplanamadı")+" ["+r.sure+"; başlangıç "+(r.bas||"—")+"; "+r.dayanak+"]"+(r.not?" — "+r.not:"");
}
function secenekler(map,v){return Object.keys(map).map(function(k){return '<option value="'+esc(k)+'"'+(k===v?" selected":"")+">"+esc(map[k])+"</option>";}).join("");}

function panelCiz(zorla){
 var o=topla(),p=$("#v140Panel"),kambiyo=o.tur==="bono"||o.tur==="cek";
 if(!p){
   p=document.createElement("div");p.id="v140Panel";
   p.style.cssText="margin:12px 0;padding:10px 12px;border:1px solid #f0c36d;border-radius:10px;background:#fffdf5;color:#1f2937;font-size:13px;box-sizing:border-box;max-width:100%";
 }
 var hedef=D?$("#sec2Kart"):$("#evrakKart");
 if(!D&&!hedef){var el=$("#evrakListesi");hedef=el&&el.closest(".kart");}
 if(kambiyo&&hedef){
   if(p.parentNode!==hedef)hedef.appendChild(p);
 }else if(o.tur==="genel"&&genelKarar){
   var gh=D?$("#genelAlani"):$("#mobGenelKart");if(gh&&p.parentNode!==gh)gh.appendChild(p);
 }
 if(!kambiyo){
   if(o.tur==="genel"&&genelKarar){var h='<b>Örnek 7 — Genel Haciz</b><div>'+esc(genelKarar.aciklama)+'</div><div>Tutarları, para birimini, faizi ve tarafları kontrol edip XML oluşturabilirsiniz.</div><button type="button" id="v140Geri" style="margin-top:6px">Önceki kambiyo formuna dön</button>';if(p.dataset.h!==h){p.innerHTML=h;p.dataset.h=h;$("#v140Geri").onclick=function(){sekme(genelKarar.kaynak);};}p.style.display="block";}
   else p.style.display="none";
   return;
 }
 p.style.display="block";
 if(!zorla&&p.contains(document.activeElement))return;
 var hsn=hesapla(o),html='<details id="v140Detay"'+(hsn.doldu||acik?" open":"")+'><summary style="cursor:pointer;font-weight:700">Borçlulara göre zamanaşımı'+(hsn.doldu?' — <span style="color:#b91c1c">süresi dolmuş borçlu var</span>':'')+'</summary><div style="margin-top:8px">';
 if(o.tur==="cek"){
   var ym={oto:"Otomatik (çekteki yerlere göre)"};Object.assign(ym,YER_AD);
   html+='<label style="display:block;margin-bottom:6px">Çek ibraz yeri (TTK m.796) <select id="v140Yer">'+secenekler(ym,ayar.yer||"oto")+'</select></label>';
   hsn.senetler.forEach(function(s){html+='<div style="margin:3px 0">'+(hsn.senetler.length>1?(s.index+1)+". çek: ":"")+esc(s.ibraz.ad)+(s.ibraz.bitis?" — son ibraz günü "+tr(s.ibraz.bitis):"")+(s.ibraz.not?'<div style="color:#92400e">'+esc(s.ibraz.not)+"</div>":"")+(s.gec?'<div style="color:#b91c1c">Girilen ibraz tarihi, ibraz süresinden sonradır.</div>':"")+'</div>';});
 }
 o.borclular.forEach(function(b,i){
   var ab=ayar.borclular[i]||{};if(ab.ad&&b.ad&&ab.ad!==b.ad)ab={};
   var rol=ab.rol||b.rol;
   html+='<div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:6px 0"><b>'+esc(b.ad||("Borçlu "+(i+1)))+'</b><select class="v140Rol" data-i="'+i+'" aria-label="Zamanaşımı için borçlu sıfatı">'+secenekler(ROL,rol)+'</select>';
   if(rol==="rucu"||(o.tur==="bono"&&(rol==="ciranta"||rol==="avalist_ciranta")))html+='<input class="v140Tarih" data-i="'+i+'" value="'+esc(ab.tarih||"")+'" placeholder="'+(rol==="rucu"?"Ödeme / dava tarihi":"Protesto tarihi (varsa)")+'" style="width:175px;max-width:100%" aria-label="Başlangıç tarihi">';
   html+='</div>';
 });
 hsn.satirlar.forEach(function(r){
   if(r.bitis||r.rol==="rucu")html+='<div style="padding:3px 0;color:'+(r.doldu?"#b91c1c":"#334155")+'">'+esc(satirMetni(r,o))+(r.doldu&&r.zenginlesme?'<div style="color:#92400e">Sebepsiz zenginleşme (TTK m.732): 1 yıl; yaklaşık son gün '+r.zenginlesme+'. Cirantaya karşı ileri sürülemez.</div>':"")+'</div>';
 });
 html+='<div style="color:#64748b;margin-top:5px">Kesilme (TTK m.750-751) ve dinî bayramlar ayrıca kontrol edilmelidir. Bu hesap bilgilendirme amaçlıdır.</div></div></details>';
 if(p.dataset.h===html&&p.firstElementChild)return;
 p.innerHTML=html;p.dataset.h=html;
 $("#v140Detay",p).addEventListener("toggle",function(e){acik=e.target.open;});
 var y=$("#v140Yer",p);if(y)y.onchange=function(){ayar.yer=y.value==="oto"?"":y.value;ayar.senetYer={};y.blur();var eski=$("#v122IbrazYeri");if(eski)eski.value=ayar.yer||"oto";yenile();};
 $$(".v140Rol",p).forEach(function(s){s.onchange=function(){var i=+s.dataset.i;ayar.borclular[i]={rol:s.value,ad:o.borclular[i].ad,tarih:""};s.blur();yenile();};});
 $$(".v140Tarih",p).forEach(function(s){s.onchange=function(){var i=+s.dataset.i;var ab=ayar.borclular[i]||{rol:o.borclular[i].rol,ad:o.borclular[i].ad};ab.tarih=s.value.trim();ayar.borclular[i]=ab;yenile();};});
}
var acik=false;
function yenile(){panelCiz(true);try{if(root.UYAP_V122&&root.UYAP_V122.sureCiz)root.UYAP_V122.sureCiz();}catch(e){}}
function sekme(t){
 if(D){if(typeof ustSekmeSec==="function")ustSekmeSec(t);}
 else{var b=$('.sekme-btn[data-tur="'+t+'"]');if(b)b.click();}
}
function imza(o){return JSON.stringify({tur:o.tur,takip:o.takip,para:o.para,senetler:o.senetler,borclular:o.borclular,ayar:ayar});}
function kararKaydi(secim,o,h,ekstra){
 var ac=secim==="ornek10"?"Zamanaşımı uyarısına rağmen kambiyo takibi Örnek 10 ile devam edildi (İİK m.168/5).":"Genel haciz Örnek 7 yoluna geçildi; kambiyo kalemleri "+(ekstra?"korundu.":"eklenmedi.");
 return {secim:secim,kaynak:o.tur,aciklama:ac,kambiyo_kalemleri:!!ekstra,tarih:new Date().toISOString(),
  borclular:h.satirlar.filter(function(r){return r.doldu;}).map(function(r){return {ad:r.ad,rol:r.rol,senet:r.senet+1,son_gun:r.bitis,dayanak:r.dayanak};})};
}
var bekleyen=null;
function sor(o,h){
 if(bekleyen)return bekleyen;
 bekleyen=new Promise(function(resolve){
   var m=document.createElement("div");m.id="v140Karar";m.setAttribute("role","dialog");m.setAttribute("aria-modal","true");m.setAttribute("aria-labelledby","v140Baslik");
   m.style.cssText="position:fixed;inset:0;background:rgba(15,23,42,.62);z-index:2147483000;display:flex;align-items:center;justify-content:center;padding:12px;box-sizing:border-box";
   var dol=h.satirlar.filter(function(r){return r.doldu;});
   m.innerHTML='<div style="background:#fff;color:#111827;border-radius:14px;padding:18px;width:100%;max-width:620px;max-height:90vh;overflow:auto;box-sizing:border-box;text-align:left;box-shadow:0 20px 50px rgba(0,0,0,.3)">'
   +'<h3 id="v140Baslik" style="margin:0 0 10px;color:#92400e">Zamanaşımı süresi dolmuş görünüyor</h3><p style="margin:0 0 10px">XML oluşturmadan önce takip yolunu seçiniz.</p><ul style="padding-left:20px;margin:0 0 12px;font-size:13px">'
   +dol.map(function(r){return "<li>"+esc(satirMetni(r,o))+(r.zenginlesme?'<div style="color:#92400e">Sebepsiz zenginleşme süresi (TTK m.732): '+esc(r.zenginlesme)+" — cirantaya uygulanmaz.</div>":"")+"</li>";}).join("")
   +'</ul><label style="display:block;border:1px solid #cbd5e1;border-radius:8px;padding:10px;margin:8px 0;cursor:pointer"><input type="radio" name="v140Secim" value="ornek10"> <b>Kambiyo takibiyle devam et — Örnek 10</b><div style="font-size:12px;margin-top:4px">Borçlu, beş gün içinde icra mahkemesine zamanaşımı itirazında bulunabilir (İİK m. 168/5).</div></label>'
   +'<div style="border:1px solid #cbd5e1;border-radius:8px;padding:10px;margin:8px 0"><label style="cursor:pointer"><input type="radio" name="v140Secim" value="ornek7"> <b>Genel haciz yoluna geç — Örnek 7</b></label><div style="font-size:12px;margin-top:4px">Tutar, para birimi, faiz ve taraflar genel haciz formuna aktarılır.</div><label style="display:block;font-size:12px;margin-top:8px"><input type="checkbox" id="v140Kalemler"> %10 çek tazminatı, komisyon ve diğer kambiyo kalemlerini de koru</label></div>'
   +'<label style="display:block;border:1px solid #cbd5e1;border-radius:8px;padding:10px;margin:8px 0;cursor:pointer"><input type="radio" name="v140Secim" value="vazgec"> <b>Vazgeç / Düzenle</b><div style="font-size:12px;margin-top:4px">XML oluşturulmaz; mevcut form korunur.</div></label>'
   +'<div id="v140Hata" style="color:#b91c1c;font-size:13px"></div><div style="display:flex;justify-content:flex-end;margin-top:12px"><button type="button" id="v140Uygula" disabled style="padding:9px 16px;border-radius:8px">Seçimi Uygula</button></div></div>';
   document.body.appendChild(m);
   var btn=$("#v140Uygula",m);
   function sec(){var x=$('input[name="v140Secim"]:checked',m);return x?x.value:"";}
   $$('input[name="v140Secim"]',m).forEach(function(r){r.onchange=function(){btn.disabled=!sec();};});
   btn.onclick=async function(){
     var s=sec();if(!s)return;var ek=$("#v140Kalemler",m).checked;
     if(s==="ornek7"){
       btn.disabled=true;
       try{await genelAktar(o,kararKaydi(s,o,h,ek),ek);}
       catch(e){$("#v140Hata",m).textContent="Genel haciz formuna aktarılamadı: "+e.message;btn.disabled=false;return;}
     }else if(s==="ornek10"){onay={imza:imza(o),karar:kararKaydi(s,o,h,false)};}
     m.remove();bekleyen=null;resolve(s==="ornek10");
   };
 });
 return bekleyen;
}
async function kontrol(){
 var o=topla();if(o.tur!=="bono"&&o.tur!=="cek")return true;
 var h=hesapla(o);if(!h.doldu){onay=null;return true;}
 if(onay&&onay.imza===imza(o))return true;
 return await sor(o,h);
}
var PARA={PRBRMTL:"TL",PRBRMEUR:"EUR",PRBRMUSD:"USD",PRBRMGBP:"GBP",PRBRMCHF:"CHF"};
var SERH={karsiliksiz:"Karşılıksız (para yetersizliği)",hesap_kapali:"Hesap kapalı",imza_farkli:"İmza farklı",diger:"Diğer"};
async function kaynakXml(oniz){
 if(D){
   var f=root.v140MasaustuForm();
   f.v140_kaydetme=true;
   if(f.senet.para&&f.senet.para!=="TL"&&!f.senet.kur)f.senet.kur="1";
   var r=await fetch("/api/v140/aktarim",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(f)});
   var j=await r.json();if(!r.ok||!j.ok)throw new Error(j.hata||"Hesaplama başarısız");
   return {xml:j.xml,form:f};
 }
 var mf=root.UYAP_BRIDGE.formuTopla();mf=clone(mf);
 if(mf.para!=="TL"&&!(num(mf.kur)>0))mf.kur="1";
 return {xml:root.UyapEngine.xmlUret(mf).xml,form:mf};
}
function faiziBas(s,tur,f){
 f=f||{};
 if(f.faiz_bas_elle)return tr(tarih(f.faiz_baslangic));
 if(tur==="cek")return tr(tarih(s.vade||s.ibraz_tarihi));
 return tr(gun(tarih(s.vade),1));
}
async function genelAktar(o,karar,ekle){
 var kaynak=await kaynakXml(),doc=new DOMParser().parseFromString(kaynak.xml,"application/xml");
 var belge=$$("cek,senet,bono",doc),kalemler=[],dayanaklar=[],anlatim=[];
 if(!belge.length)throw new Error("Senet bilgileri bulunamadı.");
 var formlar=D?[kaynak.form.senet].concat(kaynak.form.senetler||[]):kaynak.form.evraklar;
 belge.forEach(function(b,i){
   var s=o.senetler[i]||{},f=formlar[i]||{},ana=null,faizTop=0;
   var baslik=(o.tur==="cek"?"Çek":"Bono")+(belge.length>1?" "+(i+1):"");
   var no=o.tur==="cek"?[s.seri_kodu,s.cek_no].filter(Boolean).join(" "):"";
   var tanim=baslik+(no?" "+no:"")+(s.tanzim?" ("+s.tanzim+" tarihli)":"");
   if(o.tur==="cek")tanim+=" — İbraz: "+(s.vade||"")+", Karşılıksızdır şerhi: "+(s.serh_tarihi||s.vade||"")+(s.serh_turu?", Şerh türü: "+(SERH[s.serh_turu]||s.serh_turu):"");
   dayanaklar.push(tanim);
   Array.prototype.forEach.call(b.children,function(a){
     if(a.tagName!=="alacakKalemi")return;
     var kod=a.getAttribute("alacakKalemKod"),t=Number(a.getAttribute("alacakKalemTutar")||0),pb=PARA[a.getAttribute("tutarTur")]||o.para;
     if(!ana){
       var fz=a.getElementsByTagName("faiz")[0],oran=fz?Number(fz.getAttribute("faizOran")||0):num(f.faiz_orani);
       ana={aciklama:baslik+" asıl alacağı"+(no?" — "+no:""),tutar:fmt(t),para_birimi:pb,faiz_turu:"ticari",faiz_baslangic:faiziBas(s,o.tur,f),secili:true};
       if(f.faiz_secim==="yok"){ana.faiz_turu="yok";ana.faiz_secim="yok";}
       else if(oran>0){ana.faiz_secim="sabit";ana.manuel_oran=String(oran).replace(".",",");ana.ozel_oran=oran;ana.v140_faiz_oran=oran;}
       kalemler.push(ana);
       if(ana.faiz_turu!=="yok"&&oran>0)anlatim.push(baslik+": yıllık %"+String(oran).replace(".",",")+" faiz");
     }else if(kod==="7182"){faizTop+=t;}
     else if(ekle&&t>0){kalemler.push({aciklama:(a.getAttribute("alacakKalemAdi")||"Kambiyo kalemi")+(belge.length>1?" — "+(i+1):""),tutar:fmt(t),para_birimi:pb,faiz_turu:"yok",faiz_secim:"yok",faiz_baslangic:"",secili:true,v140_kod:kod,v140_kod_turu:a.getAttribute("alacakKalemKodTuru")||"0",v140_kod_adi:a.getAttribute("alacakKalemAdi")||""});}
   });
   if(ana&&ana.faiz_turu!=="yok"&&ana.faiz_baslangic)ana.manuel_islemis_faiz=faizTop.toFixed(2).replace(".",",");
 });
 var st0=o.senetler[0]||{};
 var mevcut=D?(ekDurum.genelKalemler||[]):(root.UYAP_EK.v140.st.genelKalemler||[]);
 if(mevcut.some(function(k){return num(k.tutar)>0;})){
   if(!root.confirm("Genel haciz formunda mevcut alacak kalemleri var. Aktarılan kalemler bu alanlara yazılsın mı? (Mevcut kalemler yedeklenecek.)"))throw new Error("Aktarım iptal edildi.");
 }
 var yedek=clone(mevcut);
 sekme("genel");
 var ids=D?{tur:"genel_belge_turu",tar:"genel_belge_tarihi",no:"genel_belge_no",day:"genel_dayanak"}:{tur:"mg_tur",tar:"mg_tar",no:"mg_no",day:"mg_dayanak"};
 function set(id,v){var e=document.getElementById(id);if(!e)return false;e.value=v;return true;}
 var te=document.getElementById(ids.tur);if(te){var tv=o.tur==="cek"?"Çek":"Bono";if(!Array.prototype.some.call(te.options,function(x){return x.value===tv;}))te.add(new Option(tv,tv));te.value=tv;}
 set(ids.tar,st0.tanzim||o.takip);set(ids.no,o.tur==="cek"?[st0.seri_kodu,st0.cek_no].filter(Boolean).join(" "):"");
 set(ids.day,dayanaklar.join("; ")+(anlatim.length?"; "+anlatim.join("; "):""));
 if(D){
   set("genel_takip_tarihi",o.takip);ekDurum.genelKalemler=kalemler;genelKalemCiz();
 }else{root.UYAP_EK.v140.st.genelKalemler=kalemler;root.UYAP_EK.v140.ciz();}
 genelKarar=karar;korunan=yedek;onay=null;
 if(D)await genelHesaplaCanli();
 panelCiz(true);
 var g=D?$("#genelAlani"):$("#mobGenelKart");if(g)g.scrollIntoView({behavior:"smooth",block:"start"});
}
function arsivKarari(t){
 t=String(t||"").toLowerCase();
 if(t==="genel"||t.indexOf("genel")===0)return genelKarar?clone(genelKarar):null;
 if(t==="bono"||t==="cek"){try{return onay&&onay.imza===imza(topla())?clone(onay.karar):null;}catch(e){return null;}}
 return null;
}

/* Alacak kalemi kodları: yalnız kullanıcının yeni seçimi uygulanır. */
var KODLAR=[["7168","Asıl Alacak (İlamsız)"],["7172","Asıl Alacak"],["6913","Kira Alacağı"],["9472","İcra İnkâr Tazminatı"],["9227","Kötü Niyet Tazminatı"],["7176","Çek Tazminatı"],["7174","Komisyon"],["7188","Mahkeme Vekalet Ücreti"],["8709","Yargı Giderleri"],["8732","Harç"],["8719","Kıdem Tazminatı"],["6664","İhbar Tazminatı"],["8723","Fazla Mesai"],["9220","UBGT Ücreti"],["8721","Yıllık İzin Ücreti"],["9984","İşçi Ücret Alacağı"],["12800","Maddi Tazminat"],["12032","Manevi Tazminat"],["10496","Diğer Alacaklar"]];
try{var ks=document.createElement("option");}catch(e){}
function kodListesi(tur,yaz){
 if(D){try{return ekDurum[tur+"Kalemler"]||[];}catch(e){return [];}}
 if(tur==="rehin")return root.UYAP_REHIN&&root.UYAP_REHIN.v140Kalemler?root.UYAP_REHIN.v140Kalemler():[];
 if(root.UYAP_EK&&root.UYAP_EK.v140){
   if(tur==="nafaka")return root.UYAP_EK.v140.nafaka(!!yaz);
   return root.UYAP_EK.v140.st[tur+"Kalemler"]||[];
 }
 return [];
}
function varsKod(tur){
 if(tur==="nafaka"){if(D)return typeof ekDurum!=="undefined"&&ekDurum.nafakaYol==="ara_karar"?"7168":"7172";return root.UYAP_EK&&root.UYAP_EK.v140&&root.UYAP_EK.v140.st.nafakaYol==="ara_karar"?"7168":"7172";}
 return {genel:"7168",kira:"6913",rehin:"7172"}[tur]||"7168";
}
function kodSec(k,tur,i){
 var s=document.createElement("select");s.className="v140kod";s.dataset.tur=tur;s.title="UYAP Kodu";s.setAttribute("aria-label","UYAP Kodu");
 s.style.maxWidth="100%";
 var h='<option value="">Varsayılan ('+varsKod(tur)+')</option>';
 KODLAR.forEach(function(x){h+='<option value="'+x[0]+'">'+x[0]+" - "+esc(x[1])+"</option>";});
 s.innerHTML=h;s.value=String(k.v140_kod||"");
 s.addEventListener("input",function(e){e.stopPropagation();});
 s.addEventListener("change",function(e){
   e.stopPropagation();
   var l=kodListesi(tur,true),z=l[i];if(!z)return;
   z.v140_kod=s.value;delete z.v140_kod_turu;delete z.v140_kod_adi;
 });
 return s;
}
function kodlarCiz(){
 var cur=aktif();
 ["genel","kira","nafaka","rehin"].forEach(function(tur){
   if(cur!==tur)return;
   var cap=D?$("#"+tur+"KalemGovde"):$({genel:"#mGenelKalemListe",kira:"#mKiraKalemListe",rehin:"#mRehinKalemListe",nafaka:"#mNafWrap"}[tur]);
   if(!cap)return;
   var l=kodListesi(tur,false);
   if((tur==="nafaka")&&(!D||(D&&(l.length===0)))){
      var id=D?"v140NafakaOto":"v140NafakaMobil";
      if(D)l=(ekDurum.nafakaSonHesap&&ekDurum.nafakaSonHesap.kalemler)||[];
      var box=document.getElementById(id);
      if(!box){box=document.createElement("div");box.id=id;box.style.cssText="margin:8px 0";if(D){var tb=cap.closest("table");(tb||cap).insertAdjacentElement("afterend",box);}else cap.appendChild(box);}
      otoNafakaCiz(box,l);
      return;
   }
   if(D&&tur==="nafaka"){var old=$("#v140NafakaOto");if(old){old.innerHTML="";old.dataset.h="";}}
   Array.prototype.forEach.call(cap.children,function(row){});
   Array.prototype.slice.call(cap.children).forEach(function(row,i){
     if(D&&row.tagName!=="TR")return;
     var k=l[i];if(!k)return;
     var s=$("select.v140kod",row);
     if(!s){s=kodSec(k,tur,i);if(D){var td=document.createElement("td");td.className="v140kodTd";td.appendChild(s);row.insertBefore(td,row.lastElementChild);}else{row.appendChild(s);}}
     else if(document.activeElement!==s)s.value=String(k.v140_kod||"");
   });
   if(D){
     var tab=cap.closest("table"),bas=tab&&tab.querySelector("thead tr");
     if(bas&&!$(".v140kodBas",bas)){var th=document.createElement("th");th.className="v140kodBas";th.textContent="UYAP Kodu";bas.insertBefore(th,bas.lastElementChild);}
   }
 });
}
var otoKod={};
function otoNafakaCiz(box,l){
 var h=l.map(function(k,i){return (k.aciklama||"")+"|"+k.tutar;}).join(";");
 if(box.dataset.h!==h||box.children.length!==(l.length?l.length+1:0)){
   box.innerHTML="";box.dataset.h=h;
   if(!l.length)return;
   var b=document.createElement("div");b.innerHTML="<b>Aylık nafaka kalemleri — UYAP kodu</b>";box.appendChild(b);
   l.forEach(function(k,i){
     var row=document.createElement("div");row.style.cssText="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin:5px 0;font-size:13px";
     var lab=document.createElement("span");lab.textContent=(k.aciklama||"Nafaka")+" — "+fmt(typeof k.tutar==="number"?k.tutar:num(k.tutar))+" "+(k.para_birimi||"TL");lab.style.flex="1";
     row.appendChild(lab);
     var s=kodSec(k,"nafaka",i);
     if(D){
       var key=String(k.aciklama||i);
       if(!k.v140_kod&&otoKod[key])s.value=otoKod[key];
     }
     row.appendChild(s);box.appendChild(row);
   });
 }
 $$("select.v140kod",box).forEach(function(s,i){
   if(document.activeElement===s||!l[i])return;
   var v=String(l[i].v140_kod||"");
   if(D&&!(ekDurum.nafakaKalemler||[]).length)v=otoKod[String(l[i].aciklama||i)]||"";
   s.value=v;
 });
}
document.addEventListener("change",function(e){
 var s=e.target;
 if(!D||!s||!s.classList||!s.classList.contains("v140kod")||!s.closest("#v140NafakaOto"))return;
 var l=(ekDurum.nafakaSonHesap&&ekDurum.nafakaSonHesap.kalemler)||[];
 // Desktop otomatik aylar: seçimleri ayrı sakla; kalem oluşturma davranışını değiştirme.
 var rows=$$("#v140NafakaOto select.v140kod"),i=rows.indexOf(s);
 if(i>=0&&l[i]){otoKod[String(l[i].aciklama||i)]=s.value;}
},true);
function masaustuPayload(tur,p){
 if(tur==="nafaka"&&p&&(!p.kalemler||!p.kalemler.length)&&Object.keys(otoKod).some(function(k){return !!otoKod[k];})){
   var l=(ekDurum.nafakaSonHesap&&ekDurum.nafakaSonHesap.kalemler)||[];
   if(l.length)p.kalemler=l.map(function(k,i){var z=Object.assign({},k);z.tutar=typeof k.tutar==="number"?k.tutar.toFixed(2).replace(".",","):k.tutar;z.v140_kod=otoKod[String(k.aciklama||i)]||"";return z;});
 }
 return p;
}
var PB={TL:{kod:"PRBRMTL",adi:"TL - Türk Lirası"},EUR:{kod:"PRBRMEUR",adi:"EUR - Euro"},USD:{kod:"PRBRMUSD",adi:"USD - ABD Doları"},GBP:{kod:"PRBRMGBP",adi:"GBP - İngiliz Sterlini"},CHF:{kod:"PRBRMCHF",adi:"CHF - İsviçre Frankı"}};
function mobilXml(xml,tur){
 if(!xml)return xml;
 var sel=kodListesi(tur==="rehin"?"rehin":tur,false);
 var aktifSel=(sel||[]).filter(function(k){return k&&k.secili!==false&&num(k.tutar)>0;});
 var kodVar=aktifSel.some(function(k){return k.v140_kod;});
 var doviz=tur==="genel"&&aktifSel.some(function(k){return k.para_birimi&&k.para_birimi!=="TL";});
 var aktar=tur==="genel"&&aktifSel.some(function(k){return k.v140_faiz_oran;});
 if(!kodVar&&!doviz&&!aktar)return xml;
 var doc=new DOMParser().parseFromString(xml,"application/xml");
 if(doc.querySelector("parsererror"))return xml;
 var tum=$$("alacakKalemi",doc),ana=tum.filter(function(a){return a.getAttribute("alacakKalemKodTuru")!=="2"&&!/^kalem_faiz/.test(a.getAttribute("id")||"");});
 ana.forEach(function(a,i){
   var k=aktifSel[i];if(!k)return;
   if(k.v140_kod){a.setAttribute("alacakKalemKod",k.v140_kod);var ad=k.v140_kod_adi||((KODLAR.filter(function(x){return x[0]===String(k.v140_kod);})[0]||[])[1]);if(ad)a.setAttribute("alacakKalemAdi",ad);if(k.v140_kod_turu!=null)a.setAttribute("alacakKalemKodTuru",String(k.v140_kod_turu));}
   if(tur==="genel"){
     var pb=PB[k.para_birimi||"TL"]||PB.TL;
     var n=a.nextElementSibling;
     while(n&&/^kalem_faiz/.test(n.getAttribute("id")||"")){if(k.para_birimi&&k.para_birimi!=="TL"){n.setAttribute("tutarTur",pb.kod);n.setAttribute("tutarAdi",pb.adi);n.setAttribute("dovizKurCevrimi","0");}n=n.nextElementSibling;}
     var f=a.getElementsByTagName("faiz")[0];
     if(f&&k.v140_faiz_oran){f.setAttribute("faizOran",Number(k.v140_faiz_oran).toFixed(2));}
     if(f&&k.para_birimi&&k.para_birimi!=="TL"){f.setAttribute("faizTipKod","FAIZT00003");f.setAttribute("faizTipKodAciklama","Diğer");}
   }
 });
 if(doviz){
   var da=$("digerAlacak",doc),grup={};
   tum.forEach(function(a){var p=PARA[a.getAttribute("tutarTur")]||"TL";if(!grup[p])grup[p]={ana:[],faiz:0,asil:0};var g=grup[p],t=Number(a.getAttribute("alacakKalemTutar")||0);g.ana.push(a);if(a.getAttribute("alacakKalemKod")==="7182")g.faiz+=t;else g.asil+=t;});
   var ps=Object.keys(grup);
   if(da&&ps.length===1){da.setAttribute("tutarTur",PB[ps[0]].kod);da.setAttribute("tutarAdi",PB[ps[0]].adi);}
   else if(da&&ps.length>1){
     var once=da;
     ps.forEach(function(p,i){
       var nd=da.cloneNode(false);nd.setAttribute("id",i===0?da.getAttribute("id"):("diger_"+(i+1)));
       nd.setAttribute("tutar",grup[p].asil.toFixed(2));nd.setAttribute("tutarTur",PB[p].kod);nd.setAttribute("tutarAdi",PB[p].adi);
       grup[p].ana.forEach(function(a){nd.appendChild(a);});
       Array.prototype.slice.call(da.children).forEach(function(c){if(c.tagName!=="alacakKalemi")nd.appendChild(c.cloneNode(true));});
       da.parentNode.insertBefore(nd,da);
     });
     da.parentNode.removeChild(da);
   }
   var dosya=$("dosya",doc),day=(root.UYAP_EK&&val($("#mg_dayanak")))||val($("#mg_tur"))||"Fatura / Sözleşme";
   var talep=day+" gereğince "+ps.map(function(p){var g=grup[p];return fmt(g.asil)+" "+p+" asıl alacak ve "+fmt(g.faiz)+" "+p+" işlemiş faiz olmak üzere toplam "+fmt(g.asil+g.faiz)+" "+p;}).join("; ")+" tahsili talebidir.";
   dosya.setAttribute("alacaklininTalepEttigiHak",talep);
 }
 var decl=(xml.match(/^ *[?]/)||[]);
 var m=/^<\?xml[^?]*\?>/.exec(xml);
 return (m?m[0]+"\n":"")+new XMLSerializer().serializeToString(doc.documentElement);
}
function ozet(res,tur){
 if(!res||!res.xml||tur!=="genel")return res;
 try{
   var doc=new DOMParser().parseFromString(res.xml,"application/xml"),g={};
   $$("alacakKalemi",doc).forEach(function(a){var p=PARA[a.getAttribute("tutarTur")]||"TL";g[p]=(g[p]||0)+Number(a.getAttribute("alacakKalemTutar")||0);});
   var ps=Object.keys(g);
   if(ps.some(function(p){return p!=="TL";})){res.ozet=res.ozet||{};res.ozet.toplamMetni=ps.map(function(p){return fmt(g[p])+" "+p;}).join(" + ");if(ps.length===1)res.ozet.para=ps[0];}
 }catch(e){}
 return res;
}
function yeniEvrak(){onay=null;ayar=bosAyar();otoKod={};}
root.UYAP_V140={
 kontrol:kontrol,hesapla:hesapla,ibrazHesap:ibrazHesap,topla:topla,rapor:rapor,tr:tr,tarih:tarih,fmt:fmt,
 xmlToplam:function(xml){var r={xml:xml,ozet:{}};ozet(r,"genel");return r.ozet.toplamMetni||"";},
 arsivKarari:arsivKarari,mobilXml:mobilXml,ozet:ozet,masaustuPayload:masaustuPayload,kodlarCiz:kodlarCiz,
 ayarYer:function(v){if(v!==undefined){ayar.yer=v==="oto"?"":v;ayar.senetYer={};panelCiz(true);}return ayar.yer||"oto";},
 taslakKaydi:function(){var t=clone(ayar)||{};return {ayar:t,onay:onay,genelKarar:genelKarar,otoKod:otoKod,
   kodlar:["genel","kira","nafaka","rehin"].reduce(function(o,k){o[k]=kodListesi(k,false).map(function(x){return x&&x.v140_kod||"";});return o;},{}),
   genel:genelKarar?clone(kodListesi("genel",false)):null};},
 taslakYukle:function(t){
   ayar=bosAyar();onay=null;genelKarar=null;otoKod={};
   if(!t){panelCiz(true);return;}
   if(t.ayar)ayar=Object.assign(bosAyar(),t.ayar);
   onay=t.onay||null;genelKarar=t.genelKarar||null;otoKod=t.otoKod||{};
   if(t.genel){
     if(D){ekDurum.genelKalemler=clone(t.genel);genelKalemCiz();}
     else if(root.UYAP_EK&&root.UYAP_EK.v140){root.UYAP_EK.v140.st.genelKalemler=clone(t.genel);root.UYAP_EK.v140.ciz();}
   }
   if(t.kodlar)Object.keys(t.kodlar).forEach(function(k){var arr=t.kodlar[k]||[];if(!arr.some(Boolean))return;var l=kodListesi(k,true);arr.forEach(function(c,i){if(l[i]&&c)l[i].v140_kod=c;});});
   panelCiz(true);kodlarCiz();
 }
};
function tik(){try{panelCiz(false);kodlarCiz();}catch(e){console.warn("v140",e);}}
setInterval(tik,800);
if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",function(){setTimeout(tik,500);});else setTimeout(tik,500);
})(window);
