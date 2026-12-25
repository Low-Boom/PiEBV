# Rev 2 board tools

> **History. You do not need these scripts to make the present board.** They converted the Rev 1 EuroCard board
> into the Rev 2 board. The present board (Rev 3) and its fab files are made with `tools/reroute`
> ([How the board was made](../../docs/design/REROUTE.md#how-the-board-was-made)). Do not run `build.sh` in this
> folder on the present repository: it writes `PiEBV_Pico.kicad_pcb` in the root folder.
>
> Some scripts are still in use for Rev 3: `stats.py` (numbers of the board and its copper fingerprint), `cpl.py`
> (placement file, before `tools/jlc_cpl`), and `images.sh` with `svg2png.js` (the images in `docs/img/`). The history of the board is in
> [HISTORY.md](../../docs/design/HISTORY.md#board-revisions).

These tools made the Rev 2 board from the Rev 1 EuroCard board. "The committed board" on this page is the Rev 2
board. Rev 2 added:

- the selectable camera I/O supply `+VCAM` (U20, J22, D1): 1.8 V for IDS cameras, 3.3 V for
  Prophesee EVK4 cameras;
- a 47 Ω series resistor in each camera line (R52–R69), at the camera headers;
- status LEDs: 12 V good (D2), ARMED (D3), output activity (D4–D6, U21–U23);
- rail test pads TP4–TP9;
- a 12 V cooling fan supply (U24, C37, C38, D7, header J23) from VBUS_PD, net `+12V_FAN`;
- power islands on In2.Cu (`+5V`, `+3V3`, `+1V8`, `+VCAM`, `+12V`) in a GND fill.

The Rev 1 board was made by an autorouter (`tools/eurocard/build.sh`). The Rev 2 build removes
the Rev 1 camera copper and routes the camera lines again with the same autorouter
(KiCadRoutingTools, commit 8759686). All other copper is locked during that step, so the laser
pulse lanes and the output block keep their Rev 1 copper.

## Files

| File | What it does |
|---|---|
| `sch_edit.py` | One-shot generator of the Rev 2 schematic from the Rev 1 schematic (text level). It is kept as the record of the schematic change. It is not part of the build. Do not run it on the Rev 2 schematic. |
| `build.sh` | The board build: netlist, `pcb_edit.py`, `uuidfix.py`, camera routing (KiCadRoutingTools), `jogs.py`, `tidy.py`, `trim.py`, `spokes.py`, `uuidfix.py`, then the checks. Writes `PiEBV_Pico.kicad_pcb` in the repository root. |
| `pcb_edit.py` | Rev 1 board + Rev 2 netlist to Rev 2 board: new nets, moved parts (U9, C6, C7), new parts and their copper (coordinates in the script), In2 islands, silkscreen, title block. It removes the Rev 1 camera copper, places R52–R69 with their header stubs and draws `Trigger3`. It places the fan supply parts U24, C37, C38, D7 and J23 with their copper (section "3a. fan supply"). |
| `uuidfix.py` | Gives a board file deterministic item IDs and a fixed item order. pcbnew writes random item IDs, and the router result depends on the item order. |
| `jogs.py` | Merges router staircases. The track length does not change (see the script header). It reads the choice for each staircase from `jog_choices.json`. |
| `jog_choices.json` | For each staircase: `"B"` = merge at the other end, `"skip"` = leave it. No entry = merge at the first end. |
| `jogfit.py` | Fits `jog_choices.json` to a new routing. Run it by hand after the camera routing changes. It runs `jogs.py` and DRC in a loop: a merge with a DRC violation goes to `"B"`, then to `"skip"`. |
| `tidy.py` | Hand clean-up of three router squiggles after `jogs.py`: the `Sync1` pad entry at U2, `+5V_PD`, and `+12V` at U19. |
| `viafix.py` | Camera vias: a track end that is within 0.2 mm of its via moves to the via centre. The tool stops the build if a camera via is not 0.6 mm with a 0.3 mm hole (the board's via size, which the router makes). |
| `trim.py` | Fine length trim of the camera lines by KiCad's own length reading. It moves meander caps; a line with no meander gets one square bump. |
| `spokes.py` | Adds a small pour cut-out at each pad that DRC reports with too few thermal spokes (header GND pins beside a camera track). The In1.Cu connection of the pad does not change. |
| `plane_check.py` | Lists the In2 island under each B.Cu track, the points where a track changes island, and the plane taps of each rail. |
| `stats.py` | Board numbers for the documentation (segments, lengths, vias per net, parts, fingerprint). |
| `cpl.py` | JLC placement file for Rev 2 from the Rev 1 placement file. It accepts the TO-252-2 footprint (U24) and the D_SOD-123 footprint (D7) as parts whose rotation comes from `tools/jlc_cpl`. |
| `fab.sh` | DRC gate, plane check, gerbers, drill files, job file and zip in `fab/`. It does not write the board file. |
| `images.sh` | Layer SVG files, the top silkscreen view, 3-D renders and the island map for `docs/img/`. |
| `svg2png.js` | Converts an SVG file to a PNG file with a headless browser. |
| `island_map.py` | Coloured map of the In2.Cu power islands with the B.Cu tracks, for the board before the re-route. `images.sh` now uses `tools/reroute/island_map.py` for `docs/img/in2_islands.png`. |

## Requirements

- KiCad 10 (10.0.6 was used): `kicad-cli` and the Python that has `pcbnew`.
- The Python packages `shapely` (island outlines in `pcb_edit.py`) and `matplotlib`
  (`island_map.py`) in that Python.
- `git` and Node. `svg2png.js` also needs the Node package Playwright.
- For `build.sh`: KiCadRoutingTools at commit 8759686, built, with its Python. The setup is in
  `tools/eurocard/README.md`. Set `KRT_DIR` to the checkout and `KRT_PY` to its Python. The
  defaults are `tools/eurocard/KiCadRoutingTools` and `tools/eurocard/.venv/bin/python`.

## Run

```bash
bash tools/rev2/build.sh
```

```bash
bash tools/rev2/fab.sh
```

```bash
python3 tools/rev2/cpl.py tools/rev2/work/rev1.kicad_pcb REV1_CPL.csv PiEBV_Pico.kicad_pcb fab/jlc/PiEBV_Pico_JLC_CPL.csv
```

`REV1_CPL.csv` is the Rev 1 placement file: `git show 4381eab:fab/jlc/PiEBV_Pico_JLC_CPL.csv`.

```bash
bash tools/rev2/images.sh OUTDIR
```

Set `KICAD_CLI` and `KICAD_PY` if the KiCad 10 programs are not on the path. On Windows, set
`KICAD_CLI`, `KICAD_PY` and `KICAD_FOOTPRINT_DIR` to the KiCad 10 programs and footprint folder,
as in `tools/eurocard/build.sh`.

## Steps of `build.sh`

1. `pcb_edit.py` makes the Rev 2 parts (the fan supply parts included), hand-drawn copper and In2 islands. It removes the Rev 1
   camera copper, places R52–R69 with their stubs and draws `Trigger3` (F.Cu, four teeth,
   45.8 mm as drawn). The resistor of `Trigger3` is about 12 mm from its buffer pin, and the
   router cannot make that line longer.
2. `uuidfix.py` gives the board file a fixed item order.
3. KiCadRoutingTools routes the other 17 camera lines from the buffer to the resistor. All other
   copper is locked. The lines are length-matched in each group. The router makes 0.6 mm vias
   with a 0.3 mm hole (via cost 225). The net order in the script was searched again for these
   vias (about 230 router trials in total).
4. A check confirms that the router changed no other copper (92 other nets).
5. `jogs.py` merges 59 router staircases on 13 nets. The length of each line stays the same.
   12 staircases stay as routed (`"skip"` in `jog_choices.json`); 16 are drawn the other way (`"B"`).
6. `tidy.py` makes 2 hand edits (a kink on `+5V_PD`, and `+12V` at U19).
7. `trim.py` makes the lines of each group equal by KiCad's own length reading (three passes). `viafix.py` runs before it (0 track ends moved on this routing). `Trigger3` is trimmed with the other lines.
8. `spokes.py` adds 5 pour cut-outs at header GND pins where a camera track leaves only one
   thermal spoke on F.Cu or B.Cu. These pins keep their full connection to the In1 GND plane.
9. `uuidfix.py` runs again. Then the checks below run.

The build is repeatable: two runs gave the same router output.

## Checks in `build.sh`

The build stops if a check fails.

| Check | Limit |
|---|---|
| Camera routing | No failed net; the copper of all other nets not changed |
| KiCad DRC with the project rules, zones refilled | 0 errors, 0 unconnected items (warnings are printed) |
| Camera line lengths, KiCad's own length reading, buffer pad to resistor pad | Spread in each group (Sync, Trigger, TDRSTN) 0.1 mm or less |
| `tools/eurocard/meander_check.js` | Parts of one camera line at least 0.3 mm apart |
| `plane_check.py` | Each via and through-hole pad of a plane net is over the island of its net, or is listed as fed by tracks |

Result on the committed board:

- DRC: 0 errors, 0 unconnected items, 1 warning (the U14 footprint differs from its library
  copy; Rev 1 has this warning also).
- Schematic parity: 225 notes (199 net-name notes, 22 field notes, 4 mounting holes that are not
  in the schematic). [REV2_LAYOUT.md](../../docs/design/REV2_LAYOUT.md#kicad-checks) explains them.
- `Sync1`–`Sync6` 74.082 mm; `Trigger1`–`Trigger6` 43.584 mm; `TDRSTN1`–`TDRSTN6` 51.472 mm.
  The spread in each group is 0.000 mm (below 0.001 mm). The Rev 1 spreads were 1.18 / 2.47 /
  1.37 mm. These are KiCad's readings: KiCad cuts each track at the pad outline, and the path
  from pad centre to pad centre can differ by about 1 mm in a group. KiCad's reading is the
  reference for the design (owner's decision).
- The stubs from the resistors to the header pins are the same for all six headers: Sync
  4.85 mm, TDRSTN 5.09 mm, Trigger 9.77 mm.
- 1468 track segments, 3007.8 mm of track (F.Cu 2091.0 mm, B.Cu 916.9 mm), 228 vias (all
  0.6 mm with a 0.3 mm hole; 20 on camera lines; GND 139, +5V 13, +3V3 7, +1V8 2, +VCAM 5,
  +12V 9, other nets 53), no duplicate segments. Copper fingerprint (`stats.py`):
  `2c12e2118b08f34c`.
- 164 footprints: 154 placed parts (133 SMD, 21 through-hole), 6 test pads, 4 mounting holes.
  Rev 2 adds 70 placed parts to the 84 of Rev 1.
- The fan supply changed no timing net. The router check reports no change to the 92 other nets. The signal simulation was not run again. The camera line
  lengths, the camera routing and the DRC result did not change.

## Notes

- **Python save and the project file.** `pcbnew.Board.Save()` writes a `.kicad_pro` file with
  default design rules next to the board. The scripts use `pcbnew.SaveBoard(path, board, True)`,
  which does not write the project file. A DRC run after a plain `Save()` uses the default rules,
  not the project rules.
- **`BOARD.Tracks()` after `BOARD.Remove()`.** On the KiCad 10.0.6 Linux build, `Tracks()` stops
  returning a list after a few `Remove()` calls. The scripts read the track list once and keep the
  removed items referenced.
- **In2 island outlines** are in `pcb_edit.py` (section 4). The gap between two islands is 0.5 mm.
  The GND fill has a lower priority and KiCad cuts it back from the islands.
- **Plane check and DRC.** `plane_check.py` tests the zone outlines. DRC (0 unconnected items)
  covers the fill connections.
- **Gerber check sum.** The gerber files contain their creation date. A new run of `fab.sh`
  gives a zip with another check sum for the same board.
- **JLC rotations.** `cpl.py` does not have the JLC footprints of the new polarised parts
  (D1–D7, Q1, Q2, U20–U24). It writes the KiCad rotation for them. Run `tools/jlc_cpl` after `cpl.py` and
  copy its `cpl_new.csv` over the placement file. This was done for the committed file
  (154 rows). `tools/jlc_cpl` gives U24 the rotation 0 (no correction) and D7 the rotation 270
  (no correction, pad fit 0.085 mm). It flags the pad fit of U24 (0.65 mm, above its 0.2 mm
  limit). This difference is only the centre of the tab pad (JLC's tab pad is 6.95 mm from the
  leads, KiCad's is 6.30 mm). The lead pads coincide. It is a land-pattern difference, not a
  placement error. Check U24 and D7 in JLC's placement preview.
  R51–R70 are two-pad parts and need no rotation check.
