"""Índice de delitos con varias medidas. Uso: seguridad2.py fuentes (desde la carpeta del mapa)"""
import json, sys
SP = sys.argv[1]
C = json.load(open(SP + "/delitos_conteos.json")); S = json.load(open("data/seguridad.json")); I = json.load(open("data/info.json", encoding="utf-8"))
geo = json.load(open("data/colonias.geojson", encoding="utf-8"))["features"]
nom = {f["properties"]["cve_col"]: f["properties"]["colonia"] for f in geo}; alc = {f["properties"]["cve_col"]: f["properties"]["alc"] for f in geo}
AN = 12 / 19
base = list(S)
ha = {c: I[c]["ha"] for c in base}; viv = {c: I[c].get("v", 0) for c in base}
TA, TH, HA, V = [sum(C[c].get(k, 0) for c in base) for k in ("alto", "hom")] + [sum(ha.values()), sum(viv.values())]
def pct(d):
    k = sorted(base, key=lambda c: d[c]); return {c: i / (len(k) - 1) * 100 for i, c in enumerate(k)}
# Suavizado para que las colonias chicas no salten por pocos casos
pv = pct({c: (C[c].get("alto", 0) + 300 * TA / V) / (viv[c] + 300) for c in base})
ph = pct({c: (C[c].get("alto", 0) + 5 * TA / HA) / (ha[c] + 5) for c in base})
gv = pct({c: (C[c].get("hom", 0) + 300 * TH / V) / (viv[c] + 300) for c in base})
gh = pct({c: (C[c].get("hom", 0) + 5 * TH / HA) / (ha[c] + 5) for c in base})
gt = pct({c: C[c].get("hom", 0) for c in base})
sc = {c: 0.5 * max(pv[c], ph[c]) + 0.5 * max(gv[c], gh[c]) for c in base}
p = pct(sc)
ant = {c: S[c]["p"] for c in base}
for c in base:
    S[c].update(p=int(round(p[c])), pv=int(round(pv[c])), ph=int(round(ph[c])), pg=int(round(max(gv[c], gh[c]))), gt=int(round(gt[c])), dh=round(C[c].get("alto", 0) * AN / max(ha[c], .1), 2))
json.dump(S, open("data/seguridad.json", "w"), separators=(",", ":"))
for q in ["Pedregal De Santo Domingo", "Morelos", "Centro", "Roma Norte", "Roma Sur", "Condesa", "Hipodromo", "Narvarte Oriente", "Del Valle Centro", "Polanco Iii Seccion", "Nonoalco Tlatelolco", "Peralvillo", "Guerrero", "Lomas De Chapultepec Iii Seccion", "Lindavista Sur", "Agricola Oriental", "Doctores"]:
    for c in base:
        if nom[c] == q:
            print(f"  {q[:30]:30} {alc[c][:11]:11} antes {ant[c]:3d} ahora {S[c]['p']:3d} | por vivienda {S[c]['pv']:3d} por ha {S[c]['ph']:3d} violencia grave {S[c]['pg']:3d} total arma/homicidio {S[c]['gt']:3d}")
o = sorted(base, key=lambda c: -p[c])
print("mas altas", [nom[c] for c in o[:18]]); print("mas bajas", [nom[c] for c in o[-12:]])
