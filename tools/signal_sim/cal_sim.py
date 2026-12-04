"""cal_sim.py - the phase detector of the J12 self-calibration (Rev 3 board: U26, R78-R82, C44-C46).

Run as rev3_sim.py (python3 with numpy and libngspice on Linux; KiCad 10 Python on Windows):
    python3 cal_sim.py
Inputs: geometry_rev3.json, geometry.json and devices.json (through rev3_sim.py / signal_sim.py), and
cal_devices.json (through cal_parts.py: the detector parts, their track lengths and the constants of
src/extsync_cal.h).
Output: results_cal.md and results_cal.json next to this file.

The detector: U26 (SN74LVC1G86 on +VCAM) is an XOR of
  pin 1  CAL_TRIG  camera trigger line 6, tapped 5.9 mm from U6.12, through R78
  pin 2  CAL_SYNC  the U19 output (EXT_SYNC_DRIVE_RAW) through the divider R79 || C44 / R80 || C45
                   (node CAL_DIV) and the series resistor R82
The firmware (src/extsync_cal.h) gets D_measured = the mean, over the rising and the falling edge, of
t(CAL_SYNC crosses the U26 threshold) - t(CAL_TRIG crosses the U26 threshold).

D_true = the offset of rev3_sim.py case 4: J12 (50 % of the settled high level at the load, through 1 m
RG-58, minus the cable delay) minus the camera trigger (VCAM / 2 at J1-J6 pin 4 with 5 pF, mean of the
six lines). Here it is the mean of the rising and the falling edge, because one shift moves both edges.

bias = D_true - D_measured = the value for kExtSyncCalBiasFs in src/board.h.

The stages, the device models and the corners are those of signal_sim.py / rev3_sim.py. The detector
parts (cal_parts.py) are the same as in rev3_sim.py; this script changes their values over the corners.
"""
import copy
import json
import math
import os
import sys
import time

import numpy as np

import rev3_sim as R

S, D = R.S, R.D
HERE = os.path.dirname(os.path.abspath(__file__))
CAL, U26, PARTS, GEO, FW, PAD = D.CAL, D.U26, D.PARTS, D.GEO, D.FW, D.PAD
RT, CT, KT, CI = D.RT, D.CT, D.KT, D.CI
u26_th, det_sync, det_trig, sync_sets, sync_c_bottom = D.u26_th, D.det_sync, D.det_trig, D.sync_sets, D.sync_c_bottom
add_cal_trig, add_cal_sync = D.add_cal_trig, D.add_cal_sync
node, f, table, cross = S.node, S.f, S.table, S.cross
EDGES, CORNERS, GPIO_CORNERS = S.EDGES, S.CORNERS, S.GPIO_CORNERS
DIES, MODES, MODE_NAME = R.DIES, R.MODES, R.MODE_NAME
VCAMS = ("1.8", "3.3")
THS = ("lo", "typ", "hi")
CLOCKS = tuple(R.R3["pio"]["clk_mhz"])
INS = {1: 2, 3: 4, 5: 6, 9: 8, 11: 10, 13: 12}     # U6 nA -> nY, as Model.stage_b
PIN6 = 13                                           # U6 input of line 6 (output pin 12)
COAX = S.DEV["coax"]["td_ns_per_m"]
DIE_NAME = {"UCC27524_new": "new", "UCC27524_legacy": "older"}
R82 = PARTS["r82"]
SYNC_SETS = sync_sets()            # the board: R82 fitted
TRIG_SETS = D.TRIG_SETS


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def dkey(d):
    return None if d is None else tuple(sorted(d.items()))


# ----------------------------------------------------------------------------- model
class CalModel(S.Model):
    """signal_sim Model with the CAL_SYNC parts on the U19 output (sync = None: the board without the detector)."""

    def __init__(self, spice, sync=None, tmax_ps=S.TMAX_PS):
        super().__init__(spice, tmax_ps)
        self.sync = sync

    def add_chain(self, c, ch, mode, cable_m, load, amp):
        r = super().add_chain(c, ch, mode, cable_m, load, amp)
        if ch == "ext" and self.sync is not None:
            add_cal_sync(c, self.sync)
        return r


def base_stage_b(M, corner):
    """Model.stage_b without the detector parts (B1 does not change with the tap)."""
    R.use_geometry(R.GEOM3)
    return S.Model.stage_b(M, corner)


def stage_b2(M, corner, trig):
    """U6 output ramp start -> J1..J6 pin 4 (VCAM / 2) and -> U26 pin 1 (U26 threshold corners).
    trig = None: no detector parts (must give the B2 values of Model.stage_b)."""
    g6 = S.GATES["SN74LVC04A"]
    vcc = g6["vcc"]
    key = ("B2cal", corner, vcc, dkey(trig))
    if key in M.cache:
        return M.cache[key]
    R.use_geometry(R.GEOM3)
    ta, tb, te = 5.0, 45.0, 85.0
    vm = vcc / 2
    c = M.ckt("stage B2 %s, detector %s" % (corner, "on" if trig else "off"))
    r = g6["rout"][corner]
    for i, (p, q) in enumerate(INS.items()):
        S.add_switch_out(c, f"u6y{q}", node(f"U6.{q}"), vcc, r, r, g6["ramp_ns_est"][corner], ta, tb, start_high=False)
        c.cam_net(f"Trigger{i + 1}")
        c.C(node(f"J{i + 1}.4"), S.DEV["loads"]["camera_pF_est"])
    nodes = [node(f"J{i}.4") for i in range(1, 7)]
    if trig is not None:
        add_cal_trig(c, trig)
        nodes.append(node("U26.1"))
    c.tran(te)
    t, w = M.sp.run(c.lines, nodes)
    R.use_geometry(R.GEOM3)
    res = {"J": {}, "cal": None}
    for i in range(1, 7):
        v = w[node(f"J{i}.4")]
        d = {"rise": cross(t, v, vm, True, ta, tb) - ta, "fall": cross(t, v, vm, False, tb, te) - tb,
             "vmax": float(v.max()), "vmin": float(v.min())}
        d["tr_20_80"] = cross(t, v, 0.8 * vcc, True, ta, tb) - cross(t, v, 0.2 * vcc, True, ta, tb)
        d["tf_80_20"] = cross(t, v, 0.2 * vcc, False, tb, te) - cross(t, v, 0.8 * vcc, False, tb, te)
        res["J"][i] = d
    if trig is not None:
        v = w[node("U26.1")]
        res["cal"] = {}
        for lab, th in u26_th("%.1f" % vcc).items():
            dv = 0.02 * vcc
            res["cal"][lab] = {
                "rise": cross(t, v, th, True, ta, tb) - ta, "fall": cross(t, v, th, False, tb, te) - tb,
                "dtdv_rise": (cross(t, v, th + dv, True, ta, tb) - cross(t, v, th - dv, True, ta, tb)) / (2 * dv),
                "dtdv_fall": (cross(t, v, th - dv, False, tb, te) - cross(t, v, th + dv, False, tb, te)) / (2 * dv)}
        res["cal_vmax"], res["cal_vmin"] = float(v.max()), float(v.min())
    M.cache[key] = res
    return res


def cam_parts(M, corner, trig):
    """Per edge: 'true' = mean over J1-J6 of (B1 + B2), 'lines' = the six values, 'cal' = B1 of line 6 +
    tap -> U26 pin 1 per threshold corner. All relative to the U5 output ramp start, without the U6 delay."""
    b1 = base_stage_b(M, corner)["b1"]
    b2 = stage_b2(M, corner, trig)
    out = {}
    for e in EDGES:
        lines = [b1[p][e] + b2["J"][i + 1][e] for i, p in enumerate(INS)]
        out[e] = {"lines": lines, "true": float(np.mean(lines)),
                  "cal": None if trig is None else {lab: b1[PIN6][e] + b2["cal"][lab][e] for lab in THS}}
    return out


def sync_run(M, dname, corner, mode, cable_m, load, pulses, t_end, vdd=None, tmax=None):
    """U19 output with a list of pulses (ramp start, ramp-down start) in ns. Returns t and the waveforms."""
    key = ("CS", dname, corner, mode, cable_m, load, tuple(pulses), t_end, vdd, tmax)
    if key in M.cache:
        return M.cache[key]
    R.use_geometry(R.GEOM3)
    d = S.DRV[dname]
    amp = S.AMP[corner]
    vhi = S.OC["vdd12"][amp] if vdd is None else vdd
    c = S.Ckt("stage C train %s %s %s" % (dname, corner, mode), tmax or TRAIN_TMAX_PS)
    ramp = S.DRVC["ramp_ns"][corner]
    pts = ["0 0"]
    for ta, tb in pulses:
        pts += ["%.6gn 0" % ta, "%.6gn %g" % (ta + ramp, vhi), "%.6gn %g" % (tb, vhi), "%.6gn 0" % (tb + ramp)]
    out = node("U19.7")
    c.add("Vextd extd_s 0 PWL(%s)" % " ".join(pts),
          "Bextd extd_s %s I=(V(extd_s)-V(%s))/(%.6g+(%.6g)*V(extd_s)/%g)" % (out, out, d["rol"][corner], d["roh"][corner] - d["rol"][corner], vhi))
    j, far = M.add_chain(c, "ext", mode, cable_m, load, amp)
    nodes = [out, far] + ([node("U26.2")] if M.sync is not None else [])
    c.tran(t_end)
    t, w = M.sp.run(c.lines, nodes)
    res = (t, w[out], w[far], w.get(node("U26.2")))
    M.cache[key] = res
    return res


TRAIN_PULSES = {150.0: 2, 300.0: 3}       # pulses simulated; the last one is measured
TRAIN_TMAX_PS = 10.0                      # time step of the long U19 output runs (checked against 2.5 ps in the report)


def cal_out(M, dname, corner, mode, cable_m, load, clk, extra=0, tmax=None):
    """The calibration pulse train (width 24 cycles, period 64 cycles) at the U19 output. Times are relative
    to the ramp start of each edge of the last pulse: CAL_SYNC at U26 pin 2 per +VCAM and threshold corner,
    and J12 (50 % at the load, minus the cable delay)."""
    key = ("CO", dname, corner, mode, cable_m, load, clk, extra, tmax)
    if key in M.cache:
        return M.cache[key]
    cyc = 1e3 / clk
    wid, per = FW["width_cycles"] * cyc, FW["period_cycles"] * cyc
    n = TRAIN_PULSES[clk] + extra
    t0 = 2.0
    pulses = [(t0 + i * per, t0 + i * per + wid) for i in range(n)]
    tr, tf = pulses[-1]
    te = tf + 60.0
    t, vd, vfar, vs = sync_run(M, dname, corner, mode, cable_m, load, pulses, te, tmax=tmax)
    res = {"sync": {}, "first": {}}
    for vc in VCAMS:
        res["sync"][vc], res["first"][vc] = {}, {}
        for lab, th in u26_th(vc).items():
            a, b = pulses[0]
            nc = [ncross(t, vs, th, tr - 5.0, tf - 5.0), ncross(t, vs, th, tf - 5.0, te), ncross(t, vs, th, a - 1.0, b - 5.0)]
            xr, xf = cross(t, vs, th, True, tr - 5.0, tf), cross(t, vs, th, False, tf - 5.0, te)
            ok = nc[0] == 1 and nc[1] == 1 and xr is not None and xf is not None
            # clean = the CAL_SYNC edge crosses the threshold one time (no ringing through the threshold)
            res["sync"][vc][lab] = {"rise": xr - tr if ok else None, "fall": xf - tf if ok else None, "clean": ok, "crossings": nc[:2]}
            ok1 = nc[2] == 1
            res["first"][vc][lab] = {"rise": cross(t, vs, th, True, a - 1.0, b) - a if ok1 else None,
                                     "fall": cross(t, vs, th, False, b - 5.0, b + 60.0) - b if ok1 else None}
    hi = float(vfar[(t > tf - 5) & (t < tf)].mean())
    res["j12"] = {"rise": cross(t, vfar, 0.5 * hi, True, tr, tf) - tr - COAX * cable_m,
                  "fall": cross(t, vfar, 0.5 * hi, False, tf, te) - tf - COAX * cable_m, "high": hi}
    m = (t >= tr - 20.0)
    drv_hi = float(vd[(t > tf - 5) & (t < tf)].mean())
    res["wave"] = {"vmax": float(vs[m].max()), "vmin": float(vs[m].min()), "before_fall": float(vs[(t > tf - 1) & (t < tf)].mean()),
                   "before_rise": float(vs[(t > tr - 1) & (t < tr)].mean()), "drv_high": drv_hi,
                   "dc_high": drv_hi * M.sync["r80"] / (M.sync["r79"] + M.sync["r80"])}
    M.cache[key] = res
    return res


def ncross(t, v, th, t_from, t_to):
    """Number of crossings of th (both directions) in a window."""
    m = (t >= t_from) & (t <= t_to)
    a = v[m] >= th
    return int(np.count_nonzero(a[1:] != a[:-1]))


