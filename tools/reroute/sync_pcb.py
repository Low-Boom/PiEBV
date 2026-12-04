#!/usr/bin/env python3
"""Make the PCB agree with the schematic netlist: add the new parts, set all pad nets and values.

    kicad-cli sch export netlist --format kicadsexpr -o X.net PiEBV_Pico.kicad_sch
    python3 sync_pcb.py PiEBV_Pico.kicad_pcb X.net
"""
import os
import subprocess
import sys
import pcbnew
from schlib import parse, get, getall

PCB, NET = sys.argv[1:3]
FPLIB = '/usr/share/kicad/footprints'
MM = pcbnew.FromMM

# new parts; the VBUS gate is one row between R32 and the buck input capacitor C12
# ref -> (x, y, rotation, reference text y)
NEW = {
    'Q3': (266.5, 105.2, 180, 102.75),
    'R73': (262.9, 105.2, 90, 101.5),
    'C39': (260.8, 105.2, 90, 102.75),
    'R74': (258.7, 105.2, 90, 101.5),
    'U25': (255.4, 105.2, 0, 102.75),
    'R71': (252.1, 105.2, 90, 101.5),
    'R72': (250.0, 105.2, 90, 102.75),
    'R75': (247.9, 105.2, 90, 101.5),        # hysteresis: pad 1 (REF) is beside R72 pad 1
    'R76': (245.8, 105.2, 270, 102.75),       # VBUS_SW to GND: pad 1 (VBUS_SW) is beside R75 pad 2
    'C40': (228.0, 95.0875, 270, 97.5),      # U16 input: pad 1 is 2.7 mm from U16 pin 1
    'C41': (221.6, 92.6125, 90, 90.3),       # U16 output: pad 1 is on the line of U16 pin 6
    'C42': (211.6, 66.9375, 270, 69.9),      # U10 supply: beside pin 5, above the LASER_EN track
}
# reference texts of older parts that must leave the row: ref -> (x, y)
REFMOVE = {'C12': (266.6, 109.2), 'C14': (251.6, 113.4), 'C15': (249.0, 113.4),
           'C21': (248.6, 100.2),          # clear of the R75 text
           'C41': (220.9, 90.3)}           # clear of the U16 text
# older parts with a reference text of 0.8 mm: they get the size of the new parts
REFSIZE = ('C6', 'C7', 'U9', 'U24')
REF_H, REF_W = 1.0, 0.15                   # reference text height and line width, mm

# older parts that move: ref -> (dx, dy). U24: the ST land pattern is 0.45 mm longer at the leads; clear of D7
SHIFT = {'U24': (-0.5, 0.0)}

tree = parse(open(NET).read())
comps = {}
for c in getall(get(tree, 'components'), 'comp'):
    d = get(c, 'description')
    comps[str(get(c, 'ref')[1])] = (str(get(c, 'footprint')[1]), str(get(c, 'value')[1]),
                                    str(get(get(c, 'sheetpath'), 'tstamps')[1]) + str(get(c, 'tstamps')[1]),
                                    str(d[1]) if d else '')
padnet = {}
for n in getall(get(tree, 'nets'), 'net'):
    name = str(get(n, 'name')[1])
    for nd in getall(n, 'node'):
        padnet[(str(get(nd, 'ref')[1]), str(get(nd, 'pin')[1]))] = name

if '--no-swap' not in sys.argv:             # a separate process: wrappers of removed footprints are not safe
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'swap_fp.py'), PCB, NET], check=True)
b = pcbnew.LoadBoard(PCB)
fps = {f.GetReference(): f for f in b.GetFootprints()}

for ref, (x, y, rot, ty) in NEW.items():
    f = fps.get(ref)
    if f is None:
        lib, name = comps[ref][0].split(':')
        f = pcbnew.FootprintLoad('%s/%s.pretty' % (FPLIB, lib), name)
        f.SetFPID(pcbnew.LIB_ID(lib, name))
        f.SetReference(ref)
        f.SetValue(comps[ref][1])
        b.Add(f)
    f.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    f.SetOrientationDegrees(rot)
    t = f.Reference()                      # horizontal reference above the part
    t.SetTextAngleDegrees(0)
    t.SetTextSize(pcbnew.VECTOR2I(MM(REF_H), MM(REF_H)))
    t.SetTextThickness(MM(REF_W))
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(ty)))
    fps[ref] = f
for ref, (dx, dy) in SHIFT.items():       # the footprint and its reference text move together
    fps[ref].Move(pcbnew.VECTOR2I(MM(dx), MM(dy)))
for ref in REFSIZE:
    fps[ref].Reference().SetTextSize(pcbnew.VECTOR2I(MM(REF_H), MM(REF_H)))
    fps[ref].Reference().SetTextThickness(MM(REF_W))
for ref, (x, y) in REFMOVE.items():
    fps[ref].Reference().SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))

extra = sorted(set(fps) - set(comps))
missing = sorted(set(comps) - set(fps))
print('on the PCB only:', [r for r in extra if not r.startswith(('MH', 'FID', 'H'))])
print('in the schematic only:', missing)

nets = {}
changed = 0
for ref, f in fps.items():
    if ref in comps:
        f.SetPath(pcbnew.KIID_PATH(comps[ref][2]))
        if comps[ref][3]:
            f.SetField('Description', comps[ref][3])
        if f.GetValue() != comps[ref][1]:
            print('value', ref, f.GetValue(), '->', comps[ref][1])
            f.SetValue(comps[ref][1])
    else:
        f.SetBoardOnly(True)
    for p in f.Pads():
        name = padnet.get((ref, p.GetNumber()), '')
        if name not in nets:
            ni = b.FindNet(name) if name else b.FindNet(0)
            if ni is None:
                ni = pcbnew.NETINFO_ITEM(b, name)
                b.Add(ni)
            nets[name] = ni
        if p.GetNetname() != name:
            changed += 1
        p.SetNet(nets[name])
b.BuildListOfNets()
b.Save(PCB)
print('pads with a new net name:', changed)
