import os; ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')) + os.sep   # repo root (2026-11-12 GitHub: was an absolute path)
import json, csv, os, numpy as np, collections
D = ROOT + 're/transcribe/02_buckaroo/'
sp = json.load(open(ROOT + 're/c64u/specs/02_buckaroo_banzai.json'))
ours = [(t, g, m, p['name']) for c in sp['chips'] for p in c['parts'] for t, g, m, d in p['notes'] if 'kick' not in p['name'] or t < 10000]
ours = [n for n in ours if not ('snare' in n[3] and n[0] < 10000)]
bp = [(float(r[0]), float(r[1]), int(r[2]), int(r[3])) for r in csv.reader(open(D + [f for f in os.listdir(D) if f.endswith('.csv')][0])) if r[0][0].isdigit()]
rb = np.load(D + 'beats.npy')
def tick(s):   # record seconds -> our tick (rec beat i = our beat i+4)
    b = np.interp(s, rb, np.arange(len(rb)))
    return 1 + 28 * (b + 4)
NAMES = 'C C# D D# E F F# G G# A A# B'.split()
miss, cov = [], 0
for s, e, m, v in bp:
    if not (rb[0] <= s <= rb[-1]) or not (55 <= m <= 96): continue
    t, te = tick(s), tick(e)
    hit = [n for n in ours if n[0] - 5 <= t <= n[0] + n[1] + 3 and (n[2] - m) % 12 == 0]
    if hit: cov += 1
    else: miss.append((t, te - t, m, v))
print('record mid notes in main theme: covered %d, not covered %d' % (cov, len(miss)))
print('uncovered by pitch:', sorted(collections.Counter(m for t, g, m, v in miss).items()))
print('uncovered by length (16ths):', sorted(collections.Counter(min(16, int(round(g / 7))) for t, g, m, v in miss).items()))
print('uncovered velocity median %d vs all %d' % (np.median([v for *_, v in miss]), np.median([b[3] for b in bp])))
by = collections.defaultdict(list)
for t, g, m, v in miss: by[int((t - 1) // (28 * 8))].append((t, g, m, v))
for k in sorted(by):
    L = sorted(by[k]); print('bar-pair %2d (beats %3d-%3d) n=%2d  ' % (k, 8 * k, 8 * k + 8, len(L)) + ' '.join('%s%d@%.1f/%d' % (NAMES[m % 12], m // 12 - 1, (t - 1) / 28 - 8 * k, round(g / 7)) for t, g, m, v in L[:14]))
print()
for b0, b1 in ((64, 80), (80, 96), (96, 112), (112, 128)):
    t0, t1 = 1 + 28 * b0, 1 + 28 * b1
    oc = collections.Counter()
    for t, g, m, nm in ours:
        if t0 <= t < t1: oc[(nm.split()[0], NAMES[m % 12])] += 1
    rc = collections.Counter(NAMES[m % 12] for s, e, m, v in bp if t0 <= tick(s) < t1)
    print('beats %d-%d  record pcs: %s' % (b0, b1, ' '.join('%s:%d' % kv for kv in rc.most_common(8))))
    byp = collections.defaultdict(list)
    for (p, n), c in oc.items(): byp[p].append('%s:%d' % (n, c))
    print('              ours: ' + ' | '.join('%s %s' % (p, ' '.join(v)) for p, v in byp.items()))
print()
def nn(m): return '%s%d' % (NAMES[m % 12], m // 12 - 1)
R = np.load(ROOT + 're/transcribe/02_buckaroo/analysis/bb_bass_R.npy')
for cyc in (0, 128):
  for b in range(cyc + 76, cyc + 116, 2):
    t0, t1 = 1 + 28 * b, 1 + 28 * (b + 2)
    ob = [nn(m) for t, g, m, nm in sorted(ours) if t0 <= t < t1 and nm.startswith('synth')]
    rbn = [nn(m) for s, e, m, v in sorted(bp) if t0 <= tick(s) < t1 and m < 55]
    rch = '+'.join(NAMES[i] for i in np.argsort(R[b + 4] + R[b + 5])[::-1][:2])
    print('beat %3d  ours %-28s rec bp %-34s rec bass chroma %s' % (b, ' '.join(ob), ' '.join(rbn[:8]), rch))
print('\nrecord notes 55-90 in the Eb section, our timeline (local shift -2 beats), per 8th slot, 3 cycles merged')
slot = collections.defaultdict(collections.Counter)
for s, e, m, v in bp:
    if not 55 <= m <= 90: continue
    tq = tick(s) - 56
    b = (tq - 1) / 28.0
    for cyc in (0, 128, 256):
        r = b - cyc
        if 76 <= r < 112:
            slot[int(round(r * 2)) / 2.0][nn(m)] += 1
for k in sorted(slot):
    print('%5.1f  %s' % (k, ' '.join('%s:%d' % kv for kv in slot[k].most_common(4))))
