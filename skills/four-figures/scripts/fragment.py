"""Fragment figures with normalized layouts and explicit source data."""
from pathlib import Path
import math
import re

from matplotlib.colors import is_color_like
from matplotlib.patches import Polygon, Rectangle
from PIL import Image

AX = (.055,.085,.89,.76)

def need(ok,message):
    if not ok:
        raise ValueError(message)

def valid_num(x):
    return type(x) in (int,float) and math.isfinite(x)

def ids(items):
    keys=[x['id'] for x in items]
    need(len(set(keys))==len(keys) and all(re.fullmatch('[A-Za-z][A-Za-z0-9_-]*',k) for k in keys),'invalid or duplicate ID')
    return keys

def labels(items,*fields):
    for item in items:
        for f in fields:
            need(type(item[f]) is str and bool(item[f].strip()) and '\n' not in item[f],'invalid label '+f)

def path(c,name):
    return Path(c.get('_base','.'))/name

def graph_ok(g):
    atoms=g['atoms']
    keys=ids(atoms)
    labels(atoms,'element')
    need(2<=len(atoms)<=30,'expected 2–30 nodes')
    for a in atoms:
        need(len(a['xy'])==2 and all(valid_num(z) and .03<=z<=.97 for z in a['xy']),'node outside frame')
        need(a['part'] in ('fixed','variable','changed'),'unknown part')
    need(len({tuple(a['xy']) for a in atoms})==len(atoms),'coincident nodes')
    seen=set()
    for a,b,k in g['bonds']:
        edge=tuple(sorted((a,b)))
        need(a in keys and b in keys and a!=b and edge not in seen and k in ('single','double','contact'),'invalid or duplicate edge')
        seen.add(edge)
    need(seen,'empty edge list')
    for a,t,dx,dy in g.get('sites',[]):
        need(a in keys and type(t) is str and t and all(valid_num(z) and abs(z)<.3 for z in [dx,dy]),'invalid site')

def validate(c):
    d=c['data'];s=c['style'];m=c['method']
    need(all(is_color_like(s[k]) for k in ['ink','gray','rule','pale','fixed','variable','changed']),'invalid color')
    need(valid_num(s['stroke_pt']) and .35<=s['stroke_pt']<=2.5,'invalid stroke')
    if m in ('structure','grid','snapshots'):
        cards=d['cards']
        ids(cards);labels(cards,'label','note')
        ranges={'structure':(2,2),'grid':(4,8),'snapshots':(3,7)}
        a,b=ranges[m]
        need(a<=len(cards)<=b,'invalid card count')
        for t in cards:
            if 'image' in t:
                need(m=='snapshots' and 'graph' not in t,'exactly one snapshot asset')
                p=path(c,t['image'])
                need(p.is_file(),f'missing image {p.name}')
                with Image.open(p) as im:
                    im.verify()
            else:
                graph_ok(t['graph'])
    elif m in ('levels','paired'):
        lo,hi=d['limits']
        need(valid_num(lo) and valid_num(hi) and lo<hi,'limits must increase')
        labels([d],'unit')
        if m=='levels':
            need(valid_num(d['reference']) and lo<=d['reference']<=hi,'invalid reference')
            groups=d['groups']
            need(2<=len(groups)<=4,'expected 2–4 groups')
            ids(groups);labels(groups,'label')
            for g in groups:
                states=g['states'];ids(states);labels(states,'label')
                need(2<=len(states)<=5,'expected 2–5 states')
                need(all(valid_num(q['energy']) and lo<=q['energy']<=hi and type(q['occupied']) is bool for q in states),'invalid state')
                y=sorted(q['energy'] for q in states)
                need(min(b-a for a,b in zip(y,y[1:]))>=.09*(hi-lo),'levels too close')
        else:
            labels([d],'initial','final')
            pairs=d['pairs'];ids(pairs);labels(pairs,'label')
            need(2<=len(pairs)<=9,'expected 2–9 pairs')
            need(all(valid_num(q[k]) and lo<=q[k]<=hi for q in pairs for k in ['before','after']),'invalid pair coordinate')
    elif m=='stack':
        states=d['states'];ids(states);labels(states,'label');labels([d],'note')
        need(2<=len(states)<=3,'expected 2–3 stack states')
        need(18<=d['azimuth']<=68 and 10<=d['tilt']<=54,'projection angle outside range')
        for q in states:
            z=[]
            for a,b,k in q['layers']:
                need(all(valid_num(x) and abs(x)<=2.5 for x in [a,b,k]),'invalid layer position')
                z.append(k)
            need(1<=len(z)<=5 and z==sorted(set(z)),'layer heights must increase')
    else:
        raise ValueError('unknown fragment method')

