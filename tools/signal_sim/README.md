# Signal simulation of the timing nets

Transmission-line simulation of the PiEBV trigger, laser and External Sync Out nets. It uses the
routed geometry from `PiEBV_Pico.kicad_pcb` and datasheet device values. It calculates:

- the CH1-to-CH2 skew at U7/U8 and at J7/J8, for each J10 position, with and without R19;
- the delay from the GP11 edge to J12 and to the camera trigger pins (J1-J6 pin 4), and the
  J12-minus-camera offset at the min / typ / max corners;
- the J7/J8 and J12 levels, overshoot and settling, in both output modes;
- the power in R30, R31 and R32 (a check of the values in Hardware.md);
- the effect of a different U19 driver, of the GP11 drive strength and slew rate, and of a
  separate GPIO for U19 (option d).

Run it again after a change to the routing of these nets, to a part in these chains, or to a
value in `devices.json`. The last results are in `results.md`.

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
| `rev3_sim.py` | The Rev 3 cases (see [Rev 3 cases](#rev-3-cases)). Uses the models of `signal_sim.py`, `geometry_rev3.json` and the block `rev3` of `devices.json`. Writes `results_rev3.md` and `results_rev3.json`. |
| `geometry_rev3.json` | Input of `rev3_sim.py`. The routed geometry of the Rev 3 board, made by `extract_geometry.py`. |

## Run

Use KiCad 10's Python. It contains numpy and `pcbnew`. The tools need no other packages.
On Linux, use `python3` with numpy, KiCad's `pcbnew` module and the shared ngspice library
(`libngspice.so.0`, Debian / Ubuntu package `libngspice0`; `NGSPICE_LIB` sets another path). The
Linux run gives the same `results.md` as the Windows run (checked on the Rev 1 geometry: only the
run time in the header line differs).

```
cd tools/signal_sim
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" signal_sim.py
```

```
python3 signal_sim.py
python3 rev2_sim.py
python3 rev3_sim.py
```

The run takes about 1.5 to 4 min (169 ngspice runs); `rev2_sim.py` takes about 1 min (154 runs); `rev3_sim.py` takes about 1 min (117 runs). The script prints `results.md` and then the number
of runs and the time. Set `KICAD_BIN` to use a KiCad `bin` folder in a different location. If ngspice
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

**Re-routed board (branch `pcb-reroute`).** The net names of that board start with `/`; the
script removes it. `PIEBV_BOARD` and `PIEBV_GEOMETRY` set a different board file and output file.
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
corners of Hardware.md "Amplitude budget". The J12-minus-camera offset takes the corners of the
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

| Case | Question | Result (see `results_rev3.md` for the tables) |
|---|---|---|
| 1 | CH1-to-CH2 skew at U7.2 / U8.2 and at J7 / J8, against Rev 2 with J10 on 2-3 | 4 mA slow, all GPIO corners, both edges, AHCT threshold band: -0.026 to -0.017 ns at U7 / U8 (Rev 2: -0.021 to -0.001 ns) and 0.002 to 0.012 ns at J7 / J8 (Rev 2: 0.006 to 0.017 ns). |
| 2 | GP11 edge to the camera trigger at J1-J6 pin 4 | Mean of J1-J6, rise, min / typ / max: 6.40 / 10.46 / 18.68 ns at `+VCAM` 1.8 V and 5.23 / 7.85 / 10.72 ns at 3.3 V. Largest J1-J6 spread 0.24 ns. |
| 3 | GP9 edge to J12 | New die, rise, min / typ / max: 9.96 / 21.20 / 32.51 ns (50 ohm mode), 10.48 / 21.92 / 33.27 ns (Hi-Z mode). Older die, 50 ohm mode: 9.92 / 17.30 / 28.56 ns. |
| 4 | J12 minus camera trigger with shift 0, the best shift and the residual | Offsets from -9.38 ns to +27.59 ns (both `+VCAM` settings, both dies, both J21 modes, both edges). New die, 50 ohm mode, 1.8 V, rise: -8.24 / 10.74 / 25.71 ns. 150 MHz: shifts -4 to +1 cycles, residual 3.32 ns or less. 300 MHz: shifts -8 to +3 cycles, residual 1.62 ns or less. Every offset rounds to a shift of 8 cycles or less at both clocks. At 300 MHz the largest offset uses all 8 cycles, with a margin of 0.74 ns to the limit of 8.5 cycles (28.33 ns). With the GPIO on the Table 1683 floor (not one of these corners) the largest offset is 30.87 ns, which needs -9 cycles at 300 MHz. |
| 5 | Overshoot and ring-back at U5.2, U19.2 and the GP9 / GP11 pads | 4 mA slow: pads -0.33 V to 3.51 V (limit 3.8 V), U5.2 -0.45 V to 3.70 V, U19.2 -0.87 V to 3.79 V. No ring-back enters a threshold band. No limit is exceeded. 8 mA fast and 12 mA fast exceed 3.8 V at the pads. |
| 6 | Crosstalk from `EXT_SYNC_GPIO` to `_PULSE_OUT_CH2` (4.0 mm parallel on F.Cu, 0.50 mm centre to centre) | Hand estimate, not a simulation: 35 mV or less at U8.2 and 31 ps or less on a CH2 edge (4 mA slow). With the close passes beside the J14.16 pad and the U8.2 pad: 51 mV or less in total on `_PULSE_OUT_CH2`; 3 mV or less on `_PULSE_OUT_CH1` (J14.17 pad). |

**Offsets.** Case 4 pairs the corners as the offset table of `results.md` does: the two paths share
the GPIO corner, and the device corners are independent (min = J12 fast with cameras slow). One
board has one offset. Measure it and set `EXTSYNCOFFSET`. One shift moves both edges; the rise and
fall offsets differ by 1.5 ns or less.

**Crosstalk.** The model has no coupled lines. Case 6 uses the rule k = 1 / (1 + (D / H)^2) (H. Johnson,
High-Speed Digital Design, chapter 5) with the stackup of `geometry_rev3.json`, the track positions
of the board file (`rev3.xtalk` in `devices.json`) and the simulated GP9 pad waveform. It is an upper
estimate, not checked by a field solve or a measurement.

**Estimates.** `rev3_sim.py` adds no device estimates. R9, R17, R18 and R77 (4.7 kohm) are the values on the Rev 3 board (block `rev3` of `devices.json`; `board_parts` keeps the 10 kohm of Rev 1 and Rev 2). The
3.3 V camera gate values are the estimates of `rev2.gates_3v3`.
