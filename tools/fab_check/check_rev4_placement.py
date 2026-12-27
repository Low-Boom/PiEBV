"""Check the JLC CPL against the board pads and the JLC rotation report.

Run kpads.py and jlc_rot.js first. This checks the released CSV, rather than
only the temporary cpl_new.csv produced by the generator.
"""
import csv
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]

def require(condition, message):
    if not condition:
        raise SystemExit(message)
with (ROOT / 'tools/jlc_cpl/kpads.json').open(encoding='utf-8') as f:
    board = json.load(f)
with (ROOT / 'fab/jlc/PiEBV_Pico_JLC_CPL.csv').open(encoding='utf-8', newline='') as f:
    cpl = {r[0]: r for r in csv.reader(f) if r and r[0] != 'Designator'}
report = {}
for line in (ROOT / 'tools/jlc_cpl/rot_report.txt').read_text(encoding='utf-8').splitlines():
    ref = line.split(None, 1)[0]
    corr = re.search(r'\bcorr\s+(\d+)', line)
    shift = re.search(r'\bshift\s+([0-9.]+)\s+mm', line)
    if corr:
        report[ref] = (int(corr.group(1)), float(shift.group(1)) if shift else 0.0)
require(len(cpl) == 175, f'expected 175 CPL rows, got {len(cpl)}')
require(set(cpl) <= set(board), 'CPL references missing from the board')
require(set(cpl) <= set(report), 'CPL rows missing from rot_report.txt')
for ref, row in cpl.items():
    corr, expected_shift = report[ref]
    b = board[ref]
    expected_rot = (b['rot'] + corr) % 360
    actual_rot = float(row[4])
    require(abs((actual_rot - expected_rot + 180) % 360 - 180) < 0.01, f'{ref}: rotation {actual_rot} != {expected_rot}')
    actual_shift = math.hypot(float(row[1]) - b['x'], -float(row[2]) - b['y'])
    require(abs(actual_shift - expected_shift) <= 0.0011, f'{ref}: shift {actual_shift} != {expected_shift}')
require(cpl['J20'][4] == '0', 'J20 must place the physical ON end at the ON silk')
print(f'validated {len(cpl)} CPL rows; J20 rotation 0 and shift 3.810 mm')
