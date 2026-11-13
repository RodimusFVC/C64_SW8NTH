import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import sys, os, subprocess, filecmp
T = os.path.dirname(os.path.abspath(__file__)); OUT = ROOT + 're/out/raw'
for n in range(1, 10):
    subprocess.run([sys.executable, '-I', T + '/run_player.py', OUT, 'single', str(n), '900'], check=True)
subprocess.run([sys.executable, '-I', T + '/run_player.py', OUT, 'chain', '900'], check=True)
for n in range(1, 10):
    a = '%s/song%02d.sidlog' % (OUT, n); b = '%s/chain%02d.sidlog' % (OUT, n)
    last = open(a).read().strip().split('\n')[-1]
    print(n, last, 'chain-identical' if filecmp.cmp(a, b, shallow=False) else 'CHAIN DIFFERS')
