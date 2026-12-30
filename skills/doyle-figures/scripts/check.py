"""Inspect the delivered SVG elements, PNG and PDF. Exit code 1 or 2 on any failure."""
from pathlib import Path
import argparse, json, math, re, sys, xml.etree.ElementTree as ET
import pymupdf
from PIL import Image
import numpy as np
from model import Model, require, digest, save, xyz

def read(p):return json.loads(p.read_text(encoding='utf-8'))
def nums(path):
    return np.array([float(n) for n in re.findall(r'-?\d+(?:\.\d+)?(?:[Ee][-+]?\d+)?',path.get('d'))]).reshape(-1,2)
def close(x,y,tol=.001):
    require(np.max(np.abs(np.array(x)-np.array(y)))<=tol,f'geometry mismatch {x} vs {y}')
def visible(t):return float(t.replace('−','-'))

def inspect(m,out,meta,stem,kind):
    files=meta['files']
    require(set(files)=={stem+'.'+e for e in ('pdf','svg','png')},'manifest file list')
    for n,sha in files.items():require(digest(out/n)==sha,n+' content changed')
    w,h=meta['pt'];dpi=m.s['dpi']
    close(w,m.W)
    with Image.open(out/(stem+'.png')) as im:
        close(im.size,[w*dpi/72,h*dpi/72],1.01)
        close(im.info['dpi'],[dpi,dpi],.1)
        im.load();im.thumbnail((400,400))
        require(10<np.std(np.asarray(im.convert('L')))<110,'unexpected blank/dark PNG')
    with pymupdf.open(out/(stem+'.pdf')) as doc:
        require(len(doc)==1,'PDF must have one page')
        page=doc[0];close([page.rect.width,page.rect.height],[w,h],.02)
        require(page.get_text().strip() and len(page.get_drawings())>3,'expected text + vectors in PDF')
        if m.c.get('illustrative'):
            require('Synthetic example' in page.get_text(),'missing teaching marker in PDF')
        for f in page.get_fonts():require(f[0] and doc.extract_font(f[0])[3],'font not embedded in PDF')
    svg=ET.parse(out/(stem+'.svg')).getroot()
    close(list(map(float,svg.get('viewBox').split())),[0,0,w,h])
    ids=[x.get('id') for x in svg.iter() if x.get('id')]
    require(len(ids)==len(set(ids)),'duplicate SVG ID')
    groups={x.get('id'):x for x in svg.iter() if x.get('id')}
    def obj(k):return groups[k].find('{*}path')
    def label(k):return groups[k].find('{*}text').text
    boxes=meta['labels']
    require([o.text for o in svg.iter() if o.tag.endswith('}text')]==[e['text'] for e in boxes],'SVG labels mismatch or changed order')
    if m.c.get('illustrative'):
        require(any('Synthetic example' in item['text'] for item in boxes),'missing teaching marker in SVG')
    for i,a in enumerate(boxes):
        l,t,r,b=a['box']
        require(0<=l<r<=w and 0<=t<b<=h,'label outside page '+a['text'])
        for o in boxes[:i]:
            L,T,R,B=o['box']
            require(min(r,R)-max(l,L)<.4 or min(b,B)-max(t,T)<.65,'label collision '+o['text']+' / '+a['text'])
    def clear(Q,k):
        for e in boxes:
            l,t,r,b=e['box']
            x,y=Q.T
            require(not np.any((l+.4<x)&(x<r-.4)&(t+.5<y)&(y<b-.5)),k+' crosses '+e['text'])
    stats={'page':stem,'labels':len(boxes),'checks':['sha256','png_resolution','pdf_font_vectors','svg_viewBox','text_bounds','text_overlap']}
    if kind in ('energy','combined'):
        levels={};width=m.e['level_pt']
        for i,s in m.states.items():
            tag='level-'+i
            p=obj(tag);Q=nums(p);(x,y),(u,v)=Q
            close([x,y,u,v],[m.positions[i][0]-width/2,m.positions[i][1],m.positions[i][0]+width/2,m.positions[i][1]])
            sw=re.search('stroke-width: ([.0-9]+)',p.get('style'))
            close(float(sw[1]) if sw else 1,m.s['plateau_pt'])
            G=m.hi-(y-51)*(m.hi-m.lo)/129
            close(G,s['G'])
            require(label('state-'+i)==s['label'],'state ID does not match label')
            close(visible(label('energy-'+i)),G,.05001)
            levels[i]=(x,y,u,v)
            clear(np.linspace(Q[0],Q[1],100),tag)
        for (a,b),paths in m.routes.items():
            tag='edge-'+a+'-'+b;p=obj(tag);Q=nums(p);close(Q,[levels[a][2:],levels[b][:2]])
            require(('stroke-dasharray' in p.get('style'))==(paths==[1]),'path dash')
            clear(np.linspace(Q[0],Q[1],800),tag)
        for v in m.barriers:
            measured=visible(label('barrier-'+v['ts']))
            close(measured,m.states[v['ts']]['G']-m.states[v['ref']]['G'],.05001)
        if m.dd is not None:close(visible(label('difference')),m.dd,.05001)
        stats['checks']+=['state_positions','energy_scale','path_edges','local_barriers','reference_and_sign','path_text_clearance']
        stats.update(barriers=m.barriers,difference=m.dd,unit=m.e['unit'])
    if kind in ('geometry','combined'):
        distances={}
        for k,model in enumerate(m.g['models']):
            i=model['id'];el,R=xyz(m.path(model['file']))
            require(label('model-'+i)==m.states[i]['label'],'TS label mismatch')
            centers=[]
            for j in range(len(R)):
                hull=nums(obj(f'atom-{i}-{j+1}'))
                centers.append((hull.min(axis=0)+hull.max(axis=0))*.5)
                cx,cy=centers[-1]
                radius=float(np.ptp(hull[:,0])/2)
                for E in boxes:
                    l,t,r,b=E['box']
                    require(math.hypot(max(0,l-cx,cx-r),max(0,t-cy,cy-b))>radius+.4,f'atom {i}-{j+1} touches '+E['text'])
            calc=m.geos[k]['coords'][:,:2]+[w*(.25+.5*k),125+(245 if kind=='combined' else 0)]
            close(centers,calc)
            for c in m.g['contacts']:
                a,b=c['pair'];tag=f'{i}-{a}-{b}'
                D=math.dist(R[a-1],R[b-1])
                text=label('distance-'+tag)
                require(text==f'{D:.2f}',tag+' distance changed')
                distances[tag]=round(D,5)
                p=obj('contact-'+tag)
                close(nums(p),[centers[a-1],centers[b-1]])
                ds=re.search(r'stroke-dasharray: ([\d., ]+)',p.get('style'))
                require(ds,tag+' contact must be dashed')
                close([float(v) for v in ds[1].split(',')],m.s[c['kind']+'_dash'])
                sw=re.search('stroke-width: ([.0-9]+)',p.get('style'))
                close(float(sw[1]) if sw else 1,m.s.get('contact_pt',1.12))
        stats.update(angstrom=distances)
        stats['checks']+=['atom_order','projected_centers','three_dimensional_distance','contact_endpoints','contact_dash','atom_text_clearance']
    if kind=='mechanism':
        for n in m.m['nodes']:require(label('species-'+n['id'])==n['label'],'wrong node')
        items=[('step-'+e['from']+'-'+e['to'],e) for e in m.m['edges']]
        items.extend(('branch-'+str(j),b) for j,b in enumerate(m.m.get('branches',[])))
        for k,e in items:
            P=nums(obj(k));target=np.array(e['curve'])*[w/510,1]
            if e['kind']=='reversible':
                close((P+nums(obj(k+'-reverse'))[::-1])/2,target)
                close(nums(obj(k+'-reverse-head'))[0],nums(obj(k+'-reverse'))[-1])
            else:close(P,target)
            require(('stroke-dasharray' in obj(k).get('style'))==(e['kind']=='proposed'),'arrow style')
            sw=re.search('stroke-width: ([.0-9]+)',obj(k).get('style'))
            close(float(sw[1]) if sw else 1,m.s.get('arrow_pt',.78))
            close(nums(obj(k+'-head'))[0],P[-1])
            t=np.linspace(0,1,600)[:,None]
            clear((1-t)**3*P[0]+3*(1-t)**2*t*P[1]+3*(1-t)*t**2*P[2]+t**3*P[3],k)
        stats['checks']+=['cycle_closure','node_ids','arrow_endpoints','arrow_style','arrow_text_clearance']
    return stats

def run(config,out):
    out=Path(out);config=Path(config)
    report={'config':config.name,'passed':False,'pages':[]}
    try:
        m=Model(config)
        data=read(out/(config.stem+'.manifest.json'))
        require(data['schema']==1 and data['inputs']==m.inputs,'inputs changed after render')
        require(set(data['pages'])==set(m.outputs),'output list changed')
        for stem,kind in m.outputs.items():
            report['pages'].append(inspect(m,out,data['pages'][stem],stem,kind))
        report['passed']=True
    except Exception as e:
        report['error']=f'{type(e).__name__}: {e}'
    out.mkdir(parents=True,exist_ok=True)
    save(out/(config.stem+'.qc.json'),report)
    print(('PASS' if report['passed'] else 'FAIL')+' '+config.name+' '+report.get('error',''))
    return report['passed']

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--config',required=True);p.add_argument('--out',required=True)
    args=p.parse_args();sys.exit(0 if run(args.config,args.out) else 1)
