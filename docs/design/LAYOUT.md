# PiEBV design: layout and mechanics

This page gives the board images, the stackup, the finish, the footprints, the assembly data and the
mechanics of the Rev 4 board. The routed copper (lengths, vias, power islands) is in
[REROUTE.md](REROUTE.md). The layout of the Rev 2 board is in [REV2_LAYOUT.md](REV2_LAYOUT.md).
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Contents:** [Board images](#board-images) · [Board data](#board-data) ·
[Layers and stackup](#layers-and-stackup) · [Finish and footprints](#finish-and-footprints) ·
[BNC part and housing](#bnc-part-and-housing) ·
[Vias, impedance, keep-outs and silkscreen](#vias-impedance-keep-outs-and-silkscreen) ·
[Hot-plate assembly: stencil and spacing](#hot-plate-assembly-stencil-and-spacing) ·
[EuroCard mechanics](#eurocard-mechanics) ·
[Series resistors at the camera headers](#series-resistors-at-the-camera-headers) ·
[Footprint variants and KiCad checks](#footprint-variants-and-kicad-checks)

---

## Board images

The images show the Rev 3 board and must be regenerated for Rev 4. They are made by `tools/rev2/images.sh` and `tools/rev2/svg2png.js` from
`PiEBV_Pico.kicad_pcb`.

**3-D render**

![3-D render of the board](../img/render_3d.png)

**Bottom view (3-D render)**

![Bottom view](../img/render_bottom.png)

**Layer 1, F.Cu (top): parts, signals, GND fill**

![F.Cu](../img/layer_1_F_Cu.png)

**Layer 2, In1.Cu: GND plane**

![In1.Cu](../img/layer_2_In1_Cu.png)

**Layer 3, In2.Cu: power islands in a GND fill**

![In2.Cu](../img/layer_3_In2_Cu.png)

**In2.Cu power islands (colour map) with the plane vias and the part outlines**

![In2 power islands](../img/in2_islands.png)

**Layer 4, B.Cu (bottom): signals, GND fill**

![B.Cu](../img/layer_4_B_Cu.png)

The top view and the image with the part positions are in
[Board views](../../Hardware.md#board-views) of the hardware reference.

## Board data

| | |
|---|---|
| Rails | **+VCAM** (camera signals: 1.8 V, or 3.3 V with J22 fitted) · 1.8 V (U9, to U20) · 3.3 V (Pico 3V3_OUT: R24, R34, R70, U20, U21–U23) · 5 V (logic, Pico VSYS) · **12 V** (11.8 V, output drivers U13 and U19, from J17 through the VBUS gate) · **+12V_FAN** (12 V, fan header J23, from U24, from J17 through the VBUS gate) |
| Design rules | 0.2 mm clearance, 0.2 mm track, 0.6/0.3 mm via, 0.5 mm copper-to-edge |
| Parts | 175 placed parts (156 SMD, 19 through-hole), 6 bare test pads, 4 unplated mounting holes (185 footprints) |
| Stackup | symmetric 1.6 mm, JLCPCB standard 4-layer `JLC04161H-7628`; see [Layers and stackup](#layers-and-stackup) |
| Finish | **lead-free HASL** (`HAL lead-free`) |
| Finest pitch | 0.5 mm (U20, TPS2116, SOT-583-8), pads 0.3 mm wide. No BGA and no leadless part. |

The fabricated board is **160.0 × 100.0 mm**, a EuroCard. The gerber job file reports 160.1 × 100.1 mm,
because the outline's extents include its 0.1 mm line width. (Before the EuroCard re-layout the board was
126 × 126 mm, with the same stackup, design rules, parts, footprints and netlist.)

## Layers and stackup

| Layer | Use |
|---|---|
| F.Cu (top) | signals + ground fill |
| In1.Cu | solid ground plane |
| In2.Cu | power islands (+5V, +3V3, +VCAM, +12V, VBUS_SW) in a GND fill |
| B.Cu (bottom) | signals + ground fill |

In1.Cu and In2.Cu carry no tracks. Each of the five rails has an island on In2.Cu, and the parts connect to
their island through vias beside their pads on the top layer
([Power islands](REROUTE.md#power-islands-in2cu)). +1V8 has no island: it is a track.

**Stackup** (symmetric 1.6 mm, matching JLCPCB's standard 4-layer `JLC04161H-7628`):

| | Type | Thickness |
|---|---|---|
| F.Mask | solder mask | 0.010 mm |
| **F.Cu** | copper, 1 oz | 0.035 mm |
| dielectric 1 | prepreg, FR4 εr 4.5 | 0.2104 mm |
| **In1.Cu** | copper, ½ oz | 0.0152 mm |
| dielectric 2 | core, FR4 εr 4.5 | 1.065 mm |
| **In2.Cu** | copper, ½ oz | 0.0152 mm |
| dielectric 3 | prepreg, FR4 εr 4.5 | 0.2104 mm |
| **B.Cu** | copper, 1 oz | 0.035 mm |
| B.Mask | solder mask | 0.010 mm |

Total 1.586 mm of copper and dielectric, 1.606 mm with the mask: a nominal 1.6 mm board. Confirm
these numbers against what your fabricator actually presses.

## Finish and footprints

**Finish: lead-free HASL** (`HAL lead-free`). It is RoHS compliant and the cheapest compliant finish
at most quick-turn fabs, only slightly dearer than leaded HASL and far cheaper than ENIG. It arrives
pre-tinned, tolerates rework better than OSP (whose coating degrades with repeated heating), and
solders with either leaded or lead-free solder.

The finest pitch is U20 (TPS2116, SOT-583-8): 0.5 mm, pads 0.3 mm wide. U16 (SC-70-6), U17
(LT3065, MSOP-12 with an exposed pad) and U21–U23 (SSOP-8) have 0.65 mm.
J17 is a 6-pin power-only USB-C receptacle: pads 0.7–0.9 mm wide with gaps of 0.27–0.38 mm (the two
smallest, 0.27 mm, are B9–A5 and B5–A9). There
is no BGA and no leadless part: every IC has gull-wing leads, so the board can also be assembled by
hand. Only the exposed pads of U14 and U17 need hot air or a hot plate (see
[Hot-plate assembly](../MANUFACTURING.md#hot-plate-assembly)): their GND vias are tented
like all the others, so solder cannot be fed through them from the back. The HASL surface is
uneven enough that J17 is worth inspecting for solder bridges
(see [first-board check 5](../FIRST_BOARD_CHECKS.md#check-5-solder-bridges)). All 0805, 1206 and 2512 passives and the
SOT-23-5 parts U1, U3, U5, U7, U8, U10 and U26 and the LEDs D1–D6 use `_HandSolder`/`_HandSoldering` footprints.
The other SMD parts use standard footprints: U9 (SOT-23-5), U15 (TSOT-23-6), U18 (SOT-23-6), U17 (MSOP-12),
the SOICs (U2, U4, U6, U13, U19), Q1–Q3 and U25 (SOT-23), D7 (SOD-123) and L1. U14, U16, U24 and J17 have the
footprints that [Land patterns](PARTS.md#land-patterns) and
[Footprint variants](#footprint-variants-and-kicad-checks) describe. The tab of U24 is a large
pad with a solid connection to the GND pour: it needs more heat than the other pads.

## BNC part and housing

- Part: Kinghelm KH-BNC50-3511 (50 Ω, right angle; LCSC C2837587), footprint `PiEBV_Local:BNC_Kinghelm_KH-BNC50-3511_Horizontal`: the Amphenol B6252HB-NPP3G-50 pad pattern, which the Kinghelm drawing matches within 0.04 mm (its 3D model is the Amphenol body).
- **Never fit the 75 Ω KH-BNC75-3511.**
- The posts sit in a plastic housing and the shell reaches GND through one lead, so use the panel nuts in an enclosure.
- The housing front is 0.32 mm behind the right board edge. With the panel against the board edge, the nut would pull each BNC forward by that gap and load its solder joints. Fit a 0.3 mm shim washer on each barrel, between the housing front and the panel, before you tighten the nut.
- The barrels stand 20.58 mm past the board edge (Kinghelm drawing; "about 20.6 mm" on the other pages).
- The holes of the board and the loose-part test are in [PARTS.md](PARTS.md#other-part-choices).

## Vias, impedance, keep-outs and silkscreen

- **No vias inside SMD pads,** apart from the two thermal vias in each of U14's and U17's exposed
  GND pads, which is normal practice. Every other via drill is at least 0.2 mm from any SMD pad
  edge, so the standard **tented** via option is correct, and filled-and-capped via-in-pad (a paid
  option on 4-layer boards) is not needed. On the JLC order form choose *Tented*, not *Plugged*.
- **No controlled impedance is needed.** The longest critical run (U13 to J7/J8 through the output-mode
  block, ~50 mm, Z0 ≈ 55 Ω) is electrically short compared with the driver's edges. The camera lines are
  58.6–102.5 mm from the buffer output to the series resistor, equal in each group, and 4.9–7.0 mm from the
  resistor to the header ([Camera lines](REROUTE.md#camera-lines)). Order *Impedance control: No*.
- **Copper keep-outs:** zone copper stays 0.5 mm from the board edge on all four layers, and a
  3 mm-radius keep-out keeps all copper (including the In2 islands) away from each M3 hole, so a
  metal screw or standoff can't touch a plane in the hole wall. Zone copper goes to 0.5 mm from the
  160 mm edges also, under solder mask.
- **Ground vias.** Each SMD GND pad and each pad of a power rail has its own via. The board has 249 vias:
  GND 117, +5V 16, +3V3 18, +VCAM 17, +12V 15, other nets 66 (+1V8 has no via: it is a track on one layer).
  Rev 3 has no row of GND vias along the board edges; the Rev 2 board had one
  ([REV2_LAYOUT.md](REV2_LAYOUT.md#ground-stitching-and-spacing)).
- **Silkscreen** shows the Pico outline, the `CONTROL / PROGRAM` and `POWER ONLY` port labels, and a
  pin-1 mark (a module fitted the other way round would put the board's +5 V on one of its GPIO
  pins). J11, J18, J19, J20 and J21 are labelled as described in the [hardware reference](../../Hardware.md).
  It also has the LED names (`12V OK`, `ARMED`, `3V3`, `L1`, `L2`, `SYNC`), `J22` with
  `CAMERA I/O LEVEL (J22)` / `OPEN = 1V8  IDS` / `SHUNT = 3V3  EVK4`, the rail names at TP4–TP9, the fan
  header text `J23  FAN 12V` / `0.2 A MAX` with `+` beside pin 1 and `-` beside pin 2, and `PiEBV Rev 4`.
  The reference designators of the parts that Rev 2 added (R52–R69 included) are on F.Fab only, not on the
  silkscreen, except U9, C6, C7 and U24. All silkscreen text is 1.0 mm high.
- **Label positions.** `CONTROL / PROGRAM — PICO MICRO-USB` is above the Pico, near the left edge.
  `POWER ONLY — USB-C PD 15 V` is left of J17, on the right side of the board.

## Hot-plate assembly: stencil and spacing

The procedure is in [Manufacturing](../MANUFACTURING.md#hot-plate-assembly). The data behind it:

- **Plate size.** All SMD parts are on the top side. Their pads span 146.6 × 94.5 mm of the board, so the plate
  must be about 150 mm wide or more (e.g. a 200 × 200 mm plate).
- **Order:** apply paste and place all SMD parts, reflow on the plate, then hand-solder every
  through-hole part (sockets, headers, BNCs and J17's shell legs) with an iron. There are no parts on
  the bottom side, so the board lies flat on the plate. The exposed pads of U14 and U17 reflow on the
  plate; this flow needs no hot air. The tab of U24 (TO-252) is a large pad with a solid connection
  to the top-layer GND pour and four GND vias: with an iron, it needs more heat than the other pads. If you solder with an iron only, solder R52–R69 before the
  camera headers J1–J6: the header bodies then stand on both sides of each resistor column.
- **Paste: use a stencil.** U20 has 0.5 mm pitch (SOT-583, pads 0.3 mm wide). U16 and U17 have 0.65 mm pitch (pads 0.35 and 0.40 mm wide, so gaps of
  0.30 and 0.25 mm), and J17's pads are as little as 0.27 mm apart. Paste from a syringe is hard to meter
  for these gaps. Order a steel stencil, 0.12 mm thick, cut from
  `fab/gerbers/PiEBV_Pico-F_Paste.gbr` (apertures equal to the pads; at 0.12 mm every U16/U17 lead
  aperture has an area ratio of 1.09 or more, above the 0.66 minimum of IPC-7525; the area ratio of the U20 apertures was not calculated), and use type 4
  paste. Print the whole board in one pass. The exposed pads get reduced paste so that solder does not
  wick into their thermal vias: U14's paste is an "H" that keeps its two via holes clear,
  and U17's is four small windows (they still cover about 35 % of its via holes).
  Without a stencil, dispense paste only on the exposed pads of U14 and U17 and on the coarser
  parts, reflow, then drag-solder the U16, U17, U20 and J17 leads with an iron and flux, and remove
  bridges with braid.
- **Spacing for tweezers.** Smallest courtyard gaps, read from `PiEBV_Pico.kicad_pcb`: R20–R82 0.02 mm;
  R82–C44 and R82–C45 0.03 mm; C44–C45 0.04 mm; U26–R78 0.07 mm; R52–R69 to J1–J6 0.10 mm; C9–U13 and
  C21–U19 0.12 mm (the VDD bypass capacitors right at the pins); C31–C32 0.14 mm; C13–L1 0.17 mm;
  J18–R27 0.31 mm; C12–U15 0.45 mm (the short hot loop of the buck). DRC shows no courtyard overlap.
- **Thermal relief** on the plane-connected pads (0.5 mm gap, 0.5 mm spokes), so you can
  hand-solder the through-hole GND pins. Exceptions: pins 1 and 4 (GND) of U21, U22 and U23 and the
  tab (GND) of U24 have a solid zone connection.

## EuroCard mechanics

Positions are as seen from the top side, with the board landscape (160 mm wide, 100 mm tall). The table of the
cut-outs and the data for the user are in
[Mechanical data and enclosure](../../Hardware.md#mechanical-data-and-enclosure). This section adds the reasons
and the details.

- **Long edges (160 mm):** the card-guide border of IEC 60297-3 is 2.5 mm. One part is in it: the pads of R70
  (225.7, 32.9) start 2.2 mm from the top edge. All other pads are 3.1 mm or more from the long edges. The
  border also suits extruded enclosures whose slots take the 160 mm edges, such as the Hammond
  1455N1601. Zone copper still goes to 0.5 mm from these edges, under solder mask.
- **All external connectors are on the two short (100 mm) edges:**
  - left edge: the Pico 2 W's micro-USB (`CONTROL / PROGRAM`) at the top, its receptacle face
    0.285 mm past the edge (x 129.715; the module and receptacle outlines are on F.Fab), and TP3 (1 MHz
    scope header, right-angle) below the Pico, its pins pointing at the left edge and ending 0.96 mm
    inside it (reach it from above);
  - right edge: the BNCs J7 (Laser 1), J8 (Laser 2) and J12 (External Sync Out), top to bottom, then J17
    (USB-C PD power input), face flush with the edge, centre 79.50 mm from the top edge.
- **Height of the Pico:** about 13 mm above the board (8.5 mm socket + 2.5 mm header spacer + module).
- **Camera headers J1–J6:** one row along the bottom of the board, 15 mm pitch (pin 1 at x 143 to 218), vertical
  2×5 IDC with the ribbons going up. They are not on an edge.
- **Cable exits:** in an enclosure closed along the long edges, the camera harnesses and the J11
  E-stop wires must leave through an end panel. The left edge has no connector from 38.8 mm below the top
  edge down to MH3 in the corner. J11 (47.5 mm below the top edge) is level with this area: run the E-stop
  pair straight left and mount the normally-closed switch in the left panel there, or pass its cable through a
  grommet. The camera ribbons rise from J1–J6: the courtyard of J1 is 9.3 mm from the left edge and that of J6
  65.8 mm from the right edge. A 10-way ribbon (1.27 mm pitch) is 12.7 mm wide, so the slot is one ribbon wide
  with the ribbons stacked flat; a harness with only the five used wires (pins 2, 3, 4, 5 and 7) makes a
  smaller bundle.
- **MH1–MH4:** M3, unplated, in the corners, 4 mm in from the 100 mm edges and 6 mm in from the
  160 mm edges: centres 152 × 88 mm apart. The output block (BNCs, switches, resistors, U7/U8/U13/U19) sits low enough that an M3
  washer (7 mm) at MH2 clears the J7 BNC body. In card guides or the 1455N1601 slots, leave the
  holes empty (no screw, nut, washer or standoff): a 7 mm washer reaches the 2.5 mm guide border.
- **Hammond 1455N1601** (values from the Hammond drawing; confirm them on a sample): 11 board slots
  (2.0 mm wide, 3.5 mm pitch), slot span 100.00 ± 0.51 mm, length 160.00 ± 0.50 mm, so the nominal
  clearance to the board is zero: measure the extrusion before ordering, and dress the long edges
  by no more than 0.2 mm (the plane edges are 0.5 mm in). Use the lowest or the second
  slot: about 41.8 or 38.3 mm above the board top. Below the board, the corner rails reach about
  6.4 mm in from each long edge; the bottom side has no parts, but MH1–MH4 and the solder joints of J22 pin 1 (4.45 mm from the top edge) and
  J23 pin 1 (5.65 mm from the bottom edge) are in that strip. Make sure that the rail does not touch them.
  The end-bezel window is 97.1 × 48.7 mm; compare it with the cut-out table.
- **End-panel cut-outs.** Size each USB cut-out for the cable plug's overmould, not for the receptacle: J17 is
  flush and the Pico receptacle is only 0.285 mm proud, so a panel of normal thickness otherwise stops the
  plug before it seats (USB-C overmould up to 12.35 × 6.5 mm; measure the micro-USB cable). The right
  panel is seen from outside: mirror the drawing if it is drawn from the inside.
- **Keep-out under the Pico.** The module body lies over the two sockets. Nothing may be placed there, so that
  the port can be reached through an enclosure wall.

## Series resistors at the camera headers

R52–R69 stand in the 5 mm gaps between the courtyards of the camera headers (2 mm gaps at the 12 mm pitch of
Rev 2). For header *k* with pin 1 at x = X (143 + 15 × (k − 1) mm), in board coordinates:

| Resistor of header *k* | Position | Track to the header pin (F.Cu) |
|---|---|---|
| `TDRSTN(k)` (R64–R69) | X − 4.73 mm, y 113.9, left of the header | 5.086 mm |
| `Sync(k)` (R52–R57) | X − 4.73 mm, y 117.88, left of the header | 4.854 mm |
| `Trigger(k)` (R58–R63) | X + 7.27 mm, y 108.0, right of the header | 6.999 mm |

The tracks are the same for all six headers. The resistor references are not on the silkscreen. For hand
assembly, solder R52–R69 before the headers J1–J6: the header bodies then stand beside the resistor columns.

## Footprint variants and KiCad checks

**The `*_EdgeTrim` footprints.** J17's face is flush with the right edge, so its stock silkscreen
outline runs off the board and trips `silk_edge_clearance`. TP3 overhung the edge until it moved
in (review F13); its pins now end 0.96 mm inside the edge, and it keeps its variant, whose
silkscreen stops at the plastic body (the stock outline also follows the pins). The variants
in `libs/PiEBV_Local.pretty/` are the stock footprints with that off-board silkscreen clipped:
**identical part, identical pads, silkscreen only** (J17's variant also stops its side marks
short of the front shell-leg pads). Order the standard parts; the placement file
carries the stock package names for that reason. To trim the silkscreen on another overhanging
connector, make a variant the same way rather than editing the footprint on the board, or you will
trade a `silk_edge_clearance` warning for a `lib_footprint_mismatch` one.

**Running the checks.** DRC: from Pcbnew, or
`kicad-cli pcb drc --severity-all --schematic-parity --refill-zones PiEBV_Pico.kicad_pcb`. ERC:
`kicad-cli sch erc --severity-all --format json PiEBV_Pico.kicad_sch`. Both give 0 violations; DRC also gives
0 unconnected items and 0 parity differences. The ERC JSON reports every coordinate and
length at 1/100 of the true mm value despite declaring `"coordinate_units": "mm"`: multiply by 100.
The checks of the copper (lengths, planes, parallel runs) are in
[How the board was made](REROUTE.md#how-the-board-was-made).

**Do not run "Update Footprint from Library" on U14 with the stock KiCad footprint.** The stock footprint has an
exposed-pad paste window that covers both 0.3 mm via holes in the pad (100 % of each hole), so solder paste
would flow into the vias. U14 uses the project footprint
`PiEBV_Local:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm_PasteSplit`, whose paste is clear of the holes.

**Take care with "Update PCB from Schematic".** U11 (the Pico) is marked *not on board* and *not in BOM*, so a
sync won't try to place a Pico footprint. MH1–MH4 exist only on the board, by design. Review the change list
before you accept it. (On the Rev 2 board the net names made this list long:
[REV2_LAYOUT.md](REV2_LAYOUT.md#kicad-checks).)
