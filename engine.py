"""Probabilistic inventory planning; no external services."""
from datetime import date, timedelta
import math
import numpy as np


def number(x, name, lo=0, hi=1e9):
    try: v=float(x)
    except (ValueError, TypeError): raise ValueError(f'{name} invalide')
    if not math.isfinite(v) or not lo <= v <= hi: raise ValueError(f'{name} hors limites')
    return v


def integer(x, name, lo, hi):
    v=number(x,name,lo,hi)
    if v != int(v): raise ValueError(f'{name} doit être entier')
    return int(v)


def forecast(payload, simulations=1500):
    data=payload['data']; mid=payload['material']; today=date.fromisoformat(payload['today'])
    m=next((x for x in data['materials'] if x['id']==mid),None)
    if not m: raise ValueError('Matière inconnue')
    stock=number(m['stock'],'Stock'); safety=number(m['min'],'Stock de sécurité')
    h=integer(payload.get('horizon',21),'Horizon',7,42)
    lead_min=integer(payload.get('lead_min',2),'Délai minimum',1,30)
    lead_max=integer(payload.get('lead_max',4),'Délai maximum',lead_min,30)
    pack=number(payload.get('pack',1),'Conditionnement',.000001)
    price=number(payload.get('price',0),'Prix unitaire'); fee=number(payload.get('fee',0),'Frais de commande')
    holding=number(payload.get('holding',.02),'Coût de stockage par unité et jour')
    target=number(payload.get('target',95),'Niveau de service',50,99.9)/100
    demo=payload.get('demo') is True
    rng=np.random.default_rng(3917)
    past={}; ratios=[]
    for event in data['history']:
        if event['type'] not in ('production','loss'): continue
        day=date.fromisoformat(event['date'][:10]); age=(today-day).days
        if not 1<=age<=180: continue
        past.setdefault(day,0.)
        for item in event['items']:
            if item['id']!=mid: continue
            qty=number(item['qty'],'Historique'); past[day]+=qty
            expected=item.get('expected')
            if event['type']=='production' and expected is not None and number(expected,'Recette')>0:
                ratios.append(qty/float(expected))
    if demo:
        # Synthetic history independent of actual operations; only for demonstrations.
        base=max(stock/12,safety/3,pack)
        past={today-timedelta(days=i):float(max(0,rng.normal(base*(1.35 if (today-timedelta(days=i)).weekday()>=4 else .85),base*.24))) for i in range(1,85)}
        ratios=[1.03,1.02,1.07,1.04]
    observed=(today-min(past)).days if past else 0
    # Missing days are considered zero ONLY within the recording period.
    dates=[today-timedelta(days=i) for i in range(min(observed,84),0,-1)]
    values=np.array([past.get(d,0) for d in dates],dtype=float)
    reliable=observed>=14 and len(past)>=5
    demand=np.zeros((simulations,h))
    planned=np.zeros(h); incoming=np.zeros(h)
    recipes={r['id']:r for r in data['recipes']}
    factor=float(np.clip(np.median(ratios),.5,3)) if ratios else 1.
    for p in payload.get('plans',[]):
        day=integer(p['day'],'Jour de production',1,h); qty=number(p['qty'],'Quantité prévue')
        if p['recipe'] not in recipes: raise ValueError('Recette inconnue')
        planned[day-1]+=sum(number(i['qty'],'Ingrédient')*qty*factor for i in recipes[p['recipe']]['ingredients'] if i['id']==mid)
    for r in payload.get('receipts',[]):
        if r['material']!=mid: continue
        day=integer(r['day'],'Jour de réception',1,h); incoming[day-1]+=number(r['qty'],'Livraison')
    if reliable:
        # Empirical weekday bootstrap, weighted toward recent observations.
        weights=np.exp(np.linspace(-1.5,0,len(values)))
        for j in range(h):
            dow=(today+timedelta(days=j+1)).weekday()
            idx=np.array([i for i,d in enumerate(dates) if d.weekday()==dow],dtype=int)
            if len(idx)<4: idx=np.arange(len(values))
            demand[:,j]=rng.choice(values[idx],size=simulations,p=weights[idx]/weights[idx].sum())
    # Plans are included as a floor, not added to the forecast of total consumption.
    demand=np.maximum(demand,planned)
    base=stock+np.cumsum(incoming-demand,axis=1)
    def risk(paths, threshold=0): return float(np.mean(np.any(paths<threshold-1e-8,axis=1)))
    baseline=risk(base)
    baseline_safety=risk(base,safety)
    # One purchase, uncertain discrete uniform lead time; same draws for all candidate dates.
    delays=rng.integers(lead_min,lead_max+1,size=simulations)
    days=np.arange(1,h+1)
    allowed=1-target
    def evaluate(day,qty):
        arrival=day+delays
        paths=base+qty*(days[None,:]>=arrival[:,None])
        r=risk(paths); sr=risk(paths,safety)
        hold=float(np.maximum(paths,0).sum(axis=1).mean()*holding)
        cost=qty*price+(fee if qty>0 else 0)+hold
        return {'day':day if qty>0 else None,'qty':float(qty),'risk':r,'safety_risk':sr,'cost':float(cost),'arrival_min':day+lead_min if qty>0 else None,'arrival_max':day+lead_max if qty>0 else None},paths
    candidates=[]
    no,_=evaluate(0,0); candidates.append(no)
    for day in range(max(0,h-lead_min+1)):
        arrival=day+delays
        after=days[None,:]>=arrival[:,None]
        # Minimum quantity required in each scenario; failure before delivery is irreparable.
        need=np.maximum(0,np.max(np.where(after,-base,0),axis=1))
        pre=np.any((~after)&(base< -1e-8),axis=1)
        need[pre]=np.inf
        order=np.sort(need)
        pos=min(simulations-1,max(0,math.ceil(target*simulations)-1))
        required=order[pos]
        finite=order[np.isfinite(order)]
        if not np.isfinite(required):
            if not len(finite): continue
            required=finite[-1]
        qty=math.ceil(max(0,required-1e-9)/pack)*pack
        if qty>0:
            cand,_=evaluate(day,qty); candidates.append(cand)
    feasible=[x for x in candidates if x['risk']<=allowed+1e-9]
    # Among candidates satisfying target, minimize estimated purchase + holding cost.
    # If none can satisfy, minimize residual risk, then cost.
    key=lambda x:(x['cost'],x['qty'],-(x['day'] or 0))
    best=min(feasible,key=key) if feasible else min(candidates,key=lambda x:(x['risk'],*key(x)))
    _,updated=evaluate(best['day'] or 0,best['qty'])
    quant=lambda a,p: [round(float(x),4) for x in np.quantile(a,p,axis=0)]
    first=np.where(base< -1e-8,days[None,:],h+1).min(axis=1)
    first_hit=first[first<=h]
    return {'material':m['name'],'unit':m['unit'],'stock':stock,'safety':safety,'demo':demo,'reliable':bool(reliable),'observed_days':observed,'active_days':len(past),'simulations':simulations,'risk':baseline,'safety_risk':baseline_safety,'target':target,'recommended':best,'target_met':bool(feasible),'first_shortage_median':int(np.median(first_hit)) if len(first_hit) else None,'dates':[(today+timedelta(days=int(d))).isoformat() for d in days],'planned':planned.tolist(),'incoming':incoming.tolist(),'demand_mean':quant(demand,.5),'p10':quant(base,.1),'p50':quant(base,.5),'p90':quant(base,.9),'after_p50':quant(updated,.5),'method':'Bootstrap empirique par jour de semaine + MRP + simulation du délai + optimisation d’une commande','coverage_note':'Prévisions historiques désactivées si données insuffisantes ; les commandes confirmées constituent alors le seul besoin.' if not reliable else 'Les commandes confirmées forment un minimum de demande, sans double comptage. Les jours sans saisie sont supposés sans consommation.'}


