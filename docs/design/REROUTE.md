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

The board is not built. The signal simulation was run on this routing; see [Simulation](#simulation).

## What changed

1. **Schematic.** One A2 sheet, drawn again in framed blocks. The netlist is the same as before,
   except for the VBUS gate (7 pins moved from `VBUS_PD` to `VBUS_SW`, and 7 new parts).
2. **VBUS gate.** See [VBUS gate](#vbus-gate-q3-u25).
3. **Placement.** Camera headers J1–J6 at 15 mm pitch from x = 143. The power input group (J17,
   U14, buck, fan supply, VBUS gate) at the bottom right. The camera buffers U1–U6 and C1–C3 moved
   so that the camera lines leave the buffers without crossings. U16 moved to the +5V island (see
   [Power islands](#power-islands-in2cu)).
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
| C39 | 1 µF 50 V X7R, 0805 (LCSC C28323, the same part as C37) | gate to source of Q3 (slow turn-on, time constant approximately 3.4 ms) |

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
- **Balance stub on CH2.** The branch from the CH2 lane to the pull-down R18 is 22.34 mm long (a U
  shape below the lane). Its capacitance balances the R19 / R17 / J10 branch on CH1. Without it
  the simulation gave a CH1-minus-CH2 skew of 85 ps at U7/U8; with it the skew is −24 to −5 ps at
  U7/U8 and 3 to 15 ps at J7/J8 (see [Simulation](#simulation)). The old board had the same type
  of stub (22.78 mm).
- `LASER_EN`: 47.4 mm, 4 vias (35.0 mm on B.Cu).
- `PWM_Trig`: F.Cu, no vias.

## Power islands (In2.Cu)

![Power islands](../img/reroute_islands.png)

The map is made by `tools/reroute/island_map.py`. The copper of the layer:

![In2.Cu](../img/reroute_In2_Cu.png)

| Island | Copper area | Plane vias from SMD pads |
|---|---|---|
| +VCAM | 4076 mm² | 15 |
| +5V | 3776 mm² | 14 |
| +3V3 | 1169 mm² | 18 |
| +12V | 620 mm² | 15 |
| VBUS_SW | 459 mm² | 8 |
| GND (the remaining area) | 4410 mm² | 82 GND vias go to In1 and to the GND fills |

- Each SMD pad of a plane net has its own via through a short 0.3 mm track. Through-hole pins
  connect directly.
- **Each rail is one island. No island has a link on another layer.** +VCAM goes from the mux U20
  down a 4 mm strip (x 228.4–232.4), then west (y 100.7–104.7) into the area below the camera
  buffers and the camera headers.
- **U16 is on the +5V side of the +VCAM strip**, at (224.5, 93.0). It was at (245.3, 110.2), where
  the +VCAM strip was between U16 and the +5V island. The surface track `+5V_PD` (buck output to
  U16) is 1.0 mm wide from the inductor L1 through C14 and C15 to U16 (33.9 mm). At the U16 pin
  the width decreases in steps: 0.7 mm for 0.9 mm, then 0.4 mm for the last 1.0 mm (the pin pad
  is 0.36 mm wide). The calculated resistance from L1 to U16 is approximately 18 mΩ (35 µm
  copper, 0.49 mΩ per square). Only the branch to the sense pin U15.1 is 0.5 mm; it has no load
  current. No signal track runs beside `+5V_PD` for 3 mm or more with a gap less than 0.5 mm.
- **J17.** The two VBUS pads are joined on B.Cu (two 0.5 mm tracks, two vias at each pad). The
  CC1 and CC2 tracks leave the pads between them on F.Cu.
- +1V8 has no island. It is a 0.3 mm track.
- `PWM_1MHz` (54.5 mm on B.Cu) and `PIXRST_GATE` (23.6 mm on B.Cu) were routed by the grid router
  with no reference-plane rule. They can cross island gaps.

## Simulation

`tools/signal_sim` was run on the routed geometry of this board (169 + 150 ngspice runs). The
full tables are in `tools/signal_sim/results.md` and `results_rev2.md`. The model has no coupling
between nets and no losses; many device values are estimates (see its README).

| Result | Old board | This board |
|---|---|---|
| CH1 − CH2 skew at U7/U8, 4 mA GPIO, J10 on 2-3, R19 = 100 Ω (range over corners) | 0.000 to 0.023 ns | −0.024 to −0.005 ns |
| CH1 − CH2 skew at J7/J8, same conditions | 0.013 to 0.022 ns | 0.003 to 0.015 ns |
| Camera trigger arrival, spread over J1–J6 (IDS, 2 m cable, fast corner) | 30 ps | 10 ps or less |
| Sync arrival, spread over J1–J6 | 70 ps | 10 ps or less |
| IDS input peak, 1.8 V, on-board 47 Ω, 2 m (Sync / Trigger / TDRSTN) | 2.16 / 2.17 / 2.16 V | 2.22 / 2.15 / 2.16 V |
| EVK4 input peak, 3.3 V, on-board 47 Ω (Sync / Trigger) | 3.82 / 3.77 V | 3.94 / 3.88 V |
| EVK4 lowest level after a falling edge (Sync / Trigger) | −0.92 / −0.88 V | −1.04 / −0.98 V |
| J12 delay from GP11, 50 Ω, typical, rising | 21.53 ns | 21.47 ns |

- **Overshoot is a little higher** at the camera (0.06 V at 1.8 V, 0.12 V at 3.3 V). The camera
  lines are 0.2 mm wide now (65.7 Ω; they were 0.3 mm, 54.5 Ω). The EVK4 peak stays below its
  5.5 V limit.
- **Reference planes** (`tools/reroute/plane_check.py`, results in `tools/reroute/plane.json`): no
  camera line, pulse lane, `PWM_Trig`, `PWM_TRIG_TAP` or `PWM_1MHz` track crosses an island gap.
  `PIXRST_GATE` crosses one gap (+5V island to the GND fill of In2 at (190.9, 46.6)): 0.4 ps and
  8 mV with the B.Cu GND fill beside the track, 2.8 ps and 22 mV as the bound with no fill. The
  other B.Cu tracks that change island carry static signals (`LASER_EN_JMP`, `VCAM_SEL`,
  `ARMED_LED`, `CH2_SENSE`).
- **Parallel runs** (`tools/reroute/parallel_check.py`, edge gap below 0.5 mm, 3 mm or longer,
  different signals): `CLK_SEL` with `PWM_1MHz` 8.7 mm at 0.39 mm (B.Cu; `CLK_SEL` is static),
  `CH2_GATED` with `LASER_PWR_OK` 4.5 mm at 0.47 mm, `PWM_Trig` with `_PULSE_OUT_CH2` 4.1 mm at
  0.33 mm (at the Pico socket), `CH1_J10` with `_PULSE_OUT_CH1` 4.0 mm at 0.42 mm (the same
  signal behind R19), `CH1_DRIVE` with `SYNC_SENSE` 3.0 mm at 0.43 mm. No Sync, Trigger or
  TDRSTN line runs beside a line of a different group. Inside one group the six lines carry the
  same signal (239 mm of parallel runs, smallest gap 0.22 mm); the outer and inner lines of a
  group then have a small difference in delay, which the model does not calculate.

## How the board was made

The scripts are in `tools/reroute/`. Each takes the board file as its argument. Run them in this
sequence on the board of commit `32b87e4` (placement done, no copper):

| Step | Script | Result |
|---|---|---|
| 1 | `route_cam.py` | buffer placement, camera lines with equal lengths |
| 2 | `route_laser.py`, `set_values.py` | laser lines with the CH2 balance stub; the changed part values |
| 3 | `route_power.py` | zones, islands, plane vias, wide power tracks |
| 4 | `route_rest.py --fill` | the 47 other nets, zone fill |
| check | `lencheck.py` | camera lengths and via counts |
| check | `plane_check.py`, `parallel_check.py` | reference planes, parallel runs |
| image | `island_map.py` | map of the In2.Cu islands |

`maze.py` is the grid router of steps 3 and 4 (0.1 mm grid, 45° corners, 0.2 mm clearance).
`sch_layout.py` made the schematic and `sync_pcb.py` moved the netlist to the board.
