#!/usr/bin/env python3
"""Laser lines: pulse lanes, gates to the driver, output stages, External Sync Out, LASER_EN.

    python3 route_laser.py PiEBV_Pico.kicad_pcb

The CH1 and CH2 paths from the Pico pin to the series resistor R25 / R26 have the same length.
"""
import sys
from rlib import Board, chamfer, plen

brd = Board(sys.argv[1])
pad = brd.pad
WS = 0.3

NETS = ['/_PULSE_OUT_CH1', '/_PULSE_OUT_CH2', '/LASER_EN', '/PWM_1MHz', '/PIXRST_GATE']
for ch in ('CH1', 'CH2'):
    NETS += ['/%s_%s' % (ch, s) for s in ('GATED', 'DRIVE_RAW', 'DRIVE', 'OUT', 'TERM')]
NETS += ['/EXT_SYNC_' + s for s in ('DRIVE_RAW', 'DRIVE', 'OUT', 'TERM')]
brd.clear(NETS)


def T(net, pts, layer='F'):
    pts = chamfer(pts)
    brd.track(net, layer, pts, WS)
    return plen(pts)


# ---- from the gates to the BNC connectors (the two channels are mirror images where possible) ----
length = {}
for ch, u, pin_g, pin_d, rs, rm, jm, rt, bnc, up in (
        ('CH1', 'U7', '2', '7', 'R6', 'R25', 'J18', 'R27', 'J7', True),
        ('CH2', 'U8', '4', '5', 'R7', 'R26', 'J19', 'R28', 'J8', False)):
    sg = -1 if up else 1
    a, c = pad(u + '.4'), pad('U13.' + pin_g)                 # gate output -> driver input
    xe = 232.9
    n = T('/%s_GATED' % ch, [a, (xe - abs(c[1] - a[1]), a[1]), (xe, c[1]), c])
    a, c = pad('U13.' + pin_d), pad(rs + '.1')                # driver output -> 68 ohm
    if up:
        n += T('/CH1_DRIVE_RAW', [a, (c[0], a[1])])
        tap = (c[0], a[1])
    else:
        n += T('/CH2_DRIVE_RAW', [a, (c[0] - (c[1] - a[1]), a[1]), c])
        tap = c
    r, k = pad({'CH1': 'R39', 'CH2': 'R43'}[ch] + '.1'), pad({'CH1': 'C31', 'CH2': 'C33'}[ch] + '.1')
    T('/%s_DRIVE_RAW' % ch, [tap, (c[0], r[1]), (k[0], r[1])])   # activity sense branch
    a, c = pad(rs + '.2'), pad(rm + '.1')                     # 68 ohm -> 47 ohm
    n += T('/%s_DRIVE' % ch, [a, (a[0], c[1] - sg * (c[0] - 2.35 - a[0])), (c[0] - 2.35, c[1]), c])
    j = pad(jm + '.1')
    T('/%s_DRIVE' % ch, [c, (c[0], j[1] - sg * 0.49), (c[0] + 0.49, j[1]), j])
    T('/%s_OUT' % ch, [pad(rm + '.2'), pad(jm + '.2'), pad(bnc + '.1')])
    T('/%s_TERM' % ch, [pad(jm + '.3'), pad(rt + '.1')])
    length[ch] = n

# ---- pulse lanes: Pico pin -> gate input, F.Cu, 0.3 mm ------------------------------------------
def lane1(v):
    p, g = pad('J14.17'), pad('U7.2')
    d = 57.9 - g[1] - v
    return [p, (p[0], 57.9), (185.0, 57.9), (185.0 + d, 57.9 - d), (185.0 + d, g[1]), g]


def lane2(v):
    p, g = pad('J14.16'), pad('U8.2')
    d = g[1] - 61.2 - v
    return [p, (p[0], 61.2), (176.0, 61.2), (176.0 + d, 61.2 + d), (176.0 + d, g[1]), g]


def total(ch, v):
    return plen(chamfer((lane1 if ch == 'CH1' else lane2)(v))) + length[ch]


t1, t2 = total('CH1', 0), total('CH2', 0)
short, target = ('CH1', t2) if t1 < t2 else ('CH2', t1)
lo, hi = 0.0, 3.0                                             # a vertical part in place of some diagonal
assert total(short, hi) >= target, 'the diagonal is too short to take up %.2f mm' % (target - total(short, 0))
for _ in range(60):
    mid = (lo + hi) / 2
    lo, hi = (mid, hi) if total(short, mid) < target else (lo, mid)
v = {'CH1': 0.0, 'CH2': 0.0}
v[short] = hi
T('/_PULSE_OUT_CH1', lane1(v['CH1']))
T('/_PULSE_OUT_CH2', lane2(v['CH2']))
print('Pico pin to R25/R26 pad: CH1 %.3f mm, CH2 %.3f mm (before: %.3f, %.3f)'
      % (total('CH1', v['CH1']), total('CH2', v['CH2']), t1, t2))
