"""Run from anywhere. Relative --config and --out refer to your current directory."""
import argparse, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['render','check','test'])
    ap.add_argument('--config',type=Path)
    ap.add_argument('--out',type=Path,default=Path('build'))
    args=ap.parse_args()
    if args.mode=='test':
        from selftest import run
        run(ROOT)
        return
    configs=[args.config] if args.config else [ROOT/'configs'/(s+'.json') for s in ['demo','fork','relay']]
    if args.mode=='render':
        from render import run
        for cfg in configs:run(cfg,args.out)
    else:
        from check import run
        if not all([run(cfg,args.out) for cfg in configs]):raise SystemExit(1)
if __name__=='__main__':main()
