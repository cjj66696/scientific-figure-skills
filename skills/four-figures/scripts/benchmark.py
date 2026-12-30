"""Charts for comparing predictions, effort and alternatives. Numerical data live in the config."""
import numpy as np
import matplotlib.pyplot as plt
import re
from matplotlib.patches import Rectangle,FancyArrowPatch
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D

def req(x,s):
    if not x: raise ValueError(s)
def arr(x):
    z=np.asarray(x,dtype=float)
    req(z.size and np.all(np.isfinite(z)),'missing/nonfinite values')
    return z
def uniq(x):req(len(set(x))==len(x)>0,'duplicate or empty keys')
def validate(c):
    k=c['method'];d=c['data'];s=c['style']
    req(len(set(s['colors']))==3 and s['stroke_pt']>0 and s['label_pt']>0,'style')
    if 'limits' in d:
        lim=arr(d['limits'])
        req(len(lim)==(4 if k in ('curve','parity','front','space') else 2) and all(b>a for a,b in lim.reshape(-1,2)),'invalid axis limits')
    if 'series' in d:
        req(1<=len(d['series'])<=3,'1–3 series');uniq([x['name'] for x in d['series']])
    if k=='space':
        a,b,p,q=lim
        uniq([v[0] for v in d['items']]);uniq(d['families'])
        req(1<=len(d['families'])<=3,'family count')
        for key,group,x,y,pick in d['items']:
            req(group in d['families'] and a<=x<=b and p<=y<=q and isinstance(pick,bool),'candidate record')
        req(all(any(v[1]==g for v in d['items']) for g in d['families']),'empty family')
    elif k in ('parity','curve','front'):
        a,b,p,q=lim
        if k=='parity':req(a==p and b==q,'parity needs identical axes')
        if k=='front':
            z=arr(d['points']);req(z.ndim==2 and z.shape[1]==2 and len(d['directions'])==2 and set(d['directions'])<={'min','max'},'two directions required')
            pairs=[z.T]
        else:pairs=[(arr(d['x'] if k=='curve' else g['x']),arr(g['y'])) for g in d['series']]
        for x,y in pairs:
            req(len(x)==len(y) and all((a<=x)&(x<=b)) and all((p<=y)&(y<=q)),'off-axis or unmatched data')
            if k=='curve':req(all(np.diff(x)>0),'budget order')
    elif k=='hist':
        edges=arr(d['edges']);req(all(np.diff(edges)>0) and len(edges)>1,'bins')
        for g in d['series']:
            x=arr(g['values']);req(all((edges[0]<=x)&(x<=edges[-1])),'out-of-bin input')
    elif k in ('bars','interval'):
        v=arr(d['values']);uniq(d['labels']);req(len(v)==len(d['labels']) and v.min()>=lim[0] and v.max()<=lim[1],'labels or values')
        if k=='interval':
            a,b=arr(d['lower']),arr(d['upper'])
            req(len(a)==len(b)==len(v) and all((a<=v)&(v<=b)) and min(a)>=lim[0] and max(b)<=lim[1],'interval bounds')
        else:req(lim[0]<=0<=lim[1],'bar baseline')
    elif k in ('heat','table'):
        uniq(d['columns'])
        if k=='heat':
            uniq(d['rows']);z=np.array(d['matrix'],dtype=float)
            req(z.shape==(len(d['rows']),len(d['columns'])) and np.nanmin(z)>=lim[0] and np.nanmax(z)<=lim[1],'matrix dimensions/range')
            for a,b in d['imputed']:req(0<=a<z.shape[0] and 0<=b<z.shape[1] and np.isfinite(z[a,b]),'imputed cell')
        else:
            uniq([r[0] for r in d['rows']]);req(all(len(r)==len(d['columns']) and r[0] for r in d['rows']),'table keys')
    elif k=='acquisition':
        X,Y,S,U=[arr(d[t]) for t in ['x','mean','sd','utility']]
        req(len(X)==len(Y)==len(S)==len(U) and all(np.diff(X)>0) and min(S)>=0,'posterior series')
        uniq(d['observed'])
        req(len(d['observed'])==len(arr(d['observed_y']))<len(X) and all(isinstance(i,int) and 0<=i<len(X) for i in d['observed']),'indices')
    elif k=='schedule':
        uniq(d['lanes']);req(0<d['cut']<d['horizon'] and d['unit']=='h','hours and decision time')
        for j,a,b,n in d['tasks']:
            req(type(j)==int and 0<=j<len(d['lanes']) and 0<=a<b<=d['horizon'] and type(n)==int and n>0,'invalid resource record')
        for i in range(len(d['lanes'])):
            g=sorted(r[1:3] for r in d['tasks'] if r[0]==i);req(g and all(x[1]<=y[0] for x,y in zip(g,g[1:])),'overlapping work')
    elif k=='flow':
        uniq(d['nodes']);req(2<=len(d['nodes'])==len(d['notes'])<=6,'flow stages')
    elif k=='schema':
        req(len(d['labels'])==3 and len(d['middle'])==4 and len(arr(d['left']))==len(arr(d['right'])),'sketch topology')
    else:raise KeyError(k)
