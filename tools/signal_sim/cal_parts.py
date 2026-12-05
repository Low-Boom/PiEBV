"""cal_parts.py - the parts of the J12 self-calibration detector (Rev 3 board: U26, R78-R80, R82, C44, C45).

rev3_sim.py and cal_sim.py use this module, so the two scripts have the same detector model.
Input: cal_devices.json (part values, the track lengths of the nets CAL_TRIG, CAL_DIV and CAL_SYNC, the
U26 data). The tap pad R78.1 on Trigger6 and the branch U19.7 -> R79.1 -> C44.1 of EXT_SYNC_DRIVE_RAW come
from geometry_rev3.json (through signal_sim.Ckt.net).

  U26 pin 1  CAL_TRIG  camera trigger line 6 at the R78.1 pad (5.9 mm from U6.12), through R78
  U26 pin 2  CAL_SYNC  the U19 output (EXT_SYNC_DRIVE_RAW) through R79 || C44, the divider node CAL_DIV
                       (R80 || C45 to GND) and the series resistor R82
"""
import json
import math
import os

import signal_sim as S

HERE = os.path.dirname(os.path.abspath(__file__))
CAL = json.load(open(os.path.join(HERE, "cal_devices.json")))
U26, PARTS, GEO, FW, PAD = CAL["u26"], CAL["parts"], CAL["geometry"], CAL["firmware"], CAL["pad_pF"]
RT, CT, KT = PARTS["r_tol"], PARTS["c_tol"], PARTS["trace_c_tol"]
CI = U26["ci_pF"]
node = S.node


def u26_th(vc):
    """Switching threshold corners of U26 in volts at +VCAM = vc ('1.8' or '3.3')."""
    v = float(vc)
    fr = U26["vth_frac"]
    return {"lo": min(fr["lo"] * v, U26["vil_max"][vc]), "typ": fr["typ"] * v, "hi": max(fr["hi"] * v, U26["vih_min"][vc])}


def det_sync(**kw):
    """Parts of the CAL_SYNC side. ktr scales the capacitance of the CAL_DIV / CAL_SYNC tracks, vias and pads.
    r82 = 0: a 0 ohm link in the place of R82."""
    d = dict(r79=PARTS["r79"], r80=PARTS["r80"], c44=PARTS["c44_pF"], c45=PARTS["c45_pF"], ci=CI["typ"], ktr=1.0, r82=PARTS["r82"])
    d.update(kw)
    return d


def det_trig(**kw):
    """Parts of the CAL_TRIG side."""
    d = dict(r78=PARTS["r78"], ci=CI["typ"], ktr=1.0)
    d.update(kw)
    return d


def sync_sets(r82=None):
    """Corner sets of the CAL_SYNC parts. 'over' = the largest C44 / (C44 + C45 + strays) against R80 / (R79 + R80)."""
    r82 = PARTS["r82"] if r82 is None else r82
    return {
        "typ": det_sync(r82=r82),
        "over": det_sync(c44=PARTS["c44_pF"] * (1 + CT), c45=PARTS["c45_pF"] * (1 - CT), ci=CI["min"], ktr=1 - KT,
                         r79=PARTS["r79"] * (1 + RT), r80=PARTS["r80"] * (1 - RT), r82=r82 * (1 - RT)),
        "under": det_sync(c44=PARTS["c44_pF"] * (1 - CT), c45=PARTS["c45_pF"] * (1 + CT), ci=CI["max"], ktr=1 + KT,
                          r79=PARTS["r79"] * (1 - RT), r80=PARTS["r80"] * (1 + RT), r82=r82 * (1 + RT)),
    }


TRIG_SETS = {
    "typ": det_trig(),
    "fast": det_trig(r78=PARTS["r78"] * (1 - RT), ci=CI["min"], ktr=1 - KT),
    "slow": det_trig(r78=PARTS["r78"] * (1 + RT), ci=CI["max"], ktr=1 + KT),
}


def cal_line(c, a, b, width, mm, k=1.0, loss=False):
    """A detector track (microstrip values of F.Cu at this width; B.Cu has the same height above its plane).
    k scales its capacitance: Z0 / sqrt(k), delay x sqrt(k). loss: series resistance (cal_devices.json,
    'loss'), in pieces of 6 mm or less; without it the resonance of the CAL_SYNC track has no damping
    other than R82."""
    p = S.LAYERS["F.Cu_w%.3f" % width]
    if loss and CAL["loss"]["r_ohm_per_mm"] > 0:
        n = max(1, int(math.ceil(mm / 6.0)))
        cur = a
        for i in range(n):
            m1, m2 = c.uid("q"), (b if i == n - 1 else c.uid("q"))
            c.R(cur, m1, CAL["loss"]["r_ohm_per_mm"] * mm / n)
            cal_line(c, m1, m2, width, mm / n, k)
            cur = m2
        return
    if mm < S.LUMP_MM:
        c.C(a, p["C_pF_per_mm"] * mm / 2 * k)
        c.L(a, b, p["L_nH_per_mm"] * mm)
        c.C(b, p["C_pF_per_mm"] * mm / 2 * k)
    else:
        c.T(a, b, p["z0_ohm"] / math.sqrt(k), p["td_ps_per_mm"] * mm * 1e-3 * math.sqrt(k))


