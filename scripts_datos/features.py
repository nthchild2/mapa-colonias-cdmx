"""Arma variables abiertas por colonia. Uso: features.py fuentes <colonias sin simplificar> <salida.csv>"""
import csv, glob, json, math, os, sys, warnings
import numpy as np
import shapefile
from pyproj import Transformer
from shapely import STRtree, points, transform as stransform
from shapely.geometry import shape

warnings.filterwarnings("ignore")
SP, CAT, OUT = sys.argv[1:4]
FE = SP + "/raw/feat/"
a_utm = Transformer.from_crs(4326, 32614, always_xy=True)
def utm(g):
    return stransform(g, lambda c: np.column_stack(a_utm.transform(c[:, 0], c[:, 1])))
def fix(g):
    return g if g.is_valid else g.buffer(0)

fs = json.load(open(CAT))["features"]
ids = [f["properties"]["cve_col"] for f in fs]
col = [fix(utm(shape(f["geometry"]))) for f in fs]
X = {c: {"cve_col": c, "alc": f["properties"]["alc"], "pueblo": int(f["properties"]["clasif"] != "Colonia"), "area_ha": g.area / 1e4} for c, f, g in zip(ids, fs, col)}
cent = [g.representative_point() for g in col]
for c, p in zip(ids, cent):
    X[c]["x"] = p.x / 1000; X[c]["y"] = p.y / 1000

def lee(path, proyectado=True):
    r = shapefile.Reader(path)
    nombres = [x[0] for x in r.fields[1:]]
    gs, recs = [], []
    for sr in r.iterShapeRecords():
        if not sr.shape.points:
            continue
        g = fix(shape(sr.shape.__geo_interface__))
        if not proyectado:
            g = fix(utm(g))
        gs.append(g); recs.append(dict(zip(nombres, sr.record)))
    return gs, recs

def areal(gs, valores, nombre, log=False):
    """Promedio ponderado por superficie de una capa de polígonos."""
    tree = STRtree(gs)
    q, t = tree.query(col, predicate="intersects")
    suma, peso = np.zeros(len(col)), np.zeros(len(col))
    for i, j in zip(q.tolist(), t.tolist()):
        v = valores[j]
        if v is None or (isinstance(v, float) and math.isnan(v)):
            continue
        a = col[i].intersection(gs[j]).area
        suma[i] += a * v; peso[i] += a
    for i, c in enumerate(ids):
        X[c][nombre] = suma[i] / peso[i] if peso[i] > 0 else None
    print(nombre, "con dato", int((peso > 0).sum()))

def num(v):
    try:
        x = float(v)
        return x if x > 0 else None
    except (TypeError, ValueError):
        return None

# Ingreso 2014 por AGEB
g, r = lee(FE + "ingresos-trimestrales-para-la-ciudad-de-mexico/ingresos_trimestrales.shp")
areal(g, [num(x["IngMon_14"]) for x in r], "ingreso14")
# Densidad de vivienda 2020 y comercio
g, r = lee(FE + "total-de-hogares-por-colonia/hogares_colonia.shp")
areal(g, [num(x["DenViv20"]) for x in r], "den_viv20")
g, r = lee(FE + "densidad-de-unidades-economicas-comeciales-por-colonia/ue_comerciales_colonia.shp")
def por_ha(x, k):
    s = num(x["sup_ha"])
    v = x[k]
    return v / s if s and isinstance(v, (int, float)) else None
areal(g, [por_ha(x, "com") for x in r], "com_ha")
areal(g, [por_ha(x, "serv") for x in r], "serv_ha")
# Áreas verdes por habitante
d = json.load(open(FE + "cobertura-de-areas-verdes.geojson"))["features"]
areal([fix(utm(shape(f["geometry"]))) for f in d], [num(f["properties"]["M2_AV_HAB"]) for f in d], "verde_hab")
# Rezago de espacio público
g, r = lee(FE + "rezago-de-espacio-publico-por-colonia/rezago_esppublico.shp", proyectado=False)
areal(g, [float(x["sumaval"]) if isinstance(x["sumaval"], (int, float)) else None for x in r], "rezago")

# Distancias a transporte y al centro
def puntos_shp(path):
    rr = shapefile.Reader(path)
    xs = np.array([s.points[0] for s in rr.shapes() if s.points])
    return np.column_stack(a_utm.transform(xs[:, 0], xs[:, 1]))
metro = puntos_shp(FE + "lineas-y-estaciones-del-metro/STC_Metro_estaciones_utm14n.shp")
mb = puntos_shp(FE + "geolocalizacion-metrobus/Metrobus_estaciones.shp")
zocalo = np.array(a_utm.transform(-99.1332, 19.4326))
reforma = np.array(a_utm.transform(-99.1677, 19.4270))
for c, p in zip(ids, cent):
    q = np.array([p.x, p.y])
    X[c]["d_metro"] = float(np.min(np.hypot(*(metro - q).T))) / 1000
    X[c]["d_mb"] = float(np.min(np.hypot(*(mb - q).T))) / 1000
    X[c]["d_zocalo"] = float(np.hypot(*(zocalo - q))) / 1000
    X[c]["d_reforma"] = float(np.hypot(*(reforma - q))) / 1000

# Catastro: predios residenciales
lat, lon, suelo, anio, cons = [], [], [], [], []
for fn in sorted(glob.glob(SP + "/raw/catastro/*.csv")):
    with open(fn, encoding="utf-8", errors="replace", newline="") as h:
        for r in csv.DictReader(h):
            if r["uso_construccion"].strip() not in ("Habitacional", "Habitacional y comercial"):
                continue
            try:
                v, la, lo = float(r["valor_unitario_suelo"]), float(r["latitud"]), float(r["longitud"])
            except ValueError:
                continue
            if v <= 0 or not (19.0 < la < 19.7 and -99.5 < lo < -98.8):
                continue
            lat.append(la); lon.append(lo); suelo.append(v)
            anio.append(num(r["anio_construccion"]) or np.nan)
            cons.append(num(r["superficie_construccion"]) or np.nan)
sx, sy = a_utm.transform(np.array(lon), np.array(lat))
pts = points(sx, sy)
suelo, anio, cons = map(np.array, (suelo, anio, cons))
q, t = STRtree(col).query(pts, predicate="intersects")
pi = np.full(len(pts), -1)
pi[q[::-1]] = t[::-1]  # si toca dos polígonos se queda uno
for i, c in enumerate(ids):
    m = pi == i
    n = int(m.sum())
    X[c]["predios"] = n
    X[c]["suelo"] = float(np.median(suelo[m])) if n >= 30 else None
    a = anio[m]; a = a[(a > 1850) & (a < 2027)] if n else a
    X[c]["anio"] = float(np.median(a)) if n >= 30 and a.size else None
    k = cons[m]
    X[c]["cons_m2"] = float(np.nanmedian(k)) if n >= 30 and np.isfinite(k).any() else None
print("catastro predios", len(pts), "colonias con suelo", sum(v["suelo"] is not None for v in X.values()))

campos = list(next(iter(X.values())).keys())
with open(OUT, "w", newline="", encoding="utf-8") as h:
    w = csv.DictWriter(h, campos)
    w.writeheader(); w.writerows(X.values())
falt = {k: sum(v[k] is None for v in X.values()) for k in campos}
print("faltantes", {k: v for k, v in falt.items() if v})
