# PiEBV: JLCPCB order checklist (full assembly)

This checklist is for board **Rev 4** (the silkscreen shows `PiEBV Rev 4`). The result is a board with every surface-mount (SMD) **and** through-hole part fitted: nothing needs soldering on delivery. Do the steps in this order.

## 1. Before the order

1. **Test the BNC.** Buy two loose Kinghelm KH-BNC50-3511 (C2837587) from LCSC.
   - Test-fit them. The holes of the board are 1.0 mm (centre and ground pins) and 2.2 mm (posts).
   - Measure the continuity from the shell to the ground lead (pad 2). The shell has only one metal lead to ground, and the posts are in a plastic housing.
2. **Check the stock** of all lines in the JLCPCB parts library on the day of the order. (The stock in the LCSC shop is not the JLCPCB assembly stock.)
3. **Pre-order the parts with a small stock** in the Parts Manager (Order Parts → JLC stock). The assembly order then uses them from your parts inventory.

| Ref | Part | LCSC | Stock (date) | Pre-order for 5 boards |
|---|---|---|---|---|
| U17 | Analog Devices LT3065EMSE#TRPBF (MSOP-12-EP, adjustable, tape) | C670157 | 39 (2026-12-13) | **6 pcs.** Not a fixed-voltage LT3065-x. The tube listing C670156 is not the BOM line. |
| U9 | onsemi NCP718BSN180T1G | C892792 | 152 (2026-12-13) | **6 pcs.** The TECH PUBLIC copy (C18212639) is not the specified part. |
| J7, J8, J12 | Kinghelm KH-BNC50-3511 | C2837587 | 5,636 (2026-10-05) | **18 pcs** (single listing) |
| U2, U4, U6 | TI SN74LVC04ADR | C485074 | 2,667 (2026-12-13) | 18 pcs, optional (no substitute in stock) |
| R6, R7, R30 | 68 Ω 1 % 2 W, PS122WF680JT4E | C2793964 | 673 (2026-12-13) | – |
| L1 | CKCS4030-4.7uH/M | C354587 | 732 (2026-12-13) | – |
| U21–U23 | TI SN74LVC1G123DCTR | C123302 | 1,062 (2026-12-13) | – |
| R25, R26, R31 | 47 Ω 1 % 2 W | C7209419 | 1,396 (2026-12-13) | – |

The JLCPCB description of C670157 says "5V Fixed". That is an error in the library: the part is the adjustable LT3065 (marking `3065`). The fixed 5 V part is LT3065EMSE-5#TRPBF (marking `30655`).

