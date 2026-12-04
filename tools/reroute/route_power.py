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
    '+5V': [(130.5, 46.9, 227.8, 85.0), (218.8, 84.8, 227.8, 100.2), (130.5, 30.5, 139.0, 47.1),
            (196.0, 38.3, 217.0, 47.1)],
    '+VCAM': [(172.0, 74.5, 207.5, 85.5), (183.6, 85.3, 218.5, 89.9), (217.0, 89.7, 218.5, 104.7),
              (217.0, 100.7, 232.4, 104.7), (228.4, 47.0, 232.4, 104.7), (228.4, 39.5, 234.2, 51.5)],
    '+12V': [(234.8, 48.5, 250.5, 79.7), (243.5, 79.5, 250.5, 100.5)],
    '/VBUS_SW': [(235.5, 80.3, 242.9, 104.5), (235.5, 101.2, 269.5, 104.5), (266.2, 101.2, 274.0, 128.5)],
}
OUTLINE = {      # the same areas as one outline for each zone
    '+3V3': [(139.5, 30.5), (265, 30.5), (265, 46.5), (236.8, 46.5), (236.8, 37.8), (146, 37.8), (146, 44.5),
             (139.5, 44.5)],
    '+5V': [(130.5, 30.5), (139, 30.5), (139, 46.9), (196, 46.9), (196, 38.3), (217, 38.3), (217, 46.9),
            (227.8, 46.9), (227.8, 100.2), (218.8, 100.2), (218.8, 85.0), (130.5, 85.0)],
    # The area below all B.Cu camera lines (y > 85 to 90) has no island: In2 is GND there, so that these lines
    # have a GND reference on the two layers. +VCAM is one island: from the mux U20 down a strip, west below
    # U16, north in a 1.5 mm strip, then west to the camera buffers above the B.Cu camera lines.
    # U16 is on the +5V side of the strip, so that no island needs a link on another layer.
    '+VCAM': [(172, 74.5), (207.5, 74.5), (207.5, 85.5), (218.5, 85.5), (218.5, 100.7), (228.4, 100.7), (228.4, 39.5),
              (234.2, 39.5), (234.2, 51.5), (232.4, 51.5), (232.4, 104.7), (217.0, 104.7), (217.0, 89.9),
              (183.6, 89.9), (183.6, 85.5), (172, 85.5)],
    '+12V': [(234.8, 48.5), (250.5, 48.5), (250.5, 100.5), (243.5, 100.5), (243.5, 79.7), (234.8, 79.7)],
    '/VBUS_SW': [(235.5, 80.3), (242.9, 80.3), (242.9, 101.2), (274, 101.2), (274, 128.5), (266.2, 128.5),
                 (266.2, 104.5), (235.5, 104.5)],
}
PRIO = {'+5V': 1}
WIDE = ['Net-(U15-SW)', '/+12V_FAN']                                 # 0.5 mm tracks, no island
VBUS = '/VBUS_PD'                                                    # 1.0 mm where it fits, 0.5 mm at small pads
WIDE10 = ['/+5V_PD']                                                 # 1.0 mm: the buck output to U16
NARROW = ['Net-(U15-BST)', '+1V8']
PLANE = ['GND'] + list(ISLANDS)

brd.place('U16', 224.5, 93.0)             # on the +5V side of the +VCAM strip
brd.clear(PLANE + WIDE + WIDE10 + NARROW + [VBUS])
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
    ('U16', '3'): [pad('U16.3'), (pad('U16.3')[0] + 0.56, pad('U16.3')[1]), (pad('U16.3')[0] + 1.16, pad('U16.3')[1] - 0.6)],
}
for (ref, pin), pts in ESCAPE.items():
    n = brd.padnet(ref + '.' + pin)
    if n in PLANE + NARROW:
        brd.track(n, 'F', pts, 0.2)
