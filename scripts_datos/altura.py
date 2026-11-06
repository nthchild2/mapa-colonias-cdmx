"""Altura por colonia con la clave de rango de niveles del catastro. Uso: altura.py fuentes (desde la carpeta del mapa)"""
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
la, lo, cl, cons = [], [], [], []
cuenta = collections.Counter(); m2 = collections.defaultdict(list)
for fn in sorted(glob.glob(SP + "/raw/catastro/*.csv")):
    for r in csv.DictReader(open(fn, encoding="utf-8", errors="replace", newline="")):
        if r["uso_construccion"].strip() not in ("Habitacional", "Habitacional y comercial"):
            continue
        k = r["clave_rango_nivel"].strip().upper()
        cuenta[k] += 1
        try:
            y, x, c = float(r["latitud"]), float(r["longitud"]), float(r["superficie_construccion"] or 0)
        except ValueError:
            continue
        if c > 0 and 19 < y < 19.7:
            la.append(y); lo.append(x); cl.append(k); cons.append(c)
print("claves", cuenta.most_common(20))
q, t = STRtree(geo).query(points(np.array(lo), np.array(la)), predicate="intersects")
asg = np.full(len(cl), -1); asg[q[::-1]] = t[::-1]
por = [collections.Counter() for _ in ids]
for i, j in enumerate(asg.tolist()):
    if j >= 0:
        por[j][cl[i]] += 1
pos = {c: i for i, c in enumerate(ids)}
for q_ in ["Santa Fe Centro Ciudad", "Nonoalco Tlatelolco", "Polanco Iii Seccion", "Roma Norte", "Condesa", "Narvarte Oriente", "Del Valle Centro", "Centro", "Pedregal De Santa Ursula", "Barrio Centro", "Lomas De Santa Fe", "Bosque De Las Lomas", "Juarez", "Cuauhtemoc", "Agricola Oriental"]:
    for c in ids:
        if nom[c] == q_:
            tt = sum(por[pos[c]].values())
            print(f"  {q_:26}", tt, {k: round(v / tt * 100) for k, v in por[pos[c]].most_common(8)})
json.dump({"ids": ids, "por": [dict(x) for x in por]}, open(SP + "/altura_crudo.json", "w"))
