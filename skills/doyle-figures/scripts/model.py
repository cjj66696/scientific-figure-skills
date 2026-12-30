"""Load explicit topology, energies and geometry. All paths are relative to the JSON that names them."""
from pathlib import Path
import csv, hashlib, json, math, re
from collections import Counter
import numpy as np

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def save(p, data):
    Path(p).write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False)+'\n', encoding='utf8')

def number(x):
    x=float(x)
    require(math.isfinite(x), 'non-finite input')
    return x

def ident(s):
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]*",s), f'unsafe ID {s}')
    return s

def xyz(path):
    lines=path.read_text(encoding='utf-8-sig').strip().splitlines()
    rows=[r.split() for r in lines[2:] if r.strip()]
    require(len(rows)==int(lines[0])>0 and all(len(r)==4 for r in rows),'XYZ count or coordinate columns')
    return [r[0] for r in rows],np.array([[number(x) for x in r[1:]] for r in rows])

def rotate(ang):
    from math import cos,sin,radians
    a,b,c=map(radians,ang)
    X=np.array([[1,0,0],[0,cos(a),-sin(a)],[0,sin(a),cos(a)]])
    Y=np.array([[cos(b),0,sin(b)],[0,1,0],[-sin(b),0,cos(b)]])
    Z=np.array([[cos(c),-sin(c),0],[sin(c),cos(c),0],[0,0,1]])
    return Z@Y@X

