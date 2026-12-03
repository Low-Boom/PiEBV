#!/usr/bin/env python3
"""Power: plane zones, In2 islands, wide local power tracks, one plane via for each SMD power pad.

    python3 route_power.py PiEBV_Pico.kicad_pcb
"""
import sys
import pcbnew
from rlib import Board, MM, TOMM
from maze import Grid, connect, cell, pos, NX, NY

brd = Board(sys.argv[1])
b = brd.b
pad = brd.pad

# In2 islands: net -> rectangles (x1, y1, x2, y2). +5V has priority 1, the others 2 (they cut +5V).
ISLANDS = {      # rectangles: where a plane via of the net can go
    '+3V3': [(139.5, 30.5, 265.0, 37.8), (139.5, 37.6, 146.0, 44.5), (236.8, 37.6, 265.0, 46.5)],
    '+5V': [(130.5, 46.9, 227.8, 129.5), (130.5, 30.5, 139.0, 47.1), (227.6, 106.5, 248.0, 114.0),
            (196.0, 38.3, 217.0, 47.1)],
    '+VCAM': [(172.0, 74.5, 207.5, 97.0), (135.5, 85.5, 218.5, 129.5), (228.4, 47.0, 232.4, 88.5),
              (228.4, 39.5, 234.2, 51.5)],
    '+12V': [(234.8, 48.5, 250.5, 79.7), (243.5, 79.5, 250.5, 100.5)],
    '/VBUS_SW': [(235.5, 80.3, 242.9, 104.5), (235.5, 101.2, 269.5, 104.5), (266.2, 101.2, 274.0, 128.5)],
}
OUTLINE = {      # the same areas as one outline for each zone
    '+3V3': [(139.5, 30.5), (265, 30.5), (265, 46.5), (236.8, 46.5), (236.8, 37.8), (146, 37.8), (146, 44.5),
             (139.5, 44.5)],
    '+5V': [(130.5, 30.5), (139, 30.5), (139, 46.9), (196, 46.9), (196, 38.3), (217, 38.3), (217, 46.9),
            (227.8, 46.9), (227.8, 106.5), (248, 106.5), (248, 114), (227.8, 114), (227.8, 129.5), (130.5, 129.5)],
    # +VCAM: one island below the camera buffers and all B.Cu camera lines, one at the mux U20.
    # A 0.5 mm track joins them (VCAM_LINK), so that the +5V island can go between them.
    '+VCAM': [(172, 74.5), (207.5, 74.5), (207.5, 85.5), (218.5, 85.5), (218.5, 129.5), (135.5, 129.5),
              (135.5, 85.5), (172, 85.5)],
    '+VCAM mux': [(228.4, 39.5), (234.2, 39.5), (234.2, 51.5), (232.4, 51.5), (232.4, 88.5), (228.4, 88.5)],
    '+12V': [(234.8, 48.5), (250.5, 48.5), (250.5, 100.5), (243.5, 100.5), (243.5, 79.7), (234.8, 79.7)],
    '/VBUS_SW': [(235.5, 80.3), (242.9, 80.3), (242.9, 101.2), (274, 101.2), (274, 128.5), (266.2, 128.5),
                 (266.2, 104.5), (235.5, 104.5)],
}
PRIO = {'+5V': 1}
WIDE = ['/VBUS_PD', '/+5V_PD', 'Net-(U15-SW)', '/+12V_FAN']          # 0.5 mm tracks, no island
NARROW = ['Net-(U15-BST)', '+1V8']
PLANE = ['GND'] + list(ISLANDS)

brd.clear(PLANE + WIDE + NARROW)
for z in list(b.Zones()):
    if not z.GetIsRuleArea() or z.GetZoneName().startswith('no pour:'):
        b.RemoveNative(z)


def zone(net, layer, rect, prio=0, name=''):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNet(brd.net(net))
    z.SetZoneName(name)
    z.SetAssignedPriority(prio)
    z.SetMinThickness(MM(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.3))
    z.SetThermalReliefSpokeWidth(MM(0.4))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    if len(rect) == 4 and not isinstance(rect[0], tuple):
        x1, y1, x2, y2 = rect
        rect = ((x1, y1), (x2, y1), (x2, y2), (x1, y2))
    for x, y in rect:
        z.AppendCorner(pcbnew.VECTOR2I(MM(x), MM(y)), -1)
    b.Add(z)
    return z


