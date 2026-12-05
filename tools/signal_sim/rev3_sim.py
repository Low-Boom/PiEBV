"""rev3_sim.py - the timing nets of the Rev 3 board (J10 and R19 removed, U19 on its own GPIO).

Run with the same Python as signal_sim.py (KiCad 10 Python on Windows; python3 with numpy and
libngspice on Linux):
    python rev3_sim.py
Inputs: geometry_rev3.json (made by extract_geometry.py with PIEBV_GEOMETRY=geometry_rev3.json from the
Rev 3 board), geometry.json (the Rev 2 board, for the comparison in case 1), devices.json (block "rev3"),
cal_devices.json (through cal_parts.py: the parts of the J12 self-calibration detector).
Output: results_rev3.md and results_rev3.json next to this file.

Rev 3 stage A: GP9 (J14.12) -> EXT_SYNC_GPIO -> U19.2 with R77; GP11 (J14.15) -> PWM_Trig -> U5.2 with R9;
GP13 / GP12 -> _PULSE_OUT_CH1 / CH2 -> U7.2 / U8.2 with R17 / R18. All other stages, the device models,
the corners and the reference levels are those of signal_sim.py.

The self-calibration detector (U26) loads two timing nets. Both loads are in the model (class Model3,
parts from cal_parts.py, typical values):
  Trigger6            R78 (750 ohm) from the R78.1 pad, the CAL_TRIG track and the U26 pin 1 input
  EXT_SYNC_DRIVE_RAW  R79 || C44, the divider node CAL_DIV (R80 || C45), R82, the CAL_SYNC track and
                      the U26 pin 2 input
The geometry file has the R78.1 pad and the branch to R79.1 / C44.1; it does not have the nets CAL_TRIG,
CAL_DIV and CAL_SYNC. Cases 2 to 4 give the result with these parts and the difference to a board without them.

Cases:
  1  CH1 versus CH2 skew at U7.2 / U8.2 and at J7 / J8, against the Rev 2 board with J10 on 2-3
  2  GP11 edge -> camera trigger at J1-J6 pin 4
  3  GP9 edge -> J12
  4  J12 minus camera trigger with no PIO shift; best PIO shift and the residual offset
  5  edge quality at U5.2, U19.2 and the Pico pads
  6  crosstalk EXT_SYNC_GPIO -> _PULSE_OUT_CH2: hand estimate (the model has no coupled lines)
"""
import copy
import json
import math
import os
import time

import numpy as np

import signal_sim as S
import cal_parts as D

HERE = os.path.dirname(os.path.abspath(__file__))
GEOM2 = S.GEOM                                                       # geometry.json: the Rev 2 board
GEOM3 = json.load(open(os.environ.get("PIEBV_GEOMETRY_REV3") or os.path.join(HERE, "geometry_rev3.json")))
R3 = S.DEV["rev3"]
R2 = S.DEV["rev2"]
BASE_GATES = copy.deepcopy(S.GATES)
f, table, node = S.f, S.table, S.node
EDGES, CORNERS, GPIO_CORNERS = S.EDGES, S.CORNERS, S.GPIO_CORNERS
T_R, T_F, T_END = S.T_R, S.T_F, S.T_END
DIES = ("UCC27524_new", "UCC27524_legacy")
MODES = (("50", 1.0, "50"), ("hiz", 1.0, "hiz"))
MODE_NAME = {"50": "50 ohm", "hiz": "Hi-Z"}
EXT_PAD = R3["ext_sync_pad"]
PADS = (("gp9", EXT_PAD), ("gp11", "J14.15"), ("gp12", "J14.16"), ("gp13", "J14.17"))
XT = R3["xtalk"]


def use_geometry(g):
    """signal_sim reads its geometry from module globals; switch them."""
    S.GEOM, S.LAYERS, S.VIA = g, g["layers"], g["via_model"]


def use_vcam(vcam):
    """Camera gates (U5, U6) at +VCAM = 1.8 V or 3.3 V, as rev2_sim.py does."""
    for k in R2["gates_3v3"]:
        S.GATES[k] = copy.deepcopy(R2["gates_3v3"][k] if vcam > 2.5 else BASE_GATES[k])


class Model3(S.Model):
    """signal_sim Model with the detector parts of the Rev 3 board (det = False: without them)."""

    def __init__(self, spice, tmax_ps=S.TMAX_PS, det=True):
        super().__init__(spice, tmax_ps)
        self.det = det

    def b2_extra(self, c):
        if self.det:
            D.add_cal_trig(c, D.det_trig())

    def add_chain(self, c, ch, mode, cable_m, load, amp):
        r = super().add_chain(c, ch, mode, cable_m, load, amp)
        if ch == "ext" and self.det:
            D.add_cal_sync(c, D.det_sync())
        return r


def line(net, i=0):
    r = GEOM3["nets"][net]["edges"][i]["runs"][0]
    return GEOM3["layers"]["%s_w%.3f" % (r["layer"], r["width_mm"])]


# coupled section of case 6: one-way delay (ns), mean of the two lines
XT_TD = 1e-3 * XT["length_mm"] * 0.5 * (line("EXT_SYNC_GPIO")["td_ps_per_mm"] + line("_PULSE_OUT_CH2")["td_ps_per_mm"])


def stage_a3(M, drive=4, slew="slow", strength="typ"):
    """Rev 3 stage A. Same result format as Model.stage_a, so camera_delays / j12_delay / laser_delays
    of signal_sim take it. Extra key 'xt': largest change of the GP9 pad voltage within one and two
    delays of the coupled section (case 6)."""
    key = ("A3", drive, slew, strength, S.GATES["SN74LVC1G04"]["vcc"])
    if key in M.cache:
        return M.cache[key]
    c = M.ckt("rev3 stage A %s mA %s %s" % (drive, slew, strength))
    for name, pad in PADS:
        S.add_gpio(c, name, pad, drive, slew, strength)
    for n in ("PWM_Trig", "EXT_SYNC_GPIO", "_PULSE_OUT_CH1", "_PULSE_OUT_CH2"):
        c.net(n)
    S.add_r(c, "R9.1", "0", R3["r9"], "0805")
    S.add_r(c, "R77.1", "0", R3["r77"], "0805")
    S.add_r(c, "R17.1", "0", R3["r17"], "0805")
    S.add_r(c, "R18.1", "0", R3["r18"], "0805")
    S.add_input(c, "U5.2", S.GATES["SN74LVC1G04"]["ci_pF"], True)
    S.add_input(c, "U19.2", S.DRVC["ci_pF"], False)
    S.add_input(c, "U7.2", S.GATES["SN74AHCT1G08"]["ci_pF"], True)
    S.add_input(c, "U8.2", S.GATES["SN74AHCT1G08"]["ci_pF"], True)
    nodes = [p for _, p in PADS] + ["U5.2", "U19.2", "U7.2", "U8.2"]
    c.tran(T_END)
    t, w = M.sp.run(c.lines, [node(n) for n in nodes])
    u5, ahct, ucc = S.all_thresholds()
    ths = {p: [0.33, 1.65, 2.97] for _, p in PADS}
    ths.update({"U5.2": u5, "U19.2": ucc, "U7.2": ahct, "U8.2": ahct})
    res = {n: S.edge_stats(t, w[node(n)], ths[n], T_R, T_F, T_END) for n in nodes}
    tu = np.arange(0.0, T_END, 0.002)
    v = np.interp(tu, t, w[node(EXT_PAD)])
    res["xt"] = {}
    for lab, d in (("dv_td", XT_TD), ("dv_2td", 2 * XT_TD)):
        k = max(1, int(round(d / 0.002)))
        res["xt"][lab] = float(np.abs(v[k:] - v[:-k]).max())
    M.cache[key] = res
    return res


