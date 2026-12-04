"""Grid router for the re-route: 0.1 mm grid, F.Cu and B.Cu, 45 degree turns only.

A cell is free for a net when no copper of another net is nearer than clearance + half the track
width. Turns are 45 degrees, with two cells or more between turns.
"""
import heapq
import math
import numpy as np
import pcbnew
from rlib import MM, TOMM, LAYER

RES = 0.1
X0, Y0, X1, Y1 = 130.0, 30.0, 290.0, 130.0
NX, NY = int(round((X1 - X0) / RES)) + 1, int(round((Y1 - Y0) / RES)) + 1
CLR = 0.2
EDGE = 0.5
VIA_R = 0.3
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
DCOST = [1.0, 1.41421356] * 4
LAYERS = ('F', 'B')


def cell(p):
    return int(round((p[0] - X0) / RES)), int(round((p[1] - Y0) / RES))


def pos(ix, iy):
    return (round(X0 + ix * RES, 4), round(Y0 + iy * RES, 4))


HOLE_KEEP = 0.15 + 0.25 + 0.01   # via centre to the edge of a pad hole: via hole radius + hole-to-hole distance

class Grid:
    def __init__(self, brd, width, via_keep=0.2):
        """width: track width to route. via_keep: extra distance from tracks to vias of other nets."""
        self.same_keep = 1.25                      # mm, via to via of one net: the planes stay closed between them
        self.brd, self.b = brd, brd.b
        self.w = width
        self.it = CLR + width / 2 + 0.01           # inflation for tracks
        self.iv = CLR + VIA_R + 0.01               # inflation for vias
        self.via_keep = via_keep
        self.T = {l: np.zeros((NY, NX), np.int32) for l in LAYERS}
        self.V = np.zeros((NY, NX), np.int32)
        self.exact = {}                            # (ix, iy, layer) -> (net, exact point) of existing copper
        self._edge()
        for z in self.b.Zones():
            if z.GetIsRuleArea():
                bb = z.GetBoundingBox()
                r = (TOMM(bb.GetLeft()), TOMM(bb.GetTop()), TOMM(bb.GetRight()), TOMM(bb.GetBottom()))
                for l in LAYERS:
                    if z.IsOnLayer(LAYER[l]) and z.GetDoNotAllowTracks():
                        self._rect(self.T[l], r, -1, width / 2)
                if z.GetDoNotAllowVias():
                    self._rect(self.V, r, -1, VIA_R)
        self.pads = []
        for f in self.b.GetFootprints():
            for p in f.Pads():
                self._pad(p)
        for t in self.b.GetTracks():
            n = t.GetNetCode() or -1
            if t.Type() == pcbnew.PCB_VIA_T:
                self.add_via(n, (TOMM(t.GetPosition().x), TOMM(t.GetPosition().y)), TOMM(t.GetWidth(pcbnew.F_Cu)) / 2)
            else:
                l = 'F' if t.GetLayer() == pcbnew.F_Cu else 'B'
                self.add_seg(n, l, (TOMM(t.GetStart().x), TOMM(t.GetStart().y)),
                             (TOMM(t.GetEnd().x), TOMM(t.GetEnd().y)), TOMM(t.GetWidth()))
        for net, layers, r in self.pads:           # a net can always use the area of its own pads
            for l in layers:
                self._rect(self.T[l], r, net, 0, force=True)

    # ---- marking ---------------------------------------------------------------------------
    @staticmethod
    def _stamp(sub, m, net):
        if net < 0:
            sub[m] = -1
            return
        clash = m & (sub != 0) & (sub != net)
        sub[m & (sub == 0)] = net
        sub[clash] = -1

    def _win(self, x1, y1, x2, y2):
        ia, ja = max(0, int(math.floor((x1 - X0) / RES))), max(0, int(math.floor((y1 - Y0) / RES)))
        ib, jb = min(NX, int(math.ceil((x2 - X0) / RES)) + 1), min(NY, int(math.ceil((y2 - Y0) / RES)) + 1)
        xs = X0 + np.arange(ia, ib) * RES
        ys = Y0 + np.arange(ja, jb) * RES
        return ia, ja, ib, jb, xs[None, :], ys[:, None]

    def _rect(self, arr, r, net, infl, force=False):
        ia, ja, ib, jb, xs, ys = self._win(r[0] - infl, r[1] - infl, r[2] + infl, r[3] + infl)
        if ia >= ib or ja >= jb:
            return
        dx = np.maximum(np.maximum(r[0] - xs, xs - r[2]), 0)
        dy = np.maximum(np.maximum(r[1] - ys, ys - r[3]), 0)
        m = (dx * dx + dy * dy) <= infl * infl + 1e-9
        if force:
            arr[ja:jb, ia:ib][m] = net
        else:
            self._stamp(arr[ja:jb, ia:ib], m, net)

    def _seg(self, arr, a, c, net, infl):
        ia, ja, ib, jb, xs, ys = self._win(min(a[0], c[0]) - infl, min(a[1], c[1]) - infl,
                                           max(a[0], c[0]) + infl, max(a[1], c[1]) + infl)
        if ia >= ib or ja >= jb:
            return
        vx, vy = c[0] - a[0], c[1] - a[1]
        L2 = vx * vx + vy * vy
        if L2 < 1e-12:
            t = 0 * xs + 0 * ys
        else:
            t = np.clip(((xs - a[0]) * vx + (ys - a[1]) * vy) / L2, 0, 1)
        d2 = (xs - a[0] - t * vx) ** 2 + (ys - a[1] - t * vy) ** 2
        self._stamp(arr[ja:jb, ia:ib], d2 <= infl * infl + 1e-9, net)

    def _edge(self):
        for arr, m in [(self.T[l], EDGE + self.w / 2) for l in LAYERS] + [(self.V, EDGE + VIA_R)]:
            k = int(math.ceil(m / RES - 1e-9))
            arr[:k, :] = -1
            arr[-k:, :] = -1
            arr[:, :k] = -1
            arr[:, -k:] = -1

    def _pad(self, p):
        if not (p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu)):
            return                                 # paste-only aperture
        bb = p.GetBoundingBox()
        r = (TOMM(bb.GetLeft()), TOMM(bb.GetTop()), TOMM(bb.GetRight()), TOMM(bb.GetBottom()))
        net = p.GetNetCode() or -1
        if p.GetNetname().startswith('unconnected-'):
            net = -1
        th = p.HasHole()
        if th:
            d = max(TOMM(p.GetDrillSize().x), TOMM(p.GetDrillSize().y)) / 2
            c = (TOMM(p.GetPosition().x), TOMM(p.GetPosition().y))
            r = (min(r[0], c[0] - d), min(r[1], c[1] - d), max(r[2], c[0] + d), max(r[3], c[1] + d))
        layers = LAYERS if th else (('B',) if p.GetParentFootprint().IsFlipped() else ('F',))
        for l in layers:
            self._rect(self.T[l], r, net, self.it)
        self._rect(self.V, r, net if th else -1, self.iv)
        if not th:
            self._rect(self.V, r, -1, VIA_R + 0.1)          # no via in an SMD pad of its own net
        else:                                               # via hole to pad hole or slot: 0.25 mm, also for the same net
            hx, hy = TOMM(p.GetDrillSize().x) / 2, TOMM(p.GetDrillSize().y) / 2
            if round(p.GetOrientationDegrees()) % 180 == 90:
                hx, hy = hy, hx
            self._rect(self.V, (c[0] - hx, c[1] - hy, c[0] + hx, c[1] + hy), -1, HOLE_KEEP)
        if net > 0:
            self.pads.append((net, layers, r))

    def add_seg(self, net, layer, a, c, width, exact=True):
        self._seg(self.T[layer], a, c, net, CLR + width / 2 + self.w / 2 + 0.01)
        self._seg(self.V, a, c, net, CLR + width / 2 + VIA_R + 0.01)
        if exact and net > 0:
            n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / (RES / 2)))
            for k in range(n + 1):
                q = (a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n)
                self.exact.setdefault(cell(q) + (layer,), (net, q))

    def add_via(self, net, c, r=VIA_R):
        for l in LAYERS:   # tracks of other nets keep CLR + via_keep from a via
            self._seg(self.T[l], c, c, net, CLR + r + self.w / 2 + 0.01 + self.via_keep)
        self._seg(self.V, c, c, net, CLR + r + VIA_R + 0.01)
        self._seg(self.V, c, c, -1, self.same_keep)   # no second via of the same net nearer than this
        if net > 0:
            for l in LAYERS:
                self.exact[cell(c) + (l,)] = (net, c)

    # ---- queries ---------------------------------------------------------------------------
    def free(self, layer, ix, iy, net):
        v = self.T[layer][iy, ix]
        return v == 0 or v == net

    def via_ok(self, ix, iy, net):
        v = self.V[iy, ix]
        return (v == 0 or v == net) and self.free('F', ix, iy, net) and self.free('B', ix, iy, net)

    # ---- search ----------------------------------------------------------------------------
    def search(self, net, sources, goal, hpt=None, layers=LAYERS, via_cost=12.0, window=None, limit=600000):
        """sources: [(ix, iy, layer)]. goal(ix, iy, layer) -> bool. Returns a list of (ix, iy, layer)."""
        T, nx = self.T, NX
        li = {l: i for i, l in enumerate(LAYERS)}
        wx0, wy0, wx1, wy1 = window or (0, 0, NX - 1, NY - 1)
        hx, hy = hpt if hpt else (None, None)

        def h(ix, iy):
            if hx is None:
                return 0.0
            dx, dy = abs(ix - hx), abs(iy - hy)
            return (max(dx, dy) + 0.41421356 * min(dx, dy)) * 1.02

        best, prev, heap = {}, {}, []
        for (ix, iy, l) in sources:
            s = (ix, iy, li[l], 8, 2)
            best[s] = 0.0
            heapq.heappush(heap, (h(ix, iy), 0.0, s))
        n = 0
        while heap:
            f, g, s = heapq.heappop(heap)
            if best.get(s, 1e18) < g - 1e-9:
                continue
            ix, iy, l, d, run = s
            if g > 0 and goal(ix, iy, LAYERS[l]):
                path = [s]
                while s in prev:
                    s = prev[s]
                    path.append(s)
                return [(a, b2, LAYERS[c]) for a, b2, c, _, _ in reversed(path)]
            n += 1
            if n > limit:
                return None
            arr = T[LAYERS[l]]
            if d == 8:
                cand = [(k, 2) for k in range(8)]
            else:
                cand = [(d, min(run + 1, 2))]
                if run >= 2:
                    cand += [((d + 1) % 8, 1), ((d - 1) % 8, 1)]
            for k, r2 in cand:
                jx, jy = ix + DIRS[k][0], iy + DIRS[k][1]
                if jx < wx0 or jx > wx1 or jy < wy0 or jy > wy1:
                    continue
                v = arr[jy, jx]
                if v != 0 and v != net:
                    continue
                if k & 1:                          # a diagonal step must not cut a blocked corner
                    v1, v2 = arr[iy, jx], arr[jy, ix]
                    if (v1 != 0 and v1 != net) or (v2 != 0 and v2 != net):
                        continue
                g2 = g + DCOST[k] + (0.3 if k != d and d != 8 else 0.0)
                s2 = (jx, jy, l, k, r2 if d != 8 else 1)
                if g2 < best.get(s2, 1e18) - 1e-9:
                    best[s2] = g2
                    prev[s2] = s
                    heapq.heappush(heap, (g2 + h(jx, jy), g2, s2))
            if len(layers) > 1 and d != 8 and run >= 2 and self.via_ok(ix, iy, net):
                s2 = (ix, iy, 1 - l, 8, 2)
                g2 = g + via_cost / RES
                if g2 < best.get(s2, 1e18) - 1e-9:
                    best[s2] = g2
                    prev[s2] = s
                    heapq.heappush(heap, (g2 + h(ix, iy), g2, s2))
        return None

    def commit(self, netname, path, width=None, start_pt=None, end_pt=None, via_end=False):
        """Draw a cell path. Returns the list of via points."""
        width = width or self.w
        net = self.brd.net(netname).GetNetCode()
        vias, runs, cur = [], [], [path[0]]
        for a, c in zip(path, path[1:]):
            if a[2] != c[2]:
                runs.append(cur)
                vias.append(pos(a[0], a[1]))
                cur = [c]
            else:
                cur.append(c)
        runs.append(cur)
        for k, run in enumerate(runs):
            pts = [pos(ix, iy) for ix, iy, _ in run]
            if k == 0 and start_pt:
                pts = [start_pt] + pts
            if k == len(runs) - 1 and end_pt:
                pts = pts + [end_pt]
            if len(pts) > 2 and math.hypot(pts[0][0] - pts[1][0], pts[0][1] - pts[1][1]) < 0.08:
                del pts[1]                         # no very short piece between a pad centre and the grid
            if len(pts) > 2 and math.hypot(pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]) < 0.08:
                del pts[-2]
            simp = [pts[0]]
            for i in range(1, len(pts) - 1):
                a, q, c = simp[-1], pts[i], pts[i + 1]
                if abs((q[0] - a[0]) * (c[1] - q[1]) - (q[1] - a[1]) * (c[0] - q[0])) > 1e-7:
                    simp.append(q)
            if len(pts) > 1:
                simp.append(pts[-1])
                self.brd.track(netname, run[0][2], simp, width)
                for a, c in zip(simp, simp[1:]):
                    self.add_seg(net, run[0][2], a, c, width)
        if via_end:
            vias.append(pos(path[-1][0], path[-1][1]))
        for v in vias:
            self.brd.via(netname, v)
            self.add_via(net, v)
        return vias


