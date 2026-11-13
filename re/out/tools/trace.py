#!/usr/bin/env python3
"""Recursive-descent 6502 tracer.
usage: trace.py BIN BASE ENTRY[,ENTRY...] OUT.info [--data START-END,...] [--label ADDR:name,...] [--stop ADDR,...]
Emits da65 info with Code ranges for traced bytes, ByteTable for the rest.
Prints external targets (outside image) and indirect jumps."""
import sys
L={}
# length by addressing mode
def setl(ops,n):
    for o in ops: L[o]=n
# build table: legal opcodes only
imp=[0x00,0x08,0x0A,0x18,0x28,0x2A,0x38,0x40,0x48,0x4A,0x58,0x60,0x68,0x6A,0x78,0x88,0x8A,0x98,0x9A,0xA8,0xAA,0xB8,0xBA,0xC8,0xCA,0xD8,0xE8,0xEA,0xF8]
imm=[0x09,0x29,0x49,0x69,0xA0,0xA2,0xA9,0xC0,0xC9,0xE0,0xE9]
zp=[0x05,0x06,0x24,0x25,0x26,0x45,0x46,0x65,0x66,0x84,0x85,0x86,0xA4,0xA5,0xA6,0xC4,0xC5,0xC6,0xE4,0xE5,0xE6]
zpx=[0x15,0x16,0x35,0x36,0x55,0x56,0x75,0x76,0x94,0x95,0xB4,0xB5,0xD5,0xD6,0xF5,0xF6,0x96,0xB6]
ind=[0x01,0x11,0x21,0x31,0x41,0x51,0x61,0x71,0x81,0x91,0xA1,0xB1,0xC1,0xD1,0xE1,0xF1]
absl=[0x0D,0x0E,0x20,0x2C,0x2D,0x2E,0x4C,0x4D,0x4E,0x6C,0x6D,0x6E,0x8C,0x8D,0x8E,0xAC,0xAD,0xAE,0xCC,0xCD,0xCE,0xEC,0xED,0xEE,
      0x19,0x1D,0x1E,0x39,0x3D,0x3E,0x59,0x5D,0x5E,0x79,0x7D,0x7E,0x99,0x9D,0xB9,0xBC,0xBD,0xBE,0xD9,0xDD,0xDE,0xF9,0xFD,0xFE]
rel=[0x10,0x30,0x50,0x70,0x90,0xB0,0xD0,0xF0]
setl(imp,1);setl(imm,2);setl(zp,2);setl(zpx,2);setl(ind,2);setl(absl,3);setl(rel,2)
def main():
    a=sys.argv[1:]
    data=open(a[0],'rb').read(); base=int(a[1],16)
    entries=[int(x,16) for x in a[2].split(',')]
    out=a[3]; end=base+len(data)
    opt={}
    i=4
    while i<len(a):
        opt[a[i]]=a[i+1]; i+=2
    stops=set(int(x,16) for x in opt.get('--stop','').split(',') if x)
    nodata=[]
    for r in opt.get('--data','').split(','):
        if r: s,e=r.split('-'); nodata.append((int(s,16),int(e,16)))
    seen={}  # addr->len
    ext=set(); indirect=[]; bad=[]
    work=list(entries); tag={}
    def indata(p): return any(s<=p<=e for s,e in nodata)
    while work:
        p=work.pop()
        while True:
            if p in seen or p<base or p>=end or indata(p): break
            op=data[p-base]
            if op not in L: bad.append(p); break
            n=L[op]
            if p+n>end: bad.append(p); break
            seen[p]=n
            if op in rel:
                t=p+2+((data[p-base+1]^128)-128); work.append(t); p+=2; continue
            if op in (0x20,0x4C):
                t=data[p-base+1]|data[p-base+2]<<8
                if base<=t<end: work.append(t)
                else: ext.add(t)
                if op==0x4C: break
                p+=3
                if p in stops: break
                continue
            if op==0x6C: indirect.append(p); break
            if op in (0x60,0x40): break
            if op==0x00: break
            p+=n
    # build ranges
    mark=bytearray(len(data))
    for p,n in seen.items():
        for k in range(n): mark[p-base+k]=1
    rng=[]; i=0
    while i<len(data):
        j=i
        while j<len(data) and mark[j]==mark[i]: j+=1
        rng.append((base+i,base+j-1,mark[i])); i=j
    with open(out,'w') as f:
        f.write("GLOBAL { STARTADDR $%04X; COMMENTS 0; };\n"%base)
        for s,e,m in rng:
            f.write("RANGE { START $%04X; END $%04X; TYPE %s; };\n"%(s,e,'Code' if m else 'ByteTable'))
        for l in opt.get('--label','').split(','):
            if l: ad,nm=l.split(':'); f.write('LABEL { NAME "%s"; ADDR $%s; };\n'%(nm,ad))
        # auto labels for branch/jump targets
        tg=set()
        for p in seen:
            op=data[p-base]
            if op in rel: tg.add(p+2+((data[p-base+1]^128)-128))
            elif op in (0x20,0x4C): tg.add(data[p-base+1]|data[p-base+2]<<8)
        for t in sorted(tg):
            if base<=t<end and not any(l.split(':')[0]=='%04X'%t for l in opt.get('--label','').split(',') if l):
                f.write('LABEL { NAME "L%04X"; ADDR $%04X; };\n'%(t,t))
    cb=sum(n for n in seen.values())
    print("code bytes",cb,"of",len(data))
    print("external targets:",' '.join('$%04X'%t for t in sorted(ext)))
    print("indirect jmp at:",' '.join('$%04X'%t for t in indirect))
    print("bad opcodes reached:",' '.join('$%04X'%t for t in bad))
    print("code ranges:",' '.join('$%04X-$%04X'%(s,e) for s,e,m in rng if m))
main()
