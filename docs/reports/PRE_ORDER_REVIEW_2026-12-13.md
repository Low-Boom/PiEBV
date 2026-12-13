# Pre-order review: PiEBV_Pico Rev 3 (2026-12-13)

Branch `circuit-cleanup` @ `31678b6`. Read-only review. No board, schematic, Gerber, BOM or
placement file was changed. This file is the only new file and it is not committed.

**What this change does:** PiEBV_Pico Rev 3 is a 160 × 100 mm, 4-layer EuroCard. A plug-in
Raspberry Pi Pico 2 W makes laser pulses (3 BNC outputs, 12 V drivers) and timing signals for
six event cameras, and the board takes its power from a USB-C PD charger (15 V). The fab
package in `fab/` has 11 Gerber layers, 2 drill files, a job file, a zip of these 14 files, a
JLCPCB parts list (BOM, 59 lines) and a JLCPCB placement file (CPL, 175 parts) for full
assembly.

Result in one line: the design files and the fab files are correct and agree with each other.
No finding blocks the order. Five findings are about the order procedure and the documents.

## Should fix

1. **The order checklist gives two opposite instructions** (`fab/jlc/JLC_ORDER.md:5-6`, `:154-170`, `:226-235`)
   - **What this is:** The checklist that you follow on the JLCPCB order form. Its first
     section is for the re-routed Rev 3 board. The older sections are for Rev 2.
   - **Problem:** Line 5 tells you to do the three "Rev 2" actions before an order. These
     actions are stale. Action 1 and line 235 say that the cathode mark of D7 "must point up".
     On the board the cathode (pad 1, net `VBUS_SW`) is at y = 125.15 mm, the anode at
     121.85 mm: the mark points **down**, as line 91 says. Action 3 tells you to paste
     "D1 must be the blue LED C2293", but the BOM has the white LED C34499. Line 206 tells
     you to pre-order U17 as C670156, but the BOM has C670157.
   - **Fix:** Delete lines 154-170 and the Rev 2 sentences in lines 226-235, or put
     "superseded, do not use" above them. Change line 5 to refer to the first section only.
     For this order, use only the section "Re-routed board (2026-12-04): read this first".
   - **If we skip it:** A person who follows action 1 reports D7 as wrong in the placement
     preview. JLCPCB then turns D7, and the fan output gets about 14.3 V, not 12 V. Two
     different D1 remarks can put the order on hold.

2. **The audit trail quotes a datasheet sentence that the datasheet does not contain** (`docs/reports/MCP_CLEANUP_AUDIT.md:39-41`)
   - **What this is:** U14 (CH224A) asks the charger for 15 V. Its DP and DM pins (USB data
     pins) are joined on the board. The audit says that this is "datasheet-prescribed" and
     gives a quotation.
   - **Problem:** The text of `datasheets/CH224A.pdf` (V2.0, 19 pages) has no sentence that
     tells you to join DP and DM. `docs/FIRST_BOARD_CHECKS.md` check 2 says the truth: WCH
     gives this connection only for the CH224K. Thus the 15 V handshake with DP/DM joined is
     not proven. The same datasheet also contradicts itself for the VBUS pin: section 7.1
     says 3.8 V maximum, table 8.1.1 says 32 V, and table 4-1 says "short to VHV". The board
     follows table 4-1 and section 7.2.1.
   - **Fix:** Correct the audit text: remove the quotation and write "not documented for the
     CH224A; first-board check 2 is necessary". Do first-board check 2 on the first board
     before all other power checks. No board change.
   - **If we skip it:** A reader thinks that the PD input is proven. If the handshake fails,
     `VBUS_PD` stays at 5 V on all five boards: logic operates, the laser outputs and J12
     stay off, and the cause is searched in the wrong place.

