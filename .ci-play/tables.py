# compara as raizes geradas de duas partidas, pelo conteudo
import sys,json; from pathlib import Path
import os; W=Path(os.environ.get('SBM','C:/workspace/sunrise-ferr/sbm'))/'w'
def root(n):
    r=[p for p in (W/n/'home/.sunrise-cache/mod-content').iterdir() if p.is_dir()]; assert len(r)==1,r; return r[0]
def norm(x):
    if isinstance(x,dict): return {k:norm(sorted(v) if k=='tags' and isinstance(v,list) and all(isinstance(i,str) for i in v) else v) for k,v in x.items()}
    if isinstance(x,list): return [norm(i) for i in x]
    if isinstance(x,str) and '$$Lambda/0x' in x: return x.split('/0x')[0]
    return x
a,b=root(sys.argv[1]),root(sys.argv[2]); g=[set(json.loads((r/'sunrise-generated-content-files.json').read_bytes())) for r in (a,b)]
print('so',sys.argv[1],sorted(g[0]-g[1])); print('so',sys.argv[2],sorted(g[1]-g[0]))
same=norm_=0
for f in sorted(g[0]&g[1]):
    x,y=(a/f).read_bytes(),(b/f).read_bytes()
    if x==y: same+=1
    elif f.endswith('.json') and norm(json.loads(x))==norm(json.loads(y)): norm_+=1; print('igual menos lambda/ordem de tags',f)
    else: print('DIFERENTE',f)
print(same,'iguais byte a byte',norm_,'iguais no conteudo')