# ---- whole nets -----------------------------------------------------------------------------
def components(grid, netname):
    """Connected groups of the copper of one net: [{'cells': set, 'src': {cell: exact point}}]."""
    b = grid.b
    code = grid.brd.net(netname).GetNetCode()
    items = []
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetNetCode() != code:
                continue
            bb = p.GetBoundingBox()
            c = (TOMM(p.GetPosition().x), TOMM(p.GetPosition().y))
            ls = LAYERS if p.HasHole() else ('F',)
            ia, ja = cell((TOMM(bb.GetLeft()), TOMM(bb.GetTop())))
            ib, jb = cell((TOMM(bb.GetRight()), TOMM(bb.GetBottom())))
            cells = {(i, j, l) for i in range(ia, ib + 1) for j in range(ja, jb + 1) for l in ls}
            items.append((cells, {cell(c) + (l,): c for l in ls}))
    for t in b.GetTracks():
        if t.GetNetCode() != code:
            continue
        if t.Type() == pcbnew.PCB_VIA_T:
            c = (TOMM(t.GetPosition().x), TOMM(t.GetPosition().y))
            src = {cell(c) + (l,): c for l in LAYERS}
            items.append((set(src), src))
        else:
            l = 'F' if t.GetLayer() == pcbnew.F_Cu else 'B'
            a = (TOMM(t.GetStart().x), TOMM(t.GetStart().y))
            c = (TOMM(t.GetEnd().x), TOMM(t.GetEnd().y))
            n = max(1, int(math.hypot(c[0] - a[0], c[1] - a[1]) / 0.04))
            cells = set()
            for k in range(n + 1):
                cells.add(cell((a[0] + (c[0] - a[0]) * k / n, a[1] + (c[1] - a[1]) * k / n)) + (l,))
            items.append((cells, {cell(a) + (l,): a, cell(c) + (l,): c}))   # new tracks join at its ends only
    comps = []
    for cells, src in items:
        hit = [k for k in comps if k['cells'] & cells]
        new = {'cells': set(cells), 'src': dict(src)}
        for k in hit:
            new['cells'] |= k['cells']
            new['src'].update(k['src'])
            comps.remove(k)
        comps.append(new)
    return comps


