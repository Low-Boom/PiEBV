#!/usr/bin/env python3
"""Remove the parts and silkscreen texts of the start board that the new schematic does not have.

    python3 prune_pcb.py PCB

J10 and R19 are removed: the firmware selects the camera trigger. Their silkscreen texts go, and two
texts change. This is a separate process: pcbnew objects are not safe to use after a Remove().
"""
import sys
import pcbnew

REMOVE = ('J10', 'R19')
TEXT_REMOVE = ('CH1', 'TRG', 'MKR', 'CAMERA TRIGGER:', 'TRG-MKR = MARKER', 'TRG-CH1 = LASER 1')
TEXT_CHANGE = {'J10/J21': 'J21', 'PiEBV Rev 2  ': 'PiEBV Rev 3  '}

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
gone += [f for f in b.GetFootprints() if f.GetReference() in REMOVE]
for item in gone:
    b.Remove(item)
b.Save(sys.argv[1])
print('removed: %d items' % len(gone))
