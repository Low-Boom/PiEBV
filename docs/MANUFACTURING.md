# Manufacturing notes

This page gives the data that a board manufacturer needs, the parts that you must not replace, and the assembly by hand with a hot plate. It is for board Rev 4.

**To order assembled boards from JLCPCB,** use the [JLCPCB order checklist](../fab/jlc/JLC_ORDER.md). JLCPCB then fits every SMD and through-hole part, and you do not need this page. After assembly, do the [first-board checks](FIRST_BOARD_CHECKS.md#first-board-checks).

## Board data

The size, the stackup, the copper, the finish and the via covering are in one place: [PCB options](../fab/jlc/JLC_ORDER.md#pcb-options). They apply to each manufacturer. The files are `fab/PiEBV_Pico_Gerbers.zip` (Gerbers and drill files) and `fab/PiEBV_Pico_BOM.csv` (parts list).

| Item | Value |
|---|---|
| Smallest track / clearance | 0.2 mm / 0.2 mm |
| Vias | 0.6 mm pad, 0.3 mm hole, all tented |
| Copper to board edge | 0.5 mm |
| Finest pitch | 0.5 mm (U20, SOT-583), pads 0.3 mm wide. No BGA and no leadless part. |
| Placed parts | 175 (156 SMD, 19 through-hole), all on the top side |
| Not placed | 6 bare test pads (TP4–TP9), 4 unplated M3 holes (MH1–MH4), the Pico |

- **Vias: order *tented*,** not plugged and not filled. The only vias in SMD pads are the two thermal vias in the exposed pad of each of U14 and U17. Filled-and-capped via-in-pad is not necessary.
- **Impedance control: no.**
- **Stackup:** compare the numbers of `JLC04161H-7628` with what your manufacturer presses.

## Parts that you must not replace

| Part | Fit only | Reason |
|---|---|---|
| U9 | NCP718 with a **fixed 1.8 V** output (NCP718BSN180T1G as ordered, or NCP718ASN180T1G) | It sets the signal level of the IDS cameras. |
| U14 | **CH224A**, not CH224K | Pin 1 of the CH224K is a 3.6 V pin: VBUS_PD destroys it. |
| R10 | 56 kΩ, always fitted | It requests 15 V (6.8 kΩ = 9 V, 24 kΩ = 12 V, 120 kΩ = 20 V, 210 kΩ = 28 V). |
| U17 | the **adjustable** LT3065 (LT3065EMSE, marking `3065`) | A fixed-voltage LT3065-x gives a wrong +12V. |
| R12, R13 | 0.1 % | They set +12V and thus the level at the laser drivers. |
| R71, R72 | 0.1 % | They set the threshold of the VBUS gate. |
| U25 | TI TL431B in the DBZ package (TL431BIDBZR) | Pin 1 = cathode, 2 = reference, 3 = anode. Other makers can have another pin assignment. |
| U7, U8, U10 | 74**AHCT**1G08 | An LVC part does not read the 3.3 V signals of the Pico correctly. |
| U13, U19 | UCC27524 in the SOIC-8 (D) package | The pulse timing and the output level depend on it. |
| R6, R7, R30, R25–R28, R31, R32 | 2 W, 2512, 1 % | Power rating. Do not use a smaller package. |
| D1 | a **white or blue** LED | A red, yellow or yellow-green LED also lights at 1.8 V, and then does not show the camera level. |
| J7, J8, J12 | Kinghelm KH-BNC50-3511 | 50 Ω only. Never fit the KH-BNC75-3511. |

U15 and U18 also have no approved replacement. The full notes for each part are in `fab/PiEBV_Pico_BOM.csv`.

## Hot-plate assembly

You can also assemble the board by hand.

**You need:** a hot plate at least 150 mm wide (for example 200 × 200 mm: the SMD pads are over 146.7 × 94.7 mm), a steel stencil 0.12 mm thick, type 4 solder paste, a soldering iron, and a print of the [part positions](../Hardware.md#board-views). 75 parts have no name on the board.

1. Order the stencil from `fab/gerbers/PiEBV_Pico-F_Paste.gbr`. Do not enlarge the openings of U14 and U17: their paste is reduced, so that solder does not flow into the thermal vias.
2. Print the paste on the whole board in one pass.
3. Place all SMD parts. They are all on the top side. In places the parts are less than 0.2 mm apart, for example at U26, R20, R79, R80, R82, C44, C45, and at C9 and C21 beside U13 and U19.
4. Reflow on the plate. The bottom side has no parts, so the board lies flat. The exposed pads of U14 and U17 reflow in this step.
5. Examine U20 (0.5 mm pitch), U16 and U17 (0.65 mm pitch) and J17 (pad gaps of 0.27–0.38 mm) for solder bridges.
6. Solder the through-hole parts with an iron: sockets, headers, BNCs, switches and the shell legs of J17. Keep the J20 actuator OFF during soldering. Check the washing and sealing requirements of the unsealed switches with the assembler.
7. Verify the J18/J19/J21 actuator contact mapping and the J20 ON/OFF direction with a meter. JLC does not control actuator position. Then do the [first-board checks](FIRST_BOARD_CHECKS.md#first-board-checks). Start with [first-board check 5](FIRST_BOARD_CHECKS.md#check-5-solder-bridges) (solder bridges), before the first power-up on J17.

**Without a stencil:** put paste only on the exposed pads of U14 and U17 and on the larger parts, and reflow. Then drag-solder the leads of U16, U17, U20 and J17 with an iron and flux, and remove bridges with braid.

**With an iron only:**

- Solder R52–R69 before the camera headers J1–J6: the header bodies stand on both sides of each row of resistors.
- The exposed pads of U14 and U17 need hot air or a hot plate. Their vias are tented, so you cannot feed solder from the back.
- The tab of U24 is a large GND pad with a solid connection to the copper: it needs more heat. Pins 1 and 4 of U21, U22 and U23 also have a solid GND connection.

**Orientation:** the silkscreen shows the outline of the Pico, its pin-1 mark and the port labels `CONTROL / PROGRAM` and `POWER ONLY`. A Pico fitted the other way round gets +5 V on one of its GPIO pins.
