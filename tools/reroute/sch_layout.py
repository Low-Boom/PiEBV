#!/usr/bin/env python3
"""Draw the PiEBV schematic again in function blocks, and add the VBUS gate.

  python3 sch_layout.py IN.kicad_sch BASE.net OUT.kicad_sch

BASE.net is the netlist of IN.kicad_sch (kicad-cli sch export netlist --format kicadsexpr).
The result has the same connections as BASE.net, plus the VBUS gate (Q3, U25, R71-R76, C39) and the capacitors C40-C42:
U17 and U24 move from VBUS_PD to the switched net VBUS_SW.
"""
import re
import sys

from schlib import parse
from sch_engine import Sch, P

SRC, NET, DST = sys.argv[1:4]
SYMS = '/usr/share/kicad/symbols/'


def load_net(path):
    n = parse(open(path).read())
    out = {}
    for sec in n[1:]:
        if isinstance(sec, list) and sec[0] == 'nets':
            for net in sec[1:]:
                name = [x[1] for x in net[1:] if x[0] == 'name'][0]
                name = name[1:] if name.startswith('/') else name
                for x in net[1:]:
                    if x[0] == 'node':
                        d = {y[0]: y[1] for y in x[1:]}
                        out[(str(d['ref']), str(d['pin']))] = str(name)
    return out


nets = load_net(NET)
# ---- VBUS gate: the 12 V consumers move to the switched net ---------------------------------------
for k in [('U17', '1'), ('U17', '2'), ('U17', '3'), ('C16', '1'), ('U24', '1'), ('C37', '1'), ('D7', '1')]:
    assert nets[k] == 'VBUS_PD', k
    nets[k] = 'VBUS_SW'

s = Sch(SRC, nets)
s.remove_part('U11')  # documentation-only symbol of the Pico module; the sockets J14/J15 are the parts
fet = s.add_lib(SYMS + 'Transistor_FET.kicad_sym', 'AO3401A', 'Transistor_FET')
ref = s.add_lib(SYMS + 'Reference_Voltage.kicad_sym', 'TL431DBZ', 'Reference_Voltage')
R08 = 'Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder'
C08 = 'Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder'
GATE, REF, KA = 'Net-(Q3-G)', 'Net-(U25-REF)', 'Net-(U25-K)'
# BOM changes that decrease the number of extended part lines at JLCPCB
s.set_value('D1', 'White')
# land patterns that agree with the data sheets and with the JLCPCB footprints
s.set_footprint('U9', 'Package_TO_SOT_SMD:SOT-23-5')
s.set_footprint('U15', 'Package_TO_SOT_SMD:TSOT-23-6')
s.set_footprint('U16', 'Package_TO_SOT_SMD:Texas_R-PDSO-G6')     # TI DCK0006A land pattern
# U14: the library footprint with the paste of the exposed pad in three windows (clear of the two via holes)
s.set_footprint('U14', 'PiEBV_Local:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm_PasteSplit')
# U24: the land pattern that the L78M data sheet recommends (ST DS0425, Table 24)
s.set_footprint('U24', 'PiEBV_Local:TO-252-2_ST_DPAK')
s.set_value('U3', '74LVC1G04', 'Pixel-reset inverter. A 74LVC1G04 on the 74LVC1G00 symbol: pins 1 and 2 are joined '
            'on the board, and pin 1 of the 74LVC1G04 has no internal connection')
s.new_part('Q3', 'Q1', fet, 'AO3401A', 'Package_TO_SOT_SMD:SOT-23',
           'VBUS gate: P-MOSFET switch, on while VBUS_PD is above about 13 V',
           {'1': GATE, '2': 'VBUS_PD', '3': 'VBUS_SW'})
s.new_part('U25', 'Q1', ref, 'TL431B', 'Package_TO_SOT_SMD:SOT-23',
           'VBUS gate threshold (0.5 % grade): conducts while its REF pin is above 2.495 V',
           {'1': KA, '2': REF, '3': 'GND'})
