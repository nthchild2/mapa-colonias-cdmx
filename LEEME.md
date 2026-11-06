# Mapa de colonias de CDMX

Mapa interactivo de colonias de la Ciudad de México: renta estimada, denuncias de delitos, antigüedad, pisos, actividad, amenidades y comparación entre colonias.

## Compilar el mapa

Solo necesita Python 3.

```
python3 src/build_publico.py
```

El resultado es `publico/mapa-colonias-cdmx.html`. Para que funcione la descarga de amenidades, se publica junto con `publico/datos/`.

## Qué es cada carpeta

| Carpeta | Contenido |
|---|---|
| `publico/` | Mapa compilado y base de amenidades (ODbL). |
| `src/` | Plantilla del mapa y compilación. |
| `data/` | Capas por colonia y resultados del modelo en `data/abierto/`. |
| `scripts_abierto/` | Modelo de renta y reconstrucción. |
| `scripts_datos/` | Preparación de capas. Reciben `fuentes` como argumento. |
| `vendor/` | MapLibre GL JS. |

## Recalcular el modelo

Las descargas originales no están en el repositorio: pesan unos 565 MB e Inside Airbnb pide no republicar sus datos. Para recalcular, colócalas en `fuentes/raw/` e instala las dependencias:

- `insideairbnb/listings.csv.gz`: [Inside Airbnb](https://insideairbnb.com/get-the-data/), Mexico City, 23 de septiembre de 2026.
- `inegi/enigh2024_ns_viviendas_csv.zip`: [ENIGH 2024 del INEGI](https://www.inegi.org.mx/programas/enigh/nc/2024/).

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
sh scripts_abierto/reconstruir_publico.sh .venv/bin/python
```

`scripts_abierto/modelo_renta.py` describe la fórmula. Las cifras oficiales por alcaldía están en `data/abierto/anclas_oficiales.json`, con su fuente.
