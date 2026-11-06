"""Recalcula el tamaño de servicios y turismo con la superficie real de OSM. Uso: tamanos.py (desde la carpeta del mapa)"""
import collections, json, time, urllib.parse, urllib.request
import numpy as np
AREA = 'area["ISO3166-2"="MX-CMX"]->.a;'
Q = {"turismo": 'way["tourism"~"^(museum|attraction|gallery|viewpoint|zoo|theme_park)$"](area.a);relation["tourism"~"^(museum|attraction|gallery|viewpoint|zoo|theme_park)$"](area.a);way["amenity"~"^(theatre|arts_centre)$"](area.a);way["historic"~"^(monument|archaeological_site|castle)$"](area.a);relation["historic"~"^(archaeological_site|castle)$"](area.a);',
     "servicios": 'way["amenity"~"^(hospital|clinic|pharmacy|school|university|college|bank|marketplace|library|police|post_office)$"](area.a);relation["amenity"~"^(hospital|university|college|school|marketplace)$"](area.a);way["shop"~"^(supermarket|mall)$"](area.a);relation["shop"="mall"](area.a);'}
def pide(c):
    data = urllib.parse.urlencode({"data": f"[out:json][timeout:170];{AREA}({c});out bb tags;"}).encode()
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request("https://overpass-api.de/api/interpreter", data=data, headers={"User-Agent": "mapa-colonias-cdmx/1.0 (personal neighborhood map)"}), timeout=190))["elements"]
        except Exception as e:
            print("reintento", e, flush=True); time.sleep(40 * (i + 1))
    raise SystemExit("Overpass no respondió")
BASE = {"Hospital": 3, "Universidad": 3, "Centro comercial": 3, "Mercado": 2, "Supermercado": 2, "Clínica": 2, "Escuela": 1, "Banco": 1, "Farmacia": 1, "Biblioteca": 1, "Policía": 1, "Correos": 1,
        "Museo": 2, "Zona arqueológica": 3, "Zoológico": 3, "Parque temático": 3, "Castillo": 3, "Teatro": 2, "Centro cultural": 2, "Atractivo": 1, "Galería": 1, "Monumento": 1, "Mirador": 1}
A = json.load(open("data/amenidades.json", encoding="utf-8"))
dist = collections.Counter()
for g, q in Q.items():
    E = [e for e in pide(q) if e.get("bounds")]
    print(g, "con dimensiones", len(E), flush=True)
    time.sleep(10)
    bx = np.array([(e["bounds"]["minlon"] + e["bounds"]["maxlon"]) / 2 for e in E]); by = np.array([(e["bounds"]["minlat"] + e["bounds"]["maxlat"]) / 2 for e in E])
    ha = np.array([(e["bounds"]["maxlon"] - e["bounds"]["minlon"]) * 104500 * (e["bounds"]["maxlat"] - e["bounds"]["minlat"]) * 110700 / 1e4 * 0.7 for e in E])
    wk = np.array([1 if e.get("tags", {}).get("wikidata") or e.get("tags", {}).get("wikipedia") else 0 for e in E])
    nm = [e.get("tags", {}).get("name", "") for e in E]
    uni = 0
    for a in A["puntos"][g]:
        d = np.hypot((bx - a[0]) * 104500, (by - a[1]) * 110700)
        cand = np.where((d < 150))[0]
        cand = [i for i in cand if nm[i] == a[2]] or [i for i in cand if d[i] < 40]
        h, w = 0.0, 0
        if cand:
            i = min(cand, key=lambda j: d[j]); h, w = float(ha[i]), int(wk[i]); uni += 1
        s = min(BASE.get(a[3], 1) + w + (1 if h >= 0.8 else 0) + (1 if h >= 5 else 0), 5)
        a[4] = s; dist[(g, s)] += 1
    print(g, "unidos", uni, "de", len(A["puntos"][g]))
print("tamaños", sorted(dist.items()))
json.dump(A, open("data/amenidades.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("servicios 5", [a[2] for a in A["puntos"]["servicios"] if a[4] == 5][:14])
print("servicios 4", [a[2] for a in A["puntos"]["servicios"] if a[4] == 4][:14])
print("turismo 4+", [a[2] for a in A["puntos"]["turismo"] if a[4] >= 4][:14])