s.new_part('R71', 'R10', 'Device:R_Small', '10k', R08, 'VBUS gate threshold divider, top (0.1 %)', {'1': 'VBUS_PD', '2': REF})
s.new_part('R72', 'R10', 'Device:R_Small', '2.32k', R08, 'VBUS gate threshold divider, bottom (0.1 %)', {'1': REF, '2': 'GND'})
s.new_part('R73', 'R10', 'Device:R_Small', '6.8k', R08, 'Q3 gate to source: holds Q3 off', {'1': 'VBUS_PD', '2': GATE})
s.new_part('R74', 'R10', 'Device:R_Small', '6.8k', R08, 'Q3 gate drive: limits Vgs to half of VBUS', {'1': GATE, '2': KA})
s.new_part('R75', 'R10', 'Device:R_Small', '330k', R08, 'VBUS gate hysteresis (about 0.4 V)', {'1': REF, '2': 'VBUS_SW'})
s.new_part('R76', 'R10', 'Device:R_Small', '100k', R08, 'Pulls VBUS_SW to GND while Q3 is off', {'1': 'VBUS_SW', '2': 'GND'})
s.new_part('C40', 'C11', 'Device:C', '1uF', C08, 'U16 input capacitor, at the pin', {'1': '+5V_PD', '2': 'GND'})
s.new_part('C41', 'C11', 'Device:C', '1uF', C08, 'U16 output capacitor, at the pin', {'1': '+5V', '2': 'GND'})
s.new_part('C42', 'C4', 'Device:C', '0.1uF', C08, 'U10 supply capacitor', {'1': '+5V', '2': 'GND'})
# ---- Trigger selection in firmware: J10 and R19 are removed --------------------------------------------
# GP11 drives the camera trigger buffer U5 directly. U19 (External Sync Out) has its own pin, GP9.
assert nets[('U19', '2')] == 'PWM_TRIG_TAP' and nets[('J14', '12')].startswith('unconnected-')
s.remove_part('J10')
s.remove_part('R19')
for k in [k for k in s.nets if k[0] in ('J10', 'R19')]:
    del s.nets[k]
s.nets[('U5', '2')] = s.nets[('R9', '1')] = 'PWM_Trig'
s.nets[('U19', '2')] = s.nets[('J14', '12')] = 'EXT_SYNC_GPIO'
s.new_part('R77', 'R9', 'Device:R_Small', '4.7k', R08, 'Pull-down on EXT_SYNC_GPIO: holds the U19 input low before GP9 is driven',
           {'1': 'EXT_SYNC_GPIO', '2': 'GND'})
# Pull-downs on the four Pico pulse pins: 4.7k. RP2350 erratum E9 (stepping A2) needs 8.2k or less to hold
# a pin low while its input buffer is on (RP2350 datasheet, appendix D.5.1).
s.set_value('R9', '4.7k', 'Pull-down on PWM_Trig: holds the U5 input low before GP11 is driven')
s.set_value('R17', '4.7k')
s.set_value('R18', '4.7k')
# ---- J12 self-calibration: phase detector between the J12 driver output and camera trigger line 6 -----------
# U26 (XOR, supply +VCAM) is high while the two signals differ. R81 and C46 give the average to the Pico ADC
# (GP26, J15 pad 10). The firmware steps the J12 offset and finds the setting where the average is lowest.
assert nets[('J15', '10')].startswith('unconnected-')
xor = s.add_lib(SYMS + '74xGxx.kicad_sym', '74LVC1G86', '74xGxx')
s.new_part('U26', 'U5', xor, '74LVC1G86', 'Package_TO_SOT_SMD:SOT-23-5_HandSoldering',
           'J12 calibration phase detector: camera trigger 6 XOR J12 driver output',
           {'1': 'CAL_TRIG', '2': 'CAL_SYNC', '3': 'GND', '4': 'CAL_PD', '5': '+VCAM'})
s.new_part('C43', 'C4', 'Device:C', '0.1uF', C08, 'U26 supply capacitor', {'1': '+VCAM', '2': 'GND'})
s.new_part('R78', 'R9', 'Device:R_Small', '750', R08, 'Isolates the U26 input from camera trigger line 6',
           {'1': 'Trigger6', '2': 'CAL_TRIG'})
s.new_part('R79', 'R9', 'Device:R_Small', '10k', R08, 'J12 driver output to U26: divider, top', {'1': 'EXT_SYNC_DRIVE_RAW', '2': 'CAL_DIV'})
s.new_part('C44', 'C31', 'Device:C', '12pF', C08, 'J12 driver output to U26: divider compensation, top', {'1': 'EXT_SYNC_DRIVE_RAW', '2': 'CAL_DIV'})
s.new_part('R80', 'R9', 'Device:R_Small', '4.7k', R08, 'J12 driver output to U26: divider, bottom', {'1': 'CAL_DIV', '2': 'GND'})
s.new_part('C45', 'C31', 'Device:C', '12pF', C08, 'J12 driver output to U26: divider compensation, bottom', {'1': 'CAL_DIV', '2': 'GND'})
s.new_part('R82', 'R9', 'Device:R_Small', '47', R08, 'Series resistor of the CAL_SYNC track, at the divider', {'1': 'CAL_DIV', '2': 'CAL_SYNC'})
s.new_part('R81', 'R9', 'Device:R_Small', '10k', R08, 'Phase detector filter (1 ms with C46)', {'1': 'CAL_PD', '2': 'CAL_ADC'})
s.new_part('C46', 'C4', 'Device:C', '0.1uF', C08, 'Phase detector filter, at the Pico ADC pin', {'1': 'CAL_ADC', '2': 'GND'})
s.nets[('J15', '10')] = 'CAL_ADC'
s.new_part('C39', 'C11', 'Device:C', '1uF', C08, 'Q3 gate to source: slow turn-on (about 3.4 ms)', {'1': 'VBUS_PD', '2': GATE})