If a part is out of stock, read [Parts that you must not replace](../../docs/MANUFACTURING.md#parts-that-you-must-not-replace) before you accept a substitute.

## 2. Files to upload

| Step | File |
|---|---|
| PCB | `../PiEBV_Pico_Gerbers.zip` (14 files) |
| BOM (parts list) | `PiEBV_Pico_JLC_BOM.csv`: 62 lines (the header line and 61 part lines), every part line with an LCSC number |
| CPL (placement file) | `PiEBV_Pico_JLC_CPL.csv`: 175 part rows. The rotations and the centres are already corrected for JLCPCB. |

Examine the Gerbers in the JLCPCB viewer after the upload.

## 3. Options

### PCB options

| Option | Setting |
|---|---|
| Layers / size / qty | 4 layers, 160 × 100 mm (the job file gives 160.1 × 100.1 mm because of the 0.1 mm outline line), 5 pcs |
| Thickness / material | 1.6 mm, FR-4 standard |
| Stackup | JLC04161H-7628 ("no requirement" is also fine) |
| Impedance control | No |
| Surface finish | **LeadFree HASL** (the form defaults to leaded HASL: change it) |
| Copper | 1 oz outer, 0.5 oz inner |
| Mask / silk | Green / white |
| Via covering | **Tented** (not Plugged, not epoxy-filled) |
| Remove order number | **Specify a location** (the back silkscreen has the `JLCJLCJLCJLC` placeholder) |

### Assembly options

| Option | Setting |
|---|---|
| PCBA type | **Economic.** The board has one part with 0.5 mm pitch (U20, SOT-583): confirm in the order form that Economic accepts the board and all BOM lines. Economic includes the through-hole parts (soldered by hand). Decline Standard if JLCPCB suggests it: it costs more and needs edge rails, which J17, TP3 and the BNCs block. |
| Side | Top |
| Assembled quantity | 5 (or fewer) |
| Edge rails | None requested |
| Confirm parts placement | **Yes** |

### Order remark

Paste this text:

> J17 (USB-C) is flush with the right board edge, at the bottom, by design. J7, J8, J12 (BNC, KH-BNC50-3511 50 ohm
> only, do not substitute KH-BNC75-3511) overhang the right edge by about 21 mm, by design — please
> hand-solder these, no wave fixture. J14/J15 are sockets for a plug-in module: seat them flat and
> perpendicular. Do not substitute U9, U13/U19,
> U14 (CH224A only, not CH224K), U15, U17 (adjustable LT3065 only), U18,
> U7/U8/U10, U25 (TI TL431BIDBZR only), R6/R7/R30 (68 ohm 2 W 2512), R25-R28, R31, R32 (47 / 82 ohm 2 W 2512) or R12/R13/R71/R72 (0.1 %).
> D1 must be the white LED C34499 (white or blue only). U20 is TPS2116DRLR in SOT-583 (0.5 mm pitch): check for solder bridges.
> Keep the J20 actuator OFF during soldering. Check the washing and sealing requirements of the unsealed switches.

## 4. Placement preview: check before you approve

A wrong rotation puts an LED in backwards or an IC on the wrong pins. Compare each part in the preview with the pin-1 mark of the board. Positions are as seen from the top side, with the BNCs on the right.

**Check these parts first:**

| Part | Correct position |
|---|---|
| **D7** | The cathode mark points **down**, toward the bottom board edge. If D7 is turned, the fan supply gets the wrong voltage. |
| Q3 | The single pad (pin 3) points left, toward C39. |
| U25 | The single pad (pin 3) points right, toward R74. |
| U24 | The tab points left, toward J23. The two leads point right, toward D7, C37 and C38. |
| J17 | The opening points toward the **right** board edge. |
| U14, U15, U16, U17, L1 | Pin 1 agrees with the mark on the board. U17: the leads lie on their pads (JLCPCB uses a slightly different land pattern). |
| R25, R26, R31 | Each resistor lies on its two pads. (JLCPCB has no footprint for this part, so its rotation was not compared.) |

**Then check the other parts with a polarity:**

| Package | Parts | Correct position |
|---|---|---|
| LED 0805 | D3, D4, D5, D6 | cathode = left pad |
| LED 0805 | D2 | cathode = right pad |
| LED 0805 | D1 | cathode = top pad |
| SOT-23 | Q1, Q2 | the single pad toward the top edge |
| SOT-583 | U20 | pin 1 at the lower right |
| SSOP-8 | U21, U22, U23 | pin 1 at the lower right |
| SOT-23-5 | U1, U3, U5, U7, U8, U9, U10, U26 | pin 1 on its mark |
| SOT-23-6 | U18 | pin 1 on its mark |
| SOIC-8, SOIC-14 | U13, U19; U2, U4, U6 | pin 1 on its mark |
| IDC headers | J1–J6 | key notch as on the silkscreen |
| BNC | J7, J8, J12 | barrels past the right edge |
| Right-angle header | TP3 | pins toward the left edge, ending inside it |
| Pin headers | J22, J23 | on their holes |
| Slide switches | J18, J19, J21 | CPL rotation 270; verify the physical actuator contact mapping with a meter |
| DIP switch | J20 | CPL rotation 0; physical ON end toward the board's ON silk; verify with a meter |

The other two-pad resistors and capacitors need no rotation check.

## 5. Cost

There is no cost estimate for this board. An estimate of 2026-10-05 for an earlier board with fewer parts was approximately $200 for 5 boards, before shipping (≈ $10–35 to Tokyo, 2–7 days) and Japanese consumption tax. Rev 4 switch parts can change the price. Use the quotation of JLCPCB.

## 6. On delivery

No soldering is necessary. JLCPCB does not supply the Pico and up to two jumper shunts.

1. **Read the marking of U17:** it must be `3065`.
2. **Buy a Raspberry Pi Pico 2 WH** (the version with pin headers). The Pico 2 W of JLCPCB (C42394205) has no headers.
3. **Before the first power-up on J17,** verify the J18/J19/J21 actuator contact mapping and the J20 ON/OFF direction with a meter. JLC does not control actuator position. Then do the solder-bridge check ([first-board check 5](../../docs/FIRST_BOARD_CHECKS.md#check-5-solder-bridges)).
4. **Load the firmware, seat the Pico and set the jumpers and switches** as [Setup](../../docs/SETUP.md) shows. You need up to 2 shunts for J11 and J22 (LCSC C100114, or any 2.54 mm shunt). J18, J19 and J21 are switches; J20 is a DIP switch:

   | Part | Position |
   |---|---|
   | J18, J19, J21 | Switch at 1-2 (50 Ω outputs), or 2-3 for a high-impedance load; verify with a meter |
   | J11 | A normally-closed E-stop switch across 1-2, or a shunt on 1-2 for bench work. Leave it open until you check the outputs. |
   | J20 | **OFF** (150 MHz), unless this Pico has passed the [soak test](../../Hardware.md#clock-switch-j20-300-mhz-overclock) |
   | J22 | **Open** for IDS cameras (1.8 V). A shunt only for Prophesee EVK4 cameras (3.3 V), and **never with an IDS camera connected** |

5. **Do the other [first-board checks](../../docs/FIRST_BOARD_CHECKS.md#first-board-checks)** before you connect a laser driver. Measure `+12V` at TP4: approximately 11.8 V.
6. **Before the first camera,** measure `+VCAM` at TP8 with a meter. It must be 1.8 V with J22 open before you connect an IDS camera ([first-board check 7](../../docs/FIRST_BOARD_CHECKS.md#check-7-camera-signal-level)).

The data for an enclosure are in [Mechanical data and enclosure](../../Hardware.md#mechanical-data-and-enclosure).
