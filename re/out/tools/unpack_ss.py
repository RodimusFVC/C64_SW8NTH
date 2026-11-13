#!/usr/bin/env python3
"""Unpack Synth Sample's relocation-packed player (emulates installer at $4A1A..$4A72) and compare with Swinth.
VERIFIED from ss.bin disassembly: stream at $3935; 00 xx: xx==00 -> literal 0; xx in 1..7F -> END; xx>=80 -> byte = base_hi + (xx&7F)."""
import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import sys
IN=ROOT + 're/input/'
ss=open(IN+'synthsample.prg','rb').read()[2:]; SB=0x801
sw=open(IN+'swinth.bin','rb').read(); WB=0x801
def unpack(base_hi, start=0x3935):
    out=bytearray(); p=start-SB
    while True:
        b=ss[p]
        if b!=0: out.append(b); p+=1; continue
        p+=1; c=ss[p]
        if c==0: out.append(0)
        elif c<0x80: break
        else: out.append((base_hi+(c&0x7F))&0xFF)
        p+=1
    return bytes(out), p+SB
if __name__=='__main__':
    e0,endp=unpack(0xE0); n0,_=unpack(0x90)
    print('unpacked len',len(e0),'stream ended at $%04X'%endp)
    sw_pl=sw[0x1378-WB:0x2378-WB]
    print('swinth player block len',len(sw_pl))
    d=[i for i in range(len(n0)) if n0[i]!=sw_pl[i]]
    print('diffs vs swinth (relocated to $90):',len(d))
    for i in d[:60]: print('  $%04X  ss->%02X  swinth %02X'%(0x9000+i,n0[i],sw_pl[i]))
    tail=sw_pl[len(n0):]
    print('swinth bytes after unpacked region nonzero:',sum(1 for b in tail if b))
    # song data
    sd_sw=sw[0x2378-WB:0x50B8-WB]; sd_ss=ss[0x0BFA-SB:0x3935-SB]
    print('songdata len sw',len(sd_sw),'ss',len(sd_ss))
    dd=[i for i in range(min(len(sd_sw),len(sd_ss))) if sd_sw[i]!=sd_ss[i]]
    print('song data diffs:',[('$%04X'%(0xA000+i),'%02X'%sd_ss[i],'%02X'%sd_sw[i]) for i in dd])