y1, y2 = pad('U7.2')[1], pad('U8.2')[1]
r19, r17, r18 = pad('R19.1'), pad('R17.1'), pad('R18.1')
T('/_PULSE_OUT_CH1', [(r19[0], y1), r19, r17])                # R19 (to J10) and pull-down R17
# Pull-down R18 on a long branch: a balance stub. Its capacitance on CH2 balances the R19 / R17 / J10
# branch on CH1, so that the two pulses get to U7 and U8 at the same time (tools/signal_sim).
STUB = float(sys.argv[2]) if len(sys.argv) > 2 else 22.8      # mm, branch length from the lane to R18.1
yr = y2 + 1.3                                                 # the row below the lane, above J20
yb = yr + (STUB - 14.25) / 2                                  # depth of the U at the start of the branch
stub = [(180.0, y2), (180.0, yb), (182.0, yb), (182.0, yr), (192.1, yr), r18]
print('CH2 balance stub: %.2f mm' % T('/_PULSE_OUT_CH2', stub))

# ---- PWM_1MHz: Pico pin (J14.20) -> U1. B.Cu below the CH2 lane, above the +5V island only; the via is
# before the +VCAM island, so the line does not cross an island gap. The router adds the other branch.
j, u = pad('J14.20'), pad('U1.2')
vp = (188.85, 72.2)
brd.track('/PWM_1MHz', 'B', [j, (j[0], 59.9), (vp[0], 59.9 + vp[0] - j[0]), vp], 0.25)
brd.track('/PWM_1MHz', 'F', [vp, (vp[0], u[1] - 0.5), (vp[0] - 0.5, u[1]), u], 0.25)
brd.via('/PWM_1MHz', vp)

# ---- PIXRST_GATE: Pico pin (J15.20) -> R24 -> U3. F.Cu to a via in the +5V island, B.Cu above that island
# only (below the two pulse lanes), then F.Cu across the +VCAM island to U3. No island gap is crossed.
j, r24, u2, u1 = pad('J15.20'), pad('R24.2'), pad('U3.2'), pad('U3.1')
va, vb = (197.5, 43.0), (191.0, 72.3)
brd.track('/PIXRST_GATE', 'F', [j, (j[0] + 0.79, 42.4), (r24[0], 42.4)], 0.25)
brd.track('/PIXRST_GATE', 'F', [(r24[0], 42.4), r24], 0.25)
brd.track('/PIXRST_GATE', 'F', [(r24[0], 42.4), (va[0] - 0.6, 42.4), va], 0.25)
brd.track('/PIXRST_GATE', 'B', [va, (va[0], vb[1] - (va[0] - vb[0])), vb], 0.25)
brd.track('/PIXRST_GATE', 'F', [vb, (vb[0], 73.0), (189.95, 74.05), (189.95, 88.0), (188.95, 89.0), (188.95, u2[1] - 0.4),
                                (188.55, u2[1]), u2, u1], 0.25)
for p in (va, vb):
    brd.via('/PIXRST_GATE', p)

# ---- LASER_EN: U10 -> gates. It crosses the CH2 lane on B.Cu. ------------------------------------
a, g7, g8 = pad('U10.4'), pad('U7.1'), pad('U8.1')
vx = 220.6
va, v8, v7 = (213.0, a[1]), (vx, g8[1]), (vx, 52.0)
T('/LASER_EN', [a, va])
T('/LASER_EN', [va, (vx - (a[1] - g8[1]), a[1]), v8, v7], 'B')
T('/LASER_EN', [v8, g8])
T('/LASER_EN', [v7, (vx + (g7[1] - 52.0), g7[1]), g7])
for p in (va, v8, v7):
    brd.via('/LASER_EN', p)

# ---- External Sync Out --------------------------------------------------------------------------
a, c = pad('U19.7'), pad('R30.1')
T('/EXT_SYNC_DRIVE_RAW', [a, (c[0], a[1])])
r, k = pad('R47.1'), pad('C35.1')
T('/EXT_SYNC_DRIVE_RAW', [c, (c[0], r[1]), (k[0], r[1])])
a, c, j = pad('R30.2'), pad('R31.1'), pad('J21.1')
T('/EXT_SYNC_DRIVE', [a, c, (c[0], j[1] + 0.49), (c[0] + 0.49, j[1]), j])
T('/EXT_SYNC_OUT', [pad('R31.2'), pad('J21.2'), pad('J12.1')])
T('/EXT_SYNC_TERM', [pad('J21.3'), pad('R32.1')])

brd.save()
