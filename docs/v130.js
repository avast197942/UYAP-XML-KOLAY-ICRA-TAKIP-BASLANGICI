/* v1.30.0 / PWA v30 — UDF ve metin katmanlı PDF için yerel isim maskeleme. */
(function () {
  "use strict";
  var LABELS = {"davaci vekili": "AVUKAT", "davacilar vekili": "AVUKAT", "davaci vekilleri": "AVUKAT", "davali vekili": "AVUKAT", "davalilar vekili": "AVUKAT", "davali vekilleri": "AVUKAT", "alacakli vekili": "AVUKAT", "alacaklilar vekili": "AVUKAT", "alacakli vekilleri": "AVUKAT", "borclu vekili": "AVUKAT", "borclular vekili": "AVUKAT", "borclu vekilleri": "AVUKAT", "karsi vekil": "AVUKAT", "karsi taraf vekili": "AVUKAT", "vekil": "AVUKAT", "vekili": "AVUKAT", "vekilleri": "AVUKAT", "avukat": "AVUKAT", "avukati": "AVUKAT", "vekil ad soyad": "AVUKAT", "vekil adi soyadi": "AVUKAT", "hukuki temsilci": "AVUKAT", "davaci": "DAVACI", "davacilar": "DAVACI", "davaci-karsi davali": "DAVACI", "davaci / karsi davali": "DAVACI", "davaci/karsi davali": "DAVACI", "karsi davaci": "DAVACI", "davaci adi soyadi": "DAVACI", "davaci adi soyadi/unvani": "DAVACI", "davaci unvani": "DAVACI", "davaci ad soyad": "DAVACI", "davali": "DAVALI", "davalilar": "DAVALI", "davali-karsi davaci": "DAVALI", "davali / karsi davaci": "DAVALI", "davali/karsi davaci": "DAVALI", "karsi davali": "DAVALI", "davali adi soyadi": "DAVALI", "davali adi soyadi/unvani": "DAVALI", "davali unvani": "DAVALI", "davali ad soyad": "DAVALI", "alacakli": "ALACAKLI", "alacaklilar": "ALACAKLI", "alacakli adi soyadi": "ALACAKLI", "alacakli adi soyadi/unvani": "ALACAKLI", "alacakli adi / unvani": "ALACAKLI", "alacakli unvani": "ALACAKLI", "borclu": "BORCLU", "borclular": "BORCLU", "borclu adi soyadi": "BORCLU", "borclu adi soyadi/unvani": "BORCLU", "borclu adi / unvani": "BORCLU", "borclu unvani": "BORCLU", "asli borclu": "BORCLU", "asla borclu": "BORCLU", "kesideci": "KISI", "kesideciler": "KISI", "lehtar": "KISI", "lehtarlar": "KISI", "duzenleyen": "KISI", "duzenleyen kisi": "KISI", "ciranta": "KISI", "cirantalar": "KISI", "ciro eden": "KISI", "ciro edilen": "KISI", "avalist": "KISI", "aval veren": "KISI", "kefil": "KISI", "kefiller": "KISI", "muteselsil kefil": "KISI", "muteselsil kefiller": "KISI", "muteselsil borclu ve kefil": "KISI", "kiraci": "KISI", "kiracilar": "KISI", "kiraya veren": "KISI", "kiralayan": "KISI", "muvekkil": "KISI", "muvekkiller": "KISI", "vekil eden": "KISI", "vekil edenler": "KISI", "veren": "KISI", "musteri": "KISI", "alici": "KISI", "satici": "KISI", "satici firma": "KISI", "firma": "KISI", "ihbar olunan": "KISI", "mudahil": "KISI", "katilan": "KISI", "musteki": "KISI", "supheli": "KISI", "sanik": "KISI", "tanik": "KISI", "taniklar": "KISI", "mirascisi": "KISI", "mirascilar": "KISI", "miras birakan": "KISI", "hakim": "KISI", "katip": "KISI", "bilirkisi": "KISI", "odeme yapacak": "KISI", "odeyecek": "KISI", "alacakli temsilcisi": "KISI", "temsilci": "KISI", "temsilcisi": "KISI", "yetkili": "KISI", "yetkilisi": "KISI", "imza sahibi": "KISI", "hesap sahibi": "KISI", "hesap sahibi adi": "KISI", "gonderen": "KISI", "karsi taraf": "KISI", "adi soyadi": "GENEL", "ad soyad": "GENEL", "ad soyadi": "GENEL", "adi-soyadi": "GENEL", "adi/soyadi": "GENEL", "adi soyadi / unvani": "GENEL", "adi soyadi/unvani": "GENEL", "ad soyad / unvan": "GENEL", "ad soyad/unvan": "GENEL", "adi soyadi / unvan": "GENEL", "ad soyad / unvani": "GENEL", "adi ve soyadi": "GENEL", "unvani": "GENEL", "unvan": "GENEL", "ticaret unvani": "GENEL", "ticari unvani": "GENEL", "firma unvani": "GENEL", "firma adi": "GENEL", "sirket adi": "GENEL", "sirket unvani": "GENEL", "ad-soyad": "GENEL", "adi, soyadi": "GENEL", "adi soyadi / ticari unvani": "GENEL", "adi soyadi/ticari unvani": "GENEL", "adi, soyadi / unvani": "GENEL"};
  var COMMON = new Set(["a", "ad", "adana", "adi", "adres", "adresi", "alacakli", "ancak", "ankara", "antalya", "asil", "asildir", "asliye", "av", "avukat", "ayrica", "banka", "bankasi", "belirsiz", "bilinmiyor", "bilinmiyor?.", "bir", "borclu", "bos", "bu", "bursa", "cumhuriyeti", "da", "dairesi", "dan", "dava", "davaci", "davali", "de", "den", "dosya", "e", "esas", "eur", "gibi", "gida", "hizmetleri", "hukuk", "hukum", "icin", "icra", "ile", "imza", "imzasi.", "insaat", "istanbul", "izmir", "karar", "kimlik", "konya", "mahkeme", "mahkemesi", "mersin", "mudurlugu", "no", "o", "san", "sanayi", "selcuklu", "soyad", "soyadi", "su", "sulh", "tan", "tc", "ten", "tic", "ticaret", "tl", "turkiye", "turkiye'si", "unvan", "unvani", "usd", "ve", "vekil", "vekili", "veya", "yok", "yoktur"]), SECTOR = new Set(["dis", "enerji", "gida", "hizmet", "hizmetleri", "ic", "ihr.", "ihracat", "imalat", "ins", "ins.", "insaat", "ith.", "ithalat", "limited", "lojistik", "ltd", "nakliyat", "paz.", "pazarlama", "san", "san.", "sanayi", "sanayii", "sti", "tic", "tic.", "ticaret", "turizm", "uretim", "ve"]), STOP = new Set(["a-", "adi", "alacakli", "alacaklilar", "aleyhine", "ancak", "arasinda", "av", "avalist", "avukat", "ayrica", "borclu", "borclular", "bugun", "ciranta", "davaci", "davacilar", "davali", "davalilar", "duzenleyen", "firma", "h-", "hakkinda", "hem", "hukum", "ile", "ilgili", "imza", "imzasi", "isbu", "ise", "kefil", "kesideci", "kiraci", "kiraya", "lehine", "lehtar", "mahkeme", "mahkemesi", "mukabilinde", "muteselsil", "muvekkil", "sayin", "sirket", "sirketi", "soyadi", "sozlesme", "sozlesmesi", "t.c.", "tarafi", "tarafindan", "tarafinin", "tc", "terafi", "the", "unvan", "unvani", "ve'nin", "vekil", "vekili", "vekilleri", "veren", "veya"]);
  var ISTEM = "GİZLİLİK BELİRTEÇLERİ: Belgedeki kişi, şirket ve avukat adları ile kimlik/iletişim bilgileri [DAVACI_1], [DAVALI_1], [ALACAKLI_1], [BORCLU_1], [AVUKAT_1], [KAYITLI_AVUKAT], [KAYITLI_AVUKAT_2], [KISI_1], [SIRKET_1], [TC_1] gibi belirteçlerle değiştirilmiştir. Bu belirteçleri ilgili alanlara aynen ve köşeli parantezleriyle yazın; yeni belirteç üretmeyin, belirteci ad/soyad diye bölmeyin. Bir tarafın gerçek kişi veya tüzel kişi olduğunu metindeki diğer bağlamdan belirleyin; belirteçleri alanlara aynen aktarın. [KAYITLI_AVUKAT] uygulamada kayıtlı avukattır; hangi tarafın vekiliyse o tarafın vekil alanına yazın. İlamlarda lehine/aleyhine/taraf alanlarına yalnızca davaci, davali veya hazine yazın; hükmün kimin lehine olduğunu ilgili [DAVACI_n] / [DAVALI_n] belirteçlerinden belirleyin. İlamlarda, kayıtlı avukat belirteci davacı vekilindeyse \"muvekkil_taraf\": \"davaci\", davalı vekilindeyse \"muvekkil_taraf\": \"davali\" yazın; belirsizse boş bırakın.";
  var SUFFIX = new RegExp("(?<![a-z0-9])(?:a\\.\\s?s\\.?|as(?=\\s*$)|anonim\\s+sirketi|anonim\\s+ortakligi|ltd\\.?\\s*(?:sti\\.?|sirketi)|limited\\s+(?:sti\\.?|sirketi)|ltd\\.|kooperatifi|kooperatif|koop\\.?|kollektif\\s+sirketi|komandit\\s+sirketi|kol\\.?\\s*sti\\.?|kom\\.?\\s*sti\\.?|ticaret\\s+a\\.o\\.?)(?![a-z0-9])", "g");
  var TOKEN_SOURCE = "\\[(?:(?:TC|VKN|MERSIS|IBAN|TEL|ADRES|DAVACI|DAVALI|ALACAKLI|BORCLU|AVUKAT|KISI|SIRKET)_\\d+|KAYITLI_AVUKAT(?:_\\d+)?)\\]";
  var script = document.currentScript;
  var BASE = script && script.src ? new URL("./", script.src).href : new URL("./", location.href).href;

  function fold(s) {
    var map = {"İ":"i","I":"i","ı":"i","Ş":"s","ş":"s","Ğ":"g","ğ":"g","Ü":"u","ü":"u","Ö":"o","ö":"o","Ç":"c","ç":"c","Â":"a","â":"a","Î":"i","î":"i","Û":"u","û":"u"};
    var out = "";
    s = String(s == null ? "" : s);
    for (var i = 0; i < s.length; i++) {
      var c = map[s[i]] || s[i], l = c.toLowerCase();
      out += l.length === 1 ? l : c;
    }
    return out;
  }
  function esc(s) { return String(s).replace(/[.*+?^|{[\]()}/\\]/g, function(c){return "\\"+c;}).replace(/[$]/g, function(c){return "\\"+c;}); }
  function trim(s, chars) {
    s = String(s || "");
    chars = chars == null ? " \t\r\n:;,.-–—\"'“”[]" : chars;
    var a = 0, b = s.length;
    while (a < b && chars.indexOf(s[a]) >= 0) a++;
    while (b > a && chars.indexOf(s[b - 1]) >= 0) b--;
    return s.slice(a, b);
  }
  function words(s) { return String(s || "").trim().split(/\s+/).filter(Boolean); }
  function norm(s) { return fold(s).replace(/\s+/g, " ").trim(); }
  function upper(w) { return !!w && (w[0] !== w[0].toLowerCase() || /[0-9]/.test(w[0])); }
  function isCompany(s) { return new RegExp(SUFFIX.source).test(fold(s)); }
  function wordPattern(v) { return "(?<![a-z0-9_])" + words(fold(v)).map(esc).join("\\s+") + "(?![a-z0-9_])"; }
  function shortCompany(n) {
    var ms = Array.from(fold(n).matchAll(new RegExp(SUFFIX.source, "g")));
    if (!ms.length) return [];
    var sh = trim(n.slice(0, ms[ms.length - 1].index), " ,.-"), out = [];
    if (sh.length >= 3) out.push(sh);
    var w = words(sh);
    while (w.length > 1 && (SECTOR.has(trim(fold(w[w.length - 1]), ".")) || ["ve", "&"].indexOf(fold(w[w.length - 1])) >= 0)) w.pop();
    var core = trim(w.join(" "), " ,.-");
    if (core.length >= 3 && fold(core) !== fold(sh) && !COMMON.has(fold(core))) out.push(core);
    return out;
  }
  function lawyers(list) {
    var out = [], seen = new Set();
    (list || []).forEach(function (v) {
      if (v && typeof v === "object") v = v.ad_soyad || v.adsoyad || ((v.ad || v.adi || "") + " " + (v.soyad || v.soyadi || ""));
      var n = String(v || "").replace(/^\s*(?:Av\.?|Avukat|AV\.?|AVUKAT)\s+/i, "").trim();
      var k = norm(n);
      if (k && !seen.has(k)) { seen.add(k); out.push(n); }
    });
    return out;
  }
  function lawyerMatch(a, b) {
    if (window.UYAP_V129 && window.UYAP_V129.avukatEslesir) return window.UYAP_V129.avukatEslesir(a, b);
    return norm(a) === norm(b);
  }
  function labelParts(line) {
    var f = fold(line), m = f.match(/^\s*(?:(?:\d+\s*[).\]]|[-*•])\s*)?([a-z][a-z0-9 ./,\-()]{1,48}?)\s*(?::|=|\s[-–—]\s|\t)\s*(.*)$/);
    if (!m) {
      var t = f.trim();
      return Object.prototype.hasOwnProperty.call(LABELS, t) ? [t, ""] : null;
    }
    var lab = m[1].trim().replace(/\s+/g, " ").replace(/\s*\(\s*(?:ler|lar|i|leri)\s*\)$/, "").replace(/\s+\d+$/, "");
    if (!Object.prototype.hasOwnProperty.call(LABELS, lab)) return null;
    var prefix = m[0].match(/^\s*(?:(?:\d+\s*[).\]]|[-*•])\s*)?[a-z][a-z0-9 ./,\-()]{1,48}?\s*(?::|=|\s[-–—]\s|\t)\s*/);
    return [lab, line.slice(prefix ? prefix[0].length : f.length - m[2].length)];
  }
  function cutValue(v) {
    var f = fold(v), cut = v.length;
    [/\s*[\[(]/, /\s+[-–—]\s+/, /\s*[|]\s*/, /[,;]?\s+(?:t\.?\s?c\.?(?:\s+kimlik)?|tckn|vkn|v\.\s?k\.\s?n|vergi|mersis|adres|adresi|tel|telefon|gsm|iban|baro|sicil|uets|dogum|baba|anna|ana adi)\b/, /\s+\d{10,16}\b/, /\s{3,}(?=[a-z])/].forEach(function (p) {
      var m = f.match(p); if (m && m.index < cut) cut = m.index;
    });
    return v.slice(0, cut).trim();
  }
  function extract(text) {
    var found = [], current = "", lines = text.split(/\r?\n/);
    lines.forEach(function (line, i) {
      var segments = [], fl = fold(line), cuts = [], rx = /(?:\s{2,}|\t+|\s*[|;]\s*)(?=(?:davaci|davali|alacakli|borclu|vekil|kefil|muteselsil kefil|kesideci|lehtar|adi soyadi)[a-z /-]{0,18}\s*:)/g, cm;
      while ((cm = rx.exec(fl))) { cuts.push([cm.index, rx.lastIndex]); if (!cm[0].length) rx.lastIndex++; }
      if (cuts.length) {
        var pos = 0;
        cuts.forEach(function (c) { segments.push(line.slice(pos, c[0])); pos = c[1]; });
        segments.push(line.slice(pos));
      } else segments = [line];
      segments.forEach(function (seg) {
        var lp = labelParts(seg); if (!lp) return;
        var role = LABELS[lp[0]], val = lp[1];
        if (role === "GENEL") role = ["DAVACI","DAVALI","ALACAKLI","BORCLU","AVUKAT"].indexOf(current) >= 0 ? current : "KISI";
        else if (role !== "AVUKAT") current = role;
        if (!val.trim() && i + 1 < lines.length && lines[i + 1].trim() && !labelParts(lines[i + 1])) val = lines[i + 1].trim();
        val = cutValue(val); if (!val) return;
        var parts = isCompany(val) ? val.split(/\s*;\s*|\s*,\s*(?=\d+\s*[).])/) : val.split(/\s*(?:;|,|\s+\/\s+|(?<![\p{L}\p{N}_])(?:ve|VE)(?![\p{L}\p{N}_]))\s*/u);
        parts.forEach(function (part) {
          part = part.trim().replace(/^\s*\d+\s*[).]\s*/, "").trim();
          var r = role, av = fold(part).match(/^(?:stj\.?\s*)?(?:av\.?|avukat)\s+/);
          if (av) { part = part.slice(av[0].length); r = "AVUKAT"; }
          part = isCompany(part) ? trim(part, " \t,;") : trim(part).replace(/^\s*\d+\s*[)./-]\s*/, "");
          if (!part || part.length < 3 || part.length > 150) return;
          var fp = fold(part);
          if (["yok","yoktur","asil","asilen","kendisi","bos","-","bulunmuyor"].indexOf(fp) >= 0 || COMMON.has(fp) || /^[\d\s./-]+$/.test(part)) return;
          var w = words(part);
          if (w.length > 10) return;
          if (isCompany(part)) {
            if (r === "KISI" || r === "AVUKAT") r = "SIRKET";
          } else {
            if (w.length > 5) return;
            if (!w.every(function (x) { return upper(x) || ["ve","bin","ibn"].indexOf(fold(x)) >= 0; })) {
              if (!(part === part.toLowerCase() && w.length >= 2 && w.length <= 4)) return;
            }
          }
          found.push([part, r]);
        });
      });
    });

    var f = fold(text), ar = /(?<![a-z0-9])(?:stj\.?\s*)?(?:av\.|avukat\b|av\b)\s*/g, am;
    while ((am = ar.exec(f))) {
      var line = text.slice(ar.lastIndex, ar.lastIndex + 100).split("\n")[0], got = [], ws = Array.from(line.matchAll(/\S+/g));
      for (var k = 0; k < ws.length; k++) {
        var word = ws[k][0], core = word.replace(/[,;:]+$/, "");
        if (!core || !/^\p{L}/u.test(core) || core[0] === core[0].toLowerCase()) break;
        if (["baro","barosu","tck","tc","ve","ile","tarafindan","adres","uets","sicil"].indexOf(trim(fold(core), ".,")) >= 0) break;
        got.push(core);
        if (word !== core || got.length === 3) break;
      }
      while (got.length && ["davaci","davali","alacakli","borclu"].indexOf(trim(fold(got[got.length - 1]), ".")) >= 0) got.pop();
      if (got.length === 3 && ["konya","ankara","istanbul","mahkemesi","asil","imza","imzasi"].indexOf(trim(fold(got[2]), ".")) >= 0) got.pop();
      if (got.length >= 2) found.push([trim(got.join(" "), " ."), "AVUKAT"]);
      else if (got.length === 1 && got[0].length >= 3) found.push([got[0], "AVUKAT"]);
    }

    text.split("\n").forEach(function (ln) {
      Array.from(fold(ln).matchAll(new RegExp(SUFFIX.source, "g"))).forEach(function (sm) {
        var prefix = ln.slice(0, sm.index), ws = Array.from(prefix.matchAll(/\S+/g)), start = sm.index, count = 0;
        for (var j = ws.length - 1; j >= 0; j--) {
          var w = ws[j], word = w[0], fw = fold(word);
          if (/[:,;]$/.test(word)) break;
          if (word.indexOf(":") >= 0) {
            var idx = word.lastIndexOf(":"), tail = word.slice(idx + 1);
            if (tail && upper(tail)) start = w.index + idx + 1;
            break;
          }
          var clean = trim(fw, "([{\"'“”");
          if (STOP.has(clean) || /^\d+\.$/.test(word)) break;
          if (!(upper(word.replace(/^[([{"'“”]+/, "")) || ["ve","&","-"].indexOf(fw) >= 0)) break;
          if ("([{\"'“”".indexOf(word[0]) >= 0) { start = w.index + 1; count++; break; }
          start = w.index; count++;
          if (count >= 10) break;
        }
        if (count) {
          var name = trim(ln.slice(start, sm.index + sm[0].length), " \t,;:-–—");
          while (/^(?:ve|VE|&|-)\s+/.test(name)) name = name.replace(/^\S+\s+/, "");
          if (words(name).length >= 2 || (words(name).length === 1 && !new RegExp("^(?:" + SUFFIX.source + ")$").test(fold(name)))) found.push([name, "SIRKET"]);
        }
      });
    });
    return found;
  }


  function structuredNames(text) {
    var out=[], role="";
    if(text.indexOf("TAKİP TALEBİ ÖNİZLEMESİ:")<0 && text.indexOf("<dosya")<0) return out;
    function unesc(s){return s.replace(/&quot;/g,'"').replace(/&apos;/g,"'").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&amp;/g,"&");}
    text.split(/\r?\n/).forEach(function(line){
      var m=line.match(/^\s*"(alacaklilar|borclular|vekiller|borclu_vekilleri|alacak_kalemleri)"\s*:/);
      if(m) role={alacaklilar:"ALACAKLI",borclular:"BORCLU",vekiller:"AVUKAT",borclu_vekilleri:"AVUKAT"}[m[1]]||"";
      if(role){
        m=line.match(/^\s*"(ad|adi|ad_soyad|adsoyad|unvan|isim)"\s*:\s*("(?:[^"\\]|\\.)*")/);
        if(m){try{var n=JSON.parse(m[2]).trim();if(n.length>=3)out.push([n,role]);}catch(e){}}
      }
    });
    Array.from(text.matchAll(/<([A-Za-z][\w]*)\b([^<>]*)>/g)).forEach(function(tag){
      var attrs={};
      Array.from(tag[2].matchAll(/([\w]+)\s*=\s*"([^"]*)"/g)).forEach(function(a){attrs[a[1]]=unesc(a[2]);});
      var n=((attrs.adi||attrs.ad||attrs.kurumAdi||"")+" "+(attrs.soyadi||attrs.soyad||"")).trim();
      if(n.length>=3)out.push([n,tag[1].toLowerCase().indexOf("vekil")>=0?"AVUKAT":(isCompany(n)?"SIRKET":"KISI")]);
    });
    Array.from(text.matchAll(/<(adi|ad|adSoyad|ad_soyad|unvan|unvani)>([^<>]{3,150})<\/\1>/gi)).forEach(function(m){out.push([unesc(m[2]).trim(),"KISI"]);});
    Array.from(text.matchAll(/<adi>([^<>]+)<\/adi>\s*<soyadi>([^<>]+)<\/soyadi>/gi)).forEach(function(m){out.push([unesc(m[1]+" "+m[2]).trim(),"KISI"]);});
    return out;
  }

  function maskMany(texts, baseMask, saved) {
    var map = {}, extra = {};
    texts = texts.map(function (t) { return String(t || ""); });
    var full = texts.filter(Boolean).join("\n");
    var prepared = texts.map(function (t) {
      var pat = /(?:[^\s,;:]+\s+){0,2}[^\s,;:]+\s+(?:Mahallesi|Mah\.|MAHALLESİ|MAH\.|Mh\.|MH\.)\s*,?\s*[^\n;]{3,160}/g;
      return t.replace(pat, function (s, offset) {
        if (!/(?:cad|cadde|sok|sokak|bulvar|blv|sk\.|cd\.)/.test(fold(s))) return s;
        var before = offset === 0 ? "" : t.slice(t.lastIndexOf("\n", offset - 1) + 1, offset);
        if (/adres(?:i)?\s*[:\-]/.test(fold(before + s))) return s;
        var prefix = "", mah = fold(s).search(/(?:mahallesi|mah\.|mh\.)/);
        var head = mah >= 0 ? s.slice(0, mah) : s;
        var seps = Array.from(head.matchAll(/:\s*|\s[-–—]\s/g));
        if (seps.length) { var lastSep = seps[seps.length - 1]; prefix = s.slice(0, lastSep.index + lastSep[0].length); s = s.slice(prefix.length); }
        var existing = Object.keys(extra).find(function (k) { return extra[k] === s.trim(); });
        if (existing) return prefix + existing;
        var tok = "[ADRES_" + (101 + Object.keys(extra).length) + "]";
        extra[tok] = s.trim();
        return prefix + tok;
      });
    });
    var sep = "\n\u241e\n", base = baseMask(prepared.join(sep)), parts = base.maskeli.split(sep);
    Object.assign(map, base.harita);
    if (parts.length !== texts.length) {
      parts = []; map = {};
      prepared.forEach(function (t) {
        var b = baseMask(t), rev = {};
        Object.keys(map).forEach(function (k) { rev[map[k]] = k; });
        parts.push(b.maskeli.replace(new RegExp(TOKEN_SOURCE, "g"), function (tok) {
          var val = b.harita[tok]; if (val == null) return tok;
          if (rev[val]) return rev[val];
          var typ = tok.slice(1).split("_").slice(0, -1).join("_"), n = 1;
          while (map["[" + typ + "_" + n + "]"]) n++;
          var nt = "[" + typ + "_" + n + "]"; map[nt] = val; rev[val] = nt; return nt;
        }));
      });
    }
    Object.assign(map, extra);

    var entities = [], index = new Map(), avs = lawyers(saved), ff = fold(full);
    function savedTok(i) { return i === 0 ? "[KAYITLI_AVUKAT]" : "[KAYITLI_AVUKAT_" + (i + 1) + "]"; }
    avs.forEach(function (l, i) {
      var w = words(fold(l)), sur = w[w.length - 1] || "";
      if (new RegExp(wordPattern(l)).test(ff) || (sur.length >= 3 && new RegExp(wordPattern(sur)).test(ff))) {
        var e = {name:l, role:"AVUKAT", token:savedTok(i), saved:true, aliases:[]};
        entities.push(e); index.set(norm(l), e);
      }
    });
    structuredNames(full).concat(extract(full)).forEach(function (item) {
      var name = item[0], role = item[1], key = norm(name);
      if (!key) return;
      var ex = index.get(key) || null, j;
      if (!ex) {
        for (j = 0; j < entities.length; j++) {
          var e = entities[j];
          if (e.saved) {
            if (role === "AVUKAT" && lawyerMatch(e.name, name)) { ex = e; e.aliases.push(name); break; }
          } else if (isCompany(e.name) || isCompany(name)) {
            var a = [norm(e.name)].concat(shortCompany(e.name).map(fold));
            var b = [key].concat(shortCompany(name).map(fold));
            if (a.some(function (x) { return b.indexOf(x) >= 0; })) {
              ex = e;
              if (name.length > e.name.length) { e.aliases.push(e.name); e.name = name; }
              else e.aliases.push(name);
              if (e.role === "SIRKET" && ["DAVACI","DAVALI","ALACAKLI","BORCLU"].indexOf(role) >= 0) e.role = role;
              break;
            }
          }
        }
      }
      if (!ex && role === "AVUKAT") {
        for (var ai = 0; ai < avs.length; ai++) {
          if (lawyerMatch(avs[ai], name)) {
            var st = savedTok(ai);
            ex = entities.find(function (en) { return en.token === st; });
            if (!ex) { ex = {name:avs[ai], role:"AVUKAT", token:st, saved:true, aliases:[name]}; entities.push(ex); }
            else ex.aliases.push(name);
            break;
          }
        }
      }
      if (ex) {
        index.set(key, ex);
        if (!ex.saved && ex.role === "KISI" && ["DAVACI","DAVALI","ALACAKLI","BORCLU","AVUKAT"].indexOf(role) >= 0) ex.role = role;
        return;
      }
      var ne = {name:name, role:role, token:"", saved:false, aliases:[]};
      entities.push(ne); index.set(key, ne);
    });
    var counters = {}, variants = new Map();
    function add(v, e, pri) {
      v = v.trim(); if (v.length < 3) return;
      var k = norm(v), old = variants.get(k);
      if (!old || pri > old[1]) variants.set(k, [e.token, pri]);
    }
    entities.forEach(function (e) {
      if (!e.token) { counters[e.role] = (counters[e.role] || 0) + 1; e.token = "[" + e.role + "_" + counters[e.role] + "]"; }
      map[e.token] = e.name;
      var pri = e.saved ? 3 : 2;
      [e.name].concat(e.aliases).forEach(function (n) {
        add(n, e, pri + 2);
        if (isCompany(n)) shortCompany(n).forEach(function (sh) { add(sh, e, pri); });
        else {
          var ws = words(n).map(function (w) { return trim(w, ".,"); }).filter(Boolean);
          if (ws.length >= 2) {
            var sur = ws[ws.length - 1];
            if (sur.length >= 3 && !COMMON.has(fold(sur))) add(sur, e, pri);
            ws.slice(0, -1).forEach(function (first) { if (first.length >= 3 && !COMMON.has(fold(first))) add(first, e, pri - 1); });
          }
        }
      });
    });
    var keys = Array.from(variants.keys()).sort(function (a, b) { return b.length - a.length; });
    var pattern = keys.length ? "(?<![a-z0-9_])(?:" + keys.map(function (k) { return k.split(" ").map(esc).join("\\s+"); }).join("|") + ")(?![a-z0-9_])" : "";
    function segment(s) {
      if (!s || !pattern) return s;
      var out = "", last = 0;
      Array.from(fold(s).matchAll(new RegExp(pattern, "g"))).forEach(function (m) {
        var k = norm(s.slice(m.index, m.index + m[0].length)), v = variants.get(k), orig = s.slice(m.index, m.index + m[0].length);
        if (!v) return;
        if (v[1] < 4 && k.indexOf(" ") < 0 && orig[0] !== orig[0].toUpperCase() && s !== s.toLowerCase()) return;
        out += s.slice(last, m.index) + v[0]; last = m.index + m[0].length;
      });
      return out + s.slice(last);
    }
    parts = parts.map(function (t) {
      var out = "", last = 0;
      Array.from(t.matchAll(new RegExp(TOKEN_SOURCE, "g"))).forEach(function (m) {
        out += segment(t.slice(last, m.index)) + m[0]; last = m.index + m[0].length;
      });
      return out + segment(t.slice(last));
    });
    return {texts:parts, harita:map};
  }

  function restore(data, map) {
    var missing = [];
    function walk(o, path) {
      if (typeof o === "string") return o.replace(new RegExp(TOKEN_SOURCE, "g"), function (tok) {
        if (map && Object.prototype.hasOwnProperty.call(map, tok)) return map[tok];
        missing.push(path || tok); return tok;
      });
      if (Array.isArray(o)) return o.map(function (v, i) { return walk(v, path + "[" + i + "]"); });
      if (o && typeof o === "object") {
        var r = {}; Object.keys(o).forEach(function (k) { r[k] = walk(o[k], path ? path + "." + k : k); }); return r;
      }
      return o;
    }
    return {veri:walk(data, ""), cozulmeyen:Array.from(new Set(missing))};
  }
  function warn(fields) {
    if (!fields || !fields.length) return;
    var d = document.getElementById("v130MaskeUyari");
    if (!d) {
      d = document.createElement("div"); d.id = "v130MaskeUyari";
      d.setAttribute("role", "alert");
      d.style.cssText = "position:fixed;z-index:2147483647;left:12px;right:12px;bottom:12px;max-width:760px;margin:auto;background:#fce7f3;color:#9d174d;border:2px solid #ec4899;border-radius:10px;padding:10px 14px;font:600 13px/1.4 sans-serif;box-shadow:0 4px 16px #0002;overflow-wrap:anywhere";
      (document.body || document.documentElement).appendChild(d);
    }
    d.textContent = "";
    var t = document.createElement("span");
    t.textContent = "Okunamadı / Doğrula: " + fields.map(function (f) { return String(f).replace(/^Okunamadı\s*\/\s*Doğrula:\s*/, ""); }).join(", ") + " ";
    var b = document.createElement("button"); b.type = "button"; b.textContent = "Kapat";
    b.style.cssText = "margin-left:8px;cursor:pointer";
    b.onclick = function () { d.remove(); };
    d.appendChild(t); d.appendChild(b);
  }
  function scan(data) {
    var fields = [];
    function walk(o, path, depth) {
      if (depth > 8 || o == null) return;
      if (typeof o === "string") {
        if (/Okunamadı\s*\/\s*Doğrula/.test(o)) fields.push(o);
        else if (new RegExp(TOKEN_SOURCE).test(o)) fields.push((path ? path + ": " : "") + o);
        return;
      }
      if (Array.isArray(o)) { o.forEach(function (v, i) { walk(v, path ? path + "[" + i + "]" : String(i), depth + 1); }); return; }
      if (typeof o === "object") Object.keys(o).forEach(function (k) {
        if (k === "onizleme" || k === "gorseller") return;
        if ((k === "_maske_cozulmeyen" || k === "cozulmeyen_maske" || k === "maske_cozulmeyen") && Array.isArray(o[k])) {
          fields = fields.concat(o[k].map(String)); return;
        }
        walk(o[k], path ? path + "." + k : k, depth + 1);
      });
    }
    walk(data, "", 0);
    if (fields.length) warn(Array.from(new Set(fields)).slice(0, 12));
  }

  var pdfPromise = null, pdfCache = new Map();
  function loadScript(src) {
    return new Promise(function (resolve, reject) {
      var s = document.createElement("script"); s.src = src;
      s.onload = resolve; s.onerror = function () { s.remove(); reject(new Error("PDF okuyucu yüklenemedi")); };
      document.head.appendChild(s);
    });
  }
  async function pdfLib() {
    if (!pdfPromise) pdfPromise = (async function () {
      await loadScript(BASE + "pdfjs/pdf.worker.min.js?v=39");
      await loadScript(BASE + "pdfjs/pdf.min.js?v=39");
      window.pdfjsLib.GlobalWorkerOptions.workerSrc = BASE + "pdfjs/pdf.worker.min.js?v=39";
      return window.pdfjsLib;
    })().catch(function (e) { pdfPromise = null; throw e; });
    return pdfPromise;
  }
  function bytes(b64) {
    var bin = atob(b64), a = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) a[i] = bin.charCodeAt(i);
    return a;
  }
  function isPdf(b64) { return typeof b64 === "string" && b64.indexOf("JVBERi0") === 0; }
  function isZip(b64) { return typeof b64 === "string" && b64.indexOf("UEsDB") === 0; }
  function textual(t) { return String(t || "").replace(/\s/g, "").length >= 20; }

  async function pdfParts(inline) {
    if (pdfCache.has(inline.data)) return pdfCache.get(inline.data);
    var lib = await pdfLib();
    var doc = await lib.getDocument({data:bytes(inline.data), isEvalSupported:false}).promise;
    try {
      var pages = [];
      for (var i = 1; i <= doc.numPages; i++) {
        var page = await doc.getPage(i), tc = await page.getTextContent();
        var text = "", prev = null;
        tc.items.forEach(function (it) {
          if (typeof it.str !== "string") return;
          if (prev && prev.transform && it.transform) {
            var dy = Math.abs(it.transform[5] - prev.transform[5]);
            var dx = it.transform[4] - (prev.transform[4] + (prev.width || 0));
            if (dy > Math.max(2, (prev.height || 10) * 0.45)) { if (!text.endsWith("\n")) text += "\n"; }
            else if (text && !/\s$/.test(text) && it.str && !/^\s/.test(it.str) && dx > 1) text += " ";
          }
          text += it.str;
          if (it.hasEOL && !text.endsWith("\n")) text += "\n";
          prev = it;
        });
        pages.push({page:page, text:text.trim()});
      }
      var count = pages.filter(function (p) { return textual(p.text); }).length;
      var result = [];
      if (!count) result = [{inline_data:inline}];
      else {
        for (var j = 0; j < pages.length; j++) {
          var p = pages[j];
          if (textual(p.text)) result.push({text:p.text, __v130:true});
          else {
            var vp = p.page.getViewport({scale:1.8}), c = document.createElement("canvas");
            c.width = Math.ceil(vp.width); c.height = Math.ceil(vp.height);
            await p.page.render({canvasContext:c.getContext("2d"), viewport:vp}).promise;
            result.push({inline_data:{mime_type:"image/jpeg", data:c.toDataURL("image/jpeg", 0.9).split(",")[1]}});
          }
        }
      }
      if (pdfCache.size > 12) pdfCache.clear();
      pdfCache.set(inline.data, result);
      return result;
    } finally { try { await doc.destroy(); } catch (e) {} }
  }

  async function savedLawyers(desktop) {
    var list = [];
    if (desktop) {
      try {
        var r = await window.__v130OrigFetch("/api/v130/kayitli-avukatlar");
        if (r.ok) { var d = await r.json(); if (Array.isArray(d.avukatlar)) list = d.avukatlar; }
      } catch (e) {}
      return lawyers(list);
    }
    try {
      var v = JSON.parse(localStorage.getItem("uyap_pwa_vekil_v1") || "null");
      if (v) list.push(v);
    } catch (e) {}
    return lawyers(list);
  }

  async function protectRequest(bodyObj, baseMask, desktop) {
    var records = [], extracted = false, hasInline = false;
    for (var ci = 0; ci < bodyObj.contents.length; ci++) {
      var c = bodyObj.contents[ci], out = [];
      var ps = c.parts || [];
      for (var pi = 0; pi < ps.length; pi++) {
        var p = ps[pi], inline = p.inline_data || p.inlineData;
        if (inline) {
          hasInline = true;
          var mime = String(inline.mime_type || inline.mimeType || "").toLowerCase();
          if ((mime === "application/pdf" || isPdf(inline.data)) && !isZip(inline.data)) {
            var converted = await pdfParts(inline);
            if (converted.length === 1 && converted[0].inline_data && converted[0].inline_data === inline) out.push(p);
            else converted.forEach(function (q) {
              if (q.__v130) { var t = {text:q.text}; out.push(t); records.push({p:t, doc:true}); extracted = true; }
              else out.push(JSON.parse(JSON.stringify(q)));
            });
            continue;
          }
          if (isZip(inline.data) || /udf/.test(mime)) {
            var ab = bytes(inline.data);
            var u = await window.UYAP_V129.udfOku(ab.buffer);
            if (!u.ok) throw new Error(u.hata || "UDF okunamadı");
            var tp = {text:u.metin}; out.push(tp); records.push({p:tp, doc:true}); extracted = true; continue;
          }
        } else if (typeof p.text === "string") records.push({p:p, doc:false});
        out.push(p);
      }
      c.parts = out;
    }

    if (hasInline && !extracted) {
      var legacy = {};
      records.forEach(function (r) {
        if (r.p.text.length > 40) {
          var m = baseMask(r.p.text); r.p.text = m.maskeli; Object.assign(legacy, m.harita);
        }
      });
      return {harita:legacy, legacy:true, gorsel:true};
    }

    var saved = await savedLawyers(desktop);
    var chosen = records.filter(function (r) { return r.doc || r.p.text.length > 40; });
    if (!chosen.length) return {harita:{}, legacy:false, gorsel:false};
    var docs = chosen.filter(function (r) { return r.doc; });
    var result;
    if (docs.length) {
      result = maskMany(docs.map(function (r) { return r.p.text; }), baseMask, saved);
      docs.forEach(function (r, i) { r.p.text = "BELGE METNİ (maskeli):\n" + result.texts[i]; });
    } else {
      result = maskMany(chosen.map(function (r) { return r.p.text; }), baseMask, saved);
      chosen.forEach(function (r, i) { r.p.text = result.texts[i]; });
    }
    var hasData = extracted || Object.keys(result.harita).length > 0;
    if (hasData && chosen.length) {
      var first = records.find(function (r) { return !r.doc; }) || records[0];
      first.p.text += "\n\n" + ISTEM;
    }
    var visual = bodyObj.contents.some(function (c) { return (c.parts || []).some(function (p) { return p.inline_data || p.inlineData; }); });
    return {harita:result.harita, legacy:false, gorsel:visual, aktif:hasData};
  }

  function restoreResponse(txt, map) {
    var outer;
    try { outer = JSON.parse(txt); } catch (e) { return restore(txt, map).veri; }
    var missing = [];
    (outer.candidates || []).forEach(function (c) {
      ((c.content || {}).parts || []).forEach(function (p) {
        if (typeof p.text !== "string") return;
        var raw = p.text, a = raw.indexOf("{"), b = raw.lastIndexOf("}"), inner = null;
        try { inner = JSON.parse(raw); } catch (e) {
          if (a >= 0 && b > a) { try { inner = JSON.parse(raw.slice(a, b + 1)); } catch (_) {} }
        }
        if (inner && typeof inner === "object") {
          var r = restore(inner, map); p.text = JSON.stringify(r.veri); missing = missing.concat(r.cozulmeyen);
        } else {
          p.text = raw.replace(new RegExp(TOKEN_SOURCE, "g"), function (tok) {
            if (map && Object.prototype.hasOwnProperty.call(map, tok)) {
              var inJson = /^\s*[\[{]/.test(raw);
              return inJson ? JSON.stringify(map[tok]).slice(1, -1) : map[tok];
            }
            missing.push(tok); return tok;
          });
        }
      });
    });
    if (missing.length) warn(Array.from(new Set(missing)));
    return JSON.stringify(outer);
  }


  var lastContext = null;
  var originalProtect = protectRequest;
  async function trackedProtect(bodyObj, baseMask, desktop) {
    var rawDocs = [];
    bodyObj.contents.forEach(function(c) {
      (c.parts || []).forEach(function(p) {
        var d=p.inline_data || p.inlineData;
        if(d) rawDocs.push(d);
      });
    });
    var r=await originalProtect(bodyObj,baseMask,desktop);
    var texts=[];
    bodyObj.contents.forEach(function(c) {
      (c.parts || []).forEach(function(p) {
        if(typeof p.text==="string" && p.text.indexOf("BELGE METNİ (maskeli):\n")===0) {
          texts.push(restore(p.text.slice("BELGE METNİ (maskeli):\n".length),r.harita).veri);
        }
      });
    });
    var hadImages=!!(r.legacy);
    lastContext={text:!!(rawDocs.length && texts.length), desktop:desktop, texts:texts};
    r.metinBelgesi=lastContext.text;
    return r;
  }

  async function qwenMask(messages) {
    if(!lastContext || !lastContext.text) return {messages:messages,harita:null};
    var saved=await savedLawyers(lastContext.desktop);
    var copy=JSON.parse(JSON.stringify(messages));
    var extra=lastContext.texts.slice();
    copy.forEach(function(m){
      if(m.role!=="user" || typeof m.content!=="string") return;
      var a=m.content.indexOf("{");
      if(a<0) return;
      try{
        var d=JSON.parse(m.content.slice(a));
        [["davaci","DAVACI"],["davali","DAVALI"],["alacakli","ALACAKLI"],["borclu","BORCLU"],["davaci_vekilleri","Vekili"],["davali_vekilleri","Vekili"]].forEach(function(pair){
          var v=d[pair[0]]; if(!v)return;
          (Array.isArray(v)?v:[v]).forEach(function(x){
            var n=typeof x==="string"?x:(x.ad||x.ad_soyad||x.unvan||"");
            if(n) extra.push(pair[1]+": "+n);
            if(x && typeof x==="object" && x.adres) extra.push("Adres: "+x.adres);
          });
        });
      }catch(e){}
    });
    var idx=[];
    copy.forEach(function(m,i){if(m.role==="user" && typeof m.content==="string")idx.push(i);});
    var inputs=extra.concat(idx.map(function(i){return copy[i].content;}));
    var r=maskMany(inputs,window.UYAP_V129.maskele,saved);
    idx.forEach(function(i,j){
      var out=r.texts[extra.length+j];
      // JSON içinde adresler aynı satırda gelir; özgün belge adreslerini de ayrıca değiştir.
      var rev=Object.keys(r.harita).sort(function(a,b){return String(r.harita[b]).length-String(r.harita[a]).length;});
      rev.forEach(function(tok){
        var val=r.harita[tok];
        if(typeof val!=="string" || val.length<3)return;
        var variants=[val,JSON.stringify(val).slice(1,-1)];
        variants.forEach(function(v){
          if(v && out.indexOf(v)>=0) out=out.split(v).join(tok);
        });
      });
      copy[i].content=out;
    });
    copy.push({role:"user",content:ISTEM});
    return {messages:copy,harita:r.harita};
  }

  window.UYAP_V130 = {
    pdfDosyaMetni:async function(file){
      var data=await new Promise(function(resolve,reject){
        var rd=new FileReader();rd.onload=function(){resolve(String(rd.result||"").split(",")[1]||"");};rd.onerror=reject;rd.readAsDataURL(file);
      });
      var parts=await pdfParts({mime_type:"application/pdf",data:data});
      return parts.filter(function(p){return typeof p.text==="string";}).map(function(p){return p.text;}).join("\n");
    },
    maskMany:maskMany, restore:restore, warn:warn, scan:scan,
    protectRequest:trackedProtect, qwenMask:qwenMask, restoreResponse:restoreResponse,
    lawyers:lawyers, fold:fold,
    maskele:function (text, saved) {
      var r = maskMany([text], window.UYAP_V129.maskele, saved || []);
      return {maskeli:r.texts[0], harita:r.harita};
    }
  };

  // v1.31.0: Masaüstü ve mobil için ortak görünüm düzenlemeleri.
  (function () {
    var css = "\nbody > header{display:flex!important;flex-wrap:wrap!important;align-items:center!important;gap:8px 12px!important;height:auto!important;min-height:0!important;box-sizing:border-box!important}\nbody > header > .baslikBlok{flex:1 1 auto!important;min-width:0!important;max-width:100%!important;margin-right:auto!important;position:relative!important}\nbody > header > .baslikBlok h1,body > header > .baslikBlok .altBaslik{white-space:normal!important;overflow-wrap:anywhere!important;max-width:100%!important}\nbody > header > .baslikBlok h1{flex-wrap:wrap!important}\nbody > header > .bosluk{display:none!important}\nbody > header > #faizRozet,body > header > button,body > header > #v125TaslakCubuk{flex:0 0 auto!important;max-width:100%!important;position:relative!important;margin:0!important}\n#v125TaslakCubuk{display:flex!important;flex-wrap:wrap!important;align-items:center!important;gap:6px!important}\nbody > header > .baslik-sag{flex:0 1 auto;margin-left:auto}\nbody > header > div:first-child{min-width:0;max-width:100%}\n#v129MaskeNotu{display:inline-block;box-sizing:border-box;flex:0 1 auto;min-width:0;max-width:100%!important;font-size:11.5px!important;font-weight:400!important;line-height:1.3!important;padding:2px 7px!important;white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important;border-radius:6px!important;background:#eaf4ef!important;color:#3f6b57!important;border:1px solid #b8d2c5!important}\n#v129YzBanner,#v129YzToggleBtn{font-size:11.5px!important;font-weight:400!important;line-height:1.3!important}\n#v129YzToggleBtn{background:#eaf1f7!important;color:#416783!important;border:1px solid #bfd0de!important;padding:3px 8px!important}\n#v129YzBanner{background:#eaf1f7!important;color:#416783!important;border:1px solid #bfd0de!important;padding:3px 8px!important;white-space:nowrap!important;overflow:hidden!important;text-overflow:ellipsis!important;box-sizing:border-box!important}\n#v129YzBar > div:first-child > span{font-size:11.5px!important;font-weight:400!important;color:#516b7d!important}\n#sorumlulukReddi,#kvkkBilgi{box-sizing:border-box!important;color:#c62828!important;border:2px solid #c62828!important;background:#fff8f8!important;box-shadow:none!important;font-size:13.5px!important;font-weight:400!important;line-height:1.5!important}\n#sorumlulukReddi *,#kvkkBilgi *{color:#c62828!important;font-weight:400!important;font-size:inherit!important;line-height:1.5!important}\n#sorumlulukReddi > strong.v131Baslik,#kvkkBilgi > strong.v131Baslik{font-weight:700!important}\n@media (max-width:640px){\n body > header > #v129MaskeNotu{display:block;width:100%!important;order:20;margin:0!important}\n body > header > #faizRozet{white-space:normal!important}\n}\n@media (min-width:641px) and (max-width:1500px){\n body > header > .baslikBlok{flex:1 1 100%!important}\n}\n";
    function uygula() {
      if (!document.getElementById("v131Gorunum")) {
        var st = document.createElement("style");
        st.id = "v131Gorunum";
        st.textContent = css;
        (document.head || document.documentElement).appendChild(st);
      }
      [["sorumlulukReddi","UYARI — SORUMLULUK REDDİ:"],["kvkkBilgi","KVKK BİLGİLENDİRMESİ:"]].forEach(function (x) {
        var el = document.getElementById(x[0]);
        if (!el || el.querySelector(".v131Baslik")) return;
        var n = el.firstChild;
        if (n && n.nodeType === 3 && n.nodeValue.indexOf(x[1]) === 0) {
          var rest = n.splitText(x[1].length);
          var b = document.createElement("strong");
          b.className = "v131Baslik";
          el.insertBefore(b, n);
          b.appendChild(n);
        }
      });
      var banner = document.getElementById("v129YzBanner");
      if (banner) banner.title = banner.textContent;
      var ai = document.getElementById("v129YzBar");
      if (ai) {
        var sp = ai.querySelector("div > span");
        if (sp && !sp.title) sp.title = sp.textContent;
      }
    }
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", function () { uygula(); setTimeout(uygula, 150); });
    } else {
      uygula();
      setTimeout(uygula, 150);
    }
  })();

})();
