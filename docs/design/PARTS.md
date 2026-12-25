# PiEBV design: parts, land patterns and order data

This page gives the reasons for the parts of the Rev 3 board, the comparison of the footprints with those of
JLCPCB, and the stock and cost data with their dates. To order boards, use the
[JLCPCB order checklist](../../fab/jlc/JLC_ORDER.md). The parts that you must not replace are in
[Manufacturing](../MANUFACTURING.md#parts-that-you-must-not-replace).
Back to: [hardware reference](../../Hardware.md) · [design notes index](../DESIGN_NOTES.md)

**Contents:** [Part changes that decreased the loading fees](#part-changes-that-decreased-the-loading-fees) ·
[Tube, tape and the U17 listing](#tube-tape-and-the-u17-listing) ·
[Other part choices](#other-part-choices) · [New BOM lines of Rev 3](#new-bom-lines-of-rev-3) ·
[Stock](#stock) · [Land patterns](#land-patterns) ·
[Parts list and placement file](#parts-list-and-placement-file) ·
[Placement preview: pad fit](#placement-preview-pad-fit) · [Assembly class](#assembly-class) ·
[Cost estimate of 2026-10-05](#cost-estimate-of-2026-10-05)

---

## Part changes that decreased the loading fees

Done on 2026-12-04.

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

## Tube, tape and the U17 listing

All SMD lines are on tape, but two: U14 (CH224A, tube; no tape listing in the
library) and U17. U17 was changed on 2026-12-04 from LT3065EMSE#PBF (C670156, tube) to the tape
listing LT3065EMSE#TRPBF (C670157). The JLCPCB description of C670157 says "5V Fixed". This is an
error in the library data: the data sheet of the listing (Analog Devices, LT3065 Series, Rev. D,
the same file as for C670156) gives LT3065EMSE#TRPBF as the tape and reel form of the adjustable
LT3065EMSE#PBF, part marking `3065`. The fixed 5 V part is LT3065EMSE-5#TRPBF, marking `30655`.
On the first board, read the marking of U17 (`3065`) and measure `+12V` at TP4 (approximately
11.8 V). JLCPCB has another land pattern for C670157 (lead span 4.9 mm; 5.0 mm for
C670156). The rotation is the same and the centre moved by 0.003 mm. The pad fit is 0.23 mm and the
pad overlap is 88 %: the pads are on the same lead positions. Check U17 in the placement preview.

## Other part choices

- **U14** is the **WCH CH224A** (C42459160). As WCH's CH224K-to-CH224A guide (datasheet §7.2.1)
  requires, U14's VHV and VBUS pins connect directly to VBUS_PD, with no resistors. R10 is 56 kΩ: the
  CH224A table also gives 15 V. Check U14's rotation in the placement preview — JLC's CH224A library
  model may differ from other CH224 variants.
- **U9:** see the table of thin-stock parts under [Stock](#stock).
- **J7/J8/J12 BNC:** Kinghelm KH-BNC50-3511 (C2837587, 5,636 in stock, ~$0.93). Before
  releasing the order, buy two loose parts from LCSC and (1) test-fit them: the board's holes are 1.0 mm
  (centre and ground pins) and 2.2 mm (posts), the sizes of JLC's own KH-BNC50-3511 footprint, which
  gives clearance over Kinghelm's 0.90 / 2.00 mm drawing values after plating tolerance; (2) check continuity from the shell to the ground lead (pad 2): the shell bond is one iron lead,
  and the mounting posts sit in a PBT (plastic) housing.

## New BOM lines of Rev 3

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

(U26, read on 2026-12-13: extended part, 46 371 in stock. The BOM then has 25 basic, 4 preferred extended and
30 extended lines. Source: `docs/reports/PRE_ORDER_REVIEW_2026-12-13.md`.)

## Stock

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

**Thin-stock parts, checked on 2026-10-05 and later:**

| Ref | Part | LCSC | Stock | Pre-order |
|---|---|---|---|---|
| U9 | onsemi NCP718BSN180T1G | C892792 | 152 (2026-12-13) | 6 pcs. Replaces NCP718ASN180T1G (C513024, 0 in stock): same datasheet, ±2 % 1.8 V output and TSOT-23-5 pinout, without the active output discharge (unused here). The TECH PUBLIC copy (C18212639) is not the specified part. |
| U17 | Analog Devices LT3065EMSE#TRPBF (MSOP-12-EP, adjustable, tape) | C670157 | 39 (2026-12-13) | 6 pcs. Not a fixed-voltage LT3065-x. The tube listing C670156 is not the BOM line. |
| J7/J8/J12 | Kinghelm KH-BNC50-3511 | C2837587 | 5,636 | 18 pcs (single listing). |
| U2/U4/U6 | TI SN74LVC04ADR | C485074 | 3,115 | 18 pcs, optional (no in-stock substitute with Ioff). |

Everything else was in stock in quantity on 2026-09-25 (J17 TYPE-C-31-M-17, C283540: 11,333 on 2026-11-02).
Part numbers and stock were first checked on 2026-09-25 (R25–R28 on 2026-10-01).

## Land patterns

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

## Parts list and placement file

`fab/PiEBV_Pico_BOM.csv` is maintained by hand, because KiCad's `export_bom` ignores the DNP attributes. The JLCPCB parts
list in `fab/jlc/` is derived from it. `tools/reroute/fab.sh` makes the Gerbers, the drill files and the zip.

| Step | File |
|---|---|
| PCB | `../PiEBV_Pico_Gerbers.zip` (the 14 files of `../gerbers/` without the drill-map PDFs; made by `tools/reroute/fab.sh` from the re-routed board) |
| BOM (parts list) | `PiEBV_Pico_JLC_BOM.csv`: 60 lines (the header line and 59 part lines), every part line with an LCSC part number |
| CPL (placement file) | `PiEBV_Pico_JLC_CPL.csv`: 175 part rows, all 175 placed parts. All rows have the rotation and centre corrections of `tools/jlc_cpl`, run on the re-routed board (this includes the 14 new polarised parts D1–D7, Q1, Q2, U20–U24). The new two-pad parts (R33–R70, C23–C38) need no rotation check. The bare test pads TP4–TP9 are not in the file. |

**JLCPCB order:** the board is set up for full assembly by JLCPCB, with every SMD and
through-hole part fitted, so nothing needs soldering on delivery. `fab/jlc/JLC_ORDER.md` is the
checklist: order-form settings, remarks to paste, rotations to
check in the placement preview, the cost estimate, what to do on delivery (plug in a Pico 2 WH,
flash the firmware, fit the jumpers, wire the E-stop to J11), and enclosure notes. The JLC BOM carries an
LCSC number on every line; through-hole parts sit in the placement file at their pad centre,
because their footprint origins are on pin 1. The placement file was regenerated for the EuroCard
layout: each part's JLC rotation and centre correction was carried to its new position, so check
JLC's placement preview as before. The Rev 3 placement file has 175 part rows, and the JLC BOM has
60 lines (the header line and 59 part lines). `tools/jlc_cpl` was run on the Rev 3 board and its
result is the committed placement file (`tools/jlc_cpl/rot_report.txt`). It read JLC's footprint
of 172 parts; R25, R26 and R31 have the rotation 0 by convention. The parts to check in JLC's
placement preview, with their orientations, are in `fab/jlc/JLC_ORDER.md` only. The back silkscreen carries JLC's
`JLCJLCJLCJLC` order-number placeholder.

## Placement preview: pad fit

**Placement preview: check these parts** (positions seen from the top side, BNCs on the right)

- Q3: the single pad (pin 3, drain) points left, toward C39. CPL rotation 0. Pad fit 0.28 mm, pad overlap
  95 %: JLC's footprint for this part has shorter pads on the same lead positions. The board pads also contain the lead foot range of the AOS package drawing PO-00001 (lead span 2.60 mm to 3.00 mm). The rotation is the same as for Q1, Q2 and U25.
- U25: the single pad (pin 3, anode, GND) points right, toward R74. CPL rotation 180, pad fit 0.08 mm.
- D7: the cathode mark points **down**, toward the bottom board edge. The cathode (pad 1) is on
  `VBUS_SW`, the input of U24. CPL rotation 90, pad fit 0.085 mm.
- U24: the tab points left, toward J23; the two leads point right, toward D7, C37 and C38. Its land pattern is the pattern of the ST data sheet (project footprint `TO-252-2_ST_DPAK`); pad fit to the JLC footprint 0.30 mm at the tab, pad overlap 97 %.
- J17: the opening points toward the **right** board edge.
- U14, U15, U16, L1: these parts turned by 180° with the power group. Check pin 1 of each.
- R25, R26 and R31 (C7209419, 2512) have no footprint at JLCPCB: their rotation 0 is by convention, as for
  R6, R7 and R30.

The CPL rotations and centres are corrected to JLC's own LCSC footprints (`tools/jlc_cpl`, see
its README). The result for each part is in `tools/jlc_cpl/rot_report.txt`. If the layout
changes, run `tools/rev2/cpl.py` and then `tools/jlc_cpl` again, and copy `cpl_new.csv` over
`PiEBV_Pico_JLC_CPL.csv`. A wrong rotation puts an LED in backwards or an IC on the wrong pins.
Check these parts in the preview against the board's pin-1 marks before approving (positions
seen from the top side, BNCs on the right). The two-pad resistors and capacitors need no
rotation check.

## Assembly class

| Option | Setting |
|---|---|
| PCBA type | Economic (the cheaper service; a 4-layer, one-sided board; Rev 1 had 0.65 mm finest pitch and qualified. Rev 3 has one 0.5 mm part (U20, SOT-583): confirm in the order form that Economic still accepts the board). Economic covers the through-hole parts (hand-soldered); decline Standard if JLC suggests it (it costs more and needs edge rails, which J17, TP3 and the BNCs block). Every BOM line is "economic-and-standard" (checked 2026-10-05). |

## Cost estimate of 2026-10-05

For 5 boards, before shipping and Japanese consumption tax. There is no estimate for Rev 3.

| Item | Estimate |
|---|---|
| 5 bare boards | ≈ $26 (estimate for the old 126 × 126 mm board; JLC's calculator needs a login: re-quote there at 160 × 100 mm) |
| Assembly fees | ≈ $87 (setup + stencil ≈ $10, 20 extended SMT loading fees × $3.07 ≈ $61, joints and through-hole hand soldering ≈ $17) |
| Components | ≈ $85 (with JLC attrition; the 0.1 % resistors, LT3065 and BNCs are the largest lines; not re-priced after the 2026-10-31 change, which adds a UCC27524, three 2512 resistors, two capacitors and a header and removes U12, R5, C8 and J16) |
| Rev 2 additions | not priced: 70 more placed parts, 4 more extended lines (about $12 of loading fees; more if the 22 pF line is an extended part) |
| **Total** | **≈ $200** (cost-down review model, 2026-10-05, for the 126 × 126 mm board; re-quote at 160 × 100 mm), plus shipping (≈ $10–35 to Tokyo, 2–7 days); confirm in JLC's quote |
