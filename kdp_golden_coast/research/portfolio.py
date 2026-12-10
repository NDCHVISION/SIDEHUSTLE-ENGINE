import json
rows=json.load(open('rows.json'))
rk=sorted([r for r in rows if r['rank']!='-'],key=lambda r:r['rank'])
# launch queue: top 20 vol1, then vol2 of top 10 (0.8x), then vol3 of top 5 (0.65x)
q=[(r['name'],r['base'],r['royalty'],1.0) for r in rk[:20]]
q+=[(r['name']+' Vol 2',r['base'],r['royalty'],0.8) for r in rk[:10]]
q+=[(r['name']+' Vol 3',r['base'],r['royalty'],0.65) for r in rk[:5]]
months=['Jan 27','Feb 27','Mar 27','Apr 27','May 27','Jun 27','Jul 27','Aug 27','Sep 27','Oct 27','Nov 27','Dec 27']
PER_MONTH=5
ramp=[0.3,0.7]
launched=[]
out=[]
for m,mn in enumerate(months):
    for _ in range(PER_MONTH):
        if q: launched.append((m,)+q.pop(0))
    base=0;units=0
    for (lm,n,b,roy,f) in launched:
        age=m-lm
        w=ramp[age] if age<len(ramp) else 1.0
        u=b*f*w; units+=u; base+=u*roy
    out.append(dict(month=mn,titles=len(launched),units_base=round(units),cons=round(base*0.35),base=round(base),up=round(base*3)))
for o in out: print(o)
print('year base',sum(o['base'] for o in out),'cons',sum(o['cons'] for o in out),'up',sum(o['up'] for o in out))
json.dump(out,open('portfolio.json','w'))
