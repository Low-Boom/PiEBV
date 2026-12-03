#!/usr/bin/env python3
"""Re-place: camera headers left at 15 mm pitch, power input group bottom right.

Run once with KiCad 10's Python on the board without routing (commit 7057233):
  python3 tools/reroute/place.py PiEBV_Pico.kicad_pcb
"""
import sys
import pcbnew

PCB = sys.argv[1]
b = pcbnew.LoadBoard(PCB)
MM = pcbnew.FromMM


def P(x, y):
    return pcbnew.VECTOR2I(MM(x), MM(y))


fp = {f.GetReference(): f for f in b.GetFootprints()}
zones = list(b.Zones())
texts = [d for d in b.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT)]


def zone_named(sub):
    z = [z for z in zones if sub in z.GetZoneName()]
    assert len(z) == 1, (sub, [x.GetZoneName() for x in z])
    return z[0]


def text(s):
    t = [d for d in texts if d.GetText() == s]
    assert len(t) == 1, s
    return t[0]


def pos(item):
    p = item.GetPosition()
    return pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)


# ---- cameras: Jn + its three series resistors + its no-pour zone, 15 mm pitch from x 143 ----
for n in range(1, 7):
    j = fp['J%d' % n]
    x0, y0 = pos(j)
    dx = (143.0 + 15.0 * (n - 1)) - x0
    d = P(dx, 0)
    for r in ('J%d' % n, 'R%d' % (51 + n), 'R%d' % (57 + n), 'R%d' % (63 + n)):
        fp[r].Move(d)
    for z in zones:
        if z.GetZoneName().endswith('of J%d' % n):
            z.Move(d)


# ---- rigid 180 degree move of a group: rotate about the anchor, then move it to dst ----
def move180(anchor, dst, refs, zone_list=(), text_list=()):
    ax, ay = pos(fp[anchor])
    c = P(ax, ay)
    d = P(dst[0] - ax, dst[1] - ay)
    for r in refs:
        fp[r].Rotate(c, pcbnew.EDA_ANGLE(180, pcbnew.DEGREES_T))
        fp[r].Move(d)
    for z in zone_list:
        z.Rotate(c, pcbnew.EDA_ANGLE(180, pcbnew.DEGREES_T))
        z.Move(d)
    for t in text_list:  # position only: the text stays upright
        tx, ty = pos(t)
        t.SetPosition(P(2 * ax - tx + dst[0] - ax, 2 * ay - ty + dst[1] - ay))


# J17 to the right edge (face flush with x 290), with its body keep-out
move180('J17', (286.6, 109.5), ['J17'], [zone_named('J17 body keep-out')])

# CH224A and its parts next to J17 (U14 r0: CC pins on its right side, toward J17)
fp['U14'].SetOrientationDegrees(0)
fp['U14'].SetPosition(P(276.5, 104.8))
fp['R10'].SetOrientationDegrees(0)
fp['R10'].SetPosition(P(276.5, 110.0))
fp['C11'].SetOrientationDegrees(90)
fp['C11'].SetPosition(P(270.3, 104.8))

# buck block as one unit, input (C12) toward U14, +5V output (U16) on the left
move180('U15', (262.0, 112.5), ['U15', 'C12', 'C13', 'L1', 'C14', 'C15', 'U16'])

# fan supply block as one unit, input parts (C37, D7) toward U14
move180('U24', (262.5, 123.5), ['U24', 'D7', 'J23', 'C37', 'C38'])


def place_text(s, left, top):
    """Move a text so that its bounding box starts at (left, top)."""
    t = text(s)
    bb = t.GetBoundingBox()
    t.Move(P(left - pcbnew.ToMM(bb.GetLeft()), top - pcbnew.ToMM(bb.GetTop())))


# fan labels: "+" / "-" left of the J23 pins, title and rating further left
j23 = fp['J23']
p1 = [p for p in j23.Pads() if p.GetNumber() == '1'][0]
p2 = [p for p in j23.Pads() if p.GetNumber() == '2'][0]
y1, y2 = pcbnew.ToMM(p1.GetPosition().y), pcbnew.ToMM(p2.GetPosition().y)
place_text('+', 250.6, y1 - 0.7)
place_text('-', 250.6, y2 - 0.75)
place_text('J23  FAN 12V', 241.0, 120.3)
place_text('0.2 A MAX', 241.0, 122.4)

# J17 label, left of J17 between R10 and the fan block
place_text('POWER ONLY', 268.6, 113.8)
place_text('USB-C PD 15 V', 268.6, 115.4)

# reference texts clear of the neighbours: J17 above its body, U14 above its body
fp['J17'].Reference().SetTextAngleDegrees(0)
fp['J17'].Reference().SetPosition(P(286.0, 102.6))
fp['U14'].Reference().SetTextAngleDegrees(0)
fp['U14'].Reference().SetPosition(P(276.5, 100.3))

b.Save(PCB)
for r in ['J1', 'J6', 'J17', 'U14', 'R10', 'C11', 'U15', 'U16', 'C12', 'U24', 'J23', 'D7', 'C37', 'C38']:
    f = fp[r]
    print('%-4s %7.2f %7.2f r%4.0f' % ((r,) + pos(f) + (f.GetOrientationDegrees(),)))
