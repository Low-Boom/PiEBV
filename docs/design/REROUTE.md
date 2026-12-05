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
| DRC, rule violations | 0, and 0 warnings (checked against the KiCad 10 footprint libraries) |
| ERC | 0 errors, 0 warnings |
| Camera length check (`tools/reroute/lencheck.py`) | spread 0.0000 mm in each group |

The board is not built. The signal simulation was run on this routing; see [Simulation](#simulation).
The files in `fab/` (Gerbers, drill files, BOM, JLC BOM, placement) are those of this board
(made on 2026-12-04 with `tools/reroute/fab.sh`, `tools/rev2/cpl.py` and `tools/jlc_cpl`). See
[Fabrication check](#fabrication-check).

## Rev 3: trigger selection in firmware (2026-12-04)

The jumper J10 and the resistor R19 are removed. The firmware selects the source of the camera
trigger, and External Sync Out (J12) has its own Pico pin. The silkscreen shows `PiEBV Rev 3`.

| Signal | Rev 2 | Rev 3 |
|---|---|---|
| Camera trigger (U5 input) | `PWM_TRIG_TAP`, from J10: GP11 (marker) or GP13 through R19 (Laser 1 pulse) | `PWM_Trig`, GP11 directly. The firmware makes the marker or a copy of the Laser 1 pulse |
| External Sync Out (U19 input) | `PWM_TRIG_TAP`, a hardware copy of the camera trigger | `EXT_SYNC_GPIO`, GP9 (J14 pad 12). The firmware sets the offset to the camera trigger |
| Laser 1 pulse line (GP13) | branch to R19 and J10 | no branch to a jumper |

- **Parts.** Removed: J10, R19. New: R77 (4.7 kΩ, `EXT_SYNC_GPIO` to GND), 4.4 mm from U19 pin 2.
  R9 (`PWM_Trig` to GND) moved to the U5 input. R9 and R77 hold the two lines low before
  the Pico drives them.
- **Pull-down values.** R9, R17 and R18 change from 10 kΩ to 4.7 kΩ, and R77 is 4.7 kΩ. RP2350
  erratum E9 (stepping A2; RP2350 datasheet, appendix D.5.1): a pin with its input buffer on can
  source approximately 120 µA and stay near 2.2 V. The datasheet gives an external pull-down of
  8.2 kΩ or less as a remedy. Stepping A3 and later do not have this fault. Each resistor loads its
  GPIO with 0.70 mA while the pin is high. With these changes the board had 175 footprints, and 165 were placed parts (185 and 175 with the
  [J12 self-calibration](#rev-3-j12-self-calibration-2026-12-04)).
- **`PWM_Trig`** (GP11 to U5 pin 2): 60.7 mm on F.Cu, no via, above the GND plane In1. The track
  goes between the two pins of J20.
- **`EXT_SYNC_GPIO`** (GP9 to U19 pin 2): 119.3 mm on F.Cu, no via, above the GND plane In1. It
  goes along the Pico socket pad row (0.215 mm above pads 13 to 16), between the pads of
  `_PULSE_OUT_CH2` (J14.16, gap 0.34 mm) and `_PULSE_OUT_CH1` (J14.17, gap 0.25 mm), then at
  y = 60.7 mm parallel to `_PULSE_OUT_CH2` for 4.0 mm with a gap of 0.225 mm. The earlier
  `PWM_Trig` track had a gap of 0.325 mm there, so this gap is 0.1 mm smaller. Then it goes below
  U8 between its two pad rows (0.245 mm from the pads of pin 1 and pin 2) to U19.
- **Laser pulse lines.** R17 (CH1) and R18 (CH2) are each on a branch of 1.80 mm at x = 190 mm.
  The 22 mm balance branch of R18 is removed, because CH1 no longer has the R19 and J10 branch.
  The two lanes keep equal lengths.
- **Simulation** (`tools/signal_sim/rev3_sim.py`, results in `results_rev3.md`; 4 mA GPIO drive):
  - CH1 minus CH2 at U7/U8: -0.026 to -0.017 ns (Rev 2 with J10 on 2-3: -0.021 to -0.001 ns).
  - GP11 to the camera trigger pins at +VCAM 1.8 V, rising edge: 6.41 / 10.48 / 18.71 ns
    (min / typ / max).
  - GP9 to J12, 50 ohm mode, rising edge: 9.95 / 21.24 / 32.55 ns.
  - J12 minus camera trigger with `:OUTP:EXTS:OFFS 0`: -9.40 to +27.62 ns over both +VCAM
    settings, both driver dies, both J21 modes and both edges.
  - Each offset in this range rounds to a setting of 8 cycles or less. The largest remaining
    offset is 3.33 ns at 150 MHz and 1.64 ns at 300 MHz. At 300 MHz the +27.62 ns case uses all
    8 cycles: the limit is 28.33 ns (8.5 cycles), so the margin is 0.71 ns. With both GPIO pads
    at the datasheet floor (not part of the paired corners) the offset can be -10.10 to
    +30.90 ns, which needs 9 cycles at 300 MHz.
  - Crosstalk from `EXT_SYNC_GPIO` to the laser lines is a hand estimate, not a simulation.
    For the 4.0 mm parallel run: at most 35 mV at U8 pin 2 and 31 ps of edge shift at 4 mA
    drive. With the passes beside the J14.16 pad and the U8 pin 2 pad, the sum of the bounds on
    `_PULSE_OUT_CH2` is 51 mV at 4 mA drive (173 mV at 12 mA fast drive). The bound on
    `_PULSE_OUT_CH1` (J14.17 pad) is 3 mV at 4 mA drive.
- **Other nets that the router changed.** The routes of these nets are different from Rev 2,
  because the new tracks took their space: `LASER_PWR_OK` (116.4 to 122.1 mm, new path at
  x = 237.5 mm), `Net-(U17-ADJ)` (the LT3065 feedback node: 9.47 to 11.73 mm, two new vias and a
  short B.Cu section to cross `LASER_PWR_OK`), `Net-(U15-SW)` (7.13 to 8.62 mm), `+5V_PD`
  (around R77), and the Pico end of `PWM_1MHz` (approximately +0.2 mm; this net is common to
  all cameras, so the camera-to-camera timing does not change). Some jumper nets have one via
  more or less. The via total was 238, as before, but some via positions are different. DRC
  passes. The effect of the longer feedback and switch nodes on U17 and U15 was not analysed.
- **`CLK_SEL`** is on F.Cu below J20 (32.7 mm). A B.Cu track beside J20 pin 2 closed the thermal
  spokes of that pin.
- **Silkscreen.** The J10 texts and the field `J12-TRIG OFFSET (MEASURED)` are removed. The firmware
  keeps the offset.
- **Checks.** DRC with zones filled again: 0 violations, 0 warnings, 0 unconnected items, 0 parity
  differences. ERC: 0. Camera line lengths: unchanged. Drill files against the board: equal
  (126 holes of 1.0 mm; three fewer than Rev 2, because J10 is removed). BOM, JLC BOM and placement file against the
  board: no differences. `tools/jlc_cpl` marks no part.
- **Firmware.** A Rev 3 board needs firmware that drives GP9. With earlier firmware, J12 stays
  low. See [FIRMWARE_HW.md](FIRMWARE_HW.md).
- **Tools.** `tools/reroute/prune_pcb.py` removes J10, R19 and their texts from the start board.
  `route_rest.py` routes `PWM_Trig`, `EXT_SYNC_GPIO` and `CLK_SEL` on F.Cu first.

## Rev 3: J12 self-calibration (2026-12-04)

A phase detector lets the firmware measure the offset between J12 and the camera trigger
(`:OUTP:EXTS:CAL?`). The circuit and the simulation results are in
[SIGNALS.md](SIGNALS.md#j12-self-calibration); the method is in
[FIRMWARE_HW.md](FIRMWARE_HW.md#self-calibration-of-the-offset).

- **Parts (10 new).** U26 (SN74LVC1G86DBVR, SOT-23-5), R78 (750 Ω), R79 and R81 (10 kΩ), R80
  (4.7 kΩ), R82 (47 Ω), C43 and C46 (0.1 µF), C44 and C45 (12 pF). The board has 185
  footprints; 175 are placed parts (156 SMD, 19 through-hole).
- **Placement.** U26, R78, C43 and R81 are at U6. The divider R79/R80/C44/C45 and R82 are
  above U19. C46 is below J15 pad 10. The silkscreen texts of R20 and C22 moved to make space.
- **`Trigger6`.** R78 pad 1 is on the track, 5.9 mm from U6 pin 12. `route_rest.py` cuts the
  track at the pad, so the camera line keeps its length (58.616 mm, spread 0.0000 mm in the
  group).
- **`CAL_SYNC`** (R82 to U26 pin 2): 45.8 mm, 21.2 mm on F.Cu and 24.6 mm on B.Cu, 2 vias.
  **`CAL_TRIG`**: 2.2 mm. **`CAL_ADC`** goes to GP26 (J15 pad 10).
- **Other nets that the router changed.** `PWM_Trig` 58.80 to 60.66 mm (still F.Cu, no via).
  `PWM_1MHz` 69.09 mm with 1 via to 71.93 mm with 2 vias (this net is common to all cameras).
  `EXT_SYNC_DRIVE_RAW` 12.3 to 20.3 mm (it has the branch to R79 now). The via total is 249.
- **Simulation.** `rev3_sim.py` has the tap and the detector load. The tap makes trigger
  line 6 later by 10 to 97 ps. The largest J1–J6 spread over all corners is 0.226 ns (0.237 ns
  without the tap); it comes from the `TRIG_N` fan-out to U6, not from the tap. The detector
  load makes J12 later by 0.6 to 43.5 ps.
- **Checks.** DRC with zones filled again: 0 violations, 0 warnings, 0 unconnected items, 0
  parity differences. ERC: 0. Drill files against the board: equal (249 holes of 0.3 mm, 126 of
  1.0 mm, 6 of 2.2 mm, 4 slots of 0.5 mm). BOM, JLC BOM and placement file against the board:
  no differences.
- **Tools.** `sch_layout.py` draws the circuit, `sync_pcb.py` places the parts, and
  `route_rest.py` routes `CAL_SYNC` on F.Cu first where it can.

The sections below describe the Rev 2 state of the re-routed board. Where they name J10, R19 or
`PWM_TRIG_TAP`, or give part and via counts, the two Rev 3 sections replace them.

## What changed

1. **Schematic.** One A2 sheet, drawn again in framed blocks. The netlist is the same as before,
   with these exceptions: the VBUS gate (7 pins moved from `VBUS_PD` to `VBUS_SW`, 9 new parts) and
   three new capacitors (C40, C41 at U16; C42 at U10).
2. **VBUS gate.** See [VBUS gate](#vbus-gate-q3-u25).
3. **Placement.** Camera headers J1–J6 at 15 mm pitch from x = 143. The power input group (J17,
   U14, buck, fan supply, VBUS gate) at the bottom right. The camera buffers U1–U6 and C1–C3 moved
   so that the camera lines leave the buffers without crossings. U16 moved to the +5V island (see
   [Power islands](#power-islands-in2cu)).
4. **Routing.** All tracks are new. See the sections below.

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
- **Why the values changed.** The first values (R71 100 kΩ, R72 24 kΩ, a 2 % reference, no
  hysteresis) gave a range of approximately 12.4 V to 13.8 V, and Q3 could be partially on near
  the threshold.
- **On `VBUS_SW`:** U17 (the +12 V regulator) with C16, U24 (the fan supply) with C37 and D7, R75, R76.
- **On `VBUS_PD` (not gated):** U14 (CH224A), C11, the buck U15 with C12, and the gate parts. The
  buck stays on `VBUS_PD` because it makes +5V_PD from 5 V before the contract.
- **Cathode current of U25:** approximately 1 mA when Q3 is on at 15 V ((15 V − 2 V) / 13.6 kΩ).
  The gate-source voltage of Q3 is approximately −6.5 V (limit ±12 V). The divider R71, R72 takes
  1.2 mA at 15 V.
- **To check on the first board:** measure the two thresholds and the gate voltage of Q3.
- The gate parts are in the two BOM files: Q3 = AO3401A (LCSC C15127), U25 = TI TL431BIDBZR
  (C41283, the I grade), R71 = C110775 (0.1 %), R72 = C5382609 (0.1 %), R73 and R74 = C17772, R75 = C17629.

## Layers

| Layer | Contents |
|---|---|
| F.Cu | tracks (2004 mm), GND fill |
| In1.Cu | GND plane, no tracks |
| In2.Cu | power islands in a GND fill, no tracks |
| B.Cu | tracks (1141 mm), GND fill |

238 vias, all 0.6 mm pad with 0.3 mm hole; 111 of them are GND vias. All vias are tented. Track
widths: 0.2 mm (fine-pitch escapes), 0.25 mm (signals), 0.3 mm (camera lines, laser lines, plane
taps), 0.5 mm to 1.0 mm (power tracks).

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
  pin to the R25/R26 pad, the copper length is 83.832 mm for each channel.
- **Balance stub on CH2.** The branch from the CH2 lane to the pull-down R18 is 22.34 mm long (a U
  shape below the lane). Its capacitance balances the R19 / R17 / J10 branch on CH1 (see
  [Simulation](#simulation)). The old board had the same type of stub (22.78 mm).
- `LASER_EN`: 47.3 mm, 4 vias (35.0 mm on B.Cu).
- `PWM_Trig`: F.Cu, no vias.
- `PWM_1MHz` (Pico pin to U1): 58.8 mm on B.Cu above the +5V island, one via, then F.Cu to U1.
- `PIXRST_GATE` (Pico pin to R24 and U3): F.Cu to a via in the +5V island, 32.0 mm on B.Cu above
  that island, a second via, then F.Cu to U3.
- `PWM_1MHz` and `PIXRST_GATE` are drawn by `route_laser.py`, not by the grid router, so that they
  do not cross an island gap.

## Power islands (In2.Cu)

![Power islands](../img/reroute_islands.png)

The map is made by `tools/reroute/island_map.py`. The copper of the layer:

![In2.Cu](../img/reroute_In2_Cu.png)

| Island | Copper area | Plane vias |
|---|---|---|
| +5V | 3577 mm² | 16 |
| +3V3 | 1169 mm² | 18 |
| +VCAM | 864 mm² | 15 |
| +12V | 620 mm² | 15 |
| VBUS_SW | 459 mm² | 11 |
| GND (the remaining area) | 7826 mm² | 111 GND vias go to In1 and to the GND fills |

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

## Simulation

`tools/signal_sim` was run on the routed geometry of this board (169 + 150 ngspice runs). The
full tables are in `tools/signal_sim/results.md` and `results_rev2.md`. The model has no coupling
between nets and no losses; many device values are estimates (see its README). The model does not
contain the return path at a via.

| Result | Old board | This board |
|---|---|---|
| CH1 − CH2 skew at U7/U8, 4 mA GPIO, J10 on 2-3, R19 = 100 Ω (rise, fall) | 0.000 to 0.023 ns | −0.019, −0.010 ns |
| CH1 − CH2 skew at J7/J8, same conditions (rise, fall) | 0.013 to 0.022 ns | 0.012, 0.017 ns |
| Camera trigger arrival, spread over J1–J6 (2 m cable, fast corner) | 30 ps | 10 ps or less |
| Sync arrival, spread over J1–J6 | 70 ps | 10 ps or less |
| IDS input peak, 1.8 V, on-board 47 Ω, 2 m (Sync / Trigger / TDRSTN) | 2.16 / 2.17 / 2.16 V | 2.20 / 2.16 / 2.16 V |
| IDS lowest level after a falling edge (Sync / Trigger / TDRSTN) | — | −0.37 / −0.32 / −0.32 V |
| EVK4 input peak, 3.3 V, on-board 47 Ω (Sync / Trigger) | 3.82 / 3.77 V | 3.82 / 3.80 V |
| EVK4 lowest level after a falling edge (Sync / Trigger) | −0.92 / −0.88 V | −0.91 / −0.91 V |
| J12 delay from GP11, 50 Ω, typical, rising | 21.53 ns | 21.47 ns |

- **Overshoot and undershoot at the camera** are the same as on the old board, to 0.04 V. With
  0.2 mm camera lines (the first routing of this branch) the EVK4 undershoot was −1.04 V.
- **The negative input limit of the EVK4 is not published.** The Prophesee EVK4 HD manual
  (Revision 1.1, 6 January 2023) gives the input levels and currents only. It gives no absolute
  maximum values, no reverse voltage limit and no optocoupler part number. The CenturyArks
  SilkyEvCam HD specification (Rev 1.0.0) has the same connector pin assignment and also gives no
  such limit. Thus the −0.9 V undershoot cannot be compared with a limit. It is a property of
  the 47 Ω series resistor with the cable, not of the routing. See `docs/EVK4_HARNESS.md`.
- **Reference planes** (`tools/reroute/plane_check.py`, results in `tools/reroute/plane.json`): no
  camera line, pulse lane, `PWM_Trig`, `PWM_TRIG_TAP`, `PWM_1MHz` or `PIXRST_GATE` track crosses
  an island gap. The B.Cu tracks that change island carry static signals (`LASER_EN_JMP`,
  `VCAM_SEL`, `ARMED_LED`, `CH2_SENSE`).
- **Parallel runs** (`tools/reroute/parallel_check.py`, edge gap below 0.5 mm, 3 mm or longer,
  different signals): `CH1_J10` with `_PULSE_OUT_CH1` 5.1 mm at 0.42 mm (the same signal behind
  R19), `CH2_GATED` with `LASER_PWR_OK` 4.5 mm at 0.47 mm, `PWM_Trig` with `_PULSE_OUT_CH2`
  4.1 mm at 0.33 mm (at the Pico socket), `CH1_DRIVE` with `SYNC_SENSE` 3.0 mm at 0.43 mm. No
  Sync, Trigger or TDRSTN line runs beside a line of a different group. Inside one group the six
  lines carry the same signal (237 mm of parallel runs, smallest gap 0.20 mm); the outer and inner
  lines of a group then have a small difference in delay, which the model does not calculate.

### Land patterns (2026-12-04)

`tools/jlc_cpl` compares each footprint with the footprint that JLCPCB places from. It marked eight
parts. All eight are now clear:

| Part | Change | Pad fit, before → after | Pad overlap |
|---|---|---|---|
| U9 (NCP718, TSOP-5) | footprint `SOT-23-5` (was `SOT-23-5_HandSoldering`) | 0.243 → 0.012 mm | 100 % |
| U15 (AP63205, TSOT-26) | footprint `TSOT-23-6` (was `TSOT-23-6_HandSoldering`) | 0.510 → 0.062 mm | 100 % |
| U16 (LM66100DCK) | footprint `Texas_R-PDSO-G6` (was `SOT-363_SC-70-6`). This is the land pattern of the TI data sheet (DCK0006A: pads 0.9 × 0.4 mm, rows 2.2 mm apart). | 0.263 → 0.000 mm | 100 % |
| L1 | no change | 0.250 mm | 94 % |
| U14 | no change of copper | 0.363 mm | 82 % |
| U17 | no change | 0.228 mm | 88 % |
| U24 (L78M12, DPAK) | project footprint `TO-252-2_ST_DPAK`: the land pattern of the ST data sheet (DS0425 Rev 24, Table 24 and Figure 35: tab 6.7 × 6.7 mm, gap 1.8 mm, lead pads 3.0 × 1.6 mm at ±2.3 mm). U24 moved 0.5 mm to the left, to keep its courtyard clear of D7. | 0.650 → 0.300 mm | 97 % |
| Q3 | no change | 0.283 mm | 95 % |

For L1, U14 and U17, the KiCad library has no footprint that fits better. For Q3, see below.
The pads of these four parts and of U24 are on the same lead positions as the JLCPCB pads; only the pad lengths are different. The tool now
calculates this: the pad overlap is the area that a KiCad pad and its JLCPCB pad share, divided by
the area of the smaller pad. The tool marks a part only when the pad fit is above 0.2 mm and the
overlap is below 75 %. The smallest overlap on the board is 82 % (U14).

U24: the remaining pad fit of 0.3 mm is at the tab. The ST pattern has 6.65 mm between the centres
of the lead pads and the tab pad; the JLCPCB pattern has 6.95 mm.

Q3: the AO3401A page of AOS gives the package drawing PO-00001, version N ("SOT23 package
outline"). Lead span E: 2.60 mm to 3.00 mm; foot length L: 0.30 mm to 0.60 mm; lead width b:
0.30 mm to 0.50 mm. The recommended land pattern has pads of 0.80 mm × 0.80 mm with 2.40 mm
between the centres of the two rows (0.80 mm to 1.60 mm from the centre line). The KiCad `SOT-23`
pads are 0.20 mm to 1.675 mm from the centre line and 0.6 mm wide: they contain the full range of
the lead foot (lead tip at 1.50 mm maximum, 0.175 mm of pad after the tip), the AOS pads in the
lead direction, and the JLCPCB pads (0.65 mm to 1.65 mm) fully. They are 0.2 mm narrower than the
AOS pads and 0.1 mm wider than the widest lead. The footprint was not changed. The library
footprint `SOT-23-3` fits the JLCPCB pattern better (0.017 mm), but it gives no more solder area
at the lead foot.

U14 has the library copper pattern. The paste of its exposed pad is in three windows, clear of the
two via holes. This footprint is now in the project library
(`libs/PiEBV_Local.pretty/SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm_PasteSplit`), thus DRC gives no
library warning.

The KiCad footprint libraries are installed on the build machine and the global library table is
set. DRC and ERC now give 0 warnings.


## Fabrication check

Done on 2026-12-04 on the files in `fab/`.

| Check | Result |
|---|---|
| DRC with zones filled again, schematic parity | 0 violations, 0 warnings, 0 unconnected, 0 parity differences |
| Layers in the Gerber job file | 4 copper layers, 2 mask, 2 paste, 2 silkscreen, outline; board 160 × 100 mm, 1.6 mm |
| Drill files against the board | equal: 238 holes of 0.3 mm (vias), 129 of 1.0 mm, 6 of 2.2 mm, 4 slots of 0.5 mm (J17), 4 unplated holes of 3.2 mm; all positions equal |
| Smallest track / clearance | 0.2 mm / 0.2 mm |
| Vias | all 0.6 mm pad, 0.3 mm hole (ring 0.15 mm); smallest ring of a through-hole pad 0.25 mm |
| Smallest distance between two holes (edge to edge) | 0.5 mm |
| Track and via copper to the board edge | 0.9 mm minimum (zone copper: 0.5 mm) |
| Parts | all 176 footprints on the top side; 166 placed parts; 4 mounting holes and 6 test pads are not placed |
| BOM, JLC BOM and placement file against the board | each of the 176 references is in the BOM one time; quantities correct; JLC BOM and placement file have the same 166 references; LCSC numbers equal in the two BOM files |
| Placement rotations | `tools/jlc_cpl` read JLC's footprint of all 166 parts; see `fab/jlc/JLC_ORDER.md` for the parts to check in the preview |
| Paste and mask openings of the new parts | present |
| Timing geometry after the correction below | not changed (camera lengths and extracted geometry equal) |

**Found and corrected**

- Two GND vias were 0.12 mm (hole edge to slot edge) from the milled shell slots of J17. The DRC
  of KiCad did not show this. The router now keeps each via hole 0.25 mm or more from each pad
  hole and slot (`HOLE_KEEP` in `tools/reroute/maze.py`), also for the same net. The board was
  routed again.
- The reference texts of the 12 new parts had a line width of 0.12 mm. They now have 0.15 mm.
- 16 reference texts were 0.8 mm high (the 12 new parts and C6, C7, U9, U24). They are now
  1.0 mm high with a line width of 0.15 mm, which is the minimum text height that JLCPCB gives
  for good legibility. The texts of the VBUS gate row moved 0.1 mm and 0.25 mm down, the text of
  C21 moved 0.1 mm up and the text of C41 moved 0.7 mm left, to keep the texts apart. No visible
  reference text is smaller than 1.0 mm.
- `tools/reroute/lencheck.py` stops with an error if a camera net has no track (a changed net
  name gave lengths of zero before).
- `tools/jlc_cpl/jlc_rot.js` showed the JLCPCB footprint name of Q3 as "?". It now reads the
  name from the `Name` attribute or the record title when the `Footprint` attribute is absent.
  The pad overlap is calculated only for pads at multiples of 90°; for other pads the report
  shows "overlap n/a" (no such pad is on this board).

**Found and not corrected**

- Stock: all 58 BOM lines have stock in the JLCPCB parts library (2026-12-04). The smallest
  values are U17 (39), U9 (152) and U2/U4/U6 (222); see `fab/jlc/JLC_ORDER.md`.
- `docs/design/LAYOUT.md` and the enclosure clearance values in `fab/jlc/JLC_ORDER.md` describe
  the board before the re-route. The positions of J17 (right edge, below J12) and J23 (bottom
  right; pin 1, `+`, is the bottom pin) are corrected in `README.md`, `Hardware.md` and
  `fab/jlc/JLC_ORDER.md`.
- The Gerber zip was loaded with a second program (the Python package `gerbonara`). It found
  all 11 layers and the 2 drill files with the correct functions. The copper layers have the same
  extent (0.5 mm inside the outline), the bottom paste layer is empty, and the drill counts are
  equal to those of the board. A picture of each side showed no layer offset. This is not a
  full visual inspection: examine the files in the viewer of the manufacturer also.

## Rev 3 fab-prep (2026-12-05)

A review before the Rev 3 order found two file faults. Both are corrected; `fab/` is
regenerated.

- **Silkscreen text.** 20 graphic texts on F.SilkS (the legend lines at J22, the rail names,
  the status names and the `+` and `−` marks at J23) were 0.8 mm high: smaller than the
  1.0 mm that JLCPCB gives for good legibility. They are now 1.0 mm, with the line width of
  0.15 mm they already had. After the change, `VCAM` moved 0.7 mm up and the text
  `J23  FAN 12V` moved 1.5 mm left, to keep the texts apart. No silkscreen text is smaller
  than 1.0 mm now.
- **Field parity.** 19 footprints (C1-C7, J1-J6, J11, R2, R3, R8, R9 and TP3) had the library
  placeholder `~` in the Datasheet field, where the schematic symbol has nothing. The field
  is now empty on the board.
- **Checks.** DRC with zones filled again and schematic parity, all severities: 0 violations,
  0 unconnected items, 0 parity differences. `fab.sh` wrote the Gerbers, the drill files and
  the zip again; the drill content is unchanged. The copper files gained a hole-flash block
  because this package was written by KiCad 10.0.6 and the previous package came from
  10.0.8; that difference is explained and has no copper effect. The independent gate
  (`tools/fab_check/`, the tool kicad-fab-check) finds the released files equal to the
  board: all 385 plated holes and 4 slots match, every layer agrees, all 844 pads and vias
  connect as designed, and the placement file agrees under the two JLC conventions
  explained in that design file.
- **Still open for the order:** U26 (C402161) has no JLC class and assembly stock read
  (`fab/jlc/JLC_ORDER.md`); check it when you order.

## Known limits

- The four middle Sync vias at U2 have no GND via nearer than 2.1 mm.
- The three `VBUS_SW` vias at U17 are 0.8 mm apart; their clearance holes join into one opening
  2.6 mm long in the GND plane. No timing line goes across it.
- The grid router leaves track pieces shorter than 0.08 mm inside some pads. They have no
  electrical effect.
- 90° corners are at pads on `CH1_DRIVE`, `CH2_DRIVE`, `CH1_DRIVE_RAW` and `PIXRST_N`.
- The fan regulator U24 (L78M12) has approximately 3 V of input margin at 15 V. Its dropout
  voltage was not checked against the data sheet for the low supply limit.

## How the board was made

The scripts are in `tools/reroute/`. The schematic is made by `sch_layout.py` from the schematic
before commit `9649050` and its netlist. The board scripts each take the board file as the
argument. Run them in this sequence on the board of commit `32b87e4` (placement done, no copper):

| Step | Script | Result |
|---|---|---|
| 0 | `sync_pcb.py` (with the netlist of the schematic) | new parts, pad nets and values from the schematic |
| 1 | `route_cam.py` | buffer placement, camera lines with equal lengths |
| 2 | `route_laser.py` | laser lines with the CH2 balance stub, `PWM_1MHz`, `PIXRST_GATE` |
| 3 | `route_power.py` | zones, islands, plane vias, wide power tracks |
| 4 | `route_rest.py --fill` | GND vias at the camera vias, the 46 other nets, zone fill |
| check | `lencheck.py` | camera lengths and via counts |
| check | `plane_check.py`, `parallel_check.py` | reference planes, parallel runs |
| image | `island_map.py` | map of the In2.Cu islands |

`maze.py` is the grid router of steps 3 and 4 (0.1 mm grid, 45° corners, 0.2 mm clearance).
