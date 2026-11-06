"""Descarga amenidades de OpenStreetMap (Overpass). Uso: osm.py <carpeta salida>"""
import json, sys, time, urllib.parse, urllib.request
OUT = sys.argv[1]
AREA = 'area["ISO3166-2"="MX-CMX"]->.a;'
Q = {
    "transporte": 'nwr["railway"~"^(station|halt|tram_stop)$"](area.a);nwr["aerialway"="station"](area.a);nwr["amenity"="bicycle_rental"](area.a);nwr["public_transport"="stop_position"]["trolleybus"="yes"](area.a);',
    "turismo": 'nwr["tourism"~"^(museum|attraction|gallery|viewpoint|zoo|theme_park)$"](area.a);nwr["amenity"~"^(theatre|arts_centre)$"](area.a);nwr["historic"~"^(monument|archaeological_site|castle)$"](area.a);',
    "servicios": 'nwr["amenity"~"^(hospital|clinic|pharmacy|school|university|college|bank|marketplace|library|police|post_office)$"](area.a);nwr["shop"~"^(supermarket|mall)$"](area.a);',
}
def pide(cuerpo, salida="out center tags;"):
    data = urllib.parse.urlencode({"data": f"[out:json][timeout:170];{AREA}({cuerpo});{salida}"}).encode()
    for intento in range(3):
        try:
            req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=data, headers={"User-Agent": "mapa-colonias-cdmx/1.0 (personal neighborhood map)"})
            return json.load(urllib.request.urlopen(req, timeout=190))
        except Exception as e:
            print("reintento", e, flush=True); time.sleep(30 * (intento + 1))
    raise SystemExit("Overpass no respondió")
for k, q in Q.items():
    d = pide(q)
    json.dump(d, open(f"{OUT}/{k}.json", "w"))
    print(k, len(d["elements"]), flush=True)
    time.sleep(10)
d = pide('way["leisure"~"^(park|garden|nature_reserve)$"](area.a);relation["leisure"~"^(park|nature_reserve)$"](area.a);way["landuse"="recreation_ground"](area.a);', "out geom tags;")
json.dump(d, open(f"{OUT}/parques.json", "w"))
print("parques", len(d["elements"]))