def portfolio(payload):
    """Independent alternative horizons; do not add their order quantities."""
    data=payload['data']; materials=data['materials']
    if len(materials)>100: raise ValueError('Maximum 100 matières par analyse')
    settings=payload['settings']; results=[]
    for m in materials:
        row={'id':m['id'],'name':m['name'],'unit':m['unit'],'stock':m['stock'],'forecasts':{}}
        for h in (7,14,30):
            args={**settings[m['id']], 'data':data, 'material':m['id'], 'today':payload['today'], 'horizon':h, 'target':payload['target'], 'demo':payload.get('demo') is True}
            for k in ('plans','receipts'):
                args[k]=[x for x in payload.get(k,[]) if 1<=x['day']<=h]
            r=forecast(args); b=r['recommended']
            row['forecasts'][str(h)]={'risk':r['risk'],'residual':b['risk'],'qty':b['qty'],'day':b['day'],'arrival_min':b['arrival_min'],'arrival_max':b['arrival_max'],'target_met':r['target_met'],'reliable':r['reliable'],'observed_days':r['observed_days'],'first_shortage':r['first_shortage_median'],'purchase_cost':b['qty']*float(args['price'])+(float(args['fee']) if b['qty'] else 0),'confirmed':sum(r['planned'])}
        results.append(row)
    return {'demo':payload.get('demo') is True,'today':payload['today'],'rows':results}
