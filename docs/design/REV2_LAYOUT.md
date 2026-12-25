# PiEBV design: layout of the Rev 2 board (history)

**This page is not about the present board.** It keeps the copper, the positions and the checks of the
Rev 2 board before it was routed again (December 2026). For Rev 3 see [REROUTE.md](REROUTE.md) (copper) and
[LAYOUT.md](LAYOUT.md) (mechanics). The text "On Rev 3" on this page marks a difference.
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)
· [history](HISTORY.md)

**Contents:** [EuroCard mechanics](#eurocard-mechanics) · [Routing](#routing) ·
[Power islands (In2.Cu)](#power-islands-in2cu) ·
[Track data of the signal chains](#track-data-of-the-signal-chains) ·
[Series resistors at the camera headers](#series-resistors-at-the-camera-headers) ·
[Ground stitching and spacing](#ground-stitching-and-spacing) ·
[KiCad checks](#kicad-checks)

---

## EuroCard mechanics

The mounting holes, the long edges, the Hammond data and the positions of the Pico, TP3 and the BNCs are the
same on Rev 3 ([LAYOUT.md](LAYOUT.md#eurocard-mechanics)). These points were different:

- **Long edges (160 mm):** no parts within 2.5 mm in the text of that time. (On Rev 3 the pads of R70 start
  2.2 mm from the top edge.)
- **J17** (USB-C) was at the bottom of the **left** edge, face flush with the edge, 76.00 mm from the top
  edge. The right edge had only the three BNCs J7, J8 and J12.
- **Camera headers J1–J6:** 12 mm pitch.
- **Cable exits:** in an enclosure closed along the long edges, the camera harnesses and the J11
  E-stop wires must leave through an end panel. Two strips of the short edges have no connector
  (measured between courtyards): on the left edge, 31.8 mm between TP3 and J17 (38.8–70.6 mm below
  the top edge); on the right edge, the lowest 31.7 mm, below J12 (MH4 is in its bottom corner).
  J11 (47.5 mm below the top edge) is level with the left strip: run the E-stop pair straight left
  and mount the normally-closed switch in the left panel there, or pass its cable through a
  grommet. The camera ribbons rise from J1–J6 and go to a slot in either strip: J1 is 58 mm from the
  left edge, J6 31 mm from the right edge. A 10-way ribbon (1.27 mm pitch) is 12.7 mm wide, so the
  slot is one ribbon wide with the ribbons stacked flat; a harness with only the five used wires
  (pins 2, 3, 4, 5 and 7) makes a smaller bundle.

## Routing

- **Tracks on F.Cu and B.Cu only.** In1.Cu is a solid GND plane and In2.Cu holds the power islands.
  The Rev 1 board was
  autorouted with KiCadRoutingTools (github.com/drandyhaas/KiCadRoutingTools, commit 8759686,
  v0.23.8): 0.3 mm signals, 0.5 mm power, 0.6 mm buck switch node, 0.3 mm USB-C CC lines, 0.2 mm
  clearance. The Rev 2 build uses the same tool (same commit) for the camera lines only; all
  other copper is locked during that step.
- **Carried copper.** The hand-routed copper of the laser and External Sync Out output block (nets
  `CH1/2_GATED`, `CH1/2_DRIVE_RAW`, `CH1/2_DRIVE`, `CH1/2_OUT`, `CH1/2_TERM`,
  `EXT_SYNC_DRIVE_RAW`, `EXT_SYNC_DRIVE`, `EXT_SYNC_OUT` and `EXT_SYNC_TERM`, with their GND vias) and the exposed-pad thermal vias of U14 and U17 were kept unchanged. So were the hand-routed local paths of the parts that keep their original relative positions: the buck's input (C12 to U15 VIN and GND, 2.35 mm each), its SW node (U15 to L1 3.1 mm, with C13) and BST, and each decoupling capacitor of the camera buffers to its two ICs' supply pins (for example C2 to U3, 4.2 mm, no via). C11 sits beside U14's VHV pin (pin 1), 2.5 mm of track.
- **Laser pulse lanes, equal length.** A script drew `_PULSE_OUT_CH1` and `_PULSE_OUT_CH2`
  (0.3 mm, F.Cu) before routing and locked them. From the GPIO pin to U13's input, both channels are
  **66.16 mm** (CH1: 55.75 mm to U7, then 10.41 mm; CH2: 56.49 mm to U8, then 9.67 mm). The
  shorter lane has a small 45° bump. On the 126 mm board they were 86.32 and 81.74 mm, 4.6 mm
  apart. On Rev 3, R17 (the 4.7 kΩ pull-down of CH1) and R18 (that of CH2) are each on a branch
  of 1.80 mm at x = 190 mm, and the two lanes keep equal lengths. The lanes have no other
  branch: the 22 mm balance branch to R18 of Rev 2 is removed, because CH1 no longer has the
  branch to R19 and J10.
  Gaps of the Rev 2 board before the re-route, edge to edge on one layer (tracks and vias; pads
  where stated; zone fills not counted; `tools/eurocard/netgap.py`; not measured again for
  Rev 3): the two lanes are at least 2.24 mm apart; lane copper is at least
  21.70 mm from `PWM_1MHz` and `SYNC_N`; to the other nets:
  0.54 mm to `CLK_SEL` (a 0.9 mm parallel run of the CH2 lane at x 171.5–172.4, y
  64.3–65.2), 0.60 mm to the GND track from U7.3 (the pin next to the lane's pin U7.2), 0.63 mm
  to `LASER_EN` at U8.1, 0.95 mm to a
  `PIXRST_GATE` via, and 1.9 mm or more to every other net. At the pins the pin pitch sets the gap:
  0.22 mm from the U7.2 pad to a `LASER_EN` track, 0.30 mm between the U7/U8 pads, 0.84 mm
  between the J14 socket pads, and 3.91 mm from the CH2 lane to the J14.20 (`PWM_1MHz`) pad.
- **Camera lines, length-matched** (Rev 2). Each camera line has two parts: the routed line from
  the buffer output pad (U2, U6 or U4) to the pad of its series resistor (R52–R69), and a short
  F.Cu stub from the resistor to the header pin. The Rev 1 camera copper does not exist any more.
  Lengths from the buffer pad to the resistor pad, as KiCad's length tool measures (via length
  included):

  | Group | Buffer pad to resistor pad | Spread | Rev 1 spread | Stub, resistor to header pin |
  |---|---|---|---|---|
  | `Sync1..6` | 74.082 mm | 0.000 mm | 1.18 mm | 4.85 mm |
  | `Trigger1..6` | 43.584 mm | 0.000 mm | 2.47 mm | 9.77 mm |
  | `TDRSTN1..6` | 51.472 mm | 0.000 mm | 1.37 mm | 5.09 mm |

  The spread in each group is below 0.001 mm. The stubs are the same for all six headers. These are KiCad's readings:
  KiCad cuts each track at the pad outline. The track ends are at different points in the pads
  (as much as 0.9 mm from the pad centre), so the copper path from pad centre to pad centre can
  differ by about 1 mm (about 6 ps) in a group. KiCad's reading is the reference for the design
  (owner's decision). The router makes the board's standard via (0.6 mm pad, 0.3 mm hole). All
  20 camera vias are 0.6 mm with a 0.3 mm hole, so the board has one via size.
  `tools/rev2/viafix.py` stops the build if a camera via has another size. The match starts at the
  buffer output, not at its input: the input fan-outs (`SYNC_N` from U1.4, `TRIG_N` from U5.4 and
  `PIXRST_N` from U3.4, each to the six gate inputs of its hex buffer U2, U6 or U4) are not matched,
  and their branch lengths differ by 6–11 mm. On the 126 mm board the camera lines were not matched
  (Sync 28–71 mm, Trigger 21–56 mm, TDRSTN 20–41 mm). The build checks that the spread in each
  group is 0.1 mm or less, and that two parts of one camera line are at least 0.3 mm apart
  (`tools/eurocard/meander_check.js`). The item "Rev 2 build of the copper" below gives the
  steps. The gaps between the three groups were not measured again after the new routing.
- **Plane taps.** Each SMD GND and +5V pad that the carried hand copper does not already touch has
  its own short tap track to a via into In1 or In2, placed outward from the part body
  first. Rev 2 adds the taps of the new parts and of the other rails (table under
  [Power islands](#power-islands-in2cu)). The buck's GND link (C12.2 to U15.4) keeps its two hand vias, 1.74 and 1.90 mm from
  C12.2. +5V has only 19.26 mm of surface copper (14 segments); the In2 plane carries it.
- **Reference planes (F9).** F.Cu signals run over In1 GND and B.Cu signals over the In2 islands, both
  0.21 mm away. In Rev 2 every B.Cu camera track is over the +VCAM island,
  and `PWM_1MHz` crosses one island gap (+5V to +VCAM); see
  [Power islands](#power-islands-in2cu). On Rev 3 the trigger line `PWM_Trig` (60.7 mm) and the
  External Sync Out line `EXT_SYNC_GPIO` (119.3 mm) are on F.Cu above the GND plane In1, with no
  via, so they cross no island gap. The rest of this item is the Rev 1 analysis (In2 = one +5 V plane, Rev 1 camera copper). On B.Cu: Sync 413.9 mm, Trigger 15.9 mm (Trigger6), TDRSTN 249.8 mm, `PWM_1MHz`
  79.6 mm, the trigger net of Rev 1 and Rev 2 (`PWM_TRIG_TAP`) 70.2 mm, `PIXRST_GATE` 39.2 mm. Their return current flows in the +5 V
  plane; at a layer change it crosses to GND through the B.Cu GND pour over In2 (about 18.9 pF/cm²)
  and the In1–In2 core (about 3.7 pF/cm²). The discrete +5 V-to-GND capacitors are C4 and C5
  (224, 57.8 / 60.8) and C6 (214.5, 78.7). Decision: no extra GND return vias. The review's option
  (`route_planes.py --add-gnd-vias --gnd-via-distance 1.5` in the stitching step) would add 50 GND
  vias beside the signal vias on this routing, with no track change; the finding is low severity
  for these 1.8 V LVC lines (edges about 1–3 ns), so the verified copper is kept. Add the option
  if EMI measurements call for it, then run the build checks again.
- **Trigger and External Sync Out lines (Rev 3).** `PWM_Trig` (GP11 to U5 pin 2) is 60.7 mm on
  F.Cu, with no via, above the GND plane In1. The track goes between the two pins of J20. R9
  (4.7 kΩ, `PWM_Trig` to GND) is at the U5 input. `EXT_SYNC_GPIO` (GP9 to U19 pin 2) is 119.3 mm
  on F.Cu, with no via, above the GND plane In1; R77 (4.7 kΩ to GND) is 4.4 mm from U19 pin 2.
  `CLK_SEL` is on F.Cu below J20 (32.7 mm). The Rev 2 copper at J10 (the `PWM_TRIG_TAP` and
  `CH1_J10` tracks and vias) does not exist on Rev 3.
- **`PIXRST_GATE`** (Rev 2 board before the re-route). On B.Cu, from its via at (205, 52.4) to
  its via at (218.3, 86.1), it runs 45°, vertical at x 209.1, 45° (`simplify.py`). The router's
  1.8 mm 45° jog between two verticals (x 208.2 and x 210) is removed. The length is the same
  (39.21 mm on B.Cu) and the vias do not change. The vertical is 0.65 mm from the
  `LASER_EN_TAP` via at (208.0, 68.5), and 1.13 mm from the +5V tap via at (210.68, 67.05) (was
  0.23 mm).
- **Fan supply (U24, C37, C38, D7, J23).** The parts are in the bottom-left area of the board, below
  the USB-C power parts (U14, U15, L1), right of mounting hole MH3 and left of camera header J1.
  `tools/rev2/pcb_edit.py` places them (section "3a. fan supply"). Positions (board coordinates, mm):

  | Part | Position | Notes |
  |---|---|---|
  | U24 | (158.0, 124.9) | The tab (GND) has a solid connection to the top-layer GND pour and four GND vias. |
  | C37 | (146.7, 122.62) | input capacitor |
  | C38 | (146.7, 127.18) | output capacitor |
  | D7 | (150.1, 124.9) | Vertical, cathode up. Between the capacitors and the leads of U24. |
  | J23 | (166.5, 124.9) | Pin 1 (`+12V_FAN`) at the top, at (166.5, 124.9). Pin 2 (GND) below it, at (166.5, 127.44). |

  VBUS_PD comes from the C11 pad track on F.Cu. The `+12V_FAN` via to B.Cu is at
  (150.1, 124.9), below the body of D7, between its pads. `+12V_FAN` goes to J23 on B.Cu (16.4 mm,
  below U24, over the +5V island), because the GND edge-fence vias block the top-layer path.
  Silkscreen: `J23  FAN 12V`, `0.2 A MAX`, `+` beside pin 1 and `-` beside pin 2. The reference
  of D7 is not on the silkscreen. The camera
  routing and the camera line lengths did not change.
- **Totals (Rev 2):** 1468 track segments, 3007.8 mm of track (F.Cu 2091.0 mm, B.Cu 916.9 mm), 228 vias
  (`tools/rev2/stats.py`): GND 139, +5V 13, +3V3 7, +1V8 2, +VCAM 5, +12V 9, other nets 53. No two
  segments are identical. Copper fingerprint `2c12e2118b08f34c`. Rev 1: 1015 segments, 2489 mm, 173 vias.
- **Rev 2 build of the copper** (`tools/rev2/build.sh`). The steps, in order:
  1. `pcb_edit.py` removes the Rev 1 camera copper. It places the fan supply parts with their
     copper. It places R52–R69 with their stubs. It draws
     `Trigger3` itself (F.Cu, four teeth, 45.8 mm as drawn): the resistor of this line is about
     12 mm from its buffer pin, and the router cannot make the line longer.
  2. `uuidfix.py` gives the board file a fixed item order. pcbnew writes random item IDs, and the
     router result depends on the item order.
  3. KiCadRoutingTools (commit 8759686, the tool of the Rev 1 EuroCard build) routes the other 17
     camera lines from the buffer to the resistor. All other copper is locked. The lines are
     length-matched in each group. The router makes 0.6 mm vias with a 0.3 mm hole (via cost
     225). The net order was searched again for these vias (about 230 router trials in total).
  4. A check confirms that the router changed no other copper (92 other nets).
  5. `jogs.py` merges 59 router staircases on 13 nets: two steps in one direction become one
     step, so the track length is the same. The choice for each staircase is in
     `jog_choices.json`; `jogfit.py` fits that file to a new routing.
  6. `tidy.py` makes 2 hand edits: a kink on `+5V_PD`, and `+12V` at U19.
  7. `viafix.py` moves a camera track end that is within 0.2 mm of its via to the via centre
     (0 ends on this routing). It stops the build if a camera via is not 0.6 mm with a 0.3 mm
     hole. Then `trim.py` makes the lines of each group equal by KiCad's own length reading
     (three passes). It moves meander caps. A line with no meander gets one square bump.
     `Trigger3` is trimmed with the other lines (final length 43.584 mm).
  8. `spokes.py` adds 5 small pour cut-outs at header GND pins where a camera track leaves only
     one thermal spoke on F.Cu or B.Cu. These pins keep their full connection to the In1 GND
     plane.
  9. `uuidfix.py` runs again. Then the checks run: the DRC gate, the length check (limit 0.1 mm
     spread in each group), the meander check (0.3 mm) and the plane check.

  The build is repeatable: two runs gave the same router output.
- **Known residuals** (none is a DRC error):
  - Twelve staircases on camera lines stay as the router made them (`"skip"` in
    `jog_choices.json`: seven on `Sync2`, three on `Sync5`, two on `TDRSTN3`). `jogs.py` draws
    16 more staircases the other way (`"B"`). A merge at these
    places makes a DRC violation.
  - The segment density and the number of short segments were not measured again after the new
    camera routing.
  - Two GND vias carried from Rev 1 have their ring 0.20 mm from their own pad: U13.3 via
    (236.0, 60.935) and U19.3 via (241.9, 98.435) (hole edge 0.35 mm from the pad). The tap vias
    of the Rev 1 build are at least 0.25 mm from their pad; that 0.25 mm is the rule of the Rev 1
    tool `taps.py`, not a DRC rule. No DRC rule applies
    here: the board's clearance rules (netclass `Default` clearance 0.20 mm, `min_hole_clearance`
    0.20 mm) are checked only between different nets, and KiCad 10 checks no clearance between a
    via and a pad of the same net (test on a copy: the U13.3 via moved until its hole touched the
    pad, DRC still clean). Both vias are tented on both sides (board setup `tenting front / back`,
    no per-via override), so no via copper is open to solder next to the pad.

The +5V, GND and camera supply connections of that board:

In1.Cu and In2.Cu carry no tracks. Each rail has an island on In2.Cu, and the parts connect to
their island through vias (taps) beside their pads on the top layer; see
[Power islands](#power-islands-in2cu). The camera buffers also keep their Rev 1 supply tracks
(now `+VCAM`), in parallel with the +VCAM island.

## Power islands (In2.Cu)

In2.Cu is the power layer. Rev 1 had one +5 V plane. Rev 2 has one island for each rail, in a GND
fill. Parts connect to their island through a via beside the pad on the top layer (a tap), or
directly if the pad is a through-hole pad. The outlines are in `tools/rev2/pcb_edit.py` (section 4).

| Island | Where | Copper area | Taps | Parts on it |
|---|---|---|---|---|
| +5V | the left and centre of the board: Pico, bottom left (U16), the logic between the Pico and the output drivers | 6427 mm² | 13 vias, J15.2 | Pico VSYS, U16, U7, U8, U10, U9 (input), C4–C6, R2, R3, R36, TP5 |
| +3V3 | a band along the top edge from J15.5 to x = 265, wider under U21–U23. The tab at the J15.5 socket pad is 3.1 mm wide (x 141.0–144.1). | 1345 mm² | 7 vias, J15.5 | R24, R34, R70, U20 (VIN2, MODE), C24, U21–U23, TP6 |
| +1V8 | from the U9 output tap via, below U20, to a second via east of U20 | 24 mm² | 2 vias | U9 output, C7 and TP7 at the first via; U20 (VIN1) at the second via. +1V8 reaches U20 through the island, not through a top-layer track. |
| +VCAM | under U1–U6 and all camera lines down to J1–J6, with a 4.5 mm corridor up to U20 | 3134 mm² | 5 vias | U20 (VOUT), C23, R51, U1–U6, C1–C3, D1, TP8 |
| +12V | under U13 and U17, with a lobe down to C22 / U19 | 683 mm² | 7 vias | U13, U19, U17 output, C9, C10, C17, C21, C22, R12, R16, TP4 |
| GND | the rest of the layer (mainly the right side, under the output block) | 2974 mm² | – | – |

The areas and the tap counts are from `tools/rev2/plane_check.py` (`tools/rev2/work/final/plane.txt`
after a build).

- **Gaps.** Two islands are 0.5 mm apart. The GND fill stays 0.25 mm from the islands.
- **Fed by tracks, not by the plane:** the +12V supply of U18, C20 and R21 (the power-good
  window). Their two +12V vias, at (225.5, 82.4) and (221.4, 73.3), pass through the +5V island
  with clearance; `plane_check.py` lists them. With these two the board has 9 +12V vias.
- **Reference planes of B.Cu tracks** (`tools/rev2/plane_check.py`). B.Cu tracks have In2.Cu
  0.21 mm above them. Every B.Cu camera track (Sync, Trigger, TDRSTN)
  is over the +VCAM island: no camera line crosses a gap.
  `PWM_1MHz` crosses one gap at (195.0, 86.3), from +5V to +VCAM. `PIXRST_GATE` stays over +5V.
  On Rev 3, `PWM_Trig` and `EXT_SYNC_GPIO` have no B.Cu track: they are on F.Cu above the GND
  plane In1. `CH2_SENSE` runs over GND fill
  only. `SYNC_SENSE` crosses two island gaps, at (256.7, 86.8) and (260.0, 46.5). It carries the
  External Sync pulse to U23; the monostable input is not timing-critical. The other B.Cu
  tracks that change island carry DC or LED signals (`LASER_PWR_OK`, the D2 cathode link,
  `+12V`). The plane check tests the zone outlines. DRC (0 unconnected items) covers the fill
  connections.
- **Effect of a gap crossing** (`rev2_sim.py`, case 5). Over the gap the track impedance goes
  from 54 Ω to about 79 Ω (0.3 mm track) or from 41 Ω to 69 Ω (0.5 mm track) for about 1 mm,
  because the B.Cu GND fill beside the track and the In1 plane carry the return current there.
  The simulation gives a delay change of 2 ps or less and a waveform change of 11 mV or less at
  the receiver; with no GND fill beside the track the bound is 3 ps and 20 mV.
- **Mounting holes.** The 3 mm-radius copper keep-out around each M3 hole applies to all islands
  and to the GND fill.

## Track data of the signal chains

- **Sync.** `PWM_1MHz` was 83.7 mm of 0.5 mm track, nearly all on B.Cu, with 1 via. `PWM_1MHz` and `SYNC_N`
  stayed at least 21.70 mm from the laser pulse lanes. Gaps of
  `PWM_1MHz` (edge to edge on one layer, tracks and vias; `tools/eurocard/netgap.py`): 1.90 mm to
  `SYNC_N`, which carries the same 1 MHz sync; 0.232 mm to a GND via
  on In2.Cu at (194.84, 87.25), 0.888 mm to a +VCAM track (the buffer supply copper), 2.03 mm to a +5V via. Counting pads too:
  0.28 mm to U1's unused pin 1 (next to its input, pin 2), 0.872 mm to C1.1 (+VCAM), 1.58 mm from
  the J14.20 pad to a `PWM_Trig` track and 2.20 mm to J20.1 (`CLK_SEL_JMP`). The gaps from
  `PWM_1MHz` to the camera lines were not measured again after the new camera routing.
- **Output block.** From the 47 Ω resistor onward the two laser channels are mirror images about
  the line between the J7 and J8 centre pins. R6 and R7 are not symmetric about that line, so CH1's
  trace from R6 takes larger 45° corners to make up the difference: U13 to the 47 Ω resistor is
  19.593 mm on both channels, and so is every path on to the BNCs, in both modes. In the EuroCard
  re-layout the
  whole output block (U7, U8, U13, J7, J8, J12, U19, J18, J19, J21 and their resistors and
  capacitors) moved as one rigid block (moved, not turned), with its hand-routed copper unchanged,
  so these lengths are unchanged (U13 output to 47 Ω resistor 19.59 mm, 47 Ω resistor to BNC
  11.90 mm, on both channels).
- **J12.** `LASER_PWR_OK` had 88.2 mm of track on B.Cu.
- **Trigger lines.** 43.584 mm from U6 to the series resistors R58–R63, then 9.77 mm from each resistor to its
  header pin. On the 126 mm layout the lines arrived within up to 0.3 ns of each other.
- **Status LEDs.** The track to U23 was about 56 mm: 49.0 mm on B.Cu and 6.9 mm on F.Cu.
- **Supply.** The trace drop from U17 to U13 was a few mV on the 126 mm layout (not calculated again for the
  EuroCard routing).

## Series resistors at the camera headers

**Series resistors R52–R69 at the headers.** The resistors stand in the 2 mm gaps between the
courtyards of the camera headers, in one column for each gap. The column is at
x = (pin 1 of the header on its right) − 4.73 mm. In each column, from the top (board
coordinates, mm): the Trigger resistor of the header on the left (`Trigger(k−1)`) at y 108.0,
the TDRSTN resistor of the header on the right (`TDRSTN(k)`) at y 113.9, and its Sync resistor
(`Sync(k)`) at y 117.88. The stubs from the resistor to the header pin are on F.Cu and are the
same for all six headers: Sync 4.85 mm, TDRSTN 5.09 mm, Trigger 9.77 mm. The resistor references
are not on the silkscreen. For hand assembly, solder R52–R69 before the headers J1–J6: the
header bodies then stand on both sides of each resistor column.

## Ground stitching and spacing

- **Ground stitching:** edge-fence vias at 10 mm pitch (two gaps on the left edge where parts
  intrude), 1.5 mm in from the outline, plus a tap via at every SMD GND pad and at the pads of
  each power rail. 228 vias in total: GND 139, +5V 13, +3V3 7, +1V8 2, +VCAM 5, +12V 9, other nets 53
  (`tools/rev2/stats.py`). The Rev 1 EuroCard board had 173.
- **Plate width.** The SMD pads spanned 133.4 mm of the board's 160 mm width, so a plate of about 140 mm was
  enough. It is too small for Rev 3 ([LAYOUT.md](LAYOUT.md#hot-plate-assembly-stencil-and-spacing)).
- **Spacing for tweezers:** the Rev 1 layout put the parts at least 0.5 mm apart, courtyard to courtyard
  (pads at least 1 mm apart), with these exceptions. Five pairs in the carried output block stay as designed: U13–C9 and
  U19–C21 (0.03 mm, the VDD bypass capacitors right at the pins), and J18–R27, J19–R28 and J21–R32
  (0.23 mm). Two buck pairs keep their hand spacing for the shortest hot loop: C13–L1 (0.08 mm) and
  C12–U15 (0.36 mm). The parts around U17/U18 and C14/C15/U16 are spread out around their ICs.
  The Rev 2 additions (the status LED cells, the sense dividers, the resistor columns between
  the camera headers) are closer than 0.5 mm in places. The smallest courtyard gap is about
  0.15 mm (C31–C32). DRC shows no courtyard overlap.
- **Silkscreen.** The write-in field `J12-TRIG OFFSET (MEASURED)` and the J10 texts were on Rev 2 only.

## KiCad checks

**Re-running the checks.** `bash tools/rev2/build.sh` makes the board again and runs all checks. It needs KiCad 10 with its Python (with `shapely`), Node, and KiCadRoutingTools at commit 8759686 (set `KRT_DIR` and `KRT_PY`; setup as in `tools/eurocard/README.md`). DRC alone: from Pcbnew, or
`kicad-cli pcb drc --schematic-parity --refill-zones PiEBV_Pico.kicad_pcb`.

**Current state:** the DRC command above prints `Found 1 violations`, `Found 0 unconnected items`:
the one violation is a warning, `lib_footprint_mismatch` on U14 (its paste "H", review F21,
see [Hot-plate assembly](LAYOUT.md#hot-plate-assembly-stencil-and-spacing)). There are no errors; the build's gate (`tools/eurocard/drc_gate.py`) counts non-warning
violations and unconnected items only and fails the build on any (`tools/rev2/build.sh` uses the same gate). ERC 0 violations. **Do not run
"Update Footprint from Library" on U14:** it puts back the library's exposed-pad paste window,
which covers both 0.3 mm via holes in the pad (100 % of each hole), so solder paste would flow
into the vias; the F21 edit in `tools/eurocard/finish.py` exists to remove that window. The
schematic-parity check also reports 225 *warnings*, none of them electrical:
- 199 net-name mismatches: board net names lack the `/` root-sheet prefix the schematic gives local
  labels (`TDRSTN1` vs `/TDRSTN1`, same connections), and unused J14/J15 socket pads carry no net
  instead of `unconnected-(…)`;
- 22 field mismatches: `Datasheet`/`Description` text differs between schematic and board;
- 4 extra footprints: MH1–MH4 exist only on the board, by design (U11, the Pico, is marked
  not-on-board in the schematic).

A pad-by-pad net comparison with the prefix stripped matches exactly.

(U14 has a footprint of its own in the project library since the re-route, and Rev 3 gives no warning.)