def panel_axes(fig):
    ax=fig.add_axes(AX,xlim=(0,1),ylim=(0,1),frameon=False)
    ax.set_axis_off()
    return ax

def plot_text(ax,x,y,t,col,gid=None,ha='left',size=8,bold=False):
    ax.text(x,y,t,fontsize=size,color=col,weight='bold' if bold else 'normal',ha=ha,va='center',gid=gid)

def line(ax,A,B,col,weight,gid=None,style='-',z=2):
    ax.plot([A[0],B[0]],[A[1],B[1]],color=col,lw=weight,ls=style,gid=gid,solid_capstyle='round',zorder=z)

def dot(ax,xy,face,edge,area=24,gid=None,marker='o'):
    ax.scatter([xy[0]],[xy[1]],s=area,facecolors=[face],edgecolors=[edge],linewidths=.63,gid=gid,marker=marker,zorder=7)

def frame(ax,box,fill,edge,gid=None):
    x,y,w,h=box
    ax.add_patch(Rectangle((x,y),w,h,facecolor=fill,edgecolor=edge,lw=.62,gid=gid,zorder=.3))

def card_boxes(m,n):
    cols=2 if m=='structure' or n==4 and m=='grid' else (n if m=='snapshots' and n<=4 else math.ceil(n/2))
    multi=n>cols
    h=.386 if multi else .80
    for i in range(n):
        yield (.008+(i%cols)/cols,.155+(h+.026 if multi and i<cols else 0),1/cols-.02,h)

def graph_pt(box,xy):
    x,y,w,h=box
    return x+w*(.05+.90*xy[0]),y+h*(.17+.64*xy[1])

def draw_graph(ax,box,g,s,prefix,big):
    coords={a['id']:graph_pt(box,a['xy']) for a in g['atoms']}
    for i,(a,b,kind) in enumerate(g['bonds']):
        A,B=coords[a],coords[b]
        line(ax,A,B,s['gray'] if kind=='contact' else s['ink'],s['stroke_pt'],f'{prefix}-bond-{i}','--' if kind=='contact' else '-')
        if kind=='double':
            dx,dy=B[0]-A[0],B[1]-A[1]
            length=math.hypot(dx,dy)
            px,py=-dy*.005/length,dx*.005/length
            line(ax,(A[0]+px,A[1]+py),(B[0]+px,B[1]+py),s['ink'],s['stroke_pt']*.7)
    for a in g['atoms']:
        X,Y=coords[a['id']]
        dot(ax,(X,Y),s[a['part']],s['ink'],36 if big else 19,f"{prefix}-atom-{a['id']}")
        if a['element']!='C':
            plot_text(ax,X,Y+.034,a['element'],s['ink'],f"{prefix}-el-{a['id']}",'center',6.5)
    for a,t,dx,dy in g.get('sites',[]):
        X,Y=coords[a];Q=(X+dx,Y+dy)
        line(ax,(X,Y),Q,s['gray'],.65,f'{prefix}-site-{a}',':')
        plot_text(ax,Q[0],Q[1]+(.035 if dy>0 else -.035),t,s['ink'],f'{prefix}-site-label-{a}','center',7)