U = 2.54


# =================================================================================================
# Row A: camera signal fan-out (one buffer, then one hex inverter, for each of the three signals)
# =================================================================================================
def fanout(cx, cy, gate, hexinv, cap, bus_name, pull=None):
    cx, cy = P(cx, cy)
    gx, hx = cx + 14 * U, cx + 30 * U
    s.place(gate, gx, cy)
    s.place(hexinv, hx, cy)
    bus = hx - 13.97 - 3 * U
    s.wire(gate + '.4', (bus, cy))
    s.wire((bus, cy - 5 * U), (bus, cy + 2 * U))
    for pin in ('1', '3', '5', '9', '11', '13'):
        s.wire((bus, s.pp(hexinv + '.' + pin)[1]), hexinv + '.' + pin)
    s.label((bus, cy - 5 * U), bus_name, 'u')
    if pull:  # NAND with both inputs tied, and a pull-up
        x = gx - 15.24 - U
        s.wire(gate + '.1', (x, None), (None, cy + U), gate + '.2')
        s.place(pull, x - 2 * U, cy - 2 * U)
        s.wire(pull + '.2', (None, cy))
        s.wire((x, cy), (x - 3 * U, cy))
        s.label((x - 3 * U, cy), s.nets[(gate, '1')], 'l')
    s.place(cap, gx + 4 * U, cy + 5 * U)


for g in ('U1', 'U5'):
    s.txt(g, ('L', 0, -5.5), ('L', 0, 6.8))
for g in ('U3', 'U7', 'U8', 'U10'):
    s.txt(g, ('L', 2.5, -8.6), ('L', 2.5, 9.6))
s.frame(15, 15, 372, 75, 'CAMERA SIGNAL FAN-OUT (+VCAM logic)')
fanout(18, 46, 'U1', 'U2', 'C1', 'SYNC_N')
fanout(136, 46, 'U3', 'U4', 'C2', 'PIXRST_N', pull='R24')
fanout(254, 46, 'U5', 'U6', 'C3', 'TRIG_N')
s.text(20, 73, 'Sync: 1 MHz clock to the cameras', 1.1)
s.text(138, 73, 'TDRSTN: pixel reset', 1.1)
s.text(256, 73, 'Trigger: frame trigger', 1.1)

# =================================================================================================
# Row A right: camera I/O supply
# =================================================================================================
s.frame(377, 15, 579, 75, 'CAMERA I/O SUPPLY: +1V8 AND +VCAM')
x, y = P(402, 40)
s.place('U9', x, y)
s.wire('U9.1', (x - 7 * U, None))
s.wire('U9.3', (x - 4 * U, None), (None, y - U))
s.place('C6', x - 6 * U, y - U + 3.81)
s.pwr((x - 7 * U, y - U), '+5V')
ux, uy = x + 20 * U, y + U
s.place('U20', ux, uy)
s.wire('U9.5', 'U20.3')
s.place('C7', x + 5 * U, y - U + 3.81)
s.pwr((x + 8 * U, y - U), '+1V8')
s.wire('U20.5', (ux - 6 * U, None), (None, uy + 2 * U), 'U20.6')
s.wire((ux - 6 * U, uy + 2 * U), (ux - 9 * U, None))
s.pwr((ux - 9 * U, uy + 2 * U), '+3V3')
s.flag((ux - 7 * U, uy + 2 * U))
s.place('C24', ux - 8 * U, uy + 2 * U + 3.81)
s.wire('U20.7', (ux + 15 * U, None))
s.place('C23', ux + 6 * U, uy - 2 * U + 3.81)
s.place('R51', ux + 9 * U, uy - U)
s.place('R33', ux + 12 * U, uy - U)
s.place('D1', ux + 12 * U, uy + 1.5 * U, 90)
s.pwr((ux + 15 * U, uy - 2 * U), '+VCAM')
lx, ly = P(568, 62)
s.place('J22', lx, ly, 180)
s.place('R35', lx - 4 * U, ly - U, 270)
s.wire('J22.2', 'R35.1')
s.wire('R35.2', (lx - 10 * U, None))
s.label((lx - 10 * U, ly - U), 'VCAM_SEL', 'l')
s.place('R34', lx - 7 * U, ly - 2 * U)
s.place('R70', lx - 9 * U, ly - 2 * U)
s.pwr('J22.1', d='d', length=2.54)
s.txt('J22', (0, -7.5), (0, 4.2))
s.txt('R34', (0.3, -6.4), (0.3, -4.8))
s.txt('R70', (-0.3, -6.4), (-0.3, -4.8))
s.text(379, 73, 'J22 open: +VCAM = 1.8 V (IDS). J22 fitted: +VCAM = 3.3 V (EVK4).', 1.1)


