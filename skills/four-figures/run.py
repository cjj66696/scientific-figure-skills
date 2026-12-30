"""Portable, deterministic figure builder and independent export auditor."""
import os
os.environ.update(MPLBACKEND='Agg',SOURCE_DATE_EPOCH='946684800')
from pathlib import Path
import importlib, platform, hashlib, json, sys, argparse, traceback, tempfile, shutil
import xml.etree.ElementTree as ET
from itertools import combinations
import numpy as np, PIL, pymupdf, matplotlib as mpl
from PIL import Image
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.text import Text

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'scripts'))
GROUPS={'images':'micro volume skeleton trace distribution','omics':'embedding volcano enrichment network landscape spectrum scatter','fragment':'structure levels grid snapshots stack paired','benchmark':'flow schema table heat curve hist front bars interval parity schedule acquisition space'}
GROUPS['video']='motion'
METHODS={k:mod for mod,keys in GROUPS.items() for k in keys.split()}
RC={'font.family':'DejaVu Sans','font.size':8,'axes.titlesize':9,'axes.titleweight':'bold','axes.labelsize':8,
    'pdf.fonttype':42,'svg.fonttype':'none','svg.hashsalt':'four-v1','lines.scale_dashes':False,
    'axes.edgecolor':'#354553','text.color':'#182A38','axes.labelcolor':'#192F3F','axes.linewidth':.65,
    'xtick.labelsize':7,'ytick.labelsize':7,'legend.fontsize':7,'xtick.major.width':.6,'ytick.major.width':.6,
    'xtick.major.size':2.6,'ytick.major.size':2.6,'text.parse_math':False,'path.simplify':False,'savefig.bbox':None}
def need(ok,why):
    if not ok:raise ValueError(why)
def read(p):
    def bad(x):raise ValueError('non-finite '+x)
    def pairs(p):
        need(len(p)==len(dict(p)),'duplicate JSON key');return dict(p)
    return json.loads(p.read_text(encoding='utf-8-sig'),parse_constant=bad,object_pairs_hook=pairs)