def draw_cards(fig,c):
    ax=panel_axes(fig);d=c['data'];s=c['style'];m=c['method']
    for j,(t,box) in enumerate(zip(d['cards'],card_boxes(m,len(d['cards'])))):
        x,y,w,h=box;p=t['id']
        frame(ax,box,'white',s['rule'],p+'-card')
        line(ax,(x,y+h),(x+w,y+h),s['variable'] if j%2 else s['fixed'],1.3)
        plot_text(ax,x+.014,y+h-.037,t['label'],s['ink'],p+'-label',size=7.4,bold=True)
        plot_text(ax,x+.014,y+.038,t['note'],s['gray'],p+'-note',size=6.7)
        if 'image' in t:
            with Image.open(path(c,t['image'])) as im:
                asset=im.convert('RGBA')
            fx,fy=fig.get_size_inches()
            ratio=(asset.width/asset.height)*fy*AX[3]/(fx*AX[2])
            iw=min(w*.90,h*.69*ratio);ih=iw/ratio
            cx,cy=x+w/2,y+.48*h
            ax.imshow(asset,extent=(cx-iw/2,cx+iw/2,cy-ih/2,cy+ih/2),aspect='auto',gid=p+'-asset',zorder=3)
        else:
            draw_graph(ax,box,t['graph'],s,p,m=='structure')
    active={a['part'] for t in d['cards'] for a in t.get('graph',{}).get('atoms',[])}
    legend=[(name,text) for name,text in [('fixed','Retained'),('variable','Linker'),('changed','Edited site')] if name in active]
    for i,(name,text) in enumerate(legend):
        x=.025+.24*i
        dot(ax,(x,.055),s[name],s['ink'])
        plot_text(ax,x+.019,.055,text,s['gray'],size=7)


def level_specs(d):
    lo,hi=d['limits'];width=.76/len(d['groups'])
    for j,g in enumerate(d['groups']):
        cx=.21+(j+.48)*width
        for st in g['states']:
            y=.18+.68*(st['energy']-lo)/(hi-lo)
            yield g,st,(cx-width*.255,y),(cx+width*.255,y)

def draw_levels(fig,c):
    ax=panel_axes(fig);d=c['data'];s=c['style'];lo,hi=d['limits']
    to_y=lambda v:.18+.68*(v-lo)/(hi-lo)
    for i in range(5):
        value=lo+i*(hi-lo)/4;y=to_y(value)
        line(ax,(.10,y),(.135,y),s['gray'],.55)
        plot_text(ax,.092,y,f'{value:g}',s['gray'],ha='right',size=7)
    plot_text(ax,.02,.945,d['unit'],s['gray'],size=7)
    line(ax,(.135,.13),(.135,.90),s['gray'],.55)
    y=to_y(d['reference'])
    line(ax,(.136,y),(.979,y),s['rule'],.85,'reference','--')
    for g,st,A,B in level_specs(d):
        col=s['fixed'] if st['occupied'] else s['variable']
        gid=f"{g['id']}-{st['id']}"
        line(ax,A,B,col,1.35,gid)
        plot_text(ax,(A[0]+B[0])/2,A[1]+.049,st['label']+f"  {st['energy']:+.2f}",s['ink'],gid+'-value','center',7.1)
    for j,g in enumerate(d['groups']):
        plot_text(ax,.21+(j+.48)*(.76/len(d['groups'])),.092,g['label'],s['ink'],g['id']+'-label','center',bold=True)
    for j,(name,col) in enumerate([('Occupied',s['fixed']),('Vacant',s['variable']),('Reference',s['gray'])]):
        x=.17+j*.255
        line(ax,(x,.023),(x+.029,.023),col,.85,style='--' if j==2 else '-')
        plot_text(ax,x+.042,.023,name,s['gray'],size=6.8)

def paired_specs(d):
    lo,hi=d['limits'];n=len(d['pairs'])
    pos=lambda v:.20+.61*(v-lo)/(hi-lo)
    for i,r in enumerate(d['pairs']):
        y=.81-.60*i/(n-1)
        yield r,(pos(r['before']),y),(pos(r['after']),y)

