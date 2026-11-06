"""Perfiles de la versión pública, con la renta abierta y topes por percentil. Uso: perfiles_publico.py (desde la carpeta del mapa)
excluir_perfiles.json lista colonias que no entran en perfiles favorables."""
import json
import numpy as np
L = lambda n: json.load(open(f"data/{n}.json", encoding="utf-8"))
E = L("abierto/estimaciones_publicas"); S, C, N, I, M, LOCAL = L("seguridad"), L("concurrida"), L("antiguedad"), L("info"), L("amenidades"), L("abierto/excluir_perfiles")
geo = L("colonias") if False else json.load(open("data/colonias.geojson", encoding="utf-8"))["features"]
P = M["puntos"]; parq = []
for f in M["parques"]["features"]:
    r = f["geometry"]["coordinates"][0] if f["geometry"]["type"] == "Polygon" else f["geometry"]["coordinates"][0][0]
    parq.append((sum(q[0] for q in r) / len(r), sum(q[1] for q in r) / len(r), f["properties"]["ha"]))
parq = np.array(parq); tur = np.array([[a[0], a[1]] for a in P["turismo"]])
T = []
for f in geo:
    p = f["properties"]; c = p["cve_col"]
    if c not in E or c not in S or c not in C or I[c].get("v", 0) < 1000:
        continue
    x, y = p["lx"], p["ly"]; d = np.hypot((parq[:, 0] - x) * 104.5, (parq[:, 1] - y) * 110.7)
    T.append(dict(c=c, r=E[c]["e"], del_=S[c]["p"], gt=S[c]["gt"], local=c in LOCAL, con=C[c]["p"], metro=I[c]["m"][1], d10=N.get(c, {}).get("d10"),
                  parqha=float(parq[d <= 1, 2].sum()), tu=int((np.hypot((tur[:, 0] - x) * 104.5, (tur[:, 1] - y) * 110.7) <= 1).sum())))
Q = lambda q: float(np.percentile([t["r"] for t in T], q))
p20, p40, p75, p85 = Q(20), Q(40), Q(75), Q(85)
print("colonias", len(T), "topes", p20, p40, p75, p85)
TOPES = {"equilibradas": (70, 80, 60, 50), "centricas": (75, 92, 60, 55), "cultura": (75, 88, 65, 55), "verdes": (60, 75, 50, 40)}
PERF = {
    "equilibradas": lambda t: t["r"] <= p40 and t["con"] >= 60 and t["metro"] <= 1.2,
    "centricas": lambda t: t["r"] >= p85 and t["con"] >= 60,
    "cultura": lambda t: t["tu"] >= 8 and t["r"] <= p75,
    "verdes": lambda t: t["con"] <= 50 and t["parqha"] >= 15 and t["r"] <= p75,
    "transformacion": lambda t: (t["d10"] or 0) >= 22 and t["metro"] <= 1.2,
    "caras_denuncias": lambda t: t["r"] >= p85 and t["del_"] >= 70,
    "baratas_denuncias": lambda t: t["r"] <= p20 and t["del_"] >= 85,
}
def pasa(t, k):
    q = S[t["c"]]; a, b, c, d = TOPES[k]
    return not t["local"] and t["gt"] < 85 and max(q["pv"], q["ph"]) <= a and q["pr"] <= b and q["pg"] <= c and q["p"] <= d
sal = {k: [t["c"] for t in T if f(t) and (k not in TOPES or pasa(t, k))] for k, f in PERF.items()}
json.dump(sal, open("data/abierto/perfiles_publicos.json", "w"), separators=(",", ":"))
print({k: len(v) for k, v in sal.items()})
