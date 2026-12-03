# PiEBV design: the re-routed board (branch `pcb-reroute`)

This page gives the facts of the board on the branch `pcb-reroute`. On this branch all copper was
removed and the board was routed again. The schematic was drawn again and a VBUS gate was added.
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Where this page and another page disagree, this page is correct for this branch.** The
track lengths, via positions, island shapes and layer images in [LAYOUT.md](LAYOUT.md),
[POWER.md](POWER.md), [SIGNALS.md](SIGNALS.md) and [Hardware.md](../../Hardware.md) are those of
the board before the re-route. The circuit analysis on those pages stays applicable, with the
exception of the VBUS gate below.

---

## Status

| Check | Result |
|---|---|
| DRC, unconnected items | 0 |
| DRC, schematic parity | 0 differences |
| DRC, rule violations | 0 (the only messages are 163 `lib_footprint_issues` warnings: the footprint libraries are not installed on the build machine) |
| Camera length check (`tools/reroute/lencheck.py`) | spread 0.0000 mm in each group |

The board is not built. No signal-integrity simulation was done.

## What changed

1. **Schematic.** One A2 sheet, drawn again in framed blocks. The netlist is the same as before,
   except for the VBUS gate (7 pins moved from `VBUS_PD` to `VBUS_SW`, and 7 new parts).