a5, a6 = pad('U20.5'), pad('U20.6')                      # the two +3V3 pins share one escape
brd.track('+3V3', 'F', [a6, (a5[0] - 0.56, a6[1]), (a5[0] - 0.56, a5[1])], 0.2)
ESCAPE[('U20', '6')] = ESCAPE[('U20', '5')]
g = pad('U16.2')                                         # U16 GND: the middle pin, straight out to a via
brd.track('GND', 'F', [g, (g[0] + 1.31, g[1])], 0.2)
brd.via('GND', (g[0] + 1.31, g[1]))
a, c40 = pad('U16.1'), pad('C40.1')                      # +5V_PD: out of the pin, below that via, in 3 widths,
brd.track('/+5V_PD', 'F', [a, (a[0] + 0.7, a[1]), (a[0] + 0.9, a[1] + 0.2)], 0.4)          # through the pad of C40
brd.track('/+5V_PD', 'F', [(a[0] + 0.9, a[1] + 0.2), (a[0] + 1.1, a[1] + 0.4), c40], 0.7)
e = (c40[0] + 1.2, c40[1])
brd.track('/+5V_PD', 'F', [c40, e], 1.0)
brd.track('+5V', 'F', [pad('U16.6'), pad('C41.1')], 0.3)                # the output capacitor of U16
u, c = pad('U10.5'), pad('C42.1')                        # the supply capacitor of U10
brd.track('+5V', 'F', [u, (c[0] - (u[1] - c[1]), u[1]), c], 0.3)
brd.track(VBUS, 'F', [pad('U15.3'), pad('U15.2')], 0.4)  # IN and EN of the buck: a narrow link beside the FB pin
q = pad('Q3.3')                                          # Q3 drain: 0.6 mm track and two vias into the VBUS_SW island
brd.track('/VBUS_SW', 'F', [q, (q[0], 103.9), (q[0] - 1.1, 103.9)], 0.6)
brd.via('/VBUS_SW', (q[0], 103.9))
brd.via('/VBUS_SW', (q[0] - 1.1, 103.9))
c15, c14, l1 = pad('C15.1'), pad('C14.1'), pad('L1.2')   # buck output: L1 - C14 - C15 at 1.0 mm
brd.track('/+5V_PD', 'F', [c15, c14, (l1[0] - 1.15, c14[1]), (l1[0] - 0.55, c14[1] + 0.6)], 1.0)
DONE = {('U16', '2'), ('U20', '6'), ('Q3', '3')}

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
connect(Grid(brd, 1.0), VBUS, 1.0, layers=('F',), verbose=False)     # the supply input: 1.0 mm between the large pads
fails += connect(Grid(brd, 0.5), VBUS, 0.5, layers=('F',))
g10 = Grid(brd, 1.0)                                     # +5V_PD: 1.0 mm from the U16 escape to C15,
code = brd.net('/+5V_PD').GetNetCode()                   # then 0.5 mm for the other pads (U15.1 is a sense pin)
path = g10.search(code, [cell(e) + ('F',)],
                  lambda i, j, l: abs(pos(i, j)[0] - c15[0]) <= 0.4 and abs(pos(i, j)[1] - c15[1]) <= 0.3,
                  hpt=cell(c15), layers=('F',), limit=4000000)
if path:
    g10.commit('/+5V_PD', path, 1.0, start_pt=e, end_pt=pos(*path[-1][:2]))
else:
    print('  NO ROUTE +5V_PD U16 to C15')
    fails += 1
fails += connect(Grid(brd, 0.5), '/+5V_PD', 0.5, layers=('F',))

# ---- one plane via for each SMD pad of a plane net -----------------------------------------
g3 = Grid(brd, 0.3)
count = {}
for net in PLANE:
    code = brd.net(net).GetNetCode()
    g3.same_keep = 0.75 if net == '/VBUS_SW' else 1.25    # U17 has three VBUS_SW pins at 0.65 mm pitch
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
g3 = Grid(brd, 0.3)
for n in NARROW:
    fails += connect(g3, n, 0.3)
print('plane vias:', count, ' failures:', fails, ' pruned:', brd.prune(set(PLANE + WIDE + WIDE10 + NARROW + [VBUS])))

if '--fill' in sys.argv:
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
brd.save()
