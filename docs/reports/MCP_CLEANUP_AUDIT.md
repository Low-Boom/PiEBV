# MCP Circuit Cleanup Audit — PiEBV_Pico

Date: 2026-12-09
Branch: `circuit-cleanup` (base: `main` @ `cba0cfb`, rev3-fab-prep)
Tools: kicad-pilot MCP (KiCad-Pilot harness, KiCad 10.0.0 live IPC) + `kicad-cli` 10.0.0
Scope: manufacturing/operational review of the circuit design. General layout and routing
of `main` kept unchanged. **Result: no board or schematic edits were required.**

## Gate results (live, via MCP `verify_drc_and_erc` / `get_unrouted_nets`)

| Check | Result |
|---|---|
| PCB DRC | PASS — 0 errors, 0 violations |
| Schematic ERC | PASS — 0 errors, 0 warnings |
| Unrouted nets / airwires | 0 |
| Board | 160.1 × 100.1 mm, 4 copper layers, 185 footprints, 181 nets, 1542 tracks, 249 vias, 14 zones |
| Courtyards | 185/185 footprints define a courtyard |
| Board bounds vs outline | identical — no objects off-board |

The saved `.kicad_pcb` / `.kicad_sch` on this branch are byte-identical to `main`;
this document plus the `datasheets/` folder are the only additions.

## Audit findings and dispositions

### 1. U14 (CH224A) decoupling flag — pin 8 (VBUS) 8.9 mm from C11 — ACCEPTED, verified against datasheet

`audit_decoupling` flagged VBUS pin 8 → C11 (1 µF) at 8.9 mm (8 mm heuristic threshold).
Verified against the official CH224A datasheet (WCH, LCSC C42459160, 19 pp, in `datasheets/`):

- Pin 1 (VHV): "Operating power supply input, externally connected with 1 µF capacitance
  to ground (pay attention to tolerant voltage)." C11 (1 µF) on /VBUS_PD satisfies the
  requirement; the datasheet states no distance limit.
- Pin 8 (VBUS): "Voltage detection input needs to be shorted to VHV." The board ties pins 1
  and 8 together on /VBUS_PD — exactly the prescribed connection (WCH guide §7.2.1, as cited
  in `docs/design/POWER.md`).
- Absolute maximum ratings (CH224Q/A table, p. 14): VHV −0.5…32.0 V, VIOHV (PG, VBUS)
  −0.5…32.0 V. The rail is 15 V nominal (R10 = 56 kΩ on CFG1, table 5-1), max 20 V by
  configuration — ample margin.
- DP (4)/DM (5) shorted on-board: this is the datasheet-prescribed PD-only configuration
  ("the DP pin … is required to be shorted to the DM"), and J17 carries no D+/D− contacts
  (`POWER.md`). Intentional, not a defect.
- BOM line: `CH224A (WCH), U14, ESSOP-10, C42459160` — correct part. CH224K remains
  prohibited: its pin 1 is VDD (3.6 V) whereas CH224A pin 1 is VHV; substitution would put
  rail voltage on a 3.6 V pin (per `fab/jlc/JLC_ORDER.md`, confirmed by the datasheet pinout).

### 2. U15 (AP63205WU) decoupling flag — pin 1 (FB) 11.87 mm from C14 — FALSE POSITIVE

`audit_decoupling` treated FB as a power/decoupling pin. AP63205 is the **fixed 5.0 V**
variant (datasheet ordering info: AP63205WU-7, VOUT 5 V; Table 3 lists no FB divider
resistors). Diodes' AP63205WU-EVM guide: "The AP63205 is fixed output … connect VFB pin
to output directly as schematic shown." The board ties FB (pin 1) to the /+5V_PD output
rail — the datasheet-correct connection. FB is a sense node; capacitor distance is
irrelevant. Remaining U15 checks pass: input cap C12 (10 µF) 3.3 mm from VIN; L1 = 4.7 µH,
2 A (C354587) matches Table 3; output caps C14/C15 = 2 × 22 µF match Table 3.

### 3. U20 (TPS2116DRL) decoupling flag — pin 3 (VIN1) 8.54 mm from C7 — ACCEPTED, documented

TI TPS2116 datasheet: "In most situations, using an input capacitance (CIN) of 1 µF is
sufficient to prevent the supply voltage from dipping when the switch is turned on"
(inrush guidance, p. 16) and "the input and output capacitors must be placed close to the
device" (layout guidance, p. 17). Board state:

- VIN2 (+3V3): C24 = 1 µF local ✓ (confirmed by `audit_power_rails`: C24 on +3V3)
- VOUT (+VCAM): C23 = 1 µF ✓
- VIN1 (+1V8): fed by U9 (NCP718 LDO) whose output cap C7 (2.2 µF) sits 7.8–8.5 mm away;
  +1V8 has 4 pads and carries the mux input current (≤ ~60 mA camera load budget,
  `POWER.md`).
- Mux input switching occurs only on a user-fitted J22 change; the default selection is
  VIN1 (PR1 tied high via R34 ∥ R70), and TPS2116 limits turn-on slew.

Risk assessed low; adding a local 1 µF would change BOM/CPL and regenerate the fab chain
for a soft recommendation on a reviewed, documented design. No change; documented here.