2. **VBUS gate.** See [VBUS gate](#vbus-gate-q3-u25).
3. **Placement.** Camera headers J1–J6 at 15 mm pitch from x = 143. The power input group (J17,
   U14, buck, fan supply, VBUS gate) at the bottom right. The camera buffers U1–U6 and C1–C3 moved
   so that the camera lines leave the buffers without crossings.
4. **Routing.** All tracks are new. See the sections below.

## VBUS gate (Q3, U25)

The rail `VBUS_PD` comes from J17 and is 5 V until the PD contract is made. The new rail `VBUS_SW`
is off until `VBUS_PD` is above the threshold.

| Part | Value | Function |
|---|---|---|
| Q3 | AO3401A (P-channel) | source on `VBUS_PD`, drain on `VBUS_SW` |
| U25 | TL431 | comparator: its cathode pulls the gate of Q3 down through R74 |
| R71, R72 | 100 kΩ, 24 kΩ | divider from `VBUS_PD` to the reference pin of U25 |
| R73 | 6.8 kΩ | gate to source of Q3 (keeps Q3 off) |
| R74 | 6.8 kΩ | cathode of U25 to the gate of Q3 |
| C39 | 1 µF | gate to source of Q3 (slow turn-on, time constant approximately 3.4 ms) |

- **Threshold:** 2.495 V × (1 + 100/24) = 12.9 V, plus the reference pin current through R71
  (2 µA typical × 100 kΩ = 0.2 V): approximately 13.1 V. A 15 V contract switches the rail on. A
  12 V contract and 5 V do not.
- **On `VBUS_SW`:** U17 (the +12 V regulator) with C16, and U24 (the fan supply) with C37 and D7.
- **On `VBUS_PD` (not gated):** U14 (CH224A), C11, the buck U15 with C12, and the gate parts. The
  buck stays on `VBUS_PD` because it makes +5V_PD from 5 V before the contract.
- **Cathode current of U25:** approximately 1 mA when Q3 is on at 15 V ((15 V − 2 V) / 13.6 kΩ).
  This is the TL431 data sheet minimum for regulation. The first values (R73 = R74 = 100 kΩ,
  C39 = 0.1 µF) gave only 65 µA and were changed. The gate-source voltage of Q3 is approximately
  −6.5 V. R73 and R74 dissipate approximately 15 mW together.
- **To check on the first board:** measure the threshold and the gate voltage of Q3.

## Layers

| Layer | Contents |
|---|---|
| F.Cu | tracks (1869 mm), GND fill |
| In1.Cu | GND plane, no tracks |
| In2.Cu | power islands in a GND fill, no tracks |
| B.Cu | tracks (1182 mm), GND fill |

213 vias, all 0.6 mm pad with 0.3 mm hole. Track widths: 0.2 mm (camera lines and fine-pitch
escapes), 0.25 mm (other signals), 0.3 mm (laser lines, plane taps), 0.5 mm (power tracks).

![F.Cu](../img/reroute_F_Cu.png)
![B.Cu](../img/reroute_B_Cu.png)

## Camera lines

Each line goes from a buffer output pad to the pad 1 of its series resistor (R52–R69). Each
resistor then has a short track to the header pin. Lengths are centre-line lengths from the board
file; a via has no length in this count.

| Group | Length, each of 6 lines | Spread | Vias in each line | Resistor to header |
|---|---|---|---|---|
| Trigger1–6 | 58.616 mm | 0.0000 mm | 0 | 6.999 mm |
| TDRSTN1–6 | 60.602 mm | 0.0000 mm | 2 | 5.086 mm |
| Sync1–6 | 102.321 mm | 0.0000 mm | 2 | 4.854 mm |

- **Corners.** All corners are 45°. There are no 90° corners in the camera lines.
- **Trigger** is on F.Cu only, above the In1 GND plane, with no vias.
- **Sync and TDRSTN** have one via at the buffer and one via at the resistor. The part between is
  on B.Cu.
- **No track between vias.** No camera line goes between two vias of other nets (checked: a via
  on each side nearer than 1.0 mm). The one exception by design is the Sync via row at the buffer:
  six vias in one row (pitch 0.85 mm), where each line ends at its own via and leaves the row at a
  right angle.
- **Reference plane.** All B.Cu camera copper is above the +VCAM island on In2.Cu. The only
  openings below these tracks are the clearance holes of vias and header pins.
- **Length adjustment** is by serpentines with 45° corners. The gap between two parts of one line
  is 0.3 mm or more.

## Laser lines

- `_PULSE_OUT_CH1` and `_PULSE_OUT_CH2`: F.Cu, 0.3 mm, no vias, 45° corners. From the Pico socket
  pin to the R25/R26 pad, the copper length is 83.832 mm for each channel.
- `LASER_EN`: 47.4 mm, 4 vias (35.0 mm on B.Cu).
- `PWM_Trig`: F.Cu, no vias.

## Power islands (In2.Cu)

![In2.Cu](../img/reroute_In2_Cu.png)

| Island | Copper area | Plane vias from SMD pads |
|---|---|---|
| +5V | 4168 mm² | 14 |
| +VCAM (cameras) | 3758 mm² | 15 for the two +VCAM islands |
| +VCAM (mux U20) | 214 mm² | |
| +3V3 | 1169 mm² | 18 |
| +12V | 620 mm² | 15 |
| VBUS_SW | 459 mm² | 8 |
| GND (the remaining area) | 4115 mm² | 82 GND vias go to In1 and to the GND fills |

- Each SMD pad of a plane net has its own via through a short 0.3 mm track. Through-hole pins
  connect directly.
- **The two +VCAM islands** are joined by one 0.5 mm F.Cu track, 24.4 mm long, between a via at
  (230.4, 86.5) and a via at (206.0, 86.5). This lets the +5V island go between them from U16 to
  the Pico. The parts on the camera island are U1–U6 with C1–C3.
- **J17.** The two VBUS pads are joined on B.Cu (two 0.5 mm tracks, two vias at each pad). The
  CC1 and CC2 tracks leave the pads between them on F.Cu.
- +1V8 has no island. It is a 0.3 mm track.
- `PWM_1MHz` (54.5 mm on B.Cu) and `PIXRST_GATE` (23.6 mm on B.Cu) were routed by the grid router
  with no reference-plane rule. They can cross island gaps.

## How the board was made

The scripts are in `tools/reroute/`. Each takes the board file as its argument. Run them in this
sequence on the board of commit `32b87e4` (placement done, no copper):

| Step | Script | Result |
|---|---|---|
| 1 | `route_cam.py` | buffer placement, camera lines with equal lengths |
| 2 | `route_laser.py` | laser lines |
| 3 | `route_power.py` | zones, islands, plane vias, wide power tracks |
| 4 | `route_rest.py --fill` | the 47 other nets, zone fill |
| check | `lencheck.py` | camera lengths and via counts |

`maze.py` is the grid router of steps 3 and 4 (0.1 mm grid, 45° corners, 0.2 mm clearance).
`sch_layout.py` made the schematic and `sync_pcb.py` moved the netlist to the board.