def j_parts(M, dname, corner, mode, cable_m, load, clk):
    """Per edge, relative to the U19 output ramp start: 'true' = J12 as rev3_sim.py (single pulse of
    Model.stage_out), 'sync' = CAL_SYNC at U26 pin 2 in the calibration pulse train."""
    R.use_geometry(R.GEOM3)
    o = M.stage_out(("ext",), dname, corner, mode, cable_m, load)["ext"]["far"]
    co = cal_out(M, dname, corner, mode, cable_m, load, clk)
    return {e: {"true": o["t_rise" if e == "rise" else "t_fall"] - COAX * cable_m,
                "sync": {vc: {lab: co["sync"][vc][lab][e] for lab in THS} for vc in VCAMS},
                "clean": {vc: {lab: co["sync"][vc][lab]["clean"] for lab in THS} for vc in VCAMS},
                "j12_train": co["j12"][e]} for e in EDGES}


# ----------------------------------------------------------------------------- XOR output and the firmware fit
def xor_high(x_r, x_f, edge_ns):
    """High time of the XOR output in one period. Model: an ideal XOR of the two threshold crossings, then
    a linear output edge of edge_ns (0-100 %). A pulse of |x| >= edge_ns reaches the rail and has the area
    VCC x |x|. A shorter pulse is a triangle with the area VCC x x^2 / edge_ns. The propagation delay moves
    the pulse and does not change its area."""
    def one(x):
        x = abs(x)
        return x if x >= edge_ns else x * x / max(edge_ns, 1e-9)
    return one(x_r) + one(x_f)


def detector_counts(x_r, x_f, cyc, vcam, edge_ns):
    """Mean ADC value (counts) for each offset n = -8 .. +8 cycles. x_r, x_f = CAL_SYNC minus CAL_TRIG at the
    U26 pins with offset 0, rising and falling edge."""
    k = FW["lead_cycles"]
    per = FW["period_cycles"] * cyc
    return [(FW["v0_V_est"] + vcam * xor_high(x_r + n * cyc, x_f + n * cyc, edge_ns) / per) / FW["adc_ref_V"] * FW["adc_max"]
            for n in range(-k, k + 1)]


def fw_fit(v):
    """Port of extSyncCalFit() (src/extsync_cal.h). Returns (status, vertex in cycles or None)."""
    K = FW["lead_cycles"]
    NP = 2 * K + 1
    v = np.asarray(v, float)
    nof = lambda i: float(i - K)

    def fit_line(lo, hi):
        n = np.array([nof(i) for i in range(lo, hi + 1)])
        y = v[lo:hi + 1]
        b = float(((n - n.mean()) * (y - y.mean())).sum() / ((n - n.mean()) ** 2).sum())
        a = float(y.mean() - b * n.mean())
        return a, b, float(np.abs(y - a - b * n).max())

    def fit_level(lo, hi, b):
        n = np.array([nof(i) for i in range(lo, hi + 1)])
        y = v[lo:hi + 1]
        a = float((y - b * n).mean())
        return a, b, float(np.abs(y - a - b * n).max())

    def resid_ok(line, slope):
        return line[2] <= FW["resid_slope"] * slope + FW["resid_counts"]

    def vertex(l_end, r_start, vmin):
        nl, nr = l_end + 1, NP - r_start
        left_long = nl >= nr
        lg = fit_line(0, l_end) if left_long else fit_line(r_start, NP - 1)
        s_lo, s_hi = (r_start, NP - 1) if left_long else (0, l_end)
        ns = s_hi - s_lo + 1
        slope = abs(lg[1])
        if not ((-lg[1] if left_long else lg[1]) >= FW["min_slope"]):
            return None
        if ns >= 3:
            sh = fit_line(s_lo, s_hi)
            if not (sh[1] * lg[1] < 0) or abs(abs(sh[1]) - slope) > FW["slope_tol"] * 0.5 * (abs(sh[1]) + slope):
                return None
        else:
            if ns == 2 and abs(v[s_hi] - v[s_lo] + lg[1]) > FW["two_point_tol"] * slope:
                return None
            if not (v[s_lo if left_long else s_hi] - vmin >= 0.5 * slope):
                return None
            sh = fit_level(s_lo, s_hi, -lg[1])
        if not resid_ok(lg, slope) or not resid_ok(sh, slope):
            return None
        return (sh[0] - lg[0]) / (lg[1] - sh[1])

    imin, lo, hi = int(np.argmin(v)), float(v.min()), float(v.max())
    if hi >= FW["clip_high"]:
        return "Saturated", None
    if hi - lo < FW["flat_span"]:
        return ("NoSignal" if v.mean() < FW["no_signal_mean"] else "NoPulse"), None
    l_end, r_start = imin - 2, imin + 2
    if l_end < 0 or r_start >= NP:
        left_missing = l_end < 0
        a, b, r = fit_line(r_start, NP - 1) if left_missing else fit_line(0, l_end)
        slope = b if left_missing else -b
        if slope >= FW["min_slope"] and r <= FW["resid_slope"] * slope + FW["resid_counts"]:
            return ("TooLate" if left_missing else "TooEarly"), None
        return "BadShape", None
    n0 = vertex(l_end, r_start, lo)
    if n0 is None:
        return "BadShape", None
    l_end = int(math.floor(n0 - FW["guard_cycles"])) + K
    r_start = int(math.ceil(n0 + FW["guard_cycles"])) + K
    if l_end < 0:
        return "TooLate", None
    if r_start >= NP:
        return "TooEarly", None
    n0 = vertex(l_end, r_start, lo)
    return ("Ok", n0) if n0 is not None else ("BadShape", None)


# ----------------------------------------------------------------------------- main
def mean2(d):
    return None if d["rise"] is None or d["fall"] is None else 0.5 * (d["rise"] + d["fall"])


def sub(a, b):
    return None if a is None or b is None else a - b


def rng(vals):
    vals = [v for v in vals if v is not None]
    return (min(vals), max(vals)) if vals else (None, None)


def disk_cache(sp, folder):
    """Keep each ngspice result in a file (name = hash of the netlist). For work on the report text only:
    set CAL_SIM_CACHE to a folder. Without it every run is simulated."""
    import hashlib
    import pickle
    os.makedirs(folder, exist_ok=True)
    raw = sp.run

    def run(lines, nodes):
        h = hashlib.sha256(("\n".join(lines) + "|" + ",".join(nodes)).encode()).hexdigest()
        fn = os.path.join(folder, h + ".pkl")
        if os.path.exists(fn):
            t, w = pickle.load(open(fn, "rb"))
            sp.runs += 1
            sp.points += len(t)
            return t, w
        t, w = raw(lines, nodes)
        pickle.dump((t.astype(np.float64), {k: v.astype(np.float32) for k, v in w.items()}), open(fn, "wb"))
        return t, w
    sp.run = run


