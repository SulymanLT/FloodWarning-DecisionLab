if not __debug__:
    raise RuntimeError("Run without -O so data integrity checks remain active.")

import csv, datetime as dt, hashlib, json, math, statistics, time
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

sites=('01646500','03036500','03290500','03335500')
years=range(2015,2025)
endpoint='https://api.waterdata.usgs.gov/ogcapi/v0/collections/daily/items'
D=dt.timedelta(days=2)
def fetch(task):
    s,y=task
    query={'monitoring_location_id':'USGS-'+s,'parameter_code':'00060','statistic_id':'00003','time':f'{y}-01-01/{y}-12-31','limit':500}
    url=endpoint+'?'+urlencode(query)
    for n in range(3):
        try:
            with urlopen(Request(url,headers={'Accept':'application/geo+json','User-Agent':'USGS-research-replay/1.0'}),timeout=35) as f:
                raw=f.read()
                break
        except OSError:
            if n==2: raise
            time.sleep(2**n)
    obj=json.loads(raw)
    assert not any(l.get('rel')=='next' for l in obj['links']),url
    rows={}
    for f in obj['features']:
        p=f['properties']; d=dt.date.fromisoformat(p['time'])
        assert d.year==y and p['monitoring_location_id']=='USGS-'+s and p['parameter_code']=='00060' and p['statistic_id']=='00003' and p['unit_of_measure']=='ft^3/s',p
        if p['approval_status']!='Approved' or p['value'] is None: continue
        v=float(p['value'])
        if not math.isfinite(v) or v<0: continue
        if d in rows and rows[d]!=v: raise ValueError(f'Conflicting duplicates: {s} {d}')
        rows[d]=v
    assert len(rows)>=320,(s,y,len(rows))
    norm=json.dumps({d.isoformat():rows[d] for d in sorted(rows)},separators=(',',':')).encode()
    return s,y,rows,{'site':s,'year':y,'url':url,'count':len(rows),'response_sha256':hashlib.sha256(raw).hexdigest(),'values_sha256':hashlib.sha256(norm).hexdigest()}
def quantile(x,q):
    x=sorted(x); loc=(len(x)-1)*Fraction(str(q)); low=int(loc)
    return float(Fraction(str(x[low]))+(loc-low)*(Fraction(str(x[min(low+1,len(x)-1)]))-Fraction(str(x[low]))))
def smooth(h,p): return (sum(h)+10*p)/(len(h)+10)
def fit(rows):
    train={d:v for d,v in rows.items() if d.year<2020}
    q=quantile(train.values(),.95)
    cuts=[quantile(train.values(),p) for p in [.25,.5,.75,.9,.95,.99]]
    p=statistics.mean(v>q for v in train.values())
    m=[[] for _ in range(12)]; b=[[] for _ in range(7)]
    for d,v in train.items():
        m[d.month-1].append(v>q)
        if d-D in train: b[sum(train[d-D]>c for c in cuts)].append(v>q)
    return q,cuts,[smooth(x,p) for x in m],[smooth(x,p) for x in b]
def run(rows):
    models={s:fit(rows[s]) for s in sites}
    support=sorted(d for d in rows[sites[0]] if d.year>=2020 and all(d in rows[s] and d-D in rows[s] for s in sites))
    panel=[]
    for d in support:
        obs={}; monthly={}; lag={}
        for s,(q,cuts,m,b) in models.items():
            obs[s]=rows[s][d]>q; monthly[s]=m[d.month-1]
            lag[s]=b[sum(rows[s][d-D]>c for c in cuts)]
        panel.append((d,obs,monthly,lag))
    results=[]
    for cost in [.10,.25,.50]:
        for k in [1,2]:
            sums={}
            for j,name in enumerate(['monthly','lag_bin','no_action','hindsight']):
                rec=[]
                for d,obs,m,lag in panel:
                    scores=(m,lag,{},obs)[j]; take=sorted((s for s in scores if scores[s]>cost),key=lambda s:(-scores[s],s))[:k]
                    hits=sum(obs[s] for s in take)
                    rec.append((d.year,len(take),hits,sum(obs.values())+cost*len(take)-hits))
                sums[name]=rec
            for name,rec in sums.items():
                total=sum(x[3] for x in rec)
                assert total+1e-10>=sum(x[3] for x in sums['hindsight'])
                results.append({'policy':name,'cost_ratio':cost,'capacity':k,'starts':sum(x[1] for x in rec),'hits':sum(x[2] for x in rec),'mean_loss_per_site_day':total/(len(panel)*len(sites))})
            for name in ['monthly','lag_bin']:
                by_k=[r for r in results if r['policy']==name and r['cost_ratio']==cost]
                if k==2:
                    x,y=by_k
                    assert math.isclose(y['mean_loss_per_site_day']-x['mean_loss_per_site_day'],(cost*(y['starts']-x['starts'])-(y['hits']-x['hits']))/(len(panel)*len(sites)),abs_tol=1e-12)
            delta=[(x[0],x[3]-y[3]) for x,y in zip(sums['monthly'],sums['lag_bin'])]
            for omit in [None,*range(2020,2025)]:
                sub=[v for y,v in delta if y!=omit]
                results.append({'policy':'monthly_minus_lag','cost_ratio':cost,'capacity':k,'omitted_year':omit,'mean_loss_per_site_day':statistics.mean(sub)/len(sites)})
    return {'days':len(panel),'event_site_days':sum(sum(obs.values()) for _,obs,_,_ in panel),
            'event_days':sum(any(obs.values()) for _,obs,_,_ in panel),'concurrent_days':sum(sum(obs.values())>=2 for _,obs,_,_ in panel),
            'site_event_counts':{s:sum(obs[s] for _,obs,_,_ in panel) for s in sites},
            'thresholds_cfs':{s:models[s][0] for s in sites},'results':results}
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--out-dir',type=Path,required=True)
    args=parser.parse_args()
    rows={s:{} for s in sites}; provenance=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for s,y,data,prov in pool.map(fetch,((s,y) for s in sites for y in years)):
            rows[s].update(data); provenance.append(prov)
    result=run(rows)
    args.out_dir.mkdir(parents=True,exist_ok=True)
    for name,payload in [('results',result),('source_receipt',provenance)]:
        (args.out_dir/(name+'.json')).write_text(json.dumps(payload,indent=2,sort_keys=True)+'\n')
    print(f"{result['days']} shared dates, {result['event_site_days']} observed event site-days, {result['concurrent_days']} concurrent event days")
