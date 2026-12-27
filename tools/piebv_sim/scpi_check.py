#!/usr/bin/env python3
"""SCPI check: the firmware's command protocol (src/protocol.cpp), run in the simulator.

    python tools/piebv_sim/scpi_check.py [path to piebv_sim]

Each check sends program messages to a fresh simulator and compares the replies. The
simulator runs the real protocol code, so a pass here means the same on the board for
everything that does not need hardware (see README.md). Exit code 0 = all passed.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "piebv_sim.exe" if os.name == "nt" else "piebv_sim")

failures = 0


def run(*lines, args=()):
    """Send the lines (each one program message) and return the reply lines."""
    data = "".join(l + "\n" for l in lines).encode("utf-8")
    out = subprocess.run([SIM, *args], input=data, capture_output=True, timeout=20).stdout
    text = out.decode("utf-8", "replace")
    assert text == "" or text.endswith("\r\n"), "every reply ends in CR LF: %r" % text[-20:]
    return text.split("\r\n")[:-1] if text else []


def check(name, got, want):
    global failures
    def same(g, w):
        if isinstance(w, re.Pattern):
            return isinstance(g, str) and w.fullmatch(g) is not None
        return g == w
    if isinstance(want, list):
        ok = isinstance(got, list) and len(got) == len(want) and all(same(g, w) for g, w in zip(got, want))
    else:
        ok = same(got, want)
    if not ok:
        failures += 1
        print("FAIL %s\n  got:  %r\n  want: %r" % (name, got, want))


NR3 = r"[0-9]\.[0-9]{9}E[+-][0-9]{2}"

# --- identification and IEEE 488.2 common commands
check("*IDN?", run("*IDN?"), ["PiEBV,simulator,0,protocol and timing code from ../../src"])
check("no greeting, nothing unasked", run(), [])
check("power-on bit", run("*ESR?", "*ESR?"), ["128", "0"])
check("*OPC? *TST?", run("*OPC?;*TST?"), ["1;0"])
check("*OPC sets bit 0", run("*ESR?", "*OPC", "*ESR?"), ["128", "1"])
check("*ESE / *SRE", run("*ESE 36;*ESE?;*SRE 255;*SRE?"), ["36;191"])
check("*STB? with an error", run("*CLS", "FOO", "*ESE 32;*STB?"), ["36"])
check("*CLS clears the queue", run("FOO", "*CLS", "SYST:ERR:COUN?"), ["0"])
check("*RST: defaults, disarmed", run("FREQ 2000;OUTP ON", "*RST", "FREQ?;OUTP?"), ["1.000000000E+03;0"])

# --- settings are silent; queries return realized values in NR3
check("settings give no reply", run("FREQ 1000", "PULS:WIDT 100 NS", "OUTP:COMB OFF", "PIX:GATE OFF"), [])
check("realized width", run("PULS:WIDT 101NS", "PULS:WIDT?"), ["1.000000000E-07"])
check("realized delay", run("PULS:DOUB:DEL 1003 ns", "PULS:DOUB:DEL?"), ["1.000000000E-06"])
check("seconds without suffix", run("PULS:WIDT 2E-7", "PULS:WIDT?"), ["2.000000000E-07"])
check("suffixes", run("PULS:DOUB:DEL 0.002 MS;:MARK:WIDT 1US;:FREQ 2 KHZ", "PULS:DOUB:DEL?;:MARK:WIDT?;:FREQ?"),
      ["2.000000000E-06;1.000000000E-06;2.000000000E+03"])
check("MHZ is mega", run("FREQ 0.001 MHZ", "FREQ?"), ["1.000000000E+03"])
check("6.667 ns steps", run("PULS:WIDT 21NS", "PULS:WIDT?"), ["2.000000000E-08"])
check("6.667 ns steps, not exact", run("PULS:WIDT 27NS", "PULS:WIDT?"), ["2.666666667E-08"])
check("number too long is rejected", run("PULS:WIDT " + "0.1" + "0" * 50 + "E-6", "SYST:ERR?"),
      [re.compile(r'-222,"Data out of range;number too long"')])
check("long exponent is rejected", run("FREQ 1." + "0" * 50 + "E3", "SYST:ERR?"),
      [re.compile(r'-222,"Data out of range;number too long"')])
check("out-of-range boolean is rejected", run("OUTP 1e300", "SYST:ERR?"),
      [re.compile(r'-222,"Data out of range;number too large"')])
check("out-of-range byte is rejected", run("*ESE 1e300", "SYST:ERR?"),
      [re.compile(r'-222,"Data out of range;number too large"')])
check("period", run("FREQ 1000", "PULS:PER?"), ["1.000000000E-03"])
check("sync clock", run("SOUR:SYNC:FREQ?"), ["1.000000000E+06"])
check("double pulse always on", run("PULS:DOUB?"), ["1"])
check("DEFault", run("PULS:WIDT 200NS", "PULS:WIDT DEF", "PULS:WIDT?"), ["1.000000000E-07"])
check("300 MHz steps", run("PULS:WIDT 12NS", "PULS:WIDT?", args=("--overclock",)), ["1.333333333E-08"])
check("pixel gate", run("PIX:GATE ARMED", "PIX:GATE?", "PIX:GATE ALW;GATE?", "PIX:GATE OFF;GATE?"),
      ["ARM", "ALW", "OFF"])
check("combine", run("OUTP:COMB ON", "OUTP:COMB?", "OUTP:COMB 0;COMB?"), ["1", "0"])
check("pixel window", run("FREQ 2000;:PIX:GATE ALW", "PIX:WIND?"), [re.compile(NR3 + "," + NR3 + "," + NR3)])

# --- camera trigger source (board Rev 3: replaces jumper J10)
check("trigger source: default, CH1, long form, lower case, DEFault",
      run("OUTP:TRIG:SOUR?", "OUTP:TRIG:SOUR CH1;SOUR?", ":OUTPut:TRIGger:SOURce MARKer;SOURce?", "outp:trig:sour ch1;sour?",
          "OUTP:TRIG:SOUR DEF;SOUR?"), ["MARK", "CH1", "MARK", "CH1", "MARK"])
check("trigger source: bad value", run("OUTP:TRIG:SOUR CH2", "SYST:ERR?", "OUTP:TRIG:SOUR?"),
      ['-224,"Illegal parameter value;use MARKer or CH1"', "MARK"])
check("*RST sets the trigger source to MARK", run("OUTP:TRIG:SOUR CH1", "*RST", "OUTP:TRIG:SOUR?"), ["MARK"])
check("trigger source can change while armed", run("OUTP ON", "OUTP:TRIG:SOUR CH1;SOUR?;:OUTP?", "SYST:ERR?"),
      ["CH1;1", '0,"No error"'])
check("MARKERWIDTH is checked with the marker as the source",
      run("PULS:DOUB:DEL 500 NS;:FREQ 400 KHZ", "SYST:ERR?", "FREQ?"),
      [re.compile(r'-221,"Settings conflict;MARKERWIDTH must be <= half the period .*max MARKERWIDTH 1246\.667 ns"'),
       "1.000000000E+03"])
check("MARKERWIDTH is not checked with CH1 as the source",
      run("PULS:DOUB:DEL 500 NS;:OUTP:TRIG:SOUR CH1;:FREQ 400 KHZ", "FREQ?;:SYST:ERR?", "OUTP:TRIG:SOUR MARK", "SYST:ERR?",
          "OUTP:TRIG:SOUR?"),
      ['4.000000000E+05;0,"No error"',
       re.compile(r'-221,"Settings conflict;MARKERWIDTH must be <= half the period .*"'), "CH1"])

# --- External Sync Out offset (board Rev 3: J12 on GP9). The simulator has no flash.
check("offset: default 0, signed, realized", run("OUTP:EXTS:OFFS?", "OUTP:EXTS:OFFS -10 NS;OFFS?", ":OUTPut:EXTSync:OFFSet 2E-8;OFFSet?"),
      ["0.000000000E+00", "-1.333333333E-08", "2.000000000E-08"])
check("offset: +-8 cycles", run("OUTP:EXTS:OFFS 53 NS;OFFS?", "OUTP:EXTS:OFFS -53 NS;OFFS?", "*CLS", "OUTP:EXTS:OFFS 57 NS",
                                 "SYST:ERR?", "OUTP:EXTS:OFFS -57 NS", "SYST:ERR?", "OUTP:EXTS:OFFS?"),
      ["5.333333333E-08", "-5.333333333E-08"] +
      ['-221,"Settings conflict;EXTSYNCOFFSET must be within +-8 cycles (+-53.333 ns)"'] * 2 + ["-5.333333333E-08"])
check("offset: +-8 cycles at 300 MHz", run("OUTP:EXTS:OFFS 27 NS;OFFS?", "*CLS", "OUTP:EXTS:OFFS 29 NS", "SYST:ERR?",
                                            args=("--overclock",)),
      ["2.666666667E-08", '-221,"Settings conflict;EXTSYNCOFFSET must be within +-8 cycles (+-26.667 ns)"'])
# The value as sent is rounded once, to the nearest cycle (a tie away from 0). It is not
# rounded to whole ns first: -56.6 ns is 8.49 cycles at 150 MHz -> -8 (-57 ns would be
# refused), and 1.6 ns is 0.48 cycle at 300 MHz -> 0 (2 ns would be 1 cycle).
C150 = ["0.000000000E+00", "6.666666667E-09", "1.333333333E-08", "2.000000000E-08", "2.666666667E-08",
        "3.333333333E-08", "4.000000000E-08", "4.666666667E-08", "5.333333333E-08"]  # 0..8 cycles at 150 MHz
C300 = ["0.000000000E+00", "3.333333333E-09", "6.666666667E-09", "1.000000000E-08", "1.333333333E-08",
        "1.666666667E-08", "2.000000000E-08", "2.333333333E-08", "2.666666667E-08"]  # 0..8 cycles at 300 MHz
RANGE150 = '-221,"Settings conflict;EXTSYNCOFFSET must be within +-8 cycles (+-53.333 ns)"'
RANGE300 = '-221,"Settings conflict;EXTSYNCOFFSET must be within +-8 cycles (+-26.667 ns)"'


def offsets(name, pairs, args=()):
    """pairs: (value as typed, the realized reply, or the error for a refused value)."""
    lines, want = ["OUTP:EXTS:OFFS 0"], []
    for typed, reply in pairs:
        if reply.startswith("-221"):  # refused: the error, and the offset stays 0
            lines += ["OUTP:EXTS:OFFS " + typed, "SYST:ERR?;:OUTP:EXTS:OFFS?"]
            want += [reply + ";0.000000000E+00"]
        else:  # taken: the realized value, then back to 0; no error but the simulator's 101
            lines += ["OUTP:EXTS:OFFS %s;OFFS?" % typed, "OUTP:EXTS:OFFS 0", "*CLS"]
            want += [reply]
    check(name, run(*lines, args=args), want)


def neg(text):
    return text if text == C150[0] else "-" + text


offsets("offset: -56.6 ns is -8 cycles at 150 MHz", [("-56.6NS", neg(C150[8])), ("56.6 NS", C150[8]), ("-5.66E-8", neg(C150[8])),
                                                      ("-56600 PS", neg(C150[8]))])
offsets("offset: 1.6 ns is 0 cycles at 300 MHz", [("1.6NS", C300[0]), ("-1.6NS", C300[0]), ("1.7NS", C300[1]),
                                                   ("-1.7NS", neg(C300[1]))], args=("--overclock",))
offsets("offset: ties round away from 0 at 150 MHz (10, 30, 50 ns = 1.5, 4.5, 7.5 cycles)",
        [("10NS", C150[2]), ("-10NS", neg(C150[2])), ("9.999999NS", C150[1]), ("-9.999999NS", neg(C150[1])),
         ("10.000001NS", C150[2]), ("30NS", C150[5]), ("-30NS", neg(C150[5])), ("29.999999NS", C150[4]),
         ("50NS", C150[8]), ("-50NS", neg(C150[8])), ("49.999999NS", C150[7]), ("3.333333NS", C150[0]),
         ("3.333334NS", C150[1]), ("-3.333333NS", C150[0]), ("-3.333334NS", neg(C150[1]))])
offsets("offset: ties round away from 0 at 300 MHz (5, 15, 25 ns = 1.5, 4.5, 7.5 cycles)",
        [("5NS", C300[2]), ("-5NS", neg(C300[2])), ("4.999999NS", C300[1]), ("-4.999999NS", neg(C300[1])),
         ("15NS", C300[5]), ("-15NS", neg(C300[5])), ("25NS", C300[8]), ("-25NS", neg(C300[8])),
         ("24.999999NS", C300[7]), ("1.666666NS", C300[0]), ("1.666667NS", C300[1]), ("-1.666666NS", C300[0]),
         ("-1.666667NS", neg(C300[1]))], args=("--overclock",))
offsets("offset: the +-8.5 cycle edges at 150 MHz (56.666667 ns)",
        [("56.666666NS", C150[8]), ("-56.666666NS", neg(C150[8])), ("56.666667NS", RANGE150), ("-56.666667NS", RANGE150),
         ("5.6666666E-8", C150[8]), ("-56666.666PS", neg(C150[8])), ("56666.667 PS", RANGE150), ("56NS", C150[8]),
         ("57NS", RANGE150), ("-57NS", RANGE150)])
offsets("offset: the +-8.5 cycle edges at 300 MHz (28.333333 ns)",
        [("28.333333NS", C300[8]), ("-28.333333NS", neg(C300[8])), ("28.333334NS", RANGE300), ("-28.333334NS", RANGE300),
         ("28NS", C300[8]), ("-28.4NS", RANGE300), ("29NS", RANGE300)], args=("--overclock",))
check("offset: the echo names the realized value of a decimal value",
      run("SYST:ECHO ON", "OUTP:EXTS:OFFS -56.6NS")[1], "OK :OUTP:EXTS:OFFS -5.333333333E-08 (-53.333 ns, -8 cyc, not stored)")
check("*RST keeps the offset", run("OUTP:EXTS:OFFS 20 NS", "*RST", "OUTP:EXTS:OFFS?"), ["2.000000000E-08"])
check("offset: DEFault", run("OUTP:EXTS:OFFS 20 NS", "OUTP:EXTS:OFFS DEF;OFFS?"), ["0.000000000E+00"])
check("offset: refused while armed", run("OUTP ON", "OUTP:EXTS:OFFS 20 NS", "SYST:ERR?", "OUTP:EXTS:OFFS?;:OUTP?"),
      ['-221,"Settings conflict;DISARM first: the flash write stops the command loop for a moment"', "0.000000000E+00;1"])
check("offset: not stored (simulator)", run("OUTP:EXTS:OFFS 20 NS", "SYST:ERR?;ERR?"),
      ['101,"Set-up not stored;simulator: nothing is stored";0,"No error"'])
check("offset: MIN, a word, too large, wrong suffix",
      run("OUTP:EXTS:OFFS MIN", "OUTP:EXTS:OFFS abc", "OUTP:EXTS:OFFS 1", "OUTP:EXTS:OFFS 100", "OUTP:EXTS:OFFS 5 HZ",
          "SYST:ERR?;ERR?;ERR?;ERR?;ERR?;ERR?"),
      ['-224,"Illegal parameter value;MINimum and MAXimum are not supported: give a value";'
       '-104,"Data type error;a number is needed here";'
       '-221,"Settings conflict;EXTSYNCOFFSET must be within +-8 cycles (+-53.333 ns)";'
       '-222,"Data out of range;the offset is a few cycles: give it in seconds or with a suffix, e.g. -10 NS";'
       '-131,"Invalid suffix;use S, MS, US, NS or PS";0,"No error"'])

# --- J12 self-calibration (board Rev 3). The simulator has a synthetic phase detector:
# J12 is 10.7 ns after the camera trigger at offset 0 (--j12-delay changes it).
NAN = r"9\.91E\+37"
SNR3 = "-?" + NR3


def cal_fields(reply):
    """<code>,<D>,<offset>,<remaining> of :OUTP:EXTS:CAL? as numbers."""
    return [float(x) for x in reply.split(",")]


got = run("OUTP:EXTS:CAL?", "OUTP:EXTS:OFFS?;STOR?", "SYST:ERR?;ERR?")
check("calibrate: reply form", got, [re.compile("0," + NR3 + ",-1.333333333E-08,-" + NR3), "-1.333333333E-08;0",
                                     '101,"Set-up not stored;simulator: nothing is stored";0,"No error"'])
code, d, off, rem = cal_fields(got[0])
check("calibrate: D within 0.3 ns of the simulated 10.7 ns", abs(d - 10.7e-9) <= 0.3e-9, True)
check("calibrate: remaining = D + offset, at most half a cycle", abs(rem - (d + off)) < 1e-15 and abs(rem) <= 3.3334e-9, True)
for delay, clock_args, cycle in [(-9.9, (), 1 / 150e6), (0.0, (), 1 / 150e6), (31.0, (), 1 / 150e6), (39.0, (), 1 / 150e6),
                                 (-36.0, (), 1 / 150e6), (10.7, ("--overclock",), 1 / 300e6),
                                 (-14.0, ("--overclock",), 1 / 300e6), (19.5, ("--overclock",), 1 / 300e6)]:
    got = run("OUTP:EXTS:CAL?", "OUTP:EXTS:OFFS?", args=("--j12-delay", str(delay)) + clock_args)
    code, d, off, rem = cal_fields(got[0])
    check("calibrate: D = %g ns%s" % (delay, " at 300 MHz" if clock_args else ""),
          (code == 0 and abs(d - delay * 1e-9) <= 0.3e-9 and abs(off + round(delay * 1e-9 / cycle) * cycle) < 1e-12 and
           abs(rem - (d + off)) < 1e-15 and float(got[1]) == off), True)
check("calibrate: the setting form is silent; the offset is set", run("OUTP:EXTS:CAL", "OUTP:EXTS:OFFS?"), ["-1.333333333E-08"])
check("calibrate: long form, lower case, relative path",
      run(":OUTPut:EXTSync:CALibrate?;OFFSet?;STORed?", "outp:exts:cal?"),
      [re.compile("0," + NR3 + ",-1.333333333E-08,-" + NR3 + ";-1.333333333E-08;0"), re.compile("0,.*")])
check("calibrate: echo of the setting form",
      run("SYST:ECHO ON", "OUTP:EXTS:CAL")[1:],
      [re.compile(r"OK :OUTP:EXTS:CAL 1\.0[67]\d+E-08 \(Sync Out measured 10\.[67]\d\d ns after the camera trigger; "
                  r"offset set to -13\.333 ns, -2 cyc, not stored; remaining -2\.[56]\d\d ns\)"),
       'ERR 101,"Set-up not stored;simulator: nothing is stored"'])
check("calibrate: the query has no echo line", len(run("SYST:ECHO ON", "OUTP:EXTS:CAL?")), 3)  # OK echo, the reply, ERR 101
check("calibrate: no parameter", run("OUTP:EXTS:CAL 5", "OUTP:EXTS:CAL? 5", "SYST:ERR?;ERR?"),
      ['-108,"Parameter not allowed";-108,"Parameter not allowed"'])
check("calibrate: refused while armed, nothing changes",
      run("OUTP ON", "OUTP:EXTS:CAL?", "SYST:ERR?", "OUTP:EXTS:OFFS?;:OUTP?"),
      [re.compile("-221," + NAN + ",0.000000000E\\+00," + NAN),
       '-221,"Settings conflict;DISARM first: the calibration puts its own pulses on the camera trigger and Sync Out"',
       "0.000000000E+00;1"])
check("calibrate: refused while a start is pending after a new setting",
      run("OUTP ON", "FREQ 2000", "OUTP:EXTS:CAL", "SYST:ERR?"),
      ['-221,"Settings conflict;DISARM first: the calibration puts its own pulses on the camera trigger and Sync Out"'])
SETTINGS = "FREQ 2 KHZ;:PULS:WIDT 200 NS;:PULS:DOUB:DEL 30 US;:MARK:WIDT 5 US;:OUTP:COMB ON;:PIX:GATE ALW;:PIX:LEAD 20 US;:PIX:LAG 50 US"
ASK = "FREQ?;:PULS:WIDT?;:PULS:DOUB:DEL?;:MARK:WIDT?;:OUTP:COMB?;:PIX:GATE?;:PIX:LEAD?;LAG?;WIND?;:OUTP:TRIG:SOUR?;:OUTP?;:DIAG:HARD?"
got = run(SETTINGS, ASK, "OUTP:EXTS:CAL?", ASK, "OUTP:TRIG:SOUR CH1", "OUTP:EXTS:CAL?", ASK)
check("calibrate: the settings are as before", (got[2] == got[0] and got[0].endswith(';MARK;0;"OK"') and
                                               got[1].startswith("0,") and got[3].startswith("0,") and
                                               got[4] == got[0].replace(";MARK;", ";CH1;")), True)
for sim_args, name in [((), "150 MHz"), (("--overclock",), "300 MHz")]:
    got = run(SETTINGS, ASK, "OUTP:EXTS:CAL?", ASK, "SYST:ERR?", "OUTP:EXTS:OFFS?;STOR?", args=("--no-12v",) + sim_args)
    check("calibrate: no 15 V supply at " + name, got[1:],
          [re.compile("-241," + NAN + ",0.000000000E\\+00," + NAN), got[0],
           '-241,"Hardware missing;no Sync Out pulse: 15 V supply missing?"', "0.000000000E+00;0"])
check("calibrate: a failure keeps the offset that was set by hand",
      run("OUTP:EXTS:OFFS 20 NS", "*CLS", "OUTP:EXTS:CAL?", "SYST:ERR?", "OUTP:EXTS:OFFS?", args=("--no-12v",)),
      [re.compile("-241," + NAN + ",2.000000000E-08," + NAN), '-241,"Hardware missing;no Sync Out pulse: 15 V supply missing?"',
       "2.000000000E-08"])
for delay, sim_args, text in [(45, (), "40.000 ns) later"), (-45, (), "40.000 ns) earlier"), (70, (), "40.000 ns) later"),
                              (25, ("--overclock",), "20.000 ns) later"), (-25, ("--overclock",), "20.000 ns) earlier")]:
    check("calibrate: out of range, D = %d ns%s" % (delay, " at 300 MHz" if sim_args else ""),
          run("OUTP:EXTS:CAL?", "SYST:ERR?", "OUTP:EXTS:OFFS?;:DIAG:HARD?", args=("--j12-delay", str(delay)) + sim_args),
          [re.compile("-340," + NAN + ",0.000000000E\\+00," + NAN),
           '-340,"Calibration failed;out of range: Sync Out is more than 6 cycles (%s than the camera trigger"' % text,
           '0.000000000E+00;"OK"'])
# A positive offset takes its cycles from the largest MARKERWIDTH. If the new offset does
# not fit with the settings in use, it is not set, and D is still reported.
got = run(SHORT_CAL := "PULS:WIDT 20 NS;:MARK:WIDT 20 NS;:PULS:DOUB:DEL 0;:FREQ 7.5 MHZ;:MARK:WIDT 47 NS", "OUTP:EXTS:CAL?",
          "SYST:ERR?", "OUTP:EXTS:OFFS?;:MARK:WIDT?", args=("--j12-delay", "-20"))
check("calibrate: the offset does not fit with MARKERWIDTH",
      got, [re.compile("-221,-" + NR3 + ",0.000000000E\\+00,-" + NR3),
            re.compile(r'-221,"Settings conflict;MARKERWIDTH must fit in the period .*with this EXTSYNCOFFSET.*"'),
            "0.000000000E+00;4.666666667E-08"])
check("calibrate: D is reported when the offset is not set", abs(cal_fields(got[0])[1] + 20e-9) <= 0.3e-9, True)
check("manual offset after a calibration", run("OUTP:EXTS:CAL", "OUTP:EXTS:OFFS 20 NS;OFFS?"), ["2.000000000E-08"])
check("*RST keeps the calibrated offset", run("OUTP:EXTS:CAL", "*RST", "OUTP:EXTS:OFFS?"), ["-1.333333333E-08"])
check("STORed? is a query only", run("OUTP:EXTS:STOR 1", "SYST:ERR?"), [re.compile(r'-113,"Undefined header;this is a query only.*"')])

# --- limits of the pulse program: 13 cycles (5 fixed low cycles + the common lead of 8)
SHORT = "PULS:WIDT 20 NS;:MARK:WIDT 20 NS;:PULS:DOUB:DEL 0"
check("DELAY <= 1/FREQ - WIDTH - 13 cycles", run(SHORT + ";:FREQ 5 MHZ;:PULS:DOUB:DEL 100 NS", "SYST:ERR?",
                                                 "PULS:DOUB:DEL 93 NS;DEL?;:SYST:ERR?"),
      ['-221,"Settings conflict;DELAY + WIDTH must fit in the period (DELAY <= 1/FREQ - WIDTH - 13 cycles); max DELAY 93.333 ns"',
       '9.333333333E-08;0,"No error"'])
check("MARKERWIDTH <= 1/FREQ - 13 cycles", run(SHORT + ";:FREQ 7.5 MHZ;:MARK:WIDT 60 NS", "SYST:ERR?",
                                               "MARK:WIDT 47 NS;WIDT?;:SYST:ERR?"),
      ['-221,"Settings conflict;MARKERWIDTH must fit in the period (MARKERWIDTH <= 1/FREQ - 13 cycles); max MARKERWIDTH 46.667 ns"',
       '4.666666667E-08;0,"No error"'])
check("WIDTH <= 1/FREQ - 13 cycles", run(SHORT + ";:FREQ 10 MHZ", "SYST:ERR?"),
      ['-221,"Settings conflict;WIDTH does not fit in the period (WIDTH <= 1/FREQ - 13 cycles)"'])
check("a positive offset takes its cycles from MARKERWIDTH",
      run(SHORT + ";:FREQ 7.5 MHZ;:MARK:WIDT 47 NS", "OUTP:EXTS:OFFS 13 NS", "SYST:ERR?", "OUTP:EXTS:OFFS -13 NS;OFFS?"),
      ['-221,"Settings conflict;MARKERWIDTH must fit in the period (MARKERWIDTH <= 1/FREQ - 15 cycles with this EXTSYNCOFFSET); '
       'max MARKERWIDTH 33.333 ns"', "-1.333333333E-08"])
check("a positive offset takes its cycles from WIDTH with CH1 as the source",
      run(SHORT + ";:OUTP:TRIG:SOUR CH1;:FREQ 7.5 MHZ", "OUTP:EXTS:OFFS 40 NS", "SYST:ERR?"),
      ['-221,"Settings conflict;WIDTH must fit in the period with this EXTSYNCOFFSET (WIDTH <= 1/FREQ - 19 cycles); '
       'max WIDTH 6.667 ns"'])
check("PIXLEAD >= 13 cycles", run("PIX:GATE ALW;:PIX:LEAD 80 NS", "SYST:ERR?", "PIX:LEAD 87 NS;LEAD?"),
      ['-221,"Settings conflict;PIXLEAD realizes below the 13-cycle minimum (86.667 ns)"', "8.666666667E-08"])
check("PIXLEAD >= 13 cycles at 300 MHz", run("PIX:GATE ALW;:PIX:LEAD 40 NS", "SYST:ERR?", "PIX:LEAD 43 NS;LEAD?",
                                             args=("--overclock",)),
      ['-221,"Settings conflict;PIXLEAD realizes below the 13-cycle minimum (43.333 ns)"', "4.333333333E-08"])
check("PIXLEAD is not checked with the gate off", run("PIX:LEAD 20 NS;LEAD?;:SYST:ERR?"), ['2.000000000E-08;0,"No error"'])

# --- headers: long and short forms, any case, optional nodes, current path
check("long forms", run(":SOURce:PULSe:WIDTh?"), ["1.000000000E-07"])
check("lower case", run("source:frequency:cw?"), ["1.000000000E+03"])
check("compound, relative path", run(":PULS:WIDT?;DOUB:DEL?;:FREQ?"), ["1.000000000E-07;1.000000000E-05;1.000000000E+03"])
check("path after an inner node", run(":OUTP:COMB ON;:OUTP?;COMB?"), ["0;1"])
check("relative from the root (lenient)", run("PULS:WIDT?;FREQ?"), ["1.000000000E-07;1.000000000E+03"])
check("query with spaces", run("  FREQ?  ;  PULS:WIDT?  "), ["1.000000000E+03;1.000000000E-07"])

# --- arming
check("arm, disarm", run("OUTP ON", "OUTP?", "OUTP OFF", "OUTP?"), ["1", "0"])
check("hold-off is reported", run("OUTP ON;:OUTP?;PEND?"), [re.compile("1;" + NR3)])
check("ABORt disarms", run("OUTP ON", "ABOR", "OUTP?"), ["0"])
check("DISARM anywhere in the input", run("OUTP ON", "xx disarm yy", "OUTP?"), ["0"])
check("DISARM inside a string", run("OUTP ON", 'SYST:COMM:WLAN:SSID "my disarm net"', "OUTP?"), ["0"])
check("old commands are gone", run("ARM", "STATUS", "HELP", "SYST:ERR?;ERR?;ERR?"),
      ['-113,"Undefined header;ARM";-113,"Undefined header;STATUS";-113,"Undefined header;HELP"'])

# --- the error queue
check("empty queue", run("SYST:ERR?"), ['0,"No error"'])
check("settings conflict", run("FREQ 1500000", "SYST:ERR?"), [re.compile(r'-221,"Settings conflict;DELAY must leave.*"')])
check("rejected setting changes nothing", run("FREQ 1500000", "FREQ?"), ["1.000000000E+03"])
check("FIFO order", run("FOO", "BAR", "SYST:ERR:COUN?;:SYST:ERR?;:SYST:ERR?;:SYST:ERR?"),
      ['2;-113,"Undefined header;FOO";-113,"Undefined header;BAR";0,"No error"'])
check("overflow", run(*["FOO"] * 10, "SYST:ERR:COUN?"), ["8"])
check("overflow entry", run(*["FOO"] * 10, *["SYST:ERR?"] * 8)[-1], '-350,"Queue overflow"')
check("missing parameter", run("FREQ", "SYST:ERR?"), ['-109,"Missing parameter"'])
check("parameter not allowed", run("FREQ? 5", "SYST:ERR?"), ['-108,"Parameter not allowed"'])
check("query only", run("PULS:PER 1", "SYST:ERR?"), [re.compile(r'-113,"Undefined header;this is a query only.*"')])
check("no query form", run("ABOR?", "SYST:ERR?"), [re.compile(r'-113,"Undefined header;this command has no query form"')])
check("invalid suffix", run("FREQ 5 XS", "SYST:ERR?"), [re.compile(r'-131,"Invalid suffix;.*"')])
check("suffix not allowed", run("*ESE 5 HZ", "SYST:ERR?"), ['-138,"Suffix not allowed"'])
check("negative time", run("PULS:WIDT -1", "SYST:ERR?"), [re.compile(r'-222,"Data out of range;.*negative"')])
check("MIN/MAX not supported", run("PULS:WIDT MIN", "SYST:ERR?"), [re.compile(r'-224,"Illegal parameter value;.*"')])
check("bad boolean", run("OUTP MAYBE", "SYST:ERR?"), [re.compile(r'-224,"Illegal parameter value;.*"')])
check("syntax", run("FREQ=5", "SYST:ERR?"), [re.compile(r'-102,"Syntax error;.*"')])
check("a command error ends the message", run("FOO;FREQ?"), [])
check("an execution error ends only its unit", run("FREQ 1500000;FREQ?"), ["1.000000000E+03"])
check("line too long", run("FREQ?" + " " * 300, "SYST:ERR?"), [re.compile(r'-363,"Input buffer overrun;.*"')])
check("unterminated string", run('SYST:COMM:WLAN:SSID "abc', "SYST:ERR?"), [re.compile(r'-151,"Invalid string data;.*"')])

# --- echo (not SCPI)
check("echo", run("SYST:ECHO ON", "PULS:DOUB:DEL 1003NS", "FOO", "SYST:ECHO OFF", "FREQ 2000"),
      ["OK :SYST:ECHO 1", "OK :PULS:DOUB:DEL 1.000000000E-06 (1000.000 ns, 150 cyc)",
       'ERR -113,"Undefined header;FOO"'])
check("echo of the trigger source and the offset",
      run("SYST:ECHO ON", "OUTP:TRIG:SOUR CH1", "OUTP:TRIG:SOUR MARK", "OUTP:EXTS:OFFS -10 NS"),
      ["OK :SYST:ECHO 1", "OK :OUTP:TRIG:SOUR CH1 (camera trigger and Sync Out: a copy of the CH1 pulse, only while armed)",
       "OK :OUTP:TRIG:SOUR MARK (camera trigger and Sync Out: the marker, only while armed)",
       "OK :OUTP:EXTS:OFFS -1.333333333E-08 (-13.333 ns, -2 cyc, not stored)",
       'ERR 101,"Set-up not stored;simulator: nothing is stored"'])
check("echo query", run("SYST:ECHO?", "SYST:ECHO 1;ECHO?"), ["0", "OK :SYST:ECHO 1", "1"])

# --- network link (the simulator is the USB link and has a radio that joins at once)
check("Wi-Fi set-up", run(':SYST:COMM:WLAN:SSID "Lab ""A"" Net";PASS \'correct horse\'', ":SYST:COMM:WLAN:PEND?",
                          ":SYST:COMM:WLAN ON", ":SYST:COMM:WLAN?;SSID?;SEC?;LINK?;PEND?"),
      ["1", '1;"Lab ""A"" Net";WPA2;CONNECTED,"";0'])
check("new name discards the passphrase", run(':SYST:COMM:WLAN:SSID "a";PASS "secret123"', ':SYST:COMM:WLAN:SSID "b"',
                                              ":SYST:COMM:WLAN ON", ":SYST:COMM:WLAN:SEC?"), ["NONE"])
check("OFF keeps the set-up in use", run(':SYST:COMM:WLAN:SSID "a";:SYST:COMM:WLAN ON', ':SYST:COMM:WLAN:SSID "b"', ":SYST:COMM:WLAN OFF",
                                         ":SYST:COMM:WLAN?;SSID?;PEND?"), ['0;"a";0'])
check("CLEar", run(':SYST:COMM:WLAN:SSID "a";:SYST:COMM:WLAN ON', ":SYST:COMM:WLAN:CLE", ":SYST:COMM:WLAN?;SSID?"), ['0;""'])
check("ON without a name", run(":SYST:COMM:WLAN ON", "SYST:ERR?"), [re.compile(r'-221,"Settings conflict;no network name.*"')])
check("refused while armed", run(':SYST:COMM:WLAN:SSID "a"', "OUTP ON", ":SYST:COMM:WLAN ON", "SYST:ERR?",
                                 ":SYST:COMM:WLAN:PEND?"),
      [re.compile(r'-200,"Execution error;DISARM first.*discarded\)"'), "0"])
check("not stored (simulator)", run(':SYST:COMM:WLAN:SSID "a"', ":SYST:COMM:WLAN ON", "SYST:ERR?"),
      ['101,"Set-up not stored;simulator: nothing is stored"'])
check("passphrase never printed", any("secret" in l for l in run("SYST:ECHO ON", ':SYST:COMM:WLAN:SSID "a"',
                                                                  ':SYST:COMM:WLAN:PASS "secret12"')), False)
check("name too long", run(':SYST:COMM:WLAN:SSID "%s"' % ("x" * 33), "SYST:ERR?"),
      [re.compile(r'-222,"Data out of range;the network name is longer than 32 bytes"')])
check("name not quoted", run(":SYST:COMM:WLAN:SSID lab", "SYST:ERR?"), [re.compile(r'-104,"Data type error;.*"')])
check("network queries", run(":SYST:COMM:WLAN:SSID 'a'", ":SYST:COMM:WLAN ON", ":SYST:COMM:WLAN:IPAD?;MAC?;RSSI?;PORT?;CLI?;SAV?"),
      ['"192.0.2.10";"02:00:00:00:00:01";-50;4242;"";0'])

# --- system and diagnostics
check("SYSTem:VERSion?", run("SYST:VERS?"), ["1999.0"])
check("diagnostics", run(":DIAG:HARD?;CLOC?;CLOC:MODE?;:DIAG:VREG?;RES:CAUS?;:DIAG:WATC:PER?;RES?;:DIAG:TXDR?"),
      ['"OK";150000000;"STANDARD";1.100000000E+00;POWER_ON;3.000000000E+00;0;0'])

check("diagnostics: DIP switch overclock", run(":DIAG:CLOC?;CLOC:MODE?", args=("--overclock",)),
      ['300000000;"OVERCLOCK (DIP switch ON)"'])

check("uptime", run(":DIAG:UPT?"), [re.compile(NR3)])
up = run(":DIAG:UPT?", "*OPC?", ":DIAG:UPT?")
check("uptime rises", float(up[2]) >= float(up[0]), True)

# --- help: a definite-length block whose length is exact
help_raw = subprocess.run([SIM], input=b"SYST:HELP:HEAD?\n", capture_output=True, timeout=20).stdout
m = re.match(rb"#(\d)", help_raw)
ok = False
if m:
    nd = int(m.group(1))
    length = int(help_raw[2:2 + nd])
    block = help_raw[2 + nd:2 + nd + length]
    ok = (help_raw[2 + nd + length:] == b"\r\n" and b":SYSTem:ERRor[:NEXT]/qonly/\r\n" in block and
          b":OUTPut:TRIGger:SOURce\r\n" in block and b":OUTPut:EXTSync:OFFSet\r\n" in block and
          b":OUTPut:EXTSync:CALibrate\r\n" in block and b":OUTPut:EXTSync:STORed/qonly/\r\n" in block)
check("help block length", ok, True)

if failures:
    print("%d check(s) FAILED" % failures)
    sys.exit(1)
print("scpi_check: all checks passed")
