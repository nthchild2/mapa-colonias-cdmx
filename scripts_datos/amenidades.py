"""Convierte OSM y datos abiertos en capas compactas. Uso: amenidades.py fuentes (desde la carpeta del mapa)"""
import collections, json, math, sys
import numpy as np
import shapefile
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, mapping, shape
from shapely.ops import polygonize, unary_union

SP = sys.argv[1]
OSM, FE = SP + "/raw/osm/", SP + "/raw/feat/"
carga = lambda n: json.load(open(OSM + n + ".json"))["elements"]
def xy(e):
    if "center" in e:
        return e["center"]["lon"], e["center"]["lat"]
    return e.get("lon"), e.get("lat")
R5 = lambda v: round(v, 5)
pts = {"transporte": [], "turismo": [], "servicios": []}
def agrega(g, x, y, nom, tipo):
    if x is not None:
        pts[g].append([R5(x), R5(y), (nom or "")[:60], tipo])

# Transporte: Metro y Metrobús oficiales; el resto de OSM
def oficial(path, tipo):
    r = shapefile.Reader(path); vistos = set(); out = []
    for s, rec in zip(r.shapes(), r.records()):
        if s.points:
            nm = str(rec["NOMBRE"]); k = (nm, round(s.points[0][0], 3))
            if k not in vistos:
                vistos.add(k); agrega("transporte", s.points[0][0], s.points[0][1], nm, tipo); out.append(s.points[0][:2])
    return np.array(out)
metro = oficial(FE + "lineas-y-estaciones-del-metro/STC_Metro_estaciones_utm14n.shp", "Metro")
mb = oficial(FE + "geolocalizacion-metrobus/Metrobus_estaciones.shp", "Metrobús")
c = collections.Counter()
for e in carga("transporte"):
    t = e.get("tags", {}); x, y = xy(e)
    if x is None:
        continue
    nm = t.get("name", "")
    if t.get("amenity") == "bicycle_rental":
        tipo = "Ecobici"
    elif t.get("aerialway") == "station":
        tipo = "Cablebús"
    elif t.get("trolleybus") == "yes":
        tipo = "Trolebús"
    elif t.get("railway") == "tram_stop" or t.get("station") == "light_rail" or "tren ligero" in (t.get("network", "") + t.get("operator", "")).lower():
        tipo = "Tren Ligero"
    elif t.get("railway") in ("station", "halt"):
        if t.get("station") == "subway" or t.get("subway") == "yes" or np.min(np.hypot(*(metro - [x, y]).T)) < 0.0015:
            continue
        tipo = "Tren Suburbano"
    else:
        continue
    c[tipo] += 1
    agrega("transporte", x, y, nm, tipo)
print("transporte OSM", c, "metro", len(metro), "metrobus", len(mb))

TUR = {"museum": "Museo", "gallery": "Galería", "attraction": "Atractivo", "viewpoint": "Mirador", "zoo": "Zoológico", "theme_park": "Parque temático", "theatre": "Teatro", "arts_centre": "Centro cultural", "monument": "Monumento", "archaeological_site": "Zona arqueológica", "castle": "Castillo"}
c = collections.Counter()
for e in carga("turismo"):
    t = e.get("tags", {}); x, y = xy(e)
    k = t.get("tourism") if t.get("tourism") in TUR else t.get("amenity") if t.get("amenity") in TUR else t.get("historic")
    if k in TUR and t.get("name"):
        c[TUR[k]] += 1; agrega("turismo", x, y, t["name"], TUR[k])
print("turismo", c)
SER = {"hospital": "Hospital", "clinic": "Clínica", "pharmacy": "Farmacia", "school": "Escuela", "university": "Universidad", "college": "Universidad", "bank": "Banco", "marketplace": "Mercado", "library": "Biblioteca", "police": "Policía", "post_office": "Correos", "supermarket": "Supermercado", "mall": "Centro comercial"}
c = collections.Counter()
for e in carga("servicios"):
    t = e.get("tags", {}); x, y = xy(e)
    k = t.get("amenity") if t.get("amenity") in SER else t.get("shop")
    if k in SER:
        c[SER[k]] += 1; agrega("servicios", x, y, t.get("name", ""), SER[k])
print("servicios", c)

# Parques
polis = []
for e in carga("parques"):
    t = e.get("tags", {})
    try:
        if e["type"] == "way" and e.get("geometry") and len(e["geometry"]) >= 4 and e["geometry"][0] == e["geometry"][-1]:
            g = Polygon([(p["lon"], p["lat"]) for p in e["geometry"]])
        elif e["type"] == "relation":
            ls = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in e.get("members", []) if m.get("role") == "outer" and m.get("geometry")]
            ps = list(polygonize(unary_union(ls)))
            if not ps:
                continue
            g = MultiPolygon(ps)
        else:
            continue
        g = g if g.is_valid else g.buffer(0)
        ha = g.area * 104500 * 110700 / 1e4
        if ha < 0.4:
            continue
        s = g.simplify(0.00006, preserve_topology=True)
        polis.append((ha, s, t.get("name", "")[:60]))
    except Exception:
        continue
polis.sort(key=lambda t: -t[0])
def redondea(o):
    return [redondea(x) for x in o] if isinstance(o[0], (list, tuple)) else [R5(o[0]), R5(o[1])]
parques = {"type": "FeatureCollection", "features": []}
for ha, g, nm in polis:
    m = mapping(g)
    parques["features"].append({"type": "Feature", "properties": {"n": nm, "ha": round(ha, 1)}, "geometry": {"type": m["type"], "coordinates": redondea(m["coordinates"])}})
print("parques", len(polis), "con nombre", sum(bool(p[2]) for p in polis))

# Líneas de Metro y Metrobús
lineas = {"type": "FeatureCollection", "features": []}
for path, tipo in ((FE + "lineas-y-estaciones-del-metro/STC_Metro_lineas_utm14n.shp", "Metro"), (FE + "geolocalizacion-metrobus/Metrobus_lineas.shp", "Metrobús")):
    r = shapefile.Reader(path); prj = open(path[:-4] + ".prj").read()
    from pyproj import Transformer
    tr = Transformer.from_crs(32614, 4326, always_xy=True) if "UTM" in prj else None
    for s, rec in zip(r.shapes(), r.records()):
        cortes = list(s.parts) + [len(s.points)]
        for a, b in zip(cortes, cortes[1:]):
            p = [q[:2] for q in s.points[a:b]]
            if tr:
                p = [tr.transform(*q) for q in p]
            ln = LineString(p).simplify(0.00008)
            lineas["features"].append({"type": "Feature", "properties": {"t": tipo, "l": str(rec["LINEA"])}, "geometry": {"type": "LineString", "coordinates": [[R5(x), R5(y)] for x, y in ln.coords]}})
print("lineas", len(lineas["features"]))
sal = {"puntos": pts, "parques": parques, "lineas": lineas}
json.dump(sal, open("data/amenidades.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
import os
print("MB", round(os.path.getsize("data/amenidades.json") / 1e6, 2), {k: len(v) for k, v in pts.items()})
