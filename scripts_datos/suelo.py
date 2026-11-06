import csv,json,glob,sys,statistics as st,collections,os
import numpy as np
from shapely import STRtree,points
from shapely.geometry import shape
SP=sys.argv[1]; CAT=sys.argv[2]; OUT=sys.argv[3]
fs=json.load(open(CAT))['features']
geoms=[shape(f['geometry']) for f in fs]
geoms=[g if g.is_valid else g.buffer(0) for g in geoms]
ids=[f['properties']['cve_col'] for f in fs]
tree=STRtree(geoms)
uso=collections.Counter(); tot=collections.Counter(); drop=collections.Counter()
lat=[];lon=[];val=[];alc=[]
for fn in sorted(glob.glob(SP+'/raw/catastro/*.csv')):
    a=os.path.basename(fn)
    with open(fn,encoding='utf-8',errors='replace',newline='') as h:
        for r in csv.DictReader(h):
            tot[a]+=1; u=r['uso_construccion'].strip(); uso[u]+=1
            if u not in ('Habitacional','Habitacional y comercial'): drop['no_habitacional']+=1; continue
            try:
                v=float(r['valor_unitario_suelo']); la=float(r['latitud']); lo=float(r['longitud'])
            except ValueError:
                drop['campo_invalido']+=1; continue
            if v<=0: drop['valor<=0']+=1; continue
            if not(19.0<la<19.7 and -99.5<lo<-98.8): drop['fuera_de_rango']+=1; continue
            lat.append(la);lon.append(lo);val.append(v);alc.append(a)
print('filas',sum(tot.values()),dict(tot)); print('usos',uso.most_common(12)); print('descartes',dict(drop)); print('habitacional validos',len(val))
val=np.array(val)
pts=points(np.array(lon),np.array(lat))
pi,gi=tree.query(pts,predicate='intersects')
print('coincidencias',len(pi),'predios unicos unidos',len(set(pi.tolist())),'sin colonia',len(val)-len(set(pi.tolist())))
# un predio en el borde puede tocar dos poligonos: se usa solo el primero
seen=np.zeros(len(val),bool); by=collections.defaultdict(list)
for p,g in zip(pi.tolist(),gi.tolist()):
    if seen[p]: continue
    seen[p]=True; by[ids[g]].append(val[p])
res={}
for c,v in by.items():
    a=np.array(v); res[c]={'mediana':round(float(np.median(a))),'p25':round(float(np.percentile(a,25))),'p75':round(float(np.percentile(a,75))),'n':len(a)}
json.dump(res,open(OUT,'w'),ensure_ascii=False,separators=(',',':'))
n=np.array([r['n'] for r in res.values()]); m=np.array([r['mediana'] for r in res.values()])
print('colonias con dato',len(res),'de',len(fs))
print('n pctl 0/10/50/90',np.percentile(n,[0,10,50,90]).round(), 'con n<30:',int((n<30).sum()))
print('mediana pctl 0/10/25/50/75/90/95/100',np.percentile(m,[0,10,25,50,75,90,95,100]).round())
faltan=collections.Counter(f['properties']['alc'] for f in fs if f['properties']['cve_col'] not in res)
print('sin dato por alcaldia',faltan.most_common())
