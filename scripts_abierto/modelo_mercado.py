"""Modelo público de renta con datos abiertos. No lee cifras privadas. Uso: modelo_mercado.py fuentes (desde la carpeta del mapa)
Señal: Inside Airbnb CDMX 2026-09-23. Vivienda entera, 1-2 recámaras, con precio, >=1 reseña en 12 meses, sin 1% extremos; ajuste por recámaras.
Previa: ridge (lam=1, peso min(n,20)) con log suelo, log ingreso14, log dist. Reforma, log dist. metro, com_ha, rezago y media de colonias vecinas (gauss 1 km).
Colonia: previa + n/(n+5)*(observado-previa). Elasticidad renta/noche = 1.
Salida: índice relativo por noche de cada colonia. La escala en pesos se fija en modelo_renta.py."""
import csv, gzip, json, re, sys
import numpy as np
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
SP = sys.argv[1]; csv.field_size_limit(10**8)
ESCALA = json.load(open("data/abierto/enigh_alcaldias.json", encoding="utf-8"))["ciudad"]
F = {r["cve_col"]: r for r in csv.DictReader(open("data/abierto/features.csv", encoding="utf-8"))}
G = json.load(open("data/colonias.geojson", encoding="utf-8"))["features"]
geos = [shape(f["geometry"]).buffer(0) for f in G]; cves = [f["properties"]["cve_col"] for f in G]; T = STRtree(geos)
num = lambda s: float(re.sub(r"[^0-9.]", "", s)) if s and s.strip() else None
L = []
for r in csv.DictReader(gzip.open(SP + "/raw/insideairbnb/listings.csv.gz", "rt", encoding="utf-8")):
    p, b = num(r["price"]), num(r["bedrooms"])
    if r["room_type"] != "Entire home/apt" or not p or b not in (1, 2) or int(r["number_of_reviews_ltm"] or 0) < 1:
        continue
    L.append((float(r["latitude"]), float(r["longitude"]), p, b))
print("anuncios útiles", len(L))
A = np.array(L); lo, hi = np.percentile(A[:, 2], [1, 99]); A = A[(A[:, 2] >= lo) & (A[:, 2] <= hi)]
lp = np.log(A[:, 2]); ef = lp[A[:, 3] == 2].mean() - lp[A[:, 3] == 1].mean(); adj = lp - ef * (A[:, 3] - 1)
print("efecto 2 recámaras vs 1:", round(float(np.exp(ef)), 2))
por = {}
for (la, lo_, *_), v in zip(A, adj):
    pt = Point(lo_, la)
    for i in T.query(pt):
        if geos[i].contains(pt):
            por.setdefault(cves[i], []).append(v); break
print("colonias con anuncios", len(por), "con >=5", sum(len(v) >= 5 for v in por.values()))
todas = [c for c in F if int(F[c]["predios"]) >= 5]
obs = np.array([np.median(por[c]) if c in por else np.nan for c in todas]); n = np.array([len(por.get(c, [])) for c in todas], float)
xy = np.array([[float(F[c]["x"]), float(F[c]["y"])] for c in todas])
esc = np.array([np.cos(np.radians(19.4)) * 111.3, 110.8]) if abs(xy[:, 0]).max() < 180 else np.array([.001, .001])
K = xy * esc; g = np.nanmedian(obs); lag = np.zeros(len(todas))
for i in range(len(todas)):
    w = n * np.exp(-((K - K[i]) ** 2).sum(1) / 2); w[i] = 0
    lag[i] = (np.nansum(w * np.nan_to_num(obs)) + .5 * g) / (w.sum() + .5)
def z(k, log=False):
    v = np.array([float(F[c][k]) if F[c][k] != "" else np.nan for c in todas])
    if log: v = np.log1p(v)
    v = np.where(np.isnan(v), np.nanmedian(v), v); return (v - v.mean()) / (v.std() + 1e-9)
X = np.c_[np.ones(len(todas)), z("suelo", 1), z("ingreso14", 1), z("d_reforma", 1), z("d_metro", 1), z("com_ha", 1), z("rezago"), (lag - lag.mean()) / lag.std()]
m = n > 0; W = np.minimum(n[m], 20); Xm = X[m]
R = np.eye(X.shape[1]); R[0, 0] = 0
beta = np.linalg.solve((Xm.T * W) @ Xm + R, (Xm.T * W) @ obs[m])
prev = X @ beta; print("coef", dict(zip("cte suelo ingreso d_reforma d_metro comercio rezago vecinos".split(), beta.round(3))))
res = obs[m] - prev[m]; s2 = float(np.average(res ** 2 - .25 / n[m], weights=W)); s2 = max(s2, .005); print("sd residual colonia", round(s2 ** .5, 3))
post = prev.copy(); post[m] += n[m] / (n[m] + 5) * res
sd = np.sqrt(s2 * 5 / (n + 5))
json.dump({c: {"x": round(float(post[i]), 5), "n": int(n[i]), "sd": round(float(sd[i]), 4)} for i, c in enumerate(todas)}, open("data/abierto/indice_noche.json", "w"), separators=(",", ":"))
print("índice escrito", len(todas), "sd residual", round(s2 ** .5, 3))
