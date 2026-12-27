#!/usr/bin/env python3
"""Remove the parts and silkscreen texts of the start board that the new schematic does not have.

    python3 prune_pcb.py PCB

J10 and R19 are removed: the firmware selects the camera trigger. Their silkscreen texts go, and one
text changes. The field for the measured J12 offset is removed also: the firmware keeps the offset. The title block
gets revision 3. Rev 4 is a later manual edit; do not use this script to stamp a Rev 4 board. This is a separate process: pcbnew objects are not safe to use after a Remove().
"""
import sys
import pcbnew

REMOVE = ('J10', 'R19')
TEXT_REMOVE = ('CH1', 'TRG', 'MKR', 'CAMERA TRIGGER:', 'TRG-MKR = MARKER', 'TRG-CH1 = LASER 1',
               'J12-TRIG OFFSET (MEASURED)', 'RISE', 'FALL', 'J10/J21', 'ns')
TEXT_CHANGE = {'PiEBV Rev 2  ': 'PiEBV Rev 3  '}
FIELD = (150.0, 71.0, 175.0, 86.0)         # area of the offset field: its three boxes go (x1, y1, x2, y2, mm)

b = pcbnew.LoadBoard(sys.argv[1])
gone = []
for d in b.GetDrawings():
    if d.GetClass() != 'PCB_TEXT':
        continue
    for old, new in TEXT_CHANGE.items():
        if d.GetText().startswith(old):
            d.SetText(new + d.GetText()[len(old):])
    if d.GetText() in TEXT_REMOVE:
        gone.append(d)
for d in b.GetDrawings():
    if d.GetClass() == 'PCB_SHAPE' and d.GetLayer() == pcbnew.F_SilkS:
        r = d.GetBoundingBox()
        if (FIELD[0] < pcbnew.ToMM(r.GetX()) and pcbnew.ToMM(r.GetRight()) < FIELD[2] and
                FIELD[1] < pcbnew.ToMM(r.GetY()) and pcbnew.ToMM(r.GetBottom()) < FIELD[3]):
            gone.append(d)
gone += [f for f in b.GetFootprints() if f.GetReference() in REMOVE]
for item in gone:
    b.Remove(item)
tb = b.GetTitleBlock()
tb.SetRevision('3')
tb.SetDate('2026-12-04')
b.Save(sys.argv[1])
print('removed: %d items' % len(gone))
