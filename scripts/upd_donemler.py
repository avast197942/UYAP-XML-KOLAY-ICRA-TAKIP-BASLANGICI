# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
from datetime import datetime
K = Path("/workspace/uyap-github-release")
sys.path.insert(0, str(K))
import uyap_donemsel_faiz as DF

def donemler(veri):
    sat = [(s["tarih"], s["reeskont"], s["avans"]) for s in veri.get("faiz", {}).get("satirlar", [])]
    veri.setdefault("faiz", {})["yasal_donemler"] = [{"baslangic": DF.tarih_tr(t).replace("/", "."), "oran": o} for t, o in DF.yasal_donem_tablosu(sat)]
    veri["faiz"]["avans_donemler"] = [{"baslangic": DF.tarih_tr(t).replace("/", "."), "oran": o} for t, o in DF.ticari_donem_tablosu(sat)]
    mt = veri.get("mevduat_faizi_mt04", {}).get("oranlar", {})
    veri.setdefault("mevduat_faizi_mt04", {})["mevduat_donemler"] = [{"ay": a, "oran": mt[a]} for a in sorted(mt)]
    return veri

if __name__ == "__main__":
    p = K/"docs"/"tcmb_guncel.json"
    v = donemler(json.loads(p.read_text(encoding="utf-8")))
    p.write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("yasal", len(v["faiz"]["yasal_donemler"]), "avans", len(v["faiz"]["avans_donemler"]), "mevduat", len(v["mevduat_faizi_mt04"]["mevduat_donemler"]))