# =================================================================================================
# Row B: camera ports, test points
# =================================================================================================
def port(px, py, n):
    px, py = P(px, py)
    j, rs, rt, rd = 'J%d' % n, 'R%d' % (51 + n), 'R%d' % (57 + n), 'R%d' % (63 + n)
    s.place(j, px, py)
    s.place(rd, px - 9 * U, py - 2 * U, 90)      # TDRSTN
    s.wire(j + '.3', (px - 3 * U, None), (None, py - 2 * U), rd + '.2')
    s.place(rs, px - 9 * U, py, 90)              # Sync
    s.wire(j + '.5', rs + '.2')
    s.place(rt, px + 10 * U, py - U, 90)         # Trigger
    s.wire(j + '.4', rt + '.1')
    s.pwr(j + '.2', d='r', length=2.54)
    s.txt(j, (1.3, -8.3), (1.3, 8.6))
    for q in (rd, rs):
        s.txt(q, ('L', -3.6, 2.1), ('L', 0.4, 2.1))


s.frame(15, 80, 495, 122, 'CAMERA PORTS (2x5 IDC headers, 47 ohm series resistors)')
for i in range(6):
    port(56 + i * 78, 101, i + 1)
s.frame(500, 80, 579, 122, 'RAIL TEST PADS')
for i, tp in enumerate(('TP4', 'TP5', 'TP6', 'TP7', 'TP8', 'TP9')):
    s.place(tp, 510 + i * 12, 100)
    s.txt(tp, (0, -4.6), (0, -6.4))

# =================================================================================================
# Row C: Pico sockets
# =================================================================================================
PICO = ['GP0', 'GP1', 'GND', 'GP2', 'GP3', 'GP4', 'GP5', 'GND', 'GP6', 'GP7', 'GP8', 'GP9', 'GND', 'GP10', 'GP11',
        'GP12', 'GP13', 'GND', 'GP14', 'GP15', 'GP16', 'GP17', 'GND', 'GP18', 'GP19', 'GP20', 'GP21', 'GND', 'GP22',
        'RUN', 'GP26', 'GP27', 'AGND', 'GP28', 'ADC_VREF', '3V3_OUT', '3V3_EN', 'GND', 'VSYS', 'VBUS']
s.frame(15, 127, 127, 227, 'U11 PICO 2 W (in J14, J15)')
mx, my = P(45, 166)
s.place('J14', mx, my)
s.place('J15', mx + 21 * U, my, 0, 'y')
for k in range(20):
    yy = my - 22.86 + k * U + 0.55
    s.text(mx + 2.4, yy, '%d %s' % (k + 1, PICO[k]), 1.0)
    s.text(mx + 21 * U - 2.4, yy, '%s %d' % (PICO[39 - k], 40 - k), 1.0, justify='right')
s.txt('J14', (0, -26.5), (0, 29.5))
s.txt('J15', (0, -26.5), (0, 29.5))
s.place('J20', 22, 214)
s.place('R29', 22 + 9 * U, 214, 90)
s.wire('J20.1', 'R29.1')
s.txt('J20', (-1, -3.3), (-1, 6.6))
s.text(18, 206.5, 'J20 OFF: 150 MHz. ON: 300 MHz.', 1.0)
s.place('TP3', 88, 214)
s.txt('TP3', (-1, -3.3), (2, 6.6))

# =================================================================================================
# Row C: laser enable and pulse gates
# =================================================================================================
s.frame(132, 127, 342, 227, 'LASER ENABLE (INTERLOCK J11) AND PULSE GATES (+5V logic)')
jx, jy = P(142, 168)
s.place('J11', jx, jy)
s.place('R2', jx + 8 * U, jy - 3 * U)
s.wire('R2.2', (None, jy - U), 'J11.1')
ux, uy = jx + 26 * U, jy + U
s.place('U10', ux, uy)
s.wire('J11.2', 'U10.1')
s.place('R8', jx + 6 * U, jy + 2 * U)
s.wire('R8.1', (None, jy))
s.place('R3', ux - 13 * U, uy + U, 90)
s.wire('R3.2', 'U10.2')
s.pwr('R3.1', d='l')
s.txt('J11', (-1, -6), (-1, 6.5))
s.text(jx - 7, jy + 13, 'J11 1-2 closed (normally-closed\nE-stop switch): lasers enabled.', 1.0)
ax = ux + 34 * U
bus = ux + 12.7 + 3 * U
s.place('U7', ax, uy - 9 * U)
s.place('U8', ax, uy + 9 * U)
s.wire('U10.4', (bus, uy))
s.label((bus, uy), 'LASER_EN', 'r')
s.wire('U7.1', (bus, None), (None, s.pp('U8.1')[1]), 'U8.1')
for g, r in (('U7', 'R17'), ('U8', 'R18')):
    p = s.pp(g + '.2')
    s.wire(g + '.2', (p[0] - 4 * U, None))
    s.place(r, p[0] - 2 * U, p[1] + U)
    s.label((p[0] - 4 * U, p[1]), s.nets[(g, '2')], 'l')