class Model:
    def __init__(self,config):
        self.config=Path(config).resolve()
        self.inputs={}
        self.c=self.read(self.config.name)
        self.s=self.read(self.c['style'])
        s=self.s
        self.W=number(s['width_mm'])*72/25.4
        require(140<=s['width_mm']<=240 and 150<=s['dpi']<=1200,'width_mm or dpi out of range')
        require(all(number(s[k])>0 for k in s if k.endswith('_pt') and k!='dash_pt'),'nonpositive style')
        s.setdefault('forming_dash',[2.1,1.55])
        s.setdefault('breaking_dash',[1.0,1.8])
        for k in ('dash_pt','forming_dash','breaking_dash'):
            require(len(s[k])==2 and all(number(v)>0 for v in s[k]),'dash must give positive ink / gap lengths')
        require(s['forming_dash']!=s['breaking_dash'],'forming and breaking patterns must differ')
        self.colors=s['palettes'][self.c.get('palette',s['palette'])]
        require(len(set(self.colors))==2,'use two distinguishable path colors')
        self.outputs=self.c['outputs']
        require(self.outputs,'no outputs requested')
        for stem,kind in self.outputs.items():
            require(re.fullmatch('[0-9A-Za-z][0-9A-Za-z_-]*',stem) and kind in ('energy','geometry','mechanism','combined'),'bad output')
        want=set(self.outputs.values())
        if want & {'energy','geometry','combined'}: self.energy()
        if want & {'geometry','combined'}: self.geometry()
        if 'mechanism' in want:self.cycle()

    def path(self,name):
        p=(self.config.parent/name).resolve()
        self.inputs[name]=digest(p)
        return p

    def read(self,name):
        return json.loads(self.path(name).read_text(encoding='utf-8-sig'))

    def energy(self):
        e=self.e=self.c['energy']
        require(e['unit'] in ('kcal/mol','kJ/mol'),'unit must be kcal/mol or kJ/mol')
        self.lo,self.hi=map(number,e['limits'])
        require(self.hi>self.lo and all(self.lo<=number(t)<=self.hi for t in e['ticks']),'energy range')
        require(e['ticks']==sorted(set(e['ticks'])) and e['ticks'],'tick order')
        require(10<=number(e['level_pt'])<=70,'plateau length')
        self.states={}
        with self.path(e['csv']).open(encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                i=ident(row['id'])
                require(i not in self.states and row['label'].strip(),'duplicate state or missing label')
                require(row['kind'] in ('min','ts') and row['dock'] in ('above','below','split'),'kind or dock')
                v,x=number(row['G']),number(row['x'])
                require(self.lo<=v<=self.hi and 0<=x<=1,f'{i} outside plot limits')
                self.states[i]={**row,'x':x,'G':v}
        S=self.states
        require(len(set(s['label'] for s in S.values()))==len(S),'ambiguous state labels')
        ref=e['reference']
        if ref is None:require(e.get('reference_note','').strip(),'name the off-panel reference')
        else:require(ref in S and abs(S[ref]['G'])<1e-8,'reference must be zero')
        self.routes={}
        require(1<=len(e['paths'])<=2,'use one or two paths per panel')
        seen=set()
        for k,p in enumerate(e['paths']):
            seq=p['states']
            require(len(seq)>1 and set(seq)<=S.keys(),'unknown state in path')
            require(S[seq[0]]['kind']==S[seq[-1]]['kind']=='min','path endpoints must be minima')
            seen.update(seq)
            for a,b in zip(seq,seq[1:]):
                require((S[b]['x']-S[a]['x'])*(self.W-114)>e['level_pt']+2,'reversed or too close along x')
                require(not (S[b]['kind']==S[a]['kind']=='ts'),'adjacent TS labels require an intermediate')
                self.routes.setdefault((a,b),[]).append(k)
        require(seen==set(S),'unconnected states')
        self.barriers=[]
        for a,b in e['barriers']:
            require((a,b) in self.routes and S[a]['kind']=='min' and S[b]['kind']=='ts','local reference is not the preceding minimum')
            v=S[b]['G']-S[a]['G']
            require(v>=0 or e.get('allow_negative_barrier') is True,'negative barrier requires explicit review')
            self.barriers.append({'ref':a,'ts':b,'value':round(v,8)})
        require(len(set(x['ts'] for x in self.barriers))==len(self.barriers),'duplicate barriers')
        self.dd=None
        if e.get('difference'):
            a,b=e['difference']
            refs={x['ts']:x['ref'] for x in self.barriers}
            require(a!=b and a in refs and b in refs and refs[a]==refs[b],'difference requires a shared local reference')
            self.dd=round(S[b]['G']-S[a]['G'],8)
        self.y=lambda g: 51+(self.hi-g)*129/(self.hi-self.lo)
        self.x=lambda x: 72+(self.W-114)*x
        self.positions={i:(self.x(s['x']),self.y(s['G'])) for i,s in S.items()}

    def geometry(self):
        g=self.g=self.c['geometry']
        require(g['unit']=='angstrom' and number(g['scale_pt_A'])>0,'geometry unit/scale')
        self.geos=[]
        require(len(g['models'])==2 and len(set(m['id'] for m in g['models']))==2,'pair two distinct TS')
        for m in g['models']:
            i=m['id']
            require(i in self.states and self.states[i]['kind']=='ts','model not linked to TS')
            elements,R=xyz(self.path(m['file']))
            require(set(elements)<=self.s['atoms'].keys(),'add missing element colors')
            if self.geos:require(elements==self.geos[0]['atoms'],'atom order mismatch')
            used=set()
            pairs=[]
            for c in [{'pair':p,'kind':'bond'} for p in g['bonds']]+g['contacts']:
                a,b=c['pair']
                require(all(type(j)==int and 1<=j<=len(R) for j in (a,b)) and a!=b,'atom index out of bounds')
                key=tuple(sorted((a,b)))
                require(key not in used,'conflicting bond/contact pair');used.add(key)
                d=float(np.linalg.norm(R[a-1]-R[b-1]))
                require(d>0.1,'coincident atom pair')
                pairs.append({**c,'distance':d})
            require(g['contacts'] and all(c['kind'] in ('forming','breaking') for c in g['contacts']),'contact kind')
            Q=R@rotate(g['angles']).T
            Q[:,1]*=-1
            Q-=0.5*(Q.max(axis=0)+Q.min(axis=0))
            self.geos.append(dict(id=i,atoms=elements,coords=Q*g['scale_pt_A'],pairs=pairs))

    def cycle(self):
        m=self.m=self.read(self.c['mechanism'])
        ids=[ident(n['id']) for n in m['nodes']]
        require(len(set(ids))==len(ids)>1,'cycle node IDs')
        links=set()
        for a in m['edges']:
            u,v=a['from'],a['to']
            require(u in ids and v in ids and u!=v and (u,v) not in links,'invalid edge')
            require(a['kind'] in ('forward','reversible','proposed'),'arrow type')
            require(len(a['curve'])==4,'cubic curve requires four points')
            require(all(0<=number(x)<=510 and 0<=number(y)<=288 for x,y in a['curve']),'edge outside canvas')
            nodes={n['id']:n['xy'] for n in m['nodes']}
            for p,tag in [(a['curve'][0],u),(a['curve'][-1],v)]:
                require(min(ids,key=lambda k:math.dist(nodes[k],p))==tag,'arrow endpoint mismatched to node')
            links.add((u,v))
        cycle=m['cycle']
        require(len(set(cycle))==len(cycle)>=2 and all(t in links for t in zip(cycle,cycle[1:]+cycle[:1])),'cycle does not close')
        require(set(sum([list(x) for x in links],[]))==set(ids),'unconnected node')
