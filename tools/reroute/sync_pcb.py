#!/usr/bin/env python3
"""Make the PCB agree with the schematic netlist: add the new parts, set all pad nets and values.

    kicad-cli sch export netlist --format kicadsexpr -o X.net PiEBV_Pico.kicad_sch
    python3 sync_pcb.py PiEBV_Pico.kicad_pcb X.net

All positions are absolute, so a second run changes nothing. The work is done on a copy beside the board; the
board is replaced only at the end of a run without error. KICAD_FOOTPRINT_DIR: the KiCad footprint libraries.
"""
import atexit
import glob
import os
import shutil
import subprocess
import sys
import pcbnew
from schlib import parse, get, getall

PCB, NET = sys.argv[1:3]
FPLIB = os.environ.get('KICAD_FOOTPRINT_DIR', '/usr/share/kicad/footprints')   # as tools/rev2/build.sh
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
    'R77': (237.0, 99.6, 0, 101.3),          # pull-down of the U19 input (GP9), 4.4 mm from U19 pin 2
    # J12 self-calibration (phase detector). R78 pad 1 is on the Trigger6 track; the track gets no added length.
    'R78': (201.6, 94.6, 0, 96.2),
    'U26': (205.9, 94.9, 0, 97.2),
    'C43': (210.5, 93.95, 0, 92.4),
    'R81': (210.5, 96.1, 0, 97.7),
    # divider at the J12 driver U19, above pin 7: the 12 V net stays short. The CAL_SYNC pads are together.
    'C45': (240.8, 90.6, 180, 89.2),
    'C44': (244.6, 90.6, 180, 89.2),
    'R80': (240.8, 92.7, 180, 94.4),
    'R79': (244.6, 92.7, 180, 94.4),
    'R82': (242.7, 88.645, 0, 88.3),         # series resistor of the CAL_SYNC track, at the divider node
    'C46': (155.245, 46.0, 90, 48.7),        # at the Pico ADC pin (J15 pad 10, GP26)
}
# reference texts of older parts that must leave the row: ref -> (x, y)
REFMOVE = {'C12': (266.6, 109.2), 'C14': (251.6, 113.4), 'C15': (249.0, 113.4),
           'C21': (248.6, 100.2),          # clear of the R75 text
           'C41': (220.9, 90.3),           # clear of the U16 text
           'R20': (239.9, 85.4), 'C22': (250.0, 91.4),
           'R82': (238.9, 88.3), 'C45': (237.4, 90.6), 'C44': (245.9, 87.6)}     # clear of the divider C44, C45, R79, R80
# older parts with a reference text of 0.8 mm: they get the size of the new parts
REFSIZE = ('C6', 'C7', 'U9', 'U24')
# silkscreen notes: (x, y of the top left corner, text)
NOTES = []
REF_H, REF_W = 1.0, 0.15                   # reference text height and line width, mm

# older parts that move: ref -> (x, y), the positions on the released board (start board of commit 32b87e4:
# U24 262.5 123.5, R9 210 56, R17 191 46, R18 194 66.5). U24: the ST land pattern is 0.45 mm longer at the leads; clear of D7
# R9: the pull-down of the camera trigger line, now at the U5 input. R17 and R18: the pull-downs of the two
# laser pulse lines, each 1.8 mm from its lane at x = 190 (R17 above the CH1 lane, R18 below the CH2 lane), so that the two lines have equal branches.
PLACE = {'U24': (262.0, 123.5), 'R9': (208.4, 90.7), 'R17': (191.0, 52.0), 'R18': (191.0, 66.1)}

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

HERE = os.path.dirname(os.path.abspath(__file__))
OUT, PCB = PCB, '.sync_tmp'.join(os.path.splitext(PCB))     # beside the board: swap_fp.py reads libs/ there
atexit.register(lambda: [os.remove(p) for p in glob.glob(os.path.splitext(PCB)[0] + '.*') if os.path.exists(p)])   # also KiCad's project files of the copy
shutil.copyfile(OUT, PCB)
subprocess.run([sys.executable, os.path.join(HERE, 'prune_pcb.py'), PCB], check=True)   # J10, R19 and their texts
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
for ref, (x, y) in PLACE.items():         # the footprint and its reference text move together
    fps[ref].SetPosition(pcbnew.VECTOR2I(round(x * 1e6), round(y * 1e6)))    # MM() cuts 66.1 to 66.099999
for ref in REFSIZE:
    fps[ref].Reference().SetTextSize(pcbnew.VECTOR2I(MM(REF_H), MM(REF_H)))
    fps[ref].Reference().SetTextThickness(MM(REF_W))
for ref, (x, y) in REFMOVE.items():
    fps[ref].Reference().SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))

for d in list(b.GetDrawings()):            # silkscreen notes of this tool (made again on each run)
    if d.GetClass() == 'PCB_TEXT' and d.GetText().startswith(tuple(t[2].split('\n')[0] for t in NOTES)):
        b.Remove(d)
for x, y, text in NOTES:
    t = pcbnew.PCB_TEXT(b)
    t.SetText(text)
    t.SetLayer(pcbnew.F_SilkS)
    t.SetTextSize(pcbnew.VECTOR2I(MM(REF_H), MM(REF_H)))
    t.SetTextThickness(MM(REF_W))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_TOP)
    t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    b.Add(t)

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
os.replace(PCB, OUT)
print('pads with a new net name:', changed)
