"""Busca en Wikimedia Commons una foto libre por colonia. Uso: fotos.py <colonias sin simplificar> <salida.json>"""
import html, json, math, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
from shapely.geometry import Point, shape

CAT, OUT = sys.argv[1:3]
UA = "mapa-colonias-cdmx/1.0 (personal neighborhood map; python urllib)"
API = "https://commons.wikimedia.org/w/api.php"
MALAS = re.compile(r"\b(pan|comida|food|tacos?|retrato|portrait|selfie|map|mapa|plano|logo|escudo|coat|flag|bandera|diagram|croquis|locator|icon|icono|pictogram|senal|señal|sello|portada|documento|scan)\b", re.I)
LUGAR = re.compile(r"\b(calle|avenida|av|calzada|eje|plaza|plazuela|parque|jardin|bosque|mercado|iglesia|templo|parroquia|capilla|catedral|convento|ex ?convento|museo|teatro|biblioteca|estacion|metro|metrobus|edificio|torre|casa|hacienda|barrio|colonia|pueblo|unidad|monumento|fuente|glorieta|kiosco|mural|panteon|canal|lago|embarcadero|street|avenue|square|park|church|market|station|building|tower|neighborhood)\b")
fs = json.load(open(CAT))["features"]
res = json.load(open(OUT)) if os.path.exists(OUT) else {}

def limpia(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def pide(lat, lon, radio):
    q = {"action": "query", "format": "json", "formatversion": "2", "maxlag": "5", "generator": "geosearch", "ggscoord": f"{lat}|{lon}", "ggsradius": str(radio),
         "ggslimit": "40", "ggsnamespace": "6", "prop": "imageinfo|coordinates", "colimit": "max", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": "640",
         "iiextmetadatafilter": "Artist|LicenseShortName|LicenseUrl|DateTimeOriginal"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(q), headers={"User-Agent": UA})
    for intento in range(5):
        try:
            d = json.load(urllib.request.urlopen(req, timeout=40))
            if "error" in d:
                time.sleep(5 * (intento + 1)); continue
            return d.get("query", {}).get("pages", [])
        except urllib.error.HTTPError as e:
            espera = int(e.headers.get("Retry-After") or 0) or 20 * (intento + 1)
            print("http", e.code, "espera", espera, flush=True); time.sleep(min(espera, 300))
        except Exception as e:
            print("error", repr(e)[:100], flush=True); time.sleep(10 * (intento + 1))
    return None

for i, f in enumerate(fs):
    c = f["properties"]["cve_col"]
    if c in res:
        continue
    g = shape(f["geometry"])
    g = g if g.is_valid else g.buffer(0)
    p = g.representative_point()
    # radio aproximado en metros que alcanza toda la colonia, más un margen
    b = g.bounds
    mx = math.hypot((b[2] - b[0]) * 104500, (b[3] - b[1]) * 110700) / 2
    radio = int(min(10000, max(300, mx + 300)))
    mejor = None
    paginas = pide(p.y, p.x, radio)
    if paginas is None:
        continue  # sin guardar: se reintenta al volver a correr
    nombre = unicodedata.normalize("NFD", f["properties"]["colonia"]).encode("ascii", "ignore").decode().lower()
    for pg in paginas:
        ii = (pg.get("imageinfo") or [{}])[0]
        co = pg.get("coordinates") or []
        if not ii or not co or ii.get("mime") != "image/jpeg" or ii.get("width", 0) < 800:
            continue
        titulo = pg["title"].replace("File:", "")
        if MALAS.search(re.sub(r"[_\-.]", " ", titulo)):
            continue
        ex = ii.get("extmetadata", {})
        lic = limpia(ex.get("LicenseShortName", {}).get("value"))
        if not re.search(r"\bCC\b|CC[- ]|public domain|dominio p|PD", lic, re.I):
            continue
        pt = Point(co[0]["lon"], co[0]["lat"])
        dentro = g.contains(pt)
        dist = g.distance(pt) * 105000
        if not dentro and dist > 400:
            continue
        ratio = ii["width"] / max(ii["height"], 1)
        cen = pt.distance(p) * 105000
        tn = unicodedata.normalize("NFD", titulo).encode("ascii", "ignore").decode().lower()
        con_nombre = nombre in tn
        if not con_nombre and not LUGAR.search(tn):
            continue  # sin indicio de que muestre un lugar: aves, comida, personas
        puntaje = (0 if con_nombre else 1, 0 if dentro else 1, 0 if 1.1 <= ratio <= 2.2 else 1, cen)
        if mejor is None or puntaje < mejor[0]:
            mejor = (puntaje, {"u": ii.get("thumburl"), "p": ii.get("descriptionurl"), "t": titulo.rsplit(".", 1)[0][:90], "a": limpia(ex.get("Artist", {}).get("value"))[:80],
                               "l": lic[:30], "d": limpia(ex.get("DateTimeOriginal", {}).get("value"))[:4], "dentro": dentro, "m": round(dist)})
    res[c] = mejor[1] if mejor else None
    if i % 10 == 0:
        json.dump(res, open(OUT, "w"), ensure_ascii=False)
        print(i, sum(1 for v in res.values() if v), flush=True)
    time.sleep(0.6)
json.dump(res, open(OUT, "w"), ensure_ascii=False)
v = [x for x in res.values() if x]
print("listo", len(res), "con foto", len(v), "dentro", sum(x["dentro"] for x in v))
