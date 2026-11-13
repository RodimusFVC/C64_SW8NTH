import sys
# usage: match.py A.prg B.prg [K]  -- long common runs of A found in B (addresses = load addr + offset)
def load(p):
    d=open(p,'rb').read(); return (d[0]|d[1]<<8), d[2:]
la,a=load(sys.argv[1]); lb,b=load(sys.argv[2]); K=int(sys.argv[3]) if len(sys.argv)>3 else 12
idx={}
for j in range(len(b)-K+1): idx.setdefault(b[j:j+K],[]).append(j)
i=0; out=[]
while i<=len(a)-K:
    c=idx.get(a[i:i+K])
    if not c: i+=1; continue
    best=(0,0)
    for j in c:
        n=K
        while i+n<len(a) and j+n<len(b) and a[i+n]==b[j+n]: n+=1
        if n>best[0]: best=(n,j)
    n,j=best
    out.append((la+i,la+i+n-1,n,lb+j,lb+j+n-1)); i+=n
for o in out: print("A $%04X-$%04X len %d  <-> B $%04X-$%04X"%o)
