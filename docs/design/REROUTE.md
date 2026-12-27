# PiEBV design: copper of the Rev 4 board

This page describes the routed copper of the present board: the VBUS gate, the timing lines, the vias, the power
islands, the simulation of the routing and the fabrication check. The positions and the stackup are in
[LAYOUT.md](LAYOUT.md). What changed from Rev 2 to Rev 3 is in [HISTORY.md](HISTORY.md#rev-3-changes).
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Status:** Rev 4 (2026-12-27; the Rev 3 routing history is retained below). The pulse outputs are not measured on a Rev 4 board yet.

**Contents:** [Check results](#check-results) · [VBUS gate (Q3, U25)](#vbus-gate-q3-u25) ·
[Layers and vias](#layers-and-vias) · [Camera lines](#camera-lines) ·
[Laser lines and other timing lines](#laser-lines-and-other-timing-lines) ·
[Trigger and External Sync Out lines](#trigger-and-external-sync-out-lines) ·
[J12 phase detector: parts and copper](#j12-phase-detector-parts-and-copper) ·
[Power islands (In2.Cu)](#power-islands-in2cu) · [Simulation](#simulation) ·
[Fabrication check](#fabrication-check) · [Known limits](#known-limits) ·
[How the board was made](#how-the-board-was-made)

---

## Check results

| Check | Result |
|---|---|
| DRC, unconnected items | 0 |
| DRC, schematic parity | 0 differences |
| DRC, rule violations | 0, and 0 warnings (checked against the KiCad 10 footprint libraries) |
| ERC | 0 errors, 0 warnings |
| Camera length check (`tools/reroute/lencheck.py`) | spread 0.0000 mm in each group |

The files in `fab/` (Gerbers, drill files, BOM, JLC BOM, placement) are those of this board. They are made with
`tools/reroute/fab.sh` and `tools/jlc_cpl`; `tools/fab_check/check_rev4_placement.py` validates the released CPL.
See [Fabrication check](#fabrication-check).

## VBUS gate (Q3, U25)

The rail `VBUS_PD` comes from J17 and is 5 V until the PD contract is made. The rail `VBUS_SW`
is off until `VBUS_PD` is above the threshold. A 15 V contract is necessary.

| Part | Value | Function |
|---|---|---|
| Q3 | AO3401A (P-channel) | source on `VBUS_PD`, drain on `VBUS_SW` |
| U25 | TL431B (0.5 % grade) | comparator: its cathode pulls the gate of Q3 down through R74 |
| R71, R72 | 10 kΩ, 2.32 kΩ (0.1 %) | divider from `VBUS_PD` to the reference pin of U25 |
| R75 | 330 kΩ | from `VBUS_SW` to the reference pin: hysteresis |
| R76 | 100 kΩ | from `VBUS_SW` to GND: pulls the rail down while Q3 is off |
| R73 | 6.8 kΩ | gate to source of Q3 (keeps Q3 off) |
| R74 | 6.8 kΩ | cathode of U25 to the gate of Q3 |
| C39 | 1 µF 50 V X7R, 0805 (LCSC C28323, the same part as C37) | gate to source of Q3 (slow turn-on, time constant approximately 3.4 ms) |

- **Thresholds (calculated, nominal values).** While Q3 is off, R75 and R76 in series (430 kΩ)
  are in parallel with R72: Q3 goes on at 2.495 V × (1 + 10 / 2.3075) = 13.31 V. The input
  resistance of U17 and U24 is in parallel with R76, thus the value is between 13.31 V and
  13.33 V. While Q3 is on, R75 is in parallel with R71: Q3 goes off at
  2.495 V × (1 + 9.706 / 2.32) = 12.93 V. The hysteresis is approximately 0.4 V. The reference pin
  current adds 0.02 V typical and 0.04 V maximum (2 µA and 4 µA through R71).
- **`VBUS_SW` while Q3 is off.** R76 holds `VBUS_SW` below approximately 0.6 V. The value is not
  0 V because R75 supplies current from the reference pin (2.5 V × 100 / 430 = 0.58 V at the
  threshold, 0.2 V at `VBUS_PD` = 5 V). Without R76, the voltage was not defined. R76 takes
  0.15 mA at 15 V.
- **Tolerance (calculated worst case).** The inputs are: reference 2.483 V to 2.507 V at 25 °C,
  the reference deviation across the temperature range (16 mV maximum for the C grade, 34 mV for
  the I and Q grades), 0.1 % for R71 and R72, 1 % for R75 and R76, and 4 µA maximum reference pin current. All values are from
  the TI data sheet SLVS543S.

  | | Lowest | Highest |
  |---|---|---|
  | On threshold at 25 °C | 13.22 V | 13.45 V |
  | On threshold with the temperature deviation, C grade | 13.14 V | 13.54 V |
  | On threshold with the temperature deviation, I and Q grades | 13.04 V | 13.63 V |

- **Margin on the high side.** USB PD Revision 3.0, Table 7-19, gives 14.25 V to 15.75 V for a
  15 V source (`vSrcNew`, ±5 %) and an additional ±0.5 V for load changes (`vSrcValid`). The USB
  Type-C specification Release 2.0, section 4.4.1, permits a cable voltage drop of 0.5 V on VBUS
  and 0.25 V on GND at the maximum cable current. For a source at 14.25 V and a cable at its
  limit with a board current of 1 A (drop 0.25 V), the board gets 14.0 V. The margin to the
  highest on threshold is then approximately 0.4 V (I grade, the part in the BOM) to 0.5 V
  (C grade). With 1 % resistors for R71 and R72 the highest on threshold was 13.83 V and the
  margin was approximately 0.2 V. A load step (`vSrcValid`) can take the voltage below the on threshold for a short
  time. After Q3 is on, only the off threshold (12.93 V nominal) is important.
- **Margin on the low side.** A 12 V source at +5 % (12.6 V) is below the lowest on threshold
  (13.04 V). With the additional +0.5 V of `vSrcValid` (13.1 V), a 12 V source can be 0.06 V
  above the lowest on threshold for the time of a load step. A 15 V contract is necessary for this board
  (R10 = 56 kΩ at U14 requests 15 V), thus a 12 V contract is not an expected condition.
- **With a 5 V, 9 V or 12 V charger** Q3 stays off: the +12V rail (and thus the laser outputs and J12) and the
  fan have no supply. The first values of the gate are in [HISTORY.md](HISTORY.md#the-first-values-of-the-vbus-gate).
- **On `VBUS_SW`:** U17 (the +12 V regulator) with C16, U24 (the fan supply) with C37 and D7, R75, R76.
- **On `VBUS_PD` (not gated):** U14 (CH224A), C11, the buck U15 with C12, and the gate parts. The
  buck stays on `VBUS_PD` because it makes +5V_PD from 5 V before the contract.
- **Cathode current of U25:** approximately 1 mA when Q3 is on at 15 V ((15 V − 2 V) / 13.6 kΩ).
  The gate-source voltage of Q3 is approximately −6.5 V (limit ±12 V). The divider R71, R72 takes
  1.2 mA at 15 V.
- **To check on the first board:** measure the two thresholds and the gate voltage of Q3.
- The gate parts are in the two BOM files: Q3 = AO3401A (LCSC C15127), U25 = TI TL431BIDBZR
  (C41283, the I grade), R71 = C110775 (0.1 %), R72 = C5382609 (0.1 %), R73 and R74 = C17772, R75 = C17629.

## Layers and vias

| Layer | Contents |
|---|---|
| F.Cu | tracks (2112 mm), GND fill |
| In1.Cu | GND plane, no tracks |
| In2.Cu | power islands in a GND fill, no tracks |
| B.Cu | tracks (1209 mm), GND fill |

249 vias, all 0.6 mm pad with 0.3 mm hole; 117 of them are GND vias. All vias are tented. Track
widths: 0.2 mm (fine-pitch escapes), 0.25 mm (signals), 0.3 mm (camera lines, laser lines, plane
taps), 0.5 mm to 1.0 mm (power tracks). The two images are from the routing of 2026-12-03; the images of the
present layers are in [LAYOUT.md](LAYOUT.md#board-images).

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
| Sync1–6 | 102.486 mm | 0.0000 mm | 2 | 4.854 mm |

- **Width.** 0.3 mm (54.5 Ω, the same as on the board before the re-route). The exception is the
  first 8.1 mm of each Sync line, below the body of U2, which is 0.2 mm (65.7 Ω): six 0.3 mm lines
  do not go between the pad rows of U2.
- **Corners.** All corners are 45°. There are no 90° corners in the camera lines.
- **Trigger** is on F.Cu only, above the In1 GND plane, with no vias.
- **Sync and TDRSTN** have one via at the buffer and one via at the resistor. The part between is
  on B.Cu.
- **Reference plane.** In2.Cu is GND below all B.Cu camera copper, so the reference is GND on
  F.Cu (In1) and on B.Cu (In2). The plane check finds no island below a camera line.
- **Return path at the vias.** A GND via or a GND header pin is 1.0 mm to 1.1 mm from 20 of the 24
  camera vias. The four middle vias of the Sync row at U2 are 2.1 mm to 3.2 mm from a GND via,
  because the tracks of the other Sync lines are between. No added GND via is nearer than 1.0 mm
  to a camera track.
- **Sync via row at U2.** Six vias in one row at 1.25 mm pitch. The plane copper stays closed
  between the clearance holes (1.0 mm), so the row does not make a slot in In1 or In2. Each line
  ends at its own via and leaves the row at a right angle.
- **No track between vias.** No camera line goes between two vias of other nets nearer than
  1.0 mm.
- **Length adjustment** is by serpentines with 45° corners. The gap between two parts of one line
  is 0.3 mm. The serpentine of TDRSTN6 is on the west side of the line, away from the +VCAM strip.

## Laser lines and other timing lines

- `_PULSE_OUT_CH1` and `_PULSE_OUT_CH2`: F.Cu, 0.3 mm, no vias, 45° corners. From the Pico socket
  pin to the R25/R26 pad, the copper length was read as 83.832 mm for each channel on the routing of
  2026-12-03, and the two lanes keep equal lengths. The pull-downs R17 (CH1) and R18 (CH2) are each on a
  branch of 1.80 mm at x = 190 mm. The lanes have no other branch.
- `LASER_EN`: 47.3 mm, 4 vias (35.0 mm on B.Cu).
- `PWM_1MHz` (Pico pin to U1): 71.9 mm (47.1 mm on F.Cu, 24.8 mm on B.Cu), 2 vias. This net is common to all
  cameras.
- `PIXRST_GATE` (Pico pin to R24 and U3): F.Cu to a via in the +5V island, 32.0 mm on B.Cu above
  that island, a second via, then F.Cu to U3.
- `PWM_1MHz` and `PIXRST_GATE` were drawn by `route_laser.py`, not by the grid router, so that they
  do not cross an island gap.
- **Output block.** From the 47 Ω resistor on, the two laser channels have equal tracks to the BNCs (11.90 mm
  for each channel).

## Trigger and External Sync Out lines

- **`PWM_Trig`** (GP11 to U5 pin 2): 60.7 mm on F.Cu, no via, above the GND plane In1. The track
  goes between the two pins of J20.
- **`EXT_SYNC_GPIO`** (GP9 to U19 pin 2): 119.3 mm on F.Cu, no via, above the GND plane In1. It
  goes along the Pico socket pad row (0.215 mm above pads 13 to 16), between the pads of
  `_PULSE_OUT_CH2` (J14.16, gap 0.34 mm) and `_PULSE_OUT_CH1` (J14.17, gap 0.25 mm), then at
  y = 60.7 mm parallel to `_PULSE_OUT_CH2` for 4.0 mm with a gap of 0.225 mm. Then it goes below
  U8 between its two pad rows (0.245 mm from the pads of pin 1 and pin 2) to U19. R77 (4.7 kΩ to GND) is
  4.4 mm from U19 pin 2.
- **Pull-downs.** R9 (at the U5 input) and R77 hold the two lines low before the Pico drives them. Why R9, R17,
  R18 and R77 are 4.7 kΩ: see [Trigger source](SIGNALS.md#trigger-source).
- **Crosstalk** from `EXT_SYNC_GPIO` to the laser lines is a hand estimate, not a simulation.
  For the 4.0 mm parallel run: at most 35 mV at U8 pin 2 and 31 ps of edge shift at 4 mA
  drive. With the passes beside the J14.16 pad and the U8 pin 2 pad, the sum of the bounds on
  `_PULSE_OUT_CH2` is 51 mV at 4 mA drive (173 mV at 12 mA fast drive). The bound on
  `_PULSE_OUT_CH1` (J14.17 pad) is 3 mV at 4 mA drive.
- **`CLK_SEL`** is on F.Cu below J20 (32.7 mm). A B.Cu track beside J20 pin 2 closed the thermal
  spokes of that pin.

## J12 phase detector: parts and copper

A phase detector lets the firmware measure the offset between J12 and the camera trigger
(`:OUTP:EXTS:CAL?`). The circuit and the simulation results are in
[SIGNALS.md](SIGNALS.md#j12-self-calibration); the method is in
[FIRMWARE_HW.md](FIRMWARE_HW.md#self-calibration-of-the-offset).

- **Parts.** U26 (SN74LVC1G86DBVR, SOT-23-5), R78 (750 Ω), R79 and R81 (10 kΩ), R80
  (4.7 kΩ), R82 (47 Ω), C43 and C46 (0.1 µF), C44 and C45 (12 pF).
- **Placement.** U26, R78, C43 and R81 are at U6. The divider R79/R80/C44/C45 and R82 are
  above U19. C46 is below J15 pad 10.
- **`Trigger6`.** R78 pad 1 is on the track, 5.9 mm from U6 pin 12. `route_rest.py` cuts the
  track at the pad, so the camera line keeps its length (58.616 mm, spread 0.0000 mm in the
  group).
- **`CAL_SYNC`** (R82 to U26 pin 2): 45.8 mm, 21.2 mm on F.Cu and 24.6 mm on B.Cu, 2 vias.
  **`CAL_TRIG`**: 2.2 mm. **`CAL_ADC`** goes to GP26 (J15 pad 10).
- **Simulation.** `rev3_sim.py` has the tap and the detector load. The tap makes trigger
  line 6 later by 10 to 97 ps. The largest J1–J6 spread over all corners is 0.226 ns (0.237 ns
  without the tap); it comes from the `TRIG_N` fan-out to U6, not from the tap. The detector
  load makes J12 later by 0.6 to 43.5 ps.
- **Tools.** `sch_layout.py` draws the circuit, `sync_pcb.py` places the parts, and
  `route_rest.py` routes `CAL_SYNC` on F.Cu first where it can.

## Power islands (In2.Cu)

![Power islands](../img/reroute_islands.png)

The map is made by `tools/reroute/island_map.py`. The copper of the layer:

![In2.Cu](../img/reroute_In2_Cu.png)

| Island | Copper area | Plane vias |
|---|---|---|
| +5V | 3594 mm² | 16 |
| +3V3 | 1169 mm² | 18 |
| +VCAM | 862 mm² | 17 |
| +12V | 617 mm² | 15 |
| VBUS_SW | 456 mm² | 11 |
| GND (the remaining area) | 7827 mm² | 117 GND vias go to In1 and to the GND fills |

- Each SMD pad of a plane net has its own via through a short 0.3 mm track. Through-hole pins
  connect directly. Two vias of one net are 1.25 mm or more apart. The exception is the three
  `VBUS_SW` pins of U17 (0.65 mm pitch): their three vias are 0.8 mm apart.
- **Each rail is one island. No island has a link on another layer.**
- **The area below the camera lines is GND.** +5V ends at y = 85. +VCAM is the area at the camera
  buffers only (above the B.Cu camera lines), with a strip to the mux U20: 1.5 mm wide from the
  buffers (x 217.0–218.5), then 4 mm wide (y 100.7–104.7 and x 228.4–232.4). The supply pins of
  U3 and U5 are below this area; each has a short F.Cu track to its via.
- **U16 is on the +5V side of the +VCAM strip**, at (224.5, 93.0). C40 (1 µF, `+5V_PD` to GND) and
  C41 (1 µF, +5V to GND) are at its pins: 2.7 mm and 2.1 mm from pad to pad.
- **`+5V_PD`** (buck output to U16) is a surface track, 1.0 mm wide from the inductor L1 through
  C14, C15 and the pad of C40 (32.7 mm). At the U16 pin the width decreases in steps: 0.7 mm for
  1.8 mm, then 0.4 mm for the last 1.0 mm (the pin pad is 0.36 mm wide). The calculated resistance
  from L1 to U16 is approximately 18 mΩ (35 µm copper, 0.49 mΩ per square). Only the branch to
  the sense pin U15.1 is 0.5 mm.
- **`VBUS_PD`** is 1.0 mm wide between the large pads (38 mm) and 0.5 mm at the small pads. The
  calculated resistance is approximately 14 mΩ from J17 to Q3 and 18 mΩ from J17 to the buck
  input. At J17 the two VBUS pads are joined on B.Cu (two 0.5 mm tracks, two vias at each pad);
  the CC1 and CC2 tracks leave the pads between them on F.Cu.
- **Q3 drain** goes into the `VBUS_SW` island through a 0.6 mm track and two vias.
- **C42** (0.1 µF) is 2.5 mm from the supply pin of U10 (pad to pad).
- +1V8 has no island. It is a 0.3 mm track.
- **Effect of a gap crossing** (`rev2_sim.py`, case 5). If a B.Cu track crosses a gap between two islands, its
  impedance goes from 54 Ω to about 79 Ω (0.3 mm track) or from 41 Ω to 69 Ω (0.5 mm track) for about 1 mm.
  The simulation gives a delay change of 2 ps or less. No timing line of this board crosses a gap.

## Simulation

`tools/signal_sim` was run on the routed geometry of the re-routed board (169 + 150 ngspice runs). The
full tables are in `tools/signal_sim/results.md` and `results_rev2.md`. The model has no coupling
between nets and no losses; many device values are estimates (see its README). The model does not
contain the return path at a via. The Rev 3 trigger, laser and J12 lines are simulated in `results_rev3.md`.

| Result | Value |
|---|---|
| CH1 − CH2 skew at U7/U8, all GPIO corners | −0.026 to −0.017 ns |
| CH1 − CH2 skew at J7/J8 | 0.002 to 0.012 ns |
| Camera trigger arrival, spread over J1–J6 | 0.226 ns at most over all corners. It comes from the `TRIG_N` fan-out to U6. |
| Sync arrival, spread over J1–J6 | 10 ps or less |
| IDS input peak, 1.8 V, on-board 47 Ω, 2 m (Sync / Trigger / TDRSTN) | 2.20 / 2.16 / 2.16 V |
| IDS lowest level after a falling edge (Sync / Trigger / TDRSTN) | −0.37 / −0.32 / −0.32 V |
| EVK4 input peak, 3.3 V, on-board 47 Ω (Sync / Trigger) | 3.82 / 3.80 V |
| EVK4 lowest level after a falling edge (Sync / Trigger) | −0.91 / −0.91 V |
| GP11 to the camera trigger pins, +VCAM 1.8 V, rising (min / typ / max) | 6.41 / 10.48 / 18.71 ns |
| GP9 to J12, 50 Ω mode, rising (min / typ / max) | 9.95 / 21.24 / 32.55 ns |

The offset of J12 against the camera trigger is in [External Sync Out](SIGNALS.md#external-sync-out-j12). The
comparison with the board before the re-route is in
[HISTORY.md](HISTORY.md#simulation-the-board-before-and-after-the-re-route).

- **The negative input limit of the EVK4 is not published.** The Prophesee EVK4 HD manual
  (Revision 1.1, 6 January 2023) gives the input levels and currents only. It gives no absolute
  maximum values, no reverse voltage limit and no optocoupler part number. The CenturyArks
  SilkyEvCam HD specification (Rev 1.0.0) has the same connector pin assignment and also gives no
  such limit. Thus the −0.9 V undershoot cannot be compared with a limit. It is a property of
  the 47 Ω series resistor with the cable, not of the routing. See `docs/EVK4_HARNESS.md`.
- **Reference planes** (`tools/reroute/plane_check.py`, results in `tools/reroute/plane.json`): no
  camera line, pulse lane, `PWM_Trig`, `PWM_1MHz` or `PIXRST_GATE` track crosses
  an island gap. The B.Cu tracks that change island carry static signals (`LASER_EN_JMP`,
  `VCAM_SEL`, `ARMED_LED`, `CH2_SENSE`).
- **Parallel runs** (`tools/reroute/parallel_check.py`, edge gap below 0.5 mm, 3 mm or longer,
  different signals): `EXT_SYNC_GPIO` with `PWM_1MHz` 10.1 mm at 0.25 mm, `EXT_SYNC_GPIO` with
  `_PULSE_OUT_CH2` 4.0 mm at 0.22 mm, and `CH1_DRIVE` with `SYNC_SENSE` 3.0 mm at 0.43 mm. The coupling of
  J12 into the 1 MHz clock (the first pair) was not calculated. No
  Sync, Trigger or TDRSTN line runs beside a line of a different group. Inside one group the six
  lines carry the same signal (237 mm of parallel runs, smallest gap 0.20 mm); the outer and inner
  lines of a group then have a small difference in delay, which the model does not calculate.

## Fabrication check

| Check | Result |
|---|---|
| DRC with zones filled again, schematic parity, all severities | 0 violations, 0 warnings, 0 unconnected items, 0 parity differences |
| Layers in the Gerber job file | 4 copper layers, 2 mask, 2 paste, 2 silkscreen, outline; board 160 × 100 mm, 1.6 mm |
| Drill files against the board | equal: 249 holes of 0.3 mm (vias), 126 of 1.0 mm, 6 of 2.2 mm, 4 slots of 0.5 mm (J17), 4 unplated holes of 3.2 mm |
| Smallest track / clearance | 0.2 mm / 0.2 mm |
| Vias | all 0.6 mm pad, 0.3 mm hole (ring 0.15 mm); smallest ring of a through-hole pad 0.25 mm |
| Smallest distance between two holes (edge to edge) | 0.5 mm |
| Track and via copper to the board edge | 0.9 mm minimum (zone copper: 0.5 mm) |
| Parts | 185 footprints, all on the top side; 175 placed parts (156 SMD, 19 through-hole); 4 mounting holes and 6 test pads are not placed |
| BOM, JLC BOM and placement file against the board | no differences |
| Copper fingerprint (`tools/rev2/stats.py`) | `3bee017e1ebfacf9`: 1542 segments, 3321.4 mm, 249 vias, 0 duplicates |
| Gerber zip, sha256 | `f535598b629d540e05ff3f156fba1f7bed51e3207b37f1179c0d8e0f1b9eff8c` (14 files, no drill maps) |

- **Independent gate** (`tools/fab_check/`, the tool kicad-fab-check). It finds the released files equal to the
  board: all 385 plated holes and 4 slots match, every layer agrees, all 844 pads and vias
  connect as designed, and the placement file agrees under the two JLC conventions
  explained in that design file.
- **Second program.** The Gerber zip was loaded with a second program (the Python package `gerbonara`). It found
  all 11 layers and the 2 drill files with the correct functions. The copper layers have the same
  extent (0.5 mm inside the outline), the bottom paste layer is empty, and the drill counts are
  equal to those of the board. A picture of each side showed no layer offset. This is not a
  full visual inspection: examine the files in the viewer of the manufacturer also. (Done on 2026-12-04, before the last silkscreen corrections.)
- **Slots of J17.** The DRC of KiCad does not check the distance from a via hole to a milled slot of the same net.
  The router keeps each via hole 0.25 mm or more from each pad hole and slot (`HOLE_KEEP` in
  `tools/reroute/maze.py`).

The earlier checks and the corrections are in
[HISTORY.md](HISTORY.md#fabrication-checks-of-december-2026). The comparison of the footprints with those of JLCPCB
is in [PARTS.md](PARTS.md#land-patterns).

## Known limits

- The four middle Sync vias at U2 have no GND via nearer than 2.1 mm.
- The three `VBUS_SW` vias at U17 are 0.8 mm apart; their clearance holes join into one opening
  2.6 mm long in the GND plane. No timing line goes across it.
- The grid router leaves track pieces shorter than 0.08 mm inside some pads. They have no
  electrical effect.
- 90° corners are at pads on `CH1_DRIVE`, `CH2_DRIVE`, `CH1_DRIVE_RAW` and `PIXRST_N`.
- The fan regulator U24 (L78M12) has approximately 3 V of input margin at 15 V. Its data sheet gives a dropout
  of 2 V typical and specifies the output from 14.5 V input: with a low charger and cable drop the output can
  be somewhat below 12 V ([Fan supply](POWER.md#fan-supply-u24-j23)).
- `VBUS_PD`, `VBUS_SW` and `+5V_PD` have no test pad. A probe that slips at C12 or Q3 can short 15 V to GND.
- J17 has no fuse and no surge protection.
- The effect of the longer feedback and switch nodes on U17 and U15 was not analysed.

## How the board was made

**Rev 4 exception:** the switch and clock-selector changes are manual edits on the Rev 3 routed board.
The historical sequence below starts at commit `32b87e4`, which predates the new footprints and the J19
orientation. Do not use it as a Rev 4 rebuild recipe. Start from the current board, then rerun
`tools/jlc_cpl`, `tools/fab_check/check_rev4_placement.py`, and the fabrication gate.

The scripts are in `tools/reroute/`. The schematic is made by `sch_layout.py` from the schematic
before commit `9649050` and its netlist. The board scripts each take the board file as the
argument. Run them in this sequence on the board of commit `32b87e4` (placement done, no copper):

| Step | Script | Result |
|---|---|---|
| 0 | `sync_pcb.py` (with the netlist of the schematic) | new parts, pad nets and values from the schematic |
| 1 | `route_cam.py` | buffer placement, camera lines with equal lengths |
| 2 | `route_laser.py` | laser lines, `PWM_1MHz`, `PIXRST_GATE` |
| 3 | `route_power.py` | zones, islands, plane vias, wide power tracks |
| 4 | `route_rest.py --fill` | GND vias at the camera vias, the 46 other nets, zone fill |
| check | `lencheck.py` | camera lengths and via counts |
| check | `plane_check.py`, `parallel_check.py` | reference planes, parallel runs |
| image | `island_map.py` | map of the In2.Cu islands |

`maze.py` is the grid router of steps 3 and 4 (0.1 mm grid, 45° corners, 0.2 mm clearance).

For Rev 3, `prune_pcb.py` removed the Rev 2 parts from the start board, and `route_rest.py` routes `PWM_Trig`,
`EXT_SYNC_GPIO` and `CLK_SEL` on F.Cu first.