def connect(grid, netname, width=None, layers=LAYERS, via_cost=12.0, verbose=True, limit=600000):
    """Join all copper of a net. Returns the number of connections that failed."""
    code = grid.brd.net(netname).GetNetCode()
    comps = components(grid, netname)
    failed = 0
    dead = []
    while len(comps) > 1:
        best = None                                # nearest pair of groups
        for i, a in enumerate(comps):
            pa = np.array([(c[0], c[1]) for c in a['src']])
            for b2 in comps[i + 1:]:
                pb = np.array([(c[0], c[1]) for c in b2['src']])
                d = np.abs(pa[:, None, :] - pb[None, :, :]).max(axis=2)
                k = np.unravel_index(d.argmin(), d.shape)
                if best is None or d[k] < best[0]:
                    best = (d[k], a, b2, tuple(pb[k[1]]))
        _, a, b2, hpt = best
        if len(a['src']) > len(b2['src']):
            a, b2 = b2, a
            pa = np.array([(c[0], c[1]) for c in a['src']])
            pb = np.array([(c[0], c[1]) for c in b2['src']])
            d = np.abs(pa[:, None, :] - pb[None, :, :]).max(axis=2)
            hpt = tuple(pb[np.unravel_index(d.argmin(), d.shape)[1]])
        others = {}
        for k in comps:
            if k is not a:
                for c in k['src']:
                    others[c] = k
        srcs = [c for c in a['src'] if c[2] in layers]
        xs = [c[0] for c in a['src']] + [hpt[0]]
        ys = [c[1] for c in a['src']] + [hpt[1]]
        path = None
        for margin in (40, 120, 400):
            win = (max(0, min(xs) - margin), max(0, min(ys) - margin), min(NX - 1, max(xs) + margin), min(NY - 1, max(ys) + margin))
            path = grid.search(code, srcs, lambda ix, iy, l: (ix, iy, l) in others, hpt=hpt, layers=layers,
                               via_cost=via_cost, window=win, limit=limit)
            if path:
                break
        if not path:
            failed += 1
            if verbose:
                print('  NO ROUTE %s: group at %s' % (netname, pos(*list(a['src'])[0][:2])))
            comps.remove(a)
            dead.append(a)
            continue
        tgt = others[path[-1]]
        grid.commit(netname, path, width, start_pt=a['src'][path[0]], end_pt=tgt['src'][path[-1]])
        for c in path:
            tgt['src'].setdefault(c, pos(c[0], c[1]))
        tgt['src'].update(a['src'])
        tgt['cells'] |= a['cells'] | set(path)
        comps.remove(a)
    return failed
