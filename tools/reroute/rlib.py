"""Routing helpers for the re-route: octilinear tracks with 45 degree corners, serpentine tuning."""
import math
import pcbnew

MM = pcbnew.FromMM
TOMM = pcbnew.ToMM
W = 0.2            # track width
VIA, DRILL = 0.6, 0.3
LAYER = {'F': pcbnew.F_Cu, 'B': pcbnew.B_Cu}
R2 = math.sqrt(2.0)


class Board:
    def __init__(self, path):
        self.path = path
        self.b = pcbnew.LoadBoard(path)
        self.fp = {f.GetReference(): f for f in self.b.GetFootprints()}

    def save(self):
        self.b.Save(self.path)

    def pad(self, spec):
        ref, num = spec.split('.')
        for p in self.fp[ref].Pads():
            if p.GetNumber() == num:
                return (TOMM(p.GetPosition().x), TOMM(p.GetPosition().y))
        raise KeyError(spec)

    def padnet(self, spec):
        ref, num = spec.split('.')
        for p in self.fp[ref].Pads():
            if p.GetNumber() == num:
                return p.GetNetname()

    def place(self, ref, x, y, rot=None):
        f = self.fp[ref]
        if rot is not None:
            f.SetOrientationDegrees(rot)
        f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))

    def clear(self, nets):
        """Remove all tracks and vias of the given nets."""
        nets = set(nets)
        old = [t for t in self.b.GetTracks() if t.GetNetname() in nets]
        for t in old:
            self.b.RemoveNative(t)

    def split_tees(self):
        """Where a track end is on the centre line of a track of the same net, split that track there."""
        n = 0
        segs = [t for t in self.b.GetTracks() if t.Type() != pcbnew.PCB_VIA_T]
        ends = {}
        for t in segs:
            for e in (t.GetStart(), t.GetEnd()):
                ends.setdefault((t.GetNetCode(), t.GetLayer()), set()).add((e.x, e.y))
        for t in segs:
            a, c = t.GetStart(), t.GetEnd()
            dx, dy = c.x - a.x, c.y - a.y
            ll = float(dx * dx + dy * dy)
            cut = []
            for ex, ey in ends.get((t.GetNetCode(), t.GetLayer()), ()):
                if (ex, ey) in ((a.x, a.y), (c.x, c.y)) or ll == 0:
                    continue
                u = ((ex - a.x) * dx + (ey - a.y) * dy) / ll
                if 0 < u < 1 and abs((ex - a.x) * dy - (ey - a.y) * dx) / ll ** 0.5 < 1000:   # 1 um
                    cut.append((u, ex, ey))
            last = (a.x, a.y)
            for u, ex, ey in sorted(cut):
                if (ex, ey) == last:
                    continue
                s = pcbnew.PCB_TRACK(self.b)
                s.SetNet(t.GetNet())
                s.SetLayer(t.GetLayer())
                s.SetWidth(t.GetWidth())
                s.SetStart(pcbnew.VECTOR2I(*last))
                s.SetEnd(pcbnew.VECTOR2I(ex, ey))
                self.b.Add(s)
                last = (ex, ey)
                n += 1
            if cut:
                t.SetStart(pcbnew.VECTOR2I(*last))
        return n

    def prune(self, nets=None):
        """Remove track pieces that have a free end (left over escape tracks). Returns the count."""
        removed = 0
        while True:
            tr = [t for t in self.b.GetTracks() if nets is None or t.GetNetname() in nets]
            segs = [t for t in tr if t.Type() != pcbnew.PCB_VIA_T]
            vias = [t for t in tr if t.Type() == pcbnew.PCB_VIA_T]
            pads = {}
            for f in self.b.GetFootprints():
                for p in f.Pads():
                    pads.setdefault(p.GetNetCode(), []).append(p)
            dead = []
            for t in segs:
                for e in (t.GetStart(), t.GetEnd()):
                    ok = any(p.HitTest(e) and (p.HasHole() or p.IsOnLayer(t.GetLayer())) for p in pads.get(t.GetNetCode(), []))
                    ok = ok or any(v.GetNetCode() == t.GetNetCode() and v.HitTest(e) for v in vias)
                    ok = ok or any(o is not t and o.GetLayer() == t.GetLayer() and o.GetNetCode() == t.GetNetCode()
                                   and o.HitTest(e) for o in segs if o.m_Uuid != t.m_Uuid)
                    if not ok:
                        dead.append(t)
                        break
            if not dead:
                return removed
            for t in dead:
                self.b.RemoveNative(t)
            removed += len(dead)

    def net(self, name):
        n = self.b.FindNet(name)
        assert n is not None, name
        return n

    def track(self, net, layer, pts, width=W):
        n = self.net(net)
        for a, c in zip(pts, pts[1:]):
            if math.hypot(a[0] - c[0], a[1] - c[1]) < 1e-6:
                continue
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1])))
            t.SetEnd(pcbnew.VECTOR2I(MM(c[0]), MM(c[1])))
            t.SetWidth(MM(width))
            t.SetLayer(LAYER[layer])
            t.SetNet(n)
            self.b.Add(t)

    def via(self, net, pt, size=VIA, drill=DRILL):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(pcbnew.VECTOR2I(MM(pt[0]), MM(pt[1])))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetWidth(pcbnew.F_Cu, MM(size))
        v.SetDrill(MM(drill))
        v.SetNet(self.net(net))
        self.b.Add(v)


