"""Camera trigger source and External Sync Out (board Rev 3: GP11 trigger, GP9 -> J12).

1. Every accept/reject decision of the real src/pulse_timing.h (through the harness)
   matches an exact-rational model, for both trigger sources (TRIGSOURCE 0 = the marker,
   1 = a copy of the CH1 pulse) and signed EXTSYNCOFFSET values. The harness takes the
   offset in femtoseconds, the unit of PulseParams (the value as sent). It realizes to
   the nearest cycle with one rounding (a tie rounds away from 0) and must be within
   +-8 cycles; the trigger width (MARKERWIDTH, or
   WIDTH as the CH1 copy) must fit in the period less 13 cycles less a positive offset;
   MARKERWIDTH is checked only while the marker is the source.
2. For every accepted set, CH1, the trigger and External Sync Out run in the PIO model,
   enabled on the same cycle (the fifth state machine is on pio1; the model takes the
   one-write start of both blocks as given). Every period: the trigger rises with CH1 and
   is MARKERWIDTH (marker) or WIDTH (CH1 copy) wide; External Sync Out rises exactly the
   realized offset later (earlier if negative), with the same width. J12's duty is
   <= 50 % in both modes.
3. pulseOutputRuns(): for both sources the trigger and External Sync Out are off while
   DISARMED and run with live lasers.
"""
import os
import random
import subprocess
from fractions import Fraction as F
from math import floor

from pio_model import FIRST_RISE, LEAD, falls, rises, run

HARNESS = os.environ.get("PIDG_HARNESS") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "harness.exe" if os.name == "nt" else "harness")
random.seed(909)


def rnd(x):
    return floor(x + F(1, 2))


NS = 10**6  # fs in 1 ns


def off_cycles(fs, clk):  # femtoseconds -> nearest cycle, a tie away from 0 (exact)
    c = rnd(F(abs(fs) * clk, 10**15))
    return -c if fs < 0 else c


