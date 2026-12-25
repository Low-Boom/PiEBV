# Signal simulation of the timing nets

Transmission-line simulation of the PiEBV trigger, laser and External Sync Out nets. It uses the
routed geometry from `PiEBV_Pico.kicad_pcb` and datasheet device values. It calculates:

- the CH1-to-CH2 skew at U7/U8 and at J7/J8 (for the Rev 2 board: for each position of the jumper J10, with and
  without R19);
- the delay from the GP11 edge to J12 and to the camera trigger pins (J1-J6 pin 4), and the
  J12-minus-camera offset at the min / typ / max corners;
- the J7/J8 and J12 levels, overshoot and settling, in both output modes;
- the power in R30, R31 and R32 (a check of the values in [POWER.md](../../docs/design/POWER.md#board-output-rating));
- the effect of a different U19 driver, of the GP11 drive strength and slew rate, and of a
  separate GPIO for U19 (option d).

**For the present board (Rev 3) run `rev3_sim.py`, then `cal_sim.py`.** `signal_sim.py` and `rev2_sim.py` have the
Rev 2 geometry (with J10 and R19) and hold the models that the Rev 3 scripts use.

Run it again after a change to the routing of these nets, to a part in these chains, or to a
value in `devices.json`. The last results are in `results_rev3.md` and `results_cal.md` (Rev 3),
and in `results.md` and `results_rev2.md` (Rev 2).

| File | What it does |
|---|---|
| `signal_sim.py` | The runner. Builds one ngspice netlist for each circuit stage and corner, runs it through KiCad's `ngspice.dll`, and writes `results.md` and `results.json`. |
| `geometry.json` | Input. Stackup, line values (Z0, delay, L and C per mm) and the routed tree of each net: branches, layers, widths, lengths and vias. Made by `extract_geometry.py`. |
| `devices.json` | Input. Device parameters for each corner, with the datasheet and table for each value. Keys that end in `_est`, and blocks with `"est": true`, are estimates. |
| `extract_geometry.py` | Makes `geometry.json` from `../../PiEBV_Pico.kicad_pcb` (read only) with KiCad's `pcbnew`. |
| `fd_cache.json` | Cache of the field-solver results that `extract_geometry.py` uses. |
| `results.md` | Output. The tables for all cases, the hand-calculation checks and the gate calibration. |
| `results.json` | Output. The same results as numbers, for other scripts. |
| `rev2_sim.py` | The Rev 2 cases (see [Rev 2 cases](#rev-2-cases)). Uses the models of `signal_sim.py` and the block `rev2` of `devices.json`. Writes `results_rev2.md` and `results_rev2.json`. |
| `rev3_sim.py` | The Rev 3 cases (see [Rev 3 cases](#rev-3-cases)). Uses the models of `signal_sim.py`, `geometry_rev3.json`, the block `rev3` of `devices.json` and the detector parts of `cal_parts.py`. Writes `results_rev3.md` and `results_rev3.json`. |
| `geometry_rev3.json` | Input of `rev3_sim.py`. The routed geometry of the Rev 3 board, made by `extract_geometry.py`. |
| `cal_sim.py` | The phase detector of the J12 self-calibration (see [J12 self-calibration detector](#j12-self-calibration-detector)). Uses `rev3_sim.py`, `signal_sim.py` and `cal_parts.py`. Writes `results_cal.md` and `results_cal.json`. |
| `cal_parts.py` | The detector parts as a circuit (R78, `CAL_TRIG`, R79 / C44, R80 / C45, R82, `CAL_SYNC`, the U26 inputs). `rev3_sim.py` and `cal_sim.py` use it, so the two scripts have the same detector model. Reads `cal_devices.json`. |
| `cal_devices.json` | Input of `cal_parts.py`. U26 (SN74LVC1G86) values with their datasheet table, the detector parts and tolerances, the track lengths of `CAL_TRIG`, `CAL_DIV` and `CAL_SYNC` from the board file, and the constants of `src/extsync_cal.h`. |

## Run

Use KiCad 10's Python. It contains numpy and `pcbnew`. The tools need no other packages.
On Linux, use `python3` with numpy, KiCad's `pcbnew` module and the shared ngspice library
(`libngspice.so.0`, Debian / Ubuntu package `libngspice0`; `NGSPICE_LIB` sets another path). The
Linux run gives the same `results.md` as the Windows run (checked on the Rev 1 geometry: only the
run time in the header line differs).

```
cd tools/signal_sim
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" rev3_sim.py
```

This is the form for the Windows command prompt. In git-bash, write
`"$LOCALAPPDATA/Programs/KiCad/10.0/bin/python.exe"`. Expected last line:
`rev3_sim: 177 runs, <time> s -> results_rev3.md`. On an unchanged board the new file differs from the one in git only in
the run time. On Linux:

```
python3 rev3_sim.py      # Rev 3
python3 signal_sim.py    # Rev 2
python3 rev2_sim.py      # Rev 2
```

`rev3_sim.py` takes about 1.5 min (177 ngspice runs), `signal_sim.py` 1.5 to 4 min (169 runs) and `rev2_sim.py` about
1 min (154 runs). Each script writes its results file in this folder. Set `KICAD_BIN` to use a KiCad `bin` folder in a different location. If ngspice
stops with an error, the script writes the netlist to `failed_netlist.cir` and stops.

### Make the geometry again

Do this after a change to the routing of a simulated net:

```
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" extract_geometry.py
```

The script reads the board file and writes `geometry.json`. With `fd_cache.json` it takes about
1 s. The cache key holds the line parameters, so a new stackup, mask permittivity or trace width
gets a new field solve automatically (about 2.5 min for each new width). Delete `fd_cache.json` only
after a change to the solver code; a full solve takes about 8 min. The script prints each net: total length,
vias, loops, pads that it cannot reach, and track that lies fully inside a pad. A good net has
`comps 1 loops 0 unreached []`. To add a net, add it to `NETS` and its source pad to `ROOT`.

**Net names and other boards.** The net names of the present board start with `/`; the script removes it. `PIEBV_BOARD` and `PIEBV_GEOMETRY` set a different board file and output file.
Case 5 of `rev2_sim.py` reads `../reroute/plane.json`, which `../reroute/plane_check.py` makes.

## Model

**Stages.** The circuit is divided at each gate input. A gate input loads its net only through
its input capacitance, so each stage is simulated alone and the delays are added:

| Stage | From | To |
|---|---|---|
| A | GP11, GP12, GP13 pads (and GP14 for option d) | U5.2, U19.2, U7.2, U8.2 through `PWM_Trig`, J10, `PWM_TRIG_TAP`, `CH1_J10`, `_PULSE_OUT_CH1/2`, R19, R9, R17 and R18 |
| B1, B2 | U5 output, then the U6 outputs | U6 inputs (`TRIG_N`), then J1-J6 pin 4 (`Trigger1..6`, the series resistors R58-R63 and `Trigger1_C..6_C` on the Rev 2 board) |
| C | U19 output (or U13 outputs) | R30 (R6/R7), J21 (J18/J19), R31, R32, the BNC, RG-58 cable and the load |
| D1 | U7/U8 outputs | U13 inputs (`CH1_GATED`, `CH2_GATED`) |

**Board traces.** Each routed run is a lossless T line with the Z0 and delay of its layer and width.
A run shorter than 2 mm is a lumped LC section. A via is a lumped C-L-C section. A via that is also
a branch point is one C-L-C section in series with each branch that leaves it on the other layer.
Each lumped L has 1 mΩ in series, so that a loop of lumped sections (the overlapping bends of an
autorouted meander) does not make the matrix singular; on the 126 mm geometry this changes no result
by more than 0.001 ns. `extract_geometry.py` joins a pad to a track that overlaps the pad without
ending in it (once per separate piece of copper), as autorouted tracks often do. All simulated nets
are on F.Cu or B.Cu, so they are microstrip: F.Cu over In1 (GND), B.Cu over In2 (a power island,
AC reference only; on the Rev 2 board the islands have gaps, see case 5 of `rev2_sim.py`). For a 0.3 mm trace, Z0 is 54.5 ohm and the delay is 6.06 ps/mm.

**GPIO.** The RP2350 pad is a current source with a tanh V-I shape, switched by an internal ramp.
The slope is from the typical V-I curves (RP2350 datasheet Figure 154). The "floor" corner puts the
pad on the Table 1683 VOH/VOL limits. The pad, the Pico 2 W trace, the pin and the J14 socket are
added as estimates.

**Gates and drivers.** Each gate is a threshold crossing, then an internal delay, then an output
ramp behind an output resistance. The internal delay is calibrated: the gate model, driven and
loaded as in the datasheet test circuit, gives the datasheet propagation delay. The calibration
table is at the end of `results.md`.

**Corners.** min = strong GPIO and every device at its fast corner. typ = all typical.
max = weak GPIO and every device at its slow corner. Output levels use the +12V and 1 % resistor
corners of the [amplitude budget](../../docs/design/SIGNALS.md#amplitude-budget). The J12-minus-camera offset takes the corners of the
two paths independently.

## Checks

`results.md` starts with a table of hand calculations against the simulation:

- levels into 50 ohm and into 1 Mohm in both J21 modes (voltage dividers);
- the cable delay (2 m x 5.05 ns/m);
- the first arrival of an ideal step through the routed geometry (sum of length x delay per mm);
- the U5 delay into its datasheet test load;
- the R30 power while high, into 50 ohm and into a short.

It also repeats the typical J12 and camera delays with half the time step. A difference larger
than a few ps shows a numerical problem.

## Limits

- Many device values are estimates: the RP2350 pad (no IBIS model is published), the Pico trace
  and socket, the UCC27524 input capacitance and output edge, the gate output resistances, the
  typical thresholds and the 2512 parasitics. `devices.json` marks each one. Use the typical
  results as a model result, not as a measurement. Measure the J12-to-camera offset on the board.
- The traces are lossless and have no coupling to other nets. The return path of B.Cu through the
  +5V plane is ideal.
- The GND pour beside most traces lowers Z0 to about 52 ohm and the delay to 5.94 ps/mm
  (`fd_masked_gcpw_gap0.30` in `geometry.json`). The runner uses the microstrip values. The
  difference in trace delay is about 2 %, which is small compared to the device spread.
- The camera input is 5 pF (estimate). The ribbon cable to the camera is not in the model of
  `signal_sim.py`. Case 2 of `rev2_sim.py` has the cable.
- The UCC27524 peak-current limit is not in the model. The output edge is an estimate.

## Sources

- Raspberry Pi RP2350 datasheet, build 01/10/2026: Table 1680, Table 1683, Figure 154.
- TI SCES214AF (SN74LVC1G04): Tables 5.3, 5.5, 5.7.
- TI SCAS281T (SN74LVC04A): Tables 6.3, 6.7, 6.8.
- TI SCLS315S (SN74AHCT1G08): Tables 5.3, 5.5, 5.6.
- TI SLUSFA9, June 2024 (UCC27524, D package): sections 6.5, 6.6, 7.3.4.
- TI SLUSBP4C (UCC27524A and the older UCC27524 die): sections 5.5, 5.6.
- Infineon 2EDN752x datasheet Rev. 2.7: Tables 12, 13, 14.
- TI SLUSBQ0C (UCC27517A): sections 8.5, 8.6.
- E. Hammerstad and O. Jensen, microstrip formulas (1980); IPC-2141A; H. Johnson, High-Speed
  Digital Design (1993), section 7.3 (via L and C).

## Rev 2 cases

`rev2_sim.py` answers the questions that the Rev 2 board adds. The last results are in
`results_rev2.md`.

| Case | Question | Result (see `results_rev2.md` for the tables) |
|---|---|---|
| 1 | Camera trigger delay and J12-minus-camera offset at `+VCAM` = 1.8 V and 3.3 V | At 3.3 V the camera gates are faster: the camera edge is 2.5 ns (typ) to 8 ns (max corner) earlier, so J12 is later relative to the camera by that amount. |
| 2 | Level and overshoot at the camera end of the cable (ribbon or twisted pair, 0.5 m and 2 m), IDS input at 1.8 V and EVK4 opto input at 3.3 V, with the on-board 47 ohm series resistors (R52-R69) and without them | Without a resistor the edge overshoots (fast corner: 3.02 V and -1.22 V on a 1.8 V line, 5.58 V and -2.94 V on a 3.3 V line). With the on-board 47 ohm: 2.18 V and -0.34 V (IDS), 3.78 V and -0.88 V (EVK4). EVK4 steady level 2.83-3.11 V, LED current 3.7-4.6 mA. Wrong J22 setting (3.3 V into an IDS camera): 3.20-3.40 V steady, 4.43 V peak. These values are for one line (`Trigger3`). The case also runs all 18 camera lines (Sync, Trigger, TDRSTN), each with its own routed geometry and resistor, at the fast corner with a 2 m cable ("All camera lines" in `results_rev2.md`): IDS peak 2.16-2.17 V and -0.32 to -0.33 V; EVK4 Sync peak 3.82 V and -0.92 V; EVK4 Trigger peak 3.77 V and -0.88 V. |
| 3 | `+VCAM` budget with six EVK4 cameras | At most 58 mA from the Pico's 3V3_OUT while Sync and Trigger are both high. This DC calculation does not include the on-board 47 ohm resistors (2.98 V or more at the EVK4 input), so 58 mA is an upper limit. Case 2 gives the level with the resistors (2.83 V or more). |
| 4 | Activity-LED sense dividers (10 kohm with 12 pF, 4.7 kohm with 22 pF): level at the monostable input, shortest pulse, load on the output | A 10 ns pulse holds the input above its threshold for 8.7 ns or more (3 ns needed). The output level changes by 2.4 mV at most. |
| 5 | Gap between two In2 islands under a B.Cu track | 2 ps and 11 mV or less at the receiver with the GND fill beside the track. |

**Harness model.** The cable is a lossless line (`harness` in `devices.json`: Z0, delay, wire
resistance; estimates). `series_r_ohm` in that block is the value of the on-board series resistors
R52-R69 (47 ohm). The cable has no resistors. The IDS input is a capacitor. The EVK4 input is a resistor in series with a
diode, fitted to the two currents in the EVK4 manual (`evk4_input`; estimate).

**Gap model.** Case 5 gets the impedance of a B.Cu track that has no In2 copper above it from the
field solver of `extract_geometry.py`, with and without the B.Cu GND fill beside the track, and
puts 1 mm of that line into a line of the net's length.

**Estimates.** The 3.3 V gate values (`gates_3v3`), the fast and typical output resistances, the
EVK4 input model and the cable values are estimates; `devices.json` marks each one and gives its
source. The overshoot results of case 2 depend on them. Measure before you rely on them.

**The sense dividers are also in `signal_sim.py`:** `add_chain()` puts R_top, C_top, R_bot and
C_bot of `rev2.sense` on each driver output, so `results.md` has the Rev 2 output levels.

## Rev 3 cases

The Rev 3 board has no J10 and no R19. GP11 (J14.15) drives only U5.2 (`PWM_Trig`, pull-down R9).
GP9 (J14.12) drives U19.2 on its own net (`EXT_SYNC_GPIO`, pull-down R77). The firmware can shift
the GP9 pulse against GP11 by -8 to +8 PIO cycles (`EXTSYNCOFFSET`; positive = J12 later).

`PiEBV_Pico.kicad_pcb` is the Rev 3 board. `geometry.json` stays the Rev 2 geometry: `signal_sim.py`
and `rev2_sim.py` need the nets `PWM_TRIG_TAP` and `CH1_J10`, which Rev 3 does not have. Make the
Rev 3 geometry with:

```
PIEBV_GEOMETRY=geometry_rev3.json python3 extract_geometry.py
```

The extractor adds `EXT_SYNC_GPIO` when the board has it, and leaves out `PWM_TRIG_TAP` and
`CH1_J10` when the board does not have them. `rev3_sim.py` reads `geometry_rev3.json`
(`PIEBV_GEOMETRY_REV3` sets another file) and `geometry.json` (for the Rev 2 column of case 1). It
has its own stage A (four pads, four nets, R9, R77, R17, R18). All other stages, the device models,
the corners and the reference levels are those of `signal_sim.py`. The last results are in
`results_rev3.md`.

**Detector parts.** The self-calibration detector (U26) loads two timing nets. `rev3_sim.py` has both
loads, with typical values from `cal_parts.py` / `cal_devices.json`:

- `Trigger6`: R78 (750 ohm) at the R78.1 pad, 5.90 mm from U6.12, then 2.2 mm of `CAL_TRIG` and the
  U26 pin 1 input (6 pF);
- `EXT_SYNC_DRIVE_RAW`: R79 with C44, the node `CAL_DIV` with R80 and C45, R82 (47 ohm), 45.8 mm of
  `CAL_SYNC` and the U26 pin 2 input.

`geometry_rev3.json` has the R78.1 pad as a node of `Trigger6` and the branch U19.7 -> R79.1 -> C44.1.
It does not have the nets `CAL_TRIG`, `CAL_DIV` and `CAL_SYNC`; their lengths are in
`cal_devices.json`. Update them after a change to the routing of these nets. Cases 2 to 4 give the
result with the detector parts and the difference to the same board without them.

`Ckt.cam_net` of `signal_sim.py` puts the series resistor of a camera line (R58-R63) between the two
pads of that resistor. (A run of an earlier version is not valid for a board with the tap: see
[HISTORY.md](../../docs/design/HISTORY.md#simulation-the-board-before-and-after-the-re-route).)

| Case | Question | Result (see `results_rev3.md` for the tables) |
|---|---|---|
| 1 | CH1-to-CH2 skew at U7.2 / U8.2 and at J7 / J8, against Rev 2 with J10 on 2-3 | 4 mA slow, all GPIO corners, both edges, AHCT threshold band: -0.026 to -0.017 ns at U7 / U8 (Rev 2: -0.021 to -0.001 ns) and 0.002 to 0.012 ns at J7 / J8 (Rev 2: 0.006 to 0.017 ns). |
| 2 | GP11 edge to the camera trigger at J1-J6 pin 4 | Mean of J1-J6, rise, min / typ / max: 6.41 / 10.48 / 18.71 ns at `+VCAM` 1.8 V and 5.24 / 7.86 / 10.74 ns at 3.3 V. Largest J1-J6 spread 0.226 ns (0.237 ns without the detector tap). The tap makes line 6 later by 10 ps to 97 ps; the spread of one corner changes by -10 ps to +97 ps. |
| 3 | GP9 edge to J12 | New die, rise, min / typ / max: 9.95 / 21.24 / 32.55 ns (50 ohm mode), 10.48 / 21.95 / 33.31 ns (Hi-Z mode). Older die, 50 ohm mode: 9.92 / 17.34 / 28.59 ns. The detector parts on the U19 output change J12 by +0.6 ps to +43.5 ps. |
| 4 | J12 minus camera trigger with shift 0, the best shift and the residual | Offsets from -9.40 ns to +27.62 ns (both `+VCAM` settings, both dies, both J21 modes, both edges); -9.40 ns to +27.58 ns without the detector parts. New die, 50 ohm mode, 1.8 V, rise: -8.27 / 10.76 / 25.73 ns. 150 MHz: shifts -4 to +1 cycles, residual 3.33 ns or less. 300 MHz: shifts -8 to +3 cycles, residual 1.64 ns or less. Every offset rounds to a shift of 8 cycles or less at both clocks. At 300 MHz the largest offset uses all 8 cycles, with a margin of 0.71 ns to the limit of 8.5 cycles (28.33 ns). With the GPIO on the Table 1683 floor (not one of these corners) the largest offset is 30.90 ns, which needs -9 cycles at 300 MHz. |
| 5 | Overshoot and ring-back at U5.2, U19.2 and the GP9 / GP11 pads | 4 mA slow: pads -0.33 V to 3.51 V (limit 3.8 V), U5.2 -0.46 V to 3.70 V, U19.2 -0.87 V to 3.79 V. No ring-back enters a threshold band. No limit is exceeded. 8 mA fast and 12 mA fast exceed 3.8 V at the pads. |
| 6 | Crosstalk from `EXT_SYNC_GPIO` to `_PULSE_OUT_CH2` (4.0 mm parallel on F.Cu, 0.50 mm centre to centre) | Hand estimate, not a simulation: 35 mV or less at U8.2 and 31 ps or less on a CH2 edge (4 mA slow). With the close passes beside the J14.16 pad and the U8.2 pad: 51 mV or less in total on `_PULSE_OUT_CH2`; 3 mV or less on `_PULSE_OUT_CH1` (J14.17 pad). |

**Offsets.** Case 4 pairs the corners as the offset table of `results.md` does: the two paths share
the GPIO corner, and the device corners are independent (min = J12 fast with cameras slow). One
board has one offset. Measure it and set `EXTSYNCOFFSET`. One shift moves both edges; the rise and
fall offsets differ by 1.6 ns or less.

**Crosstalk.** The model has no coupled lines. Case 6 uses the rule k = 1 / (1 + (D / H)^2) (H. Johnson,
High-Speed Digital Design, chapter 5) with the stackup of `geometry_rev3.json`, the track positions
of the board file (`rev3.xtalk` in `devices.json`) and the simulated GP9 pad waveform. It is an upper
estimate, not checked by a field solve or a measurement.

**Line 6.** Line 6 differs from the lines 1 to 5 without the tap also. The cause is the net `TRIG_N`:
U6.13 (line 6) is 4.17 mm from U5.4, and the other five U6 inputs are behind it (9.86 mm to 12.93 mm).
The edge at U6.13 starts first, stays on a step while the other inputs charge, and ends last. With a
U6 threshold low on the edge (fast corner at 3.3 V: 0.8 V) line 6 is 0.21 ns early; with a threshold
above the step it is 0.04 ns to 0.10 ns late. `results_rev3.md` has the table.

**Estimates.** `rev3_sim.py` adds no device estimates of its own; the detector parts have the estimates of `cal_devices.json`. R9, R17, R18 and R77 (4.7 kohm) are the values on the Rev 3 board (block `rev3` of `devices.json`; `board_parts` keeps the 10 kohm of Rev 1 and Rev 2). The
3.3 V camera gate values are the estimates of `rev2.gates_3v3`.

## J12 self-calibration detector

The Rev 3 board has a phase detector for `:OUTP:EXTS:CAL` (U26, R78-R82, C44-C46; firmware in
`src/extsync_cal.h`). `cal_sim.py` simulates the two detector inputs together with the real paths.
It gives the difference between the offset at the connectors and the offset that the detector
measures. This difference is the value for `kExtSyncCalBiasFs` in `src/board.h`.

```
cd tools/signal_sim
python3 cal_sim.py
```

The run takes about 9 min (490 ngspice runs). It prints `results_cal.md`. It needs
`geometry_rev3.json`, `geometry.json`, `devices.json` and `cal_devices.json`. It does not read the
board file. Set `CAL_SIM_CACHE` to a folder to keep each ngspice result in a file; a second run
then takes some seconds. Use this only for work on the report text, and delete the folder after a
change to a model.

Run `rev3_sim.py` first: `cal_sim.py` compares its D_true with `results_rev3.json`. Run both again
after a change to the detector parts or their routing (then update the lengths in
`cal_devices.json`, block `geometry`, and make `geometry_rev3.json` again), to `src/extsync_cal.h`,
or to a value in `devices.json`.

**The detector.**

- U26 pin 1, `CAL_TRIG`: camera trigger line 6 at the R78.1 pad (5.90 mm from U6.12), through
  R78 = 750 ohm and 2.2 mm of track.
- U26 pin 2, `CAL_SYNC`: the U19 output through R79 = 10 kohm with C44 = 12 pF to the node
  `CAL_DIV`; R80 = 4.7 kohm with C45 = 12 pF from `CAL_DIV` to GND; R82 = 47 ohm from `CAL_DIV` to
  the `CAL_SYNC` track (45.8 mm: 21.2 mm F.Cu, 24.6 mm B.Cu, 2 vias).

**Definitions.**

- D_true = the offset of case 4 of `rev3_sim.py`: J12 (50 % at the load, 1 m RG-58, minus the
  cable delay) minus the camera trigger (VCAM / 2 at J1-J6 pin 4 with 5 pF, mean of the six
  lines). `cal_sim.py` uses the mean of the rising and the falling edge.
- D_measured = the mean, over the two edges, of t(CAL_SYNC crosses the U26 threshold at pin 2)
  minus t(CAL_TRIG crosses the U26 threshold at pin 1).
- bias = D_true - D_measured.

**Model.** The stages, device models and corners are those of `signal_sim.py` and `rev3_sim.py`.
The detector parts are those of `cal_parts.py`, as in `rev3_sim.py`. `cal_sim.py` adds:

- the corners of the detector parts (resistors 1 %, capacitors 5 %, track and pad capacitance
  20 %, U26 input capacitance 3 pF to 8 pF);
- the calibration pulse train at the U19 output (width 24 cycles, period 64 cycles); the last
  pulse is measured;
- the U26 input as a capacitance (6 pF typ from the datasheet) and a threshold (VCC / 2 typ;
  corners 0.35 and 0.65 x VCC, and 0.8 V at 3.3 V);
- the XOR output as an ideal XOR with a linear output edge, and a port of the firmware fit
  `extSyncCalFit()`.

The report has a check that D_true of `cal_sim.py` is the D_true of `results_rev3.json`.

**Results** (all values are model results; `results_cal.md` has the tables):

| Quantity | `+VCAM` 1.8 V | `+VCAM` 3.3 V |
|---|---|---|
| Typical bias, J21 on 1-2 | 3.60 ns | 3.31 ns |
| Bias, minimum to maximum, J21 on 1-2 | 1.46 ns to 6.19 ns | 1.04 ns to 6.32 ns |
| Bias, minimum to maximum, both J21 modes | 1.46 ns to 6.91 ns | 1.04 ns to 7.03 ns |
| Constant for this supply | 3600000 fs | 3310000 fs |

- One constant for both supplies, J21 on 1-2: `kExtSyncCalBiasFs` = 3460000 fs. Its error is
  -2.42 / +2.86 ns with J21 on 1-2.
- Remaining error with this constant (error of the constant plus half a cycle), J21 on 1-2:
  +/- 6.20 ns at 150 MHz and +/- 4.53 ns at 300 MHz. Without calibration: +/- 18.5 ns (D_true
  from -9.40 ns to +27.62 ns).
- The largest part of the spread is the input capacitance of U26 pin 1 (no datasheet limits):
  0.54 ns for each pF.
- With R82 no corner is excluded for ringing: `CAL_SYNC` crosses the U26 threshold one time at
  each edge in all 108 combinations of the J12 side. With a 0 ohm link in the place of R82, 60
  (1.8 V) and 49 (3.3 V) of the 108 combinations have more than one crossing.
- Voltage at U26 pin 2 with R82: 3.84 V peak with typical parts at `+12V` = 11.79 V. Worst
  case of the table (over-compensated part set, fast U19 edge): 5.27 V at 11.79 V and 5.94 V at
  13.3 V (above the recommended 5.5 V for 0.6 ns, below the absolute maximum of 6.5 V). The DC
  level is 4.31 V or less at 13.3 V.
- The tap makes trigger line 6 later by 10 ps to 99 ps.
- At 300 MHz the fit range is 20 ns. With the new U19 die at its slow corner and fast camera
  gates, D_measured is 21.6 ns to 23.7 ns, and the calibration stops with 'out of range'. At
  150 MHz (range 40 ns) all corners are in range.

**Limits.** Nothing is measured on hardware. The U26 input capacitance has no datasheet limits. The
edge time of the U19 output is an estimate; the peak voltage at U26 pin 2 depends on it. The model
has no clamp diode at the U26 input, no difference between the two U26 inputs, and no
channel-to-channel skew of U6.