# ---- geometry -----------------------------------------------------------------------------------
def plen(pts):
    return sum(math.hypot(a[0] - c[0], a[1] - c[1]) for a, c in zip(pts, pts[1:]))


def chamfer(pts, c=0.5):
    """Replace each 90 degree corner with a 45 degree chamfer (size c, limited by the segments)."""
    pts = [p for i, p in enumerate(pts) if i == 0 or math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) > 1e-9]
    out = [pts[0]]
    n = len(pts)
    for i in range(1, n - 1):
        p, q, r = pts[i - 1], pts[i], pts[i + 1]
        ax, ay = q[0] - p[0], q[1] - p[1]
        bx, by = r[0] - q[0], r[1] - q[1]
        la, lb = math.hypot(ax, ay), math.hypot(bx, by)
        if la < 1e-9 or lb < 1e-9:
            continue
        dot = (ax * bx + ay * by) / (la * lb)
        if abs(dot) > 1e-6:          # not a right angle: keep
            out.append(q)
            continue
        # share a segment between the corners at its two ends
        ka = la / 2 if i > 1 else la
        kb = lb / 2 if i < n - 2 else lb
        k = min(c, ka, kb)
        out.append((q[0] - ax / la * k, q[1] - ay / la * k))
        out.append((q[0] + bx / lb * k, q[1] + by / lb * k))
    out.append(pts[-1])
    return out


def serp(p0, p1, side, extra, amax, pitch=0.6, c=0.2):
    """Points that replace the straight p0->p1 and are `extra` longer.

    side: +1 = bumps to the left of the travel direction on the screen (y down), -1 = right.
    Bumps start at p0. Legs are `pitch` apart; all corners are 45 degree chamfers of size c.
    """
    L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    ux, uy = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L
    nx, ny = (uy * side, -ux * side)

    def pt(s, h):
        return (p0[0] + ux * s + nx * h, p0[1] + uy * s + ny * h)

    if extra < 1e-6:
        return [p0, p1]
    if extra < 0.8:                       # one 45 degree trapezoid
        h = extra / (2 * (R2 - 1))
        assert 2 * h + 0.5 <= L and h <= amax, 'no room for the bump'
        return [p0, pt(0.1, 0), pt(0.1 + h, h), pt(0.4 + h, h), pt(0.4 + 2 * h, 0), p1]
    loss = 4 * c * (2 - R2)
    n = int(math.ceil(extra / (2 * amax - loss) - 1e-9))
    a = (extra / n + loss) / 2
    assert a >= 2 * c, 'bump too small'
    assert 2 * pitch * n + 2 * c <= L + 1e-9, 'no room: need %.1f, have %.1f' % (2 * pitch * n + 2 * c, L)
    out = [p0]
    for k in range(n):
        s = c + 2 * pitch * k
        out += [pt(s - c, 0), pt(s, c), pt(s, a - c), pt(s + c, a), pt(s + pitch - c, a),
                pt(s + pitch, a - c), pt(s + pitch, c), pt(s + pitch + c, 0)]
    out.append(p1)
    return out


def insert(pts, p0, p1, new):
    """Replace the part p0->p1 (both on one straight segment of pts) with the points `new`."""
    for i, (a, c) in enumerate(zip(pts, pts[1:])):
        if _on(a, c, p0) and _on(a, c, p1):
            return pts[:i + 1] + new + pts[i + 1:]
    raise ValueError('tuning points are not on one segment: %s %s' % (p0, p1))


def _on(a, c, p):
    cross = (c[0] - a[0]) * (p[1] - a[1]) - (c[1] - a[1]) * (p[0] - a[0])
    if abs(cross) > 1e-6:
        return False
    d = (p[0] - a[0]) * (c[0] - a[0]) + (p[1] - a[1]) * (c[1] - a[1])
    return -1e-9 <= d <= (c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2 + 1e-9


class Line:
    """One net: sections on alternating layers with a via between them, one tuning place."""

    def __init__(self, net, sections, tune=None, widths=None):
        self.net = net
        self.widths = widths or {}                               # section index -> width, if not the default
        self.sections = [(l, chamfer(p)) for l, p in sections]   # [(layer, pts)]
        self.tune = tune                                         # (section index, p0, p1, side, amax)

    def length(self):
        return sum(plen(p) for _, p in self.sections)

    def stretch(self, target):
        extra = target - self.length()
        if extra < 1e-6:
            return
        i, p0, p1, toward, amax = self.tune
        ux, uy = p1[0] - p0[0], p1[1] - p0[1]
        side = 1 if (uy * toward[0] - ux * toward[1]) > 0 else -1
        l, pts = self.sections[i]
        self.sections[i] = (l, insert(pts, p0, p1, serp(p0, p1, side, extra, amax)))

    def emit(self, brd, width=W):
        for k, (l, pts) in enumerate(self.sections):
            brd.track(self.net, l, pts, self.widths.get(k, width))
            if k:
                brd.via(self.net, pts[0])


def match(lines):
    target = max(l.length() for l in lines)
    for l in lines:
        l.stretch(target)
    return target, [l.length() for l in lines]
