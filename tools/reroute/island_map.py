#!/usr/bin/env python3
"""Map of the In2.Cu power islands (SVG): filled copper by net, plane vias, part outlines.

    python3 island_map.py PCB out.svg
"""
import sys
import pcbnew

COL = {'GND': '#c9c9c9', '+5V': '#f2a65a', '+VCAM': '#7fc8a9', '+3V3': '#8fb8de', '+12V': '#e58080',
       '/VBUS_SW': '#c79be0'}
DARK = {'GND': '#555555', '+5V': '#a8590c', '+VCAM': '#1f7a55', '+3V3': '#225c94', '+12V': '#a02020',
        '/VBUS_SW': '#6b2f91'}
M = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
K = 12                                    # px per mm
X0, Y0, W, H = 130, 30, 160, 100


def X(v): return '%.1f' % ((v - X0) * K)
def Y(v): return '%.1f' % ((v - Y0) * K)


def chain(ch):
    pts = [ch.CPoint(i) for i in range(ch.PointCount())]
    return 'M' + ' L'.join('%s,%s' % (X(M(p.x)), Y(M(p.y))) for p in pts) + ' Z'


o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="sans-serif">'
     % (W * K, H * K + 60, W * K, H * K + 60), '<rect width="100%" height="100%" fill="white"/>']
area = {}
zs = sorted((z for z in b.Zones() if not z.GetIsRuleArea() and z.GetLayer() == pcbnew.In2_Cu),
            key=lambda z: z.GetNetname() != 'GND')
for z in zs:
    n = z.GetNetname()
    ps = z.GetFilledPolysList(pcbnew.In2_Cu)
    d = []
    for i in range(ps.OutlineCount()):
        d.append(chain(ps.Outline(i)))
        for k in range(ps.HoleCount(i)):
            d.append(chain(ps.Hole(i, k)))
    o.append('<path d="%s" fill="%s" fill-rule="evenodd"/>' % (' '.join(d), COL[n]))
    area[n] = area.get(n, 0) + z.GetFilledArea() / 1e12
for f in b.GetFootprints():                # part outlines
    bb = f.GetBoundingBox(False)
    w, h = M(bb.GetWidth()), M(bb.GetHeight())
    o.append('<rect x="%s" y="%s" width="%.1f" height="%.1f" fill="none" stroke="#333" stroke-width="0.8" opacity="0.55"/>'
             % (X(M(bb.GetLeft())), Y(M(bb.GetTop())), w * K, h * K))
    r = f.GetReference()
    if w * h > 14 or r[0] in 'UQJL':
        o.append('<text x="%s" y="%s" font-size="%d" text-anchor="middle" fill="#111" opacity="0.8">%s</text>'
                 % (X(M(bb.GetCenter().x)), Y(M(bb.GetCenter().y) + 0.4), 13 if w * h > 14 else 10, r))
cnt = {}
for t in b.GetTracks():                    # plane vias
    n = t.GetNetname()
    if t.Type() == pcbnew.PCB_VIA_T and n in COL and n != 'GND':
        cnt[n] = cnt.get(n, 0) + 1
        o.append('<circle cx="%s" cy="%s" r="4.2" fill="%s" stroke="white" stroke-width="1.2"/>'
                 % (X(M(t.GetPosition().x)), Y(M(t.GetPosition().y)), DARK[n]))
for f in b.GetFootprints():                # through-hole pins on an island net
    for p in f.Pads():
        n = p.GetNetname()
        if p.HasHole() and n in COL and n != 'GND':
            o.append('<rect x="%s" y="%s" width="9" height="9" fill="%s" stroke="white" stroke-width="1.2"/>'
                     % (X(M(p.GetPosition().x) - 0.375), Y(M(p.GetPosition().y) - 0.375), DARK[n]))
for t in b.GetTracks():                    # the +VCAM link track
    if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname() == '+VCAM' and M(t.GetWidth()) == 0.5:
        o.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="6" stroke-dasharray="10 5"/>'
                 % (X(M(t.GetStart().x)), Y(M(t.GetStart().y)), X(M(t.GetEnd().x)), Y(M(t.GetEnd().y)), DARK['+VCAM']))
LBL = {'+5V': (150, 60), '+VCAM': (160, 104), '+3V3': (190, 34), '+12V': (242.6, 64), '/VBUS_SW': (254, 102.9),
       'GND': (268, 66)}
for n, (x, y) in LBL.items():
    o.append('<text x="%s" y="%s" font-size="26" font-weight="bold" text-anchor="middle" fill="%s" stroke="white" '
             'stroke-width="5" paint-order="stroke">%s</text>' % (X(x), Y(y), DARK[n], n.lstrip('/')))
o.append('<text x="%s" y="%s" font-size="15" text-anchor="middle" fill="%s" stroke="white" stroke-width="4" '
         'paint-order="stroke">+VCAM link, 0.5 mm F.Cu track</text>' % (X(218.2), Y(83.9), DARK['+VCAM']))
o.append('<text x="%s" y="%s" font-size="15" text-anchor="middle" fill="%s" stroke="white" stroke-width="4" '
         'paint-order="stroke">+VCAM (mux U20)</text>' % (X(231), Y(70), DARK['+VCAM']))
x = 10
for n in ('+5V', '+VCAM', '+3V3', '+12V', '/VBUS_SW', 'GND'):
    o.append('<rect x="%d" y="%d" width="26" height="26" fill="%s" stroke="%s"/>' % (x, H * K + 22, COL[n], DARK[n]))
    s = '%s  %.0f mm²' % (n.lstrip('/'), area[n]) + ('' if n == 'GND' else ', %d vias' % cnt.get(n, 0))
    o.append('<text x="%d" y="%d" font-size="17">%s</text>' % (x + 34, H * K + 40, s))
    x += 62 + 8.6 * len(s)
o.append('<text x="%d" y="%d" font-size="14" text-anchor="end">In2.Cu from the top. Dot: plane via. Square: through-hole pin.</text>'
         % (W * K - 10, H * K + 14))
o.append('</svg>')
open(sys.argv[2], 'w').write('\n'.join(o))
print({k: round(v) for k, v in area.items()}, cnt)
