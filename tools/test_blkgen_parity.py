import sys,os,re,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from tools import anvil_dump, test_dedicated_server_parity as dedicated, test_locator_bar_parity as jh
P={'level-type':'minecraft\\:normal','level-seed':'8675309','generate-structures':'true'}
WH=['village_plains','stronghold','mineshaft','trial_chambers','ancient_city']
def play(label,command,build,spots):
    d=build/label; jh.server_dir(d,None,properties=P)
    s=dedicated.Server(command,d,label)
    try:
        s.wait_for(r'Done \(',timeout=300)
        for l in ['gamerule random_tick_speed 0','gamerule spawn_mobs false']: s.console(l)
        if spots is None:
            spots=[]
            for w in WH:
                n=len(s.lines); s.console(f'locate structure minecraft:{w}')
                s.wait_for(r'nearest|Could not',timeout=200,after=n)
                m=re.search(r'\[(-?\d+), [~\d-]+, (-?\d+)\]',' '.join(s.lines[n:]))
                if m: spots.append((w,int(m[1])>>4,int(m[2])>>4))
        for w,x,z in spots: s.console(f'forceload add {(x-4)*16} {(z-4)*16} {(x+4)*16} {(z+4)*16}')
        time.sleep(60); dedicated.wait_ticks(s,60)
        s.console('save-all flush'); s.wait_for(r'Saved the game',timeout=200)
    finally: s.stop()
    out={}
    w=d/'world'; r=next(q for q in (w/'dimensions/minecraft/overworld/region',w/'region') if q.is_dir())
    for p in r.glob('r.*.mca'):
        for t in anvil_dump.region_chunks(p).values():
            b=t.get('block_entities') or []
            st=str(t.get('Status'))
            if b: out[(t['xPos'],t['zPos'])]=(st,[(e['x'],e['y'],e['z'],e['id']) for e in b])
    return spots,out
_,build,v,r,_=jh.sides('blk-gen',os.environ.get('PARITY_BINARY'))
spots,a=play('vanilla',v,build,None); print(spots)
_,b=play('sunrise',r,build,spots)
tick=lambda c:any(abs(c[0]-x)<=4 and abs(c[1]-z)<=4 for _,x,z in spots)
import collections
C=collections.Counter(); shown=collections.Counter()
for c,(st,la) in sorted(a.items()):
    k=('forced' if tick(c) else 'around', 'full' if 'full' in st else 'proto')
    if c not in b: C[k+('ours missing',)]+=1; continue
    lb=b[c][1]
    skip={'minecraft:decorated_pot','minecraft:comparator'}
    res='same' if la==lb else 'order' if sorted(la)==sorted(lb) else 'set'
    if res=='set' and sorted(x for x in la if x[3] not in skip)==sorted(x for x in lb if x[3] not in skip): res='pots missing, '+('same rest' if [x for x in la if x in lb]==lb else 'order')
    k+=(res,'n>1' if len(la)>1 else 'n=1', '>12' if len(la)>12 else ''); C[k]+=1
    if res!='same' and len(la)>1:
        shown[k]+=1
        if shown[k]<4: print(c,k,b[c][0],'\n  J',la[:14],'\n  S',lb[:14])
for k,n in sorted(C.items()): print(n,k)