s.place('C4', ax + 11 * U, uy - 9 * U)
s.place('C5', ax + 11 * U, uy + 9 * U)
s.place('C42', ux - 4 * U, uy + 11 * U)
s.text(ux - 2 * U, uy + 13 * U, 'C42 is at U10.', 1.0)
tx, ty = P(142, 213)
s.place('R9', tx + 4 * U, ty + 2 * U)
s.wire('R9.1', (None, ty), (tx + 12 * U, ty))
s.label((tx + 12 * U, ty), 'PWM_Trig', 'r')
s.place('R77', tx + 30 * U, ty + 2 * U)
s.wire('R77.1', (None, ty), (tx + 38 * U, ty))
s.label((tx + 38 * U, ty), 'EXT_SYNC_GPIO', 'r')
cx, cy = P(541.02, 334)
s.frame(476, 304, 579, 368, 'J12 SELF-CALIBRATION (phase detector)')
s.place('U26', cx, cy)
s.place('C43', cx + 6 * U, cy - 6 * U)
p1, p2, p4 = s.pp('U26.1'), s.pp('U26.2'), s.pp('U26.4')
s.place('R78', p1[0] - 7 * U, p1[1], 90)
s.wire('R78.2', 'U26.1')
s.label('R78.1', 'Trigger6', 'l')
nx = p2[0] - 11 * U                                  # the CAL_SYNC node of the divider
rx = nx - 4.5 * U                                    # the EXT_SYNC_DRIVE_RAW node
s.place('R79', nx - 2 * U, p2[1], 90)
s.place('R82', p2[0] - 5 * U, p2[1], 90)
s.wire('R79.2', 'R82.1')
s.wire('R82.2', 'U26.2')
s.wire('R79.1', (rx, p2[1]))
s.label((rx, p2[1]), 'EXT_SYNC_DRIVE_RAW', 'd')
s.place('C44', nx - 2 * U, p2[1] + 3 * U, 90)
s.wire('C44.1', (None, p2[1]))
s.wire('C44.2', (nx, None), (None, p2[1]))
s.place('R80', nx, p2[1] + 6 * U)
s.wire((nx, p2[1] + 3 * U), 'R80.1')
s.place('C45', nx + 5 * U, p2[1] + 6 * U)
s.wire('C45.1', (None, p2[1] + 4 * U), (nx, None))
s.place('R81', p4[0] + 5 * U, p4[1], 90)
s.wire('U26.4', 'R81.1')
ax = p4[0] + 7 * U
s.wire('R81.2', (ax, p4[1]))
s.label((ax, p4[1]), 'CAL_ADC', 'u')
s.place('C46', ax, p4[1] + 3 * U)
s.wire('C46.1', (ax, p4[1]))
for r in ('R78', 'R79', 'R81', 'R82'):                       # texts to the left: clear of the net label
    s.txt(r, (-3.9, -2.0), (0.8, -2.0))
s.txt('C44', (-2.9, 3.3), (2.5, 3.3))
s.txt('C46', (-4.4, -1.1), (-5.0, 1.1))
s.text(480, 364, 'CAL_ADC: Pico GP26 (J15 pad 10).', 1.0)

# =================================================================================================
# Row C: output drivers and output stages
# =================================================================================================
s.frame(347, 127, 579, 227, 'OUTPUT DRIVERS (+12V) AND OUTPUT STAGES')
for u, ca, cb, yy in (('U13', 'C9', 'C10', 148), ('U19', 'C21', 'C22', 178)):
    x, y = P(383, yy)
    s.place(u, x, y)
    row = s.pp(u + '.6')[1]
    s.wire(u + '.6', (x + 26 * U, row))
    s.place(ca, x + 17 * U, row + 3.81, 180)
    s.place(cb, x + 21 * U, row + 3.81, 180)
    s.pwr((x + 26 * U, row), '+12V')


def stage(x, y, rser, rmatch, jmp, rterm, bnc, title):
    x, y = P(x, y)
    s.place(rser, x, y, 90)
    xa = x + 3 * U
    s.wire(rser + '.2', (xa, y))
    s.place(rmatch, xa + 3 * U, y, 90)
    s.wire((xa, y), rmatch + '.1')
    jx_ = xa + 8 * U
    s.place(jmp, jx_, y + 5 * U, 90)
    s.place(bnc, jx_ + 10 * U, y)
    s.wire(rmatch + '.2', bnc + '.1')
    s.wire(jmp + '.2', (jx_, y))
    s.wire(jmp + '.1', (None, y + 2 * U), (xa, None), (xa, y))
    s.place(rterm, jx_ + 4 * U, y + 3 * U)
    s.wire(jmp + '.3', (None, y + 2 * U), rterm + '.1')
    s.wire(rser + '.1', (x - 2 * U, y))
    s.label((x - 2 * U, y), s.nets[(rser, '1')], 'l')
    s.text(x + 16 * U, y - 2.6 * U, title, 1.5, True)
    s.txt(jmp, (-8.5, 4.5), (-8.5, 6.3))
    s.txt(rmatch, ('L', -6.0, -2.0), ('L', -1.2, -2.0))
    s.txt(bnc, ('L', 3.5, -1.2), ('L', 3.5, 1.2))