3. **U17 has 39 pieces in the JLCPCB assembly stock, U9 has 152** (`fab/jlc/PiEBV_Pico_JLC_BOM.csv`, lines of C670157 and C892792)
   - **What this is:** U17 (LT3065, the +12 V regulator) and U9 (NCP718, the 1.8 V
     regulator) have no permitted replacement part. I read the stock of all 59 BOM lines
     from the JLCPCB parts library today (2026-12-13).
   - **Problem:** All 59 lines have stock, but U17 has only 39 (5 boards need 5 and
     attrition). The other low lines: C2793964 (68 Ω 2 W) 673, L1 732, U21-U23 1 062,
     C7209419 (47 Ω 2 W) 1 396, U2/U4/U6 2 667. One order of another customer can take U17
     to zero between your quotation and your payment.
   - **Fix:** Buy U17 (6 pcs) and U9 (6 pcs) into your JLCPCB parts library first
     ("Order Parts"), as `JLC_ORDER.md:200-208` says, with the number C670157 for U17.
   - **If we skip it:** The assembly order stops at "part shortage", or JLCPCB offers a
     replacement. A fixed-voltage LT3065-x or a different NCP718 gives the wrong rail voltage.

4. **The BNC test-fit before the order has no record** (`fab/jlc/JLC_ORDER.md:194-198`)
   - **What this is:** J7, J8 and J12 are Kinghelm KH-BNC50-3511 connectors on a project
     footprint. The checklist tells you to buy two loose parts before the order, to test the
     fit and to measure continuity from the shell to the ground lead.
   - **Problem:** No file in the repository says that this was done. The fit risk is small:
     the footprint agrees with JLCPCB's own footprint of this part to 0.042 mm, pad overlap
     98 % (`tools/jlc_cpl/rot_report.txt:26`). The shell continuity is not checked by any
     file: the shell has only one metal lead to ground.
   - **Fix:** Do the test, or write one line in `JLC_ORDER.md` that you accept the risk
     because of the 0.042 mm fit.
   - **If we skip it:** If the shell is not connected to ground, the three BNC shields float
     on all five boards and you must add a wire by hand.

5. **Three parts were not compared with a JLCPCB footprint, but the checklist says all 175 were** (`fab/jlc/JLC_ORDER.md:26`, `:126`; `tools/jlc_cpl/rot_report.txt:54-55`, `:80`)
   - **What this is:** `tools/jlc_cpl` compares each board footprint with the footprint that
     JLCPCB places from, and corrects the rotation in the placement file.
   - **Problem:** For R25, R26 and R31 (C7209419, 47 Ω 2 W, size 2512) the report says
     "no JLC footprint; chip passive, corr 0". The tool read 172 footprints, not 175. The
     rotation 0 is the same convention as R27/R28/R32 (JLC "R2512", correction 0), so the
     rows are most probably correct. A two-pad resistor has no polarity, but a 90° error is
     possible.
   - **Fix:** Change "all 175" to "172; R25, R26, R31 by convention". Look at R25, R26 and
     R31 in the JLCPCB placement preview: each must lie on its two pads.
   - **If we skip it:** If JLCPCB's footprint of this part is turned by 90°, three 2512
     resistors are placed across their pads. The preview shows this, but only if you look.

## Nice to have

6. **Stale facts in the manufacturing documents** (`docs/MANUFACTURING.md:36`, `:46-47`; `fab/jlc/JLC_ORDER.md:306`; `fab/PiEBV_Pico_BOM.csv` notes; `docs/reports/MCP_CLEANUP_AUDIT.md:5`)
   - **What this is:** Text that describes an older board state.
   - **Problem:** "Board text is 0.7 mm high or more" (all silkscreen text is 1.0 mm now).
     "154 rows" and "U24 has the rotation 0" (175 rows; the CPL has 180). Camera headers
     "12 mm pitch" (15 mm). BOM note of D7: "cathode VBUS_PD" (the net is `VBUS_SW`). BOM
     note of U9: "feeds U20 (VIN2)" (it is VIN1, pin 3). The audit says KiCad 10.0.0; the
     installed version and the Gerber headers say 10.0.6.
   - **Fix:** Correct these six texts in one document commit.
   - **If we skip it:** No effect on the boards. A later reader loses time or trusts a
     wrong number.

