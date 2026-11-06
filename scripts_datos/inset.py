"""Polígonos ligeramente reducidos para separar los volúmenes 3D. Uso: inset.py (desde la carpeta del mapa)"""
import json
from shapely.geometry import mapping, shape
fs = json.load(open("data/colonias.geojson", encoding="utf-8"))["features"]
R = lambda o: [R(x) for x in o] if isinstance(o[0], (list, tuple)) else [round(o[0], 5), round(o[1], 5)]
sal, vacias = [], 0
for f in fs:
    g = shape(f["geometry"])
    g = g if g.is_valid else g.buffer(0)
    i = g.buffer(-0.00011, join_style=2)
    if i.is_empty or i.area < g.area * 0.25:
        i = g.buffer(-0.00004, join_style=2)
    if i.is_empty:
        i = g; vacias += 1
    i = i.simplify(0.00002)
    m = mapping(i)
    sal.append({"type": "Feature", "properties": {"c": f["properties"]["cve_col"]}, "geometry": {"type": m["type"], "coordinates": R(m["coordinates"])}})
json.dump({"type": "FeatureCollection", "features": sal}, open("data/colonias3d.geojson", "w"), separators=(",", ":"))
print(len(sal), "sin reducir", vacias)
