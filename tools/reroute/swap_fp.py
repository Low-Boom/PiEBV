#!/usr/bin/env python3
"""Replace the footprints that the schematic netlist changed. Position, rotation and reference text stay.

    python3 swap_fp.py PiEBV_Pico.kicad_pcb X.net        (sync_pcb.py runs this first)
"""
import os
import sys
import pcbnew
from schlib import parse, get, getall

PCB, NET = sys.argv[1:3]
FPLIB = os.environ.get('KICAD_FOOTPRINT_DIR', '/usr/share/kicad/footprints')   # as tools/rev2/build.sh
comps = {str(get(c, 'ref')[1]): (str(get(c, 'footprint')[1]),)
         for c in getall(get(parse(open(NET).read()), 'components'), 'comp')}
b = pcbnew.LoadBoard(PCB)
fps = {f.GetReference(): f for f in b.GetFootprints()}
swapped = 0
for ref, f in list(fps.items()):
    if ref not in comps or ':' not in comps[ref][0] or str(f.GetFPID().GetUniStringLibId()) == comps[ref][0]:
        continue
    lib, name = comps[ref][0].split(':')
    local = os.path.join(os.path.dirname(os.path.abspath(PCB)), 'libs', lib + '.pretty')   # project library
    n = pcbnew.FootprintLoad(local if os.path.isdir(local) else '%s/%s.pretty' % (FPLIB, lib), name)
    n.SetFPID(pcbnew.LIB_ID(lib, name))
    n.SetReference(ref)
    n.SetValue(f.GetValue())
    for fld in f.GetFields():               # Datasheet, Description and the other schematic fields
        if fld.GetName() not in ('Reference', 'Value') and n.HasField(fld.GetName()):
            n.GetField(fld.GetName()).SetText(fld.GetText())
    n.SetPosition(f.GetPosition())
    n.SetOrientationDegrees(f.GetOrientationDegrees())
    o, t = f.Reference(), n.Reference()
    t.SetPosition(o.GetPosition())
    t.SetTextAngle(o.GetTextAngle())
    t.SetTextSize(o.GetTextSize())
    t.SetTextThickness(o.GetTextThickness())
    t.SetVisible(o.IsVisible())
    print('footprint', ref, f.GetFPID().GetUniStringLibId(), '->', comps[ref][0])
    b.Remove(f)
    b.Add(n)
    swapped += 1
if swapped:
    b.Save(PCB)