def t0_to(a, pad, edge, th):
    x = S.a_cross(a, pad, edge, th)
    return None if x is None else x - S.edge_t0(edge)


def skew_rows(M, stage, settings=((4, "slow"), (12, "fast"))):
    """Case 1 rows, as signal_sim case 1 makes them."""
    g = S.GATES["SN74AHCT1G08"]["vsw"]
    out = []
    for drive, slew in settings:
        for st in GPIO_CORNERS:
            a = stage(drive, slew, st)
            row = {"drive": drive, "slew": slew, "gpio": st}
            for edge in EDGES:
                sk = {}
                for lab, th in (("typ", g["typ"]), ("lo", g["min"]), ("hi", g["max"])):
                    t1, t2 = S.a_cross(a, "U7.2", edge, th), S.a_cross(a, "U8.2", edge, th)
                    sk[lab] = None if (t1 is None or t2 is None) else t1 - t2
                las = S.laser_delays(M, a, "typ", edge)
                row[edge] = {"u7_in": t0_to(a, "U7.2", edge, g["typ"]), "u8_in": t0_to(a, "U8.2", edge, g["typ"]),
                             "skew_in": sk, "j7": las["ch1"], "j8": las["ch2"], "skew_out": las["ch1"] - las["ch2"]}
            out.append(row)
    return out


def skew_range(rows, drive, slew):
    sel = [r for r in rows if r["drive"] == drive and r["slew"] == slew]
    vals = [r[e]["skew_in"][k] for r in sel for e in EDGES for k in ("typ", "lo", "hi") if r[e]["skew_in"][k] is not None]
    outs = [r[e]["skew_out"] for r in sel for e in EDGES]
    return (min(vals), max(vals)), (min(outs), max(outs))


def best_shift(off, cyc, nmax):
    """Whole PIO cycles to add to the GP9 edge (> 0 = J12 later) that bring off nearest to 0."""
    want = -int(round(off / cyc))
    n = max(-nmax, min(nmax, want))
    return n, off + n * cyc, want == n