stage(486, 146, 'R6', 'R25', 'J18', 'R27', 'J7', 'LASER 1')
stage(486, 176, 'R7', 'R26', 'J19', 'R28', 'J8', 'LASER 2')
stage(486, 206, 'R30', 'R31', 'J21', 'R32', 'J12', 'EXT SYNC')
s.text(351, 215, 'Mode switches J18, J19, J21:\n1-2 = for a 50 ohm load\n2-3 = for a high-impedance load\nVerify actuator direction with a meter before use', 1.0)

# =================================================================================================
# Row D: USB-C PD input and VBUS gate
# =================================================================================================
s.frame(15, 232, 217, 300, 'USB-C PD INPUT (15 V) AND VBUS GATE')
jx, jy = P(33, 104 * U)
ry = jy - 3 * U
s.place('J17', jx, jy)
ux, uy = jx + 18 * U, jy + 4 * U
s.place('U14', ux, uy)
s.wire('J17.A5', 'U14.7')
s.wire('J17.B5', 'U14.6')
s.wire('U14.5', (ux - 5 * U, None), (None, uy + 2 * U), 'U14.4')
s.wire('U14.9', (ux + 8 * U, None))
s.place('R10', ux + 8 * U, uy + U)
s.wire('U14.2', (ux + 5 * U, None), (None, uy + 3 * U))
s.wire('U14.3', (ux + 5 * U, None))
s.pwr((ux + 5 * U, uy + 3 * U), 'GND')
s.wire('J17.SH', (None, jy + 8 * U), (jx, None), 'J17.A12')
s.pwr((jx, jy + 8 * U), 'GND')
s.flag((jx - 2 * U, jy + 8 * U))
qx = ux + 28 * U
s.wire('J17.A9', (qx - 5.08, ry))                     # the VBUS_PD rail
s.wire('U14.8', (None, ry))
s.wire('U14.1', (None, ry))
s.place('C11', ux + 5 * U, ry + 3.81)
s.wire((jx + 9 * U, ry), (None, ry - 2 * U))
s.label((jx + 9 * U, ry - 2 * U), 'VBUS_PD', 'u')
s.flag((jx + 12 * U, ry))
s.place('Q3', qx, ry + U, 270, 'x')
s.place('R71', qx - 10 * U, ry + 7 * U)
s.place('R72', qx - 10 * U, ry + 11 * U)
s.wire('R71.1', (None, ry))
s.wire('R71.2', 'R72.1')
s.place('R75', qx - 13 * U, ry + 7 * U, 180)
s.wire('R75.1', (None, ry + 9 * U), (qx - 10 * U, ry + 9 * U))
s.place('R76', qx - 16 * U, ry + 7 * U)
s.place('C39', qx - 8 * U, ry + 2.5 * U)
s.wire('C39.1', (None, ry))
s.place('R73', qx - 4 * U, ry + 3 * U)
s.wire('R73.1', (None, ry))
gy = ry + 5 * U
s.wire('C39.2', (None, gy), (qx, gy))
s.wire('R73.2', (None, gy))
s.wire('Q3.1', (qx, gy))
s.place('R74', qx, ry + 7 * U)
s.wire((qx, gy), 'R74.1')
s.place('U25', qx, ry + 9 * U, 90)
s.wire('U25.2', (qx - 10 * U, ry + 9 * U))
s.wire('Q3.3', (qx + 5 * U, ry))
s.label((qx + 5 * U, ry), 'VBUS_SW', 'r')
s.flag((qx + 4 * U, ry))
s.txt('Q3', (-3.5, -5.2), ('L', 0, -5.2))
s.txt('J17', ('L', -10.2, -14.5), ('L', -10.2, 22.5))
s.txt('U25', (5, -1.1), (5.5, 1.1))
s.text(qx + 3 * U, ry + 5 * U, 'Q3: on at VBUS_PD = 13.3 V,\noff at 12.9 V.', 1.0)

