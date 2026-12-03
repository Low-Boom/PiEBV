#!/usr/bin/env python3
"""Parallel runs of two different nets on one layer (a crosstalk screen, no field solution).

    python3 parallel_check.py PCB [max edge gap mm, default 0.5]

For each pair of nets: the length where two tracks are parallel with an edge gap below the limit,
and the smallest gap. Plane nets are not included.
"""
import sys, math, collections
import pcbnew

PLANE = ('GND', '+3V3', '+5V', '+VCAM', '+12V', '/VBUS_SW', '/VBUS_PD', '/+5V_PD', '+1V8', '/+12V_FAN')
LIM = float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
M = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
segs = []
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T or t.GetNetname() in PLANE:
        continue
    a, c = (M(t.GetStart().x), M(t.GetStart().y)), (M(t.GetEnd().x), M(t.GetEnd().y))
    L = math.hypot(c[0] - a[0], c[1] - a[1])
    if L > 0.05:
        segs.append((t.GetLayer(), t.GetNetname(), a, c, L, M(t.GetWidth())))
pair = collections.defaultdict(lambda: [0.0, 9.9, None])
for i, (l1, n1, a1, c1, L1, w1) in enumerate(segs):
    ux, uy = (c1[0] - a1[0]) / L1, (c1[1] - a1[1]) / L1
    for l2, n2, a2, c2, L2, w2 in segs[i + 1:]:
        if l1 != l2 or n1 == n2:
            continue
        vx, vy = (c2[0] - a2[0]) / L2, (c2[1] - a2[1]) / L2
        if abs(ux * vy - uy * vx) > 0.02:
            continue
        d = abs((a2[0] - a1[0]) * (-uy) + (a2[1] - a1[1]) * ux)
        gap = d - (w1 + w2) / 2
        if gap >= LIM:
            continue
        s = sorted(((a2[0] - a1[0]) * ux + (a2[1] - a1[1]) * uy, (c2[0] - a1[0]) * ux + (c2[1] - a1[1]) * uy))
        ov = min(L1, s[1]) - max(0.0, s[0])
        if ov > 0.05:
            p = pair[tuple(sorted((n1, n2)))]
            p[0] += ov
            if gap < p[1]:
                p[1], p[2] = gap, (b.GetLayerName(l1), round(a2[0], 1), round(a2[1], 1))
grp = lambda n: ''.join(ch for ch in n.lstrip('/') if not ch.isdigit())
print('%-24s %-24s %8s %8s  at' % ('net', 'net', 'mm', 'min gap'))
for (n1, n2), (ln, gap, at) in sorted(pair.items(), key=lambda q: -q[1][0]):
    if ln >= 3.0:
        print('%-24s %-24s %8.1f %8.2f  %s%s' % (n1, n2, ln, gap, at, '   (same group)' if grp(n1) == grp(n2) else ''))
