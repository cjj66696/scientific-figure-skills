"""Exercise template-specific failure modes separately from file hashes, never editing released artifacts."""
from pathlib import Path
from copy import deepcopy
import argparse, xml.etree.ElementTree as ET
import run

CASES={
 'motion':('indices.1',999,'links','use','x'),
# data key path, malformed replacement, SVG group, element, field
'curve':('x.1',0,'observed-0','use','x'),
'front':('directions.0','invalid','efficient','use','x'),
'parity':('limits.3',11,'observed-0','use','y'),
'hist':('series.0.values.0',-10,'bin-0-0','path','d'),
'bars':('values.0',4,'bar-0','path','d'),
'interval':('lower.0',1,'ci-0','path','d'),
'heat':('imputed.0',[3,5],'value-3-5','text','text'),
'table':('rows.1.0','R1','cell-8-2','text','text'),
'flow':('notes',[],'node-0','text','text'),
'schema':('middle',[],'state-0','text','text'),
'schedule':('tasks.1.1',1,'known-0','path','d'),
'acquisition':('sd.0',-1,'winner','text','text'),
'space':('items.0.1','absent','picked','use','x'),
'embedding':('panels.0.explained.0',110,'point-0-0','use','x'),
'volcano':('rows.0.q',0,'volcano-0','use','y'),
'enrichment':('rows.0.denominator',0,'term-0','use','style'),
'spectrum':('panels.0.traces.0.y',[],'trace-0-0','path','d'),
'network':('nodes.3.effect',0,'node-effect-3','text','text'),
'landscape':('values.0',[],'cell-0-0','path','style'),
'scatter':('points.0.group','Missing','point-0-0','use','x'),
'distribution':('groups.0.units.0.values',[],'obs-0-0','use','x'),
'micro':('pixel_size_um.0',-1,'scale-micro-0-3','path','d'),
'volume':('z_index',1000,'scale-vol-0','path','d'),
'skeleton':('edges.0.0','missing','edge-1-0','path','d'),
'trace':('groups.0.records.0.values',[],'trace-0-0','path','d'),
'structure':('cards.0.graph.bonds.0.1','absent','A-bond-0','path','d'),
'grid':('cards.0.graph.atoms.0.xy',[2,8],'cand0-bond-0','path','d'),
'snapshots':('cards.0.graph.atoms.0.part','invalid','pose1-bond-0','path','d'),
'levels':('reference',15,'A-O1','path','d'),
'paired':('pairs.0.after',5,'a-delta','text','text'),
'stack':('tilt',160,'one-layer-0','path','d')}
def failed(fn):
    try:fn()
    except (ValueError,AssertionError,KeyError,IndexError,TypeError,FileNotFoundError):return True
    return False
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=Path('build'));out=ap.parse_args().out
    run.need(set(CASES)==set(run.METHODS),'incomplete negative test inventory')
    result={};bad=[]
    for name,(keys,value,gid,tag,attr) in CASES.items():
        cfg=run.HERE/'configs'/(name+'.json')
        c,m=run.model(cfg)
        svg=ET.parse(out/(name+'.svg')).getroot()
        m.audit(c,svg)
        copy=deepcopy(c);target=copy['data']
        *seq,last=[int(k) if k.isdigit() else k for k in keys.split('.')]
        for a in seq:target=target[a]
        target[last]=value
        invalid=failed(lambda:m.validate(copy))
        t=svg.find(".//*[@id='"+gid+"']//{*}"+tag)
        run.need(t is not None,gid)
        if attr=='text':t.text='INVALID'
        else:t.set(attr,{'d':'M 5 10 L 14 35','style':'fill: #ff0000','x':'-99','y':'-99'}[attr])
        changed=failed(lambda:m.audit(c,svg))
        result[name]={'input':keys,'rejected_bad_input':invalid,'svg_group':gid,'rejected_svg_mutation':changed}
        if not(invalid and changed):bad.append(name);print('FAIL',name,result[name])
    for name,box in [('overlap',[['X',5,5,10,10],['Y',7,7,12,12]]),('cropped',[['X',-2,1,5,10]])]:
        ok=failed(lambda:run.layout(box,30,30));result[name]=ok
        if not ok:bad.append(name)
    total=len(CASES)*2+2;npas=sum(int(x['rejected_bad_input'])+int(x['rejected_svg_mutation']) for x in result.values() if isinstance(x,dict))+int(result['cropped'])+int(result['overlap'])
    run.write(out/'verify-cases.json',dict(passed=npas,failed=total-npas,results=result))
    print(npas,'of',total,'injected errors rejected')
    return int(bool(bad))
if __name__=='__main__':raise SystemExit(main())

