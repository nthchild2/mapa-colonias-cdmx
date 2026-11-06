"""Altura, zona concurrida y tamaño de amenidades. Uso: indicadores.py fuentes (desde la carpeta del mapa)"""
import collections, csv, json, re, sys, time, unicodedata as u, urllib.parse, urllib.request
import numpy as np
import shapefile
from pyproj import Transformer

SP = sys.argv[1]
norm = lambda s: re.sub(r"[^a-z0-9]+", " ", u.normalize("NFD", s).encode("ascii", "ignore").decode().lower()).strip()
# ---------- Altura
cr = json.load(open(SP + "/altura_crudo.json"))
ORD = ["02", "05", "10", "15", "20", "99"]
BAND = {"02": 0, "05": 1, "10": 2, "15": 3, "20": 3, "99": 3}
alt = {}
for c, por in zip(cr["ids"], cr["por"]):
    v = [(k, por.get(k, 0)) for k in ORD]
    n = sum(x for _, x in v)
    if n < 30:
        continue
    acu, med = 0, None
    for k, x in v:
        acu += x
        if acu >= n / 2:
            med = BAND[k]; break
    p = [0, 0, 0, 0]
    for k, x in v:
        p[BAND[k]] += x
    alt[c] = {"b": med, "p": [int(round(x / n * 100)) for x in p], "n": n}
json.dump(alt, open("data/altura.json", "w"), separators=(",", ":"))
print("altura", len(alt), collections.Counter(a["b"] for a in alt.values()))

def repara(t):
    """Algunas filas traen acentos doblemente codificados."""
    try:
        return t.encode("cp1252").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return t
# ---------- Afluencia del Metro: promedio diario oct 2025 - sep 2026
af = collections.defaultdict(lambda: collections.defaultdict(int))
for r in csv.DictReader(open(SP + "/raw/afluencia.csv", encoding="utf-8", errors="replace")):
    if "2025-10-01" <= r["fecha"] <= "2026-09-30":
        af[norm(repara(r["estacion"]))][r["fecha"]] += int(float(r["afluencia"] or 0))
diario = {k: float(np.mean(list(v.values()))) for k, v in af.items()}
print("muestra nombres", sorted(diario)[:8]); print("estaciones afluencia", len(diario), "top", sorted(diario.items(), key=lambda t: -t[1])[:6])
FE = SP + "/raw/feat/"
a_utm = Transformer.from_crs(4326, 32614, always_xy=True)
r_ = shapefile.Reader(FE + "lineas-y-estaciones-del-metro/STC_Metro_estaciones_utm14n.shp")
est = {}
for s, rec in zip(r_.shapes(), r_.records()):
    if s.points:
        est.setdefault(norm(str(rec["NOMBRE"])), (str(rec["NOMBRE"]), s.points[0][:2]))
ALIAS = {"ferreria": "ferreria arena cdmx", "lazaro cardenas": "lazaro cardenas", "uami": "uam i", "uam i": "uam i", "ciudad universitaria": "universidad", "villa cantera": "aquiles serdan"}
def riders(nm):
    k = norm(nm)
    if k in diario:
        return diario[k]
    k = norm(nm.split("/")[0])
    if k in diario:
        return diario[k]
    c = [x for x in diario if x.startswith(k) or k.startswith(x)]
    return diario[c[0]] if len(c) == 1 else None
falt = [v[0] for k, v in est.items() if riders(v[0]) is None]
print("estaciones sin afluencia", falt)
M = {k: riders(v[0]) for k, v in est.items()}
vals = np.array([x for x in M.values() if x])
cuart = np.percentile(vals, [25, 50, 75, 92])
print("cuartiles pasajeros", cuart.round())
def nivel(x):
    return 1 if x is None or x < cuart[0] else 2 if x < cuart[1] else 3 if x < cuart[2] else 4 if x < cuart[3] else 5

# ---------- Índice de zona concurrida
F = list(csv.DictReader(open(SP + "/features.csv", encoding="utf-8")))
xy = np.array([a_utm.transform(*v[1]) for v in est.values()])
rid = np.array([M[k] or 0 for k in est])
def rango(a):
    a = np.array(a, float); o = np.argsort(np.argsort(a))
    return o / (len(a) - 1) * 100
num = lambda v: float(v) if v else 0.0
act = [num(r["com_ha"]) + num(r["serv_ha"]) for r in F]
vv = [num(r["den_viv20"]) for r in F]
met = []
for r in F:
    q = np.array([float(r["x"]) * 1000, float(r["y"]) * 1000])
    met.append(float(rid[np.hypot(*(xy - q).T) <= 800].sum()))
