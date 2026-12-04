#!/usr/bin/env python3
"""Camera lines: buffer placement, Trigger (F.Cu), TDRSTN and Sync (B.Cu), input fan-outs.

    python3 route_cam.py PiEBV_Pico.kicad_pcb
"""
import sys
import pcbnew
from rlib import Board, Line, match, chamfer, MM

brd = Board(sys.argv[1])
pad = brd.pad
JX = [143.0 + 15.0 * i for i in range(6)]           # header pin 1 column, J1..J6
CW = 0.3                                            # camera line width (54.5 ohm above the plane)

# ---- placement: sync buffer U2 above the pixel-reset buffer U4, trigger buffer U6 east of U4 ----
brd.place('U2', 178.5, 80.6)
brd.place('C1', 185.5, 76.8, 0)
brd.place('U1', 186.2, 81.5, 180)
brd.place('U4', 178.5, 92.3)
brd.place('C2', 185.9, 88.5, 0)
brd.place('U3', 186.2, 92.4, 180)
brd.place('U6', 195.0, 92.3)
brd.place('C3', 201.2, 86.9, 0)
brd.place('U5', 203.0, 90.7, 180)
for d in brd.b.GetDrawings():                        # the copyright text leaves the U4 position
    if isinstance(d, pcbnew.PCB_TEXT) and d.GetText().startswith(('PiEBV Rev', 'OCL v')):
        if pcbnew.ToMM(d.GetPosition().y) < 97:
            d.Move(pcbnew.VECTOR2I(0, MM(7.5)))

NETS = ['/%s%d%s' % (g, n, s) for g in ('Sync', 'Trigger', 'TDRSTN') for n in range(1, 7) for s in ('', '_C')]
NETS += ['/SYNC_N', '/TRIG_N', '/PIXRST_N']
brd.clear(NETS)

# ---- Trigger: U6 -> R58..R63 pad 2, F.Cu only ---------------------------------------------------
trig = []
BOT = 105.3                                          # lowest track centre above the header row
for n, pin, vx, lane in ((1, '2', 189.9, 98.4), (2, '4', 190.4, 98.9), (3, '6', 190.9, 99.4),
                         (5, '10', 199.6, 98.9), (6, '12', 200.1, 98.4)):
    p = pad('U6.' + pin)
    r = pad('R%d.2' % (57 + n))
    pts = [p, (vx, p[1]), (vx, lane), (r[0], lane), r]
    tune = None
    if n in (2, 3):                                  # bumps south on the lane, east of the drop
        x0 = r[0] + (1.2 if n == 3 else 14.0)
        x1 = r[0] + 0.9
        x0 = min(vx - 0.9, r[0] + 13.5)
        tune = (0, (x0, lane), (x1, lane), (0, 1), BOT - lane)
    if n in (5, 6):                                  # bumps south on the lane, west of the drop
        x0 = max(vx + 0.9, r[0] - 13.5)
        tune = (0, (x0, lane), (r[0] - 0.9, lane), (0, 1), BOT - lane)
    trig.append(Line('/Trigger%d' % n, [('F', pts)], tune))
p, r = pad('U6.8'), pad('R61.2')                     # Trigger4: target directly below U6
pts = [p, (199.1, p[1]), (199.1, BOT), (199.1 - (r[1] - BOT), r[1]), r]
trig.append(Line('/Trigger4', [('F', pts)], (0, (199.1, 97.7), (199.1, BOT - 0.3), (-1, 0), 7.0)))

# ---- TDRSTN: U4 -> via at the pin -> B.Cu -> via above R64..R69 pad 1 -> F.Cu ------------------
tdr = []
VY = 110.9
for n, pin in ((1, '2'), (2, '4'), (3, '6'), (4, '8'), (5, '10'), (6, '12')):
    p = pad('U4.' + pin)
    r = pad('R%d.1' % (63 + n))
    west = n <= 3
    v0 = (174.3 if west else 182.5, p[1])
    v1 = (r[0], VY)
    if n == 4:
        mid = [v0, (v0[0], v0[1] + 0.8), (r[0], v0[1] + 0.8 + (r[0] - v0[0])), v1]
        tune = (1, (r[0], 98.3), (r[0], 109.6), (1, 0), 6.0)
    else:
        mid = [v0, (r[0], p[1]), v1]
        # TDRSTN6 bumps west: the +VCAM strip of In2 is 4 mm east of this line
        tune = (1, (r[0], 96.5), (r[0], 109.6), (-1 if west or n == 6 else 1, 0), 6.0)
    tdr.append(Line('/TDRSTN%d' % n, [('F', [p, v0]), ('B', mid), ('F', [v1, r])], tune))

