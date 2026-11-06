"""Índice de concurrencia en magnitudes reales, no en rangos. Uso: reescala.py fuentes (desde la carpeta del mapa)"""
import csv, json, sys
import numpy as np
from pyproj import Transformer
SP = sys.argv[1]
F = list(csv.DictReader(open(SP + "/features.csv", encoding="utf-8")))
A = json.load(open("data/amenidades.json", encoding="utf-8"))
a_utm = Transformer.from_crs(4326, 32614, always_xy=True)
est = {}
for a in A["puntos"]["transporte"]:
    if a[3] == "Metro" and len(a) > 5 and a[5]:
        est.setdefault(a[2], (a_utm.transform(a[0], a[1]), a[5]))
xy = np.array([v[0] for v in est.values()]); rid = np.array([v[1] for v in est.values()], float)
num = lambda v: float(v) if v else 0.0
act = np.array([num(r["com_ha"]) + num(r["serv_ha"]) for r in F]); viv = np.array([num(r["den_viv20"]) for r in F])
met, m1k = [], []
for r in F:
    d = np.hypot(*(xy - [float(r["x"]) * 1000, float(r["y"]) * 1000]).T)
    met.append(float((rid * np.exp(-d / 700)).sum())); m1k.append(float(rid[d <= 1000].sum()))
met, m1k = np.array(met), np.array(m1k)
def esc(v):
    t = np.log1p(v); return np.clip(t / np.percentile(t, 99.5), 0, 1)
c = 0.5 * esc(act) + 0.35 * esc(met) + 0.15 * esc(viv)
lo, hi = np.percentile(c, 3), np.percentile(c, 99.7)
n = np.clip((c - lo) / (hi - lo), 0, 1)
h = n ** 3.2   # separa la parte alta
rank = np.argsort(np.argsort(c)) / (len(c) - 1) * 100
geo = {f["properties"]["cve_col"]: f["properties"]["colonia"] for f in json.load(open("data/colonias.geojson"))["features"]}
sal = {r["cve_col"]: {"p": int(round(rank[i])), "h": round(float(h[i]), 3), "a": round(float(act[i]), 1), "v": int(round(viv[i])), "m": int(round(m1k[i], -2))} for i, r in enumerate(F)}
json.dump(sal, open("data/concurrida.json", "w"), separators=(",", ":"))
print("deciles h", np.round(np.percentile(h, range(0, 101, 10)), 3))
print("deciles comercio/ha", np.round(np.percentile(act, [10, 50, 90, 99, 100]), 1))
o = sorted(sal, key=lambda k: -sal[k]["h"])
print("top", [(geo[k], sal[k]["h"], sal[k]["a"]) for k in o[:16]])
for q in ["Roma Norte", "Roma Sur", "Condesa", "Juarez", "Narvarte Oriente", "Del Valle Centro", "Polanco Iii Seccion", "Santa Maria La Ribera", "Agricola Oriental", "Pedregal De Santa Ursula", "Santa Fe Centro Ciudad", "Bosque De Las Lomas", "Lindavista Sur", "Coapa"]:
    print("  ", q, [sal[k] for k in sal if geo[k] == q])