7. **75 parts have no reference text on the silkscreen** (`PiEBV_Pico.kicad_pcb`, F.SilkS; `docs/MANUFACTURING.md:33-35`)
   - **What this is:** The silkscreen is the white text on the board. The Rev 2 parts have
     their names only on the F.Fab drawing layer.
   - **Problem:** D1-D7, Q1, Q2, U20-U23, R33-R70, C23-C38, J22 and J23 have no printed
     name. `FIRST_BOARD_CHECKS.md` tells you to measure at R34, R70, U20 pin 4 and D7.
     You cannot find these parts on the board without a drawing.
   - **Fix:** Print `docs/img/top_assembly.png` and keep it with the boards. Add the texts
     in the next board revision.
   - **If we skip it:** First-board checks 5, 7 and 10 take longer and a probe can touch
     the wrong part.

8. **No test pad on the input rails** (`PiEBV_Pico.kicad_pcb`: TP4-TP9)
   - **What this is:** Test pads are bare copper points for a meter probe. The board has
     pads for +12V, +5V, +3V3, +1V8, +VCAM and GND, and the header TP3.
   - **Problem:** `VBUS_PD`, `VBUS_SW` and `+5V_PD` have no pad. First-board check 2
     measures `VBUS_PD` on the body of C12, and the VBUS gate thresholds (13.3 V / 12.9 V,
     "to check on the first board") need a probe on Q3.
   - **Fix:** None for this order. Add three pads in the next revision.
   - **If we skip it:** A probe that slips at C12 or Q3 can short 15 V to ground.

9. **One parallel run is not in the design notes** (`PiEBV_Pico.kicad_pcb`, F.Cu near x = 159.7, y = 57.7; `docs/design/REROUTE.md:343-349`)
   - **What this is:** Two tracks that run side by side couple a small part of each signal
     edge into the other (crosstalk).
   - **Problem:** `tools/reroute/parallel_check.py` on the current board gives
     `EXT_SYNC_GPIO` beside `PWM_1MHz` for 10.1 mm at a gap of 0.25 mm. The list in
     `REROUTE.md` is that of the Rev 2 routing and does not have this pair. `PWM_1MHz` is
     the 1 MHz camera clock. The coupled voltage is small against the logic thresholds, but
     no estimate is written, as there is for the 4.0 mm run beside `_PULSE_OUT_CH2`.
   - **Fix:** Add the pair to the list, and look at `PWM_1MHz` (TP3) with J12 active in
     network check 12.
   - **If we skip it:** A small timing error of the camera clock, if it exists, has no
     recorded cause.

10. **J17 has no fuse and no surge protection** (`PiEBV_Pico.kicad_sch`, USB-C input; BOM has no F part and no TVS part)
    - **What this is:** A TVS diode clamps voltage spikes. A fuse stops the current of a
      short circuit.
    - **Problem:** `VBUS_PD`, CC1 and CC2 go directly from the connector to U14, U15 and Q3.
      A short on the board gets the full charger current (3 A at 15 V) until the charger
      stops. The capacitance on VBUS is 13 µF, above the 10 µF USB-C limit (accepted in
      `POWER.md:50-52`).
    - **Fix:** None for this order. For the next revision: a 30 V TVS and a 2 A fuse at J17.
    - **If we skip it:** Normal operation is not affected. A solder bridge found at the
      first power-up (first-board check 5 is there to prevent this) can burn a track.

**Verdict: Ship.** Do the fixes 1 and 3 on the day of the order (ten minutes), and decide 4.

**Not checked:** the KiCad-Pilot MCP live audits (the server gave "Error executing tool" for
each call; no live KiCad session) — DRC, ERC, parity, decoupling distances and rail data were
made with `kicad-cli` 10.0.6 and a parser of the board file; `kicad-fab-check` was not run
again (my own re-export comparison replaces it); the JLCPCB "Economic" assembly class of each
part; the camera connector pin assignment against the camera manuals; footprints of parts
without a datasheet in `datasheets/` (U17, U18, U24, U25, Q3, J17) only against their standard
pin assignments; a visual check of the Gerbers in the JLCPCB viewer; all behaviour of a real
board.

---

## Evidence

### A. DRC and ERC (fresh run, `kicad-cli` 10.0.6, 2026-12-13 22:27)

| Check | Command options | Result |
|---|---|---|
| ERC | `sch erc --severity-all` | 0 violations (0 errors, 0 warnings) |
| DRC | `pcb drc --severity-all --schematic-parity --refill-zones` | 0 violations, 0 unconnected items, 0 parity issues |
| DRC, zones as saved | same, without `--refill-zones` | 0 / 0 / 0 |