# =================================================================================================
# Row D: +5 V
# =================================================================================================
s.frame(222, 232, 347, 300, '+5V: BUCK AND IDEAL DIODE')
x, y = P(258, 266)
s.place('U15', x, y)
s.wire('U15.3', (x - 13 * U, None))
s.label((x - 13 * U, y - U), 'VBUS_PD', 'l')
s.wire('U15.2', (x - 5 * U, None), (None, y - U))
s.place('C12', x - 10 * U, y - U + 3.81)
s.place('C13', x + 7 * U, y, 90)
s.wire('U15.6', 'C13.1')
s.place('L1', x + 10 * U, y - U, 90)
s.wire('U15.5', 'L1.1')
s.wire('C13.2', (None, y - U))
ox = x + 27 * U
s.place('U16', ox, y)
s.wire('L1.2', 'U16.1')
s.wire('U15.1', (x + 5 * U, None), (None, y + 4 * U), (x + 13 * U, None), (None, y - U))
s.place('C14', x + 15 * U, y - U + 3.81)
s.place('C15', x + 19 * U, y - U + 3.81)
s.wire((x + 23 * U, y - U), (None, y - 3 * U))
s.label((x + 23 * U, y - 3 * U), '+5V_PD', 'u')
s.wire('U16.6', (ox + 6 * U, None))
s.wire('U16.3', (ox - 4 * U, None), (None, y + 5 * U), (ox + 4 * U, None), (None, y - U))
s.pwr((ox + 6 * U, y - U), '+5V')
s.place('C40', x + 15 * U, y + 9 * U)
s.place('C41', x + 19 * U, y + 9 * U)
s.text(x + 22 * U, y + 9 * U, 'C40 and C41 are at the pins of U16.', 1.0)
s.flag((x + 21 * U, y - U))
s.txt('C13', (-2, 3.6), (3.2, 3.6))
s.txt('L1', (-2.5, -2.6), (3, -2.6))
s.text(224, 298, 'U16 passes +5V_PD to +5V (Pico VSYS) and blocks reverse current.', 1.0)

# =================================================================================================
# Row D: +12 V laser rail and power-good window
# =================================================================================================
s.frame(352, 232, 579, 300, '+12V LASER RAIL (11.8 V) AND POWER-GOOD WINDOW')
x, y = P(400, 266)
s.place('U17', x, y)
bx = x - 6 * U
s.wire('U17.1', (bx - 6 * U, None))
s.label((bx - 6 * U, y - 3 * U), 'VBUS_SW', 'l')
s.wire('U17.2', (bx, None), (None, y - 3 * U))
s.wire('U17.3', (bx, None), (None, y - 2 * U))
s.place('C16', bx - 3 * U, y - 3 * U + 3.81)
s.wire('U17.5', (x - 12 * U, None))
s.place('R20', x - 12 * U, y + 3 * U)
s.place('C18', x - 9 * U, y + 2 * U + 3.81)
s.wire('U17.8', (x - 5.5 * U, None), (None, y + 4 * U))
s.place('C19', x - 5.5 * U, y + 4 * U + 3.81)
s.wire('U17.9', (None, y + 6 * U), (x + U, None), 'U17.13')
s.pwr((x, y + 6 * U), 'GND')
ox = x + 6 * U
s.wire('U17.11', (x + 16 * U, None))
s.wire('U17.12', (ox, None), (None, y - 3 * U))
s.place('R12', x + 9 * U, y - 2 * U)
s.place('R13', x + 9 * U, y + U)
s.wire('R12.2', 'R13.1')
s.wire('U17.10', (x + 9 * U, y))
s.place('C17', x + 13 * U, y - 3 * U + 3.81)
s.pwr((x + 16 * U, y - 3 * U), '+12V')
s.txt('U17', None, ('L', 5.5, 12.6))
wx, wy = x + 38 * U, y + U
s.place('U18', wx, wy)
dx = wx - 8 * U
s.place('R21', dx, wy - 2 * U)
s.place('R22', dx, wy)
s.place('R23', dx, wy + 2 * U)
s.wire('R22.1', 'U18.3')
s.wire('R22.2', 'U18.4')
s.wire('U18.1', (wx + 5 * U, None), (None, wy + U), 'U18.6')
s.wire((wx + 5 * U, wy - U), (wx + 12 * U, None))
s.place('R16', wx + 8 * U, wy - 2 * U)
s.label((wx + 12 * U, wy - U), 'LASER_PWR_OK', 'r')
s.place('C20', wx + 12 * U, wy + 5 * U)
for r in ('R21', 'R22', 'R23'):
    s.txt(r, (-3.3, -1.1), (-3.9, 1.1))
s.text(354, 298, 'LASER_PWR_OK is high while +12V is in 10.6-13.3 V. It enables the drivers U13 and U19.', 1.0)