def draw_paired(fig,c):
    ax=panel_axes(fig);d=c['data'];s=c['style'];lo,hi=d['limits']
    plot_text(ax,.001,.947,'Matched item',s['gray'],bold=True,size=7)
    dot(ax,(.207,.947),'white',s['fixed'],28);plot_text(ax,.23,.947,d['initial'],s['gray'],size=7)
    dot(ax,(.42,.947),s['variable'],s['variable'],26,marker='s');plot_text(ax,.44,.947,d['final'],s['gray'],size=7)
    plot_text(ax,.98,.947,'Change',s['gray'],ha='right',bold=True,size=7)
    for i,(r,A,B) in enumerate(paired_specs(d)):
        if i%2==0:
            frame(ax,(0,A[1]-.045,.99,.09),s['pale'],'none')
        plot_text(ax,.008,A[1],r['label'],s['ink'],r['id']+'-label',size=7.3)
        if A!=B:
            line(ax,A,B,s['gray'],s['stroke_pt'],r['id']+'-connection')
        dot(ax,A,'white',s['fixed'],38,r['id']+'-initial')
        dot(ax,B,s['variable'],s['variable'],18,r['id']+'-final','s')
        delta=r['after']-r['before']
        plot_text(ax,.98,A[1],f'{delta:+.2f}' if delta else '0.00',s['fixed'] if delta<0 else s['variable'],r['id']+'-delta','right',8,True)
    line(ax,(.20,.12),(.81,.12),s['gray'],.55)
    for i in range(5):
        x=.20+.61*i/4
        line(ax,(x,.12),(x,.10),s['gray'],.55)
        plot_text(ax,x,.072,f'{lo+(hi-lo)*i/4:g}',s['gray'],ha='center',size=7)
    plot_text(ax,.505,.022,d['unit'],s['gray'],ha='center',size=7)

def stack_specs(d):
    a,t=map(math.radians,(d['azimuth'],d['tilt']));n=len(d['states'])
    for j,item in enumerate(d['states']):
        cx=(j+.5)/n
        def project(x,y,z):
            return (cx+.15/n*(x*math.cos(a)-y*math.sin(a)),.51+.085*((x*math.sin(a)+y*math.cos(a))*math.sin(t)+z*math.cos(t)))
        for k,(x,y,z) in enumerate(item['layers']):
            P=[project(x+u,y+v,z) for u,v in [(-1.95,-.86),(1.95,-.86),(1.95,.86),(-1.95,.86)]]
            rings=[]
            for offset in (-1.16,0,1.16):
                rings.append([project(x+offset+.43*math.cos(q*math.pi/3),y+.43*math.sin(q*math.pi/3),z) for q in range(6)])
            yield item,k,P,rings

def draw_stack(fig,c):
    ax=panel_axes(fig);d=c['data'];s=c['style'];n=len(d['states'])
    for j,item in enumerate(d['states']):
        x=j/n+.01;w=1/n-.02
        frame(ax,(x,.145,w,.72),'white',s['rule'],item['id']+'-frame')
        plot_text(ax,x+w/2,.93,item['label'],s['ink'],item['id']+'-label','center',bold=True)
        count=len(item['layers'])
        plot_text(ax,x+w/2,.10,f'{count} layer'+('s' if count>1 else ''),s['gray'],ha='center',size=7)
    for item,k,P,rings in stack_specs(d):
        z=1+(k+1)*.2
        col=s['fixed'] if k%2==0 else s['variable']
        ax.add_patch(Polygon(P,closed=True,facecolor=col,edgecolor=col,alpha=.18,lw=.7,zorder=z,gid=f"{item['id']}-layer-{k}"))
        for j,R in enumerate(rings):
            ax.add_patch(Polygon(R,closed=True,facecolor='none',edgecolor=col,lw=s['stroke_pt']+.15,zorder=z+.03))
            if j<2:
                line(ax,R[0],rings[j+1][3],col,s['stroke_pt'],z=z+.05)
    plot_text(ax,.01,.025,d['note'],s['gray'],size=7)

def draw(fig,c):
    validate(c)
    funcs={'structure':draw_cards,'grid':draw_cards,'snapshots':draw_cards,
        'levels':draw_levels,'stack':draw_stack,'paired':draw_paired}
    funcs[c['method']](fig,c)

