/* v1.18.0 / Mobil PWA v18: PTT UETS Adresi — fiziksel adres ile UETS ayrı tutulur,
   XML ve önizlemelerde "PTT UETS Adresi: XXXXX-XXXXX-XXXXX" biçiminde birleştirilir. */
(function (root) {
  "use strict";
  var KOD = /(\d{5})\s*-\s*(\d{5})\s*-\s*(\d{5})/;
  var PARCA = /[\s,;·\/\-]*\[?\s*(?:(?:PTT\s*)?(?:UETS|KEP\s*\/\s*UETS)(?:\s*Adres[i]?)?\s*[:\-]?\s*)?\[?\s*\d{5}\s*-\s*\d{5}\s*-\s*\d{5}\s*\]?(\s*UETS\b)?/gi;
  function kodBul() {
    for (var i = 0; i < arguments.length; i++) {
      var m = KOD.exec(String(arguments[i] == null ? "" : arguments[i]));
      if (m) return m[1] + "-" + m[2] + "-" + m[3];
    }
    return "";
  }
  function ayir(adres, uets) {
    var a = String(adres == null ? "" : adres);
    var kod = kodBul(uets);
    if (KOD.test(a)) {
      if (!kod) kod = kodBul(a);
      a = a.replace(PARCA, " ");
      a = a.replace(/\s{2,}/g, " ").replace(/^[\s,;·\/\-]+|[\s,;·\/\-]+$/g, "");
    }
    return { adres: a.trim(), uets: kod };
  }
  function birlestir(adres, uets) {
    var p = ayir(adres, uets);
    if (p.adres && p.uets) return p.adres + " · PTT UETS Adresi: " + p.uets;
    if (p.uets) return "PTT UETS Adresi: " + p.uets;
    return p.adres;
  }
  function vekilBirlestir(v) { v = v || {}; return birlestir(v.adres, v.uets); }
  root.UYAP_UETS = { kodBul: kodBul, ayir: ayir, birlestir: birlestir, vekilBirlestir: vekilBirlestir };
})(typeof window !== "undefined" ? window : globalThis);
