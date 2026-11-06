import json,sys,urllib.request,urllib.parse,os,zipfile,io
ids=sys.argv[1:]
for pid in ids:
    d=json.load(urllib.request.urlopen('https://datos.cdmx.gob.mx/api/3/action/package_show?id='+pid,timeout=30))['result']
    print('##',pid,'|',d['title'],'|',d.get('license_title'),'|',d.get('metadata_modified','')[:10])
    res=d['resources']
    pick=[r for r in res if str(r.get('format')).upper() in('SHP','GEOJSON')]
    pick=sorted(pick,key=lambda r:0 if str(r.get('format')).upper()=='GEOJSON' else 1)[:1]
    if not pick: pick=[r for r in res if str(r.get('format')).upper()=='CSV'][:1]
    for r in pick:
        u=r['url'].replace('http://10.80.148.134','https://datos.cdmx.gob.mx')
        fmt=str(r['format']).upper(); fn=f'{pid}.{fmt.lower()}'
        try:
            req=urllib.request.Request(u,headers={'User-Agent':'claude-code-research/1.0'})
            b=urllib.request.urlopen(req,timeout=120).read()
            open(fn,'wb').write(b); print('  ok',fmt,len(b))
            if fmt=='SHP':
                z=zipfile.ZipFile(io.BytesIO(b)); os.makedirs(pid,exist_ok=True); 
                for m in z.namelist():
                    base=os.path.basename(m)
                    if base and not m.startswith('/') and '..' not in m and base.rsplit('.',1)[-1].lower() in('shp','shx','dbf','prj','cpg'):
                        open(os.path.join(pid,base),'wb').write(z.read(m))
                print('  ',os.listdir(pid))
        except Exception as e: print('  FALLO',u,e)
