import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import sys
IN=ROOT + 're/input/'
sw=open(IN+'swinth.bin','rb').read(); WB=0x801
def prg(n): d=open(IN+n,'rb').read(); return d[0]|d[1]<<8, d[2:]
hl,h=prg('hires.o.prg'); sl,s=prg('swish.o.prg')
print('hires.o load $%04X len %d ; swish.o load $%04X len %d'%(hl,len(h),sl,len(s)))
def cmp(name,orig,orgbase,swaddr):
    seg=sw[swaddr-WB:swaddr-WB+len(orig)]
    d=[i for i in range(len(orig)) if orig[i]!=seg[i]]
    print(name,'-> swinth $%04X..$%04X, %d differing bytes'%(swaddr,swaddr+len(orig)-1,len(d)))
    for i in d: print('   +%03X orig($%04X)=%02X swinth($%04X)=%02X'%(i,orgbase+i,orig[i],swaddr+i,seg[i]))
if len(sys.argv)>9:
    cmp('hires.o',h,hl,int(sys.argv[1],16)); cmp('swish.o',s,sl,int(sys.argv[2],16))

def norm(name,orig,orgbase,swaddr):
    shift=orgbase-swaddr
    seg=sw[swaddr-WB:swaddr-WB+len(orig)]
    un=[]
    for i in range(len(orig)):
        if orig[i]==seg[i]: continue
        ok=False
        for j in (i-1,i):
            if 0<=j<len(orig)-1:
                w=orig[j]|orig[j+1]<<8; v=seg[j]|seg[j+1]<<8
                if (w-shift)&0xFFFF==v: ok=True
        # lowercase->uppercase text
        if not ok and 0x61<=orig[i]<=0x7A and seg[i]==orig[i]-0x20: ok=True
        if not ok: un.append(i)
    # group runs
    runs=[]
    for i in un:
        if runs and i-runs[-1][1]<=2: runs[-1][1]=i
        else: runs.append([i,i])
    print(name,'shift $%04X: unexplained diff bytes %d in %d runs'%(shift&0xFFFF,len(un),len(runs)))
    for a,b in runs[:60]: print('   +%03X..+%03X  orig $%04X..  swinth $%04X..  %s -> %s'%(a,b,orgbase+a,swaddr+a,orig[a:b+1].hex(),seg[a:b+1].hex()))
if len(sys.argv)>3:
    norm('hires.o',h,hl,int(sys.argv[1],16)); norm('swish.o',s,sl,int(sys.argv[2],16))
