# KRT comparison: KiCadRoutingTools autorouter vs the scripted reroute (2026-12-06)

Experiment: re-route each subsystem of this board with the KiCadRoutingTools
(drandyhaas, v0.23.8) Rust A\* router, subsystem by subsystem, timing nets first,
and compare with `main` (the scripted reroute in `tools/reroute/`).

Tool run: KiCad 10.0.6 bundled Python, `py_router/route.py`, per subsystem with
`--rip-existing-nets --force-reroute --layers F.Cu B.Cu --length-match-tolerance 0.02`.
Every candidate was checked with the project gates: `kicad-cli pcb drc` +
`tools/eurocard/drc_gate.py`, `tools/reroute/lencheck.py`, `tools/reroute/plane_check.py`.

## Routing strategy of the current board (main)

No autorouter. All copper was removed and the board was routed again by scripts
(`tools/reroute/`, branch `pcb-reroute`, see docs/design/REROUTE.md):

1. `route_laser.py` — hand-drawn laser pulse lanes (equal CH1/CH2 length), gates,
   output stages, External Sync Out, LASER_EN.
2. `route_cam.py` — buffer placement, Trigger on F.Cu, TDRSTN and Sync on B.Cu,
   exact length matching per group.
3. `route_power.py` — In2 plane islands, wide power tracks (own maze router), one
   plane via per SMD power pad.
4. `route_rest.py` — every remaining net, shortest first, 0.25 mm (0.2 mm where
   needed), then GND vias.

Order = importance, same idea the KRT experiment follows.

## Results (group totals: nets / copper mm / vias)

| Stage rerouted by KRT | DRC | lencheck | outcome |
|---|---|---|---|
| main reference | 0 | spread 0.0000 mm in Sync, Trigger, TDRSTN; stubs matched | sync 28n 1164.4mm 27v; trigger 21n 701.5mm 2v; laser 21n 553.7mm 11v; monitor 25n 334.1mm 6v |
| Sync + TDRSTN (24 nets) | 0 | **FAIL**: Sync spread 42.77 mm, TDRSTN spread 54.56 mm; no meander corridor found for Sync3/4, TDRSTN3/4 (43 mm and 51 mm short of target) | rejected |
| Trigger + PWM_Trig (14 nets) | — | **FAIL**: three nets 40–53 mm short of the match target | rejected |
| Laser lanes (19 nets) | 0 | camera groups pass (untouched), but CH1/CH2 GATED off 0.39 mm and OUT off 0.67 mm; laser 540.1 mm but vias 11→21 | rejected (worse matching, 2x vias) |
| Monitor (28 nets) | 0 | pass (timing nets untouched, KICAD_RIP_PREEXISTING=0) | monitor 328.5 mm (−5.6) but vias 6→16; second run with via-cost 15: 330.5 mm, vias 22 | rejected (via count worse) |

## Why KRT does not improve this board

- The design metric is **zero length spread** per camera group, not shortest
  total length. The A\* router optimizes path cost and cannot place trombone
  meanders: the lanes are packed at 0.2–0.3 mm clearance over reference planes,
  so there is no free straight run to meander into. It routes short (Sync4 to
  45.9 mm instead of 88.98) and reports the group unmatched.
- On unconstrained nets it reaches similar total length but adds layer changes:
  vias on this design are deliberate (plane taps only), and every extra via is a
  stub on a timing edge.
- The hand routes already sit at the project's DRC limits (0 violations, 0
  warnings, parity 0), so the only head-room is topological, and the scripted
  placement fixes (route_cam.py buffer positions) already resolved it.

Conclusion: `main` stands; no KRT output was adopted. The router is useful here
as a **checker**: it confirms all rip sets are routable 2-point-shortest with 0
DRC, i.e. no net is routed in an impossible way.

Decision (2026-12-06, Louis): the main routing is better; it is kept. This branch
carries only this comparison document — no copper changes.

Commands to repeat: see this branch's git log and run the table rows' flags
against `PiEBV_Pico.kicad_pcb` copies in a scratch directory (a `.kicad_pro`
copy must sit beside the board so KRT loads the real 0.2 mm class rules).
