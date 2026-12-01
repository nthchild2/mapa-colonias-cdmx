"""Une src/plantilla_publica.html, MapLibre y datos abiertos en publico/index.html (español) y publico/en/index.html (inglés)."""
import json
from pathlib import Path
R = Path(__file__).resolve().parent.parent
J = lambda p: json.loads((R / p).read_text(encoding="utf-8"))
enigh = J("data/abierto/enigh_alcaldias.json")["anclas"]
niveles = J("data/abierto/alcaldias_publicas.json")
alc = {a: {"precio": v["precio"], "of": v["of"], "pagada": ({"med": int(enigh[a]["med"]), "n": enigh[a]["n"]} if a in enigh else None)} for a, v in niveles.items()}
RENTA = {"fuentes": {}, "alcaldias": alc, "colonias": {}}
PLANTILLA = (R / "src/plantilla_publica.html").read_text(encoding="utf-8")
EN = J("src/traduccion_en.json")
DATOS = {"/*__MAPLIBRE_CSS__*/": "vendor/maplibre-gl.css", "/*__MAPLIBRE_JS__*/": "vendor/maplibre-gl.js", "/*__COLONIAS__*/": "data/colonias.geojson", "/*__ALCALDIAS__*/": "data/alcaldias.geojson", "/*__COL3D__*/": "data/colonias3d.geojson", "/*__ESTIM__*/": "data/abierto/estimaciones_publicas.json", "/*__INFO__*/": "data/abierto/info_publica.json", "/*__FOTOS__*/": "data/fotos.json", "/*__AMEN__*/": "data/amenidades.json", "/*__SEG__*/": "data/seguridad.json", "/*__ANT__*/": "data/antiguedad.json", "/*__ALT__*/": "data/altura.json", "/*__PERFILES__*/": "data/abierto/perfiles_publicos.json", "/*__CON__*/": "data/concurrida.json"}


def traducir(h):
    """Aplica las traducciones de la más larga a la más corta, para no partir frases."""
    for es, en in sorted(EN["reemplazos"], key=lambda p: -len(p[0])):
        assert es in h, es[:90]
        h = h.replace(es, en)
    return h.replace("/*__TIPOS_EN__*/", json.dumps(EN["tipos"], ensure_ascii=False, separators=(",", ":")))


def llenar(h):
    for marca, ruta in DATOS.items():
        assert h.count(marca) == 1, marca
        h = h.replace(marca, (R / ruta).read_text(encoding="utf-8"))
    assert h.count("/*__RENTA__*/") == 1
    return h.replace("/*__RENTA__*/", json.dumps(RENTA, ensure_ascii=False, separators=(",", ":")))


h = llenar(PLANTILLA)
en = llenar(traducir(PLANTILLA))
(R / "publico/datos").mkdir(parents=True, exist_ok=True)
(R / "publico/index.html").write_text(h, encoding="utf-8")
(R / "publico/en").mkdir(exist_ok=True)
(R / "publico/en/index.html").write_text(en, encoding="utf-8")
(R / "publico/datos/amenidades.json").write_text((R / "data/amenidades.json").read_text(encoding="utf-8"), encoding="utf-8")
(R / "publico/datos/LEEME.txt").write_text("amenidades.json: base derivada de OpenStreetMap, con estaciones y lineas de Metro y Metrobus de Datos Abiertos CDMX.\nLicencia: Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/\nCredito: (c) colaboradores de OpenStreetMap, https://www.openstreetmap.org/copyright; Datos Abiertos CDMX (SEMOVI), CC BY 4.0.\n", encoding="utf-8")
SITIO = "https://mapa-colonias-cdmx.vercel.app"
(R / "publico/robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITIO}/sitemap.xml\n", encoding="utf-8")
# Cada página declara a la otra como su versión en el otro idioma, igual que los hreflang de la plantilla.
alternas = f'<xhtml:link rel="alternate" hreflang="es" href="{SITIO}/"/><xhtml:link rel="alternate" hreflang="en" href="{SITIO}/en/"/>'
(R / "publico/sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
    + "".join(f"  <url><loc>{SITIO}{p}</loc>{alternas}</url>\n" for p in ("/", "/en/"))
    + "</urlset>\n",
    encoding="utf-8",
)
print(f"{len(h)/1e6:.2f} MB")
