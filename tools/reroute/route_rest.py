#!/usr/bin/env python3
"""Step 5: all nets that are still open. Short nets first; 0.25 mm tracks, 0.2 mm where 0.25 mm does not fit.

    python3 route_rest.py PCB [--fill]
"""
import sys
import pcbnew
from rlib import Board
from maze import Grid, connect, components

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


for spec in ('U17.8', 'U17.10'):        # 0.65 mm pitch: straight out between the two plane vias
    v = brd.pad(spec)
    brd.track(brd.padnet(spec), 'F', [v, (v[0], 74.9)], 0.2)
v = brd.pad('U18.6')                    # out to the left before other tracks close this pin in
brd.track('/LASER_PWR_OK', 'F', [v, (219.3, v[1])], 0.25)

FIRST = ['/LASER_PWR_OK', '/PIXRST_GATE', '/PWM_TRIG_TAP', 'Net-(U17-ADJ)', 'Net-(U17-BYP)',
         'Net-(J17-CC1)', 'Net-(J17-CC2)']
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
if '--fill' in sys.argv:
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
brd.save()
