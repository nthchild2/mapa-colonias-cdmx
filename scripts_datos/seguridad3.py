"""Agrega robos a casa, transeúnte y auto al índice. Uso: seguridad3.py fuentes (desde la carpeta del mapa)"""
import collections, csv, json, sys, unicodedata as u
import numpy as np
from shapely import STRtree, points
from shapely.geometry import shape
SP = sys.argv[1]
n = lambda s: u.normalize("NFD", s or "").encode("ascii", "ignore").decode().upper()
fix = lambda g: g if g.is_valid else g.buffer(0)
fs = json.load(open(SP + "/raw/cat1.json"))["features"]
ids = [f["properties"]["cve_col"] for f in fs]; geo = [fix(shape(f["geometry"])) for f in fs]
nom = {f["properties"]["cve_col"]: f["properties"]["colonia"] for f in fs}; alc = {f["properties"]["cve_col"]: f["properties"]["alc"] for f in fs}
def grupo(de, cat):
    if not de.startswith("ROBO") and "ROBO" not in cat:
        return None
    if "PEDALES" in de or "MOTOPATIN" in de:
        return None  # no son robo a auto
    if "CASA HABITACION" in de:
        return "casa"
    if "TRANSEUNTE" in de or "TRANSEUNTE" in cat:
        return "tran"
    if "ACCESORIOS DE AUTO" in de or "INTERIOR DE UN VEHICULO" in de or "OBJETOS DEL INTERIOR" in de:
        return "autop"
    if de.startswith("ROBO DE VEHICULO") or "ROBO DE VEHICULO" in cat or "MOTOCICLETA" in de:
        return "veh"
    return None
tipos = collections.defaultdict(collections.Counter)
la, lo, gr = [], [], []
for y in ("2023", "2024"):
    for r in csv.DictReader(open(f"{SP}/raw/fgj/carpetasFGJ_{y}.csv", encoding="utf-8", errors="replace")):
        if not ("2023-01" <= r["fecha_inicio"][:7] <= "2024-07"):
            continue
        cat, de = n(r["categoria_delito"]), n(r["delito"])
        if cat == "HECHO NO DELICTIVO":
            continue
        g = grupo(de, cat)
        if not g:
            continue
        tipos[g][de] += 1
        try:
            a, b = float(r["latitud"]), float(r["longitud"])
        except ValueError:
            continue
        la.append(a); lo.append(b); gr.append(g)
for g, c in tipos.items():
    print(g, sum(c.values()), [(k[:58], v) for k, v in c.most_common(9)])
q, t = STRtree(geo).query(points(np.array(lo), np.array(la)), predicate="intersects")
asg = {}
for i, j in zip(q.tolist(), t.tolist()):
    asg.setdefault(i, j)
R = {c: collections.Counter() for c in ids}
for i, j in asg.items():
    R[ids[j]][gr[i]] += 1
S = json.load(open("data/seguridad.json")); I = json.load(open("data/info.json", encoding="utf-8"))
AN = 12 / 19
base = list(S)
ha = {c: I[c]["ha"] for c in base}; viv = {c: I[c].get("v", 0) for c in base}
HA, V = sum(ha.values()), sum(viv.values())
def pct(d):
    k = sorted(base, key=lambda c: d[c]); return {c: i / (len(k) - 1) * 100 for i, c in enumerate(k)}
def lente(fn):
    x = {c: fn(R[c]) for c in base}; T = sum(x.values())
    v = pct({c: (x[c] + 300 * T / V) / (viv[c] + 300) for c in base}); h = pct({c: (x[c] + 5 * T / HA) / (ha[c] + 5) for c in base})
    return {c: max(v[c], h[c]) for c in base}
lc, lt, la_ = lente(lambda r: r["casa"]), lente(lambda r: r["tran"]), lente(lambda r: r["veh"] + r["autop"])
ant = {c: S[c]["p"] for c in base}
pr = {c: (lc[c] + lt[c] + la_[c]) / 3 for c in base}
sc = {c: (max(S[c]["pv"], S[c]["ph"]) + S[c]["pg"] + pr[c]) / 3 for c in base}
p = pct(sc)
for c in base:
    S[c].update(p=int(round(p[c])), pr=int(round(pr[c])), pc=int(round(lc[c])), pt=int(round(lt[c])), pa=int(round(la_[c])), t=round(R[c]["tran"] * AN, 1), v=round(R[c]["veh"] * AN, 1), c=round(R[c]["casa"] * AN, 1), au=round(R[c]["autop"] * AN, 1))
json.dump(S, open("data/seguridad.json", "w"), separators=(",", ":"))
for q_ in ["Pedregal De Santo Domingo", "Roma Norte", "Condesa", "Narvarte Oriente", "Del Valle Norte", "Polanco Iii Seccion", "Nonoalco Tlatelolco", "Morelos", "Lindavista Sur", "Estrella", "Independencia", "Emiliano Zapata"]:
    for c in base:
        if nom[c] == q_:
            s = S[c]; print(f"  {q_[:28]:28} {alc[c][:10]:10} antes {ant[c]:3d} ahora {s['p']:3d} robos {s['pr']:3d} (casa {s['pc']} tran {s['pt']} auto {s['pa']}) | casa {s['c']} tran {s['t']} veh {s['v']} autop {s['au']}")
