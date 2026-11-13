import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import sys, collections
sys.path.insert(0,ROOT + 're/out/tools')
import decode_songs as D
sw=open(ROOT + 're/out/songs.bin','rb').read()
ss=open(ROOT + 're/input/synthsample.prg','rb').read()[2:][0x0BFA-0x801:0x3935-0x801]
base=0xA000
# collect all event starts via static walk for all songs/voices
starts={}
tbl=[[sw[n*8+i*2]|sw[n*8+i*2+1]<<8 for i in range(3)] for n in range(11)]
def walk(song,vi,data):
    seen={}; todo=[base+tbl[song][vi]+1]
    while todo:
        a=todo.pop()
        while a not in seen and base<=a<base+len(data):
            c=data[a-base]
            if c not in D.LEN: break
            seen[a]=c; L=D.LEN[c]
            if c==8: todo.append(a+D.s16(data[a-base+1],data[a-base+2])+7)
            elif c==10: todo.append(a+D.s16(data[a-base+1],data[a-base+2])+3)
            elif c==12: break
            elif c==15:
                p=data[a-base+1]
                if p: todo.append(base+tbl[p-1][vi]+1)
            a+=L
    return seen
for addr in (0xA544,0xC406,0xC8FB,0xCB72,0xCBF2):
    for song in range(9):
        for vi in range(3):
            seen=walk(song,vi,sw)
            for a,c in seen.items():
                if a<=addr<a+D.LEN[c]:
                    print('$%04X in song %d voice %d event @$%04X cmd %s: swinth %s | synth %s'%(addr,song+1,vi+1,a,D.CMDNAME[c],sw[a-base:a-base+D.LEN[c]].hex(' '),ss[a-base:a-base+D.LEN[c]].hex(' ')))