# =================================================================================================
# Row E: output activity LEDs
# =================================================================================================
def activity(x, y, u, crc, rrc, rled, d, rs, cs, rd, cd, cdec, title):
    x, y = P(x, y)
    s.place(u, x, y, unit=1)
    s.place(crc, x - 10 * U, y - 3.5 * U)
    s.wire(u + '.7', (x - 7 * U, None), (None, y - 5 * U), crc + '.1')
    s.wire(u + '.6', (x - 10 * U, None), crc + '.2')
    s.place(rrc, x - 7 * U, y - 6 * U)
    s.wire(u + '.2', (x - 16 * U, y + 2 * U))
    s.place(rd, x - 11 * U, y + 3 * U)
    s.place(cd, x - 15 * U, y + 2 * U + 3.81)
    s.place(rs, x - 19 * U, y + 2 * U, 90)
    s.wire(rs + '.2', (x - 16 * U, y + 2 * U))
    s.wire(rs + '.1', (x - 22 * U, y + 2 * U))
    s.place(cs, x - 19 * U, y - U, 90)
    s.wire(cs + '.1', (x - 22 * U, None), (None, y + 2 * U))
    s.wire(cs + '.2', (x - 17 * U, None), (None, y + 2 * U))
    s.wire((x - 22 * U, y - U), (None, y - 2 * U))
    s.label((x - 22 * U, y - 2 * U), s.nets[(rs, '1')], 'u')
    s.place(rled, x + 8 * U, y - 2 * U, 90)
    s.wire(u + '.5', rled + '.1')
    s.place(d, x + 11.5 * U, y - 2 * U, 180)
    s.wire(rled + '.2', d + '.2')
    s.pwr(u + '.3', d='d')
    s.place(u, x + 10 * U, y + 8 * U, unit=2)
    s.place(cdec, x + 14 * U, y + 8 * U)
    s.txt(crc, (-4.6, -1.1), (-5, 1.1))
    s.txt(cs, (-2, -3.4), (2.6, -3.4))
    s.text(x - 21 * U, y + 14 * U, title, 1.5, True)


s.frame(15, 305, 330, 405, 'OUTPUT ACTIVITY LEDS (one 15 ms flash for each output pulse)')
activity(86, 348, 'U21', 'C25', 'R41', 'R42', 'D4', 'R39', 'C31', 'R40', 'C32', 'C26', 'LASER 1')
activity(190, 348, 'U22', 'C27', 'R45', 'R46', 'D5', 'R43', 'C33', 'R44', 'C34', 'C28', 'LASER 2')
activity(294, 348, 'U23', 'C29', 'R49', 'R50', 'D6', 'R47', 'C35', 'R48', 'C36', 'C30', 'EXT SYNC')

# =================================================================================================
# Row E: fan supply
# =================================================================================================
s.frame(335, 305, 470, 352, 'FAN SUPPLY (12 V, 0.2 A maximum)')
x, y = P(390, 335)
s.place('U24', x, y)
s.wire('U24.1', (x - 11 * U, None))
s.label((x - 11 * U, y), 'VBUS_SW', 'l')
s.place('C37', x - 8 * U, y + 3.81)
s.place('D7', x, y - 4 * U)
s.wire('D7.1', (x - 5 * U, None), (None, y))
s.wire('D7.2', (x + 5 * U, None), (None, y))
s.place('J23', x + 22 * U, y, 0, 'y')
s.wire('U24.3', 'J23.1')
s.place('C38', x + 8 * U, y + 3.81)
s.wire((x + 13 * U, y), (None, y - 2 * U))
s.label((x + 13 * U, y - 2 * U), '+12V_FAN', 'u')
s.pwr('J23.2', d='d', length=2.54)
s.txt('J23', (1, -3.3), (1, 6.6))
s.txt('U24', None, ('L', 2, 6.5))

# =================================================================================================
# Row E: status LEDs
# =================================================================================================
s.frame(335, 357, 470, 405, 'STATUS LEDS')
x1, y0 = P(372, 366)
s.place('R36', x1, y0)
s.place('D2', x1, y0 + 2.5 * U, 90)
s.place('Q1', x1 - U, y0 + 11.5 * U)
s.wire('D2.1', 'Q1.3')
x2 = x1 + 14 * U
s.place('R37', x2, y0)
s.wire('R37.1', (None, y0 - 2 * U), (x2 - 2 * U, None))
s.label((x2 - 2 * U, y0 - 2 * U), 'LASER_EN', 'l')
s.place('D3', x2, y0 + 2.5 * U, 90)
s.place('Q2', x2 + U, y0 + 6 * U, 0, 'y')
s.wire('Q2.2', (None, y0 + 9 * U), (x1, None))
s.wire('Q2.1', (x2 + 5 * U, None))
s.place('R38', x2 + 4 * U, y0 + 7 * U)
s.label((x2 + 5 * U, y0 + 6 * U), 'ARMED_LED', 'r')
s.text(x1 - 30, y0 + 7, 'D2 green: 12 V good', 1.0)
s.txt('Q2', (-6.5, 0), (-7, 4.2))
s.text(x2 + 10, y0 + 1, 'D3 red: ARMED', 1.0)

errs = s.finalize()
for e in errs:
    print('ERROR', e)
s.write(DST)
import re
_t = open(DST).read()
_t = re.sub(r'(\(title_block.*?\(date ")[^"]+(")', r'\g<1>2026-12-04\2', _t, count=1, flags=re.S)
_t = re.sub(r'(\(title_block.*?\(rev ")[^"]+(")', r'\g<1>3\2', _t, count=1, flags=re.S)
open(DST, 'w').write(_t)
print('pins without wire: labels %d, power %d, nc %d' % (len(s.labels), len(s.pwrs), len(s.ncs)))
sys.exit(1 if errs else 0)