def write(p,o):
    p.write_text(json.dumps(o,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def model(cfg):
    c=read(cfg)
    need(c['method'] in METHODS and c['module']==METHODS[c['method']],'method/module mismatch')
    need(80<=c['width_mm']<=230 and 52<=c['height_mm']<=240,'size outside supported bounds')
    need(c['title'].strip() and len(c['title'])<75 and c['data'] and isinstance(c['style'],dict),'missing title/data/style')
    c['_base']=str(cfg.parent.resolve())
    mod=importlib.import_module(c['module'])
    mod.validate(c)
    return c,mod
def assets(c):
    out={}
    def walk(x):
        if isinstance(x,list):
            for i in x:walk(i)
        elif isinstance(x,dict):
            for v in x.values():walk(v)
        elif isinstance(x,str) and x.lower().endswith(('.png','.jpg','.tif','.tiff','.jpeg','.webp','.npy','.csv')):
            p=Path(c['_base'])/x;out[x]=digest(p)
    walk(c['data']);return out
def checksums(cfg,c,mod):
    return dict(config=digest(cfg),assets=assets(c),engine=digest(HERE/'run.py'),module=digest(Path(mod.__file__)))
def boxes(fig):
    # Capture Text instances actually dispatched by the renderer. Locators also
    # retain ticks outside the view interval which never reach draw().
    from unittest.mock import patch
    called={}
    original=Text.draw
    def trace(t,renderer):
        if t.get_visible() and t.get_text().strip() and t.get_alpha()!=0:
            called[id(t)]=t
        return original(t,renderer)
    with patch.object(Text,'draw',trace):
        fig.canvas.draw()
    result=[]
    for txt in called.values():
        if not txt.get_visible() or not txt.get_text().strip() or txt.get_alpha()==0:continue
        bb=txt.get_window_extent(fig.canvas.get_renderer())
        if bb.width<.1 or bb.height<.1:continue
        result.append([txt.get_text(),*[round(float(a*72/fig.dpi),3) for a in bb.extents]])
    need(len(result)>2,'no labels rendered')
    return result
def layout(bb,w,h):
    for s,x,y,X,Y in bb:
        need(-.06<=x<X<=w+.06 and -.06<=y<Y<=h+.06,'label clipped '+str((s,x,y,X,Y,w,h)))
    for (s,x,y,X,Y),(t,u,v,U,V) in combinations(bb,2):
        a,b=min(X,U)-max(x,u),min(Y,V)-max(y,v)
        need(a<.65 or b<.65,'overlap '+str((s,t,round(a,2),round(b,2))))
def render(cfg,out):
    c,m=model(cfg);stem=cfg.stem
    width,height=c['width_mm'],c['height_mm']
    with mpl.rc_context(RC):
        fig=plt.figure(figsize=(width/25.4,height/25.4),dpi=144,facecolor='white')
        fig.text(4/width,1-5.4/height,c['title'],fontsize=10,weight='bold',ha='left',va='center',gid='sample-title')
        fig.text(1-4/width,1-5.4/height,'ILLUSTRATIVE ONLY',fontsize=6.5,weight='bold',ha='right',va='center',color='#925221',gid='sample-warning')
        m.draw(fig,c)
        files={};txt=boxes(fig)
        for ext in ['svg','pdf','png']:
            p=out/(stem+'.'+ext)
            fig.savefig(p,format=ext,dpi=450,facecolor='white')
            files[p.name]=digest(p)
        plt.close(fig)
        write(out/(stem+'.manifest.json'),dict(inputs=checksums(cfg,c,m),files=files,method=c['method'],text_pt=txt,
            software=dict(python=platform.python_version(),matplotlib=mpl.__version__,numpy=np.__version__,pillow=PIL.__version__,pymupdf=pymupdf.__version__),dpi=450))
def audit(cfg,out):
    c,m=model(cfg);stem=cfg.stem
    rec=read(out/(stem+'.manifest.json'))
    need(checksums(cfg,c,m)==rec['inputs'],'config/asset/code changed')
    need(set(rec['files'])=={stem+'.'+k for k in ('svg','pdf','png')},'missing format')
    for f,h in rec['files'].items():need(digest(out/f)==h,'output changed '+f)
    w,h=np.array([c['width_mm'],c['height_mm']])*72/25.4
    layout(rec['text_pt'],w,h)
    root=ET.parse(out/(stem+'.svg')).getroot()
    need(np.allclose(list(map(float,root.get('viewBox').split())),[0,0,w,h],atol=.001),'SVG size')
    ids=[e.get('id') for e in root.iter() if e.get('id')]
    need(len(ids)==len(set(ids)),'duplicate SVG id')
    for k,s in [('sample-title',c['title']),('sample-warning','ILLUSTRATIVE ONLY')]:
        need(root.find(".//*[@id='"+k+"']/{*}text").text==s,'SVG title/warning')
    with Image.open(out/(stem+'.png')) as image:
        image.load()
        need(max(abs(image.size-np.array([w,h])*450/72))<=1.01,'PNG size')
        need(max(abs(np.array(image.info['dpi'])-450))<.05,'PNG dpi')
        im=np.array(image.convert('L'))
        need(np.std(im)>5 and min(z.min() for z in (im[0],im[-1],im[:,0],im[:,-1]))>244,'blank or edge ink')
    with pymupdf.open(out/(stem+'.pdf')) as doc:
        p=doc[0]
        need(len(doc)==1 and np.allclose([p.rect.width,p.rect.height],[w,h],atol=.02),'PDF size')
        need('ILLUSTRATIVE ONLY' in p.get_text(),'missing warning')
        need(p.get_fonts() and all(doc.extract_font(f[0])[3] for f in p.get_fonts()),'missing PDF font')
    specific=m.audit(c,root)
    need(isinstance(specific,list) and specific,'no data tests')
    return dict(method=c['method'],labels=len(rec['text_pt']),general=['input/code hashes','three export hashes','text bounds','pairwise text boxes','PNG edge and DPI','SVG size and IDs','PDF size and fonts','illustration label'],specific=specific)
def exercise(cfg,out):
    c=read(cfg);results=[]
    def rejected(label,fn):
        try:fn()
        except (KeyError,ValueError,FileNotFoundError,AssertionError,TypeError,IndexError):results.append(label)
        else:raise ValueError('unexpected acceptance: '+label)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);p=tmp/cfg.name
        for key in ['data','style','width_mm']:
            write(p,{k:v for k,v in c.items() if k!=key});rejected('missing '+key,lambda:model(p))
        write(p,dict(c,height_mm=-5));rejected('invalid height',lambda:model(p))
        write(p,dict(c,data={}));rejected('empty data',lambda:model(p))
        write(p,dict(c,title='Changed'));rejected('stale input',lambda:audit(p,out))
        rejected('no exports',lambda:audit(cfg,tmp))
        base=cfg.stem
        for suffix in ['manifest.json','svg','png','pdf']:shutil.copy2(out/(base+'.'+suffix),tmp)
        svg=tmp/(base+'.svg');svg.write_bytes(svg.read_bytes()+b' ')
        rejected('changed SVG',lambda:audit(cfg,tmp))
    return results
def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['render','check','test'])
    g=p.add_mutually_exclusive_group();g.add_argument('--only',nargs='+',choices=sorted(METHODS));g.add_argument('--config',type=Path)
    p.add_argument('--out',type=Path,default=Path('build'))
    args=p.parse_args();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    configs=[args.config.resolve()] if args.config else [HERE/'configs'/(k+'.json') for k in args.only or sorted(METHODS)]
    logs={};fail={}
    for cfg in configs:
        try:
            if args.mode=='render':
                render(cfg,out);info='exported'
            else:
                info=audit(cfg,out)
                if args.mode=='test':info['expected_rejections']=exercise(cfg,out)
            logs[cfg.stem]=info;print('PASS',cfg.stem,flush=True)
        except Exception as e:
            fail[cfg.stem]=type(e).__name__+' '+str(e)
            print('FAIL',cfg.stem,fail[cfg.stem],flush=True)
        finally:plt.close('all')
    if args.config or args.only:tag='-'.join(c.stem for c in configs)+'-'
    else:tag=''
    write(out/(tag+args.mode+'.json'),dict(passed=len(logs),failed=len(fail),reports=logs,errors=fail))
    print(f'{args.mode}: {len(logs)} passed, {len(fail)} failed')
    return int(bool(fail))
if __name__=='__main__':sys.exit(main())

