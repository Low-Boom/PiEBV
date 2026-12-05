# PiEBV — JLCPCB order checklist (full assembly)

**Board revision 3 (2026-12-04).** Rev 3 is the re-routed Rev 2 board without the trigger jumper
J10 and the resistor R19, and with the new resistor R77 (4.7 kΩ 0805). The pull-downs R9, R17, R18 and R77 are 4.7 kΩ (C17673, the BOM line of R23). The
silkscreen shows `PiEBV Rev 3`. The items that came with Rev 2 are marked "Rev 2". Before an
order, do the three Rev 2 actions under [Rev 2: do before ordering](#rev-2-do-before-ordering).

## Re-routed board (2026-12-04): read this first

The board was placed and routed again (`docs/design/REROUTE.md`). All files in `fab/` are those of
the re-routed board. Where this section and a later section disagree, this section is correct.

**What is different for an order**

- **Positions.** The power input group is now at the bottom right: J17 (USB-C) is on the right
  board edge below the BNC J12, with U14, the buck (U15, L1) and the fan supply (U24, D7, J23)
  near it. The camera headers J1–J6 are at 15 mm pitch from the bottom left. 49 parts moved. The
  Pico sockets, TP3, the BNCs, the LEDs and all parts at the top did not move.
- **New parts (12):** the VBUS gate Q3, U25, R71–R76, C39, and the capacitors C40, C41 (at U16)
  and C42 (at U10).
- **Rev 3:** J10 and R19 are removed, and R77 is new. The firmware selects the camera trigger
  source and drives External Sync Out (J12) from GP9 (`docs/design/REROUTE.md`, section Rev 3).
- **Rev 3, J12 self-calibration:** U26, R78–R82 and C43–C46 are new (10 parts, one new BOM
  line: U26). See `Hardware.md`, section J12 self-calibration.
- **Files:** JLC BOM 60 lines (the header line and 59 part lines), placement file 175 part rows.
  `tools/jlc_cpl` read JLC's footprint of all 175 parts on this board.

**New BOM lines** (part class and stock from the JLCPCB parts library on 2026-12-04)

| Ref | Part | LCSC | Class | JLCPCB stock | Notes |
|---|---|---|---|---|---|
| Q3 | AOS AO3401A, SOT-23 | C15127 | basic | 1 365 399 | Switch of the VBUS gate. |
| U25 | TI TL431BIDBZR, SOT-23 | C41283 | extended | 67 924 | Threshold of the VBUS gate. TI part in the DBZ package only: pin 1 = cathode, pin 2 = reference, pin 3 = anode. Parts of other makers can have another pin assignment. |
| R71 | 10 kΩ 0.1 % 0805, Yageo RT0805BRD0710KL | C110775 | extended | 434 550 | 0.1 % part: do not substitute a 1 % part. |
| R72 | 2.32 kΩ 0.1 % 0805, RESI PTFR0805B2K32N9 | C5382609 | extended | 20 949 | 0.1 % part. The Yageo part C865372 had no stock. |
| R73, R74 | 6.8 kΩ 1 % 0805 | C17772 | basic | 440 579 | |
| R75 | 330 kΩ 1 % 0805 | C17629 | extended, preferred | 185 283 | |
| R76, C39–C42 | on the lines of the same values | C149504, C28323, C49678 | basic | – | 100 kΩ, 1 µF 50 V, 0.1 µF 50 V |
| U26 | TI SN74LVC1G86DBVR, SOT-23-5 | C402161 | **not checked** | **not checked** | XOR gate of the J12 self-calibration. The LCSC shop showed stock on 2026-12-04. The JLCPCB class and assembly stock were not read: check them before the order. `tools/jlc_cpl` set its rotation (correction 180°, pad fit 0.060 mm). |
| R78–R82, C43–C46 | on the lines of the same values | C17818, C17414, C17673, C17714, C49678, C1792 | – | – | 750 Ω, 10 kΩ (R79, R81), 4.7 kΩ (R80), 47 Ω (R82), 0.1 µF 50 V (C43, C46), 12 pF (C44, C45). Two-pad parts: no rotation check. |

**Stock of 58 of the 59 lines (JLCPCB parts library, 2026-12-04; the U26 line was not read).** Each of the 58 lines was found and each
has stock. 25 lines are basic parts, 4 are preferred extended parts (C1792, C17818, C17756,
C17629) and 29 are extended parts. The lines with the smallest stock:

| Ref | Part | LCSC | JLCPCB stock | Other listing of the same part |
|---|---|---|---|---|
| U17 | LT3065EMSE#TRPBF (tape) | C670157 | 39 | LT3065EMSE#PBF (tube), C670156: 17 |
| U9 | NCP718BSN180T1G | C892792 | 152 | none (the TECH PUBLIC part C18212639 is not the specified part) |
| U2, U4, U6 | SN74LVC04ADR | C485074 | 222 | none in SOIC-14 |
| R6, R7, R30 | 68 Ω 1 % 2 W, PS122WF680JT4E | C2793964 | 704 | |
| L1 | CKCS4030-4.7uH/M | C354587 | 951 | |

All other lines have a stock of more than 1 400. No replacement part is necessary at this time.
The LCSC shop showed zero stock for C2793964 and C42459160
(CH224A, 12 439 at JLCPCB) on the same day: the LCSC stock is not the JLCPCB assembly stock.
To do the check again, send the LCSC number as `keyword` to
`https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList`.

**Changes that decreased the loading fees (done on 2026-12-04)**

Each change removed one extended line. The JLCPCB library has no basic or preferred equivalent
for the other ICs, the 0.1 % resistors, the 2 W resistors, L1 and the connectors.

| Ref | Before | Now | Remark |
|---|---|---|---|
| U3 | SN74LVC1G00DBVR (C7826) | SN74LVC1G04DBVR (C7827), on the line of U1 and U5 | Pins 1 and 2 of U3 are joined on the board. Pin 1 of the 1G04 has no internal connection, thus U3 is an inverter as before. |
| D1 | blue KT-0805B (C2293) | white KT-0805W (C34499, basic, 2.6 V to 3.2 V) | Dark at 1.8 V, lit at 3.3 V, as the blue LED. |
| C7 | 2.2 µF 16 V X7R (C28234) | 2.2 µF 50 V X5R, CL21A225KBQNNNE (C377773, basic) | X5R is specified to 85 °C. |
| C10, C12, C17, C22 | 10 µF 50 V X7R (C89632) | 10 µF 50 V X5R, CL31A106KBHNNNE (C13585, basic) | X5R is specified to 85 °C. The capacitance at 12 V to 15 V bias was not compared with that of the X7R part. |

Not possible: CJ431 (C3113, basic) for U25. Its minimum cathode current is 1 mA and the gate
supplies 0.83 mA at the threshold; its pin assignment was not examined.

**Tube and tape.** All SMD lines are on tape, but two: U14 (CH224A, tube; no tape listing in the
library) and U17. U17 was changed on 2026-12-04 from LT3065EMSE#PBF (C670156, tube) to the tape
listing LT3065EMSE#TRPBF (C670157). The JLCPCB description of C670157 says "5V Fixed". This is an
error in the library data: the data sheet of the listing (Analog Devices, LT3065 Series, Rev. D,
the same file as for C670156) gives LT3065EMSE#TRPBF as the tape and reel form of the adjustable
LT3065EMSE#PBF, part marking `3065`. The fixed 5 V part is LT3065EMSE-5#TRPBF, marking `30655`.
On the first board, read the marking of U17 (`3065`) and measure `+12V` at TP4 (approximately
11.8 V). JLCPCB has another land pattern for C670157 (lead span 4.9 mm; 5.0 mm for
C670156). The rotation is the same and the centre moved by 0.003 mm. The pad fit is 0.23 mm and the
pad overlap is 88 %: the pads are on the same lead positions. Check U17 in the placement preview.

**Placement preview: check these parts** (positions seen from the top side, BNCs on the right)

- Q3: the single pad (pin 3, drain) points left, toward C39. CPL rotation 0. Pad fit 0.28 mm, pad overlap
  95 %: JLC's footprint for this part has shorter pads on the same lead positions. The board pads also contain the lead foot range of the AOS package drawing PO-00001 (lead span 2.60 mm to 3.00 mm). The rotation is the same as for Q1, Q2 and U25.
- U25: the single pad (pin 3, anode, GND) points right, toward R74. CPL rotation 180, pad fit 0.08 mm.
- D7: the cathode mark now points **down**, toward the bottom board edge (the earlier text below
  says "up"). The cathode is on `VBUS_SW`, the input of U24.
- U24: the tab points left, toward J23; the two leads point right, toward D7, C37 and C38. Its land pattern is the pattern of the ST data sheet (project footprint `TO-252-2_ST_DPAK`); pad fit to the JLC footprint 0.30 mm at the tab, pad overlap 97 %.
- J17: the opening points toward the **right** board edge.
- U14, U15, U16, L1: these parts turned by 180° with the power group. Check pin 1 of each.

**Order remark:** use the text below. It replaces "left board edge" with "right board edge" and
adds U25.

> J17 (USB-C) is flush with the right board edge, at the bottom, by design. J7, J8, J12 (BNC, KH-BNC50-3511 50 ohm
> only, do not substitute KH-BNC75-3511) overhang the right edge by about 21 mm, by design — please
> hand-solder these, no wave fixture. J14/J15 are sockets for a plug-in module: seat them flat and
> perpendicular. Do not substitute U9, U13/U19,
> U14 (CH224A only, not CH224K), U15, U17 (adjustable LT3065 only), U18,
> U7/U8/U10, U25 (TI TL431BIDBZR only), R6/R7/R30 (68 ohm 2 W 2512), R25-R28, R31, R32 (47 / 82 ohm 2 W 2512) or R12/R13/R71/R72 (0.1 %).
> D1 must be the white LED C34499 (white or blue only). U20 is TPS2116DRLR in SOT-583 (0.5 mm pitch): check for solder bridges.

**Fabrication check of 2026-12-04** (`docs/design/REROUTE.md`, section "Fabrication check")

**Not updated:** `docs/design/LAYOUT.md` and the clearance values in the enclosure notes below
(for example the distances between TP3, J17 and J11 on the left edge) are those of the board
before the re-route. The positions of J17 and J23 in `README.md`, `Hardware.md` and in this
document are corrected.

Goal: boards that arrive fully assembled, with every surface-mount (SMD) **and** through-hole part
fitted by JLCPCB, so nothing needs soldering on delivery. Part numbers and stock were checked
against JLC's parts library on 2026-09-25 (R25–R28 on 2026-10-01). Check stock again on the day you
order.

## Files to upload

| Step | File |
|---|---|
| PCB | `../PiEBV_Pico_Gerbers.zip` (the 14 files of `../gerbers/` without the drill-map PDFs; made by `tools/reroute/fab.sh` from the re-routed board) |
| BOM (parts list) | `PiEBV_Pico_JLC_BOM.csv`: 60 lines (the header line and 59 part lines), every part line with an LCSC part number |
| CPL (placement file) | `PiEBV_Pico_JLC_CPL.csv`: 175 part rows, all 175 placed parts. All rows have the rotation and centre corrections of `tools/jlc_cpl`, run on the re-routed board (this includes the 14 new polarised parts D1–D7, Q1, Q2, U20–U24). The new two-pad parts (R33–R70, C23–C38) need no rotation check. The bare test pads TP4–TP9 are not in the file. |

## PCB options

| Option | Setting |
|---|---|
| Layers / size / qty | 4 layers, 160 × 100 mm EuroCard (read from the gerbers; the job file reports 160.1 × 100.1 mm because of the 0.1 mm outline line), 5 pcs |
| Thickness / material | 1.6 mm, FR-4 standard |
| Stackup | JLC04161H-7628 (the design's documented stackup; "no requirement" is also fine) |
| Impedance control | No |
| Surface finish | **LeadFree HASL** (the form defaults to leaded HASL: change it) |
| Copper | 1 oz outer, 0.5 oz inner |
| Mask / silk | Green / white |
| Via covering | **Tented** (not Plugged, not epoxy-filled) |
| Remove order number | **Specify a location**: the back silkscreen carries the `JLCJLCJLCJLC` placeholder |

## Assembly options

| Option | Setting |
|---|---|
| PCBA type | Economic (the cheaper service; a 4-layer, one-sided board; Rev 1 had 0.65 mm finest pitch and qualified. Rev 2 has one 0.5 mm part (U20, SOT-583): confirm in the order form that Economic still accepts the board). Economic covers the through-hole parts (hand-soldered); decline Standard if JLC suggests it (it costs more and needs edge rails, which J17, TP3 and the BNCs block). Every BOM line is "economic-and-standard" (checked 2026-10-05). |
| Side | Top |
| Assembled quantity | 5 (or fewer) |
| Edge rails | None requested (see the remarks below) |
| Confirm parts placement | Yes |

**Order remarks:** use the text in [Re-routed board](#re-routed-board-2026-12-04-read-this-first).

## Rev 2: do before ordering

1. **Placement rotations.** `tools/jlc_cpl` was run on the final Rev 2 board and its result is the committed placement file. It read JLC's footprint of every one of the 154 parts. It changed the rotation of D1 (270 to 90), D2 (180 to 0), D6 (0 to 180), Q1 and Q2 (90 to 270), U20 (180 to 90) and U21–U23 (180 to 0). D3, D4 and D5 need no correction. The rows of the 84 Rev 1 parts did not change. The pad fit of these parts is 0.10 mm or better (`tools/jlc_cpl/rot_report.txt`). The tool was run again on this board (154 parts) after the fan supply changed. The rows of the fan supply are C37, C38, D7, J23 and U24. U24 has the rotation 0 (KiCad rotation 0, no correction): JLC's footprint for the ST part has another zero orientation than the footprint of the earlier CJ part. The tool still flags the pad fit of U24 (0.65 mm, above its 0.2 mm limit). The reviewer checked this difference: it is only the centre of the tab pad (JLC's tab pad is 6.95 mm from the leads, KiCad's is 6.30 mm), and the lead pads coincide. It is a land-pattern difference, not a placement error. D7 has the rotation 270 (no correction, pad fit 0.085 mm).
   If the layout changes, run `tools/rev2/cpl.py` and then `tools/jlc_cpl` again (`cpl.py` alone
   writes the KiCad rotation for the new polarised parts), and copy `cpl_new.csv` over
   `PiEBV_Pico_JLC_CPL.csv`. A wrong rotation puts an LED in backwards or an IC on the wrong
   pins, so check these parts one by one in JLC's placement preview also:
   the cathode marks of D1–D6 (seen from the top side with the BNCs on the right: the cathode of
   D3, D4, D5 and D6 is the left pad, the cathode of D2 is the right pad, the cathode of D1 is the
   top pad), pin 1 of U20 (lower right of the part) and of U21–U23 (lower right), and the
   single-pad side of Q1 and Q2 (toward the top edge), U24 (the tab toward J23; the two leads
   toward D7, C37 and C38) and the cathode mark of D7 (it must point up, toward U14, away from
   the bottom board edge).
2. **Check stock and part type** of the new lines (table below; numbers from a web search on
   2026-11-12, not from JLC's live library).
3. **Remark for the order:** add `D1 must be the blue LED C2293 (do not substitute another
   colour). U20 is TPS2116DRLR in SOT-583 (0.5 mm pitch): check for solder bridges.`

| Ref | Part | LCSC | Type (2026-11-12) | Notes |
|---|---|---|---|---|
| U20 | TI TPS2116DRLR, SOT-583-8 | C3235557 | extended | Power mux for the camera signal level. LCSC stock 9,800–79,000 in different snapshots. |
| U21–U23 | TI SN74LVC1G123DCTR, SSOP-8 (SM8) | C123302 | extended | Pulse stretchers of the activity LEDs. LCSC stock about 16,600–18,800. Not C26159249 (another maker, out of stock). |
| Q1, Q2 | 2N7002, SOT-23 | C8545 | basic | |
| D1 | blue LED 0805, KT-0805B | C2293 | not in the current basic list (it was basic earlier): extended fee likely | Must be blue (or white): see the BOM note. |
| D2 | green LED 0805, KT-0805G | C2297 | basic | |
| D3, D4, D5 | red LED 0805, NCD0805R1 | C84256 | basic | |
| D6 | yellow LED 0805 | C2296 | basic | |
| C31, C33, C35 | 12 pF 50 V C0G 0805 | C1792 | basic | |
| C32, C34, C36 | 22 pF 50 V C0G 0805 (was 18 pF, C1797) | C1804 | not checked | Lower capacitor of the sense dividers. |
| U24 | ST L78M12ABDT-TR, DPAK / TO-252-2 | C61534 | extended | 12 V regulator of the fan supply (J23). Stock 22 325 on 2026-11-15. Check its placement in the preview (step 1). |
| D7 | 1N4148W, SOD-123 | C81598 | basic | Diode in parallel with U24, from the output to the input. Check its cathode mark in the preview (step 1). |
| R52–R69 | 47 Ω 1 % 0805 | C17714 | basic | Series resistors in the camera lines: R52–R57 Sync, R58–R63 Trigger, R64–R69 TDRSTN. 18 parts. |
| R51 | 4.7 kΩ 1 % 0805 | C17673 | – | Discharge resistor of `+VCAM`. Same BOM line as the other 4.7 kΩ resistors (R9, R17, R18, R23, R40, R44, R48, R77). |
| C23–C30, C37, C38, R33–R50, R70, J22, J23 | same LCSC parts as the Rev 1 lines with these values | – | – | 0.1 µF, 1 µF, 100 Ω, 750 Ω, 1 kΩ, 4.7 kΩ, 10 kΩ, 100 kΩ, 150 kΩ, 1×2 header. C37 and C38 are on the 1 µF 50 V line (C28323). J23 is on the line of J20 and J22 (C32713268). |

"Basic" was checked against a public copy of JLC's basic and preferred parts list dated
2026-11-12. JLC's own parts library could not be opened from the machine that made Rev 2.

## Parts that need action before ordering

**J7/J8/J12 BNC:** Kinghelm KH-BNC50-3511 (C2837587, 5,636 in stock, ~$0.93). Before
releasing the order, buy two loose parts from LCSC and (1) test-fit them: the board's holes are 1.0 mm
(centre and ground pins) and 2.2 mm (posts), the sizes of JLC's own KH-BNC50-3511 footprint, which
gives clearance over Kinghelm's 0.90 / 2.00 mm drawing values after plating tolerance; (2) check continuity from the shell to the ground lead (pad 2): the shell bond is one iron lead,
and the mounting posts sit in a PBT (plastic) housing.

**Pre-order these thin-stock parts** in the Parts Manager (Order Parts → JLC stock) before placing the
PCBA order; the order then uses them from your parts inventory. Stock on 2026-10-05:

| Ref | Part | LCSC | Stock | Pre-order |
|---|---|---|---|---|
| U9 | onsemi NCP718BSN180T1G | C892792 | 162 | 6 pcs. Replaces NCP718ASN180T1G (C513024, 0 in stock): same datasheet, ±2 % 1.8 V output and TSOT-23-5 pinout, without the active output discharge (unused here). The TECH PUBLIC copy (C18212639) is not the specified part. |
| U17 | Analog Devices LT3065EMSE#PBF (MSOP-12-EP, adjustable) | C670156 | 36 (2026-11-02) | 6 pcs. Same part on tape: LT3065EMSE#TRPBF (C670157, 50). Not a fixed-voltage LT3065-x. |
| J7/J8/J12 | Kinghelm KH-BNC50-3511 | C2837587 | 5,636 | 18 pcs (single listing). |
| U2/U4/U6 | TI SN74LVC04ADR | C485074 | 3,115 | 18 pcs, optional (no in-stock substitute with Ioff). |

**U14** is the **WCH CH224A** (C42459160). As WCH's CH224K-to-CH224A guide (datasheet §7.2.1)
requires, U14's VHV and VBUS pins connect directly to VBUS_PD, with no resistors. R10 is 56 kΩ: the
CH224A table also gives 15 V. Check U14's rotation in the placement preview — JLC's CH224A library
model may differ from other CH224 variants.

Everything else was in stock in quantity on 2026-09-25 (J17 TYPE-C-31-M-17, C283540: 11,333 on 2026-11-02).
Thirteen lines are JLC basic parts and two preferred extended (no loading fee); the other 26 are
extended (about $3 loading fee each in Economic). Rev 2 adds 12 lines: 7 basic (2N7002, green,
red and yellow LED, 12 pF, 47 Ω, 1N4148W), 4 extended (TPS2116, SN74LVC1G123, blue LED,
L78M12ABDT-TR) and the 22 pF line (C1804), whose type was not checked.

## Placement preview — check before approving

The CPL rotations and centres of the 84 Rev 1 parts are corrected to JLC's own LCSC footprints (`tools/jlc_cpl`,
see its README; re-run it after any layout change). For the EuroCard layout the CPL was regenerated
by carrying each part's correction to its new position; `tools/jlc_cpl` run on the Rev 1 EuroCard board gave
the same CPL for all 84 Rev 1 parts. `tools/jlc_cpl` was run on the final Rev 2 board and its result is the committed placement file. It read JLC's footprint of every one of the 154 parts. It changed the rotation of D1 (270 to 90), D2 (180 to 0), D6 (0 to 180), Q1 and Q2 (90 to 270), U20 (180 to 90) and U21–U23 (180 to 0). D3, D4 and D5 need no correction. The rows of the 84 Rev 1 parts did not change. The pad fit of these parts is 0.10 mm or better (`tools/jlc_cpl/rot_report.txt`). The tool was run again on this board (154 parts) after the fan supply changed. The rows of the fan supply are C37, C38, D7, J23 and U24. U24 has the rotation 0 (KiCad rotation 0, no correction): JLC's footprint for the ST part has another zero orientation than the footprint of the earlier CJ part. The tool still flags the pad fit of U24 (0.65 mm, above its 0.2 mm limit). The reviewer checked this difference: it is only the centre of the tab pad (JLC's tab pad is 6.95 mm from the leads, KiCad's is 6.30 mm), and the lead pads coincide. It is a land-pattern difference, not a placement error. D7 has the rotation 270 (no correction, pad fit 0.085 mm). R51–R70 are two-pad parts and need no rotation check. Check these in the preview against the
board's pin-1 marks before approving:

- SOT-23-5: U1, U3, U5, U7, U8, U9, U10 · TSOT-23-6: U15 · SOT-23-6: U18 · SC-70-6: U16
- SOIC-8: U13, U19 · SOIC-14: U2, U4, U6 · ESSOP-10 with exposed pad: U14 · MSOP-12 with exposed pad: U17
- J17 USB-C (opening toward the right edge) · J1–J6 IDC headers (key notch as on the silkscreen)
- J7/J8/J12 BNCs (barrels past the right edge) · TP3 (pins pointing toward the left edge, ending inside it)
- Rev 2: D1–D7, Q1, Q2, U20, U21–U23 (see [Rev 2: do before ordering](#rev-2-do-before-ordering)) · J22 and J23 (as J20) · C6, C7 and U9 at their new place at the top centre
- Rev 2, TO-252-2: U24. The tool flags its pad fit (0.65 mm, above its 0.2 mm limit). This is a land-pattern difference at the tab pad, not a placement error. The tab must point toward J23, the two leads toward D7, C37 and C38.
- Rev 2, SOD-123: D7. The cathode mark must point up, toward U14 (away from the bottom board edge).

## Cost estimate (5 boards, before shipping and Japanese consumption tax)

| Item | Estimate |
|---|---|
| 5 bare boards | ≈ $26 (estimate for the old 126 × 126 mm board; JLC's calculator needs a login: re-quote there at 160 × 100 mm) |
| Assembly fees | ≈ $87 (setup + stencil ≈ $10, 20 extended SMT loading fees × $3.07 ≈ $61, joints and through-hole hand soldering ≈ $17) |
| Components | ≈ $85 (with JLC attrition; the 0.1 % resistors, LT3065 and BNCs are the largest lines; not re-priced after the 2026-10-31 change, which adds a UCC27524, three 2512 resistors, two capacitors and a header and removes U12, R5, C8 and J16) |
| Rev 2 additions | not priced: 70 more placed parts, 4 more extended lines (about $12 of loading fees; more if the 22 pF line is an extended part) |
| **Total** | **≈ $200** (cost-down review model, 2026-10-05, for the 126 × 126 mm board; re-quote at 160 × 100 mm), plus shipping (≈ $10–35 to Tokyo, 2–7 days); confirm in JLC's quote |

## On delivery (no soldering)

JLC doesn't supply these:

1. **Pico module:** buy a **Raspberry Pi Pico 2 WH** (the version with pin headers already fitted)
   and plug it in, components up, USB toward the left edge (see the outline on the board). JLC's
   Pico 2 W (C42394205) comes without headers.
2. **Load the firmware** (see the top-level README, Quick start).
3. **Jumpers:** fit a shunt (LCSC C100114, or any 2.54 mm shunt) on **J18**,
   **J19** and **J21 1-2** (50 Ω outputs: Laser 1, Laser 2 and External Sync Out; 2-3 for a
   high-impedance load). The camera trigger source has no jumper on Rev 3: it is the firmware
   setting `:OUTP:TRIG:SOUR`. On **J11**, wire the normally-closed E-stop switch across pins 1-2, or fit
   a shunt on 1-2 for bench work. Leave **J20** (clock jumper, right of the Pico) **open** (150 MHz)
   unless that Pico has passed the soak test in `Hardware.md` ("Clock jumper (J20)"); keep the
   fifth shunt loose for it. Leave **J22** (camera signal level, top centre) **open** for IDS cameras
   (1.8 V). Fit the sixth shunt on J22 only for Prophesee EVK4 cameras (3.3 V), and never with an
   IDS camera connected.
4. **Before the first power-up on J17:** the solder-bridge checks in the README (First-board
   checks).
5. **Before the first camera:** the camera signal level check (README, First-board checks, step 4):
   measure `+VCAM` at TP8 with a meter. It must be 1.8 V with J22 open before you connect an IDS
   camera.

## Enclosure notes

Positions are as seen from the top side, with the board landscape (160 mm wide, 100 mm tall).

- **EuroCard, 160 × 100 mm.** The two 160 mm edges have no parts within 2.5 mm (the IEC 60297-3
  card-guide border), so the board fits card guides and extruded enclosures whose slots take the
  160 mm edges, such as the Hammond 1455N1601. Zone copper goes to 0.5 mm from these edges, under
  solder mask. All external connectors are on the two 100 mm edges.
- **Mounting:** 4 × M3 unplated holes, in the corners, 4 mm in from the 100 mm edges and 6 mm in
  from the 160 mm edges: centres 152 × 88 mm apart. An M3 washer (7 mm) at MH2 clears the J7 BNC
  body. Copper is kept 3 mm clear of each hole. In card guides or the 1455N1601 slots, fit no
  hardware at MH1–MH4 (a 7 mm washer reaches the 2.5 mm guide border).
- **Hammond 1455N1601 data and cut-out positions** (slots, headroom, bezel window, edge dressing
  ≤ 0.2 mm, and a table of every end-panel cut-out measured from the top 160 mm edge):
  `docs/design/LAYOUT.md`, *EuroCard mechanics*.
- **Right edge:** the three BNC barrels stand about 20.6 mm past the board edge (20.58 mm from the
  Kinghelm KH-BNC50-3511 drawing), with the axis about 6.6 mm
  above the board. Laser 1, Laser 2, External Sync Out from top to bottom, for a
  panel with matching holes (1/2-28UNEF thread, D-hole). Measure both on the first board before
  cutting a panel. The housing is plastic, so fit the panel nuts to take the bayonet torque. The
  housing front is 0.32 mm behind the board edge: with the panel against the board edge, fit a
  0.3 mm shim washer on each barrel between the housing and the panel, so that the nut does not
  pull the BNC forward and load its solder joints. The right edge has only the three BNCs.
- **Left edge:**
  - **Pico micro-USB, `CONTROL / PROGRAM`** (commands and firmware): the Pico sits top-left with
    its USB end at the left edge, raised about 13 mm above the board surface on the sockets (8.5 mm
    socket + 2.5 mm header spacer + module). Its receptacle face is 0.285 mm past the board edge,
    centre 20.50 mm below the top edge. Needs a cut-out at that height, sized for the cable plug's
    overmould (the plug must pass through the panel to seat); confirm the position and height on
    the first assembled board.
  - TP3 (right-angle 2-pin header) below the Pico, its pins pointing at the left edge and ending
    0.96 mm inside it: no cut-out, reach it from above.
  - **J17 USB-C, `POWER ONLY`:** on the right edge below the BNC J12, flush with the edge,
    sitting on the board surface, centre 79.50 mm below the top edge. Needs a cut-out sized for
    the plug overmould (USB-C: up to 12.35 × 6.5 mm).
- **Inside the enclosure, reached from above:**
  - The six camera IDC headers stand upright in one row along the bottom of the board (12 mm
    pitch), not on an edge, so the ribbons leave upward.
  - J11 (the E-stop wiring), and the output-mode jumpers J18/J19/J21 (between the 2512
    resistors and the BNCs).
  - J20 (clock jumper): vertical 2-pin header right of the Pico's GPIO end, below the J14 row.
  - J23 (fan header, 12 V, 0.2 A maximum): vertical 2-pin header at the bottom right, right of J6
    and left of U24. Pin 1 (`+`) is the bottom pin.
- **Cable exits:** the camera harnesses and the J11 E-stop wires must leave through an end panel.
  Two strips of the short edges have no connector (measured between courtyards):
  - left edge: 31.8 mm between TP3 and J17 (38.8–70.6 mm below the top edge). J11 (47.5 mm below
    the top edge) is level with it: run the E-stop pair straight left and mount the
    normally-closed switch in the left panel there, or pass its cable through a grommet.
  - right edge: the lowest 31.7 mm, below J12 (MH4 is in its bottom corner).

  The camera ribbons rise from J1–J6 and go to a slot in either strip (J1 is 58 mm from the left
  edge, J6 31 mm from the right edge). A 10-way ribbon (1.27 mm pitch) is 12.7 mm wide, so the
  slot is one ribbon wide with the ribbons stacked flat; a harness with only the five used wires
  (pins 2, 3, 4, 5 and 7) makes a smaller bundle.