def main():
    t_start = time.time()
    R.use_geometry(R.GEOM3)
    sp = S.Spice(S.KICAD_BIN)
    if os.environ.get("CAL_SIM_CACHE"):
        disk_cache(sp, os.environ["CAL_SIM_CACHE"])
    RES = {"meta": {"tmax_ps": S.TMAX_PS, "train_tmax_ps": TRAIN_TMAX_PS, "geometry": "geometry_rev3.json + cal_devices.json", "devices": "devices.json + cal_devices.json"}}
    md = []
    P = lambda *s: md.extend(s)
    cab, modes = 1.0, {m: (c_, ld) for m, c_, ld in MODES}
    JK = [(dn, m) for dn in DIES for m, _, _ in MODES]

    # ======================================================================= J12 side (does not depend on +VCAM)
    # MJ[set]: one model for each corner set of the CAL_SYNC parts; MJ[None]: the board without the detector
    MJ = {None: CalModel(sp)}
    for name, d in SYNC_SETS.items():
        MJ[name] = CalModel(sp, d)
    JP, JP0 = {}, {}           # JP[set][die|mode][corner][clk] = j_parts; JP0: the same with a 0 ohm link in the place of R82
    for jp, sets, lab in ((JP, SYNC_SETS, "board"), (JP0, sync_sets(0.0), "without R82")):
        for name, d in sets.items():
            mj = MJ[name] if jp is JP else CalModel(sp, d)
            mj.cache.update({k_: v_ for k_, v_ in MJ[None].cache.items() if k_[0] == "drv"})
            jp[name] = {}
            for dn, m in JK:
                jp[name][dn + "|" + m] = {cn: {clk: j_parts(mj, dn, cn, m, cab, modes[m][1], clk) for clk in CLOCKS} for cn in CORNERS}
            log("cal_sim: J12 side, %s, detector set '%s' done (%d runs, %.0f s)" % (lab, name, sp.runs, time.time() - t_start))
    J0 = {dn + "|" + m: {cn: {e: MJ[None].stage_out(("ext",), dn, cn, m, cab, modes[m][1])["ext"]["far"]["t_rise" if e == "rise" else "t_fall"] - COAX * cab
                              for e in EDGES} for cn in CORNERS} for dn, m in JK}

    def jterm(name, jk, cn, clk, vc, th, src=None, jp=None):
        """mean over the edges of (J12 - CAL_SYNC), ns. None: CAL_SYNC crosses the threshold more than one time."""
        p = (src or (jp or JP)[name][jk][cn])[clk]
        if not p["rise"]["clean"][vc][th]:
            return None
        return 0.5 * sum(p[e]["true"] - p[e]["sync"][vc][th] for e in EDGES)

    # ======================================================================= camera side, per +VCAM
    MC, A, CP, C0, B2 = {}, {}, {}, {}, {}
    for vc in VCAMS:
        R.use_vcam(float(vc))
        M = MC[vc] = CalModel(sp)
        A[vc] = {st: R.stage_a3(M, 4, "slow", st) for st in GPIO_CORNERS}
        CP[vc] = {name: {cn: cam_parts(M, cn, d) for cn in CORNERS} for name, d in TRIG_SETS.items()}
        C0[vc] = {cn: cam_parts(M, cn, None) for cn in CORNERS}
        B2[vc] = {name: {cn: stage_b2(M, cn, d) for cn in CORNERS} for name, d in list(TRIG_SETS.items()) + [("none", None)]}
        for cn in CORNERS:                      # stage_b2 without the detector = Model.stage_b
            ref = base_stage_b(M, cn)["b2"]
            assert all(abs(ref[i][e] - B2[vc]["none"][cn]["J"][i][e]) < 1e-6 for i in range(1, 7) for e in EDGES)
        log("cal_sim: camera side at +VCAM %s V done (%d runs, %.0f s)" % (vc, sp.runs, time.time() - t_start))
        # gate delays of this +VCAM, taken while the gates are set
        M.tg = {cn: {e: M.gate_tint("SN74LVC1G04", cn, e == "rise")["tint"] + M.gate_tint("SN74LVC04A", cn, e != "rise")["tint"] for e in EDGES} for cn in CORNERS}
        M.tin5 = {st: {cn: {e: S.a_cross(A[vc][st], "U5.2", e, S.vth(S.GATES["SN74LVC1G04"]["vsw"], cn, e == "rise")) - S.edge_t0(e) for e in EDGES}
                       for cn in CORNERS} for st in GPIO_CORNERS}

    def cterm(vc, name, cn, th):
        """mean over the edges of (camera mean of J1-J6 - CAL_TRIG), ns"""
        p = CP[vc][name][cn]
        return 0.5 * sum(p[e]["true"] - p[e]["cal"][th] for e in EDGES)

    # one-at-a-time changes of the detector parts (typical devices, new die, 50 ohm mode, 150 MHz)
    R.use_vcam(1.8)
    sens_s = {}
    for lab, kw in (("U26 pin 2 input C min", dict(ci=CI["min"])), ("U26 pin 2 input C max", dict(ci=CI["max"])),
                    ("CAL_SYNC track C -20 %", dict(ktr=1 - KT)), ("CAL_SYNC track C +20 %", dict(ktr=1 + KT)),
                    ("C44 -5 %", dict(c44=PARTS["c44_pF"] * (1 - CT))), ("C44 +5 %", dict(c44=PARTS["c44_pF"] * (1 + CT))),
                    ("C45 -5 %", dict(c45=PARTS["c45_pF"] * (1 - CT))), ("C45 +5 %", dict(c45=PARTS["c45_pF"] * (1 + CT))),
                    ("R79 +1 %, R80 -1 %", dict(r79=PARTS["r79"] * (1 + RT), r80=PARTS["r80"] * (1 - RT))),
                    ("R79 -1 %, R80 +1 %", dict(r79=PARTS["r79"] * (1 - RT), r80=PARTS["r80"] * (1 + RT))),
                    ("R82 -1 %", dict(r82=R82 * (1 - RT))), ("R82 +1 %", dict(r82=R82 * (1 + RT)))):
        m_ = CalModel(sp, det_sync(**kw))
        m_.cache.update({k_: v_ for k_, v_ in MJ["typ"].cache.items() if k_[0] in ("gate", "drv")})
        sens_s[lab] = {150.0: j_parts(m_, DIES[0], "typ", "50", cab, "50", 150.0)}
    sens_t = {}
    for vc in VCAMS:
        R.use_vcam(float(vc))
        sens_t[vc] = {}
        for lab, kw in (("U26 pin 1 input C min", dict(ci=CI["min"])), ("U26 pin 1 input C max", dict(ci=CI["max"])),
                        ("CAL_TRIG track C -20 %", dict(ktr=1 - KT)), ("CAL_TRIG track C +20 %", dict(ktr=1 + KT)),
                        ("R78 -1 %", dict(r78=PARTS["r78"] * (1 - RT))), ("R78 +1 %", dict(r78=PARTS["r78"] * (1 + RT)))):
            sens_t[vc][lab] = cam_parts(MC[vc], "typ", det_trig(**kw))
    R.use_vcam(1.8)
    log("cal_sim: sensitivities done (%d runs, %.0f s)" % (sp.runs, time.time() - t_start))

    # ======================================================================= D_true, D_measured (full paths)
    def tin19(vc, st, dn, cn, e):
        return (S.a_cross(A[vc][st], "U19.2", e, S.drv_th(S.DRV[dn], cn, e == "rise")) - S.edge_t0(e)
                + MJ["typ"].drv_tint(dn, cn, e == "rise")["tint"])

    def d_true(vc, dn, m, st, cj, cc, e, det=True):
        jk = dn + "|" + m
        j = tin19(vc, st, dn, cj, e) + (JP["typ"][jk][cj][150.0][e]["true"] if det else J0[jk][cj][e])
        k = MC[vc].tin5[st][cc][e] + MC[vc].tg[cc][e] + (CP[vc]["typ"] if det else C0[vc])[cc][e]["true"]
        return j - k

    def d_meas(vc, dn, m, st, cj, cc, e, clk, th="typ"):
        jk = dn + "|" + m
        if not JP["typ"][jk][cj][clk][e]["clean"][vc][th]:
            return None
        j = tin19(vc, st, dn, cj, e) + JP["typ"][jk][cj][clk][e]["sync"][vc][th]
        k = MC[vc].tin5[st][cc][e] + MC[vc].tg[cc][e] + CP[vc]["typ"][cc][e]["cal"][th]
        return j - k

    def pairing(fn):
        """min / typ / max as rev3_sim.py case 4: the GPIO corner is shared, the device corners are opposite."""
        lo = min(((fn(st, "min", "max"), (st, "min", "max")) for st in GPIO_CORNERS), key=lambda x: x[0])
        hi = max(((fn(st, "max", "min"), (st, "max", "min")) for st in GPIO_CORNERS), key=lambda x: x[0])
        return {"min": lo, "typ": (fn("typ", "typ", "typ"), ("typ", "typ", "typ")), "max": hi}

    # check: the offsets (with the detector parts) are those of results_rev3.json; without the parts, its 'without_detector' range
    off1, off0 = [], []
    for vc in VCAMS:
        for dn, m in JK:
            for e in EDGES:
                pr = pairing(lambda st, cj, cc: d_true(vc, dn, m, st, cj, cc, e))
                off1 += [{"vcam": vc, "die": dn, "mode": m, "edge": e, "corner": k, "offset": pr[k][0]} for k in CORNERS]
                pr = pairing(lambda st, cj, cc: d_true(vc, dn, m, st, cj, cc, e, det=False))
                off0 += [pr[k][0] for k in CORNERS]
    rev3_check, rev3_check0 = None, None
    try:
        r3 = json.load(open(os.path.join(HERE, "results_rev3.json")))
        old = r3["case4"]
        rev3_check = max(abs(o["offset"] - [x for x in old if all(x[q] == o[q] for q in ("vcam", "die", "mode", "edge", "corner"))][0]["offset"]) for o in off1)
        w0 = r3["case4_summary"]["without_detector"]
        rev3_check0 = max(abs(min(off0) - w0["offset_min"]), abs(max(off0) - w0["offset_max"]))
    except (OSError, KeyError, IndexError):
        pass
    RES["check_rev3"] = {"max_difference_ns": rev3_check, "offset_min": min(o["offset"] for o in off1), "offset_max": max(o["offset"] for o in off1),
                         "without_detector": {"offset_min": min(off0), "offset_max": max(off0), "max_difference_ns": rev3_check0}}

    rows4, tab = [], []
    for vc in VCAMS:
        for dn, m in JK:
            pe = {e: pairing(lambda st, cj, cc: d_true(vc, dn, m, st, cj, cc, e)) for e in EDGES}
            for k in CORNERS:
                # the corner triple of the rising edge is used for both edges of the row
                st, cj, cc = pe["rise"][k][1]
                dt = {e: d_true(vc, dn, m, st, cj, cc, e) for e in EDGES}
                dt0 = {e: d_true(vc, dn, m, st, cj, cc, e, det=False) for e in EDGES}
                ent = {"vcam": vc, "die": dn, "mode": m, "corner": k, "gpio": st, "j12_devices": cj, "camera_devices": cc,
                       "d_true_rise": dt["rise"], "d_true_fall": dt["fall"], "d_true": mean2(dt), "d_true_no_detector": mean2(dt0), "clk": {}}
                for clk in CLOCKS:
                    dm = {e: d_meas(vc, dn, m, st, cj, cc, e, clk) for e in EDGES}
                    cyc = 1e3 / clk
                    status, n0 = ("ringing", None) if dm["rise"] is None else fw_fit(
                        detector_counts(dm["rise"], dm["fall"], cyc, float(vc), U26["out_edge_ns_est"][vc][1]))
                    ent["clk"]["%g" % clk] = {"d_meas_rise": dm["rise"], "d_meas_fall": dm["fall"], "d_meas": mean2(dm), "bias": sub(mean2(dt), mean2(dm)),
                                              "fit_status": status, "d_fit": None if n0 is None else -n0 * cyc}
                tab.append(ent)
                c150, c300 = ent["clk"]["150"], ent["clk"]["300"]
                rows4.append([vc + " V", DIE_NAME[dn], MODE_NAME[m], k, f(ent["d_true"]), f(c150["d_meas"]), f(c150["bias"], 3), f(c300["bias"], 3),
                              c150["fit_status"], c300["fit_status"]])
    RES["d_table"] = tab
    RES["detector_load_on_d_true_ns"] = rng(e["d_true"] - e["d_true_no_detector"] for e in tab)

    # ======================================================================= bias over all corners
    def bias(vc, clk, sname, jk, cj, tname, cc, th_s, th_t, jp=None):
        return sub(jterm(sname, jk, cj, clk, vc, th_s, jp=jp), cterm(vc, tname, cc, th_t))

    def bias_stats(jp):
        out = {}
        for vc in VCAMS:
            out[vc] = {}
            for clk in CLOCKS:
                typ = {m: bias(vc, clk, "typ", DIES[0] + "|" + m, "typ", "typ", "typ", "typ", "typ", jp) for m, _, _ in MODES}
                assert all(v is not None for v in typ.values()), "the typical CAL_SYNC edge is not clean"
                allv = {(m, sname, dn, cj, tname, cc, th): bias(vc, clk, sname, dn + "|" + m, cj, tname, cc, th, th, jp)
                        for m, _, _ in MODES for sname in SYNC_SETS for dn in DIES for cj in CORNERS for tname in TRIG_SETS for cc in CORNERS for th in THS}
                ind = [bias(vc, clk, sname, dn + "|" + m, cj, tname, cc, a, b, jp)
                       for m, _, _ in MODES for sname in SYNC_SETS for dn in DIES for cj in CORNERS for tname in TRIG_SETS for cc in CORNERS for a in THS for b in THS]
                bad = sorted({(k[3], DIE_NAME[k[2]], MODE_NAME[k[0]], k[1], k[6]) for k, v in allv.items() if v is None})
                allv = {k: v for k, v in allv.items() if v is not None}
                ent = {"typ": typ, "by_mode": {}, "independent_thresholds": rng(ind), "not_clean": [list(x) for x in bad],
                       "not_clean_j12_corners": sorted({x[0] for x in bad}), "j12_combinations": len(CORNERS) * len(DIES) * len(MODES) * len(SYNC_SETS) * len(THS)}
                for m, _, _ in MODES:
                    sel = {k: v for k, v in allv.items() if k[0] == m}
                    kmin, kmax = min(sel, key=sel.get), max(sel, key=sel.get)
                    ent["by_mode"][m] = {"min": sel[kmin], "max": sel[kmax], "min_at": list(kmin), "max_at": list(kmax)}
                ent["min"], ent["max"] = rng(allv.values())
                out[vc]["%g" % clk] = ent
        return out

    BIAS, BIAS0 = bias_stats(JP), bias_stats(JP0)
    RES["bias"], RES["bias_without_r82"] = BIAS, BIAS0

    # parts of the typical bias (new die, 150 MHz, typical threshold)
    parts = {}
    for vc in VCAMS:
        parts[vc] = {}
        for m, _, _ in MODES:
            p, q = JP["typ"][DIES[0] + "|" + m]["typ"][150.0], CP[vc]["typ"]["typ"]
            parts[vc][m] = {"j12": {e: p[e]["true"] for e in EDGES}, "cal_sync": {e: p[e]["sync"][vc]["typ"] for e in EDGES},
                            "camera": {e: q[e]["true"] for e in EDGES}, "cal_trig": {e: q[e]["cal"]["typ"] for e in EDGES},
                            "line6": {e: q[e]["lines"][5] for e in EDGES}}
    RES["bias_parts_typ"] = parts

    # ---------------------------------------------------------------- which effects make the spread
    ref_jk = DIES[0] + "|50"
    eff = {}
    for vc in VCAMS:
        b0 = bias(vc, 150.0, "typ", ref_jk, "typ", "typ", "typ", "typ", "typ")
        j0, c0 = jterm("typ", ref_jk, "typ", 150.0, vc, "typ"), cterm(vc, "typ", "typ", "typ")
        E = {}
        E["J21 mode (Hi-Z against 50 ohm)"] = [bias(vc, 150.0, "typ", DIES[0] + "|hiz", "typ", "typ", "typ", "typ", "typ") ]
        E["U19 die (older against new)"] = [bias(vc, 150.0, "typ", DIES[1] + "|50", "typ", "typ", "typ", "typ", "typ") ]
        E["U19 corner (min, max): output resistance, edge, +12V"] = [bias(vc, 150.0, "typ", ref_jk, cj, "typ", "typ", "typ", "typ") for cj in ("min", "max")]
        E["U5 / U6 corner (min, max): output resistance, edge, U6 threshold"] = [bias(vc, 150.0, "typ", ref_jk, "typ", "typ", cc, "typ", "typ") for cc in ("min", "max")]
        E["U26 threshold (lo, hi), both inputs"] = [bias(vc, 150.0, "typ", ref_jk, "typ", "typ", "typ", th, th) for th in ("lo", "hi")]
        E["U26 threshold (lo, hi), pin 2 only"] = [bias(vc, 150.0, "typ", ref_jk, "typ", "typ", "typ", th, "typ") for th in ("lo", "hi")]
        E["U26 threshold (lo, hi), pin 1 only"] = [bias(vc, 150.0, "typ", ref_jk, "typ", "typ", "typ", "typ", th) for th in ("lo", "hi")]
        E["clock 300 MHz against 150 MHz (pulse train)"] = [bias(vc, 300.0, "typ", ref_jk, "typ", "typ", "typ", "typ", "typ") ]
        pairs = lambda d: [(a, b) for a, b in zip(list(d)[0::2], list(d)[1::2])]
        for a, b in pairs(sens_s):
            E["%s; %s" % (a, b)] = [
                sub(jterm(None, None, None, 150.0, vc, "typ", src=sens_s[x]), j0) for x in (a, b)]
        for a, b in pairs(sens_t[vc]):
            E["%s; %s" % (a, b)] = [-(0.5 * sum(sens_t[vc][x][e]["true"] - sens_t[vc][x][e]["cal"]["typ"] for e in EDGES) - c0) for x in (a, b)]
        for k_ in list(E):
            if not k_.startswith(("U26 pin", "CAL_", "C4", "R7", "R8")):
                E[k_] = [sub(x, b0) for x in E[k_]]
        eff[vc] = {k: {"change_ns": v, "span_ns": max([x for x in v if x is not None] + [0.0]) - min([x for x in v if x is not None] + [0.0])} for k, v in E.items()}
    RES["effects"] = eff

    # ======================================================================= trigger line 6
    t6 = []
    for vc in VCAMS:
        for cn in CORNERS:
            base = B2[vc]["none"][cn]["J"]
            for name in TRIG_SETS:
                tap = B2[vc][name][cn]["J"]
                ent = {"vcam": vc, "corner": cn, "detector": name}
                for e, k in (("rise", "tr_20_80"), ("fall", "tf_80_20")):
                    ent[e] = {"skew_ps": 1e3 * (tap[6][e] - base[6][e]), "edge_before_ns": base[6][k], "edge_after_ns": tap[6][k],
                              "others_ps": max(abs(1e3 * (tap[i][e] - base[i][e])) for i in range(1, 6))}
                ent["vmax_before"], ent["vmax_after"] = base[6]["vmax"], tap[6]["vmax"]
                ent["vmin_before"], ent["vmin_after"] = base[6]["vmin"], tap[6]["vmin"]
                t6.append(ent)
    RES["trigger6"] = t6
    l6 = {}
    for vc in VCAMS:
        l6[vc] = {}
        for cn in CORNERS:
            l6[vc][cn] = {e: {"before": C0[vc][cn][e]["lines"][5] - float(np.mean(C0[vc][cn][e]["lines"][:5])),
                              "after": CP[vc]["typ"][cn][e]["lines"][5] - float(np.mean(CP[vc]["typ"][cn][e]["lines"][:5]))} for e in EDGES}
    RES["line6_against_lines_1_5_ns"] = l6

    # ======================================================================= CAL_TRIG edge rate at U26 pin 1
    dtdv = {vc: max(B2[vc][name][cn]["cal"][th][k] for name in TRIG_SETS for cn in CORNERS for th in THS for k in ("dtdv_rise", "dtdv_fall")) for vc in VCAMS}
    RES["cal_trig_dtdv_max_ns_per_V"] = dtdv

    # ======================================================================= divider waveform
    R.use_vcam(1.8)
    wave = []
    for name, d in SYNC_SETS.items():
        info = sync_c_bottom(d)
        t0, wlen = 5.0, 1000.0
        t, vd, vfar, vs = sync_run(MJ[name], DIES[0], "typ", "50", cab, "50", [(t0, t0 + wlen)], t0 + wlen + 700.0)
        dc = float(vd[(t > t0 + wlen - 5) & (t < t0 + wlen)].mean()) * info["dc_ratio"]
        mh = (t >= t0) & (t < t0 + wlen)
        out_h = np.nonzero(np.abs(vs[mh] - dc) > 0.02 * dc)[0]
        ml = t >= t0 + wlen
        out_l = np.nonzero(np.abs(vs[ml]) > 0.02 * dc)[0]
        co = {clk: cal_out(MJ[name], DIES[0], "typ", "50", cab, "50", clk)["wave"] for clk in CLOCKS}
        ent = dict(info, set=name, dc_high=dc, vmax=float(vs[mh].max()), vmin=float(vs[ml].min()),
                   at_10ns=float(np.interp(t0 + 10.0, t, vs)), overshoot_pct=100 * (float(vs[mh].max()) - dc) / dc,
                   settle_rise_ns=float(t[mh][out_h[-1]] - t0) if len(out_h) else 0.0,
                   settle_fall_ns=float(t[ml][out_l[-1]] - t0 - wlen) if len(out_l) else 0.0, train={("%g" % k): v for k, v in co.items()})
        wave.append(ent)
    RES["divider_wave"] = wave
    # the voltage at U26 pin 2: part set (typ; 'hot' = the 'over' set with the highest DC ratio), U19 corner, +12V
    vmax_rows = []
    hot = dict(SYNC_SETS["over"], r79=PARTS["r79"] * (1 - RT), r80=PARTS["r80"] * (1 + RT))
    V12 = (S.OC["vdd12"]["typ"], CAL["rail"]["v12_window_max"], CAL["rail"]["v12_window_max_worst"])
    vm_models = {("typ", R82): MJ["typ"], ("over", R82): CalModel(sp, hot), ("over", 0.0): CalModel(sp, dict(hot, r82=0.0)),
                 ("typ", 0.0): CalModel(sp, det_sync(r82=0.0))}
    cases = [(pset, R82, cn_, v_) for pset in ("typ", "over") for v_ in V12 for cn_ in ("typ", "min")] + \
            [(pset, 0.0, "min", V12[1]) for pset in ("typ", "over")]
    for pset, r82_, cn_, vdd in cases:
        mh_ = vm_models[(pset, r82_)]
        for m in ("50", "hiz"):
            t, vd, vfar, vs = sync_run(mh_, DIES[0], cn_, m, cab, modes[m][1], [(5.0, 305.0)], 420.0, vdd=vdd)
            vmax_rows.append({"vdd": vdd, "mode": m, "r82": r82_, "set": pset, "u19": cn_, "dc": vdd * mh_.sync["r80"] / (mh_.sync["r79"] + mh_.sync["r80"]),
                              "hf_ratio": sync_c_bottom(mh_.sync)["hf_ratio"], "peak": float(vs.max()), "min": float(vs.min()), "drv_peak": float(vd.max()),
                              "ns_above_5v5": float(np.sum(np.diff(t)[vs[1:] > U26["vi_max"]])), "ns_below_m0v5": float(np.sum(np.diff(t)[vs[1:] < -0.5]))})
    RES["cal_sync_max"] = vmax_rows
    # train: steady state check (two more pulses) and first pulse against last pulse
    conv = []
    for clk in CLOCKS:
        for name in ("typ", "over", "under"):
            a = cal_out(MJ[name], DIES[0], "typ", "50", cab, "50", clk)
            b = cal_out(MJ[name], DIES[0], "typ", "50", cab, "50", clk, extra=2) if name != "typ" else None
            for vc in VCAMS:
                conv.append({"clk": clk, "set": name, "vcam": vc, "mean_last": mean2(a["sync"][vc]["typ"]), "mean_first": mean2(a["first"][vc]["typ"]),
                             "mean_more_pulses": None if b is None else mean2(b["sync"][vc]["typ"])})
    RES["train_check"] = conv
    # time step of the train runs
    a = cal_out(MJ["typ"], DIES[0], "typ", "50", cab, "50", 150.0)
    b = cal_out(MJ["typ"], DIES[0], "typ", "50", cab, "50", 150.0, tmax=S.TMAX_PS)
    RES["train_step_check_ns"] = max(abs(a["sync"][vc][th][e] - b["sync"][vc][th][e]) for vc in VCAMS for th in THS for e in EDGES)
    # other values of R82 (0 = a 0 ohm link)
    altrs = []
    for rs in CAL["alternatives"]["rs"]:
        m_ = MJ["typ"] if rs == R82 else CalModel(sp, det_sync(r82=rs))
        m_.cache.update({k_: v_ for k_, v_ in MJ[None].cache.items() if k_[0] == "drv"})
        for cn in CORNERS:
            t, vd, vfar, vs = sync_run(m_, DIES[0], cn, "50", cab, "50", [(5.0, 205.0)], 300.0)
            jp = {150.0: j_parts(m_, DIES[0], cn, "50", cab, "50", 150.0)}
            if rs == 0 and cn == "min":                # ring period: mean distance of the upward crossings of the mean level
                mk = (t > 8.0) & (t < 30.0)
                x = vs[mk] - vs[mk].mean()
                up = t[mk][1:][(x[:-1] < 0) & (x[1:] >= 0)]
                RES["ring_mhz"] = 1e3 / float(np.mean(np.diff(up))) if len(up) > 2 else None
            altrs.append({"rs": rs, "corner": cn, "peak": float(vs.max()), "lowest": float(vs.min()),
                          "ripple_10_20ns": float(np.ptp(vs[(t > 15.0) & (t < 25.0)])),
                          "clean": {vc: all(jp[150.0]["rise"]["clean"][vc][th] for th in THS) for vc in VCAMS},
                          "jterm": {vc: jterm(None, None, None, 150.0, vc, "typ", src=jp) for vc in VCAMS}})
    RES["alternatives_rs"] = altrs
    # other C44 / C45 values (typical devices, new die, 50 ohm, 150 MHz)
    alts = []
    for c44, c45 in CAL["alternatives"]["caps_pF"]:
        d = det_sync(c44=c44, c45=c45)
        info = sync_c_bottom(d)
        m_ = CalModel(sp, d)
        m_.cache.update({k_: v_ for k_, v_ in MJ["typ"].cache.items() if k_[0] in ("gate", "drv")})
        jp = {150.0: j_parts(m_, DIES[0], "typ", "50", cab, "50", 150.0)}
        spread, nclean = {}, {}
        for vc in VCAMS:
            vals = []
            for kw in (dict(), dict(ci=CI["min"], ktr=1 - KT, c44=c44 * (1 + CT), c45=c45 * (1 - CT)), dict(ci=CI["max"], ktr=1 + KT, c44=c44 * (1 - CT), c45=c45 * (1 + CT))):
                mm_ = CalModel(sp, det_sync(**dict(dict(c44=c44, c45=c45), **kw)))
                mm_.cache.update({k_: v_ for k_, v_ in MJ["typ"].cache.items() if k_[0] in ("gate", "drv")})
                pp = {150.0: j_parts(mm_, DIES[0], "typ", "50", cab, "50", 150.0)}
                vals += [jterm(None, None, None, 150.0, vc, th, src=pp) for th in THS]
            spread[vc] = rng(vals)
            nclean[vc] = sum(1 for v_ in vals if v_ is not None)
        t, vd, vfar, vs = sync_run(m_, DIES[0], "typ", "50", cab, "50", [(5.0, 1005.0)], 1705.0)
        dc = float(vd[(t > 1000) & (t < 1005)].mean()) * info["dc_ratio"]
        t2, vd2, _, vs2 = sync_run(Mx := CalModel(sp, dict(d, ci=CI["min"], ktr=1 - KT, c44=c44 * (1 + CT), c45=c45 * (1 - CT), r79=hot["r79"], r80=hot["r80"])),
                                   DIES[0], "typ", "50", cab, "50", [(5.0, 305.0)], 420.0, vdd=CAL["rail"]["v12_window_max"])
        alts.append({"c44": c44, "c45": c45, "hf_ratio": info["hf_ratio"], "dc_ratio": info["dc_ratio"], "tau_ns": info["tau_ns"],
                     "overshoot_pct": 100 * (float(vs[(t > 5) & (t < 1005)].max()) - dc) / dc, "at_10ns_pct": 100 * (float(np.interp(15.0, t, vs)) - dc) / dc,
                     "jterm": {vc: jterm(None, None, None, 150.0, vc, "typ", src=jp) for vc in VCAMS}, "jterm_range": spread, "clean_count": nclean,
                     "peak_at_13v3": float(vs2.max())})
    RES["alternatives_caps"] = alts
    # other R78 values (typical devices): delay of CAL_TRIG, its change with the input C, and the skew of line 6
    altr = []
    for vc in VCAMS:
        R.use_vcam(float(vc))
        for r78 in CAL["alternatives"]["r78"]:
            ps = {lab: cam_parts(MC[vc], "typ", det_trig(r78=r78, ci=CI[lab])) for lab in ("min", "typ", "max")}
            ct = {lab: 0.5 * sum(ps[lab][e]["true"] - ps[lab][e]["cal"]["typ"] for e in EDGES) for lab in ps}
            th = [0.5 * sum(ps["typ"][e]["true"] - ps["typ"][e]["cal"][x] for e in EDGES) for x in THS]
            b = stage_b2(MC[vc], "typ", det_trig(r78=r78))
            altr.append({"vcam": vc, "r78": r78, "cterm": ct, "cterm_threshold": th,
                         "skew_ps": {e: 1e3 * (b["J"][6][e] - B2[vc]["none"]["typ"]["J"][6][e]) for e in EDGES},
                         "dtdv": max(b["cal"][x][k] for x in THS for k in ("dtdv_rise", "dtdv_fall"))})
    R.use_vcam(1.8)
    RES["alternatives_r78"] = altr
    log("cal_sim: waveform checks and alternatives done (%d runs, %.0f s)" % (sp.runs, time.time() - t_start))

    # ======================================================================= XOR output, dead zone, fit
    xo = []
    dmax = {vc: max(abs(e["clk"][k]["d_meas_rise"] - e["clk"][k]["d_meas_fall"]) for e in tab if e["vcam"] == vc for k in e["clk"]
                    if e["clk"][k]["d_meas_rise"] is not None) for vc in VCAMS}
    # the same difference with the detector part corners and the threshold corners
    for vc in VCAMS:
        worst = 0.0
        for clk in CLOCKS:
            for sname in SYNC_SETS:
                for jk in JP[sname]:
                    for cj in CORNERS:
                        for tname in TRIG_SETS:
                            for cc in CORNERS:
                                for st in GPIO_CORNERS:
                                    for th in THS:
                                        dn = jk.split("|")[0]
                                        if not JP[sname][jk][cj][clk]["rise"]["clean"][vc][th]:
                                            continue
                                        x = {e: tin19(vc, st, dn, cj, e) + JP[sname][jk][cj][clk][e]["sync"][vc][th]
                                             - MC[vc].tin5[st][cc][e] - MC[vc].tg[cc][e] - CP[vc][tname][cc][e]["cal"][th] for e in EDGES}
                                        worst = max(worst, abs(x["rise"] - x["fall"]))
        dmax[vc] = max(dmax[vc], worst)
    for vc in VCAMS:
        ed = U26["out_edge_ns_est"][vc]
        typ_row = [e for e in tab if e["vcam"] == vc and e["die"] == DIES[0] and e["mode"] == "50" and e["corner"] == "typ"][0]
        for clk in CLOCKS:
            cyc = 1e3 / clk
            c = typ_row["clk"]["%g" % clk]
            for edge_ns in ed:
                for lab, xr, xf in (("typical", c["d_meas_rise"], c["d_meas_fall"]),
                                    ("largest rise / fall difference", c["d_meas"] + dmax[vc] / 2, c["d_meas"] - dmax[vc] / 2)):
                    cnt = detector_counts(xr, xf, cyc, float(vc), edge_ns)
                    status, n0 = fw_fit(cnt)
                    near = min(min(abs(xr + n * cyc), abs(xf + n * cyc)) for n in range(-8, 9) if abs(0.5 * (xr + xf) + n * cyc) >= FW["guard_cycles"] * cyc)
                    xo.append({"vcam": vc, "clk": clk, "edge_ns": edge_ns, "case": lab, "x_rise": xr, "x_fall": xf, "status": status,
                               "d_fit": None if n0 is None else -n0 * cyc, "fit_error": None if n0 is None else -n0 * cyc - 0.5 * (xr + xf),
                               "shortest_fit_pulse_ns": near, "slope_counts": float(vc) * 2 / FW["period_cycles"] / FW["adc_ref_V"] * FW["adc_max"]})
    RES["xor_output"] = {"rows": xo, "rise_fall_difference_max_ns": dmax}
    # measuring range of the fit: D_measured of the corner table against +/- 6 cycles
    out_of_range = {("%g" % clk): [{q: e[q] for q in ("vcam", "die", "mode", "corner")} | {"d_meas": e["clk"]["%g" % clk]["d_meas"], "status": e["clk"]["%g" % clk]["fit_status"]}
                                   for e in tab if e["clk"]["%g" % clk]["fit_status"] not in ("Ok", "ringing")] for clk in CLOCKS}
    RES["fit_out_of_range"] = out_of_range

    # ======================================================================= recommendation and residual
    def recommend(B):
        rec = {}
        for vc in VCAMS:
            typ = {k: B[vc][k]["typ"]["50"] for k in B[vc]}
            lo, hi = min(B[vc][k]["min"] for k in B[vc]), max(B[vc][k]["max"] for k in B[vc])
            ilo, ihi = min(B[vc][k]["independent_thresholds"][0] for k in B[vc]), max(B[vc][k]["independent_thresholds"][1] for k in B[vc])
            t_ = 0.5 * (typ["150"] + typ["300"])
            rec[vc] = {"typ_ns": t_, "typ_150": typ["150"], "typ_300": typ["300"], "typ_hiz_ns": 0.5 * (B[vc]["150"]["typ"]["hiz"] + B[vc]["300"]["typ"]["hiz"]),
                       "min_ns": lo, "max_ns": hi, "min_ind_ns": ilo, "max_ind_ns": ihi,
                       "bias_fs": int(round(t_ * 1e2)) * 10000, "err_minus_ns": lo - t_, "err_plus_ns": hi - t_,
                       "err_50_minus_ns": min(B[vc][k]["by_mode"]["50"]["min"] for k in B[vc]) - t_,
                       "err_50_plus_ns": max(B[vc][k]["by_mode"]["50"]["max"] for k in B[vc]) - t_, "mid_ns": 0.5 * (lo + hi), "half_span_ns": 0.5 * (hi - lo),
                       "not_clean_j12_corners": sorted({c_ for k in B[vc] for c_ in B[vc][k]["not_clean_j12_corners"]}),
                       "not_clean": max(len(B[vc][k]["not_clean"]) for k in B[vc]), "j12_combinations": B[vc]["150"]["j12_combinations"]}
        both_lo, both_hi = min(rec[vc]["min_ns"] for vc in VCAMS), max(rec[vc]["max_ns"] for vc in VCAMS)
        one = 0.5 * (rec["1.8"]["typ_ns"] + rec["3.3"]["typ_ns"])
        lo50 = min(B[vc][k]["by_mode"]["50"]["min"] for vc in VCAMS for k in B[vc])
        hi50 = max(B[vc][k]["by_mode"]["50"]["max"] for vc in VCAMS for k in B[vc])
        rec["one_value"] = {"bias_fs": int(round(one * 1e2)) * 10000, "typ_ns": one, "err_minus_ns": both_lo - one, "err_plus_ns": both_hi - one,
                            "err_50_minus_ns": lo50 - one, "err_50_plus_ns": hi50 - one, "min_50_ns": lo50, "max_50_ns": hi50,
                            "difference_1v8_3v3_ns": rec["1.8"]["typ_ns"] - rec["3.3"]["typ_ns"]}
        return rec

    def residual(rec):
        out = {}
        for clk in CLOCKS:
            cyc = 1e3 / clk
            out["%g" % clk] = {"half_cycle_ns": cyc / 2,
                               "per_vcam": {vc: cyc / 2 + max(abs(rec[vc]["err_minus_ns"]), abs(rec[vc]["err_plus_ns"])) for vc in VCAMS},
                               "per_vcam_50ohm": {vc: cyc / 2 + max(abs(rec[vc]["err_50_minus_ns"]), abs(rec[vc]["err_50_plus_ns"])) for vc in VCAMS},
                               "one_value": cyc / 2 + max(abs(rec["one_value"]["err_minus_ns"]), abs(rec["one_value"]["err_plus_ns"])),
                               "one_value_50ohm": cyc / 2 + max(abs(rec["one_value"]["err_50_minus_ns"]), abs(rec["one_value"]["err_50_plus_ns"]))}
        return out

    rec, rec0 = recommend(BIAS), recommend(BIAS0)
    resid, resid0 = residual(rec), residual(rec0)
    RES["recommendation_without_r82"], RES["residual_without_r82"] = rec0, resid0
    rf = max(abs(e["d_true_rise"] - e["d_true_fall"]) for e in tab)
    rec["rise_fall_d_true_max_ns"] = rf
    try:
        s3 = json.load(open(os.path.join(HERE, "results_rev3.json")))["case4_summary"]
        uncal = {"offset_min": s3["offset_min"], "offset_max": s3["offset_max"]}
    except (OSError, KeyError):
        uncal = {"offset_min": RES["check_rev3"]["offset_min"], "offset_max": RES["check_rev3"]["offset_max"]}
    uncal["half_span"] = 0.5 * (uncal["offset_max"] - uncal["offset_min"])
    RES["recommendation"], RES["residual"], RES["uncalibrated"] = rec, resid, uncal

    # ======================================================================= report
    elapsed = time.time() - t_start
    RES["meta"].update(runs=sp.runs, seconds=elapsed)
    thv = {vc: u26_th(vc) for vc in VCAMS}
    sb = {k: sync_c_bottom(d) for k, d in SYNC_SETS.items()}
    P("# Simulation of the J12 self-calibration detector (Rev 3 board, with R82)", "",
      f"Generated by `cal_sim.py` from `geometry_rev3.json`, `devices.json` and `cal_devices.json`. {sp.runs} ngspice runs, "
      f"{sp.points / 1e6:.1f} M time points, {elapsed:.0f} s. Maximum time step {S.TMAX_PS} ps; {TRAIN_TMAX_PS:g} ps for the runs of the U19 output with the "
      f"calibration pulse train (largest difference to {S.TMAX_PS} ps in the typical case: {1e3 * RES['train_step_check_ns']:.2f} ps).", "",
      "**Nothing in this file is measured on hardware.** All values are model results. Many device values are estimates "
      "(see `devices.json`, `cal_devices.json` and the section 'Assumptions').", "",
      "All times in ns unless a column says ps. Voltages in V.", "",
      "## The detector on the board", "",
      "- U26 pin 1 (`CAL_TRIG`): camera trigger line 6 at the R78.1 pad, 5.90 mm from U6.12, through R78 = %g ohm and %.2f mm of track." % (
          PARTS["r78"], GEO["cal_trig"]["r78_to_u26_mm"]),
      "- U26 pin 2 (`CAL_SYNC`): the U19 output through R79 = %g ohm || C44 = %g pF to the node `CAL_DIV`; R80 = %g ohm || C45 = %g pF from `CAL_DIV` to GND; "
      "R82 = %g ohm from `CAL_DIV` to the `CAL_SYNC` track (%.1f mm: %.1f mm F.Cu and %.1f mm B.Cu, 2 vias) to U26 pin 2." % (
          PARTS["r79"], PARTS["c44_pF"], PARTS["r80"], PARTS["c45_pF"], R82, sb["typ"]["cal_sync_mm"],
          sum(r_["len_mm"] for r_ in GEO["cal_sync"]["r82_to_u26"] if r_["layer"] == "F.Cu"), sum(r_["len_mm"] for r_ in GEO["cal_sync"]["r82_to_u26"] if r_["layer"] == "B.Cu")),
      "- `rev3_sim.py` has the same detector parts with typical values (`cal_parts.py`).", "",
      "## Definitions", "",
      "- **D_true** = the offset of `rev3_sim.py` case 4, J12 minus the camera trigger, with shift 0:",
      "  - J12: 50 % of the settled high level at the load, through 1 m RG-58, minus the cable delay. Load 50 ohm with J21 on 1-2 "
      "(50 ohm mode), or 1 Mohm || 15 pF with J21 on 2-3 (Hi-Z mode).",
      "  - Camera trigger: VCAM / 2 at J1-J6 pin 4, each pin with 5 pF (est), no ribbon cable. Mean of the six lines.",
      "  - Here D_true is the mean of the rising and the falling edge, because one shift moves both edges. The table of "
      "`results_rev3.md` gives each edge.",
      "- **D_measured** = the mean, over the rising and the falling edge, of t(CAL_SYNC crosses the U26 threshold at U26 pin 2) "
      "minus t(CAL_TRIG crosses the U26 threshold at U26 pin 1). This is the value that the fit of `src/extsync_cal.h` returns "
      "(see 'XOR output').",
      "- **bias** = D_true - D_measured. This is the value for `kExtSyncCalBiasFs` (`src/board.h`).", "",
      "## Check against `results_rev3.md`", "",
      "D_true of this script (typical detector parts) for all rows of case 4: %.2f ns to %.2f ns. Largest difference to the offsets of "
      "`results_rev3.json`: %s ns. So the two scripts give the same D_true. Without the detector parts: %.2f ns to %.2f ns (difference to the "
      "'without detector' range of `results_rev3.json`: %s ns). The detector parts change D_true (mean of the two edges) by %.3f ns to %.3f ns: "
      "the load on the U19 output, and the tap on line 6, which is one of the six lines of the mean." % (
          RES["check_rev3"]["offset_min"], RES["check_rev3"]["offset_max"], "n/a" if rev3_check is None else "%.4f" % rev3_check,
          RES["check_rev3"]["without_detector"]["offset_min"], RES["check_rev3"]["without_detector"]["offset_max"],
          "n/a" if rev3_check0 is None else "%.4f" % rev3_check0,
          RES["detector_load_on_d_true_ns"][0], RES["detector_load_on_d_true_ns"][1]), "")

    P("## D_true, D_measured and bias at the corners of `rev3_sim.py`", "",
      "Corners as case 4 of `rev3_sim.py`: the GPIO corner is shared by the two paths; min = J12 devices fast and camera devices slow, "
      "max = the opposite. Detector parts typical, U26 threshold VCC / 2. D_measured at 150 MHz. 'Fit' = the result of the "
      "firmware fit for this D_measured (range: 6 cycles). 'ringing' = CAL_SYNC crosses the U26 threshold more than one time at an edge "
      "(see 'CAL_SYNC edge and R82'); D_measured is then not defined.", "",
      table(["+VCAM", "U19 die", "J21 mode", "corner", "D_true", "D_measured", "bias, 150 MHz", "bias, 300 MHz", "fit, 150 MHz", "fit, 300 MHz"], rows4), "")
    dts = rng(e["d_true"] for e in tab)
    bsp = {vc: rng(e["clk"][k]["bias"] for e in tab if e["vcam"] == vc for k in e["clk"]) for vc in VCAMS}
    P("D_true goes from %.2f ns to %.2f ns (a span of %.1f ns). In the same rows the bias goes from %.2f ns to %.2f ns at +VCAM 1.8 V and "
      "from %.2f ns to %.2f ns at 3.3 V. The delays before the tap points (GPIO edge, U5, U6, U19 input threshold and U19 propagation "
      "delay) are in D_true and in D_measured, so they are not in the bias. In this model they cancel exactly, because each stage is "
      "simulated alone, so the bias is the same for the strong, the typical and the weak GPIO corner." % (dts[0], dts[1], dts[1] - dts[0], bsp["1.8"][0], bsp["1.8"][1], bsp["3.3"][0], bsp["3.3"][1]), "")
    if any(out_of_range.values()):
        P("**Measuring range.** The fit needs |D_measured| <= 6 cycles (40.0 ns at 150 MHz, 20.0 ns at 300 MHz). Rows outside: " +
          "; ".join("%g MHz: %s" % (float(k), ", ".join("%s V %s die %s %s (%.1f ns, %s)" % (o["vcam"], DIE_NAME[o["die"]], MODE_NAME[o["mode"]], o["corner"], o["d_meas"], o["status"]) for o in v) or "none")
                    for k, v in out_of_range.items()) + ". For these boards the calibration at that clock stops with 'out of range'.", "")

    P("### Parts of the typical bias", "",
      "New die, 150 MHz, typical devices, U26 threshold VCC / 2. Times from the start of the output ramp of U19 (J12 side) or of U5 "
      "(camera side; the U6 delay is left out on both camera columns). bias = (J12 - CAL_SYNC) - (camera - CAL_TRIG), mean of the two edges.", "")
    rows = []
    for vc in VCAMS:
        for m, _, _ in MODES:
            p = parts[vc][m]
            for e in EDGES:
                rows.append([vc + " V", MODE_NAME[m], e, f(p["j12"][e], 3), f(p["cal_sync"][e], 3), f(p["j12"][e] - p["cal_sync"][e], 3),
                             f(p["camera"][e], 3), f(p["cal_trig"][e], 3), f(p["camera"][e] - p["cal_trig"][e], 3),
                             f(p["j12"][e] - p["cal_sync"][e] - p["camera"][e] + p["cal_trig"][e], 3)])
    P(table(["+VCAM", "J21 mode", "edge", "U19 -> J12", "U19 -> U26.2", "difference", "U5 -> J1-J6 (mean)", "U5 -> U26.1", "difference", "bias of this edge"], rows), "")

    P("## Bias: typical value and spread", "",
      "Typical = all devices typical, new U19 die, J21 on 1-2 (50 ohm mode, as shipped), U26 threshold VCC / 2, U26 input capacitance %.0f pF. "
      "Spread = minimum and maximum over: J12 device corner (min / typ / max: output resistance, edge time, +12V and the 1 %% resistors of the "
      "output network), U19 die (new / older), camera gate corner (min / typ / max), U26 threshold (%s at 1.8 V; %s at 3.3 V; "
      "the same corner on both inputs), U26 input capacitance %.0f-%.0f pF, track and pad capacitance of the detector nets +/- %.0f %%, C44 / C45 +/- %.0f %%, "
      "R78-R80 and R82 +/- %.0f %%. The GPIO corner has no effect on the bias." % (
          CI["typ"], " / ".join("%.2f" % thv["1.8"][k] for k in THS) + " V", " / ".join("%.2f" % thv["3.3"][k] for k in THS) + " V",
          CI["min"], CI["max"], 100 * KT, 100 * CT, 100 * RT), "")
    rows = []
    for vc in VCAMS:
        for k in BIAS[vc]:
            b = BIAS[vc][k]
            for m, _, _ in MODES:
                rows.append([vc + " V", k + " MHz", MODE_NAME[m], f(b["typ"][m], 3), f(b["by_mode"][m]["min"], 3), f(b["by_mode"][m]["max"], 3)])
            rows.append([vc + " V", k + " MHz", "both", f(b["typ"]["50"], 3), f(b["min"], 3), f(b["max"], 3)])
    P(table(["+VCAM", "clock", "J21 mode", "typical bias", "min", "max"], rows), "")
    P("With independent threshold corners on the two U26 inputs (not expected for two inputs of one gate): %s." % "; ".join(
        "%s V: %.2f ns to %.2f ns" % (vc, rec[vc]["min_ind_ns"], rec[vc]["max_ind_ns"]) for vc in VCAMS), "")

    def bad_list(B, vc):
        return sorted({(x[0], x[3], x[4]) for k in B[vc] for x in B[vc][k]["not_clean"]})
    nb = {vc: bad_list(BIAS, vc) for vc in VCAMS}
    RES["not_clean_summary"] = {vc: [list(x) for x in nb[vc]] for vc in VCAMS}
    nbad = {vc: rec[vc]["not_clean"] for vc in VCAMS}
    ncomb = BIAS["1.8"]["150"]["j12_combinations"]
    RES["not_clean_count"] = nbad
    if not any(nbad.values()):
        P("**No combination is excluded for ringing.** On the J12 side there are %d combinations for each clock (3 U19 corners x 2 dies x 2 J21 modes "
          "x 3 detector part sets x 3 thresholds). In all of them, at both clocks and both +VCAM settings, CAL_SYNC crosses the U26 threshold one time "
          "at each edge. The fast U19 corner (output edge 1 ns, est) is in the spread." % ncomb, "")
    else:
        P("**The spread is over the combinations with a clean CAL_SYNC edge only.** On the J12 side there are %d combinations for each clock "
          "(3 U19 corners x 2 dies x 2 J21 modes x 3 detector part sets x 3 thresholds). CAL_SYNC crosses the U26 threshold more than one time at an "
          "edge in %d of them at +VCAM 1.8 V and in %d at 3.3 V (largest number of the two clocks): at 1.8 V %s; at 3.3 V %s "
          "(U19 corner + part set + threshold). For these combinations D_measured is not defined." % (
              ncomb, nbad["1.8"], nbad["3.3"], "; ".join("%s + '%s' + %s" % x for x in nb["1.8"]) or "none", "; ".join("%s + '%s' + %s" % x for x in nb["3.3"]) or "none"), "")

    P("### Which effects make the spread", "",
      "One change at a time from the typical case (new die, 50 ohm mode, 150 MHz). Change of the bias in ns.", "")
    names = list(eff["1.8"])
    order = sorted(names, key=lambda k: -max(eff[vc][k]["span_ns"] for vc in VCAMS))
    cell = lambda v: " / ".join("ringing" if x is None else "%+.3f" % x for x in v)
    P(table(["effect", "+VCAM 1.8 V", "+VCAM 3.3 V"], [[k, cell(eff["1.8"][k]["change_ns"]), cell(eff["3.3"][k]["change_ns"])] for k in order]), "")

    P("### What cancels and what does not", "",
      "- **Cancels (is in D_true and in D_measured):** the GPIO edges and the stage A tracks; the thresholds and the propagation delays of U5, "
      "U6 (channel 6) and U19; the common part of the output edge of U6 and U19.",
      "- **Does not cancel:**",
      "  - J12 side after the tap: R30, J21, R31 / R32, the BNC, the cable and the load (50 ohm or Hi-Z). The J21 mode changes the bias.",
      "  - Camera side after the tap: 52.7 mm of track on line 6, R63 (47 ohm), the header pin and the camera input capacitance (5 pF est).",
      "  - D_true takes the mean of the six lines. The detector sees line 6 only: the differences of the U6 input tracks and of the "
      "line lengths are in the bias (in the model). The channel-to-channel skew of U6 is not in the model.",
      "  - CAL_TRIG: R78 with the capacitance at U26 pin 1 is a low-pass filter. Its delay is the largest part of the bias, and "
      "it changes with the input capacitance of U26.",
      "  - CAL_SYNC: the divider response, R82 with the capacitance of the track and of U26 pin 2, and %.0f mm of track." % sb["typ"]["cal_sync_mm"],
      "  - Thresholds: U26 switches at its own threshold (0.35 to 0.65 x VCC). D_true uses VCAM / 2 at the camera and 50 % at J12. "
      "For symmetric edges the mean of the rising and the falling edge does not change with the threshold; the rest is in the table.", "")

    ci_key = "U26 pin 1 input C min; U26 pin 1 input C max"
    P("## Recommended `kExtSyncCalBiasFs`", "",
      table(["+VCAM", "typical bias (50 ohm mode)", "kExtSyncCalBiasFs (fs)", "min", "max", "error of the constant", "typical bias in Hi-Z mode"],
            [[vc + " V", f(rec[vc]["typ_ns"], 3), rec[vc]["bias_fs"], f(rec[vc]["min_ns"], 2), f(rec[vc]["max_ns"], 2),
              "%+.2f / %+.2f" % (rec[vc]["err_minus_ns"], rec[vc]["err_plus_ns"]), f(rec[vc]["typ_hiz_ns"], 3)] for vc in VCAMS]), "")
    diff = rec["one_value"]["difference_1v8_3v3_ns"]
    P("The typical value is the mean of the 150 MHz and the 300 MHz result (difference %.3f ns at 1.8 V, %.3f ns at 3.3 V). The constants are "
      "rounded to 0.01 ns. Half of the spread comes from the input capacitance of U26 pin 1: the bias changes by %.2f ns for each pF "
      "(with 4 pF in place of the datasheet value of 6 pF the typical bias is %.2f ns lower)." % (
        rec["1.8"]["typ_150"] - rec["1.8"]["typ_300"], rec["3.3"]["typ_150"] - rec["3.3"]["typ_300"],
        (eff["1.8"][ci_key]["change_ns"][1] - eff["1.8"][ci_key]["change_ns"][0]) / (CI["max"] - CI["min"]),
        2.0 * (eff["1.8"][ci_key]["change_ns"][1] - eff["1.8"][ci_key]["change_ns"][0]) / (CI["max"] - CI["min"])), "")
    ov = rec["one_value"]
    P("The bias at +VCAM 1.8 V and at 3.3 V differs by %.2f ns (%s 0.3 ns). **One constant for both supplies, for J21 on 1-2: %d fs** "
      "(the mean of the two typical values). Its error is %+.2f / %+.2f ns with J21 on 1-2 (bias from %.2f ns to %.2f ns) and %+.2f / %+.2f ns over both J21 modes. "
      "Two constants (the table) are better by %.2f ns only, which is small against the spread. The firmware could select them from the slope of the "
      "measured V shape (design values: 70 counts per cycle at 1.8 V, 128 at 3.3 V)." % (
          diff, "more than" if abs(diff) > 0.3 else "less than", ov["bias_fs"], ov["err_50_minus_ns"], ov["err_50_plus_ns"], ov["min_50_ns"], ov["max_50_ns"],
          ov["err_minus_ns"], ov["err_plus_ns"], abs(diff) / 2), "")
    P("The constants are for J21 on 1-2 with a 50 ohm load. With J21 on 2-3 (Hi-Z) the typical bias is larger by %.2f ns; this is inside the spread above." % (
        rec["1.8"]["typ_hiz_ns"] - rec["1.8"]["typ_ns"]), "")

    P("## Remaining error after the calibration", "",
      "Remaining error = the error of the constant (largest distance from the typical bias to the minimum or the maximum) plus half a clock "
      "cycle (the offset has whole-cycle steps). Without calibration and with a fixed offset, the error is the spread of D_true: "
      "%.2f ns to %.2f ns (`results_rev3.md`), which is +/- %.1f ns about its centre." % (uncal["offset_min"], uncal["offset_max"], uncal["half_span"]), "",
      table(["clock", "half cycle", "one constant, J21 on 1-2", "one constant, both J21 modes", "+VCAM 1.8 V, own constant", "+VCAM 3.3 V, own constant",
             "1.8 V, own constant, J21 on 1-2", "3.3 V, own constant, J21 on 1-2", "not calibrated"],
            [[k + " MHz", f(v["half_cycle_ns"], 3), "+/- " + f(v["one_value_50ohm"]), "+/- " + f(v["one_value"]), "+/- " + f(v["per_vcam"]["1.8"]), "+/- " + f(v["per_vcam"]["3.3"]),
              "+/- " + f(v["per_vcam_50ohm"]["1.8"]), "+/- " + f(v["per_vcam_50ohm"]["3.3"]), "+/- %.1f" % uncal["half_span"]] for k, v in resid.items()]), "",
      "The error of the constant is %+.2f / %+.2f ns at 1.8 V and %+.2f / %+.2f ns at 3.3 V (J21 on 1-2 only: %+.2f / %+.2f ns and %+.2f / %+.2f ns). "
      "It is not symmetric. A constant at the centre of the spread (%.2f ns at 1.8 V, %.2f ns at 3.3 V) gives +/- %.2f ns and +/- %.2f ns, but it is "
      "not the most probable value.%s" % (
          rec["1.8"]["err_minus_ns"], rec["1.8"]["err_plus_ns"], rec["3.3"]["err_minus_ns"], rec["3.3"]["err_plus_ns"],
          rec["1.8"]["err_50_minus_ns"], rec["1.8"]["err_50_plus_ns"], rec["3.3"]["err_50_minus_ns"], rec["3.3"]["err_50_plus_ns"],
          rec["1.8"]["mid_ns"], rec["3.3"]["mid_ns"], rec["1.8"]["half_span_ns"], rec["3.3"]["half_span_ns"],
          " These numbers do not include the combinations with ringing." if any(nbad.values()) else ""), "",
      "Not in these numbers:", "",
      "- The rising and the falling edge of D_true differ by up to %.2f ns. One shift cannot remove this difference: half of it stays on each edge." % rf,
      "- The error of the fit (0.06 ns at 150 MHz, 0.03 ns at 300 MHz, `tools/extsync_cal_check`).",
      "- A difference between the A-to-Y and the B-to-Y delay of U26 (see 'XOR output'). The datasheet gives one tpd for both inputs.",
      "- The effects in the section 'Not in the model'.", "")

    P("## Effect of the tap on camera trigger line 6", "",
      "Line 6 with the tap (pad of R78, R78 and the U26 input) against line 6 without the tap, at J6 pin 4, VCAM / 2. "
      "Detector sets: fast = R78 -1 %, input capacitance min, track capacitance -20 %; slow = the opposite. "
      "Edge = 20 % to 80 %.", "")
    rows = []
    for e_ in t6:
        if e_["detector"] != "typ" and not (e_["corner"] == "typ"):
            continue
        rows.append([e_["vcam"] + " V", e_["corner"], e_["detector"], f(e_["rise"]["skew_ps"], 1), f(e_["fall"]["skew_ps"], 1),
                     f(e_["rise"]["edge_before_ns"], 3), f(e_["rise"]["edge_after_ns"], 3), f(e_["fall"]["edge_before_ns"], 3), f(e_["fall"]["edge_after_ns"], 3),
                     f(e_["vmax_before"], 3), f(e_["vmax_after"], 3)])
    P(table(["+VCAM", "gate corner", "detector set", "added delay, rise (ps)", "fall (ps)", "rise edge before", "after", "fall edge before", "after",
             "peak before (V)", "after (V)"], rows), "")
    sk = [e_[e]["skew_ps"] for e_ in t6 for e in EDGES]
    oth = max(e_[e]["others_ps"] for e_ in t6 for e in EDGES)
    edg = max(abs(e_[e]["edge_after_ns"] - e_[e]["edge_before_ns"]) for e_ in t6 for e in EDGES)
    RES["trigger6_summary"] = {"skew_ps_min": min(sk), "skew_ps_max": max(sk), "edge_change_ns_max": edg, "other_lines_ps_max": oth}
    P("Over all gate corners, both +VCAM settings, both edges and the three detector sets: line 6 is later by %.0f ps to %.0f ps. "
      "The 20-80 %% edge time becomes longer by %.0f ps or less; the largest change is at the slow gate corner at 1.8 V, where the U26 input "
      "charges through R78 (time constant about %.0f ns) and makes the upper part of the edge slower. The lines 1 to 5 change by %.1f ps or less "
      "(the model has no coupling between the lines)." % (min(sk), max(sk), 1e3 * edg, 1e-3 * PARTS["r78"] * (CI["typ"] + 0.7), oth), "",
      "Line 6 against the mean of the lines 1 to 5 at the header (with the U6 input tracks), before and after the tap:", "",
      table(["+VCAM", "gate corner", "rise before (ps)", "rise after (ps)", "fall before (ps)", "fall after (ps)"],
            [[vc + " V", cn] + [f(1e3 * l6[vc][cn][e][k], 0) for e in EDGES for k in ("before", "after")] for vc in VCAMS for cn in CORNERS]), "",
      "Line 6 differs from the other lines without the tap also (the U6.13 input is the first one on the net from U5). `results_rev3.md`, case 2, "
      "has the J1-J6 spread with and without the tap for each corner.", "")

    P("## XOR output: dead zone and linear range", "",
      "Model of the output: an ideal XOR of the two threshold crossings, then a linear output edge (0 to 100 %%). The propagation delay moves "
      "the output pulse and does not change its area. A pulse of |x| or more than the edge time reaches the rail, and its area is exactly "
      "VCC x |x|. A shorter pulse is a triangle with a smaller area. So the dead zone (the smallest |x| with a full-swing pulse) is the output "
      "edge time. The datasheet gives no edge time: %s ns at 1.8 V and %s ns at 3.3 V are estimates (fast / typ / slow). "
      "Datasheet tpd (CL 15 pF): %.1f-%.1f ns at 1.8 V, %.1f-%.1f ns at 3.3 V." % (
          " / ".join("%g" % x for x in U26["out_edge_ns_est"]["1.8"]), " / ".join("%g" % x for x in U26["out_edge_ns_est"]["3.3"]),
          U26["tpd_ns"]["1.8"][0], U26["tpd_ns"]["1.8"][1], U26["tpd_ns"]["3.3"][0], U26["tpd_ns"]["3.3"][1]), "",
      "The table gives the result of the firmware fit (a port of `extSyncCalFit()`) for the modelled detector output. "
      "'Shortest pulse' = the shortest XOR pulse among the points that the fit uses (2 cycles or more from the vertex).", "")
    rows = [[x["vcam"] + " V", "%g MHz" % x["clk"], x["case"], f(x["x_rise"], 2), f(x["x_fall"], 2), "%g" % x["edge_ns"], f(x["shortest_fit_pulse_ns"], 2),
             x["status"], "n/a" if x["fit_error"] is None else "%.4f" % x["fit_error"]] for x in xo if x["edge_ns"] == U26["out_edge_ns_est"][x["vcam"]][2]]
    P(table(["+VCAM", "clock", "case", "x rise", "x fall", "output edge (slow)", "shortest pulse", "fit", "fit - mean(x)"], rows), "")
    worst_fit = max(abs(x["fit_error"]) for x in xo if x["fit_error"] is not None)
    short = {("%g" % clk): min(x["shortest_fit_pulse_ns"] for x in xo if x["clk"] == clk) for clk in CLOCKS}
    slowest = max(max(v) for v in U26["out_edge_ns_est"].values())
    RES["xor_output"]["summary"] = {"dead_zone_ns": {vc: U26["out_edge_ns_est"][vc] for vc in VCAMS}, "shortest_fit_pulse_ns": short,
                                    "worst_fit_error_ns": worst_fit, "all_ok": all(x["status"] == "Ok" for x in xo)}
    marg = {(x["vcam"], "%g" % x["clk"]): min(y["shortest_fit_pulse_ns"] for y in xo if y["vcam"] == x["vcam"] and y["clk"] == x["clk"]) for x in xo}
    RES["xor_output"]["summary"]["shortest_fit_pulse_by_case_ns"] = {"%s V, %s MHz" % k: v for k, v in marg.items()}
    P("- Dead zone = output edge time: %s ns at +VCAM 1.8 V, %s ns at 3.3 V (fast / typ / slow, est)." % (
        " / ".join("%g" % x for x in U26["out_edge_ns_est"]["1.8"]), " / ".join("%g" % x for x in U26["out_edge_ns_est"]["3.3"])),
      "- The points that the fit uses are 2 cycles or more from the vertex: 13.33 ns at 150 MHz, 6.67 ns at 300 MHz. With equal offsets of the "
      "two edges all fit points have pulses of 6.67 ns or more, which is longer than the slowest edge estimate (%g ns): they are in the linear range." % slowest,
      "- The rising and the falling edge have different offsets at the U26 pins. Typical: %.2f ns at 1.8 V, %.2f ns at 3.3 V. Largest over all "
      "corners with a clean edge: %.2f ns at 1.8 V, %.2f ns at 3.3 V (U26 threshold at a band limit with slow camera gates: the slow CAL_TRIG edge "
      "crosses a low threshold early when it rises and late when it falls). The nearest fit point then has a shorter pulse:" % (
          abs([x for x in xo if x["vcam"] == "1.8" and x["case"] == "typical"][0]["x_rise"] - [x for x in xo if x["vcam"] == "1.8" and x["case"] == "typical"][0]["x_fall"]),
          abs([x for x in xo if x["vcam"] == "3.3" and x["case"] == "typical"][0]["x_rise"] - [x for x in xo if x["vcam"] == "3.3" and x["case"] == "typical"][0]["x_fall"]),
          dmax["1.8"], dmax["3.3"]))
    for (vc, k), v in sorted(marg.items()):
        slow_e = U26["out_edge_ns_est"][vc][2]
        P("  - +VCAM %s V, %s MHz: shortest pulse %.2f ns; slow edge estimate %g ns; margin %+.2f ns%s." % (
            vc, k, v, slow_e, v - slow_e, "" if v >= slow_e else " (inside the dead zone of the slow estimate)"))
    P("- In all rows the fit returns 'Ok'. Largest difference between the fit and the mean of the two edge offsets: %.4f ns." % worst_fit,
      "- A real gate can also remove or shorten a pulse that is not much longer than its internal delay (tpd is up to %.1f ns at 1.8 V). The model "
      "does not have that effect. The fit refuses data that are not two straight arms (residual check)." % U26["tpd_ns"]["1.8"][1],
      "- A difference between the A-to-Y and the B-to-Y delay of U26 moves the vertex by that difference. The datasheet gives one tpd range for "
      "both inputs. This is not in the model and not in the bias.",
      "- CAL_TRIG edge rate at the U26 threshold: %.1f ns/V or less at 1.8 V (limit %.0f ns/V), %.1f ns/V or less at 3.3 V (limit %.0f ns/V, SCES222R Table 5.3)." % (
          dtdv["1.8"], U26["dt_dv_max_ns_per_V"]["1.8"], dtdv["3.3"], U26["dt_dv_max_ns_per_V"]["3.3"]), "")

    yn = lambda b_: "yes" if b_ else "NO"
    nc = lambda x: "ringing" if x is None else f(x, 3)
    a0 = [a_ for a_ in altrs if a_["rs"] == 0 and a_["corner"] == "min"][0]
    a1 = [a_ for a_ in altrs if a_["rs"] == R82 and a_["corner"] == "min"][0]
    P("## CAL_SYNC edge and R82", "",
      "The CAL_SYNC track is %.1f mm long and has an open end (the U26 input, %.0f pF). The divider node drives it. At high frequency this node is "
      "C44 and C45 (a low impedance). Without a series resistor the track and the capacitances make a resonance at about %.0f MHz in the model, and "
      "the fast U19 edge excites it. R82 = %g ohm is in series at the start of the track and damps this resonance. The loss of the track is in the model "
      "as an estimate (%.3f ohm/mm in series)." % (sb["typ"]["cal_sync_mm"], CI["typ"], RES.get("ring_mhz") or 0.0, R82, CAL["loss"]["r_ohm_per_mm"]), "",
      "How much the U19 edge excites the resonance depends on the edge time of the U19 output. `devices.json` has an estimate for it "
      "(a linear ramp of 1 / 2 / 4 ns at the min / typ / max corner; the datasheet gives the edge into 1.8 nF only).", "",
      "Single pulse, new die, 50 ohm mode, typical detector parts, +12V and resistors at the corner of the row. R82 = 0 is a 0 ohm link. 'One crossing' = "
      "CAL_SYNC crosses each of the three U26 threshold corners one time at each edge (calibration pulse train, 150 MHz).", "",
      table(["R82 (ohm)", "U19 corner", "peak (V)", "lowest (V)", "ripple 10-20 ns after the edge (V pk-pk)", "one crossing, 1.8 V", "one crossing, 3.3 V",
             "J12 - CAL_SYNC, 1.8 V", "3.3 V"],
            [["%g%s" % (a_["rs"], " (board)" if a_["rs"] == R82 else ""), a_["corner"], f(a_["peak"]), f(a_["lowest"]), f(a_["ripple_10_20ns"], 3), yn(a_["clean"]["1.8"]), yn(a_["clean"]["3.3"]),
              nc(a_["jterm"]["1.8"]), nc(a_["jterm"]["3.3"])] for a_ in altrs]), "",
      "With R82 = %g ohm and the fast U19 corner CAL_SYNC goes from %.2f V to %.2f V (0 ohm link: %.2f V to %.2f V)." % (R82, a1["lowest"], a1["peak"], a0["lowest"], a0["peak"]), "",
      "### Comparison: the board without R82", "",
      "The same model with a 0 ohm link in the place of R82 (the board before R82 had no series resistor; its CAL_SYNC route was 1.3 mm longer). "
      "'Excluded' = the number of J12-side combinations (of %d) where CAL_SYNC crosses the U26 threshold more than one time at an edge; they are not in "
      "the minimum and the maximum of that row." % ncomb, "",
      table(["+VCAM", "R82", "typical bias (50 ohm mode)", "min", "max", "excluded for ringing", "remaining error at 150 MHz", "at 300 MHz"],
            [[vc + " V", lab, f(r_[vc]["typ_ns"], 3), f(r_[vc]["min_ns"], 2), f(r_[vc]["max_ns"], 2), "%d of %d" % (r_[vc]["not_clean"], ncomb),
              "+/- " + f(rs_["150"]["per_vcam"][vc]), "+/- " + f(rs_["300"]["per_vcam"][vc])]
             for vc in VCAMS for lab, r_, rs_ in (("%g ohm (board)" % R82, rec, resid), ("0 ohm", rec0, resid0))]), "",
      "R82 adds delay to CAL_SYNC (R82 with the capacitance of the track and of the U26 input), so the typical bias is lower by %.2f ns at 1.8 V and "
      "%.2f ns at 3.3 V than with the 0 ohm link." % (rec0["1.8"]["typ_ns"] - rec["1.8"]["typ_ns"], rec0["3.3"]["typ_ns"] - rec["3.3"]["typ_ns"]), "")

    P("## Divider waveform at CAL_SYNC (U26 pin 2)", "",
      "Bottom capacitance = C45 + the tracks of CAL_DIV and CAL_SYNC (%.1f mm), 2 vias and pads + U26 input (R82 taken as 0 ohm for the ratio). Exact compensation needs C_bottom = C_top x R79 / R80. "
      "Single pulse of 1000 ns, typical new die, 50 ohm mode. Overshoot against the settled level; settling to 2 %% of the settled level." % sb["typ"]["track_mm"], "",
      table(["detector set", "C top (pF)", "C bottom (pF)", "of it strays (pF)", "C ratio", "R ratio", "C ratio / R ratio", "time constant", "settled high (V)",
             "peak (V)", "overshoot (%)", "level 10 ns after the edge (V)", "settling, rise", "settling, fall", "lowest (V)"],
            [[w_["set"], f(w_["c_top_pF"]), f(w_["c_bottom_pF"]), f(w_["stray_pF"]), f(w_["hf_ratio"], 4), f(w_["dc_ratio"], 4), f(w_["hf_ratio"] / w_["dc_ratio"], 3),
              f(w_["tau_ns"], 0), f(w_["dc_high"], 3), f(w_["vmax"], 3), f(w_["overshoot_pct"], 1), f(w_["at_10ns"], 3), f(w_["settle_rise_ns"], 0),
              f(w_["settle_fall_ns"], 0), f(w_["vmin"], 3)] for w_ in wave]), "")
    P("In the calibration pulse train the high time is 160 ns (80 ns at 300 MHz), so the divider does not settle fully before the next edge. "
      "The crossing times are taken from the simulated train (last pulse). Mean of the two edges, U19 ramp start to U26 pin 2, typical threshold "
      "('ringing': more than one crossing at an edge):", "",
      table(["clock", "detector set", "+VCAM", "first pulse", "last pulse", "with two more pulses"],
            [["%g MHz" % c_["clk"], c_["set"], c_["vcam"] + " V", f(c_["mean_first"], 4), "ringing" if c_["mean_last"] is None else f(c_["mean_last"], 4),
              "not run" if c_["set"] == "typ" else "ringing" if c_["mean_more_pulses"] is None else f(c_["mean_more_pulses"], 4)] for c_ in conv]), "")
    v118, v133 = S.OC["vdd12"]["typ"], CAL["rail"]["v12_window_max"]
    P("### Voltage at U26 pin 2", "",
      "Single pulse of 300 ns, new die. Part sets: typ = typical parts; over = the over-compensated tolerance set (C44 +5 %%, C45 -5 %%, input and track "
      "capacitance at minimum, R82 -1 %%) with R79 -1 %% and R80 +1 %% (the highest DC level). U19 corner: typ = output edge 2 ns (est); min = the fast corner, "
      "output edge 1 ns (est) and the lowest output resistance. +12V: %.2f V (typical), %.1f V (the top of the power-good window) and %.2f V (the worst-case "
      "overvoltage threshold). Limits of the U26 input: %.1f V (recommended), %.1f V (absolute maximum), -0.5 V or 50 mA clamp current. The model has no clamp diode." % (
          v118, v133, CAL["rail"]["v12_window_max_worst"], U26["vi_max"], U26["vi_abs_max"]), "",
      table(["R82 (ohm)", "part set", "U19 corner", "+12V (V)", "J21 mode", "DC level (V)", "peak at U26 pin 2 (V)", "lowest (V)", "time above %.1f V (ns)" % U26["vi_max"],
             "time below -0.5 V (ns)", "peak at U19 output (V)"],
            [["%g" % v["r82"], v["set"], v["u19"], f(v["vdd"]), MODE_NAME[v["mode"]], f(v["dc"], 3), f(v["peak"], 3), f(v["min"], 3), f(v["ns_above_5v5"], 2),
              f(v["ns_below_m0v5"], 2), f(v["drv_peak"], 3)] for v in vmax_rows]), "")
    vsel = lambda key, pset, u19, vdd, r82=R82, fn=max: fn(v[key] for v in vmax_rows if v["vdd"] == vdd and v["u19"] == u19 and v["r82"] == r82 and v["set"] == pset)
    wb = [v for v in vmax_rows if v["r82"] == R82]
    RES["cal_sync_summary"] = {
        "dc_max_at_13v3": max(v["dc"] for v in wb if v["vdd"] == v133), "dc_max_at_13v67": max(v["dc"] for v in wb),
        "peak": {"%s|%s|%.2f" % (ps_, u_, vd_): vsel("peak", ps_, u_, vd_) for ps_ in ("typ", "over") for u_ in ("typ", "min") for vd_ in (v118, v133)},
        "lowest": {"%s|%s|%.2f" % (ps_, u_, vd_): vsel("min", ps_, u_, vd_, fn=min) for ps_ in ("typ", "over") for u_ in ("typ", "min") for vd_ in (v118, v133)},
        "peak_max_to_13v3": max(v["peak"] for v in wb if v["vdd"] <= v133), "peak_max": max(v["peak"] for v in wb),
        "lowest_min": min(v["min"] for v in wb), "peak_without_r82_fast_13v3": vsel("peak", "over", "min", v133, 0.0),
        "lowest_without_r82_fast_13v3": vsel("min", "over", "min", v133, 0.0, min)}
    cs = RES["cal_sync_summary"]
    P("Peak and lowest value with R82 = %g ohm (the larger of the two J21 modes):" % R82, "",
      table(["part set", "U19 corner", "peak at %.2f V" % v118, "lowest at %.2f V" % v118, "peak at %.1f V" % v133, "lowest at %.1f V" % v133],
            [[ps_, u_, f(vsel("peak", ps_, u_, v118), 2), f(vsel("min", ps_, u_, v118, fn=min), 2), f(vsel("peak", ps_, u_, v133), 2), f(vsel("min", ps_, u_, v133, fn=min), 2)]
             for ps_ in ("typ", "over") for u_ in ("typ", "min")]), "")
    P("- DC level (R79 -1 %%, R80 +1 %%): %.2f V at 13.3 V and %.2f V at 13.67 V. This is below 5.5 V." % (cs["dc_max_at_13v3"], cs["dc_max_at_13v67"]),
      "- Largest peak with +12V up to 13.3 V: %.2f V. Largest peak of the table (13.67 V): %.2f V. %s" % (
          cs["peak_max_to_13v3"], cs["peak_max"],
          "All peaks are below the recommended maximum of 5.5 V." if cs["peak_max"] <= U26["vi_max"] else
          ("The peaks above 5.5 V are below the absolute maximum of 6.5 V; the time above 5.5 V is in the table." if cs["peak_max"] <= U26["vi_abs_max"]
           else "Some peaks are above the absolute maximum of 6.5 V.")),
      "- Lowest value: %.2f V. %s" % (cs["lowest_min"],
          "The clamp diode of the input conducts below about -0.5 V; the model does not have the diode, so the real waveform after a falling edge differs "
          "from the model where it goes below -0.5 V. Hand estimate of the clamp current: (%.2f V - 0.5 V) / R82 = %.0f mA or less (limit 50 mA)." % (
              -cs["lowest_min"], 1e3 * (-cs["lowest_min"] - 0.5) / R82) if cs["lowest_min"] < -0.5 else
          "This is above -0.5 V, so the input clamp diode does not conduct."),
      "- With a 0 ohm link in the place of R82, the over-compensated set, the fast U19 corner and 13.3 V: peak %.2f V, lowest %.2f V." % (
          cs["peak_without_r82_fast_13v3"], cs["lowest_without_r82_fast_13v3"]), "")

    P("### Other values for C44 / C45", "",
      "Typical U19 (new die), 50 ohm mode, 150 MHz. 'J12 - CAL_SYNC' = the J12-side part of the bias with typical parts ('ringing': more than one "
      "crossing of the threshold). 'Clean cases' = the number of cases with one crossing at each edge, of 9: three part sets (typical; capacitors, "
      "input and track capacitance to the over-compensated side; to the under-compensated side) x three thresholds. Peak: +12V = 13.3 V, typical U19 "
      "edge, over-compensated part set.", "",
      table(["C44 (pF)", "C45 (pF)", "C ratio / R ratio", "time constant", "overshoot (%)", "level 10 ns after the edge (% of settled)",
             "J12 - CAL_SYNC, 1.8 V", "clean cases, 1.8 V", "J12 - CAL_SYNC, 3.3 V", "clean cases, 3.3 V", "peak at 13.3 V (V)"],
            [["%g" % a_["c44"], "%g" % a_["c45"], f(a_["hf_ratio"] / a_["dc_ratio"], 3), f(a_["tau_ns"], 0), f(a_["overshoot_pct"], 1), "%+.1f" % a_["at_10ns_pct"],
              nc(a_["jterm"]["1.8"]), "%d of 9" % a_["clean_count"]["1.8"], nc(a_["jterm"]["3.3"]), "%d of 9" % a_["clean_count"]["3.3"],
              f(a_["peak_at_13v3"], 2)] for a_ in alts]), "",
      "Exact compensation with C44 = 12 pF needs C45 = %.1f pF (typical strays and input capacitance of %.0f pF; %.1f pF with an input capacitance of 4 pF). "
      "%s So 12 pF / 12 pF is the best pair of the BOM values: with typical parts the C ratio is %.1f %% %s the R ratio. A larger C45 "
      "under-compensates the divider: after a falling edge CAL_SYNC stays above 0 V for a time (time constant in the table), near the low U26 "
      "threshold at +VCAM 1.8 V." % (
          sb["typ"]["c45_exact_pF"], CI["typ"], sb["typ"]["c45_exact_pF"] + CI["typ"] - 4.0, CAL["alternatives"]["caps_note"],
          abs(100 * (sb["typ"]["hf_ratio"] / sb["typ"]["dc_ratio"] - 1)), "above" if sb["typ"]["hf_ratio"] > sb["typ"]["dc_ratio"] else "below"), "")

    P("### Other values for R78", "",
      "Typical devices. 'camera - CAL_TRIG' = the camera-side part of the bias (the bias is the J12-side part minus this value). "
      "Columns: U26 input capacitance %.0f / %.0f / %.0f pF at threshold VCC / 2; then the threshold corners at %.0f pF." % (CI["min"], CI["typ"], CI["max"], CI["typ"]), "",
      table(["+VCAM", "R78 (ohm)", "camera - CAL_TRIG, C min", "C typ", "C max", "span", "threshold lo", "typ", "hi", "added delay on line 6, rise (ps)", "fall (ps)", "edge rate at U26 (ns/V)"],
            [[a_["vcam"] + " V", "%g" % a_["r78"], f(a_["cterm"]["min"], 3), f(a_["cterm"]["typ"], 3), f(a_["cterm"]["max"], 3), f(a_["cterm"]["min"] - a_["cterm"]["max"], 3)] +
             [f(x, 3) for x in a_["cterm_threshold"]] + [f(a_["skew_ps"]["rise"], 1), f(a_["skew_ps"]["fall"], 1), f(a_["dtdv"], 1)] for a_ in altr]), "")

    P("## Assumptions", "",
      "- U26 input: a capacitance to GND, %.0f pF typ (SCES222R Table 5.5, at 3.3 V; no limits are given), corner range %.0f-%.0f pF (%.0f pF = the given lower limit; "
      "%.0f pF is an estimate). No clamp diode, no input current. The same model at VCC 1.8 V with 3.8 V on the pin (the input accepts 5.5 V at any VCC)." % (
          CI["typ"], CI["min"], CI["max"], CI["min"], CI["max"]),
      "- U26 switching threshold: VCC / 2 typical (estimate), corners %s V at 1.8 V and %s V at 3.3 V (0.35-0.65 x VCC, made wider to the datasheet "
      "VIL max 0.8 V at 3.3 V). The same corner on both inputs. No hysteresis." % ("%.2f-%.2f" % (thv["1.8"]["lo"], thv["1.8"]["hi"]), "%.2f-%.2f" % (thv["3.3"]["lo"], thv["3.3"]["hi"])),
      "- +VCAM is exactly 1.8 V or 3.3 V. Its tolerance scales the U6 output and the U26 threshold together.",
      "- Track lengths of the detector nets: from `PiEBV_Pico.kicad_pcb` (`cal_devices.json`, `geometry`). Line values: F.Cu microstrip of `geometry_rev3.json` at 0.25 mm; "
      "the B.Cu part of CAL_SYNC uses the same values. Pad capacitance: parallel plate over the plane (%.2f pF for a 0805 pad, %.2f pF for a U26 pad; estimate). "
      "The +/- %.0f %% applies to the tracks, vias and pads of CAL_TRIG, CAL_DIV and CAL_SYNC only." % (PAD["r0805"], U26["pad_pF"], 100 * KT),
      "- R78-R80 and R82: 0805 model of `devices.json` (1 nH, 0.07 pF). C44, C45: ideal capacitors.",
      "- Loss of the long CAL_SYNC track: %.3f ohm/mm in series (estimate, see `cal_devices.json`, block `loss`). All other tracks are lossless, as in `signal_sim.py`." % CAL["loss"]["r_ohm_per_mm"],
      "- The calibration pulse train: width 24 cycles, period 64 cycles; %d pulses at 150 MHz and %d at 300 MHz are simulated, and the last one is measured." % (
          TRAIN_PULSES[150.0], TRAIN_PULSES[300.0]),
      "- D_true: single pulse, as `rev3_sim.py` (150 ns at the U19 output, 40 ns at the U6 outputs).",
      "- XOR output: the model of the section 'XOR output'. R81, C46 and the ADC are not simulated (time constant 1 ms; a constant offset and the gain drop out of the fit).",
      "- All device models, estimates and corners of `signal_sim.py` and `rev3_sim.py` (see the README).", "",
      "## Not in the model", "",
      "- Hardware: no value is measured.",
      "- The channel-to-channel skew of U6 and the difference between the two inputs of U26 (delay and threshold). The datasheets give no values for them.",
      "- Pulses near the internal delay of U26 (pulse swallowing), and the output edge of U26 (estimate).",
      "- Coupling between tracks, the loss of the tracks (the long CAL_SYNC track has an estimate), and the return path of the B.Cu part of CAL_SYNC.",
      "- The ribbon cable and the real camera input: D_true is defined at the header pins with 5 pF. A J12 cable other than 1 m RG-58 in Hi-Z mode changes D_true.",
      "- The UCC27524 output edge is an estimate (`devices.json`). The part of the bias on the J12 side depends on the edge shape (see the U19 corner row).",
      "- A difference between the PIO state machines is before the tap points; it is in D_true and in D_measured.", "")

    text = "\n".join(md)
    open(os.path.join(HERE, "results_cal.md"), "w", encoding="utf-8").write(text)

    def clean(o):
        if isinstance(o, dict):
            return {(k if isinstance(k, str) else "%g" % k if isinstance(k, float) else str(k)): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(x) for x in o]
        if isinstance(o, (np.floating, np.integer)):
            return float(o)
        return o
    json.dump(clean(RES), open(os.path.join(HERE, "results_cal.json"), "w"), indent=1, default=lambda o: None)
    print(text)
    print(f"\ncal_sim: {sp.runs} runs, {elapsed:.1f} s -> results_cal.md")


if __name__ == "__main__":
    main()
