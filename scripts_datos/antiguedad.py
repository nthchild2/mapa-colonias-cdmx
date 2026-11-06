"""Antigüedad de construcción por colonia desde catastro. Uso: antiguedad.py fuentes (desde la carpeta del mapa)"""
import collections, csv, glob, json, sys
import numpy as np
from shapely import STRtree, points
from shapely.geometry import shape

SP = sys.argv[1]
fix = lambda g: g if g.is_valid else g.buffer(0)
fs = json.load(open(SP + "/raw/cat1.json"))["features"]
ids = [f["properties"]["cve_col"] for f in fs]
nom = {f["properties"]["cve_col"]: f["properties"]["colonia"] for f in fs}
geo = [fix(shape(f["geometry"])) for f in fs]
la, lo, an = [], [], []
crudo = collections.Counter(); filas = sin_cons = 0
for fn in sorted(glob.glob(SP + "/raw/catastro/*.csv")):
    for r in csv.DictReader(open(fn, encoding="utf-8", errors="replace", newline="")):
        if r["uso_construccion"].strip() not in ("Habitacional", "Habitacional y comercial"):
            continue
        filas += 1
        try:
            c = float(r["superficie_construccion"] or 0)
            a = int(float(r["anio_construccion"]))
            y, x = float(r["latitud"]), float(r["longitud"])
        except ValueError:
            crudo["invalido"] += 1; continue
        if c <= 0:
            sin_cons += 1; continue
        crudo[a] += 1
        if 1800 <= a <= 2026 and 19 < y < 19.7:
            la.append(y); lo.append(x); an.append(a)
an = np.array(an)
print("filas", filas, "sin construccion", sin_cons, "invalido", crudo["invalido"], "años validos", len(an))
print("fuera de rango", sum(v for k, v in crudo.items() if k != "invalido" and not 1800 <= k <= 2026), "cero", crudo.get(0, 0))
print("años mas repetidos", crudo.most_common(14))
print("percentiles", np.percentile(an, [1, 5, 10, 25, 50, 75, 90, 95, 99]))
d = collections.Counter((an // 10 * 10).tolist()); print("decadas", sorted(d.items()))
q, t = STRtree(geo).query(points(np.array(lo), np.array(la)), predicate="intersects")
asg = np.full(len(an), -1); asg[q[::-1]] = t[::-1]
sal = {}
for i, c in enumerate(ids):
    v = an[asg == i]
    if v.size >= 30:
        sal[c] = {"m": int(np.median(v)), "q1": int(np.percentile(v, 25)), "q3": int(np.percentile(v, 75)), "a85": int(round(np.mean(v < 1985) * 100)), "d10": int(round(np.mean(v >= 2010) * 100)), "n": int(v.size)}
json.dump(sal, open("data/antiguedad.json", "w", encoding="utf-8"), separators=(",", ":"))
m = np.array([x["m"] for x in sal.values()])
print("colonias", len(sal), "de", len(ids), "medianas pct", np.percentile(m, [0, 10, 20, 40, 60, 80, 90, 100]))
print("bandas <1960,60-75,75-90,90-05,>=05", [int(((m >= a) & (m < b)).sum()) for a, b in [(0, 1960), (1960, 1975), (1975, 1990), (1990, 2005), (2005, 3000)]])
for q_ in ["Santa Maria La Ribera", "Roma Norte", "Roma Sur", "Condesa", "Hipodromo", "Juarez", "Centro", "Guerrero", "San Rafael", "Narvarte Oriente", "Del Valle Centro", "Polanco Iii Seccion", "Lomas De Chapultepec Iii Seccion", "Santa Fe Centro Ciudad", "Nonoalco Tlatelolco", "Ciudad Satelite", "Pedregal De Santa Ursula", "Jardines Del Pedregal", "Bosque De Las Lomas"]:
    for c in sal:
        if nom[c] == q_:
            print("  ", q_, sal[c])
o = sorted(sal, key=lambda c: sal[c]["m"])
print("mas viejas", [(nom[c], sal[c]["m"], sal[c]["n"]) for c in o[:8]]); print("mas nuevas", [(nom[c], sal[c]["m"], sal[c]["n"]) for c in o[-8:]])
