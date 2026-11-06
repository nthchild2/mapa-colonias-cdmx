"""Tasa de delitos por colonia con carpetas FGJ. Uso: seguridad.py fuentes (desde la carpeta del mapa)"""
import collections, csv, json, sys, unicodedata as u
import numpy as np
from shapely import STRtree, points
from shapely.geometry import shape

SP = sys.argv[1]
fix = lambda g: g if g.is_valid else g.buffer(0)
fs = json.load(open(SP + "/raw/cat1.json"))["features"]
ids = [f["properties"]["cve_col"] for f in fs]
geo = [fix(shape(f["geometry"])) for f in fs]
INFO = json.load(open("data/info.json", encoding="utf-8"))
nom = {f["properties"]["cve_col"]: f["properties"]["colonia"] for f in fs}
alc = {f["properties"]["cve_col"]: f["properties"]["alc"] for f in fs}
n = lambda s: u.normalize("NFD", s).encode("ascii", "ignore").decode().upper()
MESES = 19  # ene 2023 a jul 2024
la, lo, gr = [], [], []
tot = collections.Counter(); fechas = collections.Counter()
for y in ("2023", "2024"):
    for r in csv.DictReader(open(f"{SP}/raw/fgj/carpetasFGJ_{y}.csv", encoding="utf-8", errors="replace")):
        fi = r["fecha_inicio"][:7]
        if not ("2023-01" <= fi <= "2024-07"):
            continue
        fechas[fi[:4]] += 1
        cat, de = n(r["categoria_delito"]), n(r["delito"])
        if cat == "HECHO NO DELICTIVO":
            continue
        try:
            a, b = float(r["latitud"]), float(r["longitud"])
        except ValueError:
            tot["sin_coord"] += 1; continue
        k = set()
        if cat != "DELITO DE BAJO IMPACTO":
            k.add("alto")
        if cat.startswith("HOMICIDIO") or "ARMA DE FUEGO" in cat:
            k.add("hom")
        if "TRANSEUNTE" in cat or "TRANSEUNTE" in de:
            k.add("tra")
        if "ROBO DE VEHICULO" in cat or de.startswith("ROBO DE VEHICULO"):
            k.add("veh")
        if "CASA HABITACION" in de:
            k.add("cas")
        if "VIOLENCIA FAMILIAR" in de:
            k.add("fam")
        k.add("total")
        la.append(a); lo.append(b); gr.append(k)
print("registros", fechas, tot, "con coord", len(la))
q, t = STRtree(geo).query(points(np.array(lo), np.array(la)), predicate="intersects")
asig = {}
for i, j in zip(q.tolist(), t.tolist()):
    asig.setdefault(i, j)
print("ubicados", len(asig), "de", len(la))
C = {c: collections.Counter() for c in ids}
for i, j in asig.items():
    C[ids[j]].update(gr[i])
anual = 12 / MESES
viv = {c: INFO[c].get("v", 0) for c in ids}
base = [c for c in ids if viv[c] >= 100]
V = sum(viv[c] for c in base)
tasa_ciudad = {k: sum(C[c][k] for c in base) * anual / V * 1000 for k in ("alto", "tra", "veh", "cas", "hom", "total")}
print("tasa ciudad por 1000 viviendas", {k: round(v, 1) for k, v in tasa_ciudad.items()})
K = 300  # viviendas de suavizado para colonias chicas
def tasa(c, k):
    return (C[c][k] * anual + K * tasa_ciudad[k] / 1000) / (viv[c] + K) * 1000
alto = {c: tasa(c, "alto") for c in base}
orden = sorted(alto, key=alto.get)
pct = {c: i / (len(orden) - 1) for i, c in enumerate(orden)}
sal = {}
for c in base:
    sal[c] = {"r": round(alto[c], 1), "p": int(round(pct[c] * 100)), "a": round(C[c]["alto"] * anual, 1), "h": round(C[c]["hom"] * anual, 1), "t": round(C[c]["tra"] * anual, 1), "v": round(C[c]["veh"] * anual, 1), "c": round(C[c]["cas"] * anual, 1), "x": round(tasa(c, "total"))}
json.dump(sal, open("data/seguridad.json", "w", encoding="utf-8"), separators=(",", ":"))
print("colonias con índice", len(sal), "sin calcular (pocas viviendas)", len(ids) - len(sal))
print("percentiles tasa", np.round(np.percentile(list(alto.values()), [0, 20, 40, 60, 80, 100]), 1))
por = collections.defaultdict(lambda: [0.0, 0])
for c in base:
    por[alc[c]][0] += C[c]["alto"] * anual; por[alc[c]][1] += viv[c]
for a, (x, v) in sorted(por.items(), key=lambda t: -t[1][0] / t[1][1]):
    print(f"  {a:24} alto impacto/año {x:7.0f} viviendas {v:8d} tasa {x/v*1000:5.1f}  mediana pct {int(np.median([pct[c]*100 for c in base if alc[c]==a]))}")
for titulo, l in (("mas altas", orden[-12:][::-1]), ("mas bajas", orden[:6])):
    print(titulo, [(nom[c], alc[c][:10], sal[c]["r"], viv[c]) for c in l])
for q_ in ["Narvarte Oriente", "Del Valle Centro", "Roma Norte", "Roma Sur", "Polanco Iii Seccion", "Condesa", "Tepito", "Morelos", "Centro", "Guerrero", "Doctores", "Coyoacan", "Lindavista Sur", "Agricola Oriental", "Portales Norte", "Alamos"]:
    for c in sal:
        if nom[c] == q_:
            print("  ", q_, alc[c][:10], sal[c], "viv", viv[c])
