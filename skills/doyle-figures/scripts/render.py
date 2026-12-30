"""Draw publication-size vector artwork. No GUI, network access or user-specific fonts required."""
import os, sys, argparse, math, platform, json, datetime
os.environ['SOURCE_DATE_EPOCH']='946684800'
os.environ['MPLBACKEND']='Agg'
from pathlib import Path
import matplotlib as mpl
from matplotlib import pyplot as plt, patches, colors, font_manager
from matplotlib.path import Path as MP
import numpy as np
import PIL, pymupdf
from model import Model, require, save, digest

mpl.rcParams.update({'pdf.fonttype':42,'svg.fonttype':'none','svg.hashsalt':'energy-1',
                     'path.simplify':False,'text.parse_math':False,'axes.unicode_minus':True,
                     'savefig.bbox':None,'savefig.transparent':False,'lines.scale_dashes':False})
def fmt(v):
    return f'{v:+.1f}'.replace('-','−') if abs(v)>0.000001 else '0.0'

def mix(col,weight,other='#FFFFFF'):
    return np.array(colors.to_rgb(col))*weight+np.array(colors.to_rgb(other))*(1-weight)

class Page:
    def __init__(self,m,kind):
        self.m=m; self.s=s=m.s; self.W=W=m.W; self.kind=kind
        self.H=H={'energy':256,'geometry':234,'combined':483,'mechanism':302}[kind]
        self.fig=plt.figure(figsize=(W/72,H/72),dpi=144,facecolor='white')
        self.ax=self.fig.add_axes([0,0,1,1],xlim=(0,W),ylim=(H,0),frameon=False)
        self.ax.set_axis_off()
        self.ink=s['ink'];self.quiet=s['quiet'];self.rule=s['rule'];self.pal=m.colors
        self.sm=s['small_pt'];self.body=s['body_pt'];self.texts=[];self.y0=0
        self.layer=1
        if kind in ('energy','combined'):self.profile()
        if kind=='combined':
            self.y0=245
            self.line([(9,0),(W-9,0)],self.rule,s['rule_pt'])
        if kind in ('geometry','combined'):self.transition()
        if kind=='mechanism':self.cycle()

    def order(self):
        self.layer+=1
        return self.layer

    def label(self,x,y,t,size=None,c=None,b=False,ha='center',id=None,angle=0):
        z=self.ax.text(x,self.y0+y,t,fontsize=size or self.body,color=c or self.ink,
            weight='bold' if b else 'normal',ha=ha,va='center',rotation=angle,
            gid=id,zorder=self.order(),clip_on=False)
        self.texts.append(z)

    def line(self,points,c=None,w=None,ds=None,id=None,rounds=False):
        x,y=np.array(points).T
        self.ax.plot(x,y+self.y0,color=c or self.ink,lw=w or self.s['rule_pt'],gid=id,
            ls=(0,ds) if ds else '-',solid_capstyle='round' if rounds else 'butt',
            zorder=self.order(),clip_on=False)
    def disc(self,x,y,r,fc,edge='none',w=0,id=None):
        self.ax.add_patch(patches.Circle((x,self.y0+y),r,facecolor=fc,edgecolor=edge,
            linewidth=w,gid=id,zorder=self.order(),clip_on=False))
    def header(self,t,letter):
        self.label(10,14,letter,self.s['panel_pt'],b=True,ha='left')
        self.label(26,14,t,self.s['title_pt'],b=True,ha='left')
    def legend(self,names):
        x=self.W-11
        for k,txt in reversed(list(enumerate(names))):
            self.label(x,14,txt,self.sm,c=self.pal[k],b=True,ha='right')
            x-=max(len(txt)*self.sm*.64,28)+6
            self.line([(x-17,14),(x,14)],self.pal[k],1.12,self.s['dash_pt'] if k else None)
            x-=32
    def profile(self):
        m=self.m;e=m.e;s=self.s;S=m.states;W=self.W
        self.header(e['title'],'a')
        self.legend([p['name'] for p in e['paths']])
        self.line([(36,30),(36,201),(W-12,201)],self.quiet,s.get('axis_pt',.58))
        self.label(10,111,'ΔG  ('+e['unit']+')',self.body,angle=90)
        for t in e['ticks']:
            self.line([(33,m.y(t)),(36,m.y(t))],self.quiet,.55)
            self.label(30,m.y(t),str(t).replace('-','−'),self.sm,self.quiet,ha='right')
            if t==0:self.line([(36,m.y(0)),(W-12,m.y(0))],self.rule,.45,[1.2,2.5])
        h=e['level_pt']/2
        for (a,b),which in m.routes.items():
            x,y=m.positions[a];u,v=m.positions[b]
            self.line([(x+h,y),(u-h,v)],self.ink if len(which)>1 else self.pal[which[0]],
                      s['connector_pt'],s['dash_pt'] if which==[1] else None,'edge-'+a+'-'+b)
        for i,r in S.items():
            x,y=m.positions[i]
            self.line([(x-h,y),(x+h,y)],self.ink,s['plateau_pt'],id='level-'+i)
            used=[j for j,path in enumerate(e['paths']) if i in path['states']]
            col=self.pal[used[0]] if len(used)==1 else self.ink
            off={'above':(-15.6,-6.2),'below':(6.2,15.6),'split':(7,-7)}[r['dock']]
            self.label(x,y+off[0],r['label'],self.sm,col,True,id='state-'+i)
            self.label(x,y+off[1],fmt(r['G']),self.sm,id='energy-'+i)
        self.label(10,217,'ΔG‡',self.body,b=True,ha='left')
        cells=[]
        for k,r in enumerate(m.barriers):
            a,b,v=r['ref'],r['ts'],r['value']
            tag=S[a]['label']+' → '+S[b]['label']
            cells.append((tag,f'{v:.1f}',self.pal[m.routes[a,b][0]],'barrier-'+b))
        if m.dd is not None:
            a,b=e['difference']
            cells.append(('ΔΔG‡  '+S[b]['label']+' − '+S[a]['label'],fmt(m.dd),self.ink,'difference'))
        for k,(t,v,c,gid) in enumerate(cells):
            u=37+(W-44)*(k+.5)/len(cells)
            self.label(u,213,t,self.sm,self.quiet)
            self.label(u,225,v,self.body,c,True,id=gid)
        if self.kind!='combined':
            txt=e['credit']
            self.label(10,244,txt,self.sm,self.quiet,ha='left')
            if e.get('reference_note'):self.label(W-10,244,e['reference_note'],self.sm,self.quiet,ha='right')
    def ball(self,x,y,r,col,tag):
        self.disc(x,y,r,col,mix(col,.62,'black'),.45,tag)
        for j in range(1,9):
            self.disc(x-j*r*.036,y-j*r*.044,r*(1-j*.11),mix(col,1-.58*(j/8)**2))
    def transition(self):
        m=self.m;g=m.g;W=m.W
        self.header(g['title'],'b' if self.kind=='combined' else 'a')
        elements=m.geos[0]['atoms']
        for j,a in enumerate(dict.fromkeys(elements)):
            x=W-109+j*27
            self.disc(x,14,3.4,self.s['atoms'][a],self.quiet,.35)
            self.label(x+7,14,a,self.sm,ha='left')
        mid=W/2
        self.line([(mid,32),(mid,209)],self.rule,.5)
        for k,geo in enumerate(m.geos):
            i=geo['id'];r=m.states[i];col=self.pal[next(n for n,p in enumerate(m.e['paths']) if i in p['states'])]
            cx=W*(.25+.5*k);x0=cx-W*.25+11;x1=cx+W*.25-11
            self.line([(x0,30),(x1,30)],col,.9,self.s['dash_pt'] if col==self.pal[1] else None)
            self.label(x0,42,r['label'],self.s['title_pt'],col,True,'left',id='model-'+i)
            self.label(x1,42,'ΔG = '+fmt(r['G'])+' '+m.e['unit'],self.sm,self.quiet,ha='right')
            Q=geo['coords']+[cx,125,0]
            radii=[2.95 if a=='H' else 6.4 if a in ['Ni','Pd','Cl','Br'] else 5.0 for a in elements]
            require(all(x0+r<x<x1-r and 50+r<y<202-r for (x,y,z),r in zip(Q,radii)),i+' outside TS frame, reduce scale_pt_A')
            events=[];labs=[]
            for n,pair in enumerate(geo['pairs']):
                a,b=pair['pair'];x,y,z=Q[a-1];u,v,w=Q[b-1]
                if pair['kind']=='bond':
                    events.append(((z+w)*.5,'stick',(x,y,u,v)))
                else:
                    tag=f'{i}-{a}-{b}'
                    forming=pair['kind']=='forming'
                    self.line([(x,y),(u,v)],col if forming else self.ink,self.s.get('contact_pt',1.12),
                              self.s[pair['kind']+'_dash'],id='contact-'+tag)
                    dx,dy=pair['offset']
                    labs.append(((x+u)/2+dx,(y+v)/2+dy,f"{pair['distance']:.2f}",self.sm,col if forming else self.ink,True,'center','distance-'+tag))
            for j,((x,y,z),a,radius) in enumerate(zip(Q,elements,radii)):
                events.append((z+.12,'ball',(x,y,radius,self.s['atoms'][a],f'atom-{i}-{j+1}')))
            for _,kind,p in sorted(events,key=lambda it:it[0]):
                if kind=='ball':self.ball(*p)
                else:
                    x,y,u,v=p
                    a=(x+.12*(u-x),y+.12*(v-y));b=(u-.12*(u-x),v-.12*(v-y))
                    self.line([a,b],'#66717C',2.35,rounds=True)
                    self.line([a,b],'#B7C4CE',1.15,rounds=True)
            for args in labs:self.label(*args)
        for j,c in enumerate(g['contacts']):
            a,b=c['pair'];tag=elements[a-1]+str(a)+'···'+elements[b-1]+str(b)
            x=mid+(j-(len(g['contacts'])-1)/2)*112
            self.line([(x-49,209),(x-32,209)],self.ink,self.s.get('contact_pt',1.12),self.s[c['kind']+'_dash'])
            self.label(x-26,209,c['kind'].capitalize()+'   '+tag,self.sm,ha='left')
        credit=g['credit']
        if self.kind=='combined' and m.c.get('illustrative'):
            credit='Synthetic example  ·  invented energies and geometry  ·  distances in Å'
        self.label(10,225,credit,self.sm,self.quiet,ha='left')
    def cycle(self):
        m=self.m;M=m.m;s=self.s;scale=self.W/510
        self.header(M['title'],'a')
        cols=[self.ink,*self.pal]
        def curve(pts,typ,id):
            Q=np.array(pts,float)*[scale,1];a,b=Q[0],Q[-1]
            def trace(Q,tag):
                self.ax.add_patch(patches.PathPatch(MP(Q,[1,4,4,4]),fc='none',ec=self.ink,lw=s.get('arrow_pt',.78),
                          ls=(0,s['dash_pt']) if typ=='proposed' else '-',gid=tag,zorder=self.order()))
                u=Q[-1]-Q[-2];u/=np.linalg.norm(u);v=np.array([-u[1],u[0]])
                tip=Q[-1]
                self.ax.add_patch(patches.Polygon([tip,tip-7*u+1.85*v,tip-5.4*u,tip-7*u-1.85*v],color=self.ink,lw=.3,gid=tag+'-head',zorder=self.order()))
            if typ=='reversible':
                dx,dy=b-a;v=np.array([-dy,dx])*1.65/np.linalg.norm(b-a)
                trace(Q+v,id);trace(Q[::-1]-v,id+'-reverse')
            else:trace(Q,id)
        def phenyl(cx,cy,theta):
            points=[np.array([cx+13*math.cos(theta+j*math.pi/3),cy+13*math.sin(theta+j*math.pi/3)]) for j in range(6)]
            self.line(points+[points[0]],cols[1],s['bond_pt'])
            for j in (0,2,4):
                self.line([.78*points[k]+.22*np.array([cx,cy]) for k in (j,j+1)],cols[1],s['bond_pt']*.88)
        for e in M['edges']:
            curve(e['curve'],e['kind'],'step-'+e['from']+'-'+e['to'])
            x,y=e['at'];self.label(x*scale,y,e['label'],self.body,self.quiet)
        for n in M['nodes']:
            x,y=n['xy'];x*=scale
            self.label(x,y,n['label'],9.1,b=True,id='species-'+n['id'])
            self.label(x,y+18,n['code'],self.sm,self.quiet,True)
            for dx,dy,t,k in n['fragments']:
                theta=math.atan2(dy,dx);vec=np.array([math.cos(theta),math.sin(theta)])
                q=np.array([x,y]);end=q+[dx,dy]
                self.line([q+8.6*vec,end-(13 if t=='Ph' else 7.8)*vec],cols[k],s['bond_pt'])
                if t=='Ph':phenyl(*end,theta)
                else:self.label(*end,t,8.25,cols[k],True)
        for j,b in enumerate(M.get('branches',[])):
            require(b['kind'] in ('in','out'),'branch kind')
            curve(b['curve'],'forward','branch-'+str(j))
            x,y=b['xy'];x*=scale
            if 'ring' in b:
                phenyl(x,y,0);self.line([(x+13,y),(x+26,y)],cols[b['color']],s['bond_pt'])
                self.label(x+34,y,b['ring'],8.4,cols[b['color']],True)
            else:self.label(x,y,b['text'],8.4,cols[b['color']],True)
        for t in M.get('notes',[]):
            x,y=t['at'];self.label(x*scale,y,t['text'],self.body,self.quiet,t.get('bold',False))
        self.label(10,292,M['credit'],self.sm,self.quiet,ha='left')
    def export(self,out,stem):
        self.fig.canvas.draw()
        labels=[]
        for z in self.texts:
            x0,y0,x1,y1=z.get_window_extent().extents*72/self.fig.dpi
            labels.append({'text':z.get_text(),'box':[round(float(n),2) for n in (x0,self.H-y1,x1,self.H-y0)]})
        files={}
        for ext in ['svg','pdf','png']:
            p=out/(stem+'.'+ext)
            self.fig.savefig(p,dpi=self.s['dpi'],facecolor='white',format=ext)
            files[p.name]=digest(p)
        plt.close(self.fig)
        return {'kind':self.kind,'pt':[self.W,self.H],'files':files,'labels':labels}

def run(config,out):
    m=Model(config);out=Path(out)
    out.mkdir(exist_ok=True,parents=True)
    mpl.rcParams['font.family']=[m.s['font']]
    family=font_manager.findfont(m.s['font'],fallback_to_default=False)
    result={'schema':1,'config':m.config.name,'inputs':m.inputs,'dpi':m.s['dpi'],
        'software':{'python':platform.python_version(),'matplotlib':mpl.__version__,'numpy':np.__version__,'pillow':PIL.__version__,'pymupdf':pymupdf.__version__},
        'font_file':Path(family).name,'font_sha256':digest(family),'pages':{}}
    if hasattr(m,'e'):result.update(barriers=m.barriers,difference=m.dd)
    for stem,kind in m.outputs.items():
        result['pages'][stem]=Page(m,kind).export(out,stem)
    save(out/(m.config.stem+'.manifest.json'),result)
    print(f'Rendered {len(m.outputs)} pages in {out}')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--config',required=True);p.add_argument('--out',required=True)
    args=p.parse_args()
    run(args.config,args.out)
