"""Independent fixtures, malformed inputs, modified outputs. Run entirely in a temporary directory."""
import contextlib, io, tempfile, shutil, json
from pathlib import Path
from model import Model, save, digest, require
import render, check

def run(root):
    count=0
    def test(ok,txt):
        nonlocal count
        require(ok,txt);count+=1;print('ok',count,txt)
    with tempfile.TemporaryDirectory() as name:
        D=Path(name)
        for item in ['configs','assets']:shutil.copytree(root/item,D/item)
        cfg=D/'configs';out=D/'test'
        def data(p):return json.loads(p.read_text(encoding='utf-8'))
        fork=Model(cfg/'fork.json');relay=Model(cfg/'relay.json')
        test([x['value'] for x in fork.barriers]==[21.8,53.4] and fork.dd==31.6,'shared origin and signed difference')
        test({x['ts']:x['value'] for x in relay.barriers}=={'T1':21.2,'T2':18.4,'T3':24.3,'T4':13.8},'four distinct local barriers')
        test(relay.e['reference'] is None and relay.states['S']['G']==8.6 and relay.dd is None,'external reference preserved')
        test(fork.e['unit']=='kJ/mol' and relay.e['unit']=='kcal/mol','explicit unit choice')
        inverted=data(cfg/'fork.json')
        inverted['energy']['difference'].reverse()
        save(cfg/'inverted.json',inverted)
        test(Model(cfg/'inverted.json').dd==-31.6,'reversing subtraction changes sign')
        def reject(path,change,msg):
            old=path.read_bytes()
            try:
                raw=path.read_text(encoding='utf-8')
                new=change(raw)
                require(new!=raw,'bad test fixture')
                path.write_text(new,encoding='utf-8')
                try:Model(cfg/'demo.json')
                except (ValueError,KeyError,IndexError):test(True,msg)
                else:raise AssertionError(msg+' was accepted')
            finally:path.write_bytes(old)
        for a,b,why in [('11.0','nan','nonfinite G'),('B,TS-B','A,TS-B','duplicate state'),('0,0,split','0,1,split','incorrect zero')]:
            reject(D/'assets'/'demo.csv',lambda v:v.replace(a,b),why)
        def modify(keyseq,value):
            def op(raw):
                d=json.loads(raw);p=d
                for key in keyseq[:-1]:p=p[key]
                p[keyseq[-1]]=value
                return json.dumps(d)
            return op
        for keys,value,why in [
            (['energy','unit'],'hartree','unsupported unit'),(['energy','barriers',0],['R','A'],'wrong preceding minimum'),
            (['geometry','contacts',0,'pair'],[1,0],'zero atom ID'),(['geometry','contacts',1,'pair'],[2,1],'duplicate contact'),
            (['geometry','unit'],'bohr','unexpected length unit')]:
            reject(cfg/'demo.json',modify(keys,value),why)
        reject(cfg/'cycle.json',modify(['edges',0,'to'],'missing'),'bad arrow target')
        reject(cfg/'cycle.json',modify(['cycle'],['TM','OA','Pd0']),'broken cycle order')
        reject(D/'assets'/'ts-b.xyz',lambda s:s.replace('\nF ','\nN '),'atom order mismatch')
        c=data(cfg/'relay.json');c['energy']['difference']=['T1','T4']
        save(cfg/'bad.json',c)
        try:Model(cfg/'bad.json')
        except ValueError:test(True,'incompatible barrier origins')
        else:raise AssertionError('ΔΔG was not blocked')
        # Low-DPI local fixtures make the full suite cheap. Never touch delivered images.
        style=data(cfg/'style.json');style['dpi']=160;save(cfg/'style.json',style)
        def passes(p):
            with contextlib.redirect_stdout(io.StringIO()):return check.run(p,out)
        for n in ['demo','fork','relay']:
            p=cfg/(n+'.json')
            render.run(p,out)
            test(passes(p),n+' rendered and independently parsed')
        p=cfg/'fork.json'
        v=out/'05-fork.svg'
        man=out/'fork.manifest.json'
        hashes=data(man)['pages']['05-fork']['files']
        render.run(p,out)
        test(data(man)['pages']['05-fork']['files']==hashes,'repeated run is byte-identical in this environment')
        original=v.read_bytes()
        v.write_bytes(original+b'\n')
        test(not passes(p),'edited SVG hash')
        v.write_bytes(original.replace(b'>21.8<',b'>91.8<'))
        m=data(man);m['pages']['05-fork']['files'][v.name]=digest(v)
        save(man,m)
        test(not passes(p),'changed energy despite updated file hash')
        render.run(p,out)
        required_pdf=out/'05-fork.pdf'
        required_pdf.rename(out/'absent.pdf')
        test(not passes(p),'missing required format')
        render.run(p,out)
        edited=data(p)
        edited['energy']['title']='Edited title'
        save(p,edited)
        test(not passes(p),'stale configuration after render')
        edited['energy']['credit']='Unmarked values'
        save(p,edited)
        render.run(p,out)
        test(not passes(p) and 'teaching marker' in data(out/'fork.qc.json')['error'],'removed teaching marker')
        cycle=data(cfg/'cycle.json');cycle['edges'][1]['at']=[255,259];save(cfg/'cycle.json',cycle)
        render.run(cfg/'demo.json',out)
        test(not passes(cfg/'demo.json') and 'crosses' in data(out/'demo.qc.json')['error'],'arrow crosses label')
    print('PASS',count,'checks')
