#!/usr/bin/env python3
"""Score held-out human preferences without dropping abstentions or averaging away defects."""
from __future__ import annotations
import argparse, json
from collections import Counter
from pathlib import Path

def read(p):
    path=Path(p); data=path.read_text()
    if len(data)>4_000_000:raise ValueError('Input exceeds 4 MB')
    objs=[json.loads(s) for s in data.splitlines() if s.strip()] if path.suffix=='.jsonl' else json.loads(data)
    return objs if isinstance(objs,list) else [objs]

def evaluate(labels,predictions,split='test'):
    human={}
    for x in labels:
        if x.get('label_origin')!='human' or x.get('split')!=split:continue
        k=x['pair_id']
        if k in human:raise ValueError(f'Duplicate human label for {k}: adjudicate before scoring')
        human[k]=x
    if not human:raise ValueError(f'No human labels in {split} split')
    model={}
    for x in predictions:
        k=x.get('pair_id')
        if not k or k in model:raise ValueError('Need one prediction per pair_id')
        model[k]=x
    c=Counter(); classes={}
    for k,row in human.items():
        y=str(row.get('winner')).lower()
        if y not in {'a','b','tie','abstain'}:raise ValueError(f'Invalid human winner for {k}')
        if y=='abstain':c['human_abstained']+=1;continue
        c['eligible']+=1
        col=classes.setdefault(row.get('product_class','unknown'),Counter());col['eligible']+=1
        pred=model.get(k,{})
        r=str(pred.get('winner','abstain')).lower()
        if r not in {'a','b','tie','abstain'}:raise ValueError(f'Invalid model winner for {k}')
        if r!='abstain':
            c['decided']+=1;col['decided']+=1
            if r==y:c['agree']+=1;col['agree']+=1
        else:c['model_abstained']+=1
        for side in ('a','b'):
            original=row.get('ship_'+side)
            if original is None:continue
            decision=(pred.get('shippable') or {}).get(side.upper(),'unknown')
            c['ship_total']+=1
            if decision=='unknown':c['ship_unknown']+=1
            elif decision in ('yes','no'):
                c['ship_decided']+=1
                if (decision=='yes')==original:c['ship_agree']+=1
                if decision=='yes' and original is False:c['false_ship']+=1
            else:raise ValueError(f'Invalid shippable decision for {k}')
    frac=lambda a,b:c[a]/c[b] if c[b] else None
    return {'split':split,'counts':dict(c),'preference_coverage':frac('decided','eligible'),'agreement_when_decided':frac('agree','decided'),'correct_over_all_eligible':frac('agree','eligible'),'ship_coverage':frac('ship_decided','ship_total'),'ship_agreement_when_decided':frac('ship_agree','ship_decided'),'by_product_class':{k:dict(v) for k,v in classes.items()},'qualification':'report only, not a production acceptance decision'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--labels',required=True);p.add_argument('--predictions',required=True);p.add_argument('--split',default='test',choices=['calibration','test'])
    a=p.parse_args()
    try:print(json.dumps(evaluate(read(a.labels),read(a.predictions),a.split),indent=2))
    except (OSError,ValueError,TypeError,KeyError) as e:p.exit(2,str(e)+'\n')