def fmt3s(x):  # exact half-up to 3 decimals, signed
    v = rnd(abs(x) * 1000)
    return ("-" if x < 0 else "") + "%d.%03d" % (v // 1000, v % 1000)


def harness(rows):
    inp = "".join(" ".join(map(str, r)) + "\n" for r in rows)
    out = subprocess.run([HARNESS], input=inp, capture_output=True, text=True).stdout.splitlines()
    assert len(out) == len(rows), (len(out), len(rows))
    return out


clks = [150000000, 300000000, 125000000, 133000000, 200000000]  # 300 MHz: DIP switch ON
cases = []
for clk in clks:
    cyc = F(10**9, clk)
    for _ in range(1000):
        f = random.choice([1, 1000, 7000, 50000, 100000, 1000000, clk // 40, clk // 30, clk // 24, clk // 20,
                           random.randint(1, 60000), random.randint(1, clk // 16)])
        P = rnd(F(clk, f))
        per_ns = int(P * cyc)
        w = random.choice([20, 50, 100, 1000, int((P - 13) * cyc) + random.randint(-30, 10), per_ns // 2 + random.randint(-10, 10),
                           random.randint(0, 1100)])
        d = random.choice([0, 0, 0, 7, 20, 100, 10000, random.randint(0, max(1, per_ns // 2))])
        mw = random.choice([20, 2000, 0, per_ns // 2 + random.randint(-10, 10), int((P - 13) * cyc) + random.randint(-60, 10),
                            random.randint(0, 3000)])
        cb = random.choice([0, 0, 0, 1])
        pg = random.choice([0, 0, 0, 1, 2])
        ts = random.choice([0, 0, 1, 1, 2])
        edge = int(F(17, 2) * cyc * NS)  # 8.5 cycles in fs, rounded down
        eo = random.choice([0, 0, 10 * NS, -10 * NS, 13 * NS, -13 * NS, int(8 * cyc * NS), -int(8 * cyc * NS),
                            edge + random.randint(-2, 2), -edge + random.randint(-2, 2),
                            int((random.randint(-8, 7) + F(1, 2)) * cyc * NS) + random.randint(-1, 1),  # near a tie
                            random.randint(-70 * NS, 70 * NS), random.randint(-70 * NS, 70 * NS),
                            random.randint(-70, 70) * NS, random.randint(-2 * 10**18, 2 * 10**18),
                            random.choice([2**63 - 1, -2**63, 10**15, -10**15])])
        cases.append((clk, f, max(0, w), d, max(0, mw), cb, pg, 10000, 0, ts, eo))
out = harness(cases)

nacc = nrej = nsim = 0
nsrc = [0, 0]
mism = []
for c, line in zip(cases, out):
    clk, f, w, d, mw, cb, pg, lead_ns, lag_ns, ts, eo = c
    P = rnd(F(clk, f))
    W = rnd(F(w * clk, 10**9)); D = rnd(F(d * clk, 10**9)); MW = rnd(F(mw * clk, 10**9))
    L = rnd(F(lead_ns * clk, 10**9)); G = rnd(F(lag_ns * clk, 10**9))
    O = off_cycles(eo, clk)
    late = max(O, 0)
    ok = (1 <= P <= 0xFFFFFFFF and ts <= 1 and abs(O) <= LEAD and W >= 3 and
          (not cb or D >= W + 1) and D + W + 5 + LEAD <= P and D + 2 * W <= P)
    if ts == 0:
        ok = ok and MW >= 3 and MW + 5 + LEAD + late <= P and 2 * MW <= P
    else:
        ok = ok and W + 5 + LEAD + late <= P
    if pg:
        ok = ok and L >= 5 + LEAD and L + D + W + G + 3 <= P
    if not line.startswith("OK"):
        nrej += 1
        if ok or not line.startswith("ERR"):
            mism.append(("rejected but legal", c, line))
        continue
    nacc += 1
    if not ok:
        mism.append(("accepted but illegal", c, line))
        continue
    t = line.split()
    TW = MW if ts == 0 else W
    if list(map(int, t[1:4])) != [P, W, D] or int(t[5]) != MW or list(map(int, t[26:29])) != [ts, TW, O]:
        mism.append(("cycles", c, t[1:6], t[26:29]))
        continue
    if t[32] != fmt3s(F(O * 10**9, clk)):
        mism.append(("format", c, t[32]))
        continue
    if 2 * TW > P:
        mism.append(("J12 duty above 50 %", c, TW, P))
        continue
    gate0 = 8 if pg == 2 else 0
    gate1 = 8 if pg else 0
    want_run = [3 + gate0, 3 + 20 + gate1]
    if list(map(int, t[33:35])) != want_run:
        mism.append(("run masks", c, t[33:35], want_run))
        continue
    w1 = tuple(map(int, t[10:13])); w3 = tuple(map(int, t[16:19])); we = tuple(map(int, t[29:32]))
    if w1[0] != LEAD or w3[0] != LEAD or we[0] != LEAD + O:
        mism.append(("delay words", c, w1, w3, we))
        continue
    K = 3
    until = K * P + 2 * LEAD + 20
    e1, e3, ee = run(w1, until), run(w3, until), run(we, until)
    r1, r3, re_ = rises(e1), rises(e3), rises(ee)
    good = len(r1) >= K and r1[:K] == [FIRST_RISE + k * P for k in range(K)]
    good = good and r3[:K] == r1[:K] and re_[:K] == [x + O for x in r1[:K]]
    good = good and all(fl - r == TW for r, fl in zip(r3, falls(e3))) and len(falls(e3)) >= K - 1
    good = good and all(fl - r == TW for r, fl in zip(re_, falls(ee))) and len(falls(ee)) >= K - 1
    nsim += 1
    nsrc[ts] += 1
    if not good:
        mism.append(("sim", c, r1[:3], r3[:3], re_[:3]))

print("extsync: accepted", nacc, "rejected", nrej, "simulated", nsim, "(marker %d, CH1 copy %d)" % tuple(nsrc),
      "mismatches", len(mism))
for m in mism[:10]:
    print(m)
failed = bool(mism)

# Boundary 1: +-8 cycles, in fs. The limit is 8.5 cycles: 56666666.67 fs at 150 MHz and
# 28333333.33 fs at 300 MHz. The last fs below it realizes as 8 cycles, the first fs above
# it is rejected, and the rejection names the range. Also the whole-ns values next to it
# (56 / 57 ns, 28 / 29 ns) and -56.6 ns at 150 MHz (8.49 cycles -> -8).
def base(clk, eo):
    return (clk, 1000, 100, 10000, 2000, 0, 0, 10000, 100000, 0, eo)


rows, want = [], []
for clk, okfs, text in ((150000000, 56666666, "+-8 cycles (+-53.333 ns)"), (300000000, 28333333, "+-8 cycles (+-26.667 ns)")):
    okns = okfs // NS
    for sign in (1, -1):
        rows += [base(clk, sign * okfs), base(clk, sign * (okfs + 1)), base(clk, sign * okns * NS),
                 base(clk, sign * (okns + 1) * NS), base(clk, sign * (8 * 10**15 // clk))]  # 8 cycles
        want += [("OK", sign * 8), ("ERR", text), ("OK", sign * 8), ("ERR", text), ("OK", sign * 8)]
rows += [base(150000000, -56600000)]
want += [("OK", -8)]
bad = []
for r, (kind, val), line in zip(rows, want, harness(rows)):
    if kind == "OK":
        if not line.startswith("OK") or int(line.split()[28]) != val:
            bad.append((r, line))
    elif not line.startswith("ERR") or "EXTSYNCOFFSET" not in line or val not in line:
        bad.append((r, line))
print("boundary EXTSYNCOFFSET within +-8 cycles (150 and 300 MHz):", "ok" if not bad else bad)
failed = failed or bool(bad)

# Boundary 2: one rounding, to the nearest cycle; a tie rounds away from 0. Ties that a
# decimal value can hit: 150 MHz 10, 30, 50 ns (1.5, 4.5, 7.5 cycles); 300 MHz 5, 15, 25 ns.
# 1 fs below a tie rounds toward 0. Half a cycle is 3333333.33 fs (150 MHz) and
# 1666666.67 fs (300 MHz). 1.6 ns at 300 MHz is 0.48 cycle -> 0 (a rounding to whole ns
# first would give 2 ns -> 1 cycle).
cases = [(150000000, 3 * NS, 0), (150000000, 4 * NS, 1), (150000000, -3 * NS, 0), (150000000, -4 * NS, -1),
         (150000000, 0, 0), (150000000, 3333333, 0), (150000000, 3333334, 1), (150000000, -3333333, 0),
         (150000000, -3333334, -1)]
for clk, ties in ((150000000, (10, 30, 50)), (300000000, (5, 15, 25))):
    for ns in ties:
        up = (2 * ns * clk // 10**9 + 1) // 2  # (k + 0.5) cycles -> k + 1
        for sign in (1, -1):
            cases += [(clk, sign * ns * NS, sign * up), (clk, sign * (ns * NS - 1), sign * (up - 1)),
                      (clk, sign * (ns * NS + 1), sign * up)]
cases += [(300000000, 1600000, 0), (300000000, -1600000, 0), (300000000, 1700000, 1), (300000000, -1700000, -1),
          (300000000, 1666666, 0), (300000000, 1666667, 1), (300000000, -1666666, 0), (300000000, -1666667, -1)]
got = [int(line.split()[28]) if line.startswith("OK") else None for line in harness([base(c, eo) for c, eo, _ in cases])]
bad = [(c, g) for c, g in zip(cases, got) if g != c[2]]
print("boundary EXTSYNCOFFSET rounds once, to the nearest cycle, a tie away from 0:", "ok" if not bad else bad)
failed = failed or bool(bad)

# Boundary 3: a positive offset takes its cycles from the largest trigger width. 7.5 MHz at
# 150 MHz is 20 cycles; offset +13 ns = 2 cycles. Marker: 5 cycles (33 ns) fit, 6 (40 ns) do
# not. CH1 copy (DELAY 0): the same for WIDTH. A negative offset costs nothing: 7 cycles fit.
rows = [(150000000, 7500000, 20, 0, 33, 0, 0, 10000, 100000, 0, 13 * NS),
        (150000000, 7500000, 20, 0, 40, 0, 0, 10000, 100000, 0, 13 * NS),
        (150000000, 7500000, 33, 0, 2000, 0, 0, 10000, 100000, 1, 13 * NS),
        (150000000, 7500000, 40, 0, 2000, 0, 0, 10000, 100000, 1, 13 * NS),
        (150000000, 7500000, 20, 0, 47, 0, 0, 10000, 100000, 0, -13 * NS),
        (150000000, 7500000, 47, 0, 2000, 0, 0, 10000, 100000, 1, -13 * NS)]
lines = harness(rows)
ok = (lines[0].startswith("OK") and lines[2].startswith("OK") and lines[4].startswith("OK") and lines[5].startswith("OK") and
      lines[1].startswith("ERR") and "1/FREQ - 15 cycles with this EXTSYNCOFFSET" in lines[1] and
      "max MARKERWIDTH 33.333 ns" in lines[1] and
      lines[3].startswith("ERR") and "with this EXTSYNCOFFSET (WIDTH <= 1/FREQ - 15 cycles)" in lines[3] and
      "max WIDTH 33.333 ns" in lines[3])
print("boundary trigger width <= 1/FREQ - 13 cycles - offset:", "ok" if ok else lines)
failed = failed or not ok

# Boundary 4: as the CH1 copy, MARKERWIDTH is not checked: 0 ns and 600 us at 1 kHz are
# accepted, and both are rejected with the marker as the source.
rows = [(150000000, 1000, 100, 10000, mw, 0, 0, 10000, 100000, ts, 0) for ts in (1, 0) for mw in (0, 600000)]
lines = harness(rows)
ok = lines[0].startswith("OK") and lines[1].startswith("OK") and all("MARKERWIDTH" in x for x in lines[2:]) and \
    all(x.startswith("ERR") for x in lines[2:])
print("boundary MARKERWIDTH unchecked while the source is CH1:", "ok" if ok else lines)
failed = failed or not ok
raise SystemExit(1 if failed else 0)
