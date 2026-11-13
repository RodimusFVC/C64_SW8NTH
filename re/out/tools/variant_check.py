import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import sys; sys.path.insert(0,ROOT + 're/out/tools')
import run_player as R
PATCH={0xA544:0x4C,0xC406:0x08,0xC8FB:0x3F,0xCB72:0xEF,0xCBF2:0x4E}   # Synth Sample values
def runsong(n,patch):
    S=R.Sess()
    if patch:
        for a,v in PATCH.items(): S.m[a]=v
    S.cmd(0x0A); S.play(5); S.log=[]; S.tick=0
    S.cmd(R.SONG_CMD[n]); fin=S.play(900)
    return S.log,S.tick
for n in (2,8,9):
    a,ta=runsong(n,False); b,tb=runsong(n,True)
    # first differing entry
    i=0
    while i<min(len(a),len(b)) and a[i]==b[i]: i+=1
    print('song',n,'swinth ticks',ta,'synth-patched ticks',tb,'events',len(a),len(b),'first diff idx',i, a[i] if i<len(a) else None, b[i] if i<len(b) else None)
    sa=set(a); sb=set(b)
    print('   only-in-swinth',len(sa-sb),'only-in-synth',len(sb-sa))
    d1=sorted(sa-sb)[:6]; d2=sorted(sb-sa)[:6]; print('   swinth-only sample',d1); print('   synth-only sample',d2)
