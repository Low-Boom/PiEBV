#!/usr/bin/env python3
"""Step 5: GND vias at the camera vias, then all nets that are still open. Short nets first; 0.25 mm tracks, 0.2 mm where 0.25 mm does not fit.

    python3 route_rest.py PCB [--fill]
"""
import math
import re
import sys
import pcbnew
from rlib import Board, TOMM
from maze import Grid, connect, components, cell, pos

PLANE = ['GND', '+3V3', '+5V', '+VCAM', '+12V', '/VBUS_SW']
brd = Board(sys.argv[1])
b = brd.b
for z in b.Zones():
    z.UnFill()


def open_nets(grid):
    out = []
    for name in sorted({p.GetNetname() for f in b.GetFootprints() for p in f.Pads()}):
        if not name or name in PLANE or name.startswith('unconnected-'):
            continue
        comps = components(grid, name)
        if len(comps) > 1:
            xs = [c[0] for k in comps for c in k['src']]
            ys = [c[1] for k in comps for c in k['src']]
            out.append((max(xs) - min(xs) + max(ys) - min(ys), name))
    return [n for _, n in sorted(out)]


def stitch():
    """A GND via near each via of a camera line: the return current changes plane there (In1 to In2)."""
    g = Grid(brd, 0.25)
    gnd = brd.net('GND').GetNetCode()
    cam = re.compile(r'/(Sync|TDRSTN|Trigger)\d')
    segs = [((TOMM(t.GetStart().x), TOMM(t.GetStart().y)), (TOMM(t.GetEnd().x), TOMM(t.GetEnd().y)))
            for t in b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T and cam.match(t.GetNetname())]
    pads = [p.GetBoundingBox() for f in b.GetFootprints() for p in f.Pads()]
    vias = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    gv = [(TOMM(v.GetPosition().x), TOMM(v.GetPosition().y)) for v in vias if v.GetNetCode() == gnd]
    gv += [(TOMM(p.GetPosition().x), TOMM(p.GetPosition().y)) for f in b.GetFootprints() for p in f.Pads()
           if p.HasHole() and p.GetNetCode() == gnd]

    def dseg(p, a, c):
        dx, dy = c[0] - a[0], c[1] - a[1]
        ll = dx * dx + dy * dy
        u = 0 if ll == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / ll))
        return math.hypot(p[0] - a[0] - u * dx, p[1] - a[1] - u * dy)

    dist = []
    for v in sorted((v for v in vias if cam.match(v.GetNetname())), key=lambda v: (v.GetPosition().y, v.GetPosition().x)):
        c = (TOMM(v.GetPosition().x), TOMM(v.GetPosition().y))
        found = None
        for k in range(10, 41):                      # rings from 1.0 mm to 4.0 mm
            r = k / 10.0
            if any(math.hypot(q[0] - c[0], q[1] - c[1]) <= r for q in gv):
                break                                # a GND via or GND pin is already this near
            for a in range(0, 360, 15):
                q = pos(*cell((c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)))))
                ix, iy = cell(q)
                if not g.via_ok(ix, iy, gnd) or min(dseg(q, s, e) for s, e in segs) < 1.0:
                    continue                         # never nearer than 1.0 mm to a camera track
                w = pcbnew.VECTOR2I(pcbnew.FromMM(q[0]), pcbnew.FromMM(q[1]))
                if any(bb.Contains(w) for bb in pads):
                    continue
                found = q
                break
            if found:
                brd.via('GND', found)
                g.add_via(gnd, found)
                gv.append(found)
                break
        dist.append(min(math.hypot(q[0] - c[0], q[1] - c[1]) for q in gv))
    print('GND via or pin nearest to each camera via: max %.1f mm, more than 2 mm: %d of %d'
          % (max(dist), sum(d > 2.0 for d in dist), len(dist)))


stitch()
for spec in ('U17.8', 'U17.10'):        # 0.65 mm pitch: straight out between the two plane vias
    v = brd.pad(spec)
    brd.track(brd.padnet(spec), 'F', [v, (v[0], 74.9)], 0.2)
v = brd.pad('U18.6')                    # out to the left before other tracks close this pin in
brd.track('/LASER_PWR_OK', 'F', [v, (219.3, v[1])], 0.25)

# The tap of the calibration phase detector: R78 pad 1 is on the Trigger6 track. The track is cut in two at the
# pad so that the two ends are in the pad; the track length does not change.
tap = brd.pad('R78.1')
for t in list(b.GetTracks()):
    if t.Type() == pcbnew.PCB_VIA_T or t.GetNetname() != '/Trigger6':
        continue
    s, e = t.GetStart(), t.GetEnd()
    if s.x == e.x and abs(TOMM(s.x) - tap[0]) < 0.6 and min(s.y, e.y) < pcbnew.FromMM(tap[1]) < max(s.y, e.y):
        cut = (TOMM(s.x), tap[1])
        t.SetEnd(pcbnew.VECTOR2I(s.x, pcbnew.FromMM(tap[1])))
        brd.track('/Trigger6', 'F', [cut, (TOMM(e.x), TOMM(e.y))], TOMM(t.GetWidth()))
        print('Trigger6 track cut at the R78 pad: (%.3f, %.3f)' % cut)
        break
else:
    raise SystemExit('no Trigger6 track at the R78 pad')

FIRST = ['/LASER_PWR_OK', '/PIXRST_GATE', '/PWM_Trig', '/EXT_SYNC_GPIO', 'Net-(U17-ADJ)', 'Net-(U17-BYP)',
         'Net-(J17-CC1)', 'Net-(J17-CC2)', '/CAL_ADC']     # CAL_ADC: the longest net (80 mm), before the short nets close its path
# Trigger and External Sync nets: F.Cu (above the full GND plane In1) where a path exists. A B.Cu track would
# cross the gaps between the In2 islands. Parts that F.Cu cannot complete go to the general pass below.
# The clock switch nets follow on F.Cu below the relocated J20/R29: a B.Cu track there can close the thermal spokes of J20 pin 2.
g = Grid(brd, 0.25)
for n in ('/PWM_Trig', '/EXT_SYNC_GPIO', '/CLK_SEL', '/EXT_SYNC_DRIVE_RAW', '/CAL_SYNC'):
    if connect(g, n, 0.25, layers=('F',), limit=4000000):
        print('F.Cu only: not complete,', n)
left = None
for width in (0.25, 0.2):
    g = Grid(brd, width)
    nets = open_nets(g)
    print('width %.2f: %d open nets' % (width, len(nets)))
    nets = [n for n in FIRST if n in nets] + [n for n in nets if n not in FIRST]
    left = [n for n in nets if connect(g, n, width, limit=4000000)]
    if not left:
        break
print('not complete:', left)
print('pruned:', brd.prune(set(left) | {'/LASER_PWR_OK', 'Net-(U17-ADJ)', 'Net-(U17-BYP)'}), ' tees split:', brd.split_tees())
# Remove segments that are drawn two times (same net, layer, ends and width).
seen, dup = set(), []
for t in b.Tracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        continue
    k = (t.GetNetname(), t.GetLayer(), t.GetWidth()) + tuple(sorted([(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)]))
    if k in seen:
        dup.append(t)
    seen.add(k)
for t in dup:
    b.Remove(t)
print('duplicate segments removed:', len(dup))
if '--fill' in sys.argv:
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
brd.save()
