"""Small KiCad schematic helpers: S-expression tree, pin positions, item builders."""
import re
import uuid as _uuid


class Q(str):
    """A quoted string token."""


_TOK = re.compile(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+')


def parse(text):
    tok = _TOK.findall(text)
    pos = [0]

    def rd():
        out = []
        while pos[0] < len(tok):
            k = tok[pos[0]]
            pos[0] += 1
            if k == '(':
                out.append(rd())
            elif k == ')':
                return out
            elif k.startswith('"'):
                out.append(Q(re.sub(r'\\(.)', lambda m: {'n': '\n'}.get(m.group(1), m.group(1)), k[1:-1])))
            else:
                out.append(k)
        return out
    return rd()[0]


def _atom(a):
    if isinstance(a, Q):
        return '"' + a.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
    return str(a)


def dump(node, ind=0):
    """Serialize; one list per line when it has child lists (KiCad re-formats on its next save)."""
    pad = '\t' * ind
    if not any(isinstance(c, list) for c in node):
        return pad + '(' + ' '.join(_atom(c) for c in node) + ')'
    head = []
    i = 0
    while i < len(node) and not isinstance(node[i], list):
        head.append(_atom(node[i]))
        i += 1
    lines = [pad + '(' + ' '.join(head)]
    for c in node[i:]:
        lines.append(dump(c, ind + 1) if isinstance(c, list) else '\t' * (ind + 1) + _atom(c))
    lines.append(pad + ')')
    return '\n'.join(lines)


def get(node, key):
    for c in node:
        if isinstance(c, list) and c and c[0] == key:
            return c
    return None


def getall(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def prop(sym, name):
    for c in getall(sym, 'property'):
        if c[1] == name:
            return c
    return None


def uid():
    return Q(str(_uuid.uuid4()))


def fnum(v):
    s = '%.4f' % v
    s = s.rstrip('0').rstrip('.')
    return s if s not in ('-0', '') else '0'


# ---- library pins -------------------------------------------------------------------------------
def lib_pins(libsym):
    """{unit: [(number, name, x, y, angle, type)]}; unit 0 = common to all units."""
    out = {}
    for u in getall(libsym, 'symbol'):
        m = re.match(r'.*_(\d+)_(\d+)$', u[1])
        unit = int(m.group(1))
        for p in getall(u, 'pin'):
            at = get(p, 'at')
            out.setdefault(unit, []).append((str(get(p, 'number')[1]), str(get(p, 'name')[1]),
                                             float(at[1]), float(at[2]), int(float(at[3])), p[1]))
    return out


def xf(px, py, rot, mirror):
    """Library point (y up) -> offset on the sheet (y down) for a symbol at rot / mirror."""
    x, y = px, -py
    for _ in range((rot // 90) % 4):  # KiCad rotates counter-clockwise on the screen
        x, y = y, -x
    if mirror == 'x':                 # the mirror acts after the rotation
        y = -y
    elif mirror == 'y':
        x = -x
    return x, y


def pin_out_dir(angle, rot, mirror):
    """Unit vector on the sheet pointing away from the body at the pin's connection end."""
    import math
    a = math.radians(angle)
    dx, dy = -math.cos(a), -math.sin(a)  # library: pin line runs from the end toward angle
    x, y = xf(dx, dy, rot, mirror)
    return int(round(x)), int(round(y))