FULL = (130.0, 30.0, 290.0, 130.0)
for layer, name in ((pcbnew.F_Cu, 'GND F.Cu'), (pcbnew.In1_Cu, 'GND plane In1'), (pcbnew.In2_Cu, 'GND In2'),
                    (pcbnew.B_Cu, 'GND B.Cu')):
    zone('GND', layer, FULL, 0, name)
for name, outline in OUTLINE.items():
    net = name.split(' ')[0]
    zone(net, pcbnew.In2_Cu, outline, PRIO.get(net, 2), '%s island' % name.lstrip('/'))
for spec in ('U20.1',):                # too small for thermal spokes; it has its own track and via
    ref, num = spec.split('.')
    for p in brd.fp[ref].Pads():
        if p.GetNumber() == num:
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_NONE)


def in_island(net, p, shrink=0.7):
    if net == 'GND':
        return True
    if PRIO.get(net, 2) < 2 and any(r[0] - 0.7 <= p[0] <= r[2] + 0.7 and r[1] - 0.7 <= p[1] <= r[3] + 0.7
                                    for n, rs in ISLANDS.items() if PRIO.get(n, 2) == 2 for r in rs):
        return False                   # an island with a higher priority has this area
    return any(r[0] + shrink <= p[0] <= r[2] - shrink and r[1] + shrink <= p[1] <= r[3] - shrink
               for r in ISLANDS[net])


# exposed pads: thermal vias in the pad
for p in ((276.5, 103.9), (276.5, 105.7), (240.3, 79.0), (241.7, 79.0)):
    brd.via('GND', p)

# Exact escape tracks for the fine-pitch parts. The grid router starts at the last point.
def u20(pin, dx, dy, straight):
    x, y = pad('U20.' + pin)
    s = 1 if dx > 0 else -1
    return [(x, y), (x + s * straight, y), (x + s * straight + dx, y + dy)]


ESCAPE = {
    ('U20', '1'): u20('1', 0.6, 0.6, 0.56), ('U20', '2'): u20('2', 0.8, 0.8, 0.96),
    ('U20', '3'): u20('3', 0.8, -0.8, 0.96), ('U20', '4'): u20('4', 0.6, -0.6, 0.56),
    ('U20', '5'): u20('5', -0.6, -0.6, 0.56), ('U20', '7'): u20('7', -0.6, 0.6, 0.96),
    ('U16', '3'): [pad('U16.3'), (246.7, pad('U16.3')[1]), (247.3, pad('U16.3')[1] - 0.6)],
}
for (ref, pin), pts in ESCAPE.items():
    n = brd.padnet(ref + '.' + pin)
    if n in PLANE + NARROW:
        brd.track(n, 'F', pts, 0.2)
a5, a6 = pad('U20.5'), pad('U20.6')                      # the two +3V3 pins share one escape
brd.track('+3V3', 'F', [a6, (a5[0] - 0.56, a6[1]), (a5[0] - 0.56, a5[1])], 0.2)
ESCAPE[('U20', '6')] = ESCAPE[('U20', '5')]
g = pad('U16.2')                                         # U16 GND: the middle pin, straight out to a via
brd.track('GND', 'F', [g, (247.45, g[1])], 0.2)
brd.via('GND', (247.45, g[1]))
a, c = pad('U16.1'), pad('C15.1')                        # +5V_PD passes below that via
brd.track('/+5V_PD', 'F', [a, (246.75, a[1]), (246.95, a[1] + 0.2), (c[0], a[1] + 0.2)], 0.4)
DONE = {('U16', '2'), ('U20', '6')}

# J17: the two VBUS pads join on B.Cu, so that the CC pads between them can go out on F.Cu
for name in ('A9', 'B9'):
    v = pad('J17.' + name)
    brd.track('/VBUS_PD', 'F', [v, (280.9, v[1])], 0.5)
    for x in (281.8, 280.9):
        brd.via('/VBUS_PD', (x, v[1]))
for x in (281.8, 280.9):
    brd.track('/VBUS_PD', 'B', [(x, pad('J17.A9')[1]), (x, pad('J17.B9')[1])], 0.5)
for name in ('A5', 'B5'):
    v = pad('J17.' + name)
    brd.track(brd.padnet('J17.' + name), 'F', [v, (280.0, v[1])], 0.2)

# ---- wide local nets ------------------------------------------------------------------------
g5 = Grid(brd, 0.5)
fails = 0
for n in WIDE:
    fails += connect(g5, n, 0.5, layers=('F',))

