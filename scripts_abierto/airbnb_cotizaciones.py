import csv,gzip,sys,re,collections,json,datetime as dt
import numpy as np
csv.field_size_limit(10**8)
SP=sys.argv[1]
R=list(csv.DictReader(gzip.open(SP+"/raw/insideairbnb/listings.csv.gz","rt",encoding="utf-8")))
num=lambda s: float(re.sub(r"[^0-9.]","",s)) if s and re.search(r"\d",s) else None
r0=[r for r in R if int(r["minimum_nights"] or 0)>=28 and r["price_quote_raw"].strip()][0]
print(r0["price_quote_raw"][:1500]);print()
Q=[]
for r in R:
    if r["room_type"]!="Entire home/apt" or not r["price_quote_raw"].strip(): continue
    try:
        q=json.loads(r["price_quote_raw"])["quote"]
        a=dt.date.fromisoformat(r["price_quote_checkin_date"]);b=dt.date.fromisoformat(r["price_quote_checkout_date"]);n=(b-a).days
        tot=num(r["price_quote_total_price"])
    except Exception as e:
        continue
    if not tot or n<=0: continue
    Q.append(dict(n=n,tot=tot,mes=tot/n*30,mon=q.get("is_monthly_priced"),cle=num(str(q.get("cleaning_fee") or "")),dis=num(str(q.get("discount_amount") or "")),sub=num(str(q.get("nightly_subtotal") or "")),disub=num(str(q.get("discounted_subtotal") or "")),minn=int(r["minimum_nights"] or 0),rec=num(r["bedrooms"]),acc=num(r["accommodates"]),alc=r["neighbourhood_cleansed"],la=float(r["latitude"]),lo=float(r["longitude"]),pr=num(r["price"]),rev=int(r["number_of_reviews_ltm"] or 0),tipo=r["property_type"],host=r["calculated_host_listings_count"]))
print("cotizaciones",len(Q),"noches cotizadas:",collections.Counter(min(q["n"],60) for q in Q).most_common(12))
print("is_monthly_priced",collections.Counter(str(q["mon"]) for q in Q))
def res(nom,x):
    x=np.array(x)
    if len(x): print(f"{nom:46} n={len(x):5d} p10={np.percentile(x,10):7.0f} p25={np.percentile(x,25):7.0f} med={np.median(x):7.0f} p75={np.percentile(x,75):7.0f} p90={np.percentile(x,90):7.0f}")
for lo,hi in [(7,13),(14,27),(28,29),(30,31),(32,90),(91,400)]:
    x=[q for q in Q if lo<=q["n"]<=hi and q["rec"] in (1,2)]
    res(f"mensual equiv, noches {lo}-{hi}, 1-2 rec",[q["mes"] for q in x])
    if x: print("     razón cotización/ (precio*noches):",round(float(np.median([q["tot"]/(q["pr"]*q["n"]) for q in x if q["pr"]])),2),"| con limpieza:",round(float(np.mean([bool(q["cle"]) for q in x])),2))
L=[q for q in Q if q["n"]>=28 and q["n"]<=120 and q["rec"] in (1,2)]
print("\nmensuales (28-120 noches) por alcaldía")
for a,c in collections.Counter(q["alc"] for q in L).most_common():
    v=[q["mes"] for q in L if q["alc"]==a]
    print(f"  {a:26} n={c:3d} med={np.median(v):8.0f} p25={np.percentile(v,25):8.0f} p75={np.percentile(v,75):8.0f}")
print("por recámaras",{k:(len(v),int(np.median(v))) for k,v in ((k,[q['mes'] for q in Q if 28<=q['n']<=120 and q['rec']==k]) for k in (0,1,2,3)) if v})
json.dump(Q,open(SP+"/airbnb_cotizaciones.json","w"))
