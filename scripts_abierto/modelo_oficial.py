"""Modelo de renta solo con datos abiertos. Uso: modelo_oficial.py fuentes (desde la carpeta del mapa)
1) Escala: renta pagada por alcaldía, ENIGH 2024 (INEGI).
2) Dentro de cada alcaldía: índice fijo de valor del suelo + ingreso.
3) Pendiente: la relación entre alcaldías, también con ENIGH.
No lee cifras privadas. Escribe en data/abierto/."""
import csv, io, json, sys, zipfile
import numpy as np
SP = sys.argv[1]
ALC = {"002": "Azcapotzalco", "003": "Coyoacán", "004": "Cuajimalpa de Morelos", "005": "Gustavo A. Madero", "006": "Iztacalco", "007": "Iztapalapa", "008": "La Magdalena Contreras", "009": "Milpa Alta", "010": "Álvaro Obregón", "011": "Tláhuac", "012": "Tlalpan", "013": "Xochimilco", "014": "Benito Juárez", "015": "Cuauhtémoc", "016": "Miguel Hidalgo", "017": "Venustiano Carranza"}
Z = zipfile.ZipFile(SP + "/raw/inegi/enigh2024_ns_viviendas_csv.zip")
V = [r for r in csv.DictReader(io.TextIOWrapper(Z.open("viviendas.csv"), encoding="latin-1")) if r["ubica_geo"].startswith("09")]
print("viviendas CDMX en ENIGH", len(V))
def num(s):
    try:
        return float(s)
    except Exception:
        return np.nan
RN = [r for r in V if r["tenencia"].strip() == "1" and r["tipo_viv"].strip() == "4" and num(r["renta"]) > 0]  # 4 = departamento en edificio (descripción ENIGH 2024)
print("departamentos rentados con monto", len(RN))
def med_pond(v, w):
    o = np.argsort(v); v, w = np.asarray(v)[o], np.asarray(w)[o]
    return float(v[np.searchsorted(np.cumsum(w), w.sum() / 2)])
rng = np.random.default_rng(0)
por = {}
for a3, nom in ALC.items():
    xs = [r for r in RN if r["ubica_geo"][2:] == a3]
    v = np.array([num(r["renta"]) for r in xs]); w = np.array([num(r["factor"]) for r in xs]); u = np.array([r["upm"] for r in xs])
    if len(xs) < 3:
        por[nom] = None; print("  pocos datos", nom, len(xs)); continue
    ups = np.unique(u); bs = []
    for _ in range(600):
        s = rng.choice(ups, len(ups)); idx = np.concatenate([np.where(u == k)[0] for k in s])
        bs.append(med_pond(v[idx], w[idx]))
    por[nom] = {"n": len(xs), "upm": len(ups), "med": med_pond(v, w), "lo": float(np.percentile(bs, 10)), "hi": float(np.percentile(bs, 90)), "p75": float(v[np.argsort(v)][int(.75 * len(v))])}
ciudad = med_pond([num(r["renta"]) for r in RN], [num(r["factor"]) for r in RN])
print("mediana CDMX renta pagada", ciudad)
for a, d in sorted(por.items(), key=lambda t: -(t[1]["med"] if t[1] else 0)):
    print(f"  {a:26}", d)

# Índice fijado de antemano: suelo + ingreso
F = {r["cve_col"]: r for r in csv.DictReader(open("data/abierto/features.csv", encoding="utf-8"))}
todas = [c for c in F if int(F[c]["predios"]) >= 5]
def col(k):
    v = np.array([float(F[c][k]) if F[c][k] != "" else np.nan for c in todas])
    v = np.log1p(v); v = np.where(np.isnan(v), np.nanmedian(v), v)
    return (v - v.mean()) / (v.std() + 1e-9)
idx = (col("suelo") + col("ingreso14")) / 2
alc = np.array([F[c]["alc"] for c in todas])
viv = np.array([float(F[c]["den_viv20"] or 0) * float(F[c]["area_ha"]) for c in todas])
# Alcaldías con pocas observaciones se encogen hacia la relación general (bayes empírico simple)
nombres = [a for a in por if por[a] and a in set(alc)]
ix = np.array([np.average(idx[alc == a], weights=viv[alc == a] + 1) for a in nombres])
yy = np.log([por[a]["med"] for a in nombres])
sd_a = np.array([max((np.log(por[a]["hi"]) - np.log(por[a]["lo"])) / 2.56, .55 / np.sqrt(por[a]["n"])) for a in nombres])
w = 1 / (sd_a ** 2 + .01)
b, a0 = np.polyfit(ix, yy, 1, w=np.sqrt(w))
res = yy - (a0 + b * ix)
t2 = max(float(np.average(res ** 2 - sd_a ** 2, weights=w)), .001)
anc = {}
for i, a in enumerate(nombres):
    s = t2 / (t2 + sd_a[i] ** 2)
    anc[a] = (a0 + b * ix[i]) + s * res[i]
print(f"pendiente entre alcaldías b={b:.3f} a={a0:.3f} varianza residual {t2:.3f} corr {np.corrcoef(ix, yy)[0, 1]:.2f}")
for a in sorted(anc, key=lambda k: -anc[k]):
    print(f"  {a:26} ENIGH {por[a]['med']:8.0f} n={por[a]['n']:3d} ancla {np.exp(anc[a]):8.0f}")

MARGEN = np.log(1.30)  # ±30%, fijado antes del examen
red = lambda v: int(round(v / 100.0) * 100)
est = {}
for i, c in enumerate(todas):
    a = alc[i]
    if a in anc:
        ai = ix[nombres.index(a)]; m = anc[a] + b * (idx[i] - ai); s_a = sd_a[nombres.index(a)]
    else:
        m = a0 + b * idx[i]; s_a = float(np.sqrt(t2 + .04))
    k = np.exp(np.hypot(MARGEN, s_a))
    est[c] = {"e": red(np.exp(m)), "lo": red(np.exp(m) / k), "hi": red(np.exp(m) * k), "i": round(float(idx[i]), 2)}
json.dump(est, open("data/abierto/estimaciones_abiertas.json", "w"), separators=(",", ":"))
json.dump({"anclas": {a: {"ancla": round(float(np.exp(v))), **por[a]} for a, v in anc.items()}, "b": b, "ciudad": ciudad}, open("data/abierto/enigh_alcaldias.json", "w"), ensure_ascii=False, indent=0)
e = np.array([v["e"] for v in est.values()])
print("colonias", len(est), "percentiles 5,25,50,75,95,99", np.percentile(e, [5, 25, 50, 75, 95, 99]).astype(int))
nom = {f["properties"]["cve_col"]: f["properties"]["colonia"] for f in json.load(open("data/colonias.geojson", encoding="utf-8"))["features"]}
for q in ["Polanco Iii Seccion", "Roma Norte", "Condesa", "Hipodromo", "Del Valle Centro", "Narvarte Oriente", "Lindavista Sur", "Agricola Oriental", "Pedregal De Santo Domingo", "Barrio Centro"]:
    for c, x in nom.items():
        if x == q and c in est:
            print("  ej", x, est[c])
