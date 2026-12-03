#!/usr/bin/env python3
"""Part values that changed after sync_pcb.py:  python3 set_values.py PCB"""
import sys
import pcbnew

NEW = {'R73': ('6.8k', None), 'R74': ('6.8k', None), 'C39': ('1uF', 'Q3 gate to source: slow turn-on (about 3.4 ms)')}
b = pcbnew.LoadBoard(sys.argv[1])
for f in b.GetFootprints():
    v = NEW.get(f.GetReference())
    if v:
        f.SetValue(v[0])
        if v[1]:
            f.SetField('Description', v[1])
b.Save(sys.argv[1])