def node(root,gid,tag):
    e=root.find(f".//*[@id='{gid}']")
    need(e is not None,f'missing object {gid}')
    result=e if e.tag.endswith('}'+tag) else e.find(f'.//{{*}}{tag}')
    need(result is not None,f'wrong object type {gid}')
    return result

def want_point(root,v):
    x,y,w,h=map(float,root.get('viewBox').split())
    return x+w*(AX[0]+AX[2]*v[0]), y+h*(1-(AX[1]+AX[3]*v[1]))

def actual_dot(root,gid):
    e=node(root,gid,'use')
    return float(e.get('x')),float(e.get('y'))

def actual_path(root,gid):
    e=node(root,gid,'path')
    numbers=list(map(float,re.findall(r'-?\d+(?:\.\d+)?(?:e[+-]?\d+)?',e.get('d'))))
    need(len(numbers)%2==0,'bad SVG path')
    return list(zip(numbers[::2],numbers[1::2]))

def same(got,want):
    need(math.dist(got,want)<.008,f'wrong coordinates {got} expected {want}')

def same_text(root,gid,value):
    need(''.join(node(root,gid,'text').itertext()).strip()==value,f'wrong label {gid}')

def audit(c,root):
    validate(c)
    m=c['method'];d=c['data']
    if m in ('structure','grid','snapshots'):
        for t,box in zip(d['cards'],card_boxes(m,len(d['cards']))):
            p=t['id'];same_text(root,p+'-label',t['label']);same_text(root,p+'-note',t['note'])
            x,y,w,h=box
            same(actual_path(root,p+'-card')[0],want_point(root,(x,y)))
            if 'image' in t:
                img=node(root,p+'-asset','image')
                with Image.open(path(c,t['image'])) as src:
                    ratio=src.width/src.height
                need(abs(float(img.get('width'))/float(img.get('height'))-ratio)<=max(.05,.035*ratio),'distorted snapshot')
                continue
            graph=t['graph'];pos={a['id']:graph_pt(box,a['xy']) for a in graph['atoms']}
            for key,v in pos.items():
                same(actual_dot(root,p+'-atom-'+key),want_point(root,v))
            for i,(a,b,kind) in enumerate(graph['bonds']):
                gid=f'{p}-bond-{i}';xy=actual_path(root,gid)
                same(xy[0],want_point(root,pos[a]));same(xy[-1],want_point(root,pos[b]))
                need(('stroke-dasharray' in node(root,gid,'path').get('style'))==(kind=='contact'),'wrong bond type')
            for a,value,dx,dy in graph.get('sites',[]):
                same_text(root,p+'-site-label-'+a,value)
                xy=actual_path(root,p+'-site-'+a)
                same(xy[0],want_point(root,pos[a]))
        return ['card layout and exact labels','mapped atom and bond coordinates or raster aspect']
    if m=='levels':
        lo,hi=d['limits']
        same(actual_path(root,'reference')[0],want_point(root,(.136,.18+.68*(d['reference']-lo)/(hi-lo))))
        for g,st,A,B in level_specs(d):
            gid=f"{g['id']}-{st['id']}"
            xy=actual_path(root,gid)
            same(xy[0],want_point(root,A));same(xy[-1],want_point(root,B))
            same_text(root,gid+'-value',st['label']+f"  {st['energy']:+.2f}")
        return ['energy-scaled plateaux, numeric labels and reference datum']
    if m=='paired':
        for r,A,B in paired_specs(d):
            same(actual_dot(root,r['id']+'-initial'),want_point(root,A))
            same(actual_dot(root,r['id']+'-final'),want_point(root,B))
            delta=r['after']-r['before']
            same_text(root,r['id']+'-delta',f'{delta:+.2f}' if delta else '0.00')
        return ['matched point coordinates and signed differences']
    for item,k,P,_ in stack_specs(d):
        xy=actual_path(root,f"{item['id']}-layer-{k}")
        for actual,expect in zip(xy[:4],P,strict=True):
            same(actual,want_point(root,expect))
    for item in d['states']:
        same_text(root,item['id']+'-label',item['label'])
    return ['shared projection, layer positions and state labels']


