#!/usr/bin/env python3
"""Print the copper length and via count of the camera lines, from the board file."""
import sys, math, collections
import pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
ln, vias = collections.Counter(), collections.Counter()
for t in b.GetTracks():
    n = t.GetNetname()
    if t.Type() == pcbnew.PCB_VIA_T:
        vias[n] += 1
    else:
        ln[n] += pcbnew.ToMM(t.GetLength())
ok = True
names = ['/%s%d%s' % (g, i, e) for g in ('Sync', 'Trigger', 'TDRSTN') for i in range(1, 7) for e in ('', '_C')]
missing = [n for n in names if n not in ln]
if missing:                                # a changed net name must not give lengths of zero
    sys.exit('lencheck: no track on the net(s) %s' % ', '.join(missing))
for g in ('Sync', 'Trigger', 'TDRSTN'):
    v = [ln['/%s%d' % (g, i)] for i in range(1, 7)]
    c = [ln['/%s%d_C' % (g, i)] for i in range(1, 7)]
    nv = [vias['/%s%d' % (g, i)] for i in range(1, 7)]
    print('%-8s %s  spread %.4f mm, vias %s, stub %.3f mm (spread %.4f)' %
          (g, ' '.join('%.3f' % x for x in v), max(v) - min(v), nv, c[0], max(c) - min(c)))
    ok &= max(v) - min(v) < 0.01 and len(set(nv)) == 1
sys.exit(0 if ok else 1)
