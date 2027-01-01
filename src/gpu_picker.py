"""Bidirectional filters. Missing PCI values remain unknown, never placeholders for a specific device."""
from typing import NamedTuple
import re
U='Unknown'
class Card(NamedTuple):
    family:str
    variant:str
    memory:str
    dev:str
    sub:str

def capacity(family,variant):
    kind='Ti' if 'Ti' in variant else 'SUPER' if 'SUPER' in variant else ''
    if family=='RTX 2080':return [11 if kind=='Ti' else 8]
    if family=='RTX 4060':return [8,16] if kind=='Ti' else [8]
    if family=='GTX 1080':return [11 if kind=='Ti' else 8]
    if family=='GTX 1660':return [6]
    if family=='RTX 3060':return [6] if 'Mobile' in variant else ([8] if kind else [8,12])
    return []

def vendor_family(dev,name):
    if re.fullmatch('1002:[A-F0-9]{4}',dev):return 'AMD Radeon'
    if re.fullmatch('8086:[A-F0-9]{4}',dev):
        return 'Intel Arc' if re.search(r'\bArc\b',name,re.I) else 'Intel Graphics'
    return None

def records(models,boards):
    out={Card('AMD Radeon',v,U,U,U) for v in ('HD 7000','R7 200','R9 200','R9 300','RX 400','RX 470','RX 480','RX 500','RX 570','RX 580','RX 590','RX Vega','RX 5000','RX 6000','RX 7000','RX 9000')}
    out.update(Card("AMD Radeon",v,f"{n} GB",U,U) for v in ("RX 470","RX 480","RX 570","RX 580") for n in (4,8))
    out.update(Card("GeForce Legacy",v,U,U,U) for v in ("GeForce 4","GeForce FX","GeForce 6600","GeForce 7600","GeForce 8600","GeForce 9600"))
    out.update(Card('Intel Arc' ,v,U,U,U) for v in ('A-series','B-series'))
    out.update(Card('Intel Graphics',v,U,U,U) for v in (U,'HD','UHD','Iris','Iris Xe'))
    for dev,name in models.items():
        label=vendor_family(dev,name)
        if label:
            for sub in set(boards.get(dev,()))|{U}:out.add(Card(label,U,U,dev,sub))
            continue
        if not re.fullmatch('[A-F0-9]{4}',dev):continue
        family=' '.join(name.split()[:2])
        tail=name[len(family):].strip().replace('Super','SUPER')
        mem=re.search(r'(\d+)GB',tail)
        suffix=re.sub(r'\d+GB|Laptop GPU|Max-Q','',tail).strip()
        if family.startswith('CMP'):platforms=['Desktop']
        elif dev in ('1E90','1ED0','1E93','1ED3'):platforms=['Mobile','Max-Q']
        elif 'Laptop' in tail:platforms=['Mobile']
        elif family in ('RTX 2080','RTX 4060','GTX 1060'):platforms=['Desktop']
        else:platforms=['Default']
        subs=set(boards.get(dev,()))
        mq=set()
        for code,label in models.items():
            if code.startswith(dev+':'):
                _,v,d=code.split(':')
                subs.add(d+v)
                if 'Max-Q' in label:mq.add(d+v)
        for sub in sorted(subs|mq|{U}):
            for form in (['Max-Q'] if sub in mq and 'Max-Q' in platforms else platforms):
                variant=(suffix+' · ' if suffix else '')+form
                sizes=[int(mem[1])] if mem else capacity(family,variant)
                for size in sizes or [None]:
                    out.add(Card(family,variant,f'{size} GB' if size else U,dev,sub))
    return sorted(out)

def choose(rows,selected,idx,value):
    vals=list(selected)
    keep=set(range(idx))
    if idx==3 and value==U:keep={0,1,2}
    if idx==4 and value==U:keep={0,1,2,3}
    vals=[v if i in keep else U for i,v in enumerate(vals)]
    vals[idx]=value or U
    matches=[r for r in rows if all(v==U or v==r[i] for i,v in enumerate(vals))]
    if not matches:raise ValueError('This combination is not in the GPU catalogue.')
    if idx>=1 and value!=U:
        for i in range(4):
            options={r[i] for r in matches}
            if len(options)==1:vals[i]=options.pop()
    return Card(*vals)

class Filters:
    def __init__(self,rows,initial=None):
        self.rows=rows
        self.pins={i:v for i,v in enumerate(initial or ()) if v!=U}

    def eligible(self,index):
        result=self.rows
        for i,value in self.pins.items():
            if i==index:break
            result=[r for r in result if r[i]==value]
        return result

    def values(self,index):
        return [U,*sorted({r[index] for r in self.eligible(index)}-{U})]

    def set(self,index,value):
        if value not in self.values(index):raise ValueError('No suitable combination in the catalogue')
        if index in self.pins:
            self.pins=dict(list(self.pins.items())[:list(self.pins).index(index)])
        if value!=U:self.pins[index]=value
        eligible=self.eligible(None)
        result=[]
        for i in range(5):
            possible={r[i] for r in eligible}
            infer=i<3 or (i==3 and 4 in self.pins)
            result.append(self.pins.get(i,next(iter(possible)) if infer and len(possible)==1 and i!=index else U))
        return Card(*result)


def check_card(rows,card):
    if card.family==U or (card.dev==U and card.sub!=U):raise ValueError('Select model or unique DEV')
    if not any(all(v==U or r[i]==v for i,v in enumerate(card)) for r in rows):
        raise ValueError('GPU data contradict each other')
    return card

def restore_card(rows,parts,val):
    if parts[0]==U:
        c=Card(parts[1],U,U,U,U)
    else:
        c=choose(rows,Card(*([U]*5)),3,parts[0])
        if len(parts)==3:c=choose(rows,c,4,parts[2])
    variant=val.get('variant',c.variant)
    if (variant=='Mobile' and c.variant=='Max-Q' and c.dev=='1E90' and
            val.get('gpu','').startswith('1E90 | RTX 2080 with Max-Q Design | ')):
        variant='Max-Q'
    return check_card(rows,c._replace(variant=variant,memory=val.get('vram',c.memory)))
