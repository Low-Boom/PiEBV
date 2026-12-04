"""Schematic layout engine: places the existing symbols again and draws the connections.

Every component symbol keeps its UUID, so the link to the board footprints stays. Wires, labels,
power symbols and no-connect flags are made new. A pin that the layout code does not wire gets
a short stub with a power symbol (power nets) or a global label (signal nets), or a no-connect
flag (pins without a net). finalize() checks the drawn connections against the target netlist.
"""
import copy
import re

from schlib import Q, parse, dump, get, getall, prop, uid, fnum, lib_pins, xf, pin_out_dir

POWER = {'GND': 'power:GND', '+5V': 'power:+5V', '+3V3': 'power:+3V3', '+1V8': 'power:+1V8',
         '+12V': 'power:+12V', '+VCAM': 'PiEBV_Local:+VCAM'}
G = 1.27


def snap(v):
    return round(round(v / G) * G, 4)


def P(x, y):
    return (snap(x), snap(y))


class Sch:
    def __init__(self, src, nets):
        """nets: {(ref, pin): netname} target netlist (names without a leading '/')."""
        self.root = parse(open(src).read())
        self.nets = dict(nets)
        self.lib = {x[1]: x for x in getall(get(self.root, 'lib_symbols'), 'symbol')}
        self.project = None
        self.rootpath = None
        self.inst = {}      # (ref, unit) -> symbol node
        self.tmpl = {}      # lib key -> a power symbol instance to copy
        for s in getall(self.root, 'symbol'):
            ref = prop(s, 'Reference')[2]
            ins = get(get(s, 'instances'), 'project')
            self.project, self.rootpath = ins[1], get(ins, 'path')[1]
            if ref.startswith('#'):
                self.tmpl.setdefault(self._key(s), s)
            else:
                self.inst[(ref, int(get(s, 'unit')[1]))] = s
        self.placed = {}    # (ref, unit) -> (x, y, rot, mirror)
        self.segs = []      # ((x1, y1), (x2, y2))
        self.labels = []    # (pt, name, angle)
        self.pwrs = []      # (pt, net, rot)
        self.flags = []     # pt
        self.ncs = []
        self.texts = []
        self.rects = []
        self.npwr = 0
        self.txt_over = {}
        self.errors = []

    # ---- library -------------------------------------------------------------------------------
    def _key(self, s):
        ln = get(s, 'lib_name')
        return ln[1] if ln else get(s, 'lib_id')[1]

    def add_lib(self, path, name, libname):
        t = parse(open(path).read())
        d = {x[1]: x for x in getall(t, 'symbol')}
        s = copy.deepcopy(d[name])
        e = get(s, 'extends')
        if e:
            par = copy.deepcopy(d[e[1]])
            for u in getall(par, 'symbol'):
                u[1] = Q(u[1].replace(e[1], name, 1))
            keep = [c for c in s if not (isinstance(c, list) and c[0] == 'extends')]
            names = {c[1] for c in getall(s, 'property')}
            extra = [c for c in par[2:] if isinstance(c, list) and c[0] != 'property']
            extra_p = [c for c in getall(par, 'property') if c[1] not in names]
            s = keep[:2] + [c for c in extra if c[0] != 'symbol'] + keep[2:] + extra_p + \
                [c for c in extra if c[0] == 'symbol']
        full = Q(libname + ':' + name)
        s[1] = full
        get(self.root, 'lib_symbols').append(s)
        self.lib[full] = s
        return full

    def new_part(self, ref, like, lib_id, value, footprint, description, nets):
        """Add a component (a copy of the instance `like`) with pin -> net."""
        s = copy.deepcopy(self.inst[(like, 1)])
        for c in list(s):
            if isinstance(c, list) and c[0] == 'lib_name':
                s.remove(c)
        get(s, 'lib_id')[1] = Q(lib_id)
        get(s, 'uuid')[1] = uid()
        prop(s, 'Reference')[2] = Q(ref)
        prop(s, 'Value')[2] = Q(value)
        prop(s, 'Footprint')[2] = Q(footprint)
        prop(s, 'Description')[2] = Q(description)
        prop(s, 'Datasheet')[2] = Q('')
        for c in list(s):
            if isinstance(c, list) and c[0] == 'pin':
                s.remove(c)
        idx = s.index(get(s, 'instances'))
        for n in sorted(nets):
            s.insert(idx, ['pin', Q(n), ['uuid', uid()]])
            idx += 1
        path = get(get(get(s, 'instances'), 'project'), 'path')
        get(path, 'reference')[1] = Q(ref)
        self.inst[(ref, 1)] = s
        self.root.insert(-2, s)
        for n, net in nets.items():
            self.nets[(ref, n)] = net

    def set_value(self, ref, value, description=None):
        """Change the value (and the description) of a component that is in the schematic."""
        for k, s in self.inst.items():
            if k[0] == ref:
                prop(s, 'Value')[2] = Q(value)
                if description is not None:
                    prop(s, 'Description')[2] = Q(description)

    def set_footprint(self, ref, footprint):
        """Change the footprint of a component that is in the schematic."""
        for k, s in self.inst.items():
            if k[0] == ref:
                prop(s, 'Footprint')[2] = Q(footprint)

    def remove_part(self, ref):
        for k in [k for k in self.inst if k[0] == ref]:
            self.root.remove(self.inst.pop(k))

    # ---- placing -------------------------------------------------------------------------------
    def place(self, ref, x, y, rot=0, mirror=None, unit=1):
        self.placed[(ref, unit)] = (snap(x), snap(y), rot, mirror)

    def _pins(self, ref, unit):
        s = self.inst[(ref, unit)]
        pl = lib_pins(self.lib[self._key(s)])
        return pl.get(0, []) + pl.get(unit, [])

    def _find(self, spec):
        ref, num = spec.split('.')
        for (r, u), pl in self.placed.items():
            if r != ref:
                continue
            for p in self._pins(r, u):
                if p[0] == num:
                    x, y, rot, m = pl
                    dx, dy = xf(p[2], p[3], rot, m)
                    return (snap(x + dx), snap(y + dy)), pin_out_dir(p[4], rot, m)
        raise KeyError(spec)

    def pp(self, spec):
        return self._find(spec)[0]

    def od(self, spec):
        return self._find(spec)[1]

    def _pt(self, a):
        return self.pp(a) if isinstance(a, str) else P(*a)

    # ---- drawing -------------------------------------------------------------------------------
    def wire(self, *pts):
        """Polyline. A point is 'R6.1' or (x, y); (None, y) / (x, None) keeps the last x / y."""
        out = []
        for a in pts:
            if isinstance(a, tuple) and (a[0] is None or a[1] is None):
                a = (out[-1][0] if a[0] is None else a[0], out[-1][1] if a[1] is None else a[1])
            out.append(self._pt(a))
        for p, q in zip(out, out[1:]):
            if p == q:
                continue
            if p[0] != q[0] and p[1] != q[1]:
                self.errors.append('diagonal wire %s %s' % (p, q))
            self.segs.append((p, q))
        return out[-1]

    def label(self, at, name, d='r'):
        """Net label on a new stub that runs from a point (or pin) in direction d (r, l, u, d).

        The stub is as long as the text, and the text sits on it.
        """
        p = self._pt(at)
        n = int((1.05 * len(name) + 1.9) / G) + 1
        L = n * G
        v = {'r': (1, 0), 'l': (-1, 0), 'u': (0, -1), 'd': (0, 1)}[d]
        e = P(p[0] + v[0] * L, p[1] + v[1] * L)
        self.segs.append((p, e))
        a, ang = e, {'r': 180, 'l': 0, 'u': 270, 'd': 90}[d]
        self.labels.append((a, name, ang))

    def name(self, at, name, ang=0):
        """Net label on an existing wire (no stub)."""
        self.labels.append((self._pt(at), name, ang))

    def lab(self, spec, d=None, name=None):
        """Label on a stub from a pin in its outward direction."""
        p, o = self._find(spec)
        dd = d or {(1, 0): 'r', (-1, 0): 'l', (0, -1): 'u', (0, 1): 'd'}[o]
        self.label(p, name or self.nets[tuple(spec.split('.'))], dd)

    def pwr(self, at, net=None, d=None, length=0.0):
        """Power symbol at a point or pin; d = direction it points: u, d, l, r."""
        if isinstance(at, str):
            p, o = self._find(at)
            net = net or self.nets[tuple(at.split('.'))]
            e = P(p[0] + o[0] * length, p[1] + o[1] * length)
            if e != p:
                self.segs.append((p, e))
            dflt = {(1, 0): 'r', (-1, 0): 'l', (0, -1): 'u', (0, 1): 'd'}[o]
        else:
            e = P(*at)
            dflt = 'd' if net == 'GND' else 'u'
        d = d or dflt
        if net == 'GND':
            rot = {'d': 0, 'r': 90, 'u': 180, 'l': 270}[d]
        else:
            rot = {'u': 0, 'l': 90, 'd': 180, 'r': 270}[d]
        self.pwrs.append((e, net, rot))

    def flag(self, at):
        self.flags.append(self._pt(at))

    def text(self, x, y, s, size=1.27, bold=False, justify='left'):
        self.texts.append((x, y, s, size, bold, justify))

    def frame(self, x0, y0, x1, y1, title):
        self.rects.append((x0, y0, x1, y1))
        self.text(x0 + 2, y0 + 5, title, 2.2, True)

    def txt(self, ref, ref_at=None, val_at=None):
        """Override the Reference / Value text position (offsets from the symbol position)."""
        self.txt_over[ref] = (ref_at, val_at)

    # ---- connectivity --------------------------------------------------------------------------
    @staticmethod
    def _on(p, s):
        (x1, y1), (x2, y2) = s
        if x1 == x2 == p[0]:
            return min(y1, y2) <= p[1] <= max(y1, y2)
        if y1 == y2 == p[1]:
            return min(x1, x2) <= p[0] <= max(x1, x2)
        return False

    def finalize(self):
        pins = {}  # spec -> (pt, outdir)
        for (ref, unit) in self.placed:
            for p in self._pins(ref, unit):
                spec = ref + '.' + p[0]
                pins.setdefault(spec, self._find(spec))
        missing = [k for k in self.inst if k not in self.placed]
        if missing:
            self.errors.append('not placed: %s' % sorted(missing))
        # automatic items for pins that the layout left alone
        marks = {l[0] for l in self.labels} | {p[0] for p in self.pwrs}
        by_pt = {}
        for spec, (pt, o) in pins.items():
            by_pt.setdefault(pt, []).append(spec)
        for spec, (pt, o) in sorted(pins.items()):
            touched = pt in marks or any(self._on(pt, s) for s in self.segs) or \
                any(self.nets.get(tuple(x.split('.'))) for x in by_pt[pt] if x != spec and
                    x.split('.')[0] != spec.split('.')[0])
            if touched:
                continue
            net = self.nets.get(tuple(spec.split('.')))
            if net is None or net.startswith('unconnected-'):
                if pt not in self.ncs:
                    self.ncs.append(pt)
            elif net in POWER:
                self.pwr(spec, length=0.0 if o[0] == 0 else 2.54)
            else:
                self.lab(spec)
            marks = {l[0] for l in self.labels} | {p[0] for p in self.pwrs}
        # union-find over points
        par = {}

        def find(a):
            par.setdefault(a, a)
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a

        def union(a, b):
            par[find(a)] = find(b)
        ends = [p for s in self.segs for p in s]
        for s in self.segs:
            union(s[0], s[1])
        for p in set(ends) | {v[0] for v in pins.values()} | {l[0] for l in self.labels} | {p[0] for p in self.pwrs}:
            find(p)
            for s in self.segs:
                if self._on(p, s):
                    union(p, s[0])
        names = {}
        for pt, name, _ in self.labels:
            names.setdefault(name, []).append(pt)
        for pt, net, _ in self.pwrs:
            names.setdefault(net, []).append(pt)
        for name, pts in names.items():
            for p in pts[1:]:
                union(p, pts[0])
        comp = {}
        for spec, (pt, o) in pins.items():
            net = self.nets.get(tuple(spec.split('.')))
            if net is None or net.startswith('unconnected-'):
                continue
            comp.setdefault(find(pt), set()).add((spec, net))
        seen = {}
        for root, members in comp.items():
            ns = {n for _, n in members}
            if len(ns) > 1:
                self.errors.append('short: %s' % sorted(members))
            n = next(iter(ns))
            if n in seen:
                self.errors.append('net %s is split: %s | %s' % (n, sorted(m[0] for m in members), seen[n]))
            seen[n] = sorted(m[0] for m in members)
            lbl = {name for name, pts in names.items() if any(find(p) == root for p in pts)}
            if lbl - {n}:
                self.errors.append('wrong label %s on net %s' % (lbl - {n}, n))
            if not n.startswith('Net-(') and not lbl:
                own = [sg for sg in self.segs if find(sg[0]) == root]
                hor = sorted((sg for sg in own if sg[0][1] == sg[1][1]), key=lambda sg: -abs(sg[0][0] - sg[1][0]))
                ver = sorted((sg for sg in own if sg[0][0] == sg[1][0]), key=lambda sg: -abs(sg[0][1] - sg[1][1]))
                if hor and (not ver or abs(hor[0][0][0] - hor[0][1][0]) >= 0.6 * abs(ver[0][0][1] - ver[0][1][1])):
                    sg = hor[0]
                    self.labels.append(((min(sg[0][0], sg[1][0]), sg[0][1]), n, 0))
                elif ver:
                    sg = ver[0]
                    self.labels.append(((sg[0][0], max(sg[0][1], sg[1][1])), n, 90))
                else:
                    self.errors.append('net %s has no label (%s)' % (n, seen[n][:3]))
        # split the wires at every connection point: KiCad connects at wire ends
        pts = set(ends) | {v[0] for v in pins.values()} | {l[0] for l in self.labels} | \
            {p[0] for p in self.pwrs} | set(self.flags)
        out = []
        for sg in self.segs:
            inner = sorted(p for p in pts if self._on(p, sg) and p not in sg)
            if sg[0] > sg[1]:
                inner.reverse()
            chain = [sg[0]] + inner + [sg[1]]
            out += list(zip(chain, chain[1:]))
        self.segs = out
        cnt = {}
        for sg in self.segs:
            for p in sg:
                cnt[p] = cnt.get(p, 0) + 1
        other = {v[0] for v in pins.values()} | {p[0] for p in self.pwrs} | set(self.flags)
        self.juncs = {p for p, n in cnt.items() if n >= 3 or (n == 2 and p in other)}
        return self.errors

    # ---- output --------------------------------------------------------------------------------
    def _bbox(self, key):
        xs, ys = [], []
        for u in getall(self.lib[key], 'symbol'):
            for g in u[2:]:
                if not isinstance(g, list):
                    continue
                if g[0] == 'rectangle':
                    for k in ('start', 'end'):
                        xs.append(float(get(g, k)[1])); ys.append(float(get(g, k)[2]))
                elif g[0] == 'polyline':
                    for p in getall(get(g, 'pts'), 'xy'):
                        xs.append(float(p[1])); ys.append(float(p[2]))
                elif g[0] == 'circle':
                    c, r = get(g, 'center'), float(get(g, 'radius')[1])
                    xs += [float(c[1]) - r, float(c[1]) + r]; ys += [float(c[2]) - r, float(c[2]) + r]
                elif g[0] == 'arc':
                    for k in ('start', 'mid', 'end'):
                        xs.append(float(get(g, k)[1])); ys.append(float(get(g, k)[2]))
        if not xs:
            return -2, -2, 2, 2
        return min(xs), min(ys), max(xs), max(ys)

    def _set_prop(self, s, name, x, y, ang, hide=None, justify=None):
        p = prop(s, name)
        p[:] = [c for c in p if not (isinstance(c, list) and c[0] in ('at', 'hide'))]
        p.insert(3, ['at', fnum(x), fnum(y), str(ang)])
        if hide if hide is not None else name not in ('Reference', 'Value'):
            p.insert(4, ['hide', 'yes'])
        eff = get(p, 'effects')
        eff[:] = [c for c in eff if not (isinstance(c, list) and c[0] == 'justify')]
        if justify:
            eff.append(['justify'] + justify.split())

    def _apply_symbol(self, key, pl):
        ref, unit = key
        s = self.inst[key]
        x, y, rot, m = pl
        get(s, 'at')[1:] = [fnum(x), fnum(y), str(rot)]
        s[:] = [c for c in s if not (isinstance(c, list) and c[0] in ('mirror', 'fields_autoplaced'))]
        if m:
            s.insert(s.index(get(s, 'at')) + 1, ['mirror', m])
        ang = 0 if rot in (0, 180) else 90
        for p in getall(s, 'property'):
            if p[1] not in ('Reference', 'Value'):
                self._set_prop(s, p[1], x, y, 0, hide=True)
        x0, y0, x1, y1 = self._bbox(self._key(s))
        c = [xf(a, b, rot, m) for a in (x0, x1) for b in (y0, y1)]
        bx0, bx1 = min(p[0] for p in c), max(p[0] for p in c)
        by0, by1 = min(p[1] for p in c), max(p[1] for p in c)
        refv, val = prop(s, 'Reference')[2], prop(s, 'Value')[2]
        w = lambda t: 1.05 * len(t)
        pins = [(xf(q[2], q[3], rot, m), pin_out_dir(q[4], rot, m)) for q in self._pins(ref, unit)]
        two = len(pins) == 2 and self._key(s).split(':')[0] == 'Device'
        if two and pins[0][1][0] == 0:                 # vertical two-pin part: text on the right
            rp = (bx1 + 1.0 + w(refv) / 2, -1.1)
            vp = (bx1 + 1.0 + w(val) / 2, 1.1)
        elif two:                                      # horizontal two-pin part: one line above
            tot = w(refv) + 1.8 + w(val)
            rp = (-tot / 2 + w(refv) / 2, by0 - 1.3)
            vp = (tot / 2 - w(val) / 2, by0 - 1.3)
        else:                                          # IC or connector: above and below, clear of pins
            top = [q[0][0] for q in pins if q[1] == (0, -1)]
            bot = [q[0][0] for q in pins if q[1] == (0, 1)]
            rp = (bx0 + w(refv) / 2, by0 - 1.4)
            if top and min(top) - 1.2 < bx0 + w(refv):
                rp = (min(top) - 1.2 - w(refv) / 2, by0 - 1.4)
            vp = (bx0 + w(val) / 2, by1 + 1.5)
            if bot and min(bot) - 1.2 < bx0 + w(val):
                if bx1 - (max(bot) + 1.2) >= w(val) - 2:
                    vp = (max(bot) + 1.2 + w(val) / 2, by1 + 1.5)
                else:
                    vp = (min(bot) - 2.8 - w(val) / 2, by1 + 1.5)
        o = self.txt_over.get(ref, (None, None))
        if o[0]:
            rp = (o[0][1] + w(refv) / 2, o[0][2]) if o[0][0] == 'L' else o[0]
        if o[1]:
            vp = (o[1][1] + w(val) / 2, o[1][2]) if o[1][0] == 'L' else o[1]
        hide_val = unit != 1 and len([k for k in self.inst if k[0] == ref]) > 1
        self._set_prop(s, 'Reference', x + rp[0], y + rp[1], ang, hide=False)
        self._set_prop(s, 'Value', x + vp[0], y + vp[1], ang, hide=hide_val)

    def _power_symbol(self, pt, net, rot, flag=False):
        key = 'power:PWR_FLAG' if flag else POWER[net]
        s = copy.deepcopy(self.tmpl[key])
        self.npwr += 1
        ref = Q('#%s%03d' % ('FLG' if flag else 'PWR', self.npwr))
        get(s, 'at')[1:] = [fnum(pt[0]), fnum(pt[1]), str(rot)]
        s[:] = [c for c in s if not (isinstance(c, list) and c[0] in ('mirror', 'fields_autoplaced'))]
        get(s, 'uuid')[1] = uid()
        for c in getall(s, 'pin'):
            get(c, 'uuid')[1] = uid()
        for p in getall(s, 'property'):
            self._set_prop(s, p[1], pt[0], pt[1], 0, hide=True)
        prop(s, 'Reference')[2] = ref
        get(get(get(get(s, 'instances'), 'project'), 'path'), 'reference')[1] = ref
        if not flag and net != 'GND':
            d = {0: (0, -4.1), 90: (-4.3 - 0.5 * len(net), 0), 180: (0, 4.1), 270: (4.3 + 0.5 * len(net), 0)}[rot]
            self._set_prop(s, 'Value', pt[0] + d[0], pt[1] + d[1], 0 if rot in (0, 180) else 90, hide=False)
        return s

    def write(self, dst):
        r = self.root
        keep = [c for c in r if not (isinstance(c, list) and c[0] in (
            'wire', 'junction', 'label', 'global_label', 'no_connect', 'text', 'rectangle', 'polyline'))]
        keep = [c for c in keep if not (isinstance(c, list) and c[0] == 'symbol' and
                                        prop(c, 'Reference')[2].startswith('#'))]
        tail = [c for c in keep if isinstance(c, list) and c[0] in ('sheet_instances', 'embedded_fonts')]
        body = [c for c in keep if c not in tail]
        for key, pl in self.placed.items():
            self._apply_symbol(key, pl)
        stroke = ['stroke', ['width', '0'], ['type', 'default']]
        for p, q in self.segs:
            body.append(['wire', ['pts', ['xy', fnum(p[0]), fnum(p[1])], ['xy', fnum(q[0]), fnum(q[1])]],
                         copy.deepcopy(stroke), ['uuid', uid()]])
        for p in sorted(self.juncs):
            body.append(['junction', ['at', fnum(p[0]), fnum(p[1])], ['diameter', '0'],
                         ['color', '0', '0', '0', '0'], ['uuid', uid()]])
        for p in self.ncs:
            body.append(['no_connect', ['at', fnum(p[0]), fnum(p[1])], ['uuid', uid()]])
        font = ['font', ['size', '1.27', '1.27']]
        for pt, name, ang in self.labels:
            body.append(['label', Q(name), ['at', fnum(pt[0]), fnum(pt[1]), str(ang)],
                         ['effects', copy.deepcopy(font), ['justify', 'left' if ang in (0, 90) else 'right', 'bottom']],
                         ['uuid', uid()]])
        for pt, net, rot in self.pwrs:
            body.append(self._power_symbol(pt, net, rot))
        for pt in self.flags:
            body.append(self._power_symbol(pt, None, 0, flag=True))
        for x, y, s, size, bold, justify in self.texts:
            f = ['font', ['size', fnum(size), fnum(size)]] + ([['bold', 'yes']] if bold else [])
            body.append(['text', Q(s), ['exclude_from_sim', 'no'], ['at', fnum(x), fnum(y), '0'],
                         ['effects', f, ['justify', justify, 'bottom']], ['uuid', uid()]])
        for x0, y0, x1, y1 in self.rects:
            body.append(['rectangle', ['start', fnum(x0), fnum(y0)], ['end', fnum(x1), fnum(y1)],
                         ['stroke', ['width', '0.15'], ['type', 'dash']], ['fill', ['type', 'none']], ['uuid', uid()]])
        r[:] = body + tail
        open(dst, 'w').write(dump(r) + '\n')