# ---- one plane via for each SMD pad of a plane net -----------------------------------------
g3 = Grid(brd, 0.3)
count = {}
for net in PLANE:
    code = brd.net(net).GetNetCode()
    pads = []
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetCode() == code and not p.HasHole() and p.IsOnLayer(pcbnew.F_Cu):
                pads.append((f.GetReference(), p))
    vias = [(TOMM(t.GetPosition().x), TOMM(t.GetPosition().y)) for t in b.GetTracks()
            if t.Type() == pcbnew.PCB_VIA_T and t.GetNetCode() == code]
    for ref, p in sorted(pads, key=lambda q: (q[1].GetPosition().x, q[1].GetPosition().y)):
        bb = p.GetBoundingBox()
        if any(TOMM(bb.GetLeft()) <= v[0] <= TOMM(bb.GetRight()) and TOMM(bb.GetTop()) <= v[1] <= TOMM(bb.GetBottom())
               for v in vias):
            continue                                   # exposed pad with its own vias
        c = (TOMM(p.GetPosition().x), TOMM(p.GetPosition().y))
        if (ref, p.GetNumber()) in DONE:
            continue
        start = ESCAPE.get((ref, p.GetNumber()), [c])[-1]     # pad centre, or the end of its escape track
        ix, iy = cell(start)
        goal = lambda jx, jy, l, net=net, code=code: g3.via_ok(jx, jy, code) and in_island(net, pos(jx, jy))
        path = None
        hpt = None
        if net != 'GND' and not in_island(net, start, 1.5):      # far pad: aim at the nearest island point
            q = min(((min(max(start[0], r[0] + 1.5), r[2] - 1.5), min(max(start[1], r[1] + 1.5), r[3] - 1.5))
                     for r in ISLANDS[net]), key=lambda q: abs(q[0] - start[0]) + abs(q[1] - start[1]))
            hpt = cell(q)
        for m, layers in ((30, ('F',)), (80, ('F',)), (400, ('F', 'B'))):
            win = (max(0, ix - m), max(0, iy - m), min(NX - 1, ix + m), min(NY - 1, iy + m))
            path = g3.search(code, [(ix, iy, 'F')], goal, hpt=hpt, layers=layers, window=win, limit=1500000)
            if path:
                break
        if not path:
            print('  NO PLANE VIA for %s.%s (%s)' % (ref, p.GetNumber(), net))
            fails += 1
            continue
        g3.commit(net, path, 0.3, start_pt=start, via_end=True)
        count[net] = count.get(net, 0) + 1
# ---- +VCAM: join the mux island and the camera island with one 0.5 mm track ------------------
g5 = Grid(brd, 0.5)
code = brd.net('+VCAM').GetNetCode()
ends = []
for want, rect in (((230.4, 86.5), (229.2, 80.0, 231.6, 87.7)), ((206.0, 86.5), (200.0, 76.0, 206.7, 96.0))):
    cx, cy = cell(want)
    best = min(((abs(i - cx) + abs(j - cy), i, j) for i in range(cx - 60, cx + 61) for j in range(cy - 60, cy + 61)
                if rect[0] <= pos(i, j)[0] <= rect[2] and rect[1] <= pos(i, j)[1] <= rect[3]
                and g5.via_ok(i, j, code) and g5.free('F', i, j, code) and g5.free('B', i, j, code)))
    ends.append((best[1], best[2]))
    brd.via('+VCAM', pos(best[1], best[2]))
    g5.add_via(code, pos(best[1], best[2]))
(ax, ay), (bx, by) = ends
path = g5.search(code, [(ax, ay, 'F'), (ax, ay, 'B')], lambda i, j, l: (i, j) == (bx, by), hpt=(bx, by),
                 window=(bx - 100, min(ay, by) - 200, ax + 100, max(ay, by) + 200), limit=4000000)
if path:
    g5.commit('+VCAM', path, 0.5, start_pt=pos(ax, ay), end_pt=pos(bx, by))
    print('VCAM link: via %s to via %s' % (pos(ax, ay), pos(bx, by)))
else:
    print('  NO VCAM LINK')
    fails += 1
g3 = Grid(brd, 0.3)
for n in NARROW:
    fails += connect(g3, n, 0.3)
print('plane vias:', count, ' failures:', fails, ' pruned:', brd.prune(set(PLANE + WIDE + NARROW)))

if '--fill' in sys.argv:
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
brd.save()