pa, pv, pm = rango(act), rango(vv), rango(met)
idx = (pa * 0.45 + pm * 0.35 + pv * 0.20)
pi = rango(idx)
con = {}
nom = {}
for i, r in enumerate(F):
    con[r["cve_col"]] = {"p": int(round(pi[i])), "a": round(act[i], 1), "v": int(round(vv[i])), "m": int(round(met[i], -2))}
json.dump(con, open("data/concurrida.json", "w"), separators=(",", ":"))
geo = {f["properties"]["cve_col"]: f["properties"]["colonia"] for f in json.load(open("data/colonias.geojson"))["features"]}
o = sorted(con, key=lambda c: -con[c]["p"])
print("mas concurridas", [(geo[c], con[c]["p"]) for c in o[:12]]); print("menos", [geo[c] for c in o[-6:]])
for q_ in ["Roma Norte", "Narvarte Oriente", "Del Valle Centro", "Polanco Iii Seccion", "Coyoacan", "Pedregal De Santa Ursula", "Santa Fe Centro Ciudad", "Bosque De Las Lomas"]:
    print("  ", q_, [con[c] for c in con if geo[c] == q_], [alt.get(c) for c in con if geo[c] == q_])

# ---------- Tamaño de amenidades: superficie de OSM
AREA = 'area["ISO3166-2"="MX-CMX"]->.a;'
Q = {"turismo": 'nwr["tourism"~"^(museum|attraction|gallery|viewpoint|zoo|theme_park)$"](area.a);nwr["amenity"~"^(theatre|arts_centre)$"](area.a);nwr["historic"~"^(monument|archaeological_site|castle)$"](area.a);',
     "servicios": 'nwr["amenity"~"^(hospital|clinic|pharmacy|school|university|college|bank|marketplace|library|police|post_office)$"](area.a);nwr["shop"~"^(supermarket|mall)$"](area.a);'}
def pide(c):
    data = urllib.parse.urlencode({"data": f"[out:json][timeout:170];{AREA}({c});out center bb tags;"}).encode()
    for i in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request("https://overpass-api.de/api/interpreter", data=data, headers={"User-Agent": "mapa-colonias-cdmx/1.0 (personal neighborhood map)"}), timeout=190))["elements"]
        except Exception as e:
            print("reintento", e, flush=True); time.sleep(40 * (i + 1))
    raise SystemExit("Overpass no respondió")
BASE = {"Hospital": 3, "Universidad": 3, "Centro comercial": 3, "Mercado": 2, "Supermercado": 2, "Clínica": 2, "Escuela": 1, "Banco": 1, "Farmacia": 1, "Biblioteca": 1, "Policía": 1, "Correos": 1,
        "Museo": 2, "Zona arqueológica": 3, "Zoológico": 3, "Parque temático": 3, "Castillo": 3, "Teatro": 2, "Centro cultural": 2, "Atractivo": 1, "Galería": 1, "Monumento": 1, "Mirador": 1}
A = json.load(open("data/amenidades.json", encoding="utf-8"))
dist = collections.Counter()
for g, q_ in Q.items():
    extra = {}
    for e in pide(q_):
        x, y = (e["center"]["lon"], e["center"]["lat"]) if "center" in e else (e.get("lon"), e.get("lat"))
        if x is None:
            continue
        b = e.get("bounds"); ha = 0
        if b:
            ha = (b["maxlon"] - b["minlon"]) * 104500 * (b["maxlat"] - b["minlat"]) * 110700 / 1e4 * 0.7
        t = e.get("tags", {})
        extra[(round(x, 5), round(y, 5))] = (ha, 1 if t.get("wikidata") or t.get("wikipedia") else 0)
    time.sleep(10)
    for a in A["puntos"][g]:
        ha, w = extra.get((a[0], a[1]), (0, 0))
        s = BASE.get(a[3], 1) + w + (1 if ha >= 0.8 else 0) + (1 if ha >= 5 else 0)
        s = min(s, 5)
        del a[4:]
        a.append(s); dist[(g, s)] += 1
for a in A["puntos"]["transporte"]:
    del a[4:]
    if a[3] == "Metro":
        x = riders(a[2]); a.append(nivel(x)); a.append(int(round(x, -2)) if x else 0)
    else:
        a.append({"Tren Suburbano": 3, "Metrobús": 2, "Tren Ligero": 2, "Cablebús": 2}.get(a[3], 1))
print("tamaños", sorted(dist.items()))
json.dump(A, open("data/amenidades.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("grandes", [a[2] for a in A["puntos"]["servicios"] if a[4] == 5][:12], [a[2] for a in A["puntos"]["turismo"] if a[4] >= 4][:12])
print("metro top", sorted([(a[5], a[2]) for a in A["puntos"]["transporte"] if a[3] == "Metro"], reverse=True)[:6])