### 4. Power-rail warning — +1V8 min width 0.2 mm — ACCEPTED (project convention)

`audit_power_rails`: +1V8 = 4 pads, no pour, 16 segments, min 0.2 mm / median 0.3 mm.
0.2 mm is the design-wide minimum track width (+3V3, +5V, +VCAM, GND all show the same
0.2 mm minimum; those rails are backed by copper pours, +1V8 is not, which is why only
this rail is flagged). The rail carries LDO output at ≤ ~100 mA — far below any 0.2 mm
(8 mil, 1 oz outer) limitation, and 0.2 mm is well above JLC 4-layer capability. Routing
kept unchanged per task scope.

### 5. Pull-up "UNDECIDED" buses (14) — RESOLVED, no internal-pull-up reliance

Per `docs/design/SIGNALS.md`: TDRSTN1–6 are push-pull U4 buffer outputs with 47 Ω series
termination (R64–R69); PIXRST_GATE is driven by GP16 with R24 (10 k) pull-up to +3V3;
LASER_EN is the U10 (74AHCT1G08) gate output with R2/R3 (3k3) pull-ups and R8 (10 k)
pull-down on the J11 jumper input. No function depends on MCU internal pull-ups.

### 6. BOM health "181 missing MPN/LCSC" — workflow inconsistency, not a defect

`audit_bom_health` reads MPN/LCSC fields from KiCad symbols. This project carries part
data in `fab/jlc/PiEBV_Pico_JLC_BOM.csv` (59 lines, all with LCSC numbers) and
`PiEBV_Pico_JLC_CPL.csv` (175 placed parts = 185 − 4 mounting holes − 6 test pads).
Symbol-level fields: 0 unannotated, 0 missing footprints, 0 value mismatches.

### 7. Schematic/PCB "out of sync" — mounting holes only

`find_schematic_pcb_mismatches`: `extra_on_pcb` = MH1–MH4 (M3 mounting holes, no net,
board-only by standard practice). No missing parts, no value mismatches.

### 8. Missing 3D models (13) — cosmetic only

MH1–MH4 and TP4–TP9 need no 3D model. U2/U4/U6 (SN74LVC04AD, custom-library footprint)
have no STEP model; 3D renders show them as bare packages. No manufacturing or electrical
impact. Noted for future library enrichment.

### 9. DRC ignored checks (project-level, 7 entries)

All 185 footprints define courtyards (verified), so the courtyard-related ignores
(`missing_courtyard`, `pth/npth_inside_courtyard`) are moot on this board.
`track_not_centered_on_via` and the footprint-filter/type-mismatch ignores remain as
project policy; connectivity is independently confirmed by 0 unconnected items.

### 10. Note — U14 symbol naming

U14 uses library symbol `Interface_USB:CH224K` (pin 1 named "VDD") with the CH224A
footprint. Pin numbers match the CH224A package (VHV = 1 … GND/EPAD = 11) and the
netlist maps by pin number, so the wiring is correct and ERC/DRC clean. The pin *name*
mismatch is cosmetic; a CH224A-named symbol could be added to `PiEBV_Local` later.

## Datasheets added (verification evidence)

`datasheets/` — fetched and indexed via the kicad-pilot MCP `get_component_datasheet`:

- `AP63205WU.pdf` (Diodes, 18 pp) — U15 fixed-5 V buck: FB→VOUT connection, Table 3 values
- `TPS2116DRL.pdf` (TI, 25 pp) — U20 power mux: input capacitance + placement guidance
- `CH224A.pdf` (WCH, 19 pp, LCSC C42459160) — U14: VHV/VBUS ratings (32 V), pin 8↔VHV
  short requirement, §7.2.1 single-resistor mode, CH224K pinout difference

## Harness fixes applied (kicad-pilot repository, separate from this board repo)

While running this audit, three defects in the kicad-pilot MCP tools were found and fixed
(commit in the kicad-pilot repo; not part of the board history):

1. `find_kicad_cli()` now probes `%LOCALAPPDATA%\Programs\KiCad\<ver>\bin\kicad-cli.exe`
   (per-user install location). The CLI must be the real binary in its own directory:
   copies/hardlinks elsewhere fail DLL resolution and silently produce no output.
2. Five `kicad-cli` call sites (`autoroute.py`, `design_rules.py` ×2, `codesign.py` ×2)
   now check return code and output-file size and raise with CLI stderr instead of
   parsing an empty report as "0 violations".
3. `temp_board_snapshot()` copies `fp-lib-table`, `sym-lib-table` and `libs/` next to the
   snapshot, so `${KIPRJMOD}` resolves and snapshot DRC no longer reports spurious
   `lib_footprint_issues` warnings (10 → 0 on this project).

After the fixes the MCP server was restarted and `verify_drc_and_erc` (PASS) and
`get_unrouted_nets` (0 airwires) were re-verified through the MCP interface.

## Conclusion

The rev3-fab-prep design is clean for manufacturing and operation. Every audit flag was
resolved as a false positive (U15 FB), a datasheet-verified intentional connection (U14),
an accepted soft-recommendation deviation with documented rationale (U20 VIN1, +1V8 width),
or a tooling/workflow artifact (BOM fields, mounting holes, 3D models, snapshot library
resolution). No layout or routing changes were made.