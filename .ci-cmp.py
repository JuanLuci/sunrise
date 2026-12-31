import sys
a,b=[open(p,encoding="utf-8").read().splitlines() for p in sys.argv[1:3]]
n=sum(x!=y for x,y in zip(a,b))+abs(len(a)-len(b))
print(f"registros {len(a)} e {len(b)}, diferentes {n}")
sys.exit(bool(n) or not a)
