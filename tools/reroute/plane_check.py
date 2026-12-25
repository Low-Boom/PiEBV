#!/usr/bin/env python3
"""Reference plane below each signal track: F.Cu over In1 (GND), B.Cu over In2 (islands).

    python3 plane_check.py PCB [out.json]
    python3 plane_check.py RESULT.json          (the gate only, on a stored result)

A point of a track is "open" when the plane layer has no copper below it. Open points nearer than
1.0 mm to a hole of the track's own net (its via or pin) are not counted: a line must pass its own
clearance hole. A "crossing" is a run of open points, or a change from one island to another.
Exit 1 if a timing net changes island in one segment, meets a different island at an open segment
endpoint, or has more open length than OPEN_MAX.
"""
import sys, json, math, re

# the timing nets of docs/design/REROUTE.md: camera lines, pulse lanes, PWM_Trig, PWM_1MHz, PIXRST_GATE
TIMING = re.compile(r'/((Sync|Trigger|TDRSTN)\d(_C)?|_PULSE_OUT_CH\d|PWM_Trig|PWM_1MHz|PIXRST_GATE)$')
# shortcut: 0.45 mm is the largest open length of a timing net on the released board (PWM_1MHz), not a reviewed limit; replace it when a design-reviewed limit exists
OPEN_MAX = 0.45


def gate(res):
    if not any(TIMING.match(n) for n in res):
        sys.exit('plane_check: no timing nets')
    bad = 0
    for n, r in sorted(res.items()):
        if TIMING.match(n) and (r['island'] or r['open_mm'] > OPEN_MAX):
            bad += 1
            print('plane_check: %s: open %.2f mm (limit %.2f), island changes %s' % (n, r['open_mm'], OPEN_MAX, r['island']), file=sys.stderr)
    sys.exit(1 if bad else 0)


if sys.argv[1].endswith('.json'):
    gate(json.load(open(sys.argv[1])))
import pcbnew

PLANE = ('GND', '+3V3', '+5V', '+VCAM', '+12V', '/VBUS_SW')
M = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
fill = {pcbnew.F_Cu: [], pcbnew.B_Cu: []}
for z in b.Zones():
    if z.GetIsRuleArea():
        continue
    if z.GetLayer() == pcbnew.In1_Cu:
        fill[pcbnew.F_Cu].append((z.GetNetname(), z.GetFilledPolysList(pcbnew.In1_Cu)))
    if z.GetLayer() == pcbnew.In2_Cu:
        fill[pcbnew.B_Cu].append((z.GetNetname(), z.GetFilledPolysList(pcbnew.In2_Cu)))
holes = {}
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        holes.setdefault(t.GetNetname(), []).append((t.GetPosition().x, t.GetPosition().y))
for f in b.GetFootprints():
    for p in f.Pads():
        if p.HasHole():
            holes.setdefault(p.GetNetname(), []).append((p.GetPosition().x, p.GetPosition().y))

out = {}
for t in b.GetTracks():
    n = t.GetNetname()
    if t.Type() == pcbnew.PCB_VIA_T or n in PLANE or t.GetLayer() not in fill:
        continue
    a, c = t.GetStart(), t.GetEnd()
    L = M(t.GetLength())
    k = max(1, int(L / 0.05))
    r = out.setdefault(n, {'F.Cu': 0.0, 'B.Cu': 0.0, 'open_mm': 0.0, 'over': {}, 'runs': []})
    r[t.GetLayerName()] += L
    seq = []
    for i in range(k + 1):
        x, y = a.x + (c.x - a.x) * i // k, a.y + (c.y - a.y) * i // k
        p = pcbnew.VECTOR2I(int(x), int(y))
        under = next((zn for zn, poly in fill[t.GetLayer()] if poly.Contains(p)), None)
        if under is None and any(math.hypot(x - hx, y - hy) < 1.0e6 for hx, hy in holes.get(n, ())):
            under = 'own hole'
        seq.append((under, M(x), M(y)))
    step = L / k
    for (u, x, y) in seq[:-1]:
        key = u or 'open'
        r['over'][key] = r['over'].get(key, 0.0) + step
        if u is None:
            r['open_mm'] += step
    r['runs'].append((t.GetLayerName(), seq))

rows = []
for n, r in out.items():
    # crossings: count for each segment the changes of plane, 'own hole' ignored
    cross = []
    island = []                            # a connected track component visits more than one plane island
    runs = r['runs']
    parent = list(range(len(runs)))
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    ends = {}                              # shared endpoints, including open and own-hole endpoints
    for i, (layer, seq) in enumerate(runs):
        last = None
        for u, x, y in seq:
            if u == 'own hole':
                continue
            if last is not None and u != last[0]:
                cross.append((layer, last[0] or 'open', u or 'open', round(x, 2), round(y, 2)))
            last = (u, x, y)
        for u, x, y in (seq[0], seq[-1]):
            key = (layer, x, y)
            if key in ends:
                a, b = root(i), root(ends[key])
                if a != b:
                    parent[b] = a
            else:
                ends[key] = i
    points = {}
    for i, (layer, seq) in enumerate(runs):
        for u, x, y in seq:
            if u and u != 'own hole':
                points.setdefault(root(i), {}).setdefault(u, (layer, x, y))
    for pp in points.values():
        if len(pp) > 1:
            (a, _), (b, (layer, x, y)) = sorted(pp.items())[:2]
            island.append((layer, a, b, round(x, 2), round(y, 2)))
    r['changes'] = cross
    r['island'] = island
    del r['runs']
    r['over'] = {k: round(v, 2) for k, v in r['over'].items()}
    for k in ('F.Cu', 'B.Cu', 'open_mm'):
        r[k] = round(r[k], 2)
    rows.append((r['open_mm'], len(cross), n))
if len(sys.argv) > 2:
    json.dump(out, open(sys.argv[2], 'w'), indent=1)
print('%-22s %7s %7s %8s %8s  over (mm)' % ('net', 'F.Cu', 'B.Cu', 'open mm', 'changes'))
for o, c, n in sorted(rows, reverse=True):
    r = out[n]
    if o > 0.05 or c:
        print('%-22s %7.1f %7.1f %8.2f %8d  %s' % (n, r['F.Cu'], r['B.Cu'], o, c, r['over']))
print('nets checked: %d, with open length or plane changes: %d' % (len(rows), sum(1 for o, c, n in rows if o > 0.05 or c)))
gate(out)
