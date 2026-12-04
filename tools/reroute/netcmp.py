#!/usr/bin/env python3
"""Compare two KiCad netlists: netcmp.py OLD.net NEW.net  (prints the differences)."""
import sys
from schlib import parse


def load(path):
    n = parse(open(path).read())
    pins, comps = {}, {}
    for sec in n[1:]:
        if isinstance(sec, list) and sec[0] == 'components':
            for c in sec[1:]:
                d = {x[0]: x[1] for x in c[1:] if isinstance(x, list) and len(x) > 1 and isinstance(x[1], str)}
                comps[str(d['ref'])] = (str(d.get('value')), str(d.get('footprint')))
        if isinstance(sec, list) and sec[0] == 'nets':
            for net in sec[1:]:
                name = str([x[1] for x in net[1:] if x[0] == 'name'][0]).lstrip('/')
                for x in net[1:]:
                    if x[0] == 'node':
                        d = {y[0]: y[1] for y in x[1:]}
                        pins[(str(d['ref']), str(d['pin']))] = name
    return comps, pins


if __name__ == '__main__':
    (ca, pa), (cb, pb) = load(sys.argv[1]), load(sys.argv[2])
    for r in sorted(set(ca) | set(cb)):
        if ca.get(r) != cb.get(r):
            print('component', r, ca.get(r), '->', cb.get(r))
    n = 0
    for k in sorted(set(pa) | set(pb)):
        a, b = pa.get(k), pb.get(k)
        if a != b and not (str(a).startswith('unconnected-') and str(b).startswith('unconnected-')):
            print('pin %s.%s: %s -> %s' % (k[0], k[1], a, b)); n += 1
    print('%d pin differences' % n)