def nondominated(d):
    z=np.array(d['points'])*np.array([1 if v=='max' else -1 for v in d['directions']])
    return [i for i,a in enumerate(z) if not np.any(np.all(z>=a,axis=1)&np.any(z>a,axis=1))]
def topt(d):
    return max((i for i in range(len(d['x'])) if i not in d['observed']),key=lambda i:d['utility'][i])
def ledger(d):
    return sum(max(0,min(b,d['cut'])-a)*n for j,a,b,n in d['tasks'])
def matrix_text(d,r,j):
    a=d['matrix'][r][j]
    return 'NA' if a is None else f'{a:.{d.get("decimals",1)}f}'+('*' if [r,j] in d['imputed'] else '')
def axes_box(c):
    w,h=c['width_mm'],c['height_mm'];k=c['method']
    if k in ('parity','curve'):
        ratio=1 if k=='parity' else 4/3
        v=min(h*.635,(w-37)/ratio);u=v*ratio
        return [.53-u/(2*w),.165,u/w,v/h]
    if k=='heat':return [.135,.197,.67,.607]
    if k=='schedule':return [.145,.205,.79,.50]
    return [.165,.178,.77,.604]
def legend(ax,**kw):
    ax.legend(loc='lower left',bbox_to_anchor=(0,1.016),frameon=False,ncol=3,borderaxespad=0,handlelength=1.8,columnspacing=1.7,**kw)