def has_tap(geom=None):
    """True if Trigger6 of the geometry has the R78.1 pad as a node (the final Rev 3 board)."""
    g = (geom or S.GEOM)["nets"].get("Trigger6", {"pads": []})
    return any(p["pad"] == "R78.1" for p in g["pads"])


def add_cal_trig(c, d):
    """R78.1 pad on Trigger6 (the node is in the geometry), R78, CAL_TRIG, U26 pin 1."""
    assert has_tap(), "the geometry has no R78.1 pad on Trigger6: make geometry_rev3.json from the final Rev 3 board"
    k = d["ktr"]
    c.C(node("R78.1"), PAD["r0805"])                   # the R78.1 pad is on the camera line: not scaled
    S.add_r(c, "R78.1", "R78.2", d["r78"], "0805")
    c.C(node("R78.2"), PAD["r0805"] * k)
    cal_line(c, node("R78.2"), node("U26.1"), GEO["cal_trig"]["width_mm"], GEO["cal_trig"]["r78_to_u26_mm"], k)
    c.C(node("U26.1"), U26["pad_pF"] * k + d["ci"])


def add_cal_sync(c, d):
    """R79 || C44 from EXT_SYNC_DRIVE_RAW (its branch to R79.1 / C44.1 is in the geometry), CAL_DIV with
    R80 || C45, R82, CAL_SYNC, U26 pin 2."""
    pads = {p["pad"] for p in S.GEOM["nets"]["EXT_SYNC_DRIVE_RAW"]["pads"]}
    assert {"R79.1", "C44.1"} <= pads, "the geometry has no branch to R79.1 / C44.1: make geometry_rev3.json from the final Rev 3 board"
    k, g = d["ktr"], GEO["cal_div"]
    w = g["width_mm"]
    c.C(node("R79.1"), PAD["r0805"])                   # pads on the driver output net: not scaled
    c.C(node("C44.1"), PAD["c0805"])
    S.add_r(c, "R79.1", "R79.2", d["r79"], "0805")
    c.C(node("C44.1"), d["c44"], node("C44.2"))
    for p in ("R79.2", "R80.1", "R82.1"):
        c.C(node(p), PAD["r0805"] * k)
    for p in ("C44.2", "C45.1"):
        c.C(node(p), PAD["c0805"] * k)
    cal_line(c, node("C44.2"), node("C45.1"), w, g["c44_to_c45_mm"], k)
    cal_line(c, node("R79.2"), node("R80.1"), w, g["r79_to_r80_mm"], k)
    cal_line(c, node("R80.1"), node("C45.1"), w, g["r80_to_c45_mm"], k)
    cal_line(c, node("C45.1"), node("R82.1"), w, g["c45_to_r82_mm"], k)
    S.add_r(c, "R80.1", "0", d["r80"], "0805")
    c.C(node("C45.1"), d["c45"])
    S.add_r(c, "R82.1", "R82.2", d["r82"], "0805")     # r82 = 0: 1 mohm
    c.C(node("R82.2"), PAD["r0805"] * k)
    g = GEO["cal_sync"]
    cur, runs = node("R82.2"), g["r82_to_u26"]
    for i, r in enumerate(runs):
        if i > 0 and runs[i - 1]["layer"] != r["layer"]:
            v = c.uid("v")
            c.C(cur, S.VIA["C_pF_est"] / 2 * k)
            c.L(cur, v, S.VIA["L_nH_est"])
            c.C(v, S.VIA["C_pF_est"] / 2 * k)
            cur = v
        nxt = node("U26.2") if i == len(runs) - 1 else c.uid("w")
        cal_line(c, cur, nxt, g["width_mm"], r["len_mm"], k, loss=True)
        cur = nxt
    c.C(node("U26.2"), U26["pad_pF"] * k + d["ci"])


def sync_c_bottom(d):
    """Capacitance from CAL_DIV and CAL_SYNC to GND (pF), and the two ratios of the divider (R82 taken as 0 ohm)."""
    gd, gs = GEO["cal_div"], GEO["cal_sync"]
    p = S.LAYERS["F.Cu_w%.3f" % gs["width_mm"]]
    runs = gs["r82_to_u26"]
    mm_div = gd["c44_to_c45_mm"] + gd["r79_to_r80_mm"] + gd["r80_to_c45_mm"] + gd["c45_to_r82_mm"]
    mm_sync = sum(r["len_mm"] for r in runs)
    nvia = sum(1 for i, r in enumerate(runs) if i and runs[i - 1]["layer"] != r["layer"])
    stray = d["ktr"] * (p["C_pF_per_mm"] * (mm_div + mm_sync) + nvia * S.VIA["C_pF_est"] + 4 * PAD["r0805"] + 2 * PAD["c0805"] + U26["pad_pF"])
    stray += S.BP["r0805"]["cp_pF"]                    # R80 body
    ctop = d["c44"] + S.BP["r0805"]["cp_pF"]
    cbot = d["c45"] + stray + d["ci"]
    return {"track_mm": mm_div + mm_sync, "cal_div_mm": mm_div, "cal_sync_mm": mm_sync, "stray_pF": stray, "c_bottom_pF": cbot, "c_top_pF": ctop,
            "hf_ratio": ctop / (ctop + cbot), "dc_ratio": d["r80"] / (d["r79"] + d["r80"]),
            "c45_exact_pF": ctop * d["r79"] / d["r80"] - stray - d["ci"],
            "tau_ns": 1e-3 * d["r79"] * d["r80"] / (d["r79"] + d["r80"]) * (ctop + cbot)}