def main():
    t_start = time.time()
    sp = S.Spice(S.KICAD_BIN)
    RES = {"meta": {"tmax_ps": S.TMAX_PS, "lump_mm": S.LUMP_MM, "geometry": "geometry_rev3.json"}}
    md = []
    P = lambda *s: md.extend(s)
    n3 = GEOM3["nets"]

    # ======================================================================= geometry
    geo = []
    for net in ("PWM_Trig", "EXT_SYNC_GPIO", "_PULSE_OUT_CH1", "_PULSE_OUT_CH2"):
        d = n3[net]
        geo.append([f"`{net}`", d["root"], f(d["total_len_mm"], 2), f(d["total_len_mm"] + d["pad_internal_len_mm"], 2), d["via_count"],
                    d["components"], d["independent_loops"], str(d["unreached_pads"]),
                    "; ".join("%s -> %s %.2f mm" % (e["a"], e["b"], e["len_mm"]) for e in d["edges"])])
    RES["geometry"] = geo
    assert all(n not in n3 for n in ("PWM_TRIG_TAP", "CH1_J10")), "geometry_rev3.json is not from a Rev 3 board"

    # ======================================================================= case 1
    use_vcam(1.8)
    use_geometry(GEOM2)
    M2 = S.Model(sp)
    c1_r2 = skew_rows(M2, lambda d, s, st: M2.stage_a("23", None, d, s, st))
    a2_typ = M2.stage_a("23", None, 4, "slow", "typ")
    r2_typ = {e: {"cam": S.camera_delays(M2, a2_typ, "typ", e), "j12": S.j12_delay(M2, a2_typ, "UCC27524_new", "typ", e),
                  "u5": t0_to(a2_typ, "U5.2", e, 0.9),
                  "u19": t0_to(a2_typ, "U19.2", e, S.drv_th(S.DRV["UCC27524_new"], "typ", e == "rise"))} for e in EDGES}
    # the Rev 2 rows must be the rows of the last signal_sim.py run (results.json), if that file is there
    r2_check = None
    try:
        old = json.load(open(os.path.join(HERE, "results.json")))["case1"]
        dmax = 0.0
        for r in c1_r2:
            o = [x for x in old if x["drive"] == r["drive"] and x["slew"] == r["slew"] and x["gpio"] == r["gpio"]
                 and x["j10"] == "23" and x["r19"] == S.BP["r19"]][0]
            for e in EDGES:
                dmax = max(dmax, abs(o[e]["skew_out"] - r[e]["skew_out"]), abs(o[e]["skew_in"]["typ"] - r[e]["skew_in"]["typ"]))
        r2_check = dmax
    except (OSError, KeyError, IndexError):
        pass

    use_geometry(GEOM3)
    M = Model3(sp)
    M0 = Model3(sp, det=False)                   # the board without the detector parts, for the differences
    A3 = lambda d=4, s="slow", st="typ": stage_a3(M, d, s, st)
    c1 = skew_rows(M, A3)
    RES["case1"] = {"rev3": c1, "rev2_j10_23": c1_r2, "rev2_max_difference_to_results_json": r2_check}

    P("## Geometry of the Rev 3 stage A nets", "",
      "From `geometry_rev3.json`. 'With pad copper' adds the track that lies inside a pad (not in the model, "
      "as in `signal_sim.py`).", "",
      table(["net", "source pad", "length (mm)", "with pad copper (mm)", "vias", "comps", "loops", "unreached", "branches"], geo), "",
      "The loop of `_PULSE_OUT_CH1` is 0.99 mm of track that starts and ends on the J14.17 pad. It is in "
      "`geometry.json` (Rev 2) too.", "")

    P("## Case 1: CH1 versus CH2 skew", "",
      "GP12 and GP13 switch at the same instant t0. Skew = CH1 minus CH2 (positive: CH1 late). U7.2 / U8.2: crossing "
      "of the AHCT threshold (1.4 V est; in brackets the skew at 0.8 V and at 2.0 V). J7 / J8: 50 %% into 50 ohm through "
      "1 m RG-58, all devices typical and identical on both channels. Rev 2 = `geometry.json` with J10 on 2-3 and "
      "R19 = %.0f ohm, calculated again in this run%s. Typical GPIO:" % (
          S.BP["r19"], "" if r2_check is None else " (largest difference to `results.json`: %.4f ns)" % r2_check), "")
    rows = []
    for board, data in (("Rev 2", c1_r2), ("Rev 3", c1)):
        for r in data:
            if r["gpio"] != "typ":
                continue
            for e in EDGES:
                x = r[e]
                rows.append([board, f"{r['drive']} mA {r['slew']}", e, f(x["u7_in"]), f(x["u8_in"]),
                             f"{f(x['skew_in']['typ'], 3)} [{f(x['skew_in']['lo'], 3)}, {f(x['skew_in']['hi'], 3)}]", f(x["skew_out"], 3)])
    P(table(["board", "GPIO", "edge", "t0 -> U7.2 (ns)", "t0 -> U8.2 (ns)", "skew at U7/U8 (ns)", "skew at J7/J8 (ns)"], rows), "")
    rows = []
    RES["case1"]["range"] = {}
    for drive, slew in ((4, "slow"), (12, "fast")):
        for board, data in (("Rev 2", c1_r2), ("Rev 3", c1)):
            a, b = skew_range(data, drive, slew)
            RES["case1"]["range"]["%s|%d|%s" % (board, drive, slew)] = {"in": a, "out": b}
            rows.append([f"{drive} mA {slew}", board, f"{a[0]:.3f} .. {a[1]:.3f}", f"{b[0]:.3f} .. {b[1]:.3f}"])
    P("Range over the strong / typical / weak GPIO corners, both edges and the AHCT threshold band:", "",
      table(["GPIO", "board", "skew at U7/U8 (ns)", "skew at J7/J8 (ns)"], rows), "",
      "On Rev 3 the two nets have the same branch (1.80 mm to R17 / R18) and the same length from the branch to "
      "the gate (32.65 mm). The length from the Pico pad to the branch differs: %.2f mm (CH1) and %.2f mm (CH2). "
      "U13 channel matching (SLUSFA9 tM 1 / 2 ns) comes on top, as in `results.md`." % (
          n3["_PULSE_OUT_CH1"]["edges"][1]["len_mm"], n3["_PULSE_OUT_CH2"]["edges"][0]["len_mm"]), "")

    # ======================================================================= cases 2-4 at 1.8 V, then 3.3 V
    ALL = GPIO_CORNERS + ("floor",)
    A = {st: A3(4, "slow", st) for st in ALL}
    pin50 = {st: {p: {e: t0_to(A[st], pad, e, 1.65) for e in EDGES} for p, pad in (("gp9", EXT_PAD), ("gp11", "J14.15"))} for st in ALL}
    JD, WAVE = {}, {}
    for dn in DIES:
        for mode, cab, ld in MODES:
            JD[dn + "|" + mode] = {e: {st: {cn: S.j12_delay(M, A[st], dn, cn, e, mode, cab, ld) for cn in CORNERS} for st in ALL}
                                   for e in EDGES}
            for cn in CORNERS:
                WAVE["%s|%s|%s" % (dn, mode, cn)] = M.stage_out(("ext",), dn, cn, mode, cab, ld)["ext"]
    JD0 = {dn + "|" + mode: {e: {st: {cn: S.j12_delay(M0, A[st], dn, cn, e, mode, cab, ld) for cn in CORNERS} for st in ALL}
                             for e in EDGES} for dn in DIES for mode, cab, ld in MODES}
    CAM, CAM0 = {}, {}
    CAM["1.8"] = {e: {st: {cn: S.camera_delays(M, A[st], cn, e) for cn in CORNERS} for st in ALL} for e in EDGES}
    CAM0["1.8"] = {e: {st: {cn: S.camera_delays(M0, A[st], cn, e) for cn in CORNERS} for st in ALL} for e in EDGES}
    SB = {"1.8": {cn: M.stage_b(cn) for cn in CORNERS}}
    u_in = {e: {"u5": t0_to(A["typ"], "U5.2", e, 0.9),
                "u19": t0_to(A["typ"], "U19.2", e, S.drv_th(S.DRV["UCC27524_new"], "typ", e == "rise"))} for e in EDGES}

    # edge quality (case 5), +VCAM 1.8 V: all pad settings
    ring = []

    def ring_row(a, drive, slew, st, vcam):
        b5, b19 = S.GATES["SN74LVC1G04"]["vsw"], S.DRV["UCC27524_new"]
        row = {"drive": drive, "slew": slew, "gpio": st, "vcam": vcam}
        for nd in ("J14.15", EXT_PAD, "U5.2", "U19.2"):
            row[nd] = {e: {"vmax": a[nd][e]["vmax"], "vmin": a[nd][e]["vmin"]} for e in EDGES}
        row["u5_rb"] = {"rise": a["U5.2"]["rise"][b5["max"]][1], "fall": a["U5.2"]["fall"][b5["min"]][1]}
        row["u19_rb"] = {"rise": a["U19.2"]["rise"][b19["vin_h"]["max"]][1], "fall": a["U19.2"]["fall"][b19["vin_l"]["min"]][1]}
        row["risk5"] = bool((row["u5_rb"]["rise"] is not None and row["u5_rb"]["rise"] < b5["max"]) or
                            (row["u5_rb"]["fall"] is not None and row["u5_rb"]["fall"] > b5["min"]))
        row["risk19"] = bool((row["u19_rb"]["rise"] is not None and row["u19_rb"]["rise"] < b19["vin_l"]["max"]) or
                             (row["u19_rb"]["fall"] is not None and row["u19_rb"]["fall"] > b19["vin_h"]["min"]))
        row["pin_over"] = bool(max(row[p][e]["vmax"] for p in ("J14.15", EXT_PAD) for e in EDGES) > S.G["abs_max_pin_V"])
        row["u5_band"] = [b5["min"], b5["max"]]
        return row

    for drive, slew in S.DRIVE_SETTINGS:
        for st in GPIO_CORNERS:
            ring.append(ring_row(A3(drive, slew, st), drive, slew, st, 1.8))
    XTA = {"%d|%s|%s" % (d, s, st): {"xt": A3(d, s, st)["xt"],
                                    "u8": {e: {th: t0_to(A3(d, s, st), "U8.2", e, th) for th in (0.8, 1.4, 2.0)} for e in EDGES}}
           for d, s in S.DRIVE_SETTINGS for st in GPIO_CORNERS}

    # hand checks and the time-step check (1.8 V)
    checks = []
    c = M.ckt("check: wavefront rev3")
    for i, (pad, net) in enumerate((("J14.15", "PWM_Trig"), (EXT_PAD, "EXT_SYNC_GPIO"))):
        c.add("Vs%d s%d 0 PWL(0 0 1n 0 1.005n 1)" % (i, i))
        c.R("s%d" % i, node(pad), line(net)["z0_ohm"])
        c.net(net)
    c.tran(4.0)
    t, w = sp.run(c.lines, [node("U5.2"), node("U19.2")])
    for pad, net in (("U5.2", "PWM_Trig"), ("U19.2", "EXT_SYNC_GPIO")):
        mm = [p for p in n3[net]["pads"] if p["pad"] == pad][0]["path_len_from_root_mm"]
        hand = mm * line(net)["td_ps_per_mm"] * 1e-3
        sim = S.cross(t, w[node(pad)], 0.05, True, 1.0) - 1.0
        checks.append(["first arrival %s -> %s (ideal step, no loads)" % (n3[net]["root"], pad),
                       "%.2f mm x %.3f ps/mm" % (mm, line(net)["td_ps_per_mm"]), f(hand, 3), f(sim, 3), f(sim - hand, 3)])
    for cn in CORNERS:
        amp = S.AMP[cn]
        d = S.DRV["UCC27524_new"]
        hand = S.OC["vdd12"][amp] * 50 / (50 + S.OC["r68"][amp] + d["roh"][cn])
        sim = WAVE["UCC27524_new|50|%s" % cn]["far"]["high"]
        checks.append(["J12 high into 50 ohm, %s" % amp, "VDD x 50 / (50 + R30 + ROH)", f(hand, 3), f(sim, 3), f(sim - hand, 3)])
    Mh = Model3(sp, S.TMAX_PS / 2)
    ah = stage_a3(Mh, 4, "slow", "typ")
    numc = []
    for e in EDGES:
        j1, j2 = JD["UCC27524_new|50"][e]["typ"]["typ"], S.j12_delay(Mh, ah, "UCC27524_new", "typ", e)
        k1, k2 = np.mean(CAM["1.8"][e]["typ"]["typ"]), np.mean(S.camera_delays(Mh, ah, "typ", e))
        numc.append([e, f(j1, 4), f(j2, 4), f(j2 - j1, 4), f(k1, 4), f(k2, 4), f(k2 - k1, 4)])
    RES["checks"], RES["numeric_check"] = checks, numc

    # +VCAM 3.3 V: camera gates of the block rev2.gates_3v3 (estimates)
    use_vcam(3.3)
    M33, M033 = Model3(sp), Model3(sp, det=False)
    A33 = {st: stage_a3(M33, 4, "slow", st) for st in ALL}
    CAM["3.3"] = {e: {st: {cn: S.camera_delays(M33, A33[st], cn, e) for cn in CORNERS} for st in ALL} for e in EDGES}
    CAM0["3.3"] = {e: {st: {cn: S.camera_delays(M033, A33[st], cn, e) for cn in CORNERS} for st in ALL} for e in EDGES}
    SB["3.3"] = {cn: M33.stage_b(cn) for cn in CORNERS}
    for st in GPIO_CORNERS:
        ring.append(ring_row(A33[st], 4, "slow", st, 3.3))
    use_vcam(1.8)

    # ----------------------------------------------------------------------- case 2 report
    RES["case2"] = {"cam": CAM, "cam_without_detector": CAM0, "pin50": pin50, "rev2_typ": r2_typ, "t0_to_inputs_typ": u_in}
    PAIRS = (("strong", "min"), ("typ", "typ"), ("weak", "max"), ("floor", "max"))
    P("## Case 2: GP11 edge to the camera trigger (J1-J6 pin 4)", "",
      "t0 = the GP11 internal edge (the PIO SET instant), GPIO at the reset default (4 mA, slow slew). Reference "
      "level at the header pin: VCAM / 2 (5 pF est per pin; the ribbon cable is not in this case). Corners as in "
      "`results.md`: min = strong GPIO with every device at its fast corner, typ = all typical, max = weak GPIO with "
      "every device at its slow corner, floor = GPIO on the RP2350 Table 1683 VOH/VOL limit with devices at max. "
      "The 3.3 V gate values are estimates (`rev2.gates_3v3`). Line 6 has the detector tap (R78 at 5.90 mm from U6.12).", "")
    rows = []
    for vc in ("1.8", "3.3"):
        for e in EDGES:
            for st, cn in PAIRS:
                v = CAM[vc][e][st][cn]
                rows.append([vc + " V", e, f"{st} / {cn}"] + [f(x) for x in v] + [f(float(np.mean(v))), f(max(v) - min(v), 3)])
    P(table(["+VCAM", "edge", "GPIO / devices", "J1", "J2", "J3", "J4", "J5", "J6", "mean", "J1-J6 spread"], rows), "")
    spread = max(max(v) - min(v) for vc in CAM for e in EDGES for st in ALL for cn in CORNERS for v in [CAM[vc][e][st][cn]])
    RES["case2"]["max_spread"] = spread
    P("Largest J1-J6 spread over all corners, both edges and both +VCAM settings: %.3f ns. Rev 2 for comparison "
      "(J10 on 2-3, typical, 1.8 V): mean %s ns (rise) and %s ns (fall); t0 to the U5.2 crossing of 0.9 V was %s / %s ns "
      "and is %s / %s ns on Rev 3." % (spread, f(float(np.mean(r2_typ["rise"]["cam"]))), f(float(np.mean(r2_typ["fall"]["cam"]))),
                                       f(r2_typ["rise"]["u5"]), f(r2_typ["fall"]["u5"]), f(u_in["rise"]["u5"]), f(u_in["fall"]["u5"])), "")
    # the detector tap on line 6: with the tap against the same board without the detector parts
    sp_of = lambda v: max(v) - min(v)
    rows, tap = [], []
    for vc in ("1.8", "3.3"):
        for e in EDGES:
            for st, cn in PAIRS:
                v, v0 = CAM[vc][e][st][cn], CAM0[vc][e][st][cn]
                ent = {"vcam": vc, "edge": e, "gpio": st, "devices": cn, "j6_without": v0[5], "j6_with": v[5], "j6_change_ps": 1e3 * (v[5] - v0[5]),
                       "others_change_ps": max(abs(1e3 * (a - b)) for a, b in zip(v[:5], v0[:5])), "spread_without": sp_of(v0), "spread_with": sp_of(v),
                       "j6_minus_mean_1_5_without": v0[5] - float(np.mean(v0[:5])), "j6_minus_mean_1_5_with": v[5] - float(np.mean(v[:5]))}
                tap.append(ent)
                rows.append([vc + " V", e, f"{st} / {cn}", f(v0[5], 3), f(v[5], 3), f(ent["j6_change_ps"], 0), f(ent["j6_minus_mean_1_5_without"], 3),
                             f(ent["j6_minus_mean_1_5_with"], 3), f(ent["spread_without"], 3), f(ent["spread_with"], 3)])
    allc = [(vc, e, st, cn) for vc in CAM for e in EDGES for st in ALL for cn in CORNERS]
    d6 = [1e3 * (CAM[vc][e][st][cn][5] - CAM0[vc][e][st][cn][5]) for vc, e, st, cn in allc]
    spread0 = max(sp_of(CAM0[vc][e][st][cn]) for vc, e, st, cn in allc)
    dsp = [1e3 * (sp_of(CAM[vc][e][st][cn]) - sp_of(CAM0[vc][e][st][cn])) for vc, e, st, cn in allc]
    b1 = {vc: {cn: {e: [SB[vc][cn]["b1"][p][e] for p in SB[vc][cn]["map"]] for e in EDGES} for cn in CORNERS} for vc in SB}
    RES["case2"].update(tap_rows=tap, max_spread_without_detector=spread0, j6_change_ps=[min(d6), max(d6)], spread_change_ps=[min(dsp), max(dsp)],
                        u5_out_to_u6_in=b1)
    P("### The detector tap on line 6", "",
      "The same board without the detector parts (no R78, no CAL_TRIG, no U26) against the board with them. "
      "'J6 minus J1-J5' = line 6 minus the mean of the lines 1 to 5.", "",
      table(["+VCAM", "edge", "GPIO / devices", "J6 without tap", "J6 with tap", "change (ps)", "J6 minus J1-J5, without", "with",
             "J1-J6 spread without", "with"], rows), "",
      "The tap makes line 6 later by %.0f ps to %.0f ps (all corners, both edges, both +VCAM settings). The lines 1 to 5 do not "
      "change. Largest J1-J6 spread: %.3f ns without the tap, %.3f ns with the tap. The change of the spread of one corner is "
      "%+.0f ps to %+.0f ps: where line 6 is the earliest line the tap makes the spread smaller, where it is the latest line the "
      "tap makes it larger." % (min(d6), max(d6), spread0, spread, min(dsp), max(dsp)), "",
      "Line 6 differs from the other lines without the tap also. The cause is the net `TRIG_N` (U5.4 to the six U6 inputs), not "
      "the camera line: U6.13 (line 6) is 4.17 mm from U5.4, the other inputs are 9.86 mm to 12.93 mm from U5.4 behind it. The edge at "
      "U6.13 starts first, then stays on a step while the other five inputs charge, then ends last. A U6 threshold low on the "
      "edge gives line 6 early; a threshold above the step gives it late. Time from the U5 output ramp start to the U6 input "
      "threshold (ns), inputs of the lines 1 to 6:", "",
      table(["+VCAM", "devices", "edge (GP11)", "line 1", "2", "3", "4", "5", "6", "6 minus mean of 1-5"],
            [[vc + " V", cn, e] + [f(x, 3) for x in b1[vc][cn][e]] + [f(b1[vc][cn][e][5] - float(np.mean(b1[vc][cn][e][:5])), 3)]
             for vc in ("1.8", "3.3") for cn in CORNERS for e in EDGES]), "")

    # ----------------------------------------------------------------------- case 3 report
    dj = [1e3 * (JD[k][e][st][cn] - JD0[k][e][st][cn]) for k in JD for e in EDGES for st in ALL for cn in CORNERS]
    RES["case3"] = {"j12": JD, "j12_without_detector": JD0, "detector_change_ps": [min(dj), max(dj)], "wave": WAVE}
    P("## Case 3: GP9 edge to J12", "",
      "t0 = the GP9 internal edge, 4 mA slow. 50 ohm mode: 50 % at a 50 ohm load through 1 m RG-58, minus the cable "
      "delay (= J12.1). Hi-Z mode: the same at a 1 Mohm || 15 pF load. 'From pin' subtracts the time from t0 to the "
      "50 % (1.65 V) crossing at the J14.12 pad. The J12 path does not depend on +VCAM.", "",
      table(["GPIO corner", "t0 -> J14.12 50 %, rise (ns)", "fall (ns)", "t0 -> J14.15 50 %, rise (ns)", "fall (ns)"],
            [[st, f(pin50[st]["gp9"]["rise"]), f(pin50[st]["gp9"]["fall"]), f(pin50[st]["gp11"]["rise"]), f(pin50[st]["gp11"]["fall"])]
             for st in ALL]), "")
    rows = []
    for dn in DIES:
        for mode, cab, ld in MODES:
            for e in EDGES:
                j = JD[dn + "|" + mode][e]
                rows.append([S.DRV[dn]["label"], MODE_NAME[mode], e, f(j["strong"]["min"]), f(j["typ"]["typ"]), f(j["weak"]["max"]),
                             f(j["floor"]["max"]), f(j["typ"]["typ"] - pin50["typ"]["gp9"][e])])
    P(table(["U19", "J21 mode", "edge", "min (ns)", "typ (ns)", "max (ns)", "floor (ns)", "typ from pin (ns)"], rows), "",
      "Rev 2 for comparison (GP11 through J10 on 2-3, new die, 50 ohm mode, typical): %s ns (rise), %s ns (fall); t0 to "
      "the U19.2 threshold was %s / %s ns and is %s / %s ns on Rev 3." % (
          f(r2_typ["rise"]["j12"]), f(r2_typ["fall"]["j12"]), f(r2_typ["rise"]["u19"]), f(r2_typ["fall"]["u19"]),
          f(u_in["rise"]["u19"]), f(u_in["fall"]["u19"])), "",
      "The detector parts on `EXT_SYNC_DRIVE_RAW` (R79 || C44, R80 || C45, R82, the CAL_SYNC track, U26 pin 2) are in these "
      "values. They change J12 by %+.1f ps to %+.1f ps against the same board without them (all dies, modes, corners and edges)." % (
          min(dj), max(dj)), "")

    # ----------------------------------------------------------------------- case 4 report
    def cm(vc, e, st, cn):
        return float(np.mean(CAM[vc][e][st][cn]))

    def offsets(vc, dn, mode, e):
        j = JD[dn + "|" + mode][e]
        typ = j["typ"]["typ"] - cm(vc, e, "typ", "typ")
        lo = min(j[st]["min"] - cm(vc, e, st, "max") for st in GPIO_CORNERS)
        hi = max(j[st]["max"] - cm(vc, e, st, "min") for st in GPIO_CORNERS)
        return {"min": lo, "typ": typ, "max": hi}

    nmax = R3["pio"]["shift_cycles"]
    clocks = [(mhz, 1e3 / mhz) for mhz in R3["pio"]["clk_mhz"]]
    c4, rows = [], []
    for vc in ("1.8", "3.3"):
        for dn in DIES:
            for mode, cab, ld in MODES:
                for e in EDGES:
                    off = offsets(vc, dn, mode, e)
                    for cn in CORNERS:
                        ent = {"vcam": vc, "die": dn, "mode": mode, "edge": e, "corner": cn, "offset": off[cn], "shift": {}}
                        cells = []
                        for mhz, cyc in clocks:
                            n, res, ok = best_shift(off[cn], cyc, nmax)
                            ent["shift"]["%g" % mhz] = {"cycles": n, "residual": res, "in_range": ok}
                            cells += ["%+d" % n if n else "0", f(res) + ("" if ok else " (limit)")]
                        c4.append(ent)
                        rows.append([vc + " V", "new" if dn.endswith("new") else "older", MODE_NAME[mode], e, cn, f(off[cn])] + cells)
    RES["case4"] = c4
    P("## Case 4: J12 minus camera trigger, and the PIO shift", "",
      "Offset = J12 minus the camera trigger (mean of J1-J6), GP9 and GP11 switching in the same PIO cycle (shift 0). "
      "Calculated as the offsets of `results.md`: the GPIO corner is shared by both paths and the device corners are "
      "taken independently (min = J12 fast and cameras slow, max = J12 slow and cameras fast); it is not a difference "
      "of table rows. Shift = whole PIO cycles added to the GP9 edge (EXTSYNCOFFSET; positive = J12 later), limited to "
      "+/- %d cycles; the cycle is %s. Residual = offset + shift x cycle. '(limit)' = the shift that would be needed is "
      "outside +/- %d cycles." % (nmax, " and ".join("%.3f ns at %g MHz" % (cyc, mhz) for mhz, cyc in clocks), nmax), "",
      table(["+VCAM", "U19 die", "J21 mode", "edge", "corner", "offset (ns)"] +
            [x for mhz, _ in clocks for x in ("shift at %g MHz (cycles)" % mhz, "residual (ns)")], rows), "")
    summ = {}
    for mhz, cyc in clocks:
        k = "%g" % mhz
        sh = [x["shift"][k] for x in c4]
        worst = max(c4, key=lambda x: abs(x["shift"][k]["residual"]))
        summ[k] = {"cycle": cyc, "worst_residual": worst["shift"][k]["residual"], "worst_case": {q: worst[q] for q in ("vcam", "die", "mode", "edge", "corner", "offset")},
                   "all_in_range": all(s["in_range"] for s in sh), "shift_min": min(s["cycles"] for s in sh), "shift_max": max(s["cycles"] for s in sh),
                   "not_covered": [{q: x[q] for q in ("vcam", "die", "mode", "edge", "corner", "offset")} for x in c4 if not x["shift"][k]["in_range"]],
                   "worst_residual_in_range": max([abs(s["residual"]) for s in sh if s["in_range"]] or [0.0])}
    offs = [x["offset"] for x in c4]
    # the same offsets without the detector parts
    cm0 = lambda vc, e, st, cn: float(np.mean(CAM0[vc][e][st][cn]))
    offs0 = []
    for vc in ("1.8", "3.3"):
        for dn in DIES:
            for mode, cab, ld in MODES:
                for e in EDGES:
                    j = JD0[dn + "|" + mode][e]
                    offs0 += [min(j[st]["min"] - cm0(vc, e, st, "max") for st in GPIO_CORNERS), j["typ"]["typ"] - cm0(vc, e, "typ", "typ"),
                              max(j[st]["max"] - cm0(vc, e, st, "min") for st in GPIO_CORNERS)]
    doff = [1e3 * (a - b) for a, b in zip(offs, offs0)]
    RES["case4_summary"] = {"offset_min": min(offs), "offset_max": max(offs), "clocks": summ,
                            "reach_ns": {k: nmax * v["cycle"] for k, v in summ.items()},
                            "without_detector": {"offset_min": min(offs0), "offset_max": max(offs0), "change_ps": [min(doff), max(doff)]}}
    P("Offsets from %.2f ns to %.2f ns over both +VCAM settings, both dies, both J21 modes and both edges. Without the detector "
      "parts the range is %.2f ns to %.2f ns; the detector parts change one offset by %+.1f ps to %+.1f ps." % (
          min(offs), max(offs), min(offs0), max(offs0), min(doff), max(doff)), "")
    # the same pairing with the GPIO on the Table 1683 floor (not a corner of the offsets of results.md)
    fl = [JD[dn + "|" + mode][e]["floor"][a] - cm(vc, e, "floor", b) for vc in ("1.8", "3.3") for dn in DIES for mode, _, _ in MODES
          for e in EDGES for a, b in (("min", "max"), ("max", "min"))]
    RES["case4_summary"]["floor_gpio"] = {"offset_min": min(fl), "offset_max": max(fl),
                                          "cycles_needed": {"%g" % mhz: [-int(round(max(fl) / cyc)), -int(round(min(fl) / cyc))] for mhz, cyc in clocks}}
    P("With both pads on the RP2350 Table 1683 VOH/VOL floor (not one of the corners above) the offsets are %.2f ns to %.2f ns; "
      "the largest needs %s." % (min(fl), max(fl), " and ".join("%+d cycles at %g MHz" % (-int(round(max(fl) / cyc)), mhz) for mhz, cyc in clocks)), "")
    for mhz, cyc in clocks:
        s = summ["%g" % mhz]
        w = s["worst_case"]
        P("- **%g MHz** (cycle %.3f ns, reach +/- %.2f ns): shifts used %+d .. %+d cycles. %s Largest residual %.2f ns "
          "(+VCAM %s V, %s die, %s mode, %s edge, %s corner, offset %.2f ns)." % (
              mhz, cyc, nmax * cyc, s["shift_min"], s["shift_max"],
              "Every offset rounds to a shift of at most %d cycles (limit %.2f ns = %.1f cycles; the largest offset leaves a margin "
              "of %.2f ns); the residual is at most half a cycle (%.2f ns)." % (
                  nmax, (nmax + 0.5) * cyc, nmax + 0.5, (nmax + 0.5) * cyc - max(abs(r["offset"]) for r in c4), cyc / 2) if s["all_in_range"]
              else "%d of %d offsets need more than %d cycles; for the others the residual is at most %.2f ns." % (
                  len(s["not_covered"]), len(c4), nmax, s["worst_residual_in_range"]),
              abs(s["worst_residual"]), w["vcam"], "new" if w["die"].endswith("new") else "older", MODE_NAME[w["mode"]], w["edge"], w["corner"], w["offset"]))
    P("", "One shift moves both edges of the pulse. The rise and the fall offsets of one row pair differ by up to %.2f ns, so "
      "a shift that is best for one edge leaves that difference on the other. The min and max columns are device "
      "limits; one board has one offset, which the shift is calibrated to (measure it on the board)." % max(
          abs(a["offset"] - b["offset"]) for a in c4 for b in c4
          if a["edge"] == "rise" and b["edge"] == "fall" and all(a[q] == b[q] for q in ("vcam", "die", "mode", "corner"))), "")

    # ----------------------------------------------------------------------- case 5 report
    RES["case5"] = ring
    rb = lambda x: "monotonic" if x is None else f(x)
    rows = []
    for r in ring:
        rows.append(["%.1f V" % r["vcam"], f"{r['drive']} mA {r['slew']}", r["gpio"],
                     f(r["J14.15"]["rise"]["vmax"]), f(r["J14.15"]["fall"]["vmin"]), f(r[EXT_PAD]["rise"]["vmax"]), f(r[EXT_PAD]["fall"]["vmin"]),
                     f(r["U5.2"]["rise"]["vmax"]), f(r["U5.2"]["fall"]["vmin"]), rb(r["u5_rb"]["rise"]), rb(r["u5_rb"]["fall"]), "yes" if r["risk5"] else "no",
                     f(r["U19.2"]["rise"]["vmax"]), f(r["U19.2"]["fall"]["vmin"]), rb(r["u19_rb"]["rise"]), rb(r["u19_rb"]["fall"]), "yes" if r["risk19"] else "no",
                     "yes" if r["pin_over"] else "no"])
    b5 = BASE_GATES["SN74LVC1G04"]["vsw"]
    b33 = R2["gates_3v3"]["SN74LVC1G04"]["vsw"]
    P("## Case 5: edge quality on PWM_Trig and EXT_SYNC_GPIO", "",
      "The same pad setting on GP9 and GP11; 4 mA slow is the reset default, which the firmware does not change. "
      "Limits as in `results.md`: pin = pad voltage above the absolute maximum %.1f V (RP2350 Table 1680); U5 risk = the "
      "ring-back re-enters the threshold band of U5 (%.2f-%.2f V at +VCAM 1.8 V, %.1f-%.1f V at 3.3 V; U5 has no "
      "hysteresis); U19 risk = the ring-back passes VIN_L max 1.2 V (rise) or VIN_H min 1.8 V (fall). Ring-back = "
      "the lowest value after the first peak of a rising edge (highest after the first dip of a falling edge), after "
      "the edge has left the band; 'monotonic' = no peak. The U5 input clamp to GND is modelled (est)." % (
          S.G["abs_max_pin_V"], b5["min"], b5["max"], b33["min"], b33["max"]), "",
      table(["+VCAM", "GP9 / GP11", "GPIO", "GP11 pin max (V)", "min (V)", "GP9 pin max (V)", "min (V)", "U5.2 max (V)", "min (V)",
             "U5 ring-back rise (V)", "fall (V)", "U5 risk", "U19.2 max (V)", "min (V)", "U19 ring-back rise (V)", "fall (V)", "U19 risk",
             "pin over %.1f V" % S.G["abs_max_pin_V"]], rows), "")
    dflt = [r for r in ring if r["drive"] == 4 and r["slew"] == "slow"]
    bad = [r for r in dflt if r["risk5"] or r["risk19"] or r["pin_over"]]
    RES["case5_default_ok"] = not bad
    P("Default setting (4 mA slow), all GPIO corners, both +VCAM settings: highest pad voltage %.2f V, lowest %.2f V; "
      "U5.2 %.2f V to %.2f V; U19.2 %.2f V to %.2f V. %s" % (
          max(r[p]["rise"]["vmax"] for r in dflt for p in ("J14.15", EXT_PAD)), min(r[p]["fall"]["vmin"] for r in dflt for p in ("J14.15", EXT_PAD)),
          min(r["U5.2"]["fall"]["vmin"] for r in dflt), max(r["U5.2"]["rise"]["vmax"] for r in dflt),
          min(r["U19.2"]["fall"]["vmin"] for r in dflt), max(r["U19.2"]["rise"]["vmax"] for r in dflt),
          "No limit is exceeded." if not bad else "Limits exceeded in %d rows (see the table)." % len(bad)), "")
    other = [r for r in ring if not (r["drive"] == 4 and r["slew"] == "slow") and (r["risk5"] or r["risk19"] or r["pin_over"])]
    if other:
        P("Other pad settings with a limit exceeded: " + ", ".join(sorted({"%d mA %s" % (r["drive"], r["slew"]) for r in other})) + ".", "")

    # ----------------------------------------------------------------------- case 6: hand estimate
    st = {d["name"]: d for d in GEOM3["stackup"]["layers"]}
    h = st["dielectric 1"]["thickness_mm"]
    dcen = XT["centre_mm"]
    kx = 1.0 / (1.0 + (dcen / h) ** 2)
    rows, c6 = [], {"h_mm": h, "centre_mm": dcen, "k": kx, "td_ns": XT_TD, "rows": []}
    for (drive, slew) in ((4, "slow"), (12, "fast")):
        key = ["%d|%s|%s" % (drive, slew, s) for s in GPIO_CORNERS]
        dv2 = max(XTA[k]["xt"]["dv_2td"] for k in key)
        dv1 = max(XTA[k]["xt"]["dv_td"] for k in key)
        vb, vf = kx * dv2, kx * dv1
        vrx = 2 * (vb + vf)
        # slowest victim edge between 0.8 V and 2.0 V at U8.2 (largest time shift for a given noise voltage)
        slope = min(1.2 / abs(XTA[k]["u8"][e][2.0] - XTA[k]["u8"][e][0.8]) for k in key for e in EDGES)
        ent = {"drive": drive, "slew": slew, "dv_2td": dv2, "dv_td": dv1, "v_back": vb, "v_fwd_bound": vf, "v_rx_bound": vrx,
               "victim_slope_v_per_ns": slope, "dt_bound_ns": vrx / slope}
        c6["rows"].append(ent)
        rows.append([f"{drive} mA {slew}", f(dv2, 3), f(1e3 * vb, 1), f(1e3 * vf, 1), f(1e3 * vrx, 1), f(slope, 2), f(1e3 * vrx / slope, 0)])
    # other close passes of EXT_SYNC_GPIO to the laser nets (rough bounds)
    orow = []
    for o in XT.get("other_passes", []):
        for ent in c6["rows"]:
            if o["kind"] == "plane":   # short run above the plane: the main-run noise scaled by k and by the length
                ko = 1.0 / (1.0 + (o["centre_mm"] / h) ** 2)
                v = 2 * ko * (ent["dv_2td"] + ent["dv_td"]) * o["length_mm"] / XT["length_mm"]
            else:                      # beside a through-hole pad (no plane below): capacitive, V = Cm L dV/dt Z
                v = o["cm_pf_per_mm"] * 1e-12 * o["length_mm"] * (ent["dv_2td"] / (2 * XT_TD * 1e-9)) * o["z_victim_ohm"]
            ent.setdefault("other_mV", {})[o["name"]] = 1e3 * v
            orow.append([o["name"], o["victim"], "%.2f" % o["length_mm"], "%.3f" % o["gap_mm"], "%d mA %s" % (ent["drive"], ent["slew"]), f(1e3 * v, 1)])
    for ent in c6["rows"]:
        ent["total_ch2_mV"] = 1e3 * ent["v_rx_bound"] + sum(ent.get("other_mV", {}).get(o["name"], 0.0)
                                                           for o in XT.get("other_passes", []) if o["victim"] == "_PULSE_OUT_CH2")
    RES["case6_hand_estimate"] = c6
    P("## Case 6: crosstalk EXT_SYNC_GPIO to _PULSE_OUT_CH2 (hand estimate, not a simulation)", "",
      "The model has no coupled lines, and the field solver of `extract_geometry.py` solves one track only. So this "
      "is a hand estimate; no ngspice run has the coupling in it.", "",
      "- Geometry, from the board file: the two tracks are parallel on F.Cu for %.1f mm (x = 172.0 to 176.0 mm), "
      "%.2f mm centre to centre (widths %.2f and %.2f mm, edge gap %.3f mm), %.4f mm above In1 (GND)." % (
          XT["length_mm"], dcen, XT["widths_mm"][0], XT["widths_mm"][1], XT["edge_gap_mm"], h),
      "- Coupling factor: k = 1 / (1 + (D / H)^2) = %.3f (H. Johnson, High-Speed Digital Design, chapter 5, rule for the crosstalk of two "
      "tracks above a solid plane; an approximation and an upper bound for a long coupled run. The GND fill beside the "
      "tracks and the solder mask are not in it.)" % kx,
      "- The coupled run is short: one-way delay TD = %.1f ps. Near-end (backward) noise = k x the change of the "
      "aggressor voltage within 2 TD. Far-end (forward) noise: taken as k x the change within TD (an assumption; "
      "the forward factor was not calculated). The aggressor voltage is the simulated GP9 pad waveform "
      "(largest value over the strong / typ / weak GPIO corners and both edges)." % (1e3 * XT_TD),
      "- Bound at U8.2 = 2 x (near-end + far-end): the near-end noise is taken as fully reflected at the GP12 pad, and "
      "the open end at U8.2 doubles the voltage.", "",
      table(["GP9 setting", "GP9 change within 2 TD (V)", "near-end noise (mV)", "far-end bound (mV)", "bound at U8.2 (mV)",
             "slowest CH2 edge at U8.2, 0.8-2.0 V (V/ns)", "bound on the CH2 edge shift (ps)"], rows), "",
      "The noise is present only while the GP9 edge passes the coupled run. It moves the CH2 edge only if the GP9 "
      "edge and the GP12 edge coincide within about a nanosecond. With GP12 static the bound compares with the AHCT "
      "limits VIL max 0.8 V and VIH min 2.0 V. The same factor applies in the other direction (GP12 edge onto "
      "U19.2; VIN_H typ minus VIN_L typ is 1.0 V). Not verified by a field solve or a measurement.", "")
    if orow:
        P("### Other close passes of `EXT_SYNC_GPIO` to the laser nets (rough bounds)", "",
          "The track also passes close to pads of the laser nets. Geometry from the board file (see `devices.json`, `rev3.xtalk.other_passes`).", "",
          "- Above the plane (U8 pin 2): the bound of the 4.0 mm run, with k for this distance, scaled by the length.",
          "- Beside the through-hole socket pads of J14 (no plane below the pads, so the plane rule does not apply): "
          "V = Cm x length x dV/dt x Z, with Cm = %.2f pF/mm (est, edge-to-edge capacitance of coplanar copper at this gap, rounded up), "
          "Z = %.0f ohm (the victim line in parallel with its driver, est) and dV/dt = the largest GP9 slope of the table above." % (
              XT["other_passes"][0]["cm_pf_per_mm"], XT["other_passes"][0]["z_victim_ohm"]), "",
          table(["pass", "victim", "length (mm)", "edge gap (mm)", "GP9 setting", "bound (mV)"], orow), "",
          "Sum of all bounds on `_PULSE_OUT_CH2`: " + ", ".join("%.0f mV at %d mA %s" % (e["total_ch2_mV"], e["drive"], e["slew"]) for e in c6["rows"]) +
          ". These are order-of-magnitude bounds, not simulations.", "")

    # ======================================================================= write
    elapsed = time.time() - t_start
    head = ["# Rev 3 simulation results", "",
            f"Generated by `rev3_sim.py` from `geometry_rev3.json` and `devices.json`. {sp.runs} ngspice runs, "
            f"{sp.points / 1e6:.1f} M time points, {elapsed:.0f} s. Maximum time step {S.TMAX_PS} ps. Models, corners and reference "
            "levels are those of `signal_sim.py`.", "",
            "Rev 3: J10 and R19 are removed. GP11 (J14.15) drives only U5.2 (`PWM_Trig`, pull-down R9). GP9 (J14.12) drives "
            "U19.2 on its own net (`EXT_SYNC_GPIO`, pull-down R77). The firmware can shift the GP9 pulse by whole PIO cycles "
            "against GP11.", "",
            "The self-calibration detector is in the model with typical part values (`cal_parts.py`, `cal_devices.json`): R78, the "
            "CAL_TRIG track and U26 pin 1 on camera line 6; R79 || C44, R80 || C45, R82, the CAL_SYNC track and U26 pin 2 on the U19 "
            "output. `cal_sim.py` gives the detector results.", "",
            "All times in ns, voltages in V. Many device values are estimates (see `devices.json` and the README); treat the "
            "typical columns as a model result, not a measurement.", "",
            "## Checks against hand calculations", "",
            table(["quantity", "hand calculation", "hand", "sim", "sim - hand"], checks), "",
            f"Time-step check (typical corner, 4 mA slow, +VCAM 1.8 V): maximum step {S.TMAX_PS} ps against {S.TMAX_PS / 2} ps.", "",
            table(["edge", "J12", "J12 half step", "difference", "camera", "camera half step", "difference"], numc), ""]
    RES["meta"].update(runs=sp.runs, seconds=elapsed)
    text = "\n".join(head + md)
    open(os.path.join(HERE, "results_rev3.md"), "w", encoding="utf-8").write(text)
    json.dump(RES, open(os.path.join(HERE, "results_rev3.json"), "w"), indent=1, default=lambda o: None)
    print(text)
    print(f"\nrev3_sim: {sp.runs} runs, {elapsed:.1f} s -> results_rev3.md")


if __name__ == "__main__":
    main()
