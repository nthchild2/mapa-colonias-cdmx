"""Renta típica de anuncio por colonia, con datos abiertos y sin cifras privadas. Uso: modelo_renta.py fuentes (desde la carpeta del mapa)
FÓRMULA FIJADA ANTES DE COMPARAR:
 Pendiente dentro de la alcaldía: precio mensual real de Airbnb (is_monthly_priced, 1-2 recámaras, 28-400 noches) contra índice por noche, regresión robusta con efecto fijo de alcaldía y de recámaras.
 Nivel: promedio oficial de departamentos por alcaldía (Secretaría de Vivienda CDMX, nov 2025) como media de colonias ponderada por viviendas.
 Alcaldías sin cifra: recta log(oficial) ~ índice medio ajustada con las 7 oficiales, y acotada a [9,924, 19,588], porque el informe las sitúa entre las más baratas y las 5 más caras.
 Rango: ±30% combinado con incertidumbre de colonia, de pendiente y de ancla (10% con cifra oficial, 25% sin ella)."""
import json, sys
import numpy as np
from shapely.geometry import shape, Point
from shapely.strtree import STRtree
SP = sys.argv[1]
OF = json.load(open("data/abierto/anclas_oficiales.json", encoding="utf-8"))
I = json.load(open("data/abierto/indice_noche.json"))
G = json.load(open("data/colonias.geojson", encoding="utf-8"))["features"]
import csv
F = {r["cve_col"]: r for r in csv.DictReader(open("data/abierto/features.csv", encoding="utf-8"))}
geos = [shape(f["geometry"]).buffer(0) for f in G]; cv = [f["properties"]["cve_col"] for f in G]; T = STRtree(geos)
def col(la, lo):
    p = Point(lo, la)
    for i in T.query(p):
        if geos[i].contains(p): return cv[i]
Q = json.load(open(SP + "/airbnb_cotizaciones.json")); X = []
for q in Q:
    if q["mon"] is True and q["rec"] in (1, 2) and 28 <= q["n"] <= 400:
        c = col(q["la"], q["lo"])
        if c in I: X.append((I[c]["x"], np.log(q["mes"]), float(q["rec"] == 2), F[c]["alc"]))
x = np.array([a[0] for a in X]); y = np.array([a[1] for a in X]); r = np.array([a[2] for a in X]); al = np.array([a[3] for a in X])
def huber(A, y, k=1.345):
    b = np.linalg.lstsq(A, y, rcond=None)[0]
    for _ in range(50):
        e = y - A @ b; s = np.median(np.abs(e - np.median(e))) / .6745 + 1e-9; w = np.minimum(1, k * s / (np.abs(e) + 1e-9))
        b = np.linalg.solve((A.T * w) @ A + 1e-9 * np.eye(A.shape[1]), (A.T * w) @ y)
    return b
na = sorted(set(al)); D = np.array([[v == a for a in na] for v in al], float)
A = np.c_[x, r, D]; bw = huber(A, y); beta = float(bw[0])
rng = np.random.default_rng(0); bs = []
for _ in range(1000):
    i = rng.integers(0, len(x), len(x)); bs.append(huber(A[i], y[i])[0])
sdb = float(np.std(bs)); print(f"anuncios mensuales {len(x)} | pendiente dentro de alcaldía {beta:.2f} (sd {sdb:.2f}, 10-90% {np.percentile(bs,10):.2f}-{np.percentile(bs,90):.2f})")
print("pendiente sin efecto de alcaldía", round(float(huber(np.c_[x, r, np.ones(len(x))], y)[0]), 2))
todas = list(I); xc = np.array([I[c]["x"] for c in todas]); alc = np.array([F[c]["alc"] for c in todas]); viv = np.array([float(F[c]["den_viv20"] or 0) * float(F[c]["area_ha"]) for c in todas]) + 1
aa = sorted(set(alc)); mx = {a: float(np.log(np.average(np.exp(beta * xc[alc == a]), weights=viv[alc == a]))) for a in aa}
of = OF["alcaldias"]; ox = np.array([mx[a] for a in of]); oy = np.log(list(of.values()))
b1, a1 = np.polyfit(ox, oy, 1); print(f"recta entre alcaldías oficiales: pendiente {b1:.2f}, correlación {np.corrcoef(ox, oy)[0,1]:.2f}")
nivel = {}
for a in aa:
    nivel[a] = of[a] if a in of else float(np.clip(np.exp(a1 + b1 * mx[a]), 9924, 19588))
    print(f"  {a:26} {'oficial' if a in of else 'modelo ':8} {nivel[a]:8.0f}  recta {np.exp(a1 + b1 * mx[a]):8.0f}")
e = np.zeros(len(todas)); wid = np.zeros(len(todas))
for a in aa:
    m = alc == a; d = beta * xc[m]; d0 = np.log(np.average(np.exp(d), weights=viv[m])); e[m] = np.log(nivel[a]) + d - d0
    xm = np.average(xc[m], weights=viv[m])
    wid[m] = np.sqrt(np.log(1.3) ** 2 + (beta * np.array([I[c]["sd"] for c, k in zip(todas, m) if k])) ** 2 + (sdb * (xc[m] - xm)) ** 2 + (.10 if a in of else .25) ** 2)
media = float(np.average(np.exp(e), weights=viv)); print(f"media ciudad resultante {media:.0f} (oficial {OF['ciudad']})")
red = lambda v: int(round(v / 100.0) * 100)
est = {c: {"e": red(np.exp(e[i])), "lo": red(np.exp(e[i] - wid[i])), "hi": red(np.exp(e[i] + wid[i])), "n": I[c]["n"], "c": "media" if I[c]["n"] >= 5 else "baja", "of": int(alc[i] in of)} for i, c in enumerate(todas)}
json.dump(est, open("data/abierto/estimaciones_publicas.json", "w"), separators=(",", ":"))
json.dump({a: {"precio": red(nivel[a]) if a not in of else of[a], "of": a in of} for a in aa}, open("data/abierto/alcaldias_publicas.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("percentiles 5,25,50,75,95", np.percentile(np.exp(e), [5, 25, 50, 75, 95]).astype(int), "max", int(np.exp(e).max()), "ancho hi/lo mediana", round(float(np.median(np.exp(2 * wid))), 2))
nom = {f["properties"]["cve_col"]: f["properties"]["colonia"] for f in G}
for q in ["Polanco Iii Seccion", "Roma Norte", "Condesa", "Hipodromo", "Del Valle Centro", "Narvarte Oriente", "Lindavista Sur", "Agricola Oriental", "Pedregal De Santo Domingo", "Barrio Centro", "Santa Fe"]:
    for c, n_ in nom.items():
        if n_ == q and c in est: print("   ", n_, est[c])