The report files were not empty (1 363 and 1 041 bytes, valid JSON with the full check list).
The project has no DRC exclusion and no ERC exclusion. These checks are switched off in the
project (`PiEBV_Pico.kicad_pro`); they are accepted waivers, not defects:

| Ignored check | Kind | Status |
|---|---|---|
| `missing_courtyard`, `pth_inside_courtyard`, `npth_inside_courtyard` | DRC | Waiver, `MCP_CLEANUP_AUDIT.md` §9: all 185 footprints have a courtyard |
| `track_not_centered_on_via` | DRC | Waiver, §9. The connection is proven by 0 unconnected items |
| `footprint_filters_mismatch`, `footprint_type_mismatch` | DRC | Waiver, §9 (project policy) |
| `tuning_profile_track_geometries` | DRC | Not used: the board has no tuning profile |
| `single_global_label`, `four_way_junction`, `simulation_model_issue`, `footprint_filter` | ERC | Not in the audit text. Style checks; no electrical effect |

All silkscreen and text checks are active as warnings and give 0.

### B. Fab package

| Check | Result |
|---|---|
| Zip against `fab/gerbers/` | 14 members, each byte-identical (CRC) to the file in the directory. The directory has 2 more files (drill-map PDFs), as documented. The zip dates (2026-11-12) are a fixed stamp that `tools/reroute/fab.sh` writes; they are not the creation date |
| Gerbers against the current board | I exported the board again to a scratch directory. 11 Gerbers: only the "Created by … date" comment line differs. Drill files and job file: no difference apart from date lines |
| Board changes after the Gerbers | Last commit on `.kicad_pcb`: `5fd35d5` (2026-12-05 20:14). Gerbers written 2026-12-05 20:06:39, committed in `1fd5c21`. `git diff 5fd35d5 HEAD` on board, schematic, project and libraries: empty. Working tree: clean |
| Drill counts | 249 × 0.3 mm (= 249 vias on the board), 126 × 1.0 mm, 6 × 2.2 mm, 4 slots 0.5 × 1.2 mm (G85), 4 unplated 3.2 mm |
| Via tenting | 0 of 249 via positions have a mask opening, top or bottom |
| CPL against the board | 175 rows = the 175 footprints without `exclude_from_pos_files`; no row twice, none missing, all "Top". Position and rotation of 172 rows agree with `rot_report.txt` (shift and correction columns); R25, R26, R31: see finding 5 |
| JLC BOM against the board | 175 references, each one time; every line has an LCSC number; LCSC numbers equal to `PiEBV_Pico_BOM.csv` |
| DNP (not fitted) parts | The schematic has no DNP part. Not placed by design: MH1-MH4, TP4-TP9 (bare pads), U11 (the Pico, in sockets), 6 loose shunts |
| Design rules against JLCPCB | Tracks 0.2 mm minimum (93 segments), clearance class 0.2 mm, vias 0.6 / 0.3 mm (ring 0.15 mm), copper to edge 0.5 mm, plated slot 0.5 mm wide (I remember 0.5 mm as the JLCPCB minimum; I did not read the capability page today), stackup in the board file = JLC04161H-7628 (prepreg 0.2104 mm, core 1.065 mm, inner copper 0.0152 mm). Outline 160 × 100 mm, one board, no panel. All inside the JLCPCB 4-layer limits |
| Live stock (JLCPCB parts library, today) | 59 of 59 lines found, all with stock. 25 basic, 4 preferred extended, 30 extended. U26 (C402161), "not checked" in `JLC_ORDER.md`: extended, 46 371 pcs |

### C. Design review

