"""Parte cada parque por la colonia que cubre, para ponerlo sobre su techo en 3D."""
import json
from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from shapely.strtree import STRtree
from shapely.validation import make_valid

am = json.load(open('data/amenidades.json', encoding='utf-8'))
col = json.load(open('data/colonias3d.geojson', encoding='utf-8'))
geoms, claves = [], []
for f in col['features']:
    geoms.append(make_valid(shape(f['geometry'])))
    claves.append(f['properties']['c'])
arbol = STRtree(geoms)


def redondear(c):
    if isinstance(c[0], (int, float)):
        return [round(c[0], 5), round(c[1], 5)]
    return [redondear(x) for x in c]


def poligonos(g):
    if g.is_empty:
        return []
    if g.geom_type == 'Polygon':
        return [g]
    if hasattr(g, 'geoms'):
        return [p for x in g.geoms for p in poligonos(x)]
    return []


MIN_AREA = 2e-8  # unas 200 m2
salida, sin_colonia = [], 0
for f in am['parques']['features']:
    g = make_valid(shape(f['geometry']))
    n = f['properties'].get('n')
    usadas = []
    for i in arbol.query(g):
        if not geoms[i].intersects(g):
            continue
        t = g.intersection(geoms[i])
        for p in poligonos(t):
            if p.area >= MIN_AREA:
                salida.append((n, claves[i], p.simplify(.00003)))
        usadas.append(geoms[i])
    resto = g.difference(unary_union(usadas)) if usadas else g
    for p in poligonos(resto):
        if p.area >= MIN_AREA:
            salida.append((n, None, p.simplify(.00003)))
            sin_colonia += 1

feats = []
for n, c, p in salida:
    if p.is_empty:
        continue
    for q in poligonos(p):
        props = {'n': n}
        if c:
            props['c'] = c
        feats.append({'type': 'Feature', 'properties': props, 'geometry': {'type': 'Polygon', 'coordinates': redondear(mapping(q)['coordinates'])}})
am['parques3d'] = {'type': 'FeatureCollection', 'features': feats}
json.dump(am, open('data/amenidades.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('parques', len(am['parques']['features']), 'piezas', len(feats), 'a nivel de suelo', sin_colonia, 'bytes', len(json.dumps(am['parques3d'], ensure_ascii=False)))
