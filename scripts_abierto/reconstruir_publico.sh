#!/bin/sh
# Reconstruye la versión pública. Uso, desde la carpeta del mapa: sh scripts_abierto/reconstruir_publico.sh [python]
# Con fuentes/ recalcula el modelo; sin ella solo compila el mapa con los resultados de data/abierto/.
set -e
PY="${1:-python3}"
if [ -f fuentes/raw/insideairbnb/listings.csv.gz ]; then
  "$PY" -I scripts_abierto/modelo_oficial.py fuentes > /dev/null
  "$PY" -I scripts_abierto/airbnb_cotizaciones.py fuentes > /dev/null
  "$PY" -I scripts_abierto/modelo_mercado.py fuentes > /dev/null
  "$PY" -I scripts_abierto/modelo_renta.py fuentes
  "$PY" -I scripts_abierto/perfiles_publico.py
fi
if [ -f privado/scripts/generar_plantilla_publica.py ]; then "$PY" -I privado/scripts/generar_plantilla_publica.py; fi
"$PY" -I src/build_publico.py
if [ -f privado/scripts/verificar_publico.py ]; then "$PY" -I privado/scripts/verificar_publico.py | tail -1; fi