| Item | Result |
|---|---|
| U14 CH224A (`datasheets/CH224A.pdf`) | Pins agree: 1 VHV and 8 VBUS on `VBUS_PD`, 9 CFG1 to R10, 6/7 CC2/CC1, pad 11 GND. Pins 2, 3 (CFG2, CFG3) are on GND: section 7.2.1 permits "floating or shorted to GND". Footprint: 1.0 mm pitch, 10 leads and pad. See finding 2 for DP/DM |
| U15 AP63205WU | Pins agree: 1 FB on `+5V_PD` (fixed 5 V part), 2 EN and 3 VIN on `VBUS_PD`, 4 GND, 5 SW, 6 BST. C12 is 2.4 mm from VIN. The audit result "FB distance is a false alarm" is correct |
| U20 TPS2116DRL | Pins agree: 1 GND, 2/7 VOUT, 3 VIN1 (+1V8), 4 PR1, 5 MODE (+3V3), 6 VIN2 (+3V3). Truth table: MODE high and PR1 high gives VIN1 (1.8 V); J22 fitted gives PR1 = 0.55 V and VIN2 (3.3 V). Without the Pico (MODE and PR1 low) the higher input is passed: 1.8 V. Footprint: 0.5 mm pitch. VIN1 has no capacitor nearer than 8.5 mm (C7): accepted waiver, audit §3 |
| Other power parts | U9, U16, U17, U18, U24, U25, Q3, D7, U13, U19: pad nets agree with the standard pin assignment of each part |
| Decoupling | Each IC supply pin has a capacitor on its rail at 1.8-5.7 mm, apart from the waivers U14 pin 8 (8.9 mm, sense pin) and U20 pin 3 (8.5 mm) |
| Pico sockets | J14/J15 rows 17.78 mm apart, 20 pins at 2.54 mm. GND on Pico pins 3, 8, 13, 18, 23, 28, 33, 38; VSYS (39) on +5V; 3V3_OUT (36) on +3V3; VBUS (40) open by design. GP9, GP10, GP11, GP12, GP13, GP15, GP16, GP17, GP26 on the documented nets |
| Length matching | `tools/reroute/lencheck.py` on the current board: Sync 102.486 mm, Trigger 58.616 mm, TDRSTN 60.602 mm, spread 0.0000 mm in each group, equal via counts (2 / 0 / 2). Exit code 0 |
| Reference planes | `plane_check.py` runs without error (112 nets checked) |
| Silkscreen | 47 graphic texts and 110 visible reference texts, all 1.0 mm high, line 0.15 mm (2 at 0.12 mm). DRC silk overlap, silk on copper, silk at edge: 0. `PiEBV Rev 3` is on the top side; `JLCJLCJLCJLC` is on the bottom side. Title block: rev 3 |
| Mechanical | 4 unplated M3 holes at 4 mm and 6 mm from the edges (152 × 88 mm). All parts on the top side. J17 slot edges 2.0 mm from the right edge |
| Thermal | U17: 0.3-0.7 W on an exposed pad with GND vias. U24: about 0.75 W at 0.2 A on a DPAK tab with a solid GND connection. Not measured; first-board check 10 covers U24 |

### D. Claims of the documents, checked again

| Claim | Source | Verdict |
|---|---|---|
| DRC 0, ERC 0, 0 unrouted | audit, gate table | True (fresh run) |
| 185 footprints, 1542 tracks, 249 vias, 14 zones, 160.1 × 100.1 mm | audit | True (the board file has 180 net names; the audit says 181 nets) |
| Board and schematic are byte-identical to `main` | audit | True (`git diff main HEAD`: empty) |
| No board change after rev3-fab-prep | commit `31678b6` | True |
| Gerbers were made again after the silkscreen fix and agree with the board | `REROUTE.md` | True (re-export) |
| 59 BOM lines with LCSC numbers, 175 CPL rows | audit §6, `JLC_ORDER.md` | True |
| Via counts by net (GND 117, +5V 16, +3V3 18, +VCAM 17, +12V 15) | `MANUFACTURING.md` | True |
| "the DP pin … is required to be shorted to the DM" (CH224A) | audit §1 | **False**: not in the datasheet (finding 2) |
| `tools/jlc_cpl` read JLC's footprint of all 175 parts | `JLC_ORDER.md:26` | **False**: 172 (finding 5) |
| Tools were KiCad 10.0.0 | audit, line 5 | **False**: 10.0.6 (finding 6) |
| D7 cathode points up | `JLC_ORDER.md:165`, `:235` | **False**: down (finding 1) |

Method note: all commands were read-only for the repository; output went to a scratch
directory outside the repository. No autorouter and no reroute was run. Nothing was ordered,
committed or pushed.