def draw(fig,c):
    d=c['data'];k=c['method'];s=c['style'];P=s['colors'];w=s['stroke_pt'];font=s['label_pt'];gray='#495A67'
    ax=fig.add_axes(axes_box(c)) if k not in ('schema','table','flow','acquisition') else None
    if ax is not None:
        ax.set_xlabel(d.get('x_label',''),fontsize=font);ax.set_ylabel(d.get('y_label',''),fontsize=font)
        ax.set_axisbelow(True)
        if k not in ('heat','schedule','parity'):ax.grid(axis='y',color='#E4E8EA',lw=.48)
    if k=='space':
        a,b,p,q=d['limits'];ax.set(xlim=(a,b),ylim=(p,q));ax.grid(False)
        for i,g in enumerate(d['families']):
            z=np.array([v[2:4] for v in d['items'] if v[1]==g])
            ax.scatter(*z.T,marker=['o','^','s'][i],color=P[i],s=18,alpha=.74,label=g,gid='family-'+str(i))
        selected=[v[2:4] for v in d['items'] if v[4]]
        if selected:ax.scatter(*np.array(selected).T,s=59,facecolor='none',edgecolor='#102535',marker='o',lw=.9,gid='picked')
        legend(ax)
        if selected:fig.text(.944,.82,'Ring = selected',fontsize=7,ha='right')
    elif k in ('curve','parity','front'):
        a,b,p,q=d['limits'];ax.set(xlim=(a,b),ylim=(p,q))
        if k=='front':
            z=np.array(d['points']);ix=nondominated(d)
            ax.scatter(*z.T,s=19,c=P[0],alpha=.47,label='Completed',gid='pool')
            ax.scatter(*z[ix].T,s=60,facecolor='none',edgecolor=P[1],lw=1.05,label='Non-dominated',gid='efficient')
            for i,x in enumerate(['x','y']):
                getattr(ax,'set_'+x+'label')(d[x+'_label']+'  ·  '+('minimize' if d['directions'][i]=='min' else 'maximize'),fontsize=font)
        else:
            if k=='parity':ax.plot([a,b],[a,b],color=gray,ls='--',lw=.72,gid='identity')
            for i,g in enumerate(d['series']):
                opts=dict(label=g['name'],color=P[i],gid='observed-'+str(i),marker=['o','^','s'][i])
                if k=='curve':ax.plot(d['x'],g['y'],**opts,ms=4.3,mec='white',mew=.42,lw=w,ls=['-','--','-.'][i])
                else:ax.scatter(g['x'],g['y'],**opts,s=19)
        legend(ax)
    elif k=='hist':
        bins=np.array(d['edges']);N=len(d['series'])
        for i,g in enumerate(d['series']):
            count=np.histogram(g['values'],bins)[0]
            bars=ax.bar(bins[:-1]+np.diff(bins)*(.09+(i+.5)*.82/N),count,np.diff(bins)*.82/N,fc=P[i],edgecolor='#FFFFFF',lw=.4,label=g['name']+'  n='+str(len(g['values'])),hatch=['','///','..'][i])
            for j,b in enumerate(bars):b.set_gid(f'bin-{i}-{j}')
        ax.set_xlim(bins[0],bins[-1]);ax.set_xticks(bins);ax.set_ylim(0,1.18*max(1,max(max(np.histogram(g['values'],bins)[0]) for g in d['series'])));legend(ax)
    elif k=='bars':
        z=d['values'];bars=ax.bar(np.arange(len(z)),z,.62,color=[P[0] if x>=0 else P[1] for x in z])
        for i,b in enumerate(bars):b.set_gid('bar-'+str(i))
        ax.set_ylim(d['limits']);ax.set_xlim(-.65,len(z)-.35);ax.set_xticks(range(len(z)),d['labels']);ax.axhline(0,c=gray,lw=.75)
    elif k=='interval':
        y=np.arange(len(d['labels']));ax.set_yticks(y,d['labels']);ax.set_ylim(len(y)-.4,-.6)
        ax.set_xlim(d['limits']);ax.set_xlabel(d['interval_label'])
        if d['limits'][0]<=0<=d['limits'][1]:ax.axvline(0,c=gray,ls='--',lw=.65)
        for i,(a,v,b) in enumerate(zip(d['lower'],d['values'],d['upper'])):
            ax.plot([a,b],[i,i],lw=w*1.15,c=P[0],gid='ci-'+str(i))
            ax.plot([v],[i],marker='o',ms=5,mec='white',mew=.5,c=P[0],gid='est-'+str(i))
    elif k=='heat':
        n=len(d['rows']);m=len(d['columns']);cmap=LinearSegmentedColormap.from_list('two',[P[0],P[2],P[1]])
        ax.set(xlim=(0,m),ylim=(n,0));ax.set_xticks(np.arange(m)+.5,d['columns']);ax.set_yticks(np.arange(n)+.5,d['rows'])
        lo,hi=d['limits']
        for i,row in enumerate(d['matrix']):
            for j,a in enumerate(row):
                fc=(.88,.88,.88) if a is None else cmap((a-lo)/(hi-lo))
                ax.add_patch(Rectangle((j,i),1,1,facecolor=fc,ec='white',lw=.55,gid=f'tile-{i}-{j}'))
                ax.text(j+.5,i+.5,matrix_text(d,i,j),ha='center',va='center',fontsize=7.3,color='white' if np.dot(fc[:3],[.3,.58,.12])<.52 else '#142535',gid=f'value-{i}-{j}')
        cb=fig.colorbar(plt.cm.ScalarMappable(plt.Normalize(lo,hi),cmap),cax=fig.add_axes([.836,.197,.024,.607]));cb.set_label(d['scale'])
        fig.text(.135,.836,'NA   missing       *   imputed',fontsize=7,color=gray)
    elif k=='table':
        ax=fig.add_axes([.047,.111,.906,.729]);ax.set_axis_off()
        records=[d['columns']]+d['rows'];m=len(records[0]);n=len(records)
        ax.set(xlim=(0,m),ylim=(n,0))
        for i,row in enumerate(records):
            ax.add_patch(Rectangle((0,i),m,1,fc=P[0] if i==0 else '#F0F5F7' if i%2 else 'white',ec='none'))
            for j,a in enumerate(row):
                ax.text(j+.5,i+.5,'NA' if a is None else str(a),ha='center',va='center',fontsize=font,color='white' if not i else P[1] if a is None else '#182F3B',weight='bold' if not i or j==0 else 'normal',gid=f'cell-{i}-{j}')
        ax.axhline(n,c=gray,lw=.7)
        if any(None in r for r in records):fig.text(.047,.046,'NA   not observed',color=gray,fontsize=7)
    elif k=='flow':
        ax=fig.add_axes([.035,.08,.93,.68]);ax.axis('off');ax.set(xlim=(0,1),ylim=(0,1))
        n=len(d['nodes']);X=(np.arange(n)+.5)/n
        for i,(x,t,st) in enumerate(zip(X,d['nodes'],d['notes'])):
            col=P[1] if i==n-1 else P[0]
            ax.text(x,.82,f'{i+1:02d}',ha='center',va='center',weight='bold',fontsize=11,color=col)
            ax.text(x,.59,t,ha='center',va='center',weight='bold',fontsize=font+.7,color=col,gid='node-'+str(i))
            ax.text(x,.4,st,ha='center',va='center',fontsize=7,color=gray,gid='note-'+str(i))
            if i:ax.annotate('',(x-.31/n,.59),(x-.69/n,.59),arrowprops=dict(arrowstyle='-|>',color=gray,lw=.78,shrinkA=0,shrinkB=0))
        if d.get('feedback'):
            ax.plot([X[-1],X[-1],X[0]],[.29,.06,.06],c=P[1],lw=.85,gid='return')
            ax.annotate('',(X[0],.29),(X[0],.045),arrowprops=dict(arrowstyle='-|>',color=P[1],lw=.85))
            ax.text(.5,.16,d['feedback'],color=P[1],ha='center',va='center',fontsize=7,gid='feedback')
    elif k=='schema':
        for j,(x,y,u,v) in enumerate([(.075,.215,.195,.49),(.335,.215,.33,.49),(.735,.215,.195,.49)]):
            a=fig.add_axes([x,y,u,v]);a.set_title(d['labels'][j],pad=7,fontsize=8)
            if j!=1:
                a.plot(d['left' if j==0 else 'right'],color=P[j//2],lw=w,gid='shape-'+str(j));a.set_xlabel('Index')
                a.set_xticks(np.unique(np.linspace(0,len(d['left'])-1,4,dtype=int)))
            else:
                a.set_xticks([]);a.set_yticks([]);a.set(xlim=(0,1),ylim=(0,1))
                for k2,name in enumerate(d['middle']):
                    X,Y=[(.17,.5),(.83,.5),(.5,.864),(.5,.135)][k2]
                    a.text(X,Y,name,ha='center',va='center',fontsize=7.4,color=P[k2-2] if k2>=2 else gray,gid='state-'+str(k2))
                for k2 in range(2):
                    a.add_patch(FancyArrowPatch((.301,.5),(.699,.5),color=P[k2],arrowstyle='-|>',mutation_scale=9,connectionstyle=f'arc3,rad={-.63+k2*1.26}',lw=.88))
    elif k=='schedule':
        n=len(d['lanes']);ax.set(xlim=(0,d['horizon']),ylim=(n-.5,-.5));ax.set_yticks(np.arange(n),d['lanes']);ax.set_xlabel('Elapsed time (h)')
        for j in range(n):ax.barh(j,d['horizon'],.51,fc='#E5EBEF')
        for i,(j,a,b,num) in enumerate(d['tasks']):
            for t,l,r in [('known',a,min(b,d['cut'])),('later',max(a,d['cut']),b)]:
                if l<r:ax.add_patch(Rectangle((l,j-.255),r-l,.51,ec='white',lw=.52,fc=P[0] if t=='known' else P[2],gid=f'{t}-{i}'))
        ax.axvline(d['cut'],color=P[1],lw=.95,ls='--',gid='cut')
        fig.text(.145,.789,'Used by cut: %.1f core h'%ledger(d),fontsize=8,weight='bold',gid='core-hours')
        fig.text(.935,.789,'Dark: elapsed    Light: later    Grey: idle',fontsize=7,ha='right',color=gray)
    elif k=='acquisition':
        top=fig.add_axes([.155,.49,.776,.313]);low=fig.add_axes([.155,.149,.776,.235])
        x,y,sd,u=[np.array(d[t]) for t in ['x','mean','sd','utility']];j=topt(d)
        top.fill_between(x,y-sd,y+sd,color=P[2]);top.plot(x,y,color=P[0],lw=w,gid='mean',label=d['band'])
        top.scatter(x[d['observed']],d['observed_y'],s=20,c=gray,edgecolor='white',lw=.5,label='Observed',gid='measured',zorder=4)
        legend(top);top.set_ylabel(d['y_label']);top.tick_params(labelbottom=False)
        low.plot(x,u,lw=w,c=P[1],gid='utility');low.set_xlabel(d['x_label']);low.set_ylabel(d['score_label'])
        for a in (top,low):
            a.set_xlim(x[0],x[-1]);a.axvline(x[j],lw=.72,c=P[1],ls='--')
        low.scatter(x[j],u[j],s=26,fc=P[1],edgecolor='white',lw=.5,zorder=4,gid='next')
        low.margins(y=.17)
        fig.text(.93,.831,'Next  x = '+str(d['x'][j]),color=P[1],ha='right',fontsize=7.7,gid='winner')

def audit(c,root):
    d=c['data'];k=c['method'];W,H=np.array([c['width_mm'],c['height_mm']])*72/25.4
    def group(t):
        g=root.find(".//*[@id='"+t+"']");req(g is not None,'missing '+t);return g
    def txt(t,expected):req(group(t).find('{*}text').text==str(expected),'text '+t)
    def eq(a,b):req(np.allclose(a,b,atol=.003,rtol=0),'SVG data geometry mismatch')
    def xy(t):
        p=group(t).find('{*}path')
        return np.array([float(x) for x in re.findall(r'[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?',p.get('d'))]).reshape(-1,2)
    def points(t):
        uses=[[float(z.get('x')),float(z.get('y'))] for z in group(t).iter() if z.tag.endswith('}use')]
        if uses:return np.array(uses)
        # Matplotlib draws singleton collections inline. Read the path geometry,
        # including the asymmetric height of upright triangular markers.
        pts=[]
        for path in group(t).findall('.//{*}path'):
            req(not path.get('transform'),'unexpected marker transform')
            z=np.array([float(x) for x in re.findall(r'[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?',path.get('d'))]).reshape(-1,2)
            req(len(z)>=3 and np.all(np.ptp(z,axis=0)>0),'invalid standalone marker')
            pts.append((z.min(axis=0)+z.max(axis=0))/2)
        req(bool(pts),'missing marker geometry '+t)
        return np.asarray(pts)
    def pos(x,y,lim,box=None):
        l,b,w,h=box or axes_box(c);X,Y,L,U=lim
        return np.column_stack([(l+(np.array(x)-X)*w/(Y-X))*W,(1-b-(np.array(y)-L)*h/(U-L))*H])
    if k=='space':
        for i,g in enumerate(d['families']):
            eq(points('family-'+str(i)),pos(*np.array([v[2:4] for v in d['items'] if v[1]==g]).T,d['limits']))
        sel=[v[2:4] for v in d['items'] if v[4]]
        if sel:eq(points('picked'),pos(*np.array(sel).T,d['limits']))
        return ['candidate coordinates by family','selected subset']
    if k in ('parity','curve'):
        for i,g in enumerate(d['series']):
            t='observed-'+str(i)
            eq(points(t),pos(d['x'] if k=='curve' else g['x'],g['y'],d['limits']))
        B=axes_box(c);eq(W*B[2]/H/B[3],1 if k=='parity' else 4/3)
        return ['all observed point coordinates','axes aspect']
    if k=='front':
        z=np.array(d['points']);ix=[]
        for i,a in enumerate(z):
            diff=(z-a)*[1 if s=='min' else -1 for s in d['directions']]
            if not ((diff<=0).all(1)&(diff<0).any(1)).any():ix.append(i)
        eq(points('pool'),pos(*z.T,d['limits']));eq(points('efficient'),pos(*z[ix].T,d['limits']))
        return ['all candidate coordinates','dominance recalculated']
    if k in ('hist','bars','schedule'):
        def rect(t,A,B,lim):
            a=xy(t);b=pos([A[0],B[0]],[A[1],B[1]],lim)
            eq(a.min(0),b.min(0));eq(a.max(0),b.max(0))
        if k=='bars':
            for i,v in enumerate(d['values']):rect('bar-'+str(i),(i-.31,0),(i+.31,v),[-.65,len(d['values'])-.35,*d['limits']])
        if k=='hist':
            bins=d['edges'];N=len(d['series']);counts=[np.histogram(r['values'],bins)[0] for r in d['series']]
            for i,yy in enumerate(counts):
                req(sum(yy)==len(d['series'][i]['values']),'out of bin')
                for j,n in enumerate(yy):
                    wd=bins[j+1]-bins[j];l=bins[j]+wd*(.09+i*.82/N)
                    rect(f'bin-{i}-{j}',(l,0),(l+wd*.82/N,n),[bins[0],bins[-1],0,np.max(counts)*1.18])
        if k=='schedule':
            txt('core-hours','Used by cut: %.1f core h'%ledger(d))
            for i,(j,a,b,num) in enumerate(d['tasks']):
                for t,l,r in [('known',a,min(b,d['cut'])),('later',max(a,d['cut']),b)]:
                    if l<r:rect(f'{t}-{i}',(l,j-.255),(r,j+.255),[0,d['horizon'],len(d['lanes'])-.5,-.5])
        return ['rectangle geometry from '+k+' input','bounds and units']
    if k=='interval':
        for i,(l,v,r) in enumerate(zip(d['lower'],d['values'],d['upper'])):
            lim=[*d['limits'],len(d['labels'])-.4,-.6]
            eq(xy('ci-'+str(i)),pos([l,r],[i,i],lim));eq(points('est-'+str(i)),pos(v,i,lim))
        return ['estimate and interval coordinates']
    if k=='acquisition':
        j=topt(d);txt('winner','Next  x = '+str(d['x'][j]))
        for name in ['mean','utility']:
            X=xy(name);eq(X[:,0],pos(d['x'],np.zeros(len(X)),[d['x'][0],d['x'][-1],0,1],[.155,0,.776,1])[:,0])
            if np.ptp(d[name])>0:eq((X[:,1].max()-X[:,1])/np.ptp(X[:,1]),(np.array(d[name])-min(d[name]))/np.ptp(d[name]))
        eq(points('next')[0],xy('utility')[j]);return ['eligible argmax','utility and mean profiles']
    if k=='heat':
        for i,row in enumerate(d['matrix']):
            for j,a in enumerate(row):txt(f'value-{i}-{j}',matrix_text(d,i,j));group(f'tile-{i}-{j}')
        return ['per-cell values','missing and imputed labels']
    if k=='table':
        for i,row in enumerate([d['columns']]+d['rows']):
            for j,a in enumerate(row):txt(f'cell-{i}-{j}','NA' if a is None else a)
        return ['all field values','row identifiers']
    if k=='flow':
        for i,t in enumerate(d['nodes']):txt('node-'+str(i),t);txt('note-'+str(i),d['notes'][i])
        if d.get('feedback'):txt('feedback',d['feedback']);group('return')
        return ['step order','feedback state']
    if k=='schema':
        for i,t in enumerate(d['middle']):txt('state-'+str(i),t)
        for i,t in [(0,'left'),(2,'right')]:
            v=xy('shape-'+str(i))[:,1];z=np.array(d[t])
            if np.ptp(z)>0:eq((v.max()-v)/np.ptp(v),(z-min(z))/np.ptp(z))
        return ['two response profiles','central states']

