"""Time-indexed frame layout. This module never derives measurements from images."""
import numpy as np, re
from pathlib import Path
from PIL import Image
from matplotlib.patches import Ellipse

def need(ok,msg):
    if not ok:raise ValueError(msg)
def validate(c):
    d=c['data'];idx=d['indices'];t=d['time'];v=d['values'];a,b=d['limits']
    need(a<b and len(t)==len(v)>4 and np.isfinite(t).all() and np.all(np.diff(t)>0),'time mismatch')
    need(len(idx)==4 and idx==sorted(set(idx)) and all(type(i)==int and 0<=i<len(t) for i in idx),'four distinct ordered frames')
    need(all(a<=x<=b for x in v) and d['unit'] in ('ms','s','min','h'),'measurement range or time unit')
    need(d['mode'] in ('phantom','registered'),'image origin')
    if d['mode']=='registered':
        need(len(d['files'])==4,'missing frame')
        dims=[]
        for f in d['files']:
            with Image.open(Path(c['_base'])/f) as im:dims.append(im.size);im.verify()
        need(len(set(dims))==1,'different image sizes')
    if d.get('forecast') is not None:
        z=d['forecast'];J=[j for j,x in enumerate(z) if x is not None]
        need(len(z)==len(t) and len(J)>=2 and J==list(range(J[0],len(t))) and all(a<=z[j]<=b for j in J),'forecast window')
def draw(fig,c):
    d=c['data'];s=c['style'];t=np.array(d['time']);v=np.array(d['values']);p,q=s['colors']
    for j,i in enumerate(d['indices']):
        ax=fig.add_axes([.102+j*.219,.582,.198,.215]);ax.set_axis_off()
        if d['mode']=='registered':
            with Image.open(Path(c['_base'])/d['files'][j]) as im:ax.imshow(im.convert('RGB'),gid='frame-'+str(j))
        else:
            x,y=np.meshgrid(np.linspace(-1,1,150),np.linspace(-.72,.72,108))
            f=.55+.10*np.cos(i*.64);a=np.exp(-((np.hypot((x-.04*np.sin(i))/f,y/(.68-f*.3))-1)/.13)**2)
            ax.imshow(a,cmap='magma',vmin=0,vmax=1,gid='frame-'+str(j))
        ax.set_title(f'{t[i]:g} {d["unit"]}',fontsize=7.7,pad=3,gid='time-'+str(j))
    ax=fig.add_axes([.107,.165,.853,.323])
    ax.set(xlim=(t[0],t[-1]),ylim=d['limits'],xlabel='Time ('+d['unit']+')',ylabel=d['measurement'])
    ax.plot(t,v,color=p,lw=s['stroke_pt'],label='Measured series',gid='signal')
    if d.get('forecast') is not None:
        J=[j for j,x in enumerate(d['forecast']) if x is not None]
        ax.plot(t[J],[d['forecast'][j] for j in J],ls='--',lw=s['stroke_pt'],c=q,gid='prediction',label='Prediction')
    I=d['indices']
    ax.scatter(t[I],v[I],c=p,s=20,edgecolor='white',lw=.55,zorder=4,gid='links',label='Shown frame')
    for i in I:ax.axvline(t[i],color='#8B9FA9',ls=':',lw=.58,zorder=0)
    ax.legend(loc='lower left',bbox_to_anchor=(0,1.0),ncol=3,borderaxespad=0,frameon=False)
    fig.text(.107,.026,'Geometric test frames / independent synthetic trace' if d['mode']=='phantom' else 'Provided frames and values / registration requires review',fontsize=6.6,color='#465A66')
def audit(c,root):
    d=c['data'];t=np.array(d['time']);v=np.array(d['values']);a,b=d['limits'];W,H=np.array([c['width_mm'],c['height_mm']])*72/25.4
    def coord(x,y):return np.column_stack((W*(.107+.853*(x-t[0])/(t[-1]-t[0])),H*(.835-.323*(y-a)/(b-a))))
    def group(k):return root.find(".//*[@id='"+k+"']")
    for j,i in enumerate(d['indices']):
        need(group('time-'+str(j)).find('{*}text').text==f'{t[i]:g} {d["unit"]}','frame timestamp')
        need(group('frame-'+str(j)) is not None,'missing image')
    for k,Y in [('signal',v),('prediction',d.get('forecast'))]:
        if Y is None:continue
        J=[i for i,x in enumerate(Y) if x is not None]
        path=group(k).find('{*}path').get('d')
        seen=np.array([float(x) for x in re.findall(r'[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?',path)]).reshape(-1,2)
        need(np.allclose(seen,coord(t[J],np.array([Y[i] for i in J])),atol=.002),'time trace coordinates')
    seen=[[float(e.get('x')),float(e.get('y'))] for e in group('links').iter() if e.tag.endswith('}use')]
    J=d['indices'];need(np.allclose(seen,coord(t[J],v[J]),atol=.002),'linked frame markers')
    return ['frame timestamps','measured and predicted line coordinates','frame-to-point alignment']