# ---- Sync: U2 -> under the body -> via row -> B.Cu trunk under U4 -> south band -> via -> R ----
sync = []
order = [3, 2, 1, 6, 5, 4]                           # west to east in the trunk
PIN = {1: '2', 2: '4', 3: '6', 4: '8', 5: '10', 6: '12'}
LANE = {3: 123.2, 4: 123.2, 2: 123.7, 5: 123.7, 1: 129.0, 6: 129.0}
VROW, FAN = 87.3, 85.0                              # via row: pitch 1.25 mm, so the planes stay closed between the vias
for i, n in enumerate(order):
    p = pad('U2.' + PIN[n])
    r = pad('R%d.1' % (51 + n))
    col = 177.375 + 0.45 * i
    vx = 175.375 + 1.25 * i
    tx = 177.25 + 0.5 * i
    v0 = (vx, VROW)
    v1 = (JX[n - 1] - 2.7, 119.3)
    fy = FAN + 0.15 * min(i, 5 - i)                  # staggered starts keep the diagonals 0.2 mm apart
    top = [p, (col, p[1]), (col, fy), (vx, fy + abs(vx - col)), v0]
    ly = LANE[n]
    mid = [v0, (vx, 88.0), (tx, 88.0 + abs(tx - vx)), (tx, ly), (v1[0], ly), v1]
    end = [v1, (v1[0] - (v1[1] - r[1]), r[1]), r]
    tune = None
    if n == 3:
        tune = (1, (tx, 96.3), (tx, 110.0), (-1, 0), 7.5)
    if n == 4:
        tune = (1, (tx, 97.4), (tx, 110.0), (1, 0), 3.0)
    if n == 2:
        tune = (1, (169.3, ly), (156.5, ly), (0, 1), 4.7)
    if n == 5:
        tune = (1, (186.5, ly), (199.3, ly), (0, 1), 4.7)
    if n in (1, 6):
        x = 160.0 if n == 1 else 197.0
        tune = (1, (x, ly), (x + (-6 if n == 1 else 6), ly), (0, -1), 3.0)
    # the part under the body of U2 stays 0.2 mm: six 0.3 mm lines do not go between the pad rows
    sync.append(Line('/Sync%d' % n, [('F', top), ('B', mid), ('F', end)], tune, {0: 0.2}))

for name, grp in (('Trigger', trig), ('TDRSTN', tdr), ('Sync', sync)):
    target, lens = match(grp)
    print('%-8s %.3f mm, spread %.4f mm' % (name, target, max(lens) - min(lens)))
    for l in grp:
        l.emit(brd, CW)

# ---- stubs from the series resistors to the header pins (F.Cu, same for all six headers) ------
for n in range(1, 7):
    j = 'J%d' % n
    a, c = pad('R%d.2' % (51 + n)), pad(j + '.5')    # Sync
    brd.track('/Sync%d_C' % n, 'F', [a, (c[0] - 0.9 - (a[1] - c[1]), a[1]), (c[0] - 0.9, c[1]), c], CW)
    a, c = pad('R%d.2' % (63 + n)), pad(j + '.3')    # TDRSTN
    brd.track('/TDRSTN%d_C' % n, 'F', [a, (c[0] - 0.9 - (a[1] - c[1]), a[1]), (c[0] - 0.9, c[1]), c], CW)
    a, c = pad('R%d.1' % (57 + n)), pad(j + '.4')    # Trigger
    brd.track('/Trigger%d_C' % n, 'F', [a, (c[0], a[1] + (a[0] - c[0])), c], CW)

# ---- input fan-outs --------------------------------------------------------------------------
def inside_link(u, net, xl, xr):
    """Inputs 1,3,5 and 9,11,13 joined under the body; the cross link is at pin 3."""
    for pins, x in ((('1', '3', '5'), xl), (('9', '11', '13'), xr)):
        ys = [pad(u + '.' + q)[1] for q in pins]
        for q in pins:
            a = pad(u + '.' + q)
            brd.track(net, 'F', [a, (x, a[1])])
        brd.track(net, 'F', [(x, min(ys)), (x, max(ys))])
    y3 = pad(u + '.3')[1]
    brd.track(net, 'F', [(xl, y3), (xr, y3)])


inside_link('U4', '/PIXRST_N', 177.6, 179.4)
a, c = pad('U3.4'), pad('U4.11')
brd.track('/PIXRST_N', 'F', [a, (a[0] - (c[1] - a[1]), c[1]), c])
inside_link('U6', '/TRIG_N', 194.1, 195.9)
a, c = pad('U5.4'), pad('U6.13')
brd.track('/TRIG_N', 'F', chamfer([a, (a[0] - 0.9, a[1]), (a[0] - 0.9 - abs(c[1] - a[1]), c[1]), c]))
# U2: the six outputs use the space under the body, so the inputs are joined outside
for pins, x in ((('1', '3', '5'), 174.4), (('9', '11', '13'), 182.6)):
    ys = [pad('U2.' + q)[1] for q in pins]
    for q in pins:
        a = pad('U2.' + q)
        brd.track('/SYNC_N', 'F', [a, (x, a[1])])
    brd.track('/SYNC_N', 'F', [(x, min(ys)), (x, max(ys))])
a, c = pad('U2.1'), pad('U2.13')
brd.track('/SYNC_N', 'F', [a, (178.9, a[1]), (179.5, a[1] + 0.6), (179.5, c[1]), c])
a = pad('U1.4')
brd.track('/SYNC_N', 'F', [a, (182.6, a[1])])

brd.save()
